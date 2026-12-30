"""Update and roll back an installed copy while a game connection stays open.

    python tests/client/versions.py

Uses the built client, a copy installed in build/ and a local echo server in place of a game server.
"""
import asyncio
import json
from pathlib import Path
import shutil
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import re

from websockets.asyncio.client import connect

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from gateway.stream import PROTOCOL
from local import release

TLS=ssl._create_unverified_context()


def get(address,path,**headers):
    """(status, headers, body) of one page."""
    try: answer=urllib.request.urlopen(urllib.request.Request(address+path,headers=headers),context=TLS)
    except urllib.error.HTTPError as error: answer=error
    with answer: return answer.status,answer.headers,answer.read()


async def rehearse(temp):
    source,folder=temp/'source',temp/'installed'
    # A source of its own, so the test can change files.
    for path in release.files(ROOT).values():
        copy=source/path.relative_to(ROOT)
        copy.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(path,copy)
    for name in ('local/serve.py','local/release.py','gateway/stream.py'):
        (folder/name).parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(ROOT/name,folder/name)
    def change(text): (source/'local/choose.js').write_text((ROOT/'local/choose.js').read_text(encoding='utf-8')+f'// {text}\n',encoding='utf-8')

    ended=asyncio.Event()
    async def echo(reader,writer):
        while data:=await reader.read(1024):
            writer.write(data)
            await writer.drain()
        writer.close()
        await writer.wait_closed()
        ended.set()
    game=await asyncio.start_server(echo,'127.0.0.1',0)
    port=game.sockets[0].getsockname()[1]
    first=release.publish(source,folder)
    # The server only passes the font on, and a test machine may have none with Korean characters.
    (folder/'font.ttf').write_bytes(b'font')
    (folder/'server.json').write_text(json.dumps(dict(game=dict(login=port,character=port,map=port),page=dict(port=0),font='font.ttf')),encoding='utf-8')
    log=(temp/'serve.log').open('w+',encoding='utf-8')
    server=subprocess.Popen([sys.executable,'-B','-u','local/serve.py'],cwd=folder,stdout=log,stderr=subprocess.STDOUT)
    try:
        for _ in range(100):
            if found:=re.search(r'https://[\d.:]+',(temp/'serve.log').read_text(encoding='utf-8')): break
            assert server.poll() is None,(temp/'serve.log').read_text(encoding='utf-8')
            await asyncio.sleep(.1)
        address=found[0]
        page=lambda path,**headers: asyncio.to_thread(get,address,path,**headers)
        async def offered():
            body=(await page('/'))[2].decode()
            return re.search(r'src="/v/([0-9a-f]{16})/shell\.js"',body)[1]
        assert await offered()==first
        status,headers,route=await page('/route/login',**{'Sec-Fetch-Site':'same-origin'})
        assert status==200
        async with connect(f"{address.replace('https','wss')}/game/v1/{route.decode()}",ssl=TLS,origin=address,subprotocols=[PROTOCOL],
                           additional_headers={'Cookie':headers['Set-Cookie'].split(';')[0]}) as session:
            async def alive(text):
                await session.send(text)
                assert await asyncio.wait_for(session.recv(),5)==text,'the open connection was lost'
            await alive(b'first')

            change('second')
            second=release.publish(source,folder)
            slowest,opening=0,asyncio.create_task(offered())
            while not opening.done():
                started=time.perf_counter()
                await alive(b'during the update')
                slowest=max(slowest,time.perf_counter()-started)
                await asyncio.sleep(.01) # The gateway closes a connection above 1,024 messages a second.
            assert await opening==second!=first
            for version,text in ((first,False),(second,True)):
                status,headers,body=await page(f'/v/{version}/choose.js')
                assert status==200 and 'immutable' in headers['Cache-Control'] and (b'// second' in body)==text
                assert (await page(f'/v/{version}/modes.wasm'))[2]==(folder/'versions'/version/'modes.wasm').read_bytes()

            # A damaged version is refused, by the switch and by a server that is told to use it anyway.
            damaged='0'*16
            shutil.copytree(folder/'versions'/second,folder/'versions'/damaged)
            try: release.switch(folder,damaged,second)
            except ValueError: pass
            else: raise AssertionError('switched to a damaged version')
            assert release.current(folder)==dict(version=second,previous=first)
            (folder/'current.json').write_text(json.dumps(dict(version=damaged,previous=second)),encoding='utf-8')
            assert await offered()==second
            release.switch(folder,second,first)

            assert release.rollback(folder)==first and await offered()==first
            await alive(b'after the rollback')
            assert (await page(f'/v/{second}/client.js'))[0]==200

            change('third')
            third=release.publish(source,folder)
            assert await offered()==third
            assert {path.name for path in (folder/'versions').iterdir()}=={first,third}
            assert (await page(f'/v/{second}/client.js'))[0]==404 and (await page('/v/../server.json'))[0]==404
            assert (await page(f'/v/{third}/manifests.json'))[0]==404
            await alive(b'last')
        await asyncio.wait_for(ended.wait(),5)
        print(f'versions passed: two updates, a damaged version refused and a rollback, with one connection open; '
              f'slowest answer during an update {slowest*1000:.0f} ms')
    finally:
        server.terminate()
        server.wait(10)
        log.close()
        game.close()


if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=ROOT/'build',ignore_cleanup_errors=True) as temp: asyncio.run(rehearse(Path(temp)))
