from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from shutil import copyfile
import sys
import subprocess
from threading import Thread

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
from fixtures import audio

OUT = ROOT / 'build/media-test'


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    copyfile(ROOT / 'platform/media/media.js', OUT / 'media.js')
    copyfile(ROOT / 'platform/media/video.js', OUT / 'video.js')
    subprocess.run(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24',
                    '-s','64x32','-r','4','-i','pipe:0','-c:v','libvpx','-pix_fmt','yuv420p',
                    str(OUT/'probe.webm')],input=(bytes([255,0,0])*4096+bytes([0,0,255])*4096),check=True)
    copyfile(Path(__file__).with_name('check.js'), OUT / 'check.js')
    (OUT / 'probe.wav').write_bytes(audio())
    (OUT / 'index.html').write_text('''<input type=file><button>Enable sound</button>
        <script type=module>import * as check from './check.js';
        window.check = check; window.ready = check.locked();</script>''')
    handler = partial(SimpleHTTPRequestHandler, directory=OUT)
    with ThreadingHTTPServer(('127.0.0.1', 0), handler) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(args=['--mute-audio'])
        try:
            page = browser.new_page()
            page.goto(f'http://127.0.0.1:{server.server_port}/')
            page.evaluate('window.ready')
            page.locator('input').set_input_files(OUT / 'probe.wav')
            for phase in ('denied', 'playback', 'resume'):
                page.locator('button').click()
                page.evaluate(f'check.{phase}()')
            page.locator('input').set_input_files(OUT / 'probe.webm')
            page.evaluate('check.videoPlayback()')
            print(browser.version, 'audio, video and JPEG passed')
        finally:
            browser.close()
            server.shutdown()


if __name__ == '__main__':
    main()
