"""Run independent portable contract checks; this never grants release approval."""
import argparse
import hashlib
import json
import shlex
from pathlib import Path
import subprocess
import sys

from sandbox import ROOT, BUILD, IMAGE, snapshot

GATES={
    'adapters':[['-m','unittest','discover','-s','tests','-p','test_structural.py']],
    'platform':[['tests/platform/run.py'],['scripts/abi_review.py'],['scripts/layouts.py'],['tests/layouts/test_review.py']],
    'modes':[['compat/src/generate_cp949.py'],['renderer/CoreBridge/generate.py'],['gateway/parser.py'],['scripts/modes.py'],['scripts/mode_mouse.py'],['scripts/session_headers.py'],['scripts/mode_session.py'],['scripts/mode_windows.py'],['scripts/mode_factory.py'],['scripts/window_lifetimes.py'],['scripts/mode_resources.py'],['scripts/mode_login.py'],['scripts/mode_game.py'],['scripts/mode_records.py'],['scripts/mode_language.py'],['scripts/mode_navigation.py'],['scripts/world_steps.py'],['scripts/fade.py'],['scripts/sandbox.py','sh','-ec',
        '''em++ -std=c++20 -Ibuild/modes tests/mode_steps.cpp -o build/modes/test.js
        node build/modes/test.js
        em++ -std=c++20 -O1 -fexceptions -Ibuild/modes -sASYNCIFY=1 -sEXIT_RUNTIME=1 tests/fade.cpp -o build/modes/fade.js
        node build/modes/fade.js
        em++ -std=c++20 -fdeclspec -include windows.h -I. -Icompat/include -Iupstream/rodecomp/Source -Iupstream/rodecomp/ThirdParty/fmt/include -Iupstream/rodecomp/ThirdParty/jsoncons/include tests/phase.cpp -o build/modes/phase.js
        node build/modes/phase.js
        python3 -B tests/mode_cache.py
        jobs= running=0
        finish() {
            for job in $jobs; do wait $job; done
            jobs= running=0
        }
        compile_job() {
            python3 -B scripts/mode_compile.py "$@" &
            jobs="$jobs $!" running=$((running+1))
            if [ $running -ge 20 ]; then finish; fi
        }
        # Native methods test for a null this, and startup calls one that way. Keep those tests.
        # MSVC also gives wrapping integers and aliased reads a defined result.
        # Plugins hook functions at link time, which an inlined copy would bypass.
        mode_compile() {
            set -- -std=c++20 -O2 -finline-hint-functions -fwrapv -fno-strict-aliasing -fno-delete-null-pointer-checks -fexceptions -fdeclspec -include windows.h -Ibuild/modes -Icompat/include -Icompat/case -Iupstream/rodecomp/Source -Iupstream/rodecomp/ThirdParty/fmt/include -Iupstream/rodecomp/ThirdParty/jsoncons/include "$@"
            case " $* " in
                *" -c "*)
                    compile_job "$@" ;;
                *) finish; em++ "$@" ;;
            esac
        }
        for unit in client_modes mode_windows mode_login mode_game mode_session mode_connection mode_send mode_providers mode_granny mode_guards mode_launch mode_pump mode_sound mode_fade mode_replay mode_skills mode_resources; do
            mode_compile -Iplatform -Ibuild/gateway -c platform/$unit.cpp -o build/modes/$unit.o
        done
        mode_compile -c platform/granny/codec.cpp -o build/modes/granny_codec.o
        for unit in Contents/ClientState Contents/Items/ClientItemLists Contents/Jobs/JobInheritance Contents/Items/ItemInfo Contents/InstantVar Contents/Schedule/Schedule Contents/Schedule/TimeScheduler Client/Mode/GameModeMiniMap Contents/Time/ClientTiming Contents/Actors/PlayerNameDictionary Contents/Items/BarterMarketItemMgr Network/Packets/PacketLengths; do
            mode_compile -include platform/mode_platform.h -c upstream/rodecomp/Source/$unit.cpp -o build/modes/${unit##*/}.o
        done
        for unit in UI/Layout/SnapObject UI/Layout/SnapMgr UI/Layout/SnapRectangle UI/Layout/WindowSnapping UI/Window/WindowPolicy Contents/Actors/ActorNameCard Contents/Actors/ActorNameRequests; do
            mode_compile -include platform/mode_platform.h -c upstream/rodecomp/Source/$unit.cpp -o build/modes/${unit##*/}.o
        done
        mode_compile tests/mode_windows/lifetime.cpp build/modes/WindowState.cpp build/modes/SnapObject.o build/modes/SnapMgr.o build/modes/SnapRectangle.o build/modes/mode_windows.o -o build/modes/windows.js
        node build/modes/windows.js
        for unit in Contents/Actors/MousePointer Contents/Actors/RenderObjectState Resource/Resource Resource/ResourceAliases Resource/ResourceTransient Contents/Skills/PlayerSkillBundle Contents/Skills/SkillInfo Contents/Actors/ActorGeometry; do
            mode_compile -include platform/mode_platform.h -c upstream/rodecomp/Source/$unit.cpp -o build/modes/${unit##*/}.o
        done
        for unit in Contents/Actors/ActorNameCache Contents/Actors/ActorPickNode Contents/Camera/CameraShake Contents/Map/MapSkyMgr Contents/Ground/TerrainCoordinates Contents/Skills/AutomaticSkills Contents/Guild/GuildInfo Client/Application/ClientOptions Contents/Map/MapInfoMgr Contents/Party/PartyBookingMgr Contents/Quest/RenewQuestMgr Client/Session/SessionState Contents/Actors/Resources/HeadResources Contents/Jobs/JobNames Contents/Tables/ClientXmlTables File/ShortcutFilename Resource/ResourcePreload; do
            mode_compile -include platform/mode_platform.h -Iupstream/rodecomp/ThirdParty/lua/src -c upstream/rodecomp/Source/$unit.cpp -o build/modes/${unit##*/}.o
        done
        for unit in Network/Packets/ClientKeepalive Client/Session/SessionPredicates Contents/Items/ItemResources Contents/Map/MapNameTable; do
            mode_compile -include platform/mode_platform.h -c upstream/rodecomp/Source/$unit.cpp -o build/modes/${unit##*/}.o
        done
        mode_compile -include platform/mode_platform.h -c upstream/rodecomp/Source/UI/Shortcuts/ShortcutVisibility.cpp -o build/modes/ShortcutVisibility.o
        mode_compile -include platform/mode_platform.h -x c++ -c build/modes/ReplayPacketRecorder.inc -o build/modes/ReplayPacketRecorder.o
        mode_compile -c upstream/rodecomp/Source/Client/Replay/ReplayControl.cpp -o build/modes/ReplayControl.o
        mode_compile -include platform/mode_platform.h -include platform/mode_settings.h -c upstream/rodecomp/Source/UI/Window/WindowMgrState.cpp -o build/modes/WindowMgrState.o
        mode_compile -Iplatform tests/mode_records.cpp build/modes/mode_replay.o -o build/modes/records.js
        node build/modes/records.js
        mode_compile tests/mode_connection/lifetime.cpp build/modes/mode_connection.o build/modes/PacketLengths.o upstream/rodecomp/Source/Network/Connection/PacketQueue.cpp compat/src/simulation_clock.cpp -sMODULARIZE -sEXPORT_ES6 -sENVIRONMENT=node -o build/modes/connection-test.mjs
        node tests/mode_connection/lifetime.mjs
        mode_compile -Ibuild/mouse -c platform/mode_mouse.cpp -o build/modes/mode_mouse.o
        mode_compile -Iplatform -c build/modes/WindowFactory.cpp -o build/modes/WindowFactory.o
        mode_compile -Iplatform -Iupstream/rodecomp/ThirdParty/lua/src -c build/modes/UIChooseSellBuyWnd.cpp -o build/modes/UIChooseSellBuyWnd.o
        mode_compile -c platform/mode_settings.cpp -o build/modes/mode_settings.o
        mode_compile -Iplatform tests/mode_dialogs.cpp build/modes/mode_settings.o -sMODULARIZE -sEXPORT_ES6 -sENVIRONMENT=node -o build/modes/dialogs-test.mjs
        cp platform/input/window-settings.js build/modes/window-settings.mjs
        TZ=Europe/Paris node tests/mode_dialogs.mjs
        mode_compile -Iplatform -include platform/mode_edit.h -c build/modes/UIItemWindows.cpp -o build/modes/UIItemWindows.o
        mode_compile -c platform/mode_text.cpp -o build/modes/mode_text.o
        mode_compile -Iplatform -c platform/mode_language.cpp -o build/modes/mode_language.o
        mode_compile -Ibuild/platform -c compat/src/path_encoding.cpp -o build/modes/path_encoding.o
        mode_compile -c platform/mode_codepage.cpp -o build/modes/mode_codepage.o
        mode_compile -c platform/mode_images.cpp -o build/modes/mode_images.o
        for unit in build/corebridge/RenderSystem build/corebridge/Surface build/corebridge/Texture build/corebridge/Renderer build/corebridge/Queues build/corebridge/RenderDevice build/corebridge/NativeWorld renderer/CoreBridge/GameSystem renderer/RendererWebGL/WebGLDevice; do
            mode_compile -I. -Ibuild/corebridge -Irenderer -Irenderer/RendererWebGL/include -Iupstream/rodecomp-plugins/Plugins/Graphics -Iupstream/rodecomp-plugins/Plugins/Graphics/RendererCore -Iplatform -include platform/mode_edit.h -msimd128 -msse2 -c $unit.cpp -o build/modes/core_${unit##*/}.o
        done
        mode_compile tests/mode_codepage.cpp build/modes/mode_codepage.o build/modes/path_encoding.o -o build/modes/codepage.js
        node build/modes/codepage.js
        mode_compile -include platform/mode_platform.h -c upstream/rodecomp/Source/Client/Input/InputCharset.cpp -o build/modes/InputCharset.o
        mode_compile -include platform/mode_charset.h -c upstream/rodecomp/Source/Utility/Text/LanguageCharset.cpp -o build/modes/LanguageCharset.o
        for unit in UI/Window/WindowSprite UI/Shop/PriceColor; do
            mode_compile -Iplatform -include platform/mode_edit.h -c upstream/rodecomp/Source/$unit.cpp -o build/modes/${unit##*/}.o
        done
        mode_compile -include platform/mode_platform.h -c upstream/rodecomp/Source/Render/Drawing/SpriteGeometry.cpp -o build/modes/SpriteGeometry.o
        mode_compile -include platform/mode_platform.h -c upstream/rodecomp/Source/Render/Projection/ViewportProjection.cpp -o build/modes/ViewportProjection.o
        mode_compile -c upstream/rodecomp/ThirdParty/fmt/src/format.cc -o build/modes/format.o
        mode_compile -c platform/mode_navigation.cpp -o build/modes/mode_navigation.o
        mode_compile tests/mode_navigation.cpp build/modes/mode_navigation.o -o build/modes/navigation.js
        node build/modes/navigation.js
        mode_compile -c platform/mode_format.cpp -o build/modes/mode_format.o
        mode_compile tests/mode_format.cpp build/modes/mode_format.o -o build/modes/format.js
        node build/modes/format.js
        mode_compile -Iplatform -c platform/mode_file.cpp -o build/modes/mode_file.o
        mode_compile -Iplatform -c platform/mode_files.cpp -o build/modes/mode_files.o
        mode_compile -sCASE_INSENSITIVE_FS=1 -Iplatform tests/mode_files.cpp build/modes/mode_files.o build/modes/mode_file.o build/modes/mode_codepage.o build/modes/path_encoding.o -o build/modes/files.js
        node build/modes/files.js
        mode_compile -Iplatform tests/mode_file.cpp build/modes/mode_files.o build/modes/mode_file.o build/modes/mode_codepage.o build/modes/path_encoding.o -o build/modes/file.js
        node build/modes/file.js
        em++ -std=c++20 -fexceptions -Ibuild/serial-world tests/world/ownership.cpp -o build/serial-world/test.js
        node build/serial-world/test.js
        for unit in UI/Edit/UIEditCtrl UI/Edit/UIEditVariants UI/Edit/EditTextState UI/Edit/UIEditLinks Client/Mode/GameModeNames Client/Mode/ModeDragState Contents/Effects/Core/Effect Contents/Effects/Skills/PartyMemberEffects Contents/Movement/TerrainPathSearch File/CommonObject; do
            mode_compile -Iplatform -include platform/mode_edit.h -Iupstream/rodecomp/ThirdParty/lua/src -c upstream/rodecomp/Source/$unit.cpp -o build/modes/${unit##*/}.o
        done
        mode_compile -Iplatform -include platform/window_crt.h -c build/modes/UIScrollBar.cpp -o build/modes/UIScrollBar.o
        mode_compile -Iplatform -include platform/window_crt.h -include platform/mode_balloon.h -c build/modes/UIBalloonText.cpp -o build/modes/UIBalloonText.o
        mode_compile -include platform/window_crt.h -c upstream/rodecomp/Source/Utility/Timestamp.cpp -o build/modes/Timestamp.o
        mode_compile -Iplatform tests/window_crt.cpp build/modes/Timestamp.o -o build/modes/window_crt.js
        TZ=UTC node build/modes/window_crt.js
        mode_compile -include platform/window_crt.h -Iupstream/rodecomp/ThirdParty/jsoncpp/include -DJSON_NO_AUTOLINK -c upstream/rodecomp/Source/Contents/UserData/NormalItemSlots.cpp -o build/modes/NormalItemSlots.o
        for unit in json_reader json_value json_writer; do
            mode_compile -DJSON_NO_AUTOLINK -Iupstream/rodecomp/ThirdParty/jsoncpp/include -c upstream/rodecomp/ThirdParty/jsoncpp/src/lib_json/$unit.cpp -o build/modes/$unit.o
        done
        header=platform/mode_platform.h
        mode_compile -Iplatform -include platform/mode_edit.h -c build/modes/ItemDescription.cpp -o build/modes/ItemDescription.o
        mode_compile -Iplatform -include platform/mode_edit.h -include platform/mode_settings.h -include atlconv.h -Iupstream/rodecomp/ThirdParty/lua/src -c build/modes/NavigationRoute.cpp -o build/modes/NavigationRoute.o
        mode_compile -Iplatform -include platform/mode_edit.h -include platform/mode_settings.h -c upstream/rodecomp/Source/Client/Application/RegistryKey.cpp -o build/modes/RegistryKey.o
        # The native binary has two globals with this name; only the typed one is the manager.
        mode_compile -Iplatform -include platform/mode_edit.h -Iupstream/rodecomp/ThirdParty/lua/src -Dg_entryQueueMgr=g_luaEntryQueueMgr -c upstream/rodecomp/Source/Script/NLuaState.cpp -o build/modes/NLuaState.o
        for unit in $(cat build/modes/units.txt); do
            if [ "$unit" = --crt ]; then header=platform/mode_edit.h; continue; fi
            case $unit in
                *.c)
                    # The pinned Lua sources rely on pre-C99 inline functions.
                    compile_job -x c -include platform/lua_files.h -O2 -fgnu89-inline -fdeclspec -fexceptions -Iupstream/rodecomp/ThirdParty/zlib -c upstream/rodecomp/$unit -o build/modes/${unit##*/}.o
                    continue ;;
                build/*) source=$unit ;;
                *) source=upstream/rodecomp/$unit ;;
            esac
            mode_compile -Iplatform -include "$header" -Iupstream/rodecomp/ThirdParty/lua/src -DJSON_NO_AUTOLINK -Iupstream/rodecomp/ThirdParty/jsoncpp/include -Iupstream/rodecomp/ThirdParty/zlib -Iupstream/rodecomp/ThirdParty/libpng -include platform/mode_settings.h -include atlconv.h -c $source -o build/modes/${unit##*/}.o
        done
        mode_compile tests/mode_angles.cpp build/modes/ClientAngles.cpp.o compat/angles/ClientAngles.cpp -o build/modes/angle_tables.js
        node build/modes/angle_tables.js'''],['tests/images/check.py']],
    'angles':[['scripts/sandbox.py','sh','-ec',
        'for opt in 0 3; do em++ -std=c++20 -O$opt -Iupstream/rodecomp/Source compat/angles/ClientAngles.cpp tests/angles/ClientAngles.cpp -o build/angles-test.js; node build/angles-test.js; done']],
    'assets':[['tests/codec/run.py'],['tests/content/check.py'],['scripts/sandbox.py','sh','-ec','''
        em++ -std=c++20 -fexceptions platform/ground/Ground.cpp tests/ground/main.cpp --embed-file build/fixtures/probe-v1/data/probe.gnd@/probe.gnd --embed-file build/fixtures/probe-v1/data/probe.gat@/probe.gat -o build/ground/test.js
        node build/ground/test.js
        em++ -std=c++20 -fexceptions -Iupstream/rodecomp/Source compat/angles/ClientAngles.cpp platform/world/World.cpp tests/world/World.cpp --embed-file build/fixtures/probe-v1/data@/data -o build/world/test.js
        node build/world/test.js''']],
    'middleware':[['tests/data/run.py'],['tests/lua/run.py'],['tests/media/check.py']],
    'gpu':[['tests/corebridge/run.py'],['tests/gpu/run.py']],
    'ui':[['tests/input/check.py'],['tests/text/check.py'],['scripts/check_viewer.py']],
    'transport':[['-m','unittest','discover','-s','tests/gateway'],['gateway/parser.py'],
        ['scripts/sandbox.py','sh','-ec','''
        em++ -std=c++20 -fdeclspec -Ibuild/gateway -Iupstream/rodecomp/Source gateway/connection.cpp upstream/rodecomp/Source/Network/Connection/PacketQueue.cpp upstream/rodecomp/Source/Network/Packets/PacketLengths.cpp -sMODULARIZE -sEXPORT_ES6 -sENVIRONMENT=node,worker -sEXPORTED_FUNCTIONS=_malloc,_free -sEXPORTED_RUNTIME_METHODS=HEAPU8 -o build/gateway/parser.mjs
        node tests/gateway/parser.mjs
        em++ -std=c++20 -I. -Iupstream/rodecomp/Source tests/gateway/queue.cpp upstream/rodecomp/Source/Network/Connection/PacketQueue.cpp -sMODULARIZE -sEXPORT_ES6 -sENVIRONMENT=node -o build/gateway/queue.mjs
        node tests/gateway/worker.mjs'''],['tests/gateway/browser.py']],
    'deployment':[['scripts/check_https.py'],['-m','unittest','discover','-s','tests/update']],
}


