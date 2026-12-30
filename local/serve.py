"""Serve the web game and connect its players to the game server.

    python local/serve.py

server.json, written by install.py, names the game server, the page's address and the plugins that
are on. Without it the page is https://127.0.0.1:8443 and the game server runs on this machine.
Players select their own client folder in the page; its files are never sent here. --content is for
tests on this machine: the server then reads the folder in place.
"""
import argparse
import asyncio
import base64
from contextlib import asynccontextmanager
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import gzip
import hashlib
from html import escape
import ipaddress
import json
import os
from pathlib import Path
import ssl
import sys
import tempfile
import threading
from urllib.parse import urlsplit

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from websockets.datastructures import Headers
from websockets.http11 import Response

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from gateway.stream import COOKIE, HOST, Gateway, Route

CONFIG=ROOT/'server.json'
# page.address is empty for a page on this machine only. page.proxy means that a web server in front
# provides HTTPS. Without a proxy or certificate files, a certificate is made at every start.
# plugins says which are on, settings holds their changed settings: {"Zoom":{"Factor":2}}.
DEFAULT={'game':{'host':HOST,'login':6900,'character':6121,'map':5121},
         'page':{'address':'','listen':HOST,'port':8443,'proxy':False,'certificate':'','key':''},
         'plugins':{},'settings':{},'font':''}
SESSION=12*3600
PLAYERS=1000
# A slow connection needs this long to download the client.
DOWNLOAD=300
PAGES={'/shell.js':('local/shell.js','text/javascript'),
       '/client.js':('local/client.js','text/javascript'),
       '/files.js':('local/files.js','text/javascript'),
       '/choose.js':('local/choose.js','text/javascript'),
       '/folder.js':('local/folder.js','text/javascript'),
       '/replaced.json':('local/replaced.json','application/json'),
       '/archive.mjs':('build/modes/archive.mjs','text/javascript'),
       '/modes.js':('build/modes/modes.js','text/javascript'),
       '/modes.wasm':('build/modes/modes.wasm','application/wasm'),
       '/stream.js':('gateway/worker.mjs','text/javascript'),
       '/text.js':('platform/text/text.js','text/javascript'),
       '/media.js':('platform/media/media.js','text/javascript'),
       '/window-settings.js':('platform/input/window-settings.js','text/javascript')}
INDEX='local/index.html'
# The plugins linked into the client. The ones that make it faster are on unless server.json says otherwise.
PLUGINS='build/modes/plugins/manifests.json'


def load_config(path=CONFIG):
    """The defaults, with the file's values over them."""
    config=deepcopy(DEFAULT)
    if path.is_file():
        for key,value in json.loads(path.read_text(encoding='utf-8')).items():
            if key not in config: raise ValueError(f'{path.name}: unknown setting {key}')
            if isinstance(value,dict): config[key].update(value)
            else: config[key]=value
    return config


def certificate(name,folder):
    """A key for this run only. Returns its TLS context and the pin a test browser can trust."""
    key=ec.generate_private_key(ec.SECP256R1())
    try: subject=x509.IPAddress(ipaddress.ip_address(name))
    except ValueError: subject=x509.DNSName(name)
    issuer=x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME,'rodecomp-web')])
    now=datetime.now(timezone.utc)
    signed=(x509.CertificateBuilder().subject_name(issuer).issuer_name(issuer).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now-timedelta(days=1)).not_valid_after(now+timedelta(days=30))
            .add_extension(x509.SubjectAlternativeName([subject]),False).sign(key,hashes.SHA256()))
    file=folder/'certificate.pem'
    file.write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption())
                     +signed.public_bytes(serialization.Encoding.PEM))
    tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.load_cert_chain(file)
    public=key.public_key().public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo)
    return tls,base64.b64encode(hashlib.sha256(public).digest()).decode()


class Files:
    """The page's files, compressed once and read again when they change."""
    def __init__(self,font):
        self.paths={path:(ROOT/name,mime) for path,(name,mime) in PAGES.items()}
        self.paths['/font']=(font,'font/ttf')
        self.cache={}
        for path in self.paths: self.get(path)

    def get(self,path):
        file,mime=self.paths[path]
        changed=file.stat().st_mtime_ns
        if path not in self.cache or self.cache[path][0]!=changed:
            body=file.read_bytes()
            self.cache[path]=changed,body,gzip.compress(body,6),'"'+hashlib.sha256(body).hexdigest()[:32]+'"',mime
        return self.cache[path][1:]


