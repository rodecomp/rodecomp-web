"""Find the plugins, compile those that work in a browser and give every game function they hook a slot.

A plugin is a folder with a plugin.toml: the desktop ones in upstream/rodecomp-plugins and the ones
written for this client in platform/plugins/web. Nothing else lists them. manifests.json in the
output names the linked ones, in load order, and says why each of the others was left out.

Needs the objects of scripts/contracts.py --gate modes. The linker's --wrap option
sends all calls of a hooked function to a generated stub, which calls through the slot. The slot
holds the original until a plugin hooks it. Output: build/modes/plugins/, with the link arguments
in link.txt.
"""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys

import preview_scenes
from window_units import LINKED_SOURCES

ROOT=Path(__file__).resolve().parents[1]
PLUGINS=ROOT/'upstream/rodecomp-plugins/Plugins'
WEB=ROOT/'platform/plugins/web' # Plugins written for this client only.
OUT=ROOT/'build/modes/plugins'
# platform/plugins/host.cpp provides the functions of these, so others may depend on them.
PROVIDED={'SleepDelays':'the browser paces the frames','GrfsEmbedded':'the page already opens the archives that DATA.INI lists'}
MANAGER=PLUGINS.parent/'tools/plugin-manager/crates' # The desktop plugin manager, whose list and words the dashboard uses.
# Recommended here besides the manager's own list: they make the game faster in a browser as well.
FASTER=('ActorInstances','FastItemTable','ResourceNameCache','UiDrawCache')
# Also recommended here: the game has Korean window titles built in, which the page's players cannot be expected to read.
READABLE=('TranslateText',)
# Settings that only work with one value here. The page's own server picks the game server, and asks for the login one on 6900.
FIXED={('ClientInfo','FixedServer'):'127.0.0.1:6900'}
# The parts of the manager's window texts that the dashboard shows.
WINDOW=('category','common','dep','details','list','listedit','menu','overview','preview','recommended','run','setting','status','top')
NM='/emsdk/upstream/bin/llvm-nm'
LIBRARIES=Path('/emsdk/upstream/emscripten/cache/sysroot/lib/wasm32-emscripten')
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
    old='#include <windows.h>\n'
    if text.count(old)!=1: raise ValueError('RoPlugin.h: review its includes')
    text=text.replace(old,'#include <type_traits>\n#include "mode_platform.h"\nHMODULE webStartingPlugin();\n')
    # All plugins are in one module, so a return address does not tell them apart. They register while they start.
    text,count=re.subn(r'(  inline HMODULE CallerModule\(void\*)[^)]*\) \{\n.*?\n  \}\n',r'\1) { return webStartingPlugin(); }\n',text,flags=re.S)
    if count!=1: raise ValueError('RoPlugin.h: review CallerModule')
    (OUT/'RoPlugin.h').write_text(text,encoding='utf-8')


def native_name(decorated):
    """The name here of a function without parameters (or a constructor with int ones) that a plugin finds by its MSVC name, or None."""
    part=lambda name: f'{len(name)}{name}'
    if found:=re.fullmatch(r'\?\?([01])(\w+)@@[QU]AE@XZ',decorated): return f"_ZN{part(found[2])}{'CD'[int(found[1])]}2Ev"
    if found:=re.fullmatch(r'\?\?0(\w+)@@QAE@(H+)@Z',decorated): return f"_ZN{part(found[1])}C2E{'i'*len(found[2])}"
    if found:=re.fullmatch(r'\?(\w+)@@YA.*XZ',decorated): return f'_Z{part(found[1])}v'
    if found:=re.fullmatch(r'\?(\w+)@(\w+)@@[QU]AE.*XZ',decorated): return f'_ZN{part(found[2])}{part(found[1])}Ev'
    return None


