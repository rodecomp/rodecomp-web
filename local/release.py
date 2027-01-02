"""The files players load, kept as complete versions so an update never mixes old and new ones.

An installed folder has versions/<id>/, named after the files' contents, and current.json, which
names the version new players get and the one before it. The source checkout has neither: there the
files are served where they are built.
"""
import hashlib
from html import escape
import json
from pathlib import Path
import re
import shutil
import tempfile

PAGES={'/shell.js':('local/shell.js','text/javascript'),
       '/client.js':('local/client.js','text/javascript'),
       '/files.js':('local/files.js','text/javascript'),
       '/choose.js':('local/choose.js','text/javascript'),
       '/rooms.bin':('build/modes/plugins/rooms.bin','application/octet-stream'),
       # The files inside plugins, which client.js loads for the plugins that are on.
       **{f'/{name}.bin':(f'build/modes/plugins/{name}.bin','application/octet-stream') for name in ('CustomUI','DamageDigits','EnhancedWater','TorchFire')},
       '/media.json':('build/modes/plugins/media.json','application/json'),
       '/folder.js':('local/folder.js','text/javascript'),
       '/landing.js':('local/landing.js','text/javascript'),
       '/fluid.js':('local/fluid.js','text/javascript'),
       '/account.js':('local/account.js','text/javascript'),
       '/remote.js':('local/remote.js','text/javascript'),
       '/relay.js':('local/relay.js','text/javascript'),
       '/saved.js':('local/saved.js','text/javascript'),
       '/startup.json':('local/startup.json','application/json'),
       '/replaced.json':('local/replaced.json','application/json'),
       '/archive.mjs':('build/modes/archive.mjs','text/javascript'),
       '/modes.js':('build/modes/modes.js','text/javascript'),
       '/modes.wasm':('build/modes/modes.wasm','application/wasm'),
       '/licenses.txt':('build/modes/licenses.txt','text/plain; charset=utf-8'),
       '/stream.js':('gateway/worker.mjs','text/javascript'),
       '/text.js':('platform/text/text.js','text/javascript'),
       '/media.js':('platform/media/media.js','text/javascript'),
       '/keyboard.js':('platform/input/keyboard.js','text/javascript'),
       '/window-settings.js':('platform/input/window-settings.js','text/javascript')}
# The server reads these two. manifests.json lists the plugins linked into modes.wasm.
INDEX,PLUGINS='index.html','manifests.json'
# The landing page's own pictures and animated scene.
ART='local/art'


def current(root):
    """What current.json says, or None in a folder without versions."""
    path=root/'current.json'
    return json.loads(path.read_text(encoding='utf-8')) if path.is_file() else None


def files(root,version=None):
    """{name: path} of one version, by default the current one."""
    now=current(root)
    if version or now: return {name:root/'versions'/(version or now['version'])/name for name in names()}
    return {**{path[1:]:root/name for path,(name,_) in PAGES.items()},INDEX:root/'local/index.html',PLUGINS:root/'build/modes/plugins/manifests.json'}


def names(): return [*(path[1:] for path in PAGES),INDEX,PLUGINS]


def turned_on(found,chosen):
    """{plugin: whether it is on}. found is manifests.json. A plugin without a choice is on when it is recommended."""
    recommended=found.get('recommended',[]) # Versions from before the list have none.
    return {name:chosen.get(name,name in recommended) for name in found['plugins']}


def choices(found,chosen,settings):
    """What the game's page gets: {plugin: {on, settings}}, with every setting. settings holds the changed ones."""
    on=turned_on(found,chosen)
    return {name:{'on':on[name],'settings':{key:settings.get(name,{}).get(key,declared['default']) for key,declared in manifest.get('settings',{}).items()}}
            for name,manifest in found['plugins'].items()}


def fill(text,values):
    """The page with its {{names}} replaced."""
    for name,value in values.items(): text=text.replace('{{'+name+'}}',escape(value))
    return text


# A preview inside the dashboard. The dashboard's page sends it the rest.
PREVIEW=dict(art='',icon='data:,',preview='yes',content='',choose='',stream='',relay='',ports='{}',plugins='{}')


def identify(contents):
    hashes={name:hashlib.sha256(body).hexdigest() for name,body in sorted(contents.items())}
    return hashlib.sha256(json.dumps(hashes).encode()).hexdigest()[:16]


def verify(root,version):
    """The version's contents. Raises ValueError when a file is missing or changed."""
    if not re.fullmatch('[0-9a-f]{16}',version): raise ValueError('Not a version')
    folder=root/'versions'/version
    contents={path.name:path.read_bytes() for path in folder.iterdir()} if folder.is_dir() else {}
    if identify(contents)!=version: raise ValueError(f'Version {version} is incomplete or damaged')
    return contents


def switch(root,version,previous):
    verify(root,version)
    temporary=root/'current.new'
    temporary.write_text(json.dumps(dict(version=version,previous=previous))+'\n',encoding='utf-8')
    temporary.replace(root/'current.json')


def publish(source,root):
    """Copy the source's files into a new version and make it current. Returns its id."""
    contents={name:path.read_bytes() for name,path in files(source).items()}
    version,now=identify(contents),current(root)
    if now and now['version']==version:
        verify(root,version)
        return version
    target=root/'versions'/version
    target.parent.mkdir(parents=True,exist_ok=True)
    if target.exists():
        try: verify(root,version)
        except ValueError: shutil.rmtree(target)
    if not target.exists():
        with tempfile.TemporaryDirectory(dir=target.parent,prefix='new-') as temporary:
            stage=Path(temporary)/version
            stage.mkdir()
            for name,body in contents.items(): (stage/name).write_bytes(body)
            stage.rename(target)
    switch(root,version,now and now['version'])
    # Players who are still loading the version before this one can finish.
    for old in target.parent.iterdir():
        if old.name not in (version,now and now['version']): shutil.rmtree(old)
    return version


def rollback(root):
    """Return to the version before the current one. Returns its id."""
    now=current(root)
    if not now or not now['previous']: raise ValueError('There is no earlier version.')
    switch(root,now['previous'],now['version'])
    return now['previous']
