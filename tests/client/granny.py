"""Compare platform/mode_granny.cpp with the client's own granny2.dll on the client's .gr2 files.

Windows only. Needs the client content folder and an x86 MSVC toolchain in the layout that
rodecomp's build_exe.py uses. All output, which includes private content, stays in build/granny.
"""
import argparse
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'local'),str(ROOT/'scripts')]
from sandbox import run as sandbox
from serve import Content

MODELS={'guildflag90_1':(),'empelium90_0':(),'treasurebox_2':('2_damage','2_dead'),
        'kguardian90_7':('7_attack','7_damage','7_dead','7_move'),
        'aguardian90_8':('8_attack','8_damage','8_dead','8_move'),
        'sguardian90_9':('9_attack','9_damage','9_dead','9_move')}
OUTPUT=ROOT/'build/granny'


def newest(folder,pattern):
    found=sorted(folder.glob(pattern))
    if not found: raise SystemExit(f'Missing {pattern} in {folder}')
    return found[-1]


def build_native(toolchain):
    tools=newest(toolchain/'VC/Tools/MSVC','*')
    kit=toolchain/'Program Files/Windows Kits/10'
    include,library=newest(kit/'Include','10.*'),newest(kit/'Lib','10.*')
    env={**os.environ,'INCLUDE':';'.join(map(str,(tools/'include',include/'ucrt',include/'um',include/'shared'))),
         'LIB':';'.join(map(str,(tools/'lib/x86',library/'ucrt/x86',library/'um/x86')))}
    subprocess.run([tools/'bin/Hostx64/x86/cl.exe','/nologo','/std:c++17','/EHsc','/O2','/MT','/D_CRT_SECURE_NO_WARNINGS',
                    '/Fenative.exe',ROOT/'tests/client/granny.cpp'],cwd=OUTPUT,env=env,check=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--content',type=Path,required=True)
    parser.add_argument('--toolchain',type=Path,default=os.environ.get('RODECOMP_TOOLCHAIN'))
    options=parser.parse_args()
    if not options.toolchain: parser.error('--toolchain or RODECOMP_TOOLCHAIN is required')
    OUTPUT.mkdir(parents=True,exist_ok=True)
    content=Content(options.content)
    for table,kind in ((content.archive,'archive'),(content.loose,'loose')):
        for name in table:
            if name.endswith('.gr2'): (OUTPUT/name.rsplit('/',1)[1]).write_bytes(content.read(kind,name))
    shutil.copy2(options.content/'granny2.dll',OUTPUT)
    build_native(Path(options.toolchain))
    jobs={model:[f'{name}.gr2' for name in (model,model,*animations)] for model,animations in MODELS.items()}
    sandbox('sh','-ec','''
        em++ -std=c++20 -O2 -fexceptions -fdeclspec -Wno-ignored-attributes -include windows.h -Icompat/include -Iupstream/rodecomp/Source \
            -sNODERAWFS=1 -sALLOW_MEMORY_GROWTH=1 -sEXIT_RUNTIME=1 \
            platform/mode_granny.cpp platform/granny/codec.cpp tests/client/granny.cpp -o build/granny/web.js
        cd build/granny
        '''+'\n'.join(f'node web.js {model}.web.bin {" ".join(files)} > {model}.web.txt' for model,files in jobs.items()))
    failed=False
    for model,files in jobs.items():
        with (OUTPUT/f'{model}.native.txt').open('wb') as log:
            subprocess.run([OUTPUT/'native.exe',f'{model}.native.bin',*files],cwd=OUTPUT,stdout=log,check=True)
        native,web=((OUTPUT/f'{model}.{side}.txt').read_text(encoding='latin-1').splitlines() for side in ('native','web'))
        different=[(i,a,b) for i,(a,b) in enumerate(zip(native,web)) if a!=b]
        if len(native)!=len(web) or native[-1]!='done': different.append((min(len(native),len(web)),len(native),len(web)))
        data=[(OUTPUT/f'{model}.{side}.bin').read_bytes() for side in ('native','web')]
        worst={}
        at=0
        moment=''
        if len(data[0])==len(data[1]):
            for line in native:
                if line.startswith(('time','animation')): moment=line if line.startswith('time') else line+' '
                if not line.endswith(' floats'): continue
                name,count=line.split()[0],int(line.split()[1])
                a,b=(struct.unpack_from(f'<{count}f',side,at) for side in data)
                at+=4*count
                error=max((abs(x-y) if x==x and y==y else float('inf') for x,y in zip(a,b)),default=0)
                if error>=worst.get(name,(-1,))[0]: worst[name]=(error,max(map(abs,a),default=0),moment)
        else: different.append(('floats',len(data[0]),len(data[1])))
        # Positions are in model units, about 40 for the tallest model.
        bad=bool(different) or any(error>0.002 for error,_,_ in worst.values())
        failed|=bad
        print(model,'FAIL' if bad else 'PASS',f'{len(native)} lines, {at//4} floats')
        for name,(error,size,when) in worst.items(): print(f'  {name}: largest difference {error:.2g} among values up to {size:.4g} ({when})')
        for item in different[:6]: print('  differs',item)
    return failed


if __name__=='__main__': sys.exit(main())
