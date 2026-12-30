"""Set up and run the web game from a page on this computer.

    python local/dashboard.py

Opens a page with the game server's address, the plugins and their settings, and starts or stops the
web game. In the source checkout it can also rebuild the game. Everything is saved in server.json.

With a command it changes the plugins without the page, for example:

    python local/dashboard.py list
    python local/dashboard.py enable Zoom
    python local/dashboard.py set Zoom Distance 840
"""
import argparse
from collections import deque
from functools import lru_cache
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
from local.data import Changed, Data

HOST='127.0.0.1'
CONFIG=ROOT/'server.json'
PAGE=(ROOT/'local/dashboard.html').read_bytes() # Once, so that the page always fits the server that runs.
FONTS={f'/inter-{name.lower()}.ttf':ROOT/f'upstream/rodecomp-plugins/tools/plugin-manager/crates/ro-plugins/assets/Inter-{name}.ttf' for name in ('Regular','SemiBold')}
LIMIT=1<<20
NO_WINDOW=getattr(subprocess,'CREATE_NO_WINDOW',0)


class Job:
    """A child process and the end of its output."""
    def __init__(self,*command):
        self.command,self.process,self.lines=command,None,deque(maxlen=400)

    def running(self): return self.process is not None and self.process.poll() is None

    def start(self):
        if self.running(): return
        self.lines.clear()
        self.process=subprocess.Popen(self.command,cwd=ROOT,creationflags=NO_WINDOW,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',env={**os.environ,'PYTHONIOENCODING':'utf-8'})
        threading.Thread(target=self.read,args=(self.process,),daemon=True).start()

    def read(self,process):
        for line in process.stdout: self.lines.append(line.rstrip()[:500])

    def stop(self):
        if self.running():
            self.process.terminate()
            self.process.wait(10)
            self.process=None # Its exit code would read as an error.

    def state(self):
        return dict(running=self.running(),code=self.process.poll() if self.process else None,log=list(self.lines))


GAME=Job(sys.executable,'-B','-u','local/serve.py')
BUILD=Job(sys.executable,'-B','-u','scripts/link_modes.py')
LOCK=threading.Lock()
started={} # The configuration the running game was started with.


def manifests():
    path=release.files(ROOT)[release.PLUGINS]
    return json.loads(path.read_text(encoding='utf-8')) if path.is_file() else dict(plugins={},recommended=[],left={},texts={},window={})


NO_PREVIEWS=dict(scenes={},plugins={},settings=[],camera=[],texts={},media=[]) # Versions from before the scenes have none.


@lru_cache(1)
def client_files(folder): return Data(Path(folder))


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


def chosen(sent,available):
    """The plugins that are on and the changed settings, checked against the plugins' declarations."""
    on={name for name,value in sent['plugins'].items() if value and name in available}
    for name in sorted(on):
        manifest=available[name]
        for other in manifest.get('dependencies',{}):
            if other in available and other not in on: raise ValueError(f'{name} needs {other}.')
        if clash:=set(manifest.get('conflicts',[]))&on: raise ValueError(f'{name} does not work with {min(clash)}.')
    settings={}
    for name,values in sent['settings'].items():
        declared=available.get(name,{}).get('settings',{})
        for key,value in values.items():
            if key not in declared or declared[key].get('fixed'): continue
            try: setting(declared[key],value)
            except ValueError as error: raise ValueError(f"{name}, {declared[key].get('label',key)}: {error}.")
            if value!=declared[key]['default']: settings.setdefault(name,{})[key]=value
    return {name:name in on for name in available},settings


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

    config['data']={'folder':install.client(sent['data']['folder'].strip())}
    config['plugins'],config['settings']=chosen(sent,manifests()['plugins'])
    return config


def state():
    config,found=load(),manifests()
    game,page=config.get('game',{}),config.get('page',{})
    return dict(source=install.SOURCE,plugins=found['plugins'],recommended=found.get('recommended',[]),left=found['left'],
        texts=found.get('texts',{}),window=found.get('window',{}),previews=found.get('previews',NO_PREVIEWS),
        config=dict(game={'host':HOST,'login':6900,'character':6121,'map':5121,**game},
            page=dict(address=page.get('address',''),port=page.get('port',8443),certificate=page.get('certificate',''),key=page.get('key',''),
                      kind='proxy' if page.get('proxy') else 'files' if page.get('certificate') or not page.get('address') else 'none'),
            data=dict(folder=config.get('data',{}).get('folder','')),
            plugins=release.turned_on(found,config.get('plugins',{})),
            settings=config.get('settings',{})))


def save(sent):
    text=json.dumps(checked(sent,load()),indent=2)+'\n'
    temporary=CONFIG.with_suffix('.new')
    temporary.write_text(text,encoding='utf-8')
    temporary.replace(CONFIG)


def start(_=None):
    if GAME.running(): return
    global started
    started=state()['config']
    GAME.start()


def restart(_):
    GAME.stop()
    start()


def pending():
    """What changed since the game started, which it reads only then: plugin names, and 'server'."""
    if not GAME.running(): return []
    now=state()['config']
    changed=[name for name,on in now['plugins'].items() if on!=started['plugins'].get(name) or on and now['settings'].get(name)!=started['settings'].get(name)]
    return changed+['server']*any(now[part]!=started[part] for part in ('game','page','data'))


def merge(sent,config,plugins):
    """Apply an exported file to the configuration. Returns a line for each thing this game does not have."""
    if not isinstance(sent,dict) or not all(isinstance(sent.get(part),dict) for part in ('plugins','settings')) or not all(isinstance(values,dict) for values in sent['settings'].values()):
        raise ValueError('This is not a file written by export.')
    skipped=[f'Skipped {name}: not in this game' for name in sorted({*sent['plugins'],*sent['settings']}-set(plugins))]
    config['plugins'].update({name:value for name,value in sent['plugins'].items() if name in plugins})
    for name,values in sent['settings'].items():
        if name in plugins: skipped+=[f'Skipped {name}, {key}: there is no such setting' for key in sorted(set(values)-set(plugins[name].get('settings',{})))]
    # A listed plugin gets exactly the file's settings.
    for name in sent['plugins']: config['settings'].pop(name,None)
    config['settings'].update({name:values for name,values in sent['settings'].items() if name in plugins})
    return skipped


def imported(sent):
    now=state()
    skipped=merge(sent,now['config'],now['plugins'])
    save(now['config'])
    return dict(skipped=skipped)


def find(name,plugins):
    """The plugin's own spelling of its name."""
    found=next((other for other in plugins if other.lower()==name.lower()),None)
    if found: return found
    why=next((why for other,why in manifests()['left'].items() if other.lower()==name.lower()),None)
    raise ValueError(f'{name} is not available on the web: {why}.' if why else f'There is no plugin {name}.')


def related(name,plugins,users=False):
    """The plugins it needs, or the ones that need it, directly or not."""
    result,left=[],[name]
    while left:
        now=left.pop()
        for other in plugins:
            if other not in result and other!=name and (now in plugins[other].get('dependencies',{}) if users else other in plugins[now].get('dependencies',{})):
                result.append(other)
                left.append(other)
    return sorted(result)


def command(options):
    """Run one command of the command line."""
    now=state()
    plugins,config=now['plugins'],now['config']
    on,settings=config['plugins'],config['settings']
    show=lambda value: json.dumps(value,ensure_ascii=False)
    done=[] # Printed once the change is saved.
    if options.command=='list':
        width=max(map(len,plugins),default=0)
        for name in sorted(plugins,key=str.lower): print(f"{name:{width}}  {plugins[name]['version']:8} {'on ' if on[name] else 'off'}  {plugins[name]['category']}")
        return
    if options.command=='export':
        options.file.write_text(json.dumps(dict(plugins=on,settings=settings),indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
        print(f'Written to {options.file}')
        return
    if options.command=='import':
        done+=merge(json.loads(options.file.read_text(encoding='utf-8')),config,plugins)
    else:
        name=find(options.name,plugins)
        manifest=plugins[name]
        declared={key:declaration for key,declaration in manifest.get('settings',{}).items() if not declaration.get('fixed')}
        if options.command=='info':
            print(f"{name} {manifest['version']}, {'on' if on[name] else 'off'}\n{manifest.get('description','')}")
            for title,names in (('Needs',related(name,plugins)),('Needed by',related(name,plugins,True)),('Does not work with',manifest.get('conflicts',[]))):
                if names: print(f"{title}: {', '.join(names)}")
            for key,declaration in declared.items():
                value=settings.get(name,{}).get(key,declaration['default'])
                limits=', '.join([*declaration.get('values',[]),*(f'{word} {declaration[word]}' for word in ('min','max') if word in declaration)])
                print(f"  {key} = {show(value)}{'' if value==declaration['default'] else '  (default '+show(declaration['default'])+')'}  {declaration.get('label','')}{' ['+limits+']' if limits else ''}")
            return
        if options.command in ('enable','disable'):
            wanted=options.command=='enable'
            changed=[other for other in (name,*related(name,plugins,not wanted)) if on[other]!=wanted]
            if not changed: return print(f"{name} is already {'on' if wanted else 'off'}")
            on.update(dict.fromkeys(changed,wanted))
            done.append(f"Turned {'on' if wanted else 'off'}: {', '.join(changed)}")
        else:
            key=next((other for other in declared if other.lower()==options.key.lower()),None)
            if not key: raise ValueError(f"{name} has no setting {options.key}. It has: {', '.join(declared) or 'none'}.")
            if options.command=='reset': value=declared[key]['default']
            elif declared[key]['type'] in ('string','path','enum'): value=options.value
            else:
                try: value=json.loads(options.value)
                except ValueError: raise ValueError(f'{key} takes a value such as {show(declared[key]["default"])}.')
            settings.setdefault(name,{})[key]=value
            done.append(f'{name}, {key}: {show(value)}')
    save(config)
    print(*done,'Saved. Restart the web game to use it.',sep='\n')


def build(_):
    if not install.SOURCE: raise ValueError('Rebuilding needs the source checkout.')
    BUILD.start()


ACTIONS={'/api/save':save,'/api/import':imported,'/api/start':start,'/api/restart':restart,'/api/stop':lambda _: GAME.stop(),'/api/build':build}


def preview(name):
    """A file of the web game for the preview inside the page, with its type, or None."""
    files=release.files(ROOT)
    if name=='':
        text=files[release.INDEX].read_text(encoding='utf-8')
        for key,value in dict(base='/preview/',art='',icon='data:,',preview='yes',content='',choose='',stream='',ports='{}',plugins='{}').items(): text=text.replace('{{'+key+'}}',value)
        return text.encode(),'text/html; charset=utf-8'
    if name=='font':
        from local import serve # Only the game's server needs its packages.
        path=load().get('font') or serve.korean_font()
        return (ROOT/path).read_bytes(),'font/ttf'
    return (files[name].read_bytes(),release.PAGES['/'+name][1]) if '/'+name in release.PAGES else None


OWN="default-src 'none'; connect-src 'self'; img-src data: blob:; font-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'unsafe-inline'; frame-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
PLAYED="default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; style-src 'unsafe-inline'; img-src 'self' blob: data:; media-src blob:; frame-ancestors 'self'; base-uri 'none'; form-action 'none'"


class Handler(BaseHTTPRequestHandler):
    def answer(self,status,body,mime='application/json',policy=OWN,packed=False):
        body=body if isinstance(body,bytes) else json.dumps(body).encode()
        self.send_response(status)
        for name,value in (('Content-Type',mime),('Content-Length',str(len(body))),('Cache-Control','no-store'),('X-Content-Type-Options','nosniff'),
                           ('Content-Security-Policy',policy),*([('Content-Encoding','gzip')] if packed else [])):
            self.send_header(name,value)
        self.end_headers()
        self.wfile.write(body)

    def allowed(self):
        """Other sites open in the same browser must not reach this page."""
        own=f'{HOST}:{self.server.server_port}'
        return self.headers.get('Host')==own and self.headers.get('Origin',f'http://{own}')==f'http://{own}'

    def do_GET(self):
        if not self.allowed(): return self.answer(403,{})
        if self.path=='/': return self.answer(200,PAGE,'text/html; charset=utf-8')
        if self.path in FONTS and FONTS[self.path].is_file(): return self.answer(200,FONTS[self.path].read_bytes(),'font/ttf')
        if self.path=='/api/state': return self.answer(200,state())
        if self.path=='/api/jobs': return self.answer(200,dict(game=GAME.state(),build=BUILD.state(),pending=pending()))
        # The previews read the game data folder like players do.
        if self.path.startswith('/data/'):
            try:
                files=client_files(load()['data']['folder'])
                body,packed=(files.listing(),True) if self.path=='/data/index' else files.answer(self.path[6:])
            except Changed: return self.answer(409,{})
            except (ValueError,KeyError,OSError): return self.answer(404,{})
            return self.answer(200,body,'application/octet-stream',packed=packed)
        # The client asks for its font at this address.
        name='font' if self.path=='/font' else self.path.removeprefix('/preview/') if self.path.startswith('/preview/') else None
        try: found=None if name is None else preview(name)
        except (OSError,TypeError): found=None # A file this version or computer does not have.
        if found: return self.answer(200,*found,PLAYED)
        self.answer(404,{})

    def do_POST(self):
        length=self.headers.get('Content-Length','')
        if not self.allowed() or self.headers.get('Content-Type')!='application/json' or not length.isdigit() or int(length)>LIMIT: return self.answer(403,{})
        action=ACTIONS.get(self.path)
        if not action: return self.answer(404,{})
        try:
            sent=json.loads(self.rfile.read(int(length)))
            with LOCK: result=action(sent)
        except (ValueError,KeyError,TypeError,AttributeError) as error:
            return self.answer(400,dict(error=str(error) if type(error) is ValueError else 'The page sent something unexpected. Reload it.'))
        except OSError as error: return self.answer(400,dict(error=str(error)))
        self.answer(200,result or {})

    def log_message(self,*_): pass


def main():
    parser=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--port',type=int,default=8450)
    parser.add_argument('--no-browser',action='store_true',help='only print the address')
    commands=parser.add_subparsers(dest='command',title='commands, instead of the page',metavar='')
    commands.add_parser('list',help='every plugin, and whether it is on')
    for name,text in (('info','what a plugin does, needs and is set to'),('enable','turn a plugin on, with the ones it needs'),
                      ('disable','turn a plugin off, with the ones that need it')): commands.add_parser(name,help=text).add_argument('name')
    for name,text in (('set','change a setting; lists are written as ["a","b"]'),('reset','return a setting to its default')):
        added=commands.add_parser(name,help=text)
        for argument in ('name','key',*(['value'] if name=='set' else [])): added.add_argument(argument)
    for name,text in (('export','write the plugins that are on and their settings to a file'),('import','use such a file')):
        commands.add_parser(name,help=text).add_argument('file',type=Path)
    options=parser.parse_args()
    if options.command:
        try: return command(options)
        except (ValueError,OSError) as error: raise SystemExit(str(error))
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
