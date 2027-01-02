"""Start the client in Chromium and save what it shows.

    python tests/client/login.py --content <client folder> [--account NAME --password TEXT]

Needs scripts/link_modes.py. Screenshots go to build/login/. Without an account it types
placeholder text and does not log in. With --select the page reads the folder itself.
--address tests a running installed copy instead of starting a server.
--relay tests a running relay (see the folder relay), which must allow the page https://127.0.0.1:8444.
"""
import asyncio
from contextlib import nullcontext
from copy import deepcopy
from pathlib import Path
import statistics
import sys

from playwright.async_api import async_playwright

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'local'))
from serve import DEFAULT, Gateway, arguments, serve


def track_connections():
    """Return a function that abruptly cuts the open game connection, from any thread."""
    current=[]
    handle=Gateway.handle
    async def tracked(self,ws):
        current[:]=[(asyncio.get_running_loop(),ws)]
        await handle(self,ws)
    Gateway.handle=tracked
    def cut():
        loop,ws=current[0]
        loop.call_soon_threadsafe(ws.transport.abort)
    return cut


async def drive(address,pin,seconds,account,password,enter,play,gpu=False,cut=None,leave=False,character='tester',cycles=1,engine='chromium',models=False,folder=None,crowd=0,query=''):
    output=ROOT/'build/login'
    output.mkdir(parents=True,exist_ok=True)
    async with async_playwright() as playwright:
        # Tests are silent.
        options=dict(firefox_user_prefs={'media.volume_scale':'0.0'}) if engine=='firefox' else dict(args=['--mute-audio'])
        if engine=='chromium' and pin: options['args'].append('--ignore-certificate-errors-spki-list='+pin)
        # The default headless shell draws in software; the full browser uses the graphics card.
        if gpu: options['channel']='chromium'
        browser=await getattr(playwright,engine).launch(**options)
        # Only Chromium can trust a single certificate; the page is on this machine.
        page=await browser.new_page(viewport={'width':1024,'height':768},ignore_https_errors=engine!='chromium' or not pin)
        print('browser:',engine,browser.version)
        page.on('console',lambda message:print('console:',message.text[:1500]))
        page.on('pageerror',lambda error:print('page error:',error))
        print('renderer:',await page.evaluate('''() => {
            const gl=document.createElement('canvas').getContext('webgl2');
            return gl.getParameter(gl.getExtension('WEBGL_debug_renderer_info')?.UNMASKED_RENDERER_WEBGL ?? gl.RENDERER);
        }'''))
        await page.goto(address+'/'+query)
        if folder:
            await page.locator('#folder').wait_for()
            await page.set_input_files('#folder input',folder)
        elif await page.locator('#start').is_visible(): await page.click('#start')
        for _ in range(seconds):
            await asyncio.sleep(1)
            state=await page.evaluate('({...client,measure:null,events:client.events.slice(-12)})')
            if state['error'] or state['frames']>120: break
        await page.screenshot(path=output/'start.png')
        if not state['error'] and state['frames']>120:
            canvas=await page.locator('#game canvas').bounding_box()
            async def click(x,y):
                await page.mouse.move(canvas['x']+x,canvas['y']+y)
                await asyncio.sleep(.5)
                await page.mouse.down()
                await asyncio.sleep(.2)
                await page.mouse.up()
                await asyncio.sleep(3)
            # OK in the age notice, then plain typing in the focused login field.
            await click(587,585)
            await page.screenshot(path=output/'login.png')
            await page.keyboard.type(account or 'browser',delay=120)
            await asyncio.sleep(1)
            # Tab moves to the password field, which must hide its text.
            await page.keyboard.press('Tab')
            await page.keyboard.type(password or 'secret',delay=120)
            await asyncio.sleep(1)
            await page.screenshot(path=output/'typed.png')
            if account:
                # Login, then OK in the server list, which leads to character selection.
                await click(611,554)
                await asyncio.sleep(4)
                await page.screenshot(path=output/'servers.png')
                await click(587,585)
                await asyncio.sleep(10)
                await page.screenshot(path=output/'characters.png')
                if enter:
                    # Game Start with the selected character.
                    await click(910,548)
                    for step in range(1,5):
                        await asyncio.sleep(10)
                        await page.screenshot(path=output/f'map-{step}.png')
                    # Walk to open ground on the right.
                    await click(690,400)
                    await asyncio.sleep(5)
                    await page.screenshot(path=output/'walked.png')
                    # Print Screen saves a JPEG of the game picture as a download.
                    async with page.expect_download(timeout=15000) as download:
                        await page.keyboard.press('PrintScreen')
                    saved=await download.value
                    await saved.save_as(output/'native-screenshot.jpg')
                    picture=(output/'native-screenshot.jpg').read_bytes()
                    print('native screenshot',saved.suggested_filename,len(picture))
                    assert picture[:3]==b'\xff\xd8\xff' and picture[-2:]==b'\xff\xd9'
                async def say(text,name,seconds):
                    await page.keyboard.type(text,delay=60)
                    await page.keyboard.press('Enter')
                    await asyncio.sleep(seconds)
                    await page.screenshot(path=output/f'{name}.png')
                if play or models or crowd:
                    # Enter opens the chat box, which then stays open after each message.
                    await page.keyboard.press('Enter')
                    await asyncio.sleep(1)
                if models:
                    # Every actor with a Granny model: a guild flag stands at alde_gld 220,184, the others are
                    # summoned. Guardians attack by themselves; a click would take the keyboard from the chat box.
                    await say('@warp alde_gld 218 181','model-flags',25)
                    await say('@warp pay_fild01 137 170','model-field',25)
                    # The server refuses to summon an Emperium, but lets a player look like one.
                    for name,show,hide in (('archer','@monster 1285 1','@killmonster2'),('knight','@monster 1286 1','@killmonster2'),
                                           ('soldier','@monster 1287 1','@killmonster2'),('emperium','@disguise 1288','@undisguise'),
                                           ('treasure','@monster 1324 1','@killmonster2')):
                        await say(show,f'model-{name}',2)
                        await asyncio.sleep(3)
                        await page.screenshot(path=output/f'model-{name}-later.png')
                        await say(hide,f'model-{name}-dead',2)
                        await asyncio.sleep(12)
                    await page.screenshot(path=output/'models-gone.png')
                if crowd:
                    # Plants never move, so every run draws the same crowd.
                    await say('@warp pay_fild01 137 170','crowd-empty',20)
                    async def sample():
                        count=await page.evaluate('client.measure(),client.stats.length')
                        await page.wait_for_function('count => client.stats.length>count',arg=count)
                        return asyncio.get_running_loop().time(),await page.evaluate('client.stats.at(-1)')
                    async def rate(label):
                        started,before=await sample()
                        await asyncio.sleep(20)
                        ended,after=await sample()
                        steps=after['steps']-before['steps']
                        time=(after['stepTime']-before['stepTime'])/steps
                        print(f"{label} frames per second {steps/(ended-started):.1f}, game time per frame {time:.2f} ms")
                        return time
                    await rate('empty')
                    await say(f'@monster 1078 {crowd}','crowd',10)
                    # Separate runs differ more than a plugin gains, so switch the plugins within this one.
                    times={'off':[],'on':[]}
                    for state in ('off','on','on','off')*2:
                        await say(f'/optimize {state}',f'crowd-{state}',3)
                        times[state].append(await rate(f'crowd, plugins {state},'))
                    print('crowd medians:',', '.join(f'plugins {state} {statistics.median(values):.2f} ms' for state,values in times.items()))
                    await page.screenshot(path=output/'crowd-later.png')
                    await say('@killmonster2','crowd-gone',3)
                if play:
                    await say('hello from the browser','chat',3)
                    # Administrator commands: another map with other assets, a monster beside the player, then back.
                    await say('@warp prontera 156 180','warped',25)
                    await say('@monster 1002 1','monster',4)
                    await say('@warp pay_fild01 137 170','returned',25)
                    await say('안녕하세요 café','korean',3)
                    # The server casts Blessing on the player; the effect ends by itself.
                    await say(f'@useskill 34 10 {character}','skill',1)
                    fades=await page.evaluate('client.fades')
                    await say('@warp pay_fild01 150 170','same-map',15)
                    print('fades before and after same-map warp',fades,await page.evaluate('client.fades'))
                    await say('@warp pay_fild01 137 170','same-map-back',15)
                    frames=await page.evaluate('client.frames')
                    await asyncio.sleep(10)
                    print('frames per second',(await page.evaluate('client.frames')-frames)/10)
                    # Plants never move or fight back, so clicking around the player attacks some of them.
                    await say('@monster 1078 20','plants',4)
                    for x,y in ((512,300),(570,330),(590,380),(570,430),(512,450),(455,430),(435,380),(455,330)):
                        await click(x,y)
                    await page.screenshot(path=output/'combat.png')
                    # Leave the last target alone long enough to finish the attack.
                    await asyncio.sleep(15)
                    await page.screenshot(path=output/'attacked.png')
                    # Character Select in the game menu, then back into the map.
                    await page.keyboard.press('Escape')
                    await asyncio.sleep(2)
                    await page.screenshot(path=output/'menu.png')
                    await click(517,511)
                    await asyncio.sleep(12)
                    await page.screenshot(path=output/'reselect.png')
                    await click(910,548)
                    await asyncio.sleep(20)
                    await page.screenshot(path=output/'reentered.png')
                    print('phases',await page.evaluate("client.events.filter(e => e.kind==='phase').map(e => e.phase)"))
                for _ in range(cycles if cut else 0):
                    await page.evaluate('client.measure()')
                    cut()
                    await asyncio.sleep(5)
                    await page.screenshot(path=output/'disconnected.png')
                    # OK in the disconnect message, then see where the client returns to.
                    await click(632,429)
                    await asyncio.sleep(8)
                    await page.screenshot(path=output/'after-disconnect.png')
                    # The same page must be able to log in and enter the map again.
                    await page.keyboard.type(account,delay=120)
                    await page.keyboard.press('Tab')
                    await page.keyboard.type(password,delay=120)
                    await click(611,554)
                    await asyncio.sleep(4)
                    await click(587,585)
                    await asyncio.sleep(10)
                    await click(910,548)
                    await asyncio.sleep(20)
                    await page.screenshot(path=output/'reconnected.png')
                    print('phases',await page.evaluate("client.events.filter(e => e.kind==='phase').map(e => e.phase)"))
                if cut:
                    await page.evaluate('client.measure()')
                    await asyncio.sleep(1)
                    print('stats in the map after each login',await page.evaluate('client.stats'))
                if leave:
                    # Exit to Windows runs the native shutdown; no frame may follow it.
                    # Escape toggles the menu, but first closes the chat input that --play leaves open.
                    for _ in range(2 if play or models or crowd else 1):
                        await page.keyboard.press('Escape')
                        await asyncio.sleep(2)
                    await page.screenshot(path=output/'exit-menu.png')
                    await click(517,581)
                    await asyncio.sleep(15)
                    await page.screenshot(path=output/'exited.png')
                    phases=await page.evaluate("client.events.filter(e => e.kind==='phase').map(e => e.phase)")
                    print('phases',phases)
                    assert phases[:5]==['capabilities','mount','renderer','ready','login'] and phases[-2:]==['stopping','stopped']
                    assert phases.count('disconnected')==(cycles if cut else 0)
                    stopped=await page.evaluate("client.events.filter(e => e.kind==='stopped')")
                    frames=await page.evaluate('client.frames')
                    await asyncio.sleep(2)
                    print('stopped',stopped,'later frames',await page.evaluate('client.frames')-frames)
                    assert len(stopped)==1 and stopped[0]['result']==0 and frames==await page.evaluate('client.frames')
            state=await page.evaluate('({...client,measure:null,events:client.events.slice(-12)})')
        await browser.close()
    print(state)
    return state


