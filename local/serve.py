"""Serve the web game and connect its players to the game server.

    python local/serve.py

server.json, written by install.py, names the game server, the page's address and the plugins that
are on. Without it the page is https://127.0.0.1:8443 and the game server runs on this machine.
Players select their own client folder in the page; its files are never sent here. When server.json
names a client folder in data.folder, players without one get its files from this server instead.
--content is for tests on this machine: the server then reads the folder in place.
"""
import argparse
import asyncio
import base64
import errno
from contextlib import asynccontextmanager
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import gzip
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import select
import selectors
import ssl
import sys
import tempfile
import threading
import time
from urllib.parse import urlsplit

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from websockets.datastructures import Headers
from websockets.http11 import Response

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from gateway.stream import COOKIE, HIGH, HOST, Gateway, Route
from local import release
from local.release import PAGES

CONFIG=ROOT/'server.json'
# page.address is empty for a page on this machine only. page.proxy means that a web server in front
# provides HTTPS. Without a proxy or certificate files, a certificate is made at every start.
# plugins says which are on, settings holds their changed settings: {"Zoom":{"Factor":2}}.
# relay.address is a relay from the folder relay, such as wss://relay.example.com. Players then connect through it to
# relay.server, or to the server in the page's address (?server=ro.example.com), and game is not used. A relay.server such as
# wss://play.example.com is a Cloudflare Tunnel and needs no relay.address.
DEFAULT={'game':{'host':HOST,'login':6900,'character':6121,'map':5121},
         'page':{'address':'','listen':HOST,'port':8443,'proxy':False,'certificate':'','key':''},
         'relay':{'address':'','server':''},'data':{'folder':''},'plugins':{},'settings':{},'font':'','art':release.ART}
# The pictures the landing page can use from the folder in art. Each one is optional. Without a folder the page is plain.
# scene.html is an animated background; its layers are the WebP files in the folder scene, and its 3D model the .bin file there.
ART={'background.webp':'image/webp','phone.webp':'image/webp','logo.webp':'image/webp','crest.webp':'image/webp','icon.png':'image/png','scene.html':'text/html; charset=utf-8'}
SESSION=12*3600
PLAYERS=1000
# A slow connection needs this long to download the client.
DOWNLOAD=300


class Selector(selectors.SelectSelector):
    """Windows can wait for only 512 sockets at once, and 255 players need more: ask in groups."""
    def _select(self,readers,writers,_,timeout=None):
        sockets=list(readers|writers)
        if len(sockets)<=500: return super()._select(readers,writers,_,timeout)
        groups=[set(sockets[i:i+500]) for i in range(0,len(sockets),500)]
        end=None if timeout is None else time.monotonic()+timeout
        while True:
            ready,writable=[],[]
            for group in groups:
                # Windows reports a failed connection as an exception, as the base class does.
                r,w,x=select.select(readers&group,writers&group,writers&group,0)
                ready+=r
                writable+=w+x
            if ready or writable or end is not None and time.monotonic()>=end: return ready,writable,[]
            time.sleep(.005)


def new_loop():
    if sys.platform=='win32':
        # Windows Proactor sockets can raise WSAECONNRESET on HTTP disconnect.
        return asyncio.SelectorEventLoop(Selector())
    import resource
    # Each player needs two open files, and the usual limit is 1,024.
    now,most=resource.getrlimit(resource.RLIMIT_NOFILE)
    wanted=65536 if most==resource.RLIM_INFINITY else min(65536,most)
    if now!=resource.RLIM_INFINITY and now<wanted: resource.setrlimit(resource.RLIMIT_NOFILE,(wanted,most))
    return asyncio.SelectorEventLoop()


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


def page(body,mime): return body,gzip.compress(body,6),'"'+hashlib.sha256(body).hexdigest()[:32]+'"',mime


class Files:
    """The page's files, compressed once and read again when they change."""
    def __init__(self,font,art=None):
        self.art=[name for name in ART if art and (art/name).is_file()]
        self.paths={'/font':(font,'font/ttf'),**{f'/art/{name}':(art/name,ART[name]) for name in self.art}}
        if 'scene.html' in self.art: self.paths.update({f'/art/scene/{file.name}':(file,mime) for kind,mime in (('webp','image/webp'),('bin','application/octet-stream')) for file in (art/'scene').glob(f'*.{kind}')})
        self.versions={} # The current version and the one before it: {id: {name: page}}, all in memory.
        self.version=None
        self.lock=threading.Lock()
        self.cache={}
        if release.current(ROOT): self.update()
        else: self.paths.update({path:(ROOT/name,mime) for path,(name,mime) in PAGES.items()})
        for path in self.paths: self.get(path)

    def update(self):
        """Follow current.json, so an update needs no restart. Slow for a new version."""
        with self.lock:
            now=release.current(ROOT)
            if not now or now['version']==self.version: return
            version=now['version']
            try:
                if version not in self.versions:
                    contents=release.verify(ROOT,version)
                    types={path[1:]:mime for path,(_,mime) in PAGES.items()}
                    self.versions[version]={name:page(body,types.get(name,'')) for name,body in contents.items()}
            except (ValueError,OSError) as error:
                if not self.version: raise
                print(f'{error}; new players still get {self.version}',flush=True)
                return
            kept=(version,self.version)
            self.version=version
            self.versions={name:pages for name,pages in self.versions.items() if name in kept}

    def base(self): return f'/v/{self.version}/' if self.version else '/'

    def text(self,name):
        """A file for the server itself."""
        return (self.versions[self.version][name][0] if self.version else release.files(ROOT)[name].read_bytes()).decode()

    def find(self,path):
        """The page at this address, or None."""
        if path in self.paths: return self.get(path)
        parts=path.split('/')
        if len(parts)!=4 or parts[1]!='v' or '/'+parts[3] not in PAGES: return None
        return self.versions.get(parts[2],{}).get(parts[3])

    def get(self,path):
        file,mime=self.paths[path]
        changed=file.stat().st_mtime_ns
        if path not in self.cache or self.cache[path][0]!=changed:
            self.cache[path]=changed,page(file.read_bytes(),mime)
        return self.cache[path][1]


