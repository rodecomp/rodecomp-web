"""Compile the pinned Lua C units and exercise their restricted wasm32 host."""
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
LUA = 'upstream/rodecomp/ThirdParty/lua'
UNITS = ('lapi lauxlib lcode ldebug ldo ldump lfunc lgc llex lmathlib lmem '
         'lobject lopcodes lparser lstate lstring ltable ltm lundump lvm lzio')
out = ROOT / 'build/lua'
out.mkdir(exist_ok=True, parents=True)
shutil.copyfile(ROOT / LUA / 'COPYRIGHT', out / 'COPYRIGHT')
compile_c = ['sh', '-ec', 'cd build/lua && emcc -O2 -c ' + ' '.join(
    f'../../{LUA}/src/{unit}.c' for unit in UNITS.split())]
args = ['em++', '-O2', '-std=c++20', '-I.', f'-I{LUA}/src',
        *(f'build/lua/{unit}.o' for unit in UNITS.split()),
        'platform/lua/Runtime.cpp', 'tests/lua/contracts.cpp',
        '-sENVIRONMENT=node', '-sFILESYSTEM=0', '-sABORTING_MALLOC=0',
        '-sSTACK_SIZE=1048576', '-o', 'build/lua/contracts.js']
for command in (compile_c, args, ['node', 'build/lua/contracts.js']):
    subprocess.run([sys.executable, 'scripts/sandbox.py', *command], cwd=ROOT, check=True)
