"""Install the web game for your own server, or change an installed copy.

    python install.py [folder]

Asks for the game server's address, the page's address and the plugins, then writes a folder that
runs by itself. Run it again on that folder, or run the copy inside it, to change the answers.
From the source checkout it also publishes the game files as a new version, so plugin updates arrive
the same way; --build compiles them first, which needs Docker. The version before stays in the folder,
and --rollback returns to it. --yes keeps every answer that has no option.
"""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
from urllib.parse import urlsplit
import venv

ROOT=Path(__file__).resolve().parent
SOURCE=(ROOT/'scripts/link_modes.py').is_file()
sys.path.insert(0,str(ROOT))
from local import release
PACKAGES=('websockets==13.1','cryptography==50.0.2')
# The server's own files. local/release.py lists the ones players load.
FILES=('install.py','local/dashboard.py','local/dashboard.html','local/serve.py','local/data.py','local/release.py','gateway/stream.py','platform/granny/LICENSE.txt',
       *(path.relative_to(ROOT).as_posix() for path in sorted((ROOT/release.ART).rglob('*')) if path.is_file()),
       # The desktop plugin manager's font, for the dashboard.
       *(f'upstream/rodecomp-plugins/tools/plugin-manager/crates/ro-plugins/assets/Inter-{name}' for name in ('Regular.ttf','SemiBold.ttf','LICENSE.txt')))


def ask(question,default,check=str,given=None,quiet=False):
    """The option's value, or the answer to the question. Enter keeps the default."""
    if given is not None or quiet: return check(str(default if given is None else given))
    while True:
        answer=input(f'{question} [{default}]: ').strip()
        try: return check(answer or str(default))
        except ValueError as error: print(f'  {error}')


def port(text):
    if not text.isdigit() or not 1<=int(text)<=65535: raise ValueError('Enter a port from 1 to 65535.')
    return int(text)


def host(text):
    if not text or any(c in text for c in '/: @'): raise ValueError('Enter a name or IP address only, such as ro.example.com.')
    return text


def phases(game):
    # The client tells its connections apart by port, and always asks for its login server on 6900.
    if game['character']==game['map'] or 6900 in (game['character'],game['map']):
        raise ValueError('The character and map servers need two different ports, and neither may be 6900.')


def address(text):
    if text=='local': return ''
    parts=urlsplit(text if '//' in text else 'https://'+text)
    if parts.scheme!='https' or not parts.hostname or parts.path.strip('/') or parts.query or parts.username:
        raise ValueError('Enter a name such as play.example.com, or local.')
    parts.port # Raises ValueError when invalid.
    return 'https://'+parts.netloc.lower().removesuffix(':443')


def existing(text):
    if not text: raise ValueError('Enter the path of the file.')
    path=Path(text).expanduser().resolve()
    if not path.is_file(): raise ValueError(f'{path} does not exist.')
    return str(path)


def client(text):
    """A game client folder, or '' for none."""
    if text in ('','none'): return ''
    path=Path(text).expanduser().resolve()
    if not path.is_dir() or not any(file.name.lower()=='data.ini' for file in path.iterdir()):
        raise ValueError(f'{path} is not a game client folder: it has no DATA.INI.')
    return str(path)


def pictures(text):
    """A folder with pictures for the landing page, or '' for none."""
    if text in ('','none'): return ''
    path=Path(text).expanduser().resolve()
    if not any((path/name).is_file() for name in ('background.webp','phone.webp','logo.webp','crest.webp','icon.png','scene.html')):
        raise ValueError(f'{path} has none of background.webp, phone.webp, logo.webp, crest.webp, icon.png and scene.html.')
    return str(path)


def build():
    subprocess.run([sys.executable,'-m','pip','install','-r','adapters/parser-requirements.txt','fonttools==4.67.0'],cwd=ROOT,check=True)
    for script in ('checkout','fixtures','viewer','link_modes'):
        print(f'Building: {script}',flush=True)
        subprocess.run([sys.executable,'-B',f'scripts/{script}.py'],cwd=ROOT,check=True)


