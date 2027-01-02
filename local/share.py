"""Send a client folder's files to players of a page on another address, such as GitHub Pages.

    python local/share.py <client folder> --origin https://rodecomp.github.io [--port 8080] [--listen 0.0.0.0]

Needs only Python and data.py. It has no HTTPS of its own: put it behind a tunnel, at the path /data/ of the
game server's public name. The page then offers "Play now" by itself.
"""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import threading

from data import Changed, Data

# Seconds between two looks at the folder. One look can take seconds in a container on Windows, so no player waits for it.
AGAIN=60


def server(data,origins,listen='127.0.0.1',port=0):
    changed=threading.Event()
    def watch():
        while True:
            changed.wait(AGAIN)
            changed.clear()
            try: data.look()
            except (ValueError,OSError) as error: print(f'{error}; players still get the last list',flush=True)
    threading.Thread(target=watch,daemon=True).start()
    class Handler(BaseHTTPRequestHandler):
        protocol_version='HTTP/1.1'
        timeout=120

        def do_GET(self):
            origin,status,body,packed=self.headers.get('Origin'),200,b'',False
            # Browsers name the page that asks; other websites get nothing.
            if origin not in origins: status=403
            elif not self.path.startswith('/data/'): status=404
            else:
                try: body,packed=(data.body,True) if self.path=='/data/index' else data.answer(self.path[6:])
                except Changed:
                    status=409
                    changed.set()
                except (ValueError,OSError): status=404
            self.send_response(status)
            if origin in origins: self.send_header('Access-Control-Allow-Origin',origin)
            self.send_header('Vary','Origin')
            self.send_header('Cache-Control','no-store, no-transform')
            self.send_header('Content-Type','application/octet-stream')
            self.send_header('X-Content-Type-Options','nosniff')
            if packed: self.send_header('Content-Encoding','gzip')
            self.send_header('Content-Length',str(len(body)))
            self.end_headers()
            if self.command!='HEAD': self.wfile.write(body)

        do_HEAD=do_GET
        def log_message(self,*_): pass
    return ThreadingHTTPServer((listen,port),Handler)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('folder',type=Path,help='client folder with DATA.INI')
    parser.add_argument('--origin',action='append',required=True,help='page that may ask, such as https://rodecomp.github.io; may be given more than once')
    parser.add_argument('--listen',default='127.0.0.1')
    parser.add_argument('--port',type=int,default=8080)
    options=parser.parse_args()
    with server(Data(options.folder),options.origin,options.listen,options.port) as running:
        print(f'Sending {options.folder} on port {running.server_port}',flush=True)
        try: running.serve_forever()
        except KeyboardInterrupt: pass
