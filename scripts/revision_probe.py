"""Exercise the shared compiler with two historical source snapshots, never moving HEAD."""
import argparse
from pathlib import Path
import subprocess
import tempfile
import tomllib

import adapt
from audit import load, save
from sandbox import BUILD, ROOT, run

REVISIONS = ['fff06c22cfa5abbfed24b598753c9e12e76e3b01', '5da84b5358e4bbc3d83e2c6c67eacac6815ee8b6']
MEMBERSHIP = '447b3aaf31aa69f627419d0dd3a3e5161f5163de7c14b9b3c43eff4908a3bef1'


def main(repo):
    policy = tomllib.loads(adapt.POLICY.read_text())
    policy['membership'] = MEMBERSHIP
    for rule in policy['rule']:
        if rule['id'] in ('grid','packet-data'):
            rule.pop('prelude')  # These two prelude headers did not yet exist.
    parent = BUILD / 'overlay'
    parent.mkdir(exist_ok=True, parents=True)
    results = []
    with tempfile.TemporaryDirectory(dir=parent) as temp:
        base = Path(temp)
        for number, revision in enumerate(REVISIONS + REVISIONS[-1:]):
            root = base / str(number)
            paths = ['data/compile.json', 'Source/UI/Layout/WindowCoordinates.h',
                     'Source/Linkage/Source/Render/Device/RenderBackends.cpp.h']
            for rule in policy['rule']:
                paths.extend([rule['source'], rule['source'][:-4] + '.h'])
            for path in paths:
                target = root / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(subprocess.check_output(['git', '-C', repo, 'show', revision + ':' + path]))
            for folder in ('ThirdParty/fmt/include','ThirdParty/jsoncons/include'):
                subprocess.run(['git','-C',repo,'cat-file','-e',revision+':'+folder], check=True)
                (root / folder).mkdir(parents=True)
            if number == 2:
                policy['rule'] = [r for r in policy['rule'] if r['id'] != 'packet-data']
            view = base / 'slice'
            meta = adapt.stage(root, view, 'client', load(root / 'data/compile.json'), policy)
            meta.update(inputs={'game':revision}, policy=adapt.digest(adapt.POLICY.read_bytes()),
                        generator=adapt.digest(Path(adapt.__file__).read_bytes()))
            save(view / 'sources.json', meta)
            out = root / 'artifacts'
            out.mkdir()
            run('python3','-B','-c','import sys; sys.path.insert(0,"scripts"); import build; '
                'build.compile_slice(sys.argv[1],"Debug",sys.argv[2])', view.relative_to(parent).as_posix(), out.relative_to(ROOT).as_posix())
            records = load(out / 'build.json')['objects']
            results.append({r['unit']:r['key'] for r in records})
            if number == 1:
                changed = [name for name,key in results[1].items() if results[0][name] != key]
                if len(changed) != 1 or not changed[0].endswith('/PacketQueue.cpp'):
                    raise RuntimeError(f'Unexpected invalidation set: {changed}')
                if any(not r['cached'] for r in records if r['unit'] not in changed):
                    raise RuntimeError('Unchanged consumer rebuilt')
            if number == 2:
                removed, = set(results[1]) - set(results[2])
                if results[1][removed] in (out / 'link-map.txt').read_text():
                    raise RuntimeError('Removed object survived the link')
            # Never permit deleted sources to survive between staged snapshots.
            view.rename(root / 'generated')
    save(BUILD / 'revision-probe.json', dict(revisions=REVISIONS, keys=results))
    print('Only PacketQueue.cpp invalidated; deleted object absent from final link')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('repository', type=Path)
    main(parser.parse_args().repository)
