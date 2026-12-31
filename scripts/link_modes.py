"""Link the client with its plugins and retain actionable failures; no unresolved imports allowed."""
import hashlib
import json
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile

from link_archive import build as build_archive
from notices import build as build_notices
from plugin_units import build as build_plugins
from sandbox import BUILD, ROOT, IMAGE, snapshot, run
from window_lifetimes import ADAPTED_UNITS, generated_name
from window_units import C_UNITS, CRT_UNITS, LINKED_SOURCES, SERIAL_UNITS, WINDOW_UNITS


# These only matter after the game's own objects are built.
LATER={'scripts/link_modes.py','scripts/plugin_units.py','scripts/preview_scenes.py','scripts/link_archive.py','scripts/notices.py'}


def game_state():
    """Identifies everything the game's objects are built and tested from, and the objects themselves."""
    found=hashlib.sha256(IMAGE.encode())
    sources=[ROOT/'upstream.lock',*(path for name in ('scripts','platform','compat','renderer','gateway','tests') for path in (ROOT/name).rglob('*'))]
    built=[path for path in (BUILD/'modes').glob('*') if path.suffix in ('.o','.h','.inc','.cpp','.txt') and path.name!='link-map.txt']
    for path in sorted((*sources,*built)):
        name=path.relative_to(ROOT).as_posix()
        if not path.is_file() or '__pycache__' in name or name in LATER or name.startswith('platform/plugins/'): continue
        found.update(name.encode()+b'\0'+hashlib.sha256(path.read_bytes()).digest())
    return found.hexdigest()


