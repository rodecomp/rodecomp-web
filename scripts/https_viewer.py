"""Serve the local proof on HTTPS. No account handling or public listener."""
import argparse
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import ssl
from urllib.parse import urlsplit

from viewer import PUBLIC, BUILD

MIME = {'.js':'text/javascript', '.wasm':'application/wasm', '.html':'text/html; charset=utf-8'}
CSP = ("default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; worker-src 'self'; "
       "connect-src 'self'; style-src 'unsafe-inline'; img-src 'self' blob:; media-src blob:; "
       "font-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")


def bundle(path):
    assets = {}
    for child in sorted(path.iterdir()):
        if child.suffix not in MIME or child.is_symlink() or not child.is_file():
            raise ValueError(f'Unsupported public file: {child.name}')
        assets[child.name] = child.read_bytes()
    hashes = {name:hashlib.sha256(data).hexdigest() for name,data in assets.items()}
    version = hashlib.sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()
    return version, assets, hashes


def fixture_pack(root):
    manifest=json.loads((root/'manifest.json').read_bytes())
    files=[]
    payload={}
    for name,digest in sorted(manifest['sha256'].items()):
        path=(root/'data'/name).resolve()
        if not path.is_relative_to((root/'data').resolve()): raise ValueError('Invalid fixture path')
        data=path.read_bytes()
        if hashlib.sha256(data).hexdigest()!=digest: raise ValueError(f'Corrupt fixture: {name}')
        files.append(dict(path='data/'+name,size=len(data),digest=digest))
        payload[digest]=data
    encoded=json.dumps(dict(id=manifest['id'],files=files),sort_keys=True).encode()
    digest=hashlib.sha256(encoded).hexdigest()
    payload[digest]=encoded
    return dict(id=manifest['id'],size=len(encoded),digest=digest),payload


def make_server(path, cert, key, port, fixture=False):
    version, assets, hashes = bundle(path)
    prefix = f'/build/{version}/'
    descriptor,payload=fixture_pack(BUILD/'fixtures/probe-v1') if fixture else (None,{})
    manifest = json.dumps(dict(version=version, entry=prefix+'index.html', sha256=hashes,pack=descriptor)).encode()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            # Never log query strings or cookies.
            print('viewer', self.command, self.response_status)

        response_status = 0

        def reply(self, status, data, mime, immutable=False):
            etag = '"' + hashlib.sha256(data).hexdigest() + '"'
            if status==200 and self.headers.get('If-None-Match')==etag:
                status, data = 304, b''
            self.response_status = status
            self.send_response(status)
            if status == 302: self.send_header('Location',prefix+'index.html')
            self.send_header('Cache-Control','public, max-age=31536000, immutable' if immutable else 'no-cache')
            self.send_header('Content-Security-Policy',CSP)
            self.send_header('Cross-Origin-Resource-Policy','same-origin')
            self.send_header('Referrer-Policy','no-referrer')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('ETag',etag)
            self.send_header('Content-Type',mime)
            if status != 304: self.send_header('Content-Length',str(len(data)))
            self.end_headers()
            if self.command!='HEAD': self.wfile.write(data)

        def do_GET(self):
            name = urlsplit(self.path).path
            if name == '/': return self.reply(302,b'','text/plain')
            if name == '/current.json': return self.reply(200,manifest,'application/json')
            if name.startswith('/assets/') and name[8:] in payload:
                return self.reply(200,payload[name[8:]],'application/octet-stream',True)
            if name.startswith(prefix):
                file = name[len(prefix):]
                if file in assets: return self.reply(200,assets[file],MIME[Path(file).suffix],True)
            self.reply(404,b'Unknown build or asset','text/plain')

        do_HEAD = do_GET

    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version=ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(cert,key)
    class ViewerServer(ThreadingHTTPServer):
        request_queue_size=32

        def get_request(self):
            sock,address=super().get_request()
            sock.settimeout(10)
            return sock,address

    server = ViewerServer(('127.0.0.1',port),Handler)
    # Handshake on the request thread, not in accept(): Chromium may preconnect
    # without immediately sending a TLS ClientHello.
    server.socket=context.wrap_socket(server.socket,server_side=True,do_handshake_on_connect=False)
    return server


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--cert',required=True,type=Path)
    parser.add_argument('--key',required=True,type=Path)
    parser.add_argument('--port',type=int,default=9443)
    parser.add_argument('--fixture',action='store_true',help='Serve only the generated local probe pack')
    args=parser.parse_args()
    with make_server(PUBLIC,args.cert,args.key,args.port,args.fixture) as httpd:
        print(f'https://127.0.0.1:{httpd.server_port}/',flush=True)
        httpd.serve_forever()
