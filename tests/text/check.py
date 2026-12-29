from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from shutil import copyfile
import sys
from threading import Thread

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
from fixtures import font

OUT = ROOT / 'build/text-test'


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    copyfile(ROOT / 'platform/text/text.js', OUT / 'text.js')
    copyfile(Path(__file__).with_name('check.js'), OUT / 'check.js')
    (OUT / 'probe.ttf').write_bytes(font())
    (OUT / 'index.html').write_text('<!doctype html><meta charset=utf-8>')
    handler = partial(SimpleHTTPRequestHandler, directory=OUT)
    with ThreadingHTTPServer(('127.0.0.1', 0), handler) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            with pw.chromium.launch() as browser:
                page = browser.new_page()
                page.goto(f'http://127.0.0.1:{server.server_port}/')
                print(browser.version, page.evaluate("async () => (await import('./check.js')).check()"))
        finally:
            server.shutdown()


if __name__ == '__main__':
    main()
