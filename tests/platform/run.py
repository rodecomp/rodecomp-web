"""Run from any directory with Python 3; Docker uses the pinned offline SDK."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
from window_lifetimes import ADAPTED_UNITS, source  # noqa: E402


def run(*args):
    subprocess.run([sys.executable, *args], cwd=ROOT, check=True)


if __name__ == '__main__':
    run('compat/src/generate_cp949.py')
    run('scripts/sandbox.py', 'em++', '-std=c++20', '-O2', '-Wall', '-Wextra', '-Werror',
        '-Icompat/include', '-Ibuild/platform', '-Iupstream/rodecomp/Source',
        'compat/src/path_encoding.cpp', 'compat/src/simulation_clock.cpp',
        'upstream/rodecomp/Source/Client/Application/Timer.cpp', 'tests/platform/contracts.cpp',
        '-sENVIRONMENT=node', '-o', 'build/platform/contracts.js')
    run('scripts/sandbox.py', 'node', 'build/platform/contracts.js')
    # As in the client: the name only, without the archive files that follow it.
    unit = 'Archive/PakName.cpp'
    digest, cuts = ADAPTED_UNITS[unit]
    lines = source(unit, digest)[1].splitlines(keepends=True)
    for first, last, _ in reversed(cuts):
        del lines[first - 1:last]
    (ROOT / 'build/platform/PakName.cpp').write_bytes(b''.join(lines))
    run('scripts/sandbox.py', 'em++', '-std=c++20', '-O2', '-fdeclspec', '-include', 'windows.h',
        '-Icompat/include', '-Iupstream/rodecomp/Source', 'tests/platform/ownership.cpp',
        'build/platform/PakName.cpp',
        'upstream/rodecomp/Source/Utility/Async/NRecycleObjectPoolMgr.cpp',
        'upstream/rodecomp/Source/Utility/Threading/NSyncObject.cpp',
        '-sENVIRONMENT=node', '-o', 'build/platform/ownership.js')
    run('scripts/sandbox.py', 'node', 'build/platform/ownership.js')
