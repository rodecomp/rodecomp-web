"""One disposable controller, browser session and synthetic TCP peer. No real credentials."""
import asyncio
import base64
import hashlib
from pathlib import Path
import ssl
import subprocess
import sys
import tempfile
from playwright.async_api import async_playwright
from websockets.http11 import Response
from websockets.datastructures import Headers

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from gateway.stream import Gateway, Route, HOST


async def test():
    seen=[]
    async def peer(reader,writer):
        pair=await reader.readexactly(2)
        seen.append(pair)
        packet=bytes([0x87,1,1,2,3,pair[0]])
        writer.write(packet[:1]); await writer.drain()
        await asyncio.sleep(.04)
        writer.write(packet[1:]+packet*3); await writer.drain()
        writer.close(); await writer.wait_closed()

    server=await asyncio.start_server(peer,HOST,0)
    port=server.sockets[0].getsockname()[1]
    phases=['login','character','map','map']
    gateway=Gateway({name:Route(name,port) for name in set(phases)})
    token,cookie=gateway.issue()
    root=ROOT/'build/gateway'
    assets={'/browser.mjs':Path(__file__).with_suffix('.mjs'),'/stream.mjs':ROOT/'gateway/worker.mjs',
            '/parser.mjs':root/'parser.mjs','/parser.wasm':root/'parser.wasm'}
    authorize=gateway.authorize
    async def serve_fixture(ws,request,response):
        path=request.path
        if path not in assets and path!='/': return await authorize(ws,request,response)
        body=assets[path].read_bytes() if path!='/' else b'<!doctype html><title>Controlled transport</title>'
        mime='text/html' if path=='/' else 'application/wasm' if path.endswith('wasm') else 'text/javascript'
        headers=Headers([('Content-Type',mime),('Content-Length',str(len(body))),('Cache-Control','no-store'),('Connection','close')])
        if path=='/': headers['Set-Cookie']=cookie
        return Response(200,'OK',headers,body)
    gateway.authorize=serve_fixture
    tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    with tempfile.TemporaryDirectory() as tmp:
        key,cert=Path(tmp)/'key.pem',Path(tmp)/'cert.pem'
        subprocess.run(['openssl','req','-newkey','rsa:2048','-nodes','-x509','-days','1','-subj','/CN=localhost',
                        '-addext','subjectAltName=IP:127.0.0.1','-keyout',key,'-out',cert],check=True,capture_output=True)
        tls.load_cert_chain(cert,key)
        public=subprocess.check_output(['openssl','x509','-in',cert,'-pubkey','-noout'])
        der=subprocess.check_output(['openssl','pkey','-pubin','-outform','DER'],input=public)
        pin=base64.b64encode(hashlib.sha256(der).digest()).decode()
    async with server, await gateway.start(tls) as wss:
        async def run_browser():
            async with async_playwright() as pw:
                await drive(pw,wss.sockets[0].getsockname()[1],pin,phases,grant)
        loop=asyncio.get_running_loop()
        async def grant(phase):
            async def issue_route(): return gateway.grant(token,phase,phase)
            return await asyncio.wrap_future(asyncio.run_coroutine_threadsafe(issue_route(),loop))
        await asyncio.to_thread(asyncio.run,run_browser())
        assert seen==[bytes([i,37]) for i in range(1,5)]
        print('PASS: HTTPS cookie, four WSS generations, TCP handoff, 16 parsed packets and four orderly EOFs')


async def drive(pw,port,pin,phases,grant):
        browser=await pw.chromium.launch(args=['--ignore-certificate-errors-spki-list='+pin])
        try:
            page=await browser.new_page()
            await page.goto(f'https://{HOST}:{port}/')
            assert await page.evaluate('document.cookie')==''
            assert any(c['httpOnly'] and c['secure'] for c in await page.context.cookies()), 'Missing controlled cookie'
            await page.evaluate('''() => new Promise((resolve,reject)=>{
                window.client=new Worker('/browser.mjs',{type:'module'});
                client.onerror=e=>reject(Error(e.message));
                client.onmessage=e=>e.data==='ready'?resolve():reject(Error('not ready'));
            })''')
            for i,phase in enumerate(phases,1):
                route=await grant(phase)
                result=await page.evaluate('''m => new Promise((resolve,reject)=>{
                    const timer=setTimeout(()=>reject(Error('worker deadline')),8000);
                    client.onmessage=e=>{clearTimeout(timer);resolve(e.data);};
                    client.onerror=e=>reject(Error(e.message));client.postMessage(m);
                })''',dict(route=route,serial=i))
                assert result.get('count')==4 and result['generation']==i and result['ticks']>1 and result['terminal']=='eof',result
        finally: await browser.close()


if __name__=='__main__':
    # Windows Proactor socket shutdown can raise WSAECONNRESET on HTTP disconnect.
    # Playwright still uses its own subprocess-capable loop in the browser thread.
    with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner:
        runner.run(test())
