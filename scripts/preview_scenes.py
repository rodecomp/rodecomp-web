"""Prepare the desktop manager's preview scenes for this client.

The scenes are the PreviewScene and BenchmarkScene plugins of upstream/rodecomp-scenes, a newer version
of the plugins than the one the client links. Their sources stay as they are, except for the edits below:
names that this older game has under another name, and Windows calls that have no meaning in a browser.
Every edit must match exactly as often as stated, so a new version of the scenes cannot pass unnoticed.
"""
import base64
import json
from pathlib import Path
import re
import shutil

ROOT=Path(__file__).resolve().parents[1]
SCENES=ROOT/'upstream/rodecomp-scenes'
OUT=ROOT/'build/modes/plugins/scenes'
FOLDER='Plugins/System/PreviewScene'
# Plugin.cpp, Room.cpp and Startup.cpp embed a Windows process in the manager. platform/plugins/preview/ replaces them.
SOURCES=('CameraDemo','Card','CharacterDemo','ChatDemo','Combat','FpsCounter','GraphicsDemo','InterfaceDemo','LiveInfo','LocalPlay','LoginDemo',
         'Overlay','PerformanceDemo','ScreenshotDemo','WindowDemo')
# source: [(old, new, how often)]. The fields are at the same place in both versions of the game's classes.
EDITS={
    'CharacterDemo':[('g_session.attackRange','g_session.storeItemLimit',4),('->isClanMember','->hasSp',1),('CAbleToMakeEffect','EffectActor',1)],
    'ChatDemo':[('m_autoSaveChat','m_whisperRecord',1),
                ('(static_cast<std::uint64_t>(found.nFileSizeHigh) << 32) | found.nFileSizeLow','preview::FileSize(found.cFileName)',1)],
    'GraphicsDemo':[('pc.bodyCostume','pc.bodyStyle',2),('player.damageDest = {position.x, position.z};','player.damageDestX = position.x; player.damageDestZ = position.z;',1),
                    ('playerGaugeWindow','itemWindow',2),('skillEffect->count','skillEffect->state.count',1),('skillEffect->stateCnt','skillEffect->state.stateCnt',2),
                    ('SendMsg(nullptr, AM_CHILD_DEAD, 100, 0, 0)','SendMsg(nullptr, AM_CHILD_DEAD, 100, 0, 0, 0, 0, 0)',1),
                    # One more argument: the shield, which is part of the weapon in the newer version.
                    ('static_cast<short>(row), 0, 1, 0, 0, 0, 0, 0, 0, 0, "Aura")','static_cast<short>(row), 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, "Aura")',1)],
    'InterfaceDemo':[('#include <d3d9.h>  // before RenderSystemDX9.h\n','',1),('#include "Render/DX9/RenderSystemDX9.h"\n','',1),
                     ("WindowProc(hWnd, WM_CHAR, '@', 1)",'web_text("@")',1),('playerGaugeWindow','itemWindow',1),('g_session.RefreshPartyWindows()','RefreshPartyWindows(&g_session)',2),('entry.itemType','entry.field_0',1),('entry.price','entry.field_8',1),
                     # The chord is only for this call, and the page's own keyboard state stays as it is.
                     ('    BYTE saved[256];\n    if (!GetKeyboardState(saved)) return;\n    BYTE chord[256]{};\n    chord[VK_CONTROL] = chord[VK_MENU] = 0x80;\n'
                      '    if (!SetKeyboardState(chord)) return;\n','',1),('    SetKeyboardState(saved);\n','',1)],
    # The photographed frame of a PC's window, which this client does not have.
    'WindowDemo':[('#include <dwmapi.h>\n','',1),('    Release();\n    drag.step = -1;\n','',1),('  if (!UserInControl()) drag.elapsed = elapsedMs;\n','',1)],
    'BenchmarkScene':[('playerGaugeWindow','itemWindow',1)],
    'PerformanceDemo':[('CAbleToMakeEffect','EffectActor',2),('this->parent','this->state.parent',2),('this->stateCnt','this->state.stateCnt',1)],
}


def cut(text,start,end,new=''):
    """Replace from the one line that begins with start up to the next one that begins with end."""
    if text.count('\n'+start)!=1: raise ValueError(f'expected one line {start!r}')
    at=text.index('\n'+start)+1
    return text[:at]+new+text[text.index('\n'+end,at)+1:]


