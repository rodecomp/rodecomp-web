"""Materialize missing independent pins without changing existing worktrees.

--latest first moves upstream.lock to the newest plugins and the game they were made for. It needs an empty upstream/.
"""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile
import time

from sandbox import ROOT, snapshot


def checkout(upstream, name, pin):
    target = upstream / name
    if target.exists():
        return
    with tempfile.TemporaryDirectory(dir=upstream) as staging:
        repo = Path(staging) / name
        subprocess.run(['git', 'init', '-q', repo], check=True)

        def git(*args):
            subprocess.run(['git', '-C', repo, *args], check=True)

        git('config', 'core.autocrlf', 'false')
        git('remote', 'add', 'origin', pin['url'])
        git('fetch', '--depth=1', '--no-tags', 'origin', pin['sha'])
        git('checkout', '--detach', pin['sha'])
        # On Windows another process can hold the new files for a while, which blocks the rename.
        deadline = time.monotonic() + 120
        while True:
            try:
                repo.rename(target)
                return
            except PermissionError:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(1)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--latest', action='store_true')
    options = parser.parse_args()
    lock = ROOT / 'upstream.lock'
    pins = json.loads(lock.read_text(encoding='utf-8'))
    upstream = ROOT / 'upstream'
    upstream.mkdir(exist_ok=True)
    if options.latest:
        if any(upstream.iterdir()):
            parser.error('--latest needs an empty upstream folder')
        newest = subprocess.check_output(['git', 'ls-remote', pins['plugins']['url'], 'HEAD'], text=True).split()[0]
        pins['plugins']['sha'] = newest
        checkout(upstream, 'rodecomp-plugins', pins['plugins'])
        link = subprocess.check_output(['git', '-C', upstream / 'rodecomp-plugins', 'ls-tree', 'HEAD', 'rodecomp'], text=True).split()[2]
        pins['game']['sha'] = pins['plugins']['game_gitlink'] = link
        lock.write_text(json.dumps(pins, indent=2) + '\n', encoding='utf-8', newline='\n')
    checkout(upstream, 'rodecomp', pins['game'])
    checkout(upstream, 'rodecomp-plugins', pins['plugins'])
    # The preview scenes and the look of the desktop manager have a pin of their own.
    checkout(upstream, 'rodecomp-scenes', dict(url=pins['plugins']['url'], sha=pins['scenes']['sha']))
    # The effect plugins' shader compiler and interface (platform/plugins/web/RenderLayer).
    checkout(upstream, 'reshade', pins['reshade'])
    print(json.dumps(snapshot(), indent=2))
