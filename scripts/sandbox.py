"""Run build commands with read-only inputs and verify source purity on exit."""
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / 'build'
IMAGE = 'emscripten/emsdk@sha256:90b757eb11fa9a0e3ce4d2d9f76d932a56018e4accc37b5a28b2783751e60eb7'


def snapshot():
    pins = json.loads((ROOT / 'upstream.lock').read_text())
    result = {}
    for key, name in [('game', 'rodecomp'), ('plugins', 'rodecomp-plugins'), ('scenes', 'rodecomp-scenes'), ('reshade', 'reshade')]:
        repo = ROOT / 'upstream' / name

        def git(*args):
            return subprocess.check_output(['git', '--no-optional-locks', '-C', repo, *args], text=True).strip()

        head = git('rev-parse', 'HEAD')
        status = git('status', '--porcelain', '--ignored', '--untracked-files=all')
        if head != pins[key]['sha'] or status or git('rev-parse', '--abbrev-ref', 'HEAD') != 'HEAD':
            raise RuntimeError(f'{name}: expected clean detached {pins[key]["sha"]}, got {head}\n{status}')
        result[key] = dict(commit=head, tree=git('rev-parse', 'HEAD^{tree}'), status=status)
        if key == 'plugins': link = git('ls-tree', 'HEAD', 'rodecomp').split()[2]
    pairing = dict(game=result['game']['commit'], plugins=result['plugins']['commit'], game_gitlink=link)
    if link != pins['plugins']['game_gitlink']:
        raise RuntimeError('Plugin gitlink mismatch')
    if 'comparison' in pins or link != pairing['game']:
        if pins.get('comparison') != pairing:
            raise RuntimeError('Unreviewed comparison pairing')
        result['comparison'] = pairing
    return result


def source_mount(pins):
    """Copy the pinned sources once: reading them through a desktop bind mount dominates builds."""
    if sys.platform == 'linux':
        return []
    volume = 'rodecomp-web-' + '-'.join(pins[key]['tree'][:12] for key in ('game', 'plugins', 'scenes', 'reshade'))
    subprocess.run(['docker', 'run', '--rm', '--network=none', '-v', f'{ROOT / "upstream"}:/in:ro',
                    '-v', f'{volume}:/out', IMAGE, 'sh', '-ec', '''
        exec 9>/out/.lock
        flock 9
        test -f /out/.complete && exit 0
        tar -C /in --exclude=.git -cf /tmp/sources.tar .
        tar -C /out -xf /tmp/sources.tar
        touch /out/.complete'''], check=True)
    return ['-v', f'{volume}:/src/upstream:ro']


def run(*command):
    before = snapshot()
    BUILD.mkdir(exist_ok=True)
    (BUILD / 'inputs.json').write_text(json.dumps(before, indent=2) + '\n')
    try:
        owner = ['--user', f'{os.getuid()}:{os.getgid()}', '-e', 'HOME=/tmp'] if sys.platform == 'linux' else []
        subprocess.run(['docker', 'run', '--rm', '--network=none', *owner, '-v', f'{ROOT}:/src:ro',
                        *source_mount(before), '-v', f'{BUILD}:/src/build:rw', '-w', '/src', IMAGE, *command],
                       check=True)
    finally:
        if snapshot() != before:
            raise RuntimeError('Upstream changed during build')


if __name__ == '__main__':
    if not sys.argv[1:]:
        sys.exit('Usage: python scripts/sandbox.py COMMAND [ARG ...]')
    run(*sys.argv[1:])
