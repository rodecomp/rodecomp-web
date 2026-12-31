"""Check that the linked client defines every function of the native application roots.

Run after link_modes.py. A function that is neither linked nor excluded below fails the
check, and so does an exclusion that no longer applies. This says nothing about runtime
behavior and never authorizes starting a client.
"""
from collections import defaultdict
from hashlib import sha256
import re
import shlex
import sys

from audit import GAME, load, save
from layouts import PLUGINS
from sandbox import BUILD, ROOT, run, snapshot
from structural import CPP, Parser
from window_lifetimes import ADAPTED_UNITS

UNITS=('Client/Application/Launcher','Client/Application/ApplicationMessages',
       'Client/Mode/ModeMgr','Client/Mode/LoginMode','Client/Mode/GameMode',
       'Contents/World/WorldModelLoading','Contents/World/WorldObjects')
PROCESS='desktop process list, answered by checkClientProcess in platform/mode_guards.cpp'
PATCHER='desktop patcher or restart, which a page cannot run'
STARTUP='composed as separate steps in platform/client_modes.cpp and platform/mode_launch.cpp'
UNUSED='nothing in the game calls it'
EXCLUDED={
    'Client/Application/Launcher':{
        **{f'{name}Name::operator()':PROCESS for name in (
            'AdtestexeProcess','RagexeMProcess','SakexeMProcess','Kernel32Library','PsapiLibrary',
            'CreateToolhelp32Snapshot','EnumProcesses','Process32First','EnumProcessModules','Process32Next',
            'GetModuleBaseNameA','RagexeModule','RagexeProcess','SakexeModule','SakexeProcess',
            'RagexereModule','RagexereProcess','RagtestexeProcess','SaktestexeProcess')},
        **dict.fromkeys(('RemovePath','RestartFromCommandLine','ApplyAiPatch','ExitForProtectionCheck',
                         'AcquireInstanceMutex','StartProgramWithLaunchArguments','ReplaceClientExecutable','UpdateDataPak'),PATCHER),
        'DestroyApplicationWindow':'closes the desktop window, which the page owns',
        **dict.fromkeys(('IsApplicationActive','IsWindows9x'),UNUSED),
        'InitApp':STARTUP,'WinMain':STARTUP},
    'Client/Mode/GameMode':{'SaveApplicationDirectory':UNUSED},
    'Client/Mode/LoginMode':{'CLoginMode::SendPcBangLogin':UNUSED,'CLoginMode::SendKeycryptErrorInfo':UNUSED,
        'SendUdp':'only SendKeycryptErrorInfo calls it'},
    'Client/Application/ApplicationMessages':{'UpdateWindowDrag':'moves the desktop window, which the page owns'},
    'Client/Mode/ModeMgr':{'CModeMgr::Run':'blocking loop, replaced by CModeMgr::Begin and Step'},
}
NAME=re.compile(r'([\w:~]+?(?:operator\(\))?)\s*\(')


def definitions(unit):
    """Count external functions by qualified name. Inline and static ones may be merged into callers."""
    # The calling convention macro is not a C++ token.
    data=(GAME/f'Source/{unit}.cpp').read_bytes().replace(b' WINAPI ',b'        ')
    counts=defaultdict(int)
    for node in Parser(CPP).parse(data).root_node.named_children:
        if node.type!='function_definition': continue
        head=node.text.split(b'{',1)[0].decode('utf-8')
        if re.match(r'\s*(static|inline|__forceinline)\b',head): continue
        match=NAME.search(re.sub(r'__declspec\(\w+\)','',head))
        if not match: raise ValueError(f'{unit}:{node.start_point[0]+1}: unrecognized function')
        counts[match[1]]+=1
    return counts


def symbols():
    """Signatures defined by the objects of the last successful link, by qualified name."""
    link=load(BUILD/'modes/link.json')
    if link['link']!='passed' or link['inputs']!=snapshot():
        raise ValueError('No current client link: run python scripts/link_modes.py')
    paths=sorted({part for part in shlex.split(link['command']) if part.endswith('.o')})
    for path in paths:
        name=path.rsplit('/',1)[-1]
        if sha256((ROOT/path).read_bytes()).hexdigest()!=link['objects'][name]:
            raise ValueError(f'{name} changed after the link: run python scripts/link_modes.py')
    (BUILD/'modes/objects.txt').write_text('\n'.join(paths)+'\n',encoding='utf-8',newline='\n')
    run('sh','-ec','/emsdk/upstream/bin/llvm-nm -C --defined-only $(cat build/modes/objects.txt) >build/modes/objects.nm')
    result=defaultdict(set)
    for line in (BUILD/'modes/objects.nm').read_text(encoding='utf-8',errors='replace').splitlines():
        fields=line.split(None,2)
        if len(fields)==3 and fields[1] in 'TW':
            signature=fields[2]
            result[signature[:signature.index('(',signature.find('operator()')+10 if 'operator()' in signature else 0)]
                   if '(' in signature else signature].add(signature)
    return result


def foreign(dependencies):
    """Plugin files outside the folders whose layouts are reviewed."""
    prefix='upstream/rodecomp-plugins/'
    return sorted({path for path in dependencies if path.startswith(prefix) and not path[len(prefix):].startswith(PLUGINS)})


# Objects that add a skill, window or file type to a native table when they are constructed.
REGISTRAR=re.compile(r'^(?:static\s+)?(?:const\s+)?(?:\w*Registra(?:r|tion)\s+\w+\s*[({]|C\w+\s+g_\w+Prototype\s*\()',re.M)


def unregistered(dependencies):
    """Native units that register themselves but are not linked. Nothing refers to them by
    name, so a link without them succeeds and the client silently lacks their feature."""
    source=GAME/'Source'
    return sorted(unit for path in source.rglob('*.cpp')
                  if (unit:=path.relative_to(source).as_posix()) not in ADAPTED_UNITS
                  and 'upstream/rodecomp/Source/'+unit not in dependencies
                  and REGISTRAR.search(path.read_text(encoding='utf-8')))


def compare(wanted,linked,excluded):
    """Return the functions that are missing and the exclusions that no longer apply."""
    missing=sorted(name for name,count in wanted.items() if name not in excluded and len(linked.get(name,()))<count)
    stale=sorted(name for name in excluded if name not in wanted or name in linked)
    return missing,stale


def main():
    report=BUILD/'modes/roots.json'
    report.unlink(missing_ok=True)
    linked=symbols()
    units,failed={},False
    for unit in UNITS:
        wanted,excluded=definitions(unit),EXCLUDED.get(unit,{})
        missing,stale=compare(wanted,linked,excluded)
        units[unit]=dict(functions=sum(wanted.values()),excluded=excluded,missing=missing,stale=stale)
        failed|=bool(missing or stale)
        print(unit,sum(wanted.values()),'functions,',len(excluded),'excluded')
        for name in missing: print(f'  error: {name} is not in the linked client')
        for name in stale: print(f'  error: exclusion of {name} no longer applies')
    objects=load(BUILD/'modes/link.json')['objects']
    used={path for name in objects if (record:=BUILD/'modes'/(name[:-2]+'.object.json')).is_file()
          for path in load(record)['dependencies']}
    for unit in unregistered(used):
        failed=True
        print(f'  error: {unit} registers itself but is not linked')
    for path in foreign(used):
        failed=True
        print(f'  error: {path} is outside the reviewed plugin folders')
    save(report,dict(inputs=snapshot(),units=units,runtime='not attempted'))
    return int(failed)


if __name__=='__main__': sys.exit(main())
