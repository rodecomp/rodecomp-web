"""Serve the operator-approved test client to this machine and connect it to the local server.

    python local/serve.py [--content <client folder>]

Everything listens on 127.0.0.1. The page can only reach the fixed loopback game ports below,
through the gateway. Without --content the page asks for the client folder and reads it itself;
with it, this server reads the files in place and sends each one when the game opens it.
"""
import argparse
import asyncio
import base64
from contextlib import asynccontextmanager
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import ssl
import struct
import subprocess
import sys
import tempfile
import threading
import tomllib
from urllib.parse import unquote
import zlib

from websockets.datastructures import Headers
from websockets.http11 import Response

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from gateway.stream import COOKIE, HOST, Gateway, Route
from local.archive import SEALED, archive_keys, extract

PORTS={'login':6900,'character':6121,'map':5121}
SESSION=12*3600
PAGES={'/':('local/index.html','text/html; charset=utf-8'),
       '/shell.js':('local/shell.js','text/javascript'),
       '/client.js':('local/client.js','text/javascript'),
       '/files.js':('local/files.js','text/javascript'),
       '/choose.js':('local/choose.js','text/javascript'),
       '/folder.js':('local/folder.js','text/javascript'),
       '/replaced.json':('local/replaced.json','application/json'),
       '/archive.mjs':('build/modes/archive.mjs','text/javascript'),
       '/local.js':('build/modes/local.js','text/javascript'),
       '/local.wasm':('build/modes/local.wasm','application/wasm'),
       '/stream.js':('gateway/worker.mjs','text/javascript'),
       '/text.js':('platform/text/text.js','text/javascript'),
       '/media.js':('platform/media/media.js','text/javascript'),
       '/window-settings.js':('platform/input/window-settings.js','text/javascript')}
FOLDERS=('System','SystemEN','AI','data','BGM')
# The desktop CustomPaths plugin's settings, and the client files each one replaces.
REPLACED=json.loads((ROOT/'local/replaced.json').read_text(encoding='utf-8'))


def decode(name):
    """The client's own rule: CP949, else one character per byte."""
    try: return name.decode('cp949')
    except UnicodeDecodeError: return name.decode('latin-1')


def plugin(folder,name):
    """A desktop plugin's manifest, or None when the client folder does not use it."""
    path,disabled=folder/'plugins'/f'{name}.toml',folder/'plugins/disabled.txt'
    if not path.is_file() or disabled.is_file() and name in disabled.read_text(encoding='utf-8').split(): return None
    return tomllib.loads(path.read_text(encoding='utf-8'))


class Content:
    """Archive entries and loose files, by lower-case path. Later archives win.

    The client reads archives first. File choices the desktop plugins make are applied here.
    local/folder.js applies the same rules in the page. No folder means no files."""
    def __init__(self,folder):
        self.archive,self.loose={},{}
        if folder is None: return
        order=[]
        for line in (folder/'DATA.INI').read_text(encoding='latin-1').splitlines():
            number,_,name=line.partition('=')
            if name.strip() and number.strip().isdigit(): order.append((int(number),folder/name.strip()))
        for _,path in sorted(order,reverse=True): self.index(path)
        for name in FOLDERS:
            for path in (folder/name).rglob('*'):
                if path.is_file(): self.loose[path.relative_to(folder).as_posix().lower()]=path
        if plugin(folder,'ReadDataFolderFirst') is not None:
            for name in self.loose: self.archive.pop(name,None)
        for setting,options in (plugin(folder,'CustomPaths') or {}).get('settings',{}).items():
            wanted=options.get('value','').replace('\\','/').lower()
            if not wanted or setting not in REPLACED: continue
            # Script names have no extension.
            source=next((self.loose[name] for name in (wanted,wanted+'.lub',wanted+'.lua') if name in self.loose),None)
            if source is None: raise ValueError(f'CustomPaths {setting}: {wanted} is missing')
            for name in REPLACED[setting]:
                self.archive.pop(name,None)
                self.loose[name]=source

    def index(self,path):
        with path.open('rb') as file:
            header=file.read(46)
            offset,count,version=struct.unpack('<QII',header[30:])
            if header[:14]!=b'Event Horizon\0' or version!=0x300: raise ValueError(f'{path.name}: unsupported archive')
            file.seek(46+offset)
            extra,packed,size=struct.unpack('<3I',file.read(12))
            table=zlib.decompress(file.read(packed))
            keys=archive_keys(file.read(extra))
        if len(table)!=size: raise ValueError(f'{path.name}: damaged index')
        at=0
        for _ in range(count):
            end=table.index(0,at)
            stored,aligned,decoded,flags,start=struct.unpack_from('<IIIBQ',table,end+1)
            # Folder records have neither flag and no data.
            if flags&(1|SEALED) or not flags and decoded:
                raw=table[at:end]
                self.archive[decode(raw).replace('\\','/').lower()]=(path,46+start,stored,decoded,aligned,flags,raw,keys)
            at=end+22

    def listing(self):
        return json.dumps({'archive':[[name,entry[3]] for name,entry in self.archive.items()],
                           'loose':[[name,path.stat().st_size] for name,path in self.loose.items()]}).encode()

    def read(self,root,name):
        if root=='loose': return self.loose[name].read_bytes()
        path,offset,stored,decoded,aligned,flags,raw,keys=self.archive[name]
        if not decoded: return b''
        with path.open('rb') as file:
            file.seek(offset)
            # Only encrypted entries need their padding.
            data=file.read(aligned if flags&~1 else stored)
        data=extract(data,raw,flags,stored,keys)
        if len(data)!=decoded: raise ValueError(f'{name}: damaged entry')
        return data