async def main():
    parser=arguments(__doc__)
    parser.add_argument('--seconds',type=int,default=180)
    parser.add_argument('--account')
    parser.add_argument('--password')
    parser.add_argument('--enter',action='store_true',help='also enter the map with the selected character')
    parser.add_argument('--play',action='store_true',help='with --enter, also chat and change maps; needs an administrator account')
    parser.add_argument('--models',action='store_true',help='with --enter, also show every Granny model; needs an administrator account')
    parser.add_argument('--gpu',action='store_true',help='draw with the graphics card in Chromium; Firefox always does')
    parser.add_argument('--disconnect',action='store_true',help='with --enter, cut the map connection at the end')
    parser.add_argument('--exit',action='store_true',help='with --enter, leave through the game menu at the end')
    parser.add_argument('--browser',choices=('chromium','firefox'),default='chromium')
    parser.add_argument('--cycles',type=int,default=1,help='with --disconnect, how many times to cut and log in again')
    parser.add_argument('--character',default='tester',help='name of the first character, for --play')
    parser.add_argument('--crowd',type=int,default=0,help='with --enter, summon this many plants (rAthena allows 100 by default) and print the frame rate; needs an administrator account')
    parser.add_argument('--query',default='',help='page options, such as ?ActorLookup=0 to turn a plugin off')
    parser.add_argument('--select',action='store_true',help='select the folder in the page instead of serving its files')
    parser.add_argument('--address',help='page of a running installed copy; implies --select')
    parser.add_argument('--relay',help='connect through this relay, such as ws://127.0.0.1:8787, to rAthena on this machine')
    options=parser.parse_args()
    if not options.content: parser.error('--content is needed')
    if options.address:
        if options.disconnect: parser.error('--disconnect needs the server started here')
        options.select=True
    config,port=None,0
    if options.relay:
        if options.address or options.disconnect: parser.error('--relay does not work with --address or --disconnect')
        config,port=deepcopy(DEFAULT),8444
        config['relay']={'address':options.relay,'server':'127.0.0.1'}
        # The page's own gateway must not be able to help.
        config['game'].update(login=1,character=2,map=3)
    if options.gpu and options.browser!='chromium': parser.error('--gpu is for Chromium')
    if options.exit and not options.enter: parser.error('--exit needs --enter')
    if options.disconnect and not options.enter: parser.error('--disconnect needs --enter')
    cut=track_connections() if options.disconnect else None
    if (options.play or options.models or options.crowd) and not options.enter: parser.error('--play, --models and --crowd need --enter')
    if bool(options.account)!=bool(options.password): parser.error('--account and --password go together')
    async with nullcontext((options.address,'')) if options.address else serve(None if options.select else options.content,options.font,port,config) as (address,pin):
        # Playwright needs a loop with subprocess support, unlike the server's.
        state=await asyncio.to_thread(asyncio.run,drive(address,pin,options.seconds,options.account,options.password,options.enter,options.play,options.gpu,cut,options.exit,options.character,options.cycles,options.browser,options.models,options.content if options.select else None,options.crowd,options.query))
    assert not state['error'] and state['frames']>120


if __name__=='__main__':
    with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner: runner.run(main())