@asynccontextmanager
async def serve(folder,font,port=0,config=None):
    """Run the server. Yields the page address and the pin of a certificate made here."""
    config=config or DEFAULT
    game,page=config['game'],config['page']
    if folder and page['address']: raise ValueError('--content works only for a page on this machine')
    gateway=Gateway({phase:Route(phase,game[phase],game['host']) for phase in ('login','character','map')},SESSION,PLAYERS)
    authorize=gateway.authorize
    address=page['address']
    pages=Files(font)
    files=None
    if folder:
        from local.content import Content, content_server
        files=content_server(Content(folder),lambda:address)

    def token(request):
        cookies=[part.strip().partition('=') for header in request.headers.get_all('Cookie') for part in header.split(';')]
        return next((value for name,_,value in cookies if name==COOKIE),'')

    async def route(request,phase):
        """Grant the next connection. Each login starts a new session."""
        if request.headers.get('Sec-Fetch-Site')!='same-origin' or phase not in gateway.routes: raise ValueError('route denied')
        current=token(request)
        # The client opens the next connection right after closing the previous one.
        for _ in range(60):
            if current not in gateway.sessions or not gateway.sessions[current].busy: break
            await asyncio.sleep(.05)
        extra=[]
        if phase=='login':
            gateway.sessions.pop(current,None)
            current,cookie=gateway.issue(SESSION)
            extra=[('Set-Cookie',cookie)]
        return gateway.grant(current,phase,phase).encode(),extra

    def index():
        linked=json.loads((ROOT/PLUGINS).read_text(encoding='utf-8'))['plugins']
        def plugin(name,manifest):
            changed=config['settings'].get(name,{})
            return {'on':config['plugins'].get(name,manifest['category']=='Performance'),
                    'settings':{key:changed.get(key,setting['default']) for key,setting in manifest.get('settings',{}).items()}}
        values={'content':f'http://{HOST}:{files.server_port}' if files else '','choose':'' if files else 'yes',
                'ports':json.dumps({str(game[phase]):phase for phase in ('character','map')}),
                'plugins':json.dumps({name:plugin(name,manifest) for name,manifest in linked.items()})}
        text=(ROOT/INDEX).read_text(encoding='utf-8')
        for name,value in values.items(): text=text.replace('{{'+name+'}}',escape(value))
        return text.encode()

    async def respond(ws,request,response):
        path=request.path.partition('?')[0]
        if path.startswith('/game/'): return await authorize(ws,request,response)
        extra,status,mime=[('Cache-Control','no-store')],200,'text/plain'
        if request.headers.get('Host')!=urlsplit(address).netloc: status,body=403,b''
        elif path.startswith('/route/'):
            try:
                body,cookie=await route(request,path[7:])
                extra+=cookie
            except (ValueError,RuntimeError): status,body=403,b''
        elif path=='/': body,mime=index(),'text/html; charset=utf-8'
        elif path in pages.paths:
            body,packed,tag,mime=pages.get(path)
            extra=[('Cache-Control','no-cache'),('ETag',tag),('Vary','Accept-Encoding')]
            if request.headers.get('If-None-Match')==tag: status,body=304,b''
            elif 'gzip' in request.headers.get('Accept-Encoding',''):
                body=packed
                extra.append(('Content-Encoding','gzip'))
        else: status,body=404,b''
        return Response(status,'',Headers([('Content-Type',mime),('Content-Length',str(len(body))),
                                           ('X-Content-Type-Options','nosniff'),('Connection','close'),*extra]),body)
    gateway.authorize=respond
    tls,pin=None,''
    if page['certificate']:
        tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(ROOT/page['certificate'],ROOT/page['key'])
    elif not page['proxy']:
        with tempfile.TemporaryDirectory() as temp: tls,pin=certificate(urlsplit(address).hostname or HOST,Path(temp))
    async with await gateway.start(tls,port,page['listen'],urlsplit(address).netloc or None,DOWNLOAD) as server:
        address=address or f'https://{HOST}:{server.sockets[0].getsockname()[1]}'
        if files: threading.Thread(target=files.serve_forever,daemon=True).start()
        try: yield address,pin
        finally:
            if files:
                files.shutdown()
                files.server_close()


def korean_font():
    """The system's font with Korean characters, or None."""
    places=(Path(os.environ.get('SystemRoot','/'))/'Fonts/malgun.ttf',Path('/usr/share/fonts/truetype/nanum/NanumGothic.ttf'))
    return next((path for path in places if path.is_file()),None)


def arguments(description,font=None):
    parser=argparse.ArgumentParser(description=description,formatter_class=argparse.RawDescriptionHelpFormatter)
    font=font or korean_font()
    parser.add_argument('--content',type=Path,help='for tests: client folder with DATA.INI and its archives; without it the page asks')
    parser.add_argument('--font',type=Path,default=font,required=font is None,help='TrueType font with Korean characters; found by itself on Windows and with fonts-nanum on Debian or Ubuntu')
    return parser


async def main():
    config=load_config()
    parser=arguments(__doc__,ROOT/config['font'] if config['font'] else None)
    parser.add_argument('--port',type=int,default=config['page']['port'])
    options=parser.parse_args()
    async with serve(options.content,options.font,options.port,config) as (address,pin):
        print(f"{address}/  ({'accept the certificate warning; ' if pin else ''}Ctrl+C stops)",flush=True)
        await asyncio.Event().wait()


if __name__=='__main__':
    # Windows Proactor sockets can raise WSAECONNRESET on HTTP disconnect.
    try:
        with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner: runner.run(main())
    except KeyboardInterrupt: pass
