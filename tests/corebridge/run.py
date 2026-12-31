from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
GRAPHICS = 'upstream/rodecomp-plugins/Plugins/Graphics'


def main():
    subprocess.run([sys.executable, 'renderer/CoreBridge/generate.py'], cwd=ROOT, check=True)
    with TemporaryDirectory(dir=ROOT/'build') as temp:
        out = Path(temp)
        subprocess.run([sys.executable, 'scripts/sandbox.py', 'em++', '-std=c++20', '-O1', '-fdeclspec',
                        '-msimd128', '-msse2', '-Ibuild/corebridge',
                        '-I.', '-Irenderer', '-Irenderer/RendererWebGL/include', '-Icompat/include',
                        '-I'+GRAPHICS, '-I'+GRAPHICS+'/RendererCore', 'build/corebridge/RenderDevice.cpp',
                        '-Iupstream/rodecomp/Source', '-Iplatform', '-include', 'platform/mode_edit.h', 'build/corebridge/NativeWorld.cpp',
                        'renderer/RendererWebGL/WebGLDevice.cpp', 'tests/corebridge/render.cpp',
                        '-sMIN_WEBGL_VERSION=2', '-sMAX_WEBGL_VERSION=2', '-sASSERTIONS=1',
                        '-sMODULARIZE=1', '-sEXIT_RUNTIME=1', '-o', (out/'test.js').relative_to(ROOT).as_posix()], cwd=ROOT, check=True)
        (out/'index.html').write_text('<canvas id="canvas"></canvas><script src="test.js"></script>')
        handler = partial(SimpleHTTPRequestHandler, directory=out)
        with ThreadingHTTPServer(('127.0.0.1', 0), handler) as server, sync_playwright() as pw:
            Thread(target=server.serve_forever, daemon=True).start()
            try:
                browser = pw.chromium.launch(args=['--enable-unsafe-swiftshader'])
                page = browser.new_page()
                page.on('console', lambda msg: print(msg.text))
                page.goto(f'http://127.0.0.1:{server.server_port}/')
                page.evaluate('''() => new Promise((resolve,reject) => {
                    setTimeout(() => reject(Error('render timeout')),15000);
                    Module({canvas: document.querySelector('canvas'), onAbort: reject,
                            onExit: code => code ? reject(Error(String(code))) : resolve(true)}).catch(reject);
                })''')
                browser.close()
            finally:
                server.shutdown()


if __name__ == '__main__':
    main()
