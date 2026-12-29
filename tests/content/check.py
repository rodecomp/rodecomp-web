import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from shutil import copyfile
from struct import pack
from threading import Thread
from zlib import compress

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'build/content-test'


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    copyfile(ROOT / 'platform/content/store.js', OUT / 'store.js')
    copyfile(Path(__file__).with_name('worker.js'), OUT / 'worker.js')
    # Sparse picker input: selecting the data must not materialize the hole.
    offset = 2**31 + 73
    data = compress(b'abc')
    table = b'data\\texture\\' + '한'.encode('cp949') + b'.bmp\0' + pack('<IIIBI', len(data), len(data), 3, 1, offset)
    archive = OUT / 'sparse.grf'
    with archive.open('wb') as stream:
        stream.write(b'Master of Magic\0' + bytes(14) + pack('<IIII', offset + len(data), 0, 8, 512))
        stream.seek(46 + offset)
        stream.write(data + pack('<II', len(compress(table)), len(table)) + compress(table))
    handler = functools.partial(SimpleHTTPRequestHandler, directory=OUT)
    try:
        with ThreadingHTTPServer(('127.0.0.1', 0), handler) as server, sync_playwright() as pw:
            Thread(target=server.serve_forever, daemon=True).start()
            browser = pw.chromium.launch()
            try:
                page = browser.new_page()
                page.goto(f'http://127.0.0.1:{server.server_port}/')
                page.set_content('<input type=file>')
                page.locator('input').set_input_files(archive)
                print(browser.version, page.evaluate('''() => new Promise((resolve, reject) => {
                    const worker = new Worker('/worker.js', {type:'module'});
                    worker.onerror = event => reject(Error(event.message));
                    worker.onmessage = ({data}) => data.error ? reject(Error(data.error)) : resolve(data);
                    worker.postMessage(document.querySelector('input').files[0]);
                    setTimeout(() => reject(Error('worker timeout')), 15000);
                })'''))
            finally:
                browser.close()
                server.shutdown()
    finally:
        archive.unlink()


if __name__ == '__main__':
    main()
