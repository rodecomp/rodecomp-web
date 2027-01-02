"""Open the static site in Chromium, under a folder as on GitHub Pages.

    python scripts/site.py --relay wss://relay.example.com
    python tests/client/site.py [--content <client folder>]

Makes a players' link in the dashboard, and checks that the game's page reads it. With --content it also plays a preview.
"""
import argparse
import asyncio
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import threading

from playwright.async_api import async_playwright

ROOT=Path(__file__).resolve().parents[2]


class Handler(SimpleHTTPRequestHandler):
    # As GitHub Pages sends them. Windows may have other types in its registry.
    extensions_map={**SimpleHTTPRequestHandler.extensions_map,'.js':'text/javascript','.mjs':'text/javascript','.wasm':'application/wasm'}
    def translate_path(self,path): return super().translate_path(path.removeprefix('/rodecomp-web')) if path.startswith('/rodecomp-web/') else str(ROOT/'missing')
    def log_message(self,*_): pass


async def drive(address,content):
    async with async_playwright() as playwright:
        browser=await playwright.chromium.launch(args=['--mute-audio'])
        page=await browser.new_page(viewport=dict(width=1280,height=900))
        problems=[]
        page.on('pageerror',lambda error:problems.append(str(error)))
        page.on('response',lambda answer:problems.append(f'{answer.status} {answer.url}') if answer.status>=400 else None)
        link=lambda: page.evaluate("document.querySelector('#open').href")

        await page.goto(address+'dashboard/')
        await page.click('#server-button')
        await page.fill('[data-path="game.host"]','not a server')
        await page.click('#save')
        await page.wait_for_function("document.querySelector('#error').textContent.startsWith('Enter a server name')")
        await page.fill('[data-path="game.host"]','https://play.example.com/')
        await page.click('#save')
        await page.wait_for_function("document.querySelector('#open').href.includes('server=')")
        assert await link()==address+'?server=wss://play.example.com',await link()
        await page.fill('#search','Zoom')
        await page.click('[data-focus="open Zoom"]')
        await page.check('[aria-label="Turn on Zoom"]')
        await page.fill('[data-focus="Zoom.Distance"]','840')
        await page.press('[data-focus="Zoom.Distance"]','Enter')
        await page.wait_for_function("document.querySelector('#open').href.includes('Zoom.Distance')")
        made=await link()
        assert made==address+'?server=wss://play.example.com&Zoom=1&Zoom.Distance=840',made
        # The choices stay, and an old link can be edited in another browser.
        await page.reload()
        await page.wait_for_function("document.querySelector('#open').href.includes('Zoom.Distance')")
        other=await (await browser.new_context()).new_page()
        await other.goto(address+'dashboard/?'+made.partition('?')[2])
        await other.wait_for_function("document.querySelector('#open').href.includes('Zoom.Distance')")
        assert await other.evaluate("document.querySelector('#open').href")==made

        game=await browser.new_page()
        game.on('pageerror',lambda error:problems.append(str(error)))
        # The page asks the game server whether it has files; a refusal only hides "Play now".
        game.on('response',lambda answer:problems.append(f'{answer.status} {answer.url}') if answer.status>=400 and not answer.url.endswith('/data/index') else None)
        await game.goto(made)
        await game.locator('#folder').wait_for()
        assert await game.inner_text('#server')=='Game server: play.example.com'
        assert not await game.locator('#start').is_visible()
        # The same way as the game's worker: browsers refuse some fonts.
        await game.evaluate('''async () => {
            const {playableFont}=await import(new URL('files.js',document.querySelector('script[type=module]').src));
            const answer=await fetch(document.body.dataset.font);
            await new FontFace('test',playableFont(new Uint8Array(await answer.arrayBuffer()))).load();
        }''')
        await game.goto(address)
        # Without a server in the address, the page uses the site's own, or says that there is none.
        await game.locator('#message a, #server:not([hidden])').first.wait_for()
        if not await game.evaluate("JSON.parse(document.body.dataset.relay).server"):
            assert await game.evaluate("document.querySelector('#message a').href")==address+'dashboard/'

        if content:
            await page.fill('#search','Zoom')
            await page.click('[data-focus="open Zoom"]')
            await page.locator('#folder').wait_for()
            await page.set_input_files('#folder input',content)
            await page.wait_for_function("[...document.querySelectorAll('#box iframe')].some(frame => !frame.className)",timeout=90000)
            await asyncio.sleep(3)
            (ROOT/'build/login').mkdir(parents=True,exist_ok=True)
            await page.screenshot(path=ROOT/'build/login/site-dashboard.png')
        assert not problems,problems
        await browser.close()
    print('site passed')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--content',type=Path)
    options=parser.parse_args()
    with ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=str(ROOT/'build/site'))) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        asyncio.run(drive(f'http://127.0.0.1:{server.server_port}/rodecomp-web/',options.content))
        server.shutdown()