def adapt(name,text):
    for old,new,count in EDITS.get(name,()):
        if text.count(old)!=count: raise ValueError(f'{name}.cpp: expected {old!r} {count} times, found {text.count(old)}')
        text=text.replace(old,new)
    text=text.replace('ro::HookSystem(','preview::SystemHook(')
    if name=='InterfaceDemo':
        text=cut(text,'  bool ResizeDevice(','  // Shows an area of at least','  bool ResizeDevice(CRenderSystemBase& system, int width, int height) { return preview::Resize(system, width, height); }\n\n')
        # A preview's settings are never saved here, so the shop's tab needs no store of its own.
        text=cut(text,'  // Any key that cannot be written: ','  // RememberTab: ')
        text=re.sub(r'\n  decltype\(&::Reg\w+\) \w+;','',text)
        text=re.sub(r'\n +preview::SystemHook\(host, "advapi32\.dll".*','',text)
    if name=='WindowDemo':
        text=cut(text,'  // ---- The real window frame. ----','}\n\nvoid InitWindowDemo(')
        text=cut(text,'bool FramesWindow(','bool ShowsSizes(','bool FramesWindow(const char*) { return false; }\nbool WindowOverlay(int, int, int, Overlay*) { return false; }\n\n')
    if name=='LoginDemo':
        # The page answers the connection itself, so there are no sockets, and it has no connection timeout to stop.
        text=re.sub(r'\n  decltype\(&(?:CLoginMode::CheckConnectionTimeout|::connect|::sendto|::gethostbyname|::ShellExecuteA)\) \w+;','',text)
        text=cut(text,'  LSTATUS WINAPI SetRegistryValue(','  int WSAAPI RefuseConnect(')
        text=cut(text,'  int WSAAPI RefuseConnect(','  struct LoginForm ')
        text=re.sub(r'\n +ro::Hook\(host, &CLoginMode::CheckConnectionTimeout.*','',text)
        text,found=re.subn(r' &&\n +preview::SystemHook\(host, "shell32\.dll".*?;',';',text,count=1,flags=re.S)
        if not found: raise ValueError('LoginDemo.cpp: its system hooks are written differently now')
    if name=='PerformanceDemo':
        # Authoring benchmark files is for developers of the desktop plugins.
        text=cut(text,'  void Write(','  // ---- Live scenes ----','  void Bench(CGameMode*, const char*, unsigned, const RoHostApi*) {}\n\n')
        text,found=re.subn(r'    const DWORD length = GetEnvironmentVariableW\(L"RO_PREVIEW_BENCH_OUT".*?\n','',text)
        text,more=re.subn(r'    if \(!length\) return true;\n.*?    return true;\n','    return true;\n',text,count=1,flags=re.S)
        if (found,more)!=(1,1): raise ValueError('PerformanceDemo.cpp: its timing is written differently now')
    return text


def rooms():
    """The rooms' files in one: the length of a JSON list of [path, size], that list, then the files."""
    folder=SCENES/'previews/room'
    names={int(number):path.replace('\\\\','/').lower() for path,number in re.findall(r'\{"([^"]+)", (\d+)\}',(folder/'RoomAssets.inc').read_text(encoding='utf-8'))}
    files={int(number):SCENES/'previews/room'/path for number,path in re.findall(r'(\d+) RCDATA ".*?previews/room/([^"]+)"',(folder/'RoomAssets.rc').read_text(encoding='utf-8'))}
    if not names or names.keys()!=files.keys(): raise ValueError('previews/room: its lists of files differ')
    # Corrected rooms, until the pinned version has them. ro_lab_wall.rsw: no small wall pieces on top of the large ones.
    own={path.name:path for path in (ROOT/'platform/plugins/preview/rooms').iterdir()}
    if unknown:=own.keys()-{path.name for path in files.values()}: raise ValueError(f'No such room files: {sorted(unknown)}')
    bodies=[(names[number],own.get(files[number].name,files[number]).read_bytes()) for number in sorted(names)]
    head=json.dumps([[path,len(body)] for path,body in bodies]).encode()
    return len(head).to_bytes(4,'little')+head+b''.join(body for _,body in bodies)


def media(plugins):
    """The pictures and measurements of the plugins that have no live scene: {plugin: [item]}."""
    import tomllib
    picture=lambda path: 'data:image/webp;base64,'+base64.b64encode(path.read_bytes()).decode()
    result={}
    for path in sorted(SCENES.glob('Plugins/*/*/plugin.toml')):
        manifest=tomllib.loads(path.read_text(encoding='utf-8'))
        if manifest['name'] not in plugins or any(entry['type']=='live' for entry in manifest.get('preview',[])): continue
        for entry in manifest.get('preview',[]):
            if entry['type']=='runtime': continue
            if entry['type']=='benchmark': item=dict(json.loads((path.parent/entry['source']).read_text(encoding='utf-8')),type='benchmark')
            elif entry['type'] in ('image','comparison'):
                item=dict(type=entry['type'],images=[picture(path.parent/entry[key]) for key in (['source'] if entry['type']=='image' else ['before','after'])])
            else: raise ValueError(f"{manifest['name']}: the page cannot show a preview of the type {entry['type']}")
            result.setdefault(manifest['name'],[]).append(item)
    return result


