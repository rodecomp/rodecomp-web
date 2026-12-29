"""Run with Python 3.11 and Playwright Chromium; all requests intercepted locally."""
from pathlib import Path
import subprocess
import sys

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
ORIGIN = 'https://input.test'


def build():
    (ROOT / 'build/input').mkdir(parents=True, exist_ok=True)
    subprocess.run([sys.executable, 'compat/src/generate_cp949.py'], cwd=ROOT, check=True)
    subprocess.run([sys.executable, 'scripts/sandbox.py', 'em++', '-std=c++20', '-O2',
                    '-Wall', '-Wextra', '-Werror', '-Icompat/include', '-Ibuild/platform',
                    'compat/src/path_encoding.cpp', 'platform/input/legacy.cpp', '--no-entry',
                    '-sEXPORTED_FUNCTIONS=_web_encode_text,_malloc,_free',
                    '-sEXPORTED_RUNTIME_METHODS=HEAPU8', '-o', 'build/input/legacy.js'], cwd=ROOT, check=True)


def serve(route):
    path = route.request.url.removeprefix(ORIGIN + '/')
    if path == '':
        route.fulfill(content_type='text/html', body='''<style>body{margin:0}canvas{width:200px;height:100px;line-height:20px}</style>
            <canvas tabindex="0" width="600" height="200"></canvas><textarea></textarea>
            <script>var Module={onRuntimeInitialized(){window.ready=true}}</script><script src="/build/input/legacy.js"></script>''')
    elif path in ('platform/input/input.js', 'platform/input/settings.js', 'build/input/legacy.js', 'build/input/legacy.wasm'):
        route.fulfill(path=ROOT / path, content_type='application/wasm' if path.endswith('.wasm') else 'text/javascript')
    else:
        route.abort()