@asynccontextmanager
async def serve(folder,font,port=0,config=None):
    """Run the server. Yields the page address and the pin of a certificate made here."""
    config=config or DEFAULT
    game,page=config['game'],config['page']
    if folder and page['address']: raise ValueError('--content works only for a page on this machine')
    gateway=Gateway({phase:Route(phase,game[phase],game['host']) for phase in ('login','character','map')},SESSION,PLAYERS)
    authorize=gateway.authorize
    address=page['address']
    pages=Files(font,ROOT/config['art'] if config['art'] else None)
    ready={} # The first page of the current version.
    files=data=None
    if config['data']['folder'] and not folder:
        from local.data import Changed, Data
        data=await asyncio.to_thread(Data,Path(config['data']['folder']))
    if folder:
        from local.content import Content, content_server
        files=content_server(Content(folder),lambda:address)

    def token(request):
        cookies=[part.strip().partition('=') for header in request.headers.get_all('Cookie') for part in header.split(';')]
        return next((value for name,_,value in cookies if name==COOKIE),'')

    async def route(ws,request,phase):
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
            current,cookie=gateway.issue(SESSION,gateway.client(ws,request))
            extra=[('Set-Cookie',cookie)]
        return gateway.grant(current,phase,phase).encode(),extra

    def index():
        if pages.version in ready: return ready[pages.version]
        found=json.loads(pages.text(release.PLUGINS))
        values={'base':pages.base(),'font':'/font','art':' '.join(name.partition('.')[0] for name in pages.art),
                'icon':'/art/icon.png' if 'icon.png' in pages.art else 'data:,','preview':'','content':f'http://{HOST}:{files.server_port}' if files else '','choose':'' if files else 'yes','stream':'yes' if data else '',
                'ports':json.dumps({str(game[phase]):phase for phase in ('character','map')}),
                'relay':json.dumps(config['relay']) if any(config['relay'].values()) else '',
                'plugins':json.dumps(release.choices(found,config['plugins'],config['settings']))}
        text=release.fill(pages.text(release.INDEX),values)
        if pages.version:
            ready.clear()
            ready[pages.version]=text.encode()
        return text.encode()

    async def respond(ws,request,response):
        path=request.path.partition('?')[0]
        extra,status,mime=[('Cache-Control','no-store')],200,'text/plain'
        if not gateway.client(ws,request): status,body=500,b'The web server in front must send X-Forwarded-For; see the README.\n'
        elif path.startswith('/game/'): return await authorize(ws,request,response)
        elif request.headers.get('Host')!=urlsplit(address).netloc: status,body=403,b''
        elif path.startswith('/route/'):
            try:
                body,cookie=await route(ws,request,path[7:])
                extra+=cookie
            except (ValueError,RuntimeError): status,body=403,b''
        elif data and path.startswith('/data/'):
            # Only the game itself may ask, not another website.
            if request.headers.get('Sec-Fetch-Site')!='same-origin': status,body=403,b''
            else:
                try:
                    body,packed=(await asyncio.to_thread(data.listing),True) if path=='/data/index' else await asyncio.to_thread(data.answer,path[6:])
                    mime='application/octet-stream'
                    if packed: extra.append(('Content-Encoding','gzip'))
                except Changed: status,body=409,b''
                except (ValueError,OSError): status,body=404,b''
        elif path=='/':
            await asyncio.to_thread(pages.update)
            body,mime=index(),'text/html; charset=utf-8'
            extra.append(('Content-Security-Policy',"frame-ancestors 'none'; base-uri 'none'; object-src 'none'"))
        elif found:=pages.find(path):
            body,packed,tag,mime=found
            # A version's files never change under their address.
            extra=[('Cache-Control','public, max-age=31536000, immutable' if path.startswith('/v/') else 'no-cache'),('ETag',tag),('Vary','Accept-Encoding')]
            if request.headers.get('If-None-Match')==tag: status,body=304,b''
            elif 'gzip' in request.headers.get('Accept-Encoding',''):
                body=packed
                extra.append(('Content-Encoding','gzip'))
        else: status,body=404,b''
        headers=Headers([('Content-Type',mime),('Content-Length',str(len(body))),
                         ('X-Content-Type-Options','nosniff'),('Connection','close'),*extra])
        if len(body)>HIGH:
            await ws.download(Response(status,'',headers),body)
            body=b'' # Already sent; the library still wants an answer.
        return Response(status,'',headers,body)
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
    try:
        with asyncio.Runner(loop_factory=new_loop) as runner: runner.run(main())
    except KeyboardInterrupt: pass
    except OSError as error:
        if error.errno not in (errno.EADDRINUSE,errno.EACCES): raise
        raise SystemExit('Cannot start: the port is already in use, perhaps by another copy of the game, or not allowed. Close the other copy or choose another port.')