def main():
    pins=snapshot()
    directory=BUILD/'modes'
    # The page keeps serving its previous build until this one links.
    for name in ('link.json','link.log','link-map.txt'): (directory/name).unlink(missing_ok=True)
    checked=directory/'checked.sha256'
    if checked.is_file() and checked.read_text()==game_state(): print('[1/3] Game code: unchanged',flush=True)
    else:
        print('[1/3] Game code: compiling and testing',flush=True)
        checked.unlink(missing_ok=True)
        subprocess.run([sys.executable,'scripts/contracts.py','--gate','modes'],cwd=ROOT,check=True)
        checked.write_text(game_state())
    command=['em++','-std=c++20','-fexceptions','-Icompat/include','-Iupstream/rodecomp/Source',
             'build/modes/SnapObject.o','build/modes/SnapMgr.o','build/modes/SnapRectangle.o','build/modes/WindowSnapping.o',
             'build/modes/WindowPolicy.o','build/modes/ActorNameCard.o','build/modes/ActorNameRequests.o',
             'build/modes/client_modes.o','build/modes/mode_windows.o',*LINKED_SOURCES,
             'build/modes/mode_login.o','build/modes/mode_game.o',
             'build/modes/ClientState.o','build/modes/ClientItemLists.o','build/modes/JobInheritance.o','build/modes/ItemInfo.o',
             'build/modes/InstantVar.o','build/modes/Schedule.o','build/modes/TimeScheduler.o',
             'build/modes/mode_replay.o','build/modes/mode_skills.o',
             'build/modes/ReplayPacketRecorder.o','build/modes/ReplayControl.o',
             'build/modes/GameModeMiniMap.o','build/modes/ClientTiming.o','build/modes/PlayerNameDictionary.o',
             'build/modes/BarterMarketItemMgr.o','build/modes/PacketLengths.o',
             'build/modes/WindowMgrState.o','build/modes/mode_file.o','build/modes/mode_files.o','build/modes/mode_mouse.o','build/modes/mode_text.o',
             'build/modes/mode_language.o','build/modes/InputCharset.o','build/modes/LanguageCharset.o',
             'build/modes/path_encoding.o','build/modes/mode_codepage.o','build/modes/mode_images.o',
             'build/modes/MousePointer.o','build/modes/RenderObjectState.o','build/modes/Resource.o',
             'build/modes/mode_resources.o','build/modes/ResourceAliases.o','build/modes/ResourceTransient.o',
             'build/modes/PlayerSkillBundle.o','build/modes/SkillInfo.o','build/modes/ActorGeometry.o',
             'build/modes/SpriteGeometry.o','build/modes/format.o','build/modes/mode_format.o',
             'build/modes/WindowSprite.o','build/modes/PriceColor.o','build/modes/Timestamp.o',
             'build/modes/UIBalloonText.o','build/modes/mode_navigation.o',
             'build/modes/ViewportProjection.o',
             'build/modes/ActorNameCache.o','build/modes/ActorPickNode.o','build/modes/CameraShake.o',
             'build/modes/MapSkyMgr.o','build/modes/TerrainCoordinates.o','build/modes/AutomaticSkills.o',
             'build/modes/GuildInfo.o','build/modes/ClientOptions.o','build/modes/MapInfoMgr.o',
             'build/modes/PartyBookingMgr.o','build/modes/RenewQuestMgr.o',
             'build/modes/ClientKeepalive.o','build/modes/SessionPredicates.o','build/modes/ItemResources.o','build/modes/MapNameTable.o',
             'build/modes/SessionState.o','build/modes/HeadResources.o','build/modes/JobNames.o',
             'build/modes/ShortcutVisibility.o','build/modes/WindowFactory.o',
             'build/modes/UIChooseSellBuyWnd.o','build/modes/mode_settings.o',
             'build/modes/ItemDescription.o','build/modes/NLuaState.o',
             'build/modes/NavigationRoute.o','build/modes/RegistryKey.o','build/modes/UIItemWindows.o',
             'build/modes/UIEditCtrl.o','build/modes/UIEditVariants.o','build/modes/UIScrollBar.o',
             'build/modes/EditTextState.o','build/modes/UIEditLinks.o','build/modes/GameModeNames.o',
             'build/modes/ModeDragState.o','build/modes/Effect.o','build/modes/PartyMemberEffects.o',
             'build/modes/TerrainPathSearch.o','build/modes/CommonObject.o',
             'build/modes/NormalItemSlots.o','build/modes/json_reader.o','build/modes/json_value.o','build/modes/json_writer.o',
             *(f'build/modes/{Path(unit).name}.o' for unit in (*WINDOW_UNITS,*CRT_UNITS)),
             *(f'build/modes/{generated_name(unit)}.o' for unit in ADAPTED_UNITS),
             *(f'build/modes/{Path(unit).name}.o' for unit in (*C_UNITS,*SERIAL_UNITS)),
             'build/modes/ClientXmlTables.o','build/modes/ShortcutFilename.o','build/modes/ResourcePreload.o',
             '-fdeclspec','-include','windows.h','-Ibuild/modes','-Iupstream/rodecomp/ThirdParty/fmt/include',
             '-Iupstream/rodecomp/ThirdParty/jsoncons/include','-sASYNCIFY=1',
             *(f'build/modes/core_{name}.o' for name in ('RenderSystem','Surface','Texture','Renderer','Queues','RenderDevice','NativeWorld','GameSystem','WebGLDevice')),
             '-sMIN_WEBGL_VERSION=2','-sMAX_WEBGL_VERSION=2',
             'build/modes/mode_connection.o','build/modes/mode_send.o','build/modes/mode_providers.o','build/modes/mode_granny.o','build/modes/granny_codec.o','build/modes/mode_guards.o','build/modes/mode_launch.o','build/modes/mode_pump.o','build/modes/mode_sound.o','build/modes/mode_fade.o','build/modes/mode_session.o',
             # Unoptimized Asyncify output exceeds the browsers' limit on locals per function.
             '-O2','--no-entry','-sENVIRONMENT=worker','-sMODULARIZE=1','-sERROR_ON_UNDEFINED_SYMBOLS=1',
             # Native code and installed files disagree on letter case, as Windows allows.
             '-sCASE_INSENSITIVE_FS=1','-sALLOW_MEMORY_GROWTH=1','-sSTACK_SIZE=1MB','-sEXPORTED_RUNTIME_METHODS=FS,ccall,HEAPU8,HEAPF32,UTF8ToString,stringToNewUTF8',
             '-sEXPORTED_FUNCTIONS=_web_step_mode,_malloc,_free','-Wl,--error-limit=0','-Wl,-Map=build/modes/link-map.txt',
             # Keep function names, so a failure names its native function.
             '--profiling-funcs','-sEXPORT_EXCEPTION_HANDLING_HELPERS=1']
    print('[2/3] Plugins and preview scenes: compiling what changed',flush=True)
    build_plugins()
    print('[3/3] Linking the client',flush=True)
    command+=(directory/'plugins/link.txt').read_text(encoding='utf-8').split()
    log=directory/'link.log'
    def fingerprint(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()
    objects=[ROOT/path for path in command if path.endswith('.o')]
    identities={path.name:fingerprint(path) for path in objects}
    with tempfile.TemporaryDirectory(dir=directory) as temp:
        output=Path(temp)/'modes.js'
        try:
            # The object list is too long for a Windows command line.
            arguments=Path(temp)/'link.rsp'
            arguments.write_text(shlex.join([*command[1:],'-o',output.relative_to(ROOT).as_posix()])+'\n',encoding='utf-8',newline='\n')
            run('sh','-ec','exec "$1" "@$2" >"$3" 2>&1','link',command[0],arguments.relative_to(ROOT).as_posix(),
                log.relative_to(ROOT).as_posix())
            unresolved=[]
        except subprocess.CalledProcessError:
            if not log.is_file(): raise
            text=log.read_text(encoding='utf-8',errors='replace')
            unresolved=sorted(set(re.findall(r'undefined symbol: (.+)',text)))
            if not unresolved:
                print(text[-1800:],file=sys.stderr)
                raise
        if pins!=snapshot() or any(fingerprint(path)!=identities[path.name] for path in objects):
            raise RuntimeError('Source or object drift during link')
        result=dict(inputs=pins,image=IMAGE,command=shlex.join(command),reproduce='python scripts/link_modes.py',
                    object_sha256=identities['client_modes.o'],objects=identities,origins_sha256=fingerprint(directory/'origins.json'),
                    link='failed' if unresolved else 'passed',unresolved=unresolved,runtime='not attempted')
        if not unresolved:
            for name in ('modes.js','modes.wasm'):
                (Path(temp)/name).replace(directory/name)
                result[name]=fingerprint(directory/name)
        (directory/'link.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
        if not unresolved:
            build_archive()
            build_notices()
        for item in unresolved: print(item)
        return int(bool(unresolved))


if __name__=='__main__': sys.exit(main())