def unsupported(manifest,text):
    """Why the browser cannot run a plugin, as far as its manifest and source tell, or None."""
    if 'rust' in manifest or 'vendor' in manifest: return 'it brings a library built for Windows'
    if re.search(r'\bHookSystem\(',text): return 'it changes a Windows function'
    for key,setting in manifest.get('settings',{}).items():
        if 'path' in (setting['type'],setting.get('of')) and setting.get('kind')=='directory': return f'its setting {key} names a folder on the PC'
    return None


def discover():
    """Every plugin in load order, each after the ones it needs."""
    import tomllib # The container's Python has none, so the host reads the manifests.
    sys.path.insert(0,str(PLUGINS.parent/'scripts'))
    import plugin_toml, semver
    found={}
    for path in (*PLUGINS.glob('*/*/plugin.toml'),*WEB.glob('*/plugin.toml')):
        manifest=tomllib.loads(path.read_text(encoding='utf-8'))
        name,settings=manifest['name'],manifest.get('settings',{})
        if name!=path.parent.name or name in found: raise ValueError(f'{path}: the name must be its folder and unique')
        for key,setting in settings.items():
            if why:=plugin_toml.check_declaration(setting,False): raise ValueError(f'{name}.{key}: {why}')
        if why:=plugin_toml.check_conditions(settings): raise ValueError(f'{name}: {why}')
        sources=sorted(path.parent.glob('*.cpp'))
        text='\n'.join(source.read_text(encoding='utf-8') for source in sources)
        found[name]=dict(manifest=manifest,folder=path.parent.relative_to(ROOT).as_posix(),sources=[source.name for source in sources],
                         named=sorted(set(re.findall(r'(?:HookNamed\(\s*host,|->Resolve\()\s*"([^"]+)"',text))),
                         # Others look these up in the DLL, so several plugins use the same names.
                         exports=sorted(set(re.findall(r'^RO_PLUGIN_EXPORT\b[^(\n]*?(\w+)\(',text,re.M))-{'RoPlugin_Init'}),
                         reason=PROVIDED.get(name) or unsupported(manifest,text))
    order,path={},[]
    def visit(name):
        if name in order: return
        if name in path: raise ValueError(f"Plugins need each other: {' -> '.join([*path,name])}")
        path.append(name)
        for other,versions in sorted(found[name]['manifest'].get('dependencies',{}).items()):
            if other not in found: raise ValueError(f'{name}: there is no plugin {other}')
            version=found[other]['manifest']['version']
            if not semver.satisfies(semver.Version.parse(version),semver.parse_range(versions)):
                raise ValueError(f'{name}: needs {other} {versions}, found {version}')
            visit(other)
        order[path.pop()]=found[name]
    for name in sorted(found): visit(name)
    return order


def recommend(plugins):
    """The plugins the desktop manager turns on in a new game. Their first settings become the defaults here."""
    text=(MANAGER/'ro-plugins-core/src/setup.rs').read_text(encoding='utf-8')
    names=re.search(r'ESSENTIAL: &\[&str\] = &\[(.*?)\];',text,re.S)
    values=re.search(r'RECOMMENDED_SETTINGS: [^=]+= &\[(.*?)\];',text,re.S)
    if not names or not values: raise ValueError('setup.rs: the recommended plugins are written differently now')
    first={(name,key):json.loads(value) for name,key,value in re.findall(r'\("(\w+)", "(\w+)", RecommendedValue::\w+\((.+?)\)\)',values[1])}
    if len(first)!=values[1].count('RecommendedValue::'): raise ValueError('setup.rs: a recommended setting is written differently now')
    for (name,key),value in (*first.items(),*FIXED.items()):
        if name in plugins: plugins[name]['manifest']['settings'][key]['default']=value
    for name,key in FIXED: plugins[name]['manifest']['settings'][key]['fixed']=True
    return [*re.findall(r'"(\w+)"',names[1]),*FASTER,*READABLE]