def content_server(content,origin,font):
    listing=content.listing()

    class Handler(BaseHTTPRequestHandler):
        protocol_version='HTTP/1.1'
        def log_message(self,*args): pass

        def do_GET(self):
            status,body=200,b''
            if self.headers.get('Host')!=f'{HOST}:{self.server.server_port}' or self.headers.get('Origin')!=origin(): status=403
            elif self.path=='/index': body=listing
            elif self.path=='/font': body=font.read_bytes()
            else:
                root,_,name=self.path[1:].partition('/')
                try: body=content.read(root,unquote(name))
                except (KeyError,OSError): status=404
                except (ValueError,zlib.error) as error:
                    print(error,file=sys.stderr)
                    status=500
            self.send_response(status)
            self.send_header('Content-Length',str(len(body)))
            self.send_header('Content-Type','application/octet-stream')
            self.send_header('Cache-Control','no-store')
            if status!=403: self.send_header('Access-Control-Allow-Origin',origin())
            self.end_headers()
            self.wfile.write(body)
    return ThreadingHTTPServer((HOST,0),Handler)


def certificate(folder):
    """A key for this run only. Returns its TLS context and the pin a test browser can trust."""
    key,cert=folder/'key.pem',folder/'cert.pem'
    subprocess.run(['openssl','req','-newkey','rsa:2048','-nodes','-x509','-days','7','-subj','/CN=localhost',
                    '-addext',f'subjectAltName=IP:{HOST}','-keyout',key,'-out',cert],check=True,capture_output=True)
    tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.load_cert_chain(cert,key)
    public=subprocess.check_output(['openssl','x509','-in',cert,'-pubkey','-noout'])
    der=subprocess.check_output(['openssl','pkey','-pubin','-outform','DER'],input=public)
    return tls,base64.b64encode(hashlib.sha256(der).digest()).decode()


@asynccontextmanager
async def serve(folder,font,port=0):
    """Run both servers. Yields the page address and the certificate pin."""
    gateway=Gateway({phase:Route(phase,number) for phase,number in PORTS.items()},SESSION)
    authorize=gateway.authorize
    address=''
    files=content_server(Content(folder),lambda:address,font)

    def token(request):
        cookies=[part.strip().partition('=') for header in request.headers.get_all('Cookie') for part in header.split(';')]
        return next((value for name,_,value in cookies if name==COOKIE),'')

    async def route(request,phase):
        """Grant the next connection. Each login starts a new session."""
        if request.headers.get('Sec-Fetch-Site')!='same-origin' or phase not in PORTS: raise ValueError('route denied')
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

    async def respond(ws,request,response):
        path=request.path.partition('?')[0]
        if path.startswith('/game/'): return await authorize(ws,request,response)
        extra=[]
        if request.headers.get('Host')!=address.removeprefix('https://'): status,body,mime=403,b'','text/plain'
        elif path.startswith('/route/'):
            mime='text/plain'
            status=200
            try: body,extra=await route(request,path[7:])
            except ValueError: status,body=403,b''
        elif path in PAGES:
            name,mime=PAGES[path]
            status,body=200,(ROOT/name).read_bytes()
            if path=='/':
                body=body.replace(b'{{content}}',f'http://{HOST}:{files.server_port}'.encode())
                body=body.replace(b'{{choose}}',b'' if folder else b'yes')
        else: status,body,mime=404,b'','text/plain'
        return Response(status,'',Headers([('Content-Type',mime),('Content-Length',str(len(body))),
                                           ('Cache-Control','no-store'),('Connection','close'),*extra]),body)
    gateway.authorize=respond
    with tempfile.TemporaryDirectory() as temp: tls,pin=certificate(Path(temp))
    async with await gateway.start(tls,port) as server:
        address=f'https://{HOST}:{server.sockets[0].getsockname()[1]}'
        threading.Thread(target=files.serve_forever,daemon=True).start()
        try: yield address,pin
        finally:
            files.shutdown()
            files.server_close()


def korean_font():
    """The system's font with Korean characters, or None."""
    places=(Path(os.environ.get('SystemRoot','/'))/'Fonts/malgun.ttf',Path('/usr/share/fonts/truetype/nanum/NanumGothic.ttf'))
    return next((path for path in places if path.is_file()),None)


def arguments(description):
    parser=argparse.ArgumentParser(description=description)
    font=korean_font()
    parser.add_argument('--content',type=Path,help='client folder with DATA.INI and its archives; without it the page asks')
    parser.add_argument('--font',type=Path,default=font,required=font is None,help='TrueType font with Korean characters; found by itself on Windows and with fonts-nanum on Debian or Ubuntu')
    return parser


async def main():
    parser=arguments(__doc__)
    parser.add_argument('--port',type=int,default=8443)
    options=parser.parse_args()
    async with serve(options.content,options.font,options.port) as (address,_):
        print(f'{address}/  (accept the certificate warning; Ctrl+C stops)')
        await asyncio.Event().wait()


if __name__=='__main__':
    # Windows Proactor sockets can raise WSAECONNRESET on HTTP disconnect.
    try:
        with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner: runner.run(main())
    except KeyboardInterrupt: pass
