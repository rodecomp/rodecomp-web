"""Compile only the GPU contract, then exercise Chromium WebGL2 without network access."""
from pathlib import Path
import subprocess
import sys

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'build/gpu'
GRAPHICS = 'upstream/rodecomp-plugins/Plugins/Graphics'
HTML = '''<canvas id="canvas" width="4" height="4"></canvas><script>
const canvas = document.querySelector('canvas');
var Module = {canvas, onExit: () => {}};
canvas.addEventListener('webglcontextlost', e => {
    e.preventDefault();
    if (!Module._lost()) throw Error('submission while lost');
    setTimeout(() => extension.restoreContext(), 50);
});
canvas.addEventListener('webglcontextrestored', () => {
    Module._restored();
    window.done = true;
});
let extension;
Module.postRun = [() => {
    const gl = canvas.getContext('webgl2');
    const info = gl.getExtension('WEBGL_debug_renderer_info');
    console.log(info && gl.getParameter(info.UNMASKED_RENDERER_WEBGL));
    extension = gl.getExtension('WEBGL_lose_context');
    extension.loseContext();
}];
</script><script src="gpu.js"></script>'''


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    subprocess.run([sys.executable, 'scripts/sandbox.py', 'em++', '-std=c++20', '-fdeclspec',
                    '-I.', '-Irenderer', '-Icompat/include', '-Iplatform',
                    '-DRENDERERCORE_EXPORTS', '-include', 'renderer/CoreBridge/Windows.h', '-Iupstream/rodecomp/Source',
                    f'-I{GRAPHICS}', f'-I{GRAPHICS}/RendererCore', '-sMIN_WEBGL_VERSION=2',
                    '-sMAX_WEBGL_VERSION=2', '-sASSERTIONS=1', '-sENVIRONMENT=web',
                    'renderer/RendererWebGL/WebGLDevice.cpp', 'tests/gpu/pixels.cpp',
                    '-o', 'build/gpu/gpu.js'], cwd=ROOT, check=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=['--enable-unsafe-swiftshader'])
        page = browser.new_page()
        errors = []
        def log(msg):
            print(msg.text)
            if msg.type == 'error' or 'WebGL: INVALID_' in msg.text:
                errors.append(msg.text)

        page.on('console', log)
        page.on('pageerror', lambda e: (errors.append(str(e)), print(e)))
        page.route('**/*', lambda route: route.abort())
        page.route('https://gpu.test/', lambda route: route.fulfill(content_type='text/html', body=HTML))
        page.route('https://gpu.test/gpu.js', lambda route: route.fulfill(path=OUT/'gpu.js'))
        page.route('https://gpu.test/gpu.wasm', lambda route: route.fulfill(path=OUT/'gpu.wasm'))
        page.goto('https://gpu.test/')
        page.wait_for_function('window.done', timeout=10000)
        assert not errors, errors
        browser.close()


if __name__ == '__main__':
    main()