def read_texts(path):
    lines=(line.partition('=') for line in path.read_text(encoding='utf-8').splitlines() if not line.startswith('#'))
    return {key:text.replace('\\n','\n') for key,found,text in lines if found}


def window_texts():
    """{language: {key: text}} of the desktop manager's window, English included."""
    return {path.stem:{key:text for key,text in read_texts(path).items() if key.split('.')[0] in WINDOW} for path in sorted((MANAGER/'ro-plugins/lang').glob('*.lang'))}


def translations(plugins):
    """{language: {key: text}} from the desktop manager, without the ones whose English has changed since."""
    folder=MANAGER/'ro-plugins/lang/plugins'
    english,now=read_texts(folder/'en.lang'),{}
    def add(key,item): now.update({f'{key}.{field}':item[field] for field in ('label','description') if item.get(field)})
    for name,plugin in plugins.items():
        add(name,plugin['manifest'])
        for key,setting in plugin['manifest'].get('settings',{}).items():
            add(f'{name}.{key}',setting)
            for value,choice in setting.get('choices',{}).items(): add(f'{name}.{key}.{value}',choice)
    return {path.stem:{key:text for key,text in read_texts(path).items() if key in now and english.get(key)==now[key]}
            for path in sorted(folder.glob('*.lang')) if path.stem!='en'}


def needed(plugins,name):
    """The plugins that a plugin depends on, directly or not."""
    result=[]
    for other in plugins[name]['manifest'].get('dependencies',{}):
        result+=[item for item in (other,*needed(plugins,other)) if item not in result]
    return result


def compile_unit(source,output,*extra):
    return ['em++','-std=c++20','-O2','-fwrapv','-fno-strict-aliasing','-fno-delete-null-pointer-checks','-fexceptions','-fdeclspec',
            '-msimd128','-msse2','-include','windows.h','-Iplatform/plugins/include','-Ibuild/modes','-Icompat/include','-Icompat/case','-Iupstream/rodecomp/Source',
            '-Iupstream/rodecomp/ThirdParty/fmt/include','-Iupstream/rodecomp/ThirdParty/jsoncons/include',
            '-Iupstream/rodecomp/ThirdParty/lua/src','-Iplatform','-Iplatform/plugins',f'-I{OUT.relative_to(ROOT).as_posix()}',
            *extra,'-c',str(source),'-o',str(output)]


def stubs(points,types,complete):
    """points: {function: virtual target symbol or None}. complete: {constructor that `new` calls: the one of points whose slot it uses}."""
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
    slots={name:index for index,name in enumerate(points)}
    for name,base in complete.items():
        parameters,results,_=types[name]
        signature=f"({', '.join(parameters)}) -> ({', '.join(results)})"
        lines+=[f'\t.section .text.complete{slots[base]},"",@',f'\t.globl __wrap_{name}',f'\t.type __wrap_{name},@function',
                f'__wrap_{name}:',f'\t.functype __wrap_{name} {signature}',*(f'\tlocal.get {i}' for i in range(len(parameters))),
                '\ti32.const 0',f'\ti32.load web_hook_slots+{4*slots[base]}',f'\tcall_indirect {signature}','\tend_function']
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


def table(linked,named):
    """The linked plugins, as host.cpp declares them. needs holds plugin names, each followed by a comma."""
    units=','.join(f'{{"{name}","{manifest["version"]}","{"".join(other+"," for other in manifest.get("dependencies",{}) if other not in PROVIDED)}",RoPlugin_Init_{name}}}'
                   for name,manifest in linked.items())
    names=','.join(f'{{{json.dumps(decorated)},{json.dumps(name)}}}' for decorated,name in named.items())
    return '\n'.join([
        '#include "RoPlugin.h"','#include <span>',
        'struct PluginUnit { const char* name; const char* version; const char* needs; bool (*init)(const RoHostApi*); };',
        'struct NamedFunction { const char* decorated; const char* name; };',
        'extern const std::span<const PluginUnit> pluginUnits;','extern const std::span<const NamedFunction> namedFunctions;',
        *(f'extern "C" bool RoPlugin_Init_{name}(const RoHostApi*);' for name in linked),
        f'static constexpr PluginUnit units[]={{{units}}};',f'static constexpr NamedFunction named[]={{{names or "{}"}}};',
        'const std::span<const PluginUnit> pluginUnits(units);',f'const std::span<const NamedFunction> namedFunctions(named,{len(named)});'])+'\n'


