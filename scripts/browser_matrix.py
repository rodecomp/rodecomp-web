"""Exercise the local fixture on installed engines. WebKit is not a Safari result."""
from functools import partial
from http.server import ThreadingHTTPServer
from io import BytesIO
import json
from threading import Thread

from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright
from viewer import BUILD, Handler, PUBLIC, ROOT


def run(browser, url, tag, scale):
    page=browser.new_page(viewport={'width':860,'height':650},device_scale_factor=scale)
    logs=[]
    page.on('console',lambda msg: logs.append(msg.text) if msg.text.startswith('WebGL') else None)
    page.set_default_timeout(12000)
    page.goto(url)
    page.wait_for_selector('#status:not([data-state=starting])')
    result={'engine':tag,'version':browser.version,'scale':scale,'shaderLogs':logs,
            'startup':page.locator('#status').inner_text()}
    if page.locator('#status').get_attribute('data-state')!='ready':
        result['supported']=False
        return result
    result['renderer']=page.evaluate('''() => {
      const gl=new OffscreenCanvas(2,2).getContext('webgl2');
      const ext=gl.getExtension('WEBGL_debug_renderer_info');
      return gl.getParameter(ext?ext.UNMASKED_RENDERER_WEBGL:gl.RENDERER);
    }''')
    picker=page.locator('#picker')
    picker.set_input_files(BUILD/'fixtures/probe-v1')
    page.wait_for_selector('[data-state=loaded]')
    page.wait_for_function("JSON.parse(document.querySelector('#metrics').textContent||'{}').loads===1")
    page.click('#sound')
    canvas=page.locator('canvas')
    def capture():
        return Image.open(BytesIO(canvas.screenshot())).convert('RGB')
    reference=capture()
    reference.save(BUILD/f'{tag}-map.png')
    assert abs(reference.width-791*scale)<3
    assert len(reference.crop((10,10,120,40)).getcolors(65536))>4, 'missing label'
    for _ in range(24):
        delta=ImageChops.difference(reference,capture())
        box=delta.getbbox()
        if box: break
    assert box and box[0]>reference.width*.4 and box[2]<reference.width*.6, 'sprite did not advance in place'
    result['animationBounds']=box
    delta.save(BUILD/f'{tag}-animation-diff.png')
    page.click('#rotate')
    for _ in range(24):
        delta=ImageChops.difference(reference,capture())
        box=delta.getbbox()
        if box and box[2]-box[0]>reference.width*.2: break
    assert box and box[2]-box[0]>reference.width*.2, 'rotation ignored'
    page.click('#reset')
    for _ in range(24):
        delta=ImageChops.difference(reference,capture())
        if not delta.getbbox(): break
    assert not delta.getbbox(), 'no exact reset at matching animation phase'
    result['supported']=True
    result['resetPixelDifference']=0
    return result


def main():
    evidence=[]
    with ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=PUBLIC)) as server,sync_playwright() as pw:
        Thread(target=server.serve_forever,daemon=True).start()
        url=f'http://127.0.0.1:{server.server_port}/'
        try:
            for tag,engine,options,scale in [('software',pw.chromium,{'args':['--use-angle=swiftshader','--enable-unsafe-swiftshader']},1),
                    ('chromium',pw.chromium,{'channel':'chromium'},2),('firefox',pw.firefox,{},1),('webkit',pw.webkit,{},1)]:
                browser=engine.launch(**options)
                try:
                    result=run(browser,url,tag,scale)
                    print(result,flush=True)
                    evidence.append(result)
                    if tag=='software':
                        page=browser.new_page()
                        page.route('**/worker-test.html',lambda route: route.fulfill(path=ROOT/'tests/worker.html',content_type='text/html'))
                        page.goto(url+'worker-test.html')
                        page.wait_for_function('document.querySelector("output")?.textContent.length > 0')
                        assert page.inner_text('output')=='PASS'
                finally: browser.close()
        finally:
            (BUILD/'browser-matrix.json').write_text(json.dumps(evidence,indent=2))
            server.shutdown()


if __name__=='__main__': main()
