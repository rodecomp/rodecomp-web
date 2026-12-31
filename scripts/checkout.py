"""Materialize missing independent pins without changing existing worktrees."""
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
    pins = json.loads((ROOT / 'upstream.lock').read_text(encoding='utf-8'))
    upstream = ROOT / 'upstream'
    upstream.mkdir(exist_ok=True)
    checkout(upstream, 'rodecomp', pins['game'])
    checkout(upstream, 'rodecomp-plugins', pins['plugins'])
    # The preview scenes and the look of the desktop manager come from a newer version of the plugins.
    checkout(upstream, 'rodecomp-scenes', dict(url=pins['plugins']['url'], sha=pins['scenes']['sha']))
    # The effect plugins' shader compiler and interface (platform/plugins/web/RenderLayer).
    checkout(upstream, 'reshade', pins['reshade'])
    print(json.dumps(snapshot(), indent=2))
