"""The plugins of the desktop game, for the dashboard. Every change is made by ro-plugins, the plugin
manager of rodecomp-plugins: it keeps a copy of the original game and refuses while the game runs.

desktop.json holds the paths of ro-plugins and of the game's exe on this computer.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tomllib

ROOT=Path(__file__).resolve().parents[1]
CONFIG=ROOT/'desktop.json'
NO_WINDOW=getattr(subprocess,'CREATE_NO_WINDOW',0)


def manager():
    """ro-plugins where a system or a checkout beside this folder has it, or ''."""
    built=ROOT.parent/'rodecomp-plugins/tools/plugin-manager/target/release/ro-plugins.exe'
    return shutil.which('ro-plugins') or (str(built) if built.is_file() else '')


def load():
    saved=json.loads(CONFIG.read_text(encoding='utf-8')) if CONFIG.is_file() else {}
    return dict(manager=saved.get('manager') or manager(),game=saved.get('game',''))


def choose(sent):
    """Save the two paths. An empty one is forgotten."""
    paths={}
    for name,text in (('manager','ro-plugins'),('game','the game')):
        path=sent[name].strip().strip('"')
        if path and (not Path(path).is_file() or Path(path).suffix.lower()!='.exe'): raise ValueError(f'{path} is not the .exe file of {text}.')
        paths[name]=str(Path(path).resolve()) if path else ''
    temporary=CONFIG.with_suffix('.new')
    temporary.write_text(json.dumps(paths,indent=2)+'\n',encoding='utf-8')
    temporary.replace(CONFIG)


def paths():
    config=load()
    for name,text in (('manager','ro-plugins'),('game','the game')):
        if not config[name] or not Path(config[name]).is_file(): raise ValueError(f'Choose the .exe file of {text} first.')
    return config


def run(*words):
    """Run one ro-plugins command on the game. Raises ValueError with its own explanation."""
    config=paths()
    done=subprocess.run([config['manager'],'--exe',config['game'],*words],stdin=subprocess.DEVNULL,capture_output=True,
        text=True,encoding='utf-8',errors='replace',creationflags=NO_WINDOW)
    if done.returncode: raise ValueError(done.stderr.strip() or done.stdout.strip() or f'ro-plugins stopped with code {done.returncode}.')
    return done.stdout


def folder(): return Path(paths()['game']).parent


def installed():
    """The installed plugins: {name: manifest}, {name: on} and {name: {setting: changed value}}."""
    plugins,settings=folder()/'plugins',{}
    disabled=plugins/'disabled.txt'
    lines=disabled.read_text(encoding='utf-8',errors='replace').splitlines() if disabled.is_file() else []
    off={words[0].lower() for line in lines if (words:=line.partition('#')[0].split())}
    found={}
    for path in sorted(plugins.glob('*.toml')):
        try: manifest=tomllib.loads(path.read_text(encoding='utf-8'))
        except (ValueError,OSError): continue # ro-plugins reports it, and the game skips it.
        name=manifest.get('name')
        if not name or 'category' not in manifest or 'version' not in manifest: continue
        for key,declared in manifest.get('settings',{}).items():
            value=declared.pop('value',declared['default'])
            if value!=declared['default']: settings.setdefault(name,{})[key]=value
        found[name]=manifest
    return found,{name:name.lower() not in off for name in found},settings


def state():
    config=load()
    result=dict(windows=sys.platform=='win32',paths=config,ready=False,error='',loader=False,original=False,plugins={},config=dict(plugins={},settings={}))
    try:
        kind=run('list').partition('\n')[0]
        game=Path(config['game'])
        result.update(ready=True,loader='(loads plugins)' in kind,original=game.with_name(f'{game.stem}.original.exe').is_file())
        result['plugins'],on,settings=installed()
        result['config']=dict(plugins=on,settings=settings)
    except (ValueError,OSError) as error:
        if config['manager'] and config['game']: result['error']=str(error)
    return result


def save(plugins,settings):
    """Apply checked choices: only what differs from the game's files is written."""
    found,on,before=installed()
    lines,resets=[],[]
    for name in found:
        old,new=before.get(name,{}),settings.get(name,{})
        changed=[f'enabled = {json.dumps(plugins[name])}'] if plugins[name]!=on[name] else []
        # These values are written the same way in JSON and in TOML.
        changed+=[f'{key} = {json.dumps(value,ensure_ascii=False)}' for key,value in new.items() if key not in old or old[key]!=value]
        resets+=[(name,key) for key in old if key not in new]
        if changed: lines+=[f'[plugins.{name}]',*changed]
    if lines:
        with tempfile.TemporaryDirectory() as temporary:
            file=Path(temporary)/'settings.toml'
            file.write_text('\n'.join(lines)+'\n',encoding='utf-8')
            if skipped:=[line for line in run('import',str(file)).splitlines() if line.startswith('skipped:')]: raise ValueError('ro-plugins '+'; '.join(skipped))
    for name,key in resets: run('reset',name,key)


def preview(name,settings):
    """The command that opens the plugin's live preview with these settings, saved or not."""
    config=paths()
    found,_,saved=installed()
    if name not in found: raise ValueError(f'{name} is not installed in the game.')
    if not any(item.get('type')=='live' for item in found[name].get('preview',[])): raise ValueError(f'{name} has no live preview.')
    if 'PreviewScene' not in found: raise ValueError('The preview needs the PreviewScene plugin. Update the plugins to install it.')
    declared,old=found[name].get('settings',{}),saved.get(name,{})
    now={key:settings.get(key,setting['default']) for key,setting in declared.items()}
    edits=[f'--edit={key}={json.dumps(value,ensure_ascii=False)}' for key,value in now.items() if value!=old.get(key,declared[key]['default'])]
    return [config['manager'],'preview',config['game'],'--plugin',name,*edits,*(['--hold','0'] if edits else [])]
