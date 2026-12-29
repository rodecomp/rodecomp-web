"""Compile the selected desktop plugins and give every game function they hook a slot.

Needs the objects of scripts/contracts.py --gate modes. The linker's --wrap option
sends all calls of a hooked function to a generated stub, which calls through the slot. The slot
holds the original until a plugin hooks it. Output: build/modes/plugins/, with the link arguments
in link.txt.
"""
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
PLUGINS=ROOT/'upstream/rodecomp-plugins/Plugins'
OUT=ROOT/'build/modes/plugins'
# In load order: a plugin follows the ones it depends on.
SELECTED=('OptimizeSwitch','ResourceNameCache','ActorLookup','ActorPickPool','ActorInstances','UiDrawCache',
          'FixMinimapWindowFps','FixShortcutWindowFps','FixNameBalloonFps','TerrainPickCache')
# Functions that plugins hook by their MSVC name.
NAMED={'??1CDCBitmap@@UAE@XZ':'_ZN9CDCBitmapD2Ev'}
# platform/plugins/host.cpp provides these.
PROVIDED={'SleepDelays'}
VALUES={0x7f:'i32',0x7e:'i64',0x7d:'f32',0x7c:'f64'}


class Reader:
    def __init__(self,data,at=0): self.data,self.at=data,at
    def byte(self):
        self.at+=1
        return self.data[self.at-1]
    def number(self):
        result=shift=0
        while True:
            value=self.byte()
            result|=(value&127)<<shift
            shift+=7
            if value<128: return result
    def bytes(self,size):
        self.at+=size
        return self.data[self.at-size:self.at]
    def text(self): return self.bytes(self.number()).decode()


def read_object(path):
    """The functions of a relocatable WASM object: {name: (parameters, results, defined)}, and the
    undefined functions whose address it takes."""
    data=path.read_bytes()
    if data[:8]!=b'\0asm\1\0\0\0': raise ValueError(f'{path}: not a WASM object')
    reader,types,imports,functions,symbols,taken=Reader(data,8),[],[],[],[],set()
    while reader.at<len(data):
        kind,size=reader.byte(),reader.number()
        end=reader.at+size
        name=reader.text() if kind==0 else ''
        if kind==1:
            for _ in range(reader.number()):
                if reader.byte()!=0x60: raise ValueError(f'{path}: unsupported type')
                types.append(tuple(tuple(VALUES.get(value,'?') for value in reader.bytes(reader.number())) for _ in range(2)))
        elif kind==2:
            for _ in range(reader.number()):
                reader.text()
                field,what=reader.text(),reader.byte()
                if what==0: imports.append((field,reader.number()))
                elif what==1:
                    reader.byte()
                    if reader.number()&1: reader.number()
                    reader.number()
                elif what==2:
                    if reader.number()&1: reader.number()
                    reader.number()
                elif what==3: reader.bytes(2)
                elif what==4: reader.byte(); reader.number()
                else: raise ValueError(f'{path}: unsupported import')
        elif kind==3: functions=[reader.number() for _ in range(reader.number())]
        elif name=='linking':
            if reader.number()!=2: raise ValueError(f'{path}: unsupported linking section')
            while reader.at<end:
                part,length=reader.byte(),reader.number()
                stop=reader.at+length
                if part==8:
                    for _ in range(reader.number()):
                        what,flags=reader.byte(),reader.number()
                        undefined=bool(flags&0x10)
                        if what==1:
                            reader.text()
                            if not undefined: reader.number(); reader.number(); reader.number()
                            symbols.append(None)
                            continue
                        index=reader.number()
                        if what==3: symbols.append(None); continue
                        label=reader.text() if not undefined or flags&0x40 else imports[index][0] if what==0 else ''
                        if what!=0: symbols.append(None); continue
                        kind_index=imports[index][1] if index<len(imports) else functions[index-len(imports)]
                        symbols.append((label,types[kind_index],not undefined))
                reader.at=stop
        elif name.startswith('reloc.'):
            reader.number()
            for _ in range(reader.number()):
                what,_,index=reader.byte(),reader.number(),reader.number()
                if what in (3,4,5,8,9,11,14,15,16,17,21,22,23,25):
                    while reader.byte()&128: pass
                if what in (1,2,12,18,19,24): taken.add(index)
        reader.at=end
    names={symbol[0]:(*symbol[1],symbol[2]) for symbol in symbols if symbol}
    return names,{symbols[index][0] for index in taken if symbols[index] and not symbols[index][2]}


def adapt_sdk():
    """Member pointers have 8 bytes here and 4 in MSVC. The function is in the first 4 in both."""
    text=(PLUGINS/'SDK/RoPlugin.h').read_text(encoding='utf-8')
    for name,count in (('Target',3),('Member',1)):
        old=f'static_assert(sizeof({name}) == sizeof(void*), "only single-inheritance member functions");'
        if text.count(old)!=count: raise ValueError(f'RoPlugin.h: expected {count} size checks of {name}, found {text.count(old)}')
        text=text.replace(old,f'static_assert(sizeof({name}) == 2 * sizeof(void*) || std::is_pointer_v<{name}>);')
    old='#include <cstring>\n'
    if text.count(old)!=1: raise ValueError('RoPlugin.h: review its includes')
    (OUT/'RoPlugin.h').write_text(text.replace(old,old+'#include <type_traits>\n'),encoding='utf-8')