def catalog(plugins):
    """What the manager shows for each plugin, from its own files: scenes, each plugin's scene and example values, and the texts."""
    import tomllib
    scenes={}
    for name,scene in tomllib.loads((SCENES/'previews/scenes.toml').read_text(encoding='utf-8')).items():
        action={'spawn':lambda s:(1,s['monster'],s['x'],s['y']),'attack':lambda s:(2,s['damage'],int(s.get('critical',False)),0),
                'camera':lambda s:(3,s['rotation'],s['distance'],s['tilt'])}
        steps=''.join(','.join(map(str,(step['at_ms'],*action[step['action']](step))))+';' for step in scene.pop('steps',[]))
        scenes[name]=dict(scene,steps=steps)
    shown={}
    for path in SCENES.glob('Plugins/*/*/plugin.toml'):
        manifest=tomllib.loads(path.read_text(encoding='utf-8'))
        live=next((entry for entry in manifest.get('preview',[]) if entry['type']=='live'),None)
        if manifest['name'] not in plugins or not live: continue
        settings=plugins[manifest['name']]['manifest'].get('settings',{})
        shown[manifest['name']]=dict(scene=live['scene'],category=manifest['category'],compare=live.get('compare',True),
                                     example={key:value for key,value in live.get('example',{}).items() if key in settings})
    source=(SCENES/'tools/plugin-manager/crates/ro-plugins/src/gui/preview.rs').read_text(encoding='utf-8')
    body=re.search(r'fn setting_scene\(.*?Some\(match \(plugin, key\) \{(.*?)_ => return None',source,re.S)
    camera=re.search(r'fn owns_camera\(name: &str\) -> bool \{\s*matches!\(name, (.*?)\)',source)
    if not body or not camera: raise ValueError('preview.rs: its choice of scenes is written differently now')
    # [plugin, its settings or null for the others, whether they are only the start of a name, scene], in order.
    other=[]
    for patterns,scene in re.findall(r'^\s*(\(.*?) => "(\w+)",',body[1],re.M):
        if start:=re.search(r'\("(\w+)", key\) if key\.starts_with\("(\w+)"\)',patterns): other.append([start[1],[start[2]],True,scene]); continue
        for plugin,keys in re.findall(r'\("(\w+)", (_|"[^)]*")\)',patterns): other.append([plugin,None if keys=='_' else re.findall(r'"(\w+)"',keys),False,scene])
    texts={path.stem:{key:text.replace('\\n','\n') for key,found,text in (line.partition('=') for line in path.read_text(encoding='utf-8').splitlines())
                      if found and key.split('.')[0] in ('preview','live')} for path in sorted((SCENES/'tools/plugin-manager/crates/ro-plugins/lang').glob('*.lang'))}
    return dict(scenes=scenes,plugins=shown,settings=[row for row in other if row[0] in plugins],camera=re.findall(r'"(\w+)"',camera[1]),texts=texts)


def prepare():
    """Write the adapted sources. Returns their paths."""
    shutil.rmtree(OUT,ignore_errors=True)
    target=OUT/FOLDER
    target.mkdir(parents=True)
    for path in (SCENES/FOLDER).glob('*.h'): shutil.copyfile(path,target/path.name)
    for name in ('Plugins/Interface/TextDrawHooks/TextDrawHooksApi.h','Plugins/System/GameControl/ExtensionApi.h','Plugins/System/GameControl/GameControlApi.h'):
        (OUT/name).parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(SCENES/name,OUT/name)
    result=[]
    for name in SOURCES:
        path=target/f'{name}.cpp'
        path.write_text(adapt(name,(SCENES/FOLDER/path.name).read_text(encoding='utf-8')),encoding='utf-8',newline='\n')
        result.append(path)
    path=OUT/'BenchmarkScene.cpp'
    path.write_text(adapt('BenchmarkScene',(SCENES/'Plugins/Performance/BenchmarkScene/Plugin.cpp').read_text(encoding='utf-8')),encoding='utf-8',newline='\n')
    return [*result,path]