def symbols(paths):
    """The external symbols of objects or libraries: those defined, and those only used."""
    defined,used=set(),set()
    text=subprocess.run([NM,'--extern-only','--format=posix',*paths],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,check=True).stdout
    for parts in map(str.split,text.splitlines()):
        if len(parts)>1: (used if parts[1] in 'Uvw' else defined).add(parts[0])
    return defined,used-defined


def shown(symbol):
    return subprocess.check_output(['/emsdk/upstream/bin/llvm-cxxfilt',symbol],text=True).strip()


def shared_inputs():
    """Identifies what every plugin and scene is compiled with."""
    shared=sha256()
    for path in (Path(__file__),ROOT/'upstream.lock',ROOT/'scripts/sandbox.py',*sorted((ROOT/'platform').rglob('*.h')),
                 *sorted((ROOT/'platform/plugins/web').rglob('*.cpp')),*sorted(path for path in (ROOT/'compat').rglob('*') if path.is_file()),
                 *sorted((ROOT/'build/modes').glob('*.h'))):
        shared.update(path.as_posix().encode()+path.read_bytes())
    return shared.hexdigest()


def compile_plugins(plugins,shared):
    """Compile each source that is not up to date. Returns {plugin: first error or None}."""
    def compile_source(job):
        name,source=job
        plugin,output=plugins[name],OUT/f'{name}-{Path(source).stem}.o'
        command=compile_unit(f"{plugin['folder']}/{source}",output,'-w','-include','platform/mode_edit.h','-include','platform/mode_settings.h',
            '-include','atlconv.h','-include','platform/plugins/access.h',f"-I{plugin['folder']}",
            *(f"-I{plugins[other]['folder']}" for other in needed(plugins,name)),f'-D{name.upper()}_EXPORTS',
            *(f'-D{export}={export}_{name}' for export in ('RoPlugin_Init',*plugin['exports'])))
        key=sha256(json.dumps([shared,command]).encode()).hexdigest()
        record=output.with_suffix('.json')
        if record.is_file():
            previous=json.loads(record.read_text(encoding='utf-8'))
            if previous['key']==key and (previous['error'] or output.is_file()): return name,previous['error']
        done=subprocess.run(command,cwd=ROOT,stderr=subprocess.PIPE,text=True,errors='replace')
        error=None
        if done.returncode:
            found=re.search(r'([^/\s]+:\d+):\d+: (?:fatal )?error: (.+)',done.stderr)
            error=f'{found[1]}: {found[2]}' if found else done.stderr[-300:].strip() or f'compiler exit {done.returncode}'
        record.write_text(json.dumps(dict(key=key,error=error)),encoding='utf-8')
        return name,error
    jobs=[(name,source) for name,plugin in plugins.items() if not plugin['reason'] for source in plugin['sources']]
    errors={}
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        for name,error in pool.map(compile_source,jobs): errors[name]=errors.get(name) or error
    return errors