def check(browser):
    context = browser.new_context(device_scale_factor=1.5)
    context.route('**/*', serve)
    page = context.new_page()
    page.goto(ORIGIN)
    page.wait_for_function('window.ready')
    js = page.evaluate
    js('''async () => {
        const {bindInput, observeSize} = await import('/platform/input/input.js');
        window.settings = await import('/platform/input/settings.js');
        window.canvas = document.querySelector('canvas'); window.editor = document.querySelector('textarea');
        window.events = []; window.bridge = bindInput(canvas, editor, e => events.push(e));
        window.stop = observeSize(canvas, s => window.size = s);
    }''')
    assert js('size.width') == 300
    page.mouse.move(20, 20)
    page.mouse.down()
    page.mouse.move(310, 170)
    page.mouse.up()
    assert js('events.filter(e=>e.kind==="pointerup").map(e=>[e.x,e.y])') == [[930, 340]]
    js('canvas.style.width="400px"')
    page.wait_for_function('size.width===600')
    js('''[0,1,2].forEach(deltaMode=>canvas.dispatchEvent(new WheelEvent('wheel',
          {deltaMode,deltaY:2,clientX:40})))''')
    assert js('events.filter(e=>e.kind==="wheel").map(e=>[e.x,e.dy])') == [[60, 2], [60, 40], [60, 200]]
    page.mouse.move(10, 10)
    page.mouse.down()
    page.focus('textarea')
    page.mouse.up()
    assert js('events.filter(e=>e.kind==="pointerup" && e.cancelled).length') == 1
    page.mouse.click(10, 10)
    assert js('''() => {
        bridge.flush(); const start=events.length;
        for (const clientX of [1,2,3]) canvas.dispatchEvent(new PointerEvent('pointermove',{clientX}));
        canvas.dispatchEvent(new KeyboardEvent('keydown',{code:'KeyZ'}));
        canvas.dispatchEvent(new KeyboardEvent('keyup',{code:'KeyZ'}));
        return events.slice(start).map(e=>[e.kind,e.x??e.code]);
    }''') == [['pointermove', 4], ['keydown', 'KeyZ'], ['keyup', 'KeyZ']]
    page.keyboard.down('a')
    page.keyboard.down('a')
    page.focus('textarea')
    page.keyboard.up('a')
    assert js('events.filter(e=>e.code==="KeyA").map(e=>[e.kind,e.repeat??e.cancelled])') == [
        ['keydown', False], ['keydown', True], ['keyup', True]]
    assert js('''editor.dispatchEvent(new KeyboardEvent('keydown',{code:'KeyL',ctrlKey:true,cancelable:true}))''')
    assert not js('events.some(e=>e.code==="KeyL")')
    cdp = context.new_cdp_session(page)
    for text in ['ㅎ', '하', '한']:
        cdp.send('Input.imeSetComposition', dict(text=text, selectionStart=1, selectionEnd=1))
    cdp.send('Input.insertText', {'text': '한'})
    page.keyboard.insert_text('café€')
    assert js('events.filter(e=>e.kind==="text").map(e=>e.text)') == ['한', 'café€']
    assert js('editor.value') == ''
    encoded = js('''() => {
        const p = Module._malloc(128), out = p + 64;
        function encode(text, page, cap=64) {
            const bytes = Module.HEAPU8, input = new Uint16Array(bytes.buffer,p,32);
            for(let i=0;i<text.length;i++) input[i]=text.charCodeAt(i);
            bytes[out]=42;
            const n = Module._web_encode_text(p,text.length,page,out,cap);
            return n<0 ? [n,bytes[out]] : Array.from(bytes.subarray(out,out+n));
        }
        const [ko,en]=events.filter(e=>e.kind==='text').map(e=>e.text);
        const results=[encode(ko,949),encode(en,1252),encode(ko,1252),encode(en,949),encode(ko,949,1)];
        Module._free(p); return results;
    }''')
    assert encoded == [list('한'.encode('cp949')), list('café€'.encode('cp1252')), [-1, 42], [-1, 42], [-2, 42]]
    context.grant_permissions([], origin=ORIGIN)
    assert not js('bridge.paste()')
    assert js('events.at(-1).kind') == 'clipboardError'
    context.grant_permissions(['clipboard-read', 'clipboard-write'], origin=ORIGIN)
    assert js('bridge.copy("paste-test")')
    before_read=js('events.length')
    assert js('bridge.readClipboard()') == 'paste-test'
    assert js('events.length') == before_read
    page.keyboard.press('Control+v')
    page.wait_for_function('events.some(e=>e.text==="paste-test")')
    assert js('events.filter(e=>e.kind==="text").length') == 3
    assert js('events.every((e,i)=>e.sequence===i+1 && (!i||events[i-1].time<=e.time))')
    assert js('localStorage.length') == 0
    js('''localStorage.setItem('rodecomp.settings',JSON.stringify({version:1,volumePercent:25,
        locale:'fr_FR',muted:'yes',uiScale:8,password:'secret',sessionTicket:'secret'}))''')
    expected = dict(version=2, volume=0.25, locale='en_US', muted=False, uiScale=1)
    assert js('settings.loadSettings()') == expected
    assert js('JSON.parse(localStorage["rodecomp.settings"])') == expected
    assert js('settings.saveSettings({volume:NaN,uiScale:2,muted:true,password:"secret",ticket:"secret"})')
    assert js('JSON.parse(localStorage["rodecomp.settings"])') == dict(expected, volume=1, uiScale=2, muted=True)
    assert js('settings.resetSettings() && !localStorage.length')
    assert js('settings.loadSettings()') == dict(expected, volume=1)
    js('bridge.dispose(); stop(); events.length=0')
    page.keyboard.insert_text('ignored')
    assert js('events.length') == 0
    context.close()


if __name__ == '__main__':
    build()
    with sync_playwright() as pw:
        with pw.chromium.launch() as browser:
            check(browser)
            print('Input checks passed:', browser.version)