def main():
    parser=argparse.ArgumentParser()
    selection=parser.add_mutually_exclusive_group()
    selection.add_argument('--gate',choices=GATES,action='append')
    selection.add_argument('--before-link',action='store_true',
                           help='Run all gates except modes, which link_modes.py builds and tests itself')
    args=parser.parse_args()
    pins=snapshot()
    runtime=BUILD/'viewer/runtime.wasm'
    identity=hashlib.sha256(runtime.read_bytes()).hexdigest()
    evidence=BUILD/'evidence'/identity
    evidence.mkdir(parents=True,exist_ok=True)
    failures=[]
    for gate in args.gate or GATES:
        if args.before_link and gate=='modes':
            continue
        log=evidence/(gate+'.log')
        failure=None
        with log.open('wb') as stream:
            for command in GATES[gate]:
                result=subprocess.run([sys.executable,'-B',*command],cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT)
                if result.returncode:
                    failures.append(gate)
                    failure=dict(exitCode=result.returncode,
                                 reproduce=shlex.join(['python','-B',*command]),
                                 gateCommand=f'python scripts/contracts.py --gate {gate}')
                    break
        record=dict(gate=gate,inputs=pins,image=IMAGE,wasm=identity,commands=GATES[gate],failure=failure,
                    log=hashlib.sha256(log.read_bytes()).hexdigest(),passed=gate not in failures)
        (evidence/(gate+'.json')).write_text(json.dumps(record,indent=2))
        print(gate,'PASS' if record['passed'] else f'FAILED: {log}',flush=True)
        if failure:
            # Failed commands are repeated in full, so long lines would hide the error.
            for line in log.read_text(encoding='utf-8',errors='replace').splitlines()[-60:]: print(line[:300])
            print('Reproduce:',failure['gateCommand'],flush=True)
    if pins!=snapshot() or identity!=hashlib.sha256(runtime.read_bytes()).hexdigest():
        raise RuntimeError('Source or viewer changed during tests')
    if failures: sys.exit('Failed: '+', '.join(failures))


if __name__=='__main__': main()
