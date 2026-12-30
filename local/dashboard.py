"""Set up and run the web game from a page on this computer.

    python local/dashboard.py

Opens a page with the game server's address, the plugins and their settings, and starts or stops the
web game. In the source checkout it can also rebuild the game. Everything is saved in server.json.
On Windows the page also manages the plugins of the desktop game, through ro-plugins.

With a command it changes the plugins without the page, for example:

    python local/dashboard.py list
    python local/dashboard.py enable Zoom
    python local/dashboard.py set Zoom Distance 840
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
from local import desktop, release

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
        self.process=subprocess.Popen(self.command,cwd=ROOT,creationflags=desktop.NO_WINDOW,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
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


GAME=Job(sys.executable,'-B','-u','local/serve.py')
BUILD=Job(sys.executable,'-B','-u','scripts/link_modes.py')
PREVIEW=Job() # The window of ro-plugins with a desktop plugin's live preview.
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
            if key not in declared: continue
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

    config['plugins'],config['settings']=chosen(sent,manifests()['plugins'])
    return config


def state():
    config,found=load(),manifests()
    game,page=config.get('game',{}),config.get('page',{})
    return dict(source=install.SOURCE,windows=sys.platform=='win32',plugins=found['plugins'],left=found['left'],texts=found.get('texts',{}),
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
        sent=json.loads(options.file.read_text(encoding='utf-8'))
        if not isinstance(sent,dict) or not all(isinstance(sent.get(part),dict) for part in ('plugins','settings')) or not all(isinstance(values,dict) for values in sent['settings'].values()):
            raise ValueError(f'{options.file} is not a file written by export.')
        done+=[f'Skipped {name}: not in this game' for name in sorted({*sent['plugins'],*sent['settings']}-set(plugins))]
        on.update({name:value for name,value in sent['plugins'].items() if name in plugins})
        for name,values in sent['settings'].items():
            if name not in plugins: continue
            done+=[f'Skipped {name}, {key}: there is no such setting' for key in sorted(set(values)-set(plugins[name].get('settings',{})))]
        # A listed plugin gets exactly the file's settings.
        for name in sent['plugins']: settings.pop(name,None)
        settings.update({name:values for name,values in sent['settings'].items() if name in plugins})
    else:
        name=find(options.name,plugins)
        manifest=plugins[name]
        declared=manifest.get('settings',{})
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


def english(plugins):
    """The plugins' own texts, by the keys of their translations."""
    texts={}
    def add(key,item): texts.update({f'{key}.{field}':item[field] for field in ('label','description') if item.get(field)})
    for name,manifest in plugins.items():
        add(name,manifest)
        for key,declared in manifest.get('settings',{}).items():
            add(f'{name}.{key}',declared)
            for value,choice in declared.get('choices',{}).items(): add(f'{name}.{key}.{value}',choice)
    return texts


def desktop_state():
    result,found=desktop.state(),manifests()
    # The desktop game can have other plugin versions. A translation counts only for the same English text.
    ours,theirs=english(found['plugins']),english(result['plugins'])
    texts={language:{key:text for key,text in known.items() if key in theirs and theirs[key]==ours.get(key)} for language,known in found.get('texts',{}).items()}
    return dict(result,texts=texts,left={})


def desktop_change(action):
    """The preview runs the game's files, so it closes first."""
    def change(sent):
        PREVIEW.stop()
        return action(sent)
    return change


def desktop_preview(sent):
    name=sent['name']
    # Only this plugin's settings matter here, whatever else is unsaved.
    settings=chosen(dict(plugins={},settings={name:sent['settings']}),desktop.installed()[0])[1]
    PREVIEW.stop()
    PREVIEW.command=desktop.preview(name,settings.get(name,{}))
    PREVIEW.start()
    # It reports a wrong setup at once, before its window opens.
    try: code=PREVIEW.process.wait(1.5)
    except subprocess.TimeoutExpired: return
    if code: raise ValueError(' '.join(PREVIEW.lines) or 'The preview did not start.')


ACTIONS={'/api/save':save,'/api/start':lambda _: GAME.start(),'/api/stop':lambda _: GAME.stop(),'/api/build':build,
         '/api/desktop/choose':desktop_change(desktop.choose),'/api/desktop/preview':desktop_preview,
         '/api/desktop/save':desktop_change(lambda sent: desktop.save(*chosen(sent,desktop.installed()[0]))),
         **{f'/api/desktop/{name}':desktop_change(lambda _,name=name: dict(text=desktop.run(name).strip())) for name in ('setup','update','restore')}}


def preview(name):
    """A file of the web game for the preview inside the page, with its type, or None."""
    files=release.files(ROOT)
    if name=='':
        text=files[release.INDEX].read_text(encoding='utf-8')
        for key,value in dict(base='/preview/',preview='yes',content='',choose='',ports='{}',plugins='{}').items(): text=text.replace('{{'+key+'}}',value)
        return text.encode(),'text/html; charset=utf-8'
    if name=='font':
        from local import serve # Only the game's server needs its packages.
        path=load().get('font') or serve.korean_font()
        return (ROOT/path).read_bytes(),'font/ttf'
    return (files[name].read_bytes(),release.PAGES['/'+name][1]) if '/'+name in release.PAGES else None


OWN="default-src 'none'; connect-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'unsafe-inline'; frame-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
PLAYED="default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; style-src 'unsafe-inline'; img-src 'self' blob: data:; media-src blob:; frame-ancestors 'self'; base-uri 'none'; form-action 'none'"


class Handler(BaseHTTPRequestHandler):
    def answer(self,status,body,mime='application/json',policy=OWN):
        body=body if isinstance(body,bytes) else json.dumps(body).encode()
        self.send_response(status)
        for name,value in (('Content-Type',mime),('Content-Length',str(len(body))),('Cache-Control','no-store'),('X-Content-Type-Options','nosniff'),
                           ('Content-Security-Policy',policy)):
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
        if self.path=='/api/desktop': return self.answer(200,desktop_state())
        if self.path=='/api/jobs': return self.answer(200,dict(game=GAME.state(),build=BUILD.state()))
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
            PREVIEW.stop()


if __name__=='__main__': main()
