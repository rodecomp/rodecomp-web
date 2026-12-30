"""Set up and run the web game from a page on this computer.

    python local/dashboard.py

Opens a page with the game server's address, the plugins and their settings, and starts or stops the
web game. In the source checkout it can also rebuild the game. Everything is saved in server.json.
"""
import argparse
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import webbrowser

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import install
from local import release

HOST='127.0.0.1'
CONFIG=ROOT/'server.json'
PAGE=ROOT/'local/dashboard.html'
LIMIT=1<<20


class Job:
    """A child process and the end of its output."""
    def __init__(self,*command):
        self.command,self.process,self.lines=command,None,deque(maxlen=400)

    def running(self): return self.process is not None and self.process.poll() is None

    def start(self):
        if self.running(): return
        self.lines.clear()
        self.process=subprocess.Popen([sys.executable,'-B','-u',*self.command],cwd=ROOT,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',env={**os.environ,'PYTHONIOENCODING':'utf-8'})
        threading.Thread(target=self.read,args=(self.process,),daemon=True).start()

    def read(self,process):
        for line in process.stdout: self.lines.append(line.rstrip()[:500])

    def stop(self):
        if self.running():
            self.process.terminate()
            self.process.wait(10)

    def state(self):
        return dict(running=self.running(),code=self.process.poll() if self.process else None,log=list(self.lines))


GAME=Job('local/serve.py')
BUILD=Job('scripts/link_modes.py')
LOCK=threading.Lock()


def manifests():
    path=release.files(ROOT)[release.PLUGINS]
    return json.loads(path.read_text(encoding='utf-8')) if path.is_file() else dict(plugins={},left={})


def load():
    return json.loads(CONFIG.read_text(encoding='utf-8')) if CONFIG.is_file() else {}


def setting(declaration,value):
    """The value, if it fits its declaration in plugin.toml."""
    kind=declaration['type']
    whole=lambda item: isinstance(item,int) and not isinstance(item,bool)
    if kind=='bool': fits=isinstance(value,bool)
    elif kind=='int': fits=whole(value)
    elif kind=='float': fits=whole(value) or isinstance(value,float)
    elif kind=='enum': fits=value in declaration['values']
    elif kind=='list': fits=isinstance(value,list) and all(whole(item) if declaration['of']=='int' else isinstance(item,str) for item in value)
    else: fits=isinstance(value,str)
    if not fits: raise ValueError('this value is not allowed')
    if kind in ('int','float') and not declaration.get('min',value)<=value<=declaration.get('max',value):
        raise ValueError(f"enter {declaration.get('min','any number')} to {declaration.get('max','any number')}")
    return value


def checked(sent,config):
    """The new configuration. Raises ValueError with a text for the page."""
    game,page=sent['game'],sent['page']
    config['game']={'host':install.host(game['host'].strip()),**{phase:install.port(str(game[phase])) for phase in ('login','character','map')}}
    install.phases(config['game'])
    address,kind=install.address(page['address'].strip() or 'local'),page['kind']
    if kind not in ('files','proxy','none'): raise ValueError('Choose how players get HTTPS.')
    files=bool(address) and kind=='files'
    config['page']={'address':address,'listen':'0.0.0.0' if address and kind!='proxy' else HOST,'port':install.port(str(page['port'])),
                    'proxy':bool(address) and kind=='proxy',**{name:install.existing(page[name].strip()) if files else '' for name in ('certificate','key')}}

    available=manifests()['plugins']
    on={name for name,value in sent['plugins'].items() if value and name in available}
    for name in sorted(on):
        manifest=available[name]
        for other in manifest.get('dependencies',{}):
            if other in available and other not in on: raise ValueError(f'{name} needs {other}.')
        if clash:=set(manifest.get('conflicts',[]))&on: raise ValueError(f'{name} does not work with {min(clash)}.')
    config['plugins']={name:name in on for name in available}
    config['settings']={}
    for name,values in sent['settings'].items():
        declared=available.get(name,{}).get('settings',{})
        for key,value in values.items():
            if key not in declared: continue
            try: setting(declared[key],value)
            except ValueError as error: raise ValueError(f"{name}, {declared[key].get('label',key)}: {error}.")
            if value!=declared[key]['default']: config['settings'].setdefault(name,{})[key]=value
    return config


def state():
    config,found=load(),manifests()
    game,page=config.get('game',{}),config.get('page',{})
    return dict(source=install.SOURCE,plugins=found['plugins'],left=found['left'],
        config=dict(game={'host':HOST,'login':6900,'character':6121,'map':5121,**game},
            page=dict(address=page.get('address',''),port=page.get('port',8443),certificate=page.get('certificate',''),key=page.get('key',''),
                      kind='proxy' if page.get('proxy') else 'files' if page.get('certificate') or not page.get('address') else 'none'),
            plugins={name:config.get('plugins',{}).get(name,manifest['category']=='Performance') for name,manifest in found['plugins'].items()},
            settings=config.get('settings',{})))


def save(sent):
    text=json.dumps(checked(sent,load()),indent=2)+'\n'
    temporary=CONFIG.with_suffix('.new')
    temporary.write_text(text,encoding='utf-8')
    temporary.replace(CONFIG)
    # The game reads its configuration when it starts.
    if GAME.running():
        GAME.stop()
        GAME.start()


def build(_):
    if not install.SOURCE: raise ValueError('Rebuilding needs the source checkout.')
    BUILD.start()


ACTIONS={'/api/save':save,'/api/start':lambda _: GAME.start(),'/api/stop':lambda _: GAME.stop(),'/api/build':build}


class Handler(BaseHTTPRequestHandler):
    def answer(self,status,body,mime='application/json'):
        body=body if isinstance(body,bytes) else json.dumps(body).encode()
        self.send_response(status)
        for name,value in (('Content-Type',mime),('Content-Length',str(len(body))),('Cache-Control','no-store'),('X-Content-Type-Options','nosniff'),
                           ('Content-Security-Policy',"default-src 'none'; connect-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")):
            self.send_header(name,value)
        self.end_headers()
        self.wfile.write(body)

    def allowed(self):
        """Other sites open in the same browser must not reach this page."""
        own=f'{HOST}:{self.server.server_port}'
        return self.headers.get('Host')==own and self.headers.get('Origin',f'http://{own}')==f'http://{own}'

    def do_GET(self):
        if not self.allowed(): return self.answer(403,{})
        if self.path=='/': return self.answer(200,PAGE.read_bytes(),'text/html; charset=utf-8')
        if self.path=='/api/state': return self.answer(200,state())
        if self.path=='/api/jobs': return self.answer(200,dict(game=GAME.state(),build=BUILD.state()))
        self.answer(404,{})

    def do_POST(self):
        length=self.headers.get('Content-Length','')
        if not self.allowed() or self.headers.get('Content-Type')!='application/json' or not length.isdigit() or int(length)>LIMIT: return self.answer(403,{})
        action=ACTIONS.get(self.path)
        if not action: return self.answer(404,{})
        try:
            sent=json.loads(self.rfile.read(int(length)))
            with LOCK: action(sent)
        except (ValueError,KeyError,TypeError,AttributeError) as error:
            return self.answer(400,dict(error=str(error) if type(error) is ValueError else 'The page sent something unexpected. Reload it.'))
        self.answer(200,{})

    def log_message(self,*_): pass


def main():
    parser=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--port',type=int,default=8450)
    parser.add_argument('--no-browser',action='store_true',help='only print the address')
    options=parser.parse_args()
    with ThreadingHTTPServer((HOST,options.port),Handler) as server:
        address=f'http://{HOST}:{server.server_port}/'
        print(f'{address}  (Ctrl+C stops the dashboard and the web game it started)',flush=True)
        if not options.no_browser: webbrowser.open(address)
        try: server.serve_forever()
        except KeyboardInterrupt: pass
        finally:
            GAME.stop()
            BUILD.stop()


if __name__=='__main__': main()