def compile_scenes(shared):
    """The desktop manager's preview scenes, which are part of the client but start only in a preview. Returns their objects."""
    headers=sha256(shared.encode())
    for path in sorted(path for path in preview_scenes.OUT.rglob('*') if path.is_file() and path.suffix!='.cpp'):
        headers.update(path.as_posix().encode()+path.read_bytes())
    jobs=[*(preview_scenes.OUT/preview_scenes.FOLDER/f'{name}.cpp' for name in preview_scenes.SOURCES),preview_scenes.OUT/'BenchmarkScene.cpp',
          ROOT/'platform/plugins/preview/scene.cpp']
    def compile_source(path):
        output=OUT/f'scene-{path.stem}.o'
        command=compile_unit(path,output,'-w','-include','platform/mode_edit.h','-include','platform/mode_settings.h','-include','atlconv.h',
            '-include','platform/plugins/access.h','-include','platform/plugins/preview/names.h','-Iupstream/rodecomp/ThirdParty/jsoncpp/include',
            f"-I{(preview_scenes.OUT/preview_scenes.FOLDER).relative_to(ROOT).as_posix()}",f'-DRoPlugin_Init=RoPlugin_Init_{path.stem}',
            f'-DRoPlugin_Shutdown=RoPlugin_Shutdown_{path.stem}')
        key,record=sha256(json.dumps([headers.hexdigest(),command]).encode()+path.read_bytes()).hexdigest(),output.with_suffix('.key')
        if output.is_file() and record.is_file() and record.read_text()==key: return output
        record.unlink(missing_ok=True)
        subprocess.run(command,cwd=ROOT,check=True)
        record.write_text(key)
        return output
    with ThreadPoolExecutor(os.cpu_count()) as pool: return list(pool.map(compile_source,jobs))


def build():
    """Run on the host: find the plugins, then compile in the container."""
    from sandbox import run
    OUT.mkdir(parents=True,exist_ok=True)
    plugins=discover()
    page=dict(recommended=recommend(plugins),texts=translations(plugins),window=window_texts(),previews=preview_scenes.catalog(plugins))
    (OUT/'rooms.bin').write_bytes(preview_scenes.rooms())
    media=preview_scenes.media(plugins)
    page['previews']['media']=list(media)
    (OUT/'media.json').write_text(json.dumps(media,ensure_ascii=False),encoding='utf-8')
    preview_scenes.prepare()
    (OUT/'found.json').write_text(json.dumps(plugins),encoding='utf-8')
    (OUT/'page.json').write_text(json.dumps(page,ensure_ascii=False),encoding='utf-8')
    run('python3','-B','scripts/plugin_units.py','--inside')