def configure(config,options):
    game,page,quiet=config.setdefault('game',{}),config.setdefault('page',{}),options.yes
    print('\nGame server (rAthena with packet version 20260219)')
    game['host']=ask('Address of the game server',game.get('host','127.0.0.1'),host,options.server,quiet)
    for phase,default in (('login',6900),('character',6121),('map',5121)):
        game[phase]=ask(f'Port of the {phase} server',game.get(phase,default),port,getattr(options,phase),quiet)
    phases(game)

    print('\nWeb page. "local" opens it on this computer only.')
    before=page.get('address','')
    page['address']=ask("Address players open, such as play.example.com",before or 'local',address,options.address,quiet)
    if not page['address']: page.update(listen='127.0.0.1',port=page.get('port',8443) if not before else 8443,proxy=False,certificate='',key='')
    else:
        given='proxy' if options.proxy else 'files' if options.certificate else 'none' if options.self_signed else None
        kind='proxy' if page.get('proxy') else 'files' if page.get('certificate') or not before else 'none'
        def certificate(text):
            if text not in ('files','proxy','none'): raise ValueError('Enter files, proxy or none.')
            return text
        print('Players need HTTPS: "files" uses your certificate, "proxy" means nginx or similar provides it,\n'
              '"none" makes a certificate that every browser warns about.')
        kind=ask('Certificate',kind,certificate,given,quiet)
        page['proxy']=kind=='proxy'
        for name in ('certificate','key'):
            page[name]=ask(f'PEM file with the {name}',page.get(name,''),existing,getattr(options,name),quiet) if kind=='files' else ''
        page['listen']='127.0.0.1' if kind=='proxy' else '0.0.0.0'
        default=page['port'] if before==page['address'] else 8080 if kind=='proxy' else urlsplit(page['address']).port or 443
        page['port']=ask('Port this server listens on',default,port,options.port,quiet)
    if not page['address'] and options.port: page['port']=port(str(options.port))

    print('\nGame data. Players can always use their own game folder. With a client folder here, players without\n'
          'one download the files they need from this server. "none" turns that off.')
    data=config.setdefault('data',{})
    data['folder']=ask('Game client folder for players',data.get('folder') or 'none',client,options.data,quiet)

    found=json.loads(release.files(ROOT)[release.PLUGINS].read_text(encoding='utf-8'))
    available=found['plugins']
    def names(text):
        wanted=[] if text=='none' else text.replace(',',' ').split()
        if unknown:=sorted(set(wanted)-set(available)): raise ValueError(f"Not in this build: {', '.join(unknown)}")
        for name in wanted: # A plugin needs the ones it depends on.
            wanted+=[other for other in available[name].get('dependencies',{}) if other in available and other not in wanted]
        for name in wanted:
            if clash:=set(available[name].get('conflicts',[])) & set(wanted): raise ValueError(f'{name} does not work with {min(clash)}.')
        return wanted
    if options.plugins is None and not quiet:
        print('\nPlugins')
        for name,manifest in sorted(available.items(),key=lambda item: (item[1]['category'],item[0])):
            print(f"  {manifest['category']}/{name}: {manifest['description']}")
    on=[name for name,wanted in release.turned_on(found,config.get('plugins',{})).items() if wanted]
    wanted=ask('Plugins to turn on, or none',' '.join(on) or 'none',names,None if options.plugins is None else ' '.join(options.plugins) or 'none',quiet)
    config['plugins']={name:name in wanted for name in available}
    if options.font: config['font']=existing(options.font)
    if options.art is not None: config['art']=pictures(options.art)
    return config


