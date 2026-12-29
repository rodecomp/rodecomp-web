"""Exercise the local folder picker, renderer and controls on a fresh browser."""
from functools import partial
from http.server import ThreadingHTTPServer
from io import BytesIO
from threading import Thread
from pathlib import Path
import tempfile
import shutil

from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright
from viewer import PUBLIC, Handler, BUILD

RED, GREEN, BLUE, WHITE = (255,0,0), (0,255,0), (0,0,255), (255,255,255)


def frame(image):
    cx, cy = image.width // 2, image.height // 2
    scale = min(image.size) / 16
    def pixel(x,y):
        return image.getpixel((round(cx+x*scale),round(cy+y*scale)))[:3]
    if [pixel(x,y) for y in (-4,4) for x in (-4,4)] != [RED,GREEN,BLUE,WHITE]:
        raise ValueError('Texture orientation or channel order')
    pixels = [pixel(x,.5) for x in (-1.5,-.5,.5,1.5)]
    if pixels == [RED,BLUE,RED,WHITE]: return 0
    if pixels == [BLUE,GREEN,WHITE,GREEN]: return 1
    raise ValueError(f'Animation or alpha: {pixels}')


def verify_pair(a,b):
    if frame(a) == frame(b):
        raise ValueError('Frozen sprite')


def check(page):
    page.set_default_timeout(12000)
    page.wait_for_selector('[data-state=ready]')
    page.locator('#picker').set_input_files(BUILD/'fixtures/probe-v1')
    page.wait_for_selector('[data-state=loaded]')
    canvas = page.locator('canvas')
    def capture():
        return Image.open(BytesIO(canvas.screenshot())).convert('RGB')
    def terrain():
        image = capture()
        colors = {color:count for count,color in image.getcolors(65536)}
        return image if all(colors.get(c,0)>500 for c in (RED,GREEN,BLUE,WHITE,(128,0,0),(0,128,0),(0,0,128))) else None
    def stable(image):
        # Exclude only the animated center, not the marker or landscape.
        copy = image.copy()
        x,y = image.width//2,image.height//2
        copy.paste((0,0,0),(x-16,y-16,x+24,y+16))
        return copy.tobytes()
    def wait_for_image(predicate):
        for _ in range(24):
            image = terrain()
            if image and predicate(image): return image
        raise AssertionError('Expected map view not presented')
    initial = wait_for_image(lambda im: True)
    initial.save(BUILD/'map.png')
    original = stable(initial)
    page.click('#rotate')
    rotated = wait_for_image(lambda im: stable(im)!=original)
    canvas.hover()
    page.mouse.wheel(0,-100)
    wait_for_image(lambda im: stable(im)!=stable(rotated))
    page.click('#reset')
    wait_for_image(lambda im: stable(im)==original)
    with tempfile.TemporaryDirectory() as tmp:
        bad = Path(tmp)/'probe-v1'
        shutil.copytree(BUILD/'fixtures/probe-v1',bad)
        model = bad/'data/model/marker.rsm'
        model.unlink()
        page.locator('#picker').set_input_files(bad)
        page.wait_for_function("document.querySelector('output').textContent.includes('marker.rsm: MISSING')")
        model.write_bytes(b'wrong version')
        page.locator('#picker').set_input_files(bad)
        page.wait_for_function("document.querySelector('output').textContent.includes('revision mismatch: model/marker.rsm')")
        wait_for_image(lambda im: stable(im)==original)
    page.locator('#picker').set_input_files(BUILD/'fixtures/probe-v1')
    page.wait_for_selector('[data-state=loaded]')
    page.click('#mode')
    images = {}
    # Worker submission precedes browser compositing. Wait for the first
    # textured pixel, then validate every sampled frame without retries.
    for _ in range(24):
        first = capture()
        if first.getpixel((first.width//2-100,first.height//2-100)) == RED:
            images[frame(first)] = first
            break
    else: raise AssertionError('No textured frame presented')
    for _ in range(24):
        im = capture()
        images[frame(im)] = im
        if len(images)==2: break
    if len(images)!=2: raise AssertionError('No frame progression')
    a,b = images[0],images[1]
    verify_pair(a,b)
    with page.expect_download() as download:
        page.click('#capture')
    with Image.open(download.value.path()) as jpeg:
        assert jpeg.format=='JPEG' and jpeg.size==(791,403)
        for (x,y),expected in zip([(295,101),(495,101),(295,301),(495,301)],(RED,GREEN,BLUE,WHITE)):
            actual=jpeg.getpixel((x,y))
            assert max(abs(a-b) for a,b in zip(actual,expected))<=5,(actual,expected)
    for num,im in images.items(): im.save(BUILD/f'frame-{num}.png')
    ImageChops.difference(a,b).save(BUILD/'frame-diff.png')
    opaque = a.copy()
    opaque.paste((0,0,0),(a.width//2-20,a.height//2,a.width//2,a.height//2+20))
    for bad in [a,a.transpose(Image.Transpose.FLIP_TOP_BOTTOM),Image.merge('RGB',a.split()[::-1]),opaque]:
        try: verify_pair(a,bad)
        except ValueError: continue
        raise AssertionError('Negative pixel control passed')
    page.click('#pause')
    frozen = capture()
    if ImageChops.difference(frozen,capture()).getbbox(): raise AssertionError('Unstable paused frame')
    page.click('#pause')
    box = canvas.bounding_box()
    x,y = box['x']+box['width']/2,box['y']+box['height']/2
    page.mouse.move(x,y); page.mouse.down(); page.mouse.move(x+90,y); page.mouse.up()
    for _ in range(8):
        try: frame(capture())
        except ValueError: break
    else: raise AssertionError('Pan ignored')
    page.click('#reset')
    page.set_viewport_size({'width':900,'height':720})
    page.wait_for_function("document.querySelector('canvas').dataset.size === '828x446'")
    for _ in range(24):
        try: frame(capture()); break
        except ValueError: continue
    else: raise AssertionError('Resize failed')
    page.click('#mode')
    wait_for_image(lambda im: True)
    page.set_viewport_size({'width':860,'height':650})
    wait_for_image(lambda im: stable(im)==original)
    page.screenshot(path=BUILD/'viewer.png')
    page.click('#retry'); page.wait_for_selector('[data-state=ready]')
    print('PASS: orientation, color, alpha, progression, negatives, pause, pan, reset, resize, restart')


if __name__ == '__main__':
    with ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=PUBLIC)) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever,daemon=True).start()
        browser = pw.chromium.launch(args=['--enable-unsafe-swiftshader'])
        page = browser.new_page(viewport={'width':860,'height':650})
        page.on('pageerror',lambda error:print(error))
        page.goto(f'http://127.0.0.1:{server.server_port}/')
        try:
            check(page)
        finally:
            browser.close()
            server.shutdown()
