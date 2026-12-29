"""Generate an isolated, reviewed subset; never fall back to upstream includes."""
import argparse
import hashlib
from pathlib import Path
import re
import tempfile
import tomllib

from audit import GAME, check, load, save, translate
from sandbox import ROOT, BUILD, snapshot

POLICY = ROOT / 'adapters/profiles.toml'
PROFILES = ('viewer', 'client')
OPERATIONS = ('unchanged', 'compatibility', 'substitution', 'structural', 'replacement', 'exclude')
INCLUDE = re.compile(rb'^\s*#\s*include\s*"([^"\n]+)"', re.M)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def classify(manifest, policy, profile):
    units = manifest['units']
    if policy['schema'] != 1 or profile not in PROFILES or not policy['exclusion']:
        raise ValueError('Unknown schema/profile or missing exclusion rationale')
    if digest('\n'.join(sorted(units)).encode()) != policy['membership']:
        raise ValueError('Unreviewed TU membership: compare audit.py --all --previous with prior inventory')
    owners, ids = {}, set()
    for rule in policy['rule']:
        key, source, op = rule['id'], rule['source'], rule['operation']
        if not key or key in ids or op not in OPERATIONS or not rule['tests']:
            raise ValueError(f'{key}: duplicate id, unsupported operation or missing tests')
        ids.add(key)
        if not rule['profiles'] or not set(rule['profiles']) <= set(PROFILES):
            raise ValueError(f'{key}: invalid profile')
        if op == 'compatibility':
            if not source.startswith('Source/') or not source.endswith(('.h', '.hpp')):
                raise ValueError(f'{key}: expected header')
        elif source not in units:
            raise ValueError(f'{key}: unknown source {source}')
        if op in ('structural', 'replacement'):
            for field in ('symbol', 'signature', 'expected_matches', 'requires', 'postconditions', 'fingerprint', 'transform', 'baseline_revision'):
                if not rule.get(field):
                    raise ValueError(f'{key}: missing {field}')
            if rule['expected_matches'] != 1:
                raise ValueError(f'{key}: ambiguous match policy')
        if op in ('substitution', 'compatibility'):
            for field in ('implementation', 'fingerprint', 'exports', 'initialization', 'teardown'):
                if not rule.get(field):
                    raise ValueError(f'{key}: missing {field}')
        if profile in rule['profiles']:
            if source in owners:
                raise ValueError(f'{key}: conflicting owner for {source}')
            owners[source] = rule
    return owners


def materialize(source, rule, original, profile):
    op = rule['operation'] if rule else 'unchanged'
    if op in ('compatibility', 'substitution'):
        if digest(original) != rule['fingerprint']:
            raise ValueError(f"{rule['id']}: replaced source changed; review obligations")
        path = rule['implementation']
        check(ROOT / 'compat', path)
        data = (ROOT / 'compat' / path).read_bytes()
        return data, [dict(original=[0,len(original)], generated=[0,len(data)], implementation=path)]
    if op in ('structural', 'replacement'):
        from structural import apply
        return apply(original, dict(rule, operation=rule['transform'], profile=profile))
    if op != 'unchanged':
        raise ValueError(f'{source}: excluded dependency')
    return original, []


def stage(root, directory, profile, manifest, policy):
    owners = classify(manifest, policy, profile)
    selected = sorted(s for s, r in owners.items() if r['operation'] not in ('exclude', 'compatibility'))
    if not selected:
        raise ValueError('Empty profile')
    pending = list(selected)
    files = {}
    while pending:
        source = pending.pop()
        if source in files:
            continue
        check(root, source)
        rule = owners.get(source)
        original = (root / source).read_bytes()
        if rule and rule['operation'] in ('replacement', 'structural'):
            rule = dict(rule, input_revision=policy['input_revision'])
        data, edits = materialize(source, rule, original, profile)
        target = directory / source
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        files[source] = dict(input=digest(original), output=digest(data), edits=edits,
                             rule=rule['id'] if rule else 'include')
        if source in selected:
            shape = manifest['shapes'][manifest['units'][source]]
            args, omitted = translate(root, source, shape)
            if args[0] != 'em++' or '-std=c++20' not in args:
                raise ValueError(f'{source}: unsupported profile flags')
            prelude = root / 'Source/Linkage' / (source + '.h')
            if prelude.is_file() != bool(rule.get('prelude')):
                raise ValueError(f'{source}: review linkage prelude')
            files[source].update(prelude=rule.get('prelude'), omitted=omitted,
                                 flags=[a for a in args if a.startswith(('-D', '-std=', '-fexceptions'))])
        for raw in INCLUDE.findall(data):
            name = raw.decode().replace('\\', '/')
            for parent in ((root / source).parent, root / 'Source'):
                candidate = (parent / name).resolve()
                if not candidate.is_relative_to(root):
                    raise ValueError(f'{source}: include escaped checkout: {name}')
                if candidate.is_file():
                    pending.append(candidate.relative_to(root).as_posix())
                    break
            else:
                raise ValueError(f'{source}: unresolved include {name}')
    unused = set(owners) - set(files) - {s for s,r in owners.items() if r['operation'] == 'exclude'}
    if unused:
        raise ValueError(f'Unmatched overrides: {sorted(unused)}')
    return dict(profile=profile, selected=selected, files=files, exclusion=policy['exclusion'],
                excluded=sorted(set(manifest['units']) - set(selected)))


def generate(profile):
    pins = snapshot()
    base = BUILD / 'overlay'
    base.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=base) as temp:
        staging = Path(temp) / 'tree'
        try:
            policy = tomllib.loads(POLICY.read_text(encoding='utf-8'))
            policy['input_revision'] = pins['game']['commit']
            metadata = stage(GAME, staging, profile, load(GAME / 'data/compile.json'), policy)
        except (ValueError, KeyError) as error:
            raise ValueError(f'{pins}: python scripts/adapt.py --profile {profile}: {error}') from error
        metadata.update(inputs=pins, policy=digest(POLICY.read_bytes()), generator=digest(Path(__file__).read_bytes()))
        save(staging / 'sources.json', metadata)
        if pins != snapshot():
            raise RuntimeError('Source inputs changed')
        destination = base / profile
        old = Path(temp) / 'old'
        if destination.exists():
            destination.rename(old)
        try:
            staging.rename(destination)
        except OSError:
            if old.exists():
                old.rename(destination)
            raise
    return metadata


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--profile', choices=PROFILES, required=True)
    print(generate(parser.parse_args().profile)['selected'])
