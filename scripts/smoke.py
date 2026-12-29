import functools
import hashlib
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from threading import Thread
from zipfile import ZipFile

from playwright.sync_api import sync_playwright
from sandbox import BUILD, run


class Handler(SimpleHTTPRequestHandler):
    extensions_map = {'.wasm': 'application/wasm', '.js': 'text/javascript'}


def main():
    wheel = next((BUILD / 'tools').glob('ninja-1.11.1.4-*.whl'))
    if hashlib.sha256(wheel.read_bytes()).hexdigest() != '096487995473320de7f65d622c3f1d16c3ad174797602218ca8c967f51ec38a0':
        raise ValueError('Wrong Linux Ninja wheel')
    with ZipFile(wheel) as archive:
        (BUILD / 'tools/ninja').write_bytes(archive.read('ninja-1.11.1.4.data/scripts/ninja'))
    run('sh', '-ec', '''cp build/tools/ninja /tmp/ninja
chmod +x /tmp/ninja
export PATH=/tmp:$PATH
ninja --version
emcmake cmake -G Ninja -B build/smoke
cmake --build build/smoke''')
    verify(BUILD / 'smoke')


def verify(directory, profile=None):
    handler = functools.partial(Handler, directory=directory)
    with ThreadingHTTPServer(('127.0.0.1', 0), handler) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch()
        page = browser.new_page()
        log = [browser.version]
        page.on('console', lambda msg: log.append(msg.text))
        try:
            page.goto(f'http://127.0.0.1:{server.server_port}/')
            grid = [[x, y] for x in (2.5, 3.5, 4.5) for y in (-3, -2, -1)]
            for version, expected in [(1, {'value': 289, 'grid': grid}), (2, {'error': 'protocol'}), (1, {'error': 'startup'})]:
                if expected.get('error') == 'startup':
                    page.route('**/smoke.js', lambda route: route.abort())
                result = page.evaluate('''version => new Promise((resolve, reject) => {
                    const worker = new Worker('/worker.js');
                    const timer = setTimeout(() => {worker.terminate(); reject(Error('timeout'));}, 10000);
                    worker.onerror = e => reject(Error(e.message));
                    worker.onmessage = e => {clearTimeout(timer); worker.terminate(); resolve(e.data);};
                    worker.postMessage({kind:'square', version, id:37, value:17});
                })''', version)
                log.append(result)
                if profile and 'value' in expected:
                    expected.update(hex=0xab09, backends=12)
                    if profile == 'client':
                        expected['queue'] = 0
                    heap = result['heap']
                    if not (heap['before'] < heap['after'] <= 64 * 1024 * 1024 and heap['value'] == 37 and heap['failure'] == -1):
                        raise RuntimeError(heap)
                    expected['heap'] = heap
                if {k:v for k,v in result.items() if k != 'detail'} != dict(version=1, id=37, **expected):
                    raise RuntimeError(result)
            print(log)
        finally:
            ((directory if profile else BUILD) / 'browser.json').write_text(json.dumps(log, indent=2))
            browser.close()
            server.shutdown()


if __name__ == '__main__':
    main()