def manifests():
    import tomllib # The container's Python has none, so the host reads these.
    result,folders={},{}
    for name in SELECTED:
        path,=PLUGINS.glob(f'*/{name}/plugin.toml')
        manifest=tomllib.loads(path.read_text(encoding='utf-8'))
        missing=set(manifest.get('dependencies',{}))-set(result)-PROVIDED
        if missing: raise ValueError(f'{name}: needs {sorted(missing)} before it')
        result[name],folders[name]=manifest,path.parent.relative_to(ROOT).as_posix()
    return result,folders


def compile_unit(source,output,*extra):
    return ['em++','-std=c++20','-O2','-fwrapv','-fno-strict-aliasing','-fno-delete-null-pointer-checks','-fexceptions','-fdeclspec',
            '-msimd128','-msse2','-include','windows.h','-Iplatform/plugins/include','-Ibuild/modes','-Icompat/include','-Iupstream/rodecomp/Source',
            '-Iupstream/rodecomp/ThirdParty/fmt/include','-Iupstream/rodecomp/ThirdParty/jsoncons/include',
            '-Iupstream/rodecomp/ThirdParty/lua/src','-Iplatform','-Iplatform/plugins',f'-I{OUT.relative_to(ROOT).as_posix()}',
            *extra,'-c',str(source),'-o',str(output)]


def stubs(points,types):
    """points: {function: virtual target symbol or None}."""
    lines,originals=[],{}
    for index,name in enumerate(points):
        parameters,results,_=types[name]
        signature=f"({', '.join(parameters)}) -> ({', '.join(results)})"
        if '?' in signature: raise ValueError(f'{name}: unsupported signature')
        if re.search(r'D[12]Ev$',name) and (parameters,results)==(('i32',),('i32',)):
            # Destructors return their object here and nothing in MSVC, whose form the detours have.
            original=originals[name]=f'web_hook_original{index}'
            lines+=[f'\t.functype __real_{name} {signature}',
                    f'\t.section .text.original{index},"",@',f'\t.type {original},@function',f'{original}:',f'\t.functype {original} (i32) -> ()',
                    '\tlocal.get 0',f'\tcall __real_{name}','\tdrop','\tend_function',
                    f'\t.section .text.hook{index},"",@',f'\t.globl __wrap_{name}',
                    f'\t.type __wrap_{name},@function',f'__wrap_{name}:',f'\t.functype __wrap_{name} {signature}',
                    '\tlocal.get 0','\ti32.const 0',f'\ti32.load web_hook_slots+{4*index}','\tcall_indirect (i32) -> ()',
                    '\tlocal.get 0','\tend_function']
            continue
        lines+=[f'\t.functype __real_{name} {signature}',f'\t.section .text.hook{index},"",@',f'\t.globl __wrap_{name}',
                f'\t.type __wrap_{name},@function',f'__wrap_{name}:',f'\t.functype __wrap_{name} {signature}',
                *(f'\tlocal.get {i}' for i in range(len(parameters))),'\ti32.const 0',f'\ti32.load web_hook_slots+{4*index}',
                f'\tcall_indirect {signature}','\tend_function']
    def data(name,rows,align=2,public=True):
        lines.extend([f'\t.section .data.{name},"",@',*([f'\t.globl {name}'] if public else []),f'\t.type {name},@object',f'\t.p2align {align}',
                      f'{name}:',*rows,f'.Lend_{name}:',f'\t.size {name}, .Lend_{name}-{name}'])
    data('web_hook_slots',[f"\t.int32 {originals.get(name,f'__real_{name}')}" for name in points])
    for index,(name,target) in enumerate(points.items()):
        data(f'web_hook_name{index}',[f'\t.asciz "{name}"'],0,False)
        if target: data(target,['\t.int8 0'],0)
    data('web_hook_points',[f'\t.int32 __wrap_{name}, {target or 0}, web_hook_slots+{4*index}, web_hook_name{index}'
                            .replace(', ','\n\t.int32 ') for index,(name,target) in enumerate(points.items())])
    data('web_hook_count',[f'\t.int32 {len(points)}'])
    return '\n'.join(lines)+'\n'


