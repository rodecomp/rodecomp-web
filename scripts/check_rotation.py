"""Check actual RSM motion outside the animated sprite's footprint."""
from functools import partial
from http.server import ThreadingHTTPServer
from io import BytesIO
from threading import Thread
from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright, expect
from viewer import BUILD, Handler


def main():
    with ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=BUILD/'rotation-viewer')) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever,daemon=True).start()
        browser=pw.chromium.launch(args=['--enable-unsafe-swiftshader'])
        try:
            page=browser.new_page(viewport={'width':860,'height':650})
            page.goto(f'http://127.0.0.1:{server.server_port}/')
            page.wait_for_selector('[data-state=ready]')
            expect(page.locator('#fixture')).to_have_text('rotation-v1')
            picker=page.locator('#picker')
            picker.set_input_files(BUILD/'fixtures/probe-v1')
            expect(page.locator('#status')).to_contain_text('revision mismatch: model/marker.rsm')
            picker.set_input_files(BUILD/'fixtures/rotation-v1')
            page.wait_for_selector('[data-state=loaded]')
            expect(page.locator('#metrics')).to_contain_text('"loads": 1,')
            def capture():
                image=Image.open(BytesIO(page.locator('canvas').screenshot())).convert('RGB')
                # Exclude the full sprite, including its second-frame offset.
                image.paste((0,0,0),(380,185,418,220))
                return image
            first=capture()
            for _ in range(24):
                delta=ImageChops.difference(first,capture())
                box=delta.getbbox()
                if box: break
            assert box and 355<box[0]<box[2]<460 and 140<box[1]<box[3]<250,box
            delta.save(BUILD/'rotation-difference.png')
            page.click('#pause')
            paused=capture()
            assert not ImageChops.difference(paused,capture()).getbbox()
            print('PASS: rejected stale RSM, animated marker bounds',box,'and stable pause')
        finally:
            browser.close()
            server.shutdown()


if __name__=='__main__': main()