def main():
    parser=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('folder',nargs='?',type=Path,help='where the web game is or will be installed')
    parser.add_argument('--yes',action='store_true',help='ask nothing')
    parser.add_argument('--server',help='address of the game server')
    for phase in ('login','character','map'): parser.add_argument(f'--{phase}',type=int,metavar='PORT',help=f'port of the {phase} server')
    parser.add_argument('--address',help='address players open, or local')
    parser.add_argument('--port',type=int,help='port the page is served on')
    kind=parser.add_mutually_exclusive_group()
    kind.add_argument('--proxy',action='store_true',help='a web server in front provides HTTPS')
    kind.add_argument('--self-signed',action='store_true',help='make a certificate that browsers warn about')
    kind.add_argument('--certificate',help='PEM file with the certificate chain; needs --key')
    parser.add_argument('--key',help='PEM file with the private key')
    parser.add_argument('--plugins',nargs='*',metavar='NAME',help='plugins to turn on; the others are turned off')
    parser.add_argument('--data',metavar='FOLDER',help='game client folder that players without one download from, or none')
    parser.add_argument('--font',help='TrueType font with Korean characters, sent to every player')
    parser.add_argument('--art',metavar='FOLDER',help='folder with your own pictures for the landing page, or none for a plain page; see the README')
    parser.add_argument('--build',action='store_true',help='compile the game and plugins first')
    parser.add_argument('--rollback',action='store_true',help='return to the version before the current one, and change nothing else')
    options=parser.parse_args()
    if options.build and not SOURCE: parser.error('--build needs the source checkout')
    folder=options.folder or (Path(ask('Install folder',ROOT/'build/web-game',quiet=options.yes)) if SOURCE else ROOT)
    folder=folder.expanduser().resolve()
    if folder==ROOT and SOURCE: parser.error('choose a folder other than the source checkout')
    if options.rollback:
        print(f'New players now get version {release.rollback(folder)}.')
        return
    if options.build: build()
    if missing:=[str(path) for path in (*(ROOT/name for name in FILES),*release.files(ROOT).values()) if not path.is_file()]:
        raise SystemExit(f"Missing: {', '.join(missing)}. Run python install.py --build first.")

    settings=folder/'server.json'
    if folder.exists() and any(folder.iterdir()) and not settings.is_file():
        raise SystemExit(f'{folder} is not empty and holds no web game.')
    config=configure(json.loads(settings.read_text(encoding='utf-8')) if settings.is_file() else {},options)

    if folder!=ROOT:
        for name in FILES:
            (folder/name).parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(ROOT/name,folder/name)
        print(f'\nPublished version {release.publish(ROOT,folder)}')
    windows=sys.platform=='win32'
    python=folder/('.venv/Scripts/python.exe' if windows else '.venv/bin/python')
    if not python.is_file(): venv.create(folder/'.venv',with_pip=True)
    subprocess.run([python,'-m','pip','install','--quiet','--disable-pip-version-check',*PACKAGES],check=True)
    for name,script in (('start','serve'),('dashboard','dashboard')):
        if windows: (folder/f'{name}.bat').write_text(f'@"%~dp0.venv\\Scripts\\python.exe" "%~dp0local\\{script}.py" %*\n@pause\n',encoding='utf-8')
        else:
            (folder/f'{name}.sh').write_text(f'#!/bin/sh\ncd "$(dirname "$0")" && exec .venv/bin/python local/{script}.py "$@"\n',encoding='utf-8')
            (folder/f'{name}.sh').chmod(0o755)
    settings.write_text(json.dumps(config,indent=2)+'\n',encoding='utf-8')
    print(f"\nInstalled in {folder}\nStart it with {'start.bat' if windows else './start.sh'}. Restart it after changing an answer.")


if __name__=='__main__':
    if sys.version_info<(3,11): raise SystemExit('Python 3.11 or newer is needed.')
    try: main()
    except (KeyboardInterrupt,EOFError): raise SystemExit('\nNothing was changed.')
    except ValueError as error: raise SystemExit(str(error))