def table(selected):
    """The plugins and their numeric settings, as host.cpp declares them."""
    lines=['#include "RoPlugin.h"','#include <span>','struct PluginSetting { const char* plugin; const char* key; double value; };',
           'struct PluginUnit { const char* name; const char* version; bool (*init)(const RoHostApi*); };']
    lines+=[f'extern "C" bool RoPlugin_Init_{name}(const RoHostApi*);' for name in selected]
    settings=[]
    for name,manifest in selected.items():
        for key,setting in manifest.get('settings',{}).items():
            if setting['type'] not in ('bool','int','float'): raise ValueError(f"{name}.{key}: the web host has no {setting['type']} settings")
            settings.append(f'{{"{name}","{key}",{float(setting["default"])}}}')
    lines.append(f"static constexpr PluginSetting settings[]={{{','.join(settings) or '{}'}}};")
    lines+=['struct NamedFunction { const char* decorated; const char* name; };',
            'extern const std::span<const NamedFunction> namedFunctions;',
            f"static constexpr NamedFunction named[]={{{','.join(f'{{{json.dumps(a)},{json.dumps(b)}}}' for a,b in NAMED.items())}}};",
            'const std::span<const NamedFunction> namedFunctions(named);']
    units=','.join(f'{{"{name}","{manifest["version"]}",RoPlugin_Init_{name}}}' for name,manifest in selected.items())
    lines+=[f'static constexpr PluginUnit units[]={{{units}}};',
            f'extern const std::span<const PluginSetting> pluginSettings; const std::span<const PluginSetting> pluginSettings(settings,{len(settings)});',
            'extern const std::span<const PluginUnit> pluginUnits; const std::span<const PluginUnit> pluginUnits(units);']
    return '\n'.join(lines)+'\n'


def build():
    """Run on the host: read the manifests, then compile in the container."""
    from sandbox import run
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/'manifests.json').write_text(json.dumps(manifests()),encoding='utf-8')
    run('python3','-B','scripts/plugin_units.py','--inside')


def inside():
    adapt_sdk()
    selected,folders=json.loads((OUT/'manifests.json').read_text(encoding='utf-8'))
    (OUT/'table.cpp').write_text(table(selected),encoding='utf-8')
    jobs=[subprocess.Popen(compile_unit(ROOT/'platform/plugins/host.cpp',OUT/'host.o'),cwd=ROOT),
          subprocess.Popen(compile_unit(OUT/'table.cpp',OUT/'table.o'),cwd=ROOT)]
    for name,folder in folders.items():
        includes=[f'-I{folders[needed]}' if needed in folders else
                  f"-I{next(PLUGINS.glob(f'*/{needed}/plugin.toml')).parent.relative_to(ROOT).as_posix()}"
                  for needed in selected[name].get('dependencies',{})]
        jobs.append(subprocess.Popen(compile_unit(f'{folder}/Plugin.cpp',OUT/f'{name}.o','-include','platform/mode_edit.h',
            '-include','platform/mode_settings.h','-include','atlconv.h','-include','platform/plugins/access.h',*includes,
            f'-D{name.upper()}_EXPORTS',f'-DRoPlugin_Init=RoPlugin_Init_{name}'),cwd=ROOT))
    if any([job.wait() for job in jobs]): raise SystemExit('A plugin did not compile')

    points={}
    for name in selected:
        path=OUT/f'{name}.o'
        for function in sorted(read_object(path)[1]): points.setdefault(function,None)
        source=(ROOT/folders[name]/'Plugin.cpp').read_text(encoding='utf-8')
        for decorated in re.findall(r'HookNamed\(\s*host,\s*"([^"]+)"',source):
            if decorated not in NAMED: raise ValueError(f'{name}: add {decorated} to NAMED')
            points.setdefault(NAMED[decorated],None)
        undefined=subprocess.check_output(['/emsdk/upstream/bin/llvm-nm','-u','--format=just-symbols',path],text=True).split()
        for symbol in undefined:
            # ro::VirtualTarget<&Class::Function>::target names the function inside the template argument.
            if found:=re.fullmatch(r'_ZN2ro13VirtualTargetIXadL(_Z\w+)EEE6targetE',symbol): points[found[1]]=symbol
    types={}
    for path in (*sorted((ROOT/'build/modes').glob('*.o')),OUT/'host.o'):
        for name,entry in read_object(path)[0].items():
            if name in points and entry[2]: types[name]=entry
    # Library functions whose address a plugin takes are not the game's, and are left alone.
    absent=[name for name in points if name not in types]
    if any(points[name] for name in absent): raise ValueError(f'Hooked functions missing from the client: {absent}')
    points={name:target for name,target in points.items() if name in types}
    (OUT/'stubs.s').write_text(stubs(points,types),encoding='utf-8')
    subprocess.run(['emcc','-c',OUT/'stubs.s','-o',OUT/'stubs.o'],check=True)
    objects=[f'build/modes/plugins/{name}.o' for name in (*selected,'host','table','stubs')]
    (OUT/'link.txt').write_text('\n'.join([*objects,*(f'-Wl,--wrap={name}' for name in points)])+'\n',encoding='utf-8')
    print(f'{len(selected)} plugins, {len(points)} hook points; not wrapped: {absent}')


if __name__=='__main__': inside() if '--inside' in sys.argv else build()