def inside():
    adapt_sdk()
    plugins=json.loads((OUT/'found.json').read_text(encoding='utf-8'))
    subprocess.run(compile_unit(ROOT/'platform/plugins/host.cpp',OUT/'host.o'),cwd=ROOT,check=True)
    shared=shared_inputs()
    errors=compile_plugins(plugins,shared)
    scenes=compile_scenes(shared)
    # Compiled here only to know what they define.
    sources=[OUT/f'source-{Path(source).stem}.o' for source in LINKED_SOURCES]
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        list(pool.map(lambda pair: subprocess.run(compile_unit(*pair,'-w'),cwd=ROOT,check=True),zip(LINKED_SOURCES,sources)))
    game=[*sorted((ROOT/'build/modes').glob('*.o')),*sources,OUT/'host.o']
    types={}
    for path in game: types.update((name,entry) for name,entry in read_object(path)[0].items() if entry[2])
    known=symbols(game)[0]|symbols(sorted(LIBRARIES.glob('*.a')))[0]
    # The linker and the JavaScript side provide the rest of what a C name may mean here.
    def absent(name): return name not in known and f'__em_js__{name}' not in known and not re.match(r'__|_?emscripten_|invoke_',name)

    linked,left,points,named,objects={},{},{},{},[]
    def link(name,plugin):
        """Add a plugin to the build. Returns why that is impossible, or None."""
        if plugin['reason'] or errors.get(name): return plugin['reason'] or errors[name]
        for other in plugin['manifest'].get('dependencies',{}):
            if other not in linked and other not in PROVIDED: return f'it needs {other}'
        paths=[OUT/f'{name}-{Path(source).stem}.o' for source in plugin['sources']]
        if why:=add(paths,plugin['named']): return why
        linked[name]=plugin['manifest']
        return None
    def add(paths,decorations):
        """Link objects and give the functions they hook a slot. Returns why that is impossible, or None."""
        defined,used=symbols(paths)
        hooks={function:None for path in paths for function in sorted(read_object(path)[1]) if function in types}
        names={decorated:native_name(decorated) for decorated in decorations}
        for decorated,function in names.items():
            if function not in types: return f'it needs {decorated}, which this client does not have'
            hooks.setdefault(function,None)
        for symbol in sorted(used):
            # ro::VirtualTarget<&Class::Function>::target names the function inside the template argument.
            if found:=re.fullmatch(r'_ZN2ro13VirtualTargetIXadL(_Z\w+)EEE6targetE',symbol):
                if found[1] not in types: return f'it hooks {shown(found[1])}, which this client does not have'
                hooks[found[1]]=symbol
            elif absent(symbol) and f'__em_js__{symbol}' not in defined: return f'it needs {shown(symbol)}, which this client does not have'
        if wide:=[function for function in hooks if any('?' in part for part in types[function][:2])]: return f'it hooks {shown(wide[0])}, whose parameters are not supported'
        # A second copy of an inline function is normal. Of anything else it would stop the link.
        listing=subprocess.check_output([NM,'--extern-only','--defined-only','--format=posix',*paths],text=True)
        for parts in map(str.split,listing.splitlines()):
            if len(parts)>1 and parts[1] in 'TDBR' and parts[0] in known: return f'{shown(parts[0])} exists twice'
        known.update(defined)
        for function,target in hooks.items(): points[function]=target or points.get(function)
        named.update(names)
        objects.extend(path.relative_to(ROOT).as_posix() for path in paths)
        return None
    for name,plugin in plugins.items():
        if why:=link(name,plugin): left[name]=why
    if why:=add(scenes,['?GetRenderSystemHolder@@YAPAURenderSystemHolder@@XZ']): raise ValueError(f'The preview scenes cannot be linked: {why}')
    (OUT/'table.cpp').write_text(table(linked,named),encoding='utf-8')
    subprocess.run(compile_unit(OUT/'table.cpp',OUT/'table.o'),cwd=ROOT,check=True)
    # A constructor has a second name here, for complete objects. MSVC has one function, so both share a slot.
    complete={name.replace('C2E','C1E'):name for name in named.values() if 'C2E' in name and name.replace('C2E','C1E') in types}
    for name in complete: points.pop(name,None)
    (OUT/'stubs.s').write_text(stubs(points,types,complete),encoding='utf-8')
    subprocess.run(['emcc','-c',OUT/'stubs.s','-o',OUT/'stubs.o'],check=True)
    objects+=[f'build/modes/plugins/{name}.o' for name in ('host','table','stubs')]
    (OUT/'link.txt').write_text('\n'.join([*objects,*(f'-Wl,--wrap={name}' for name in (*points,*complete))])+'\n',encoding='utf-8')
    page=json.loads((OUT/'page.json').read_text(encoding='utf-8'))
    texts={language:{key:text for key,text in found.items() if key.split('.')[0] in linked} for language,found in page['texts'].items()}
    recommended=set(page['recommended'])
    # The plugins one needs come before it.
    for name in reversed(linked):
        if name in recommended: recommended.update(linked[name].get('dependencies',{}))
    (OUT/'manifests.json').write_text(json.dumps(dict(plugins=linked,recommended=[name for name in linked if name in recommended],left=left,
        texts=texts,window=page['window'],previews=page['previews']),indent=1,ensure_ascii=False),encoding='utf-8')
    print(f'{len(linked)} plugins linked, {len(points)} hook points, {len(left)} left out')
    for name,why in left.items(): print(f'  {name}: {why}')


if __name__=='__main__': inside() if '--inside' in sys.argv else build()
