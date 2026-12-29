"""Local-only version switching test. Not a promotion or distribution grant."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import json
import shutil
import tempfile
import asyncio
import ssl
import subprocess
import sys
from contextlib import contextmanager
from concurrent.futures import Future
from websockets.sync.client import connect

from playwright.sync_api import sync_playwright, expect
import update
from sandbox import BUILD, ROOT, snapshot
from https_viewer import MIME
sys.path.insert(0,str(ROOT))
from gateway.stream import Gateway, Route, HOST, PROTOCOL


@contextmanager
def live_session(root):
    pem,key=root/'local.pem',root/'local.key'
    subprocess.run(['openssl','req','-newkey','rsa:2048','-nodes','-x509','-days','1','-subj','/CN=localhost',
                    '-addext','subjectAltName=IP:127.0.0.1','-keyout',key,'-out',pem],check=True,capture_output=True)
    tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.load_cert_chain(pem,key)
    ready=Future()
    async def echo(reader,writer):
        try:
            while chunk:=await reader.read(1024):
                writer.write(chunk)
                await writer.drain()
        finally: writer.close()
    async def serve():
        stop=asyncio.Event()
        async with await asyncio.start_server(echo,HOST,0) as tcp:
            gateway=Gateway({'fixture':Route('login',tcp.sockets[0].getsockname()[1])})
            token,cookie=gateway.issue()
            route=gateway.grant(token,'login','fixture')
            async with await gateway.start(tls) as wss:
                ready.set_result((asyncio.get_running_loop(),stop,wss.sockets[0].getsockname()[1],cookie.split(';')[0],route))
                await stop.wait()
    thread=Thread(target=asyncio.run,args=(serve(),),daemon=True)
    thread.start()
    loop,stop,port,cookie,route=ready.result(timeout=10)
    try:
        with connect(f'wss://{HOST}:{port}/game/v1/{route}',ssl=ssl.create_default_context(cafile=str(pem)),
                     origin=f'https://{HOST}:{port}',additional_headers={'Cookie':cookie},subprotocols=[PROTOCOL]) as socket:
            def check(data):
                socket.send(data)
                if socket.recv(timeout=5)!=data: raise RuntimeError('Lost session continuity')
            yield check
    finally:
        loop.call_soon_threadsafe(stop.set)
        thread.join(timeout=10)
        if thread.is_alive(): raise RuntimeError('Gateway did not stop')


def stage(store, name, previous):
    root=store/name
    payload=root/'payload'
    shutil.copytree(BUILD/'viewer',payload/'client')
    shutil.copytree(BUILD/'fixtures/probe-v1',payload/'assets')
    shutil.copytree(ROOT/'gateway',payload/'gateway',ignore=shutil.ignore_patterns('__pycache__'))
    # Distinct candidate metadata; no changes to executable code or test results.
    (root/'verification').mkdir()
    (root/'verification/scenario.json').write_bytes(update.encode(dict(scenario=name,scope='temporary offline rehearsal')))
    lock=update.load(ROOT/'upstream.lock')
    lock.update(previous=previous,assets=update.assets(payload/'assets'),payload=update.files(payload),
                verification=update.files(root/'verification'),pointers=update.pointers(lock))
    data=update.encode(lock)
    key=update.digest(data)
    (root/'release.lock').write_bytes(data)
    root.rename(store/'versions'/key)
    return key


def main():
    pins=snapshot()
    with tempfile.TemporaryDirectory(dir=BUILD) as tmp,sync_playwright() as pw:
        store=Path(tmp)
        (store/'versions').mkdir()
        first=stage(store,'baseline',None)
        second=stage(store,'candidate',first)
        broken=stage(store,'broken',first)
        (store/'versions'/broken/'payload/assets/data/probe.gnd').unlink()
        update.switch(store,None,first)
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path=='/':
                    self.send_response(302)
                    self.send_header('Location','/'+update.active(store)+'/index.html')
                    self.send_header('Cache-Control','no-store')
                    self.end_headers();return
                parts=self.path.split('/')
                if len(parts)!=3 or parts[1] not in (first,second): return self.send_error(404)
                folder=store/'versions'/parts[1]/'payload/client'
                if parts[2] not in {f.name for f in folder.iterdir()}: return self.send_error(404)
                file=folder/parts[2]
                data=file.read_bytes()
                self.send_response(200)
                self.send_header('Content-Type',MIME[file.suffix])
                self.send_header('Content-Length',str(len(data)))
                self.end_headers();self.wfile.write(data)
        with live_session(store) as echo, ThreadingHTTPServer(('127.0.0.1',0),Handler) as server:
            Thread(target=server.serve_forever,daemon=True).start()
            browser=pw.chromium.launch(args=['--enable-unsafe-swiftshader'])
            try:
                url=f'http://127.0.0.1:{server.server_port}/'
                def enter(key):
                    page=browser.new_page(viewport={'width':720,'height':540})
                    page.goto(url)
                    assert page.url==url+key+'/index.html'
                    page.wait_for_selector('[data-state=ready]')
                    page.locator('#picker').set_input_files(store/'versions'/key/'payload/assets')
                    page.wait_for_selector('[data-state=loaded]')
                    expect(page.locator('#metrics')).to_contain_text('"loads": 1,')
                    return page
                old=enter(first)
                echo(b'baseline')
                try: update.switch(store,first,broken)
                except ValueError as exc:
                    if 'incomplete release' not in str(exc): raise
                else: raise AssertionError('Promoted corrupt payload')
                assert update.active(store)==first
                echo(b'failed candidate')
                update.switch(store,first,second)
                new=enter(second)
                echo(b'candidate')
                update.rollback(store,first)
                fresh=enter(first)
                echo(b'rollback')
                for key,page in [(first,old),(second,new),(first,fresh)]:
                    assert page.url==url+key+'/index.html'
                    page.click('#mode')
                    expect(page.locator('#metrics')).to_contain_text('"mode": "sprite"')
                    assert page.evaluate('performance.getEntriesByType("navigation")[0].type')=='navigate'
                    assert update.version(store,key)['pointers']['game']==pins['game']['commit']
                proof=dict(scope='loopback offline viewer only',previous=first,candidate=second,
                           afterRollback=update.active(store),browser=browser.version,activeViewers=3,liveWssExchanges=4)
                (BUILD/'rollback-evidence.json').write_text(json.dumps(proof,indent=2))
                print('PASS: incomplete candidate blocked, both viewer generations responsive, fresh session restored')
            finally:
                browser.close();server.shutdown()


if __name__=='__main__': main()
