"""Run after scripts/fixtures.py."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
subprocess.run([sys.executable, 'platform/codec/generate.py'], cwd=ROOT, check=True)
fixtures = 'build/fixtures/probe-v1/data/'
args = ['em++', '-std=c++20', '-fexceptions', '-fdeclspec', '-I.', '-Ibuild/codec',
        '-Iupstream/rodecomp/Source', 'platform/codec/Decode.cpp', 'tests/codec/contracts.cpp',
        '-sENVIRONMENT=node', '-o', 'build/codec/contracts.js']
for file in ('texture/corners.bmp', 'sprite/probe.spr', 'sprite/probe.act'):
    args.extend(['--embed-file', fixtures + file + '@/' + Path(file).name])
for command in (args, ['node', 'build/codec/contracts.js']):
    subprocess.run([sys.executable, 'scripts/sandbox.py', *command], cwd=ROOT, check=True)
