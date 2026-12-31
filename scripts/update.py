"""Isolate source pairs, collect probe evidence, and switch local release manifests.

--check resolves both remote HEADs without updating local refs. --game-ref is a
full commit or branch in the clean independent game checkout, not a revspec.
--build prints a run directory under build/updates. --ci adds clean/incremental
profile verification. No probe, viewer or local fixture constitutes sign-off.

--promote RUN requires a separately reviewed JSON file (--review) and adjacent
.sig (ssh-keygen -Y sign -n rodecomp-release). Trusted release principals are
pinned in review/allowed_signers in the clean port commit. Each gate references
an actual evidence file in the review's evidence/ directory. The reviewer signs
its digest, exact run digest, expected previous version, protocol, server profile,
change dispositions and baseline decisions. --rollback VERSION only accepts the
immediate predecessor. Neither operation checks out sources or restarts services.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
REPOS = {'game': 'rodecomp', 'plugins': 'rodecomp-plugins'}
FRAME = 'Source/Client/Mode/GameMode.cpp'
GATES = ('purity inventory adapter build abi vfs webgl map ui gateway gameplay upgrade '
         'chromium firefox hardware deployment security performance distribution '
         'identity integrity middleware operator native-parity').split()


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def load(path):
    return json.loads(path.read_bytes())


def encode(data):
    return (json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def hash_file(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def identifier(value, size=64):
    require(isinstance(value, str) and re.fullmatch('[a-f0-9]{%d}' % size, value), 'Invalid immutable ID')
    return value


def files(root):
    require(root.is_dir() and not root.is_symlink(), f'Missing or linked {root.name}')
    result = {}
    for path in sorted(root.rglob('*')):
        require(not path.is_symlink() and path.resolve().is_relative_to(root.resolve()), 'Linked artifact')
        if not path.is_dir():
            require(path.is_file(), 'Non-file artifact')
            result[path.relative_to(root).as_posix()] = hash_file(path)
    require(result, f'Empty {root.name}')
    return result


def git(repo, *args):
    command = ['git', '--no-optional-locks', '--no-replace-objects', '-C', str(repo), *map(str, args)]
    result = subprocess.run(command, capture_output=True, env={**os.environ, 'GIT_TERMINAL_PROMPT': '0'})
    require(not result.returncode, f'{repo.name}: git {args[0]} failed')
    return result.stdout.decode('utf-8').rstrip('\n')


def clean(repo):
    require(Path(git(repo, 'rev-parse', '--show-toplevel')).resolve() == repo.resolve(), 'Not a repository root')
    require(not git(repo, 'status', '--porcelain', '--untracked-files=all', '--ignore-submodules=none'),
            f'Dirty release input: {repo.name}')
    return identifier(git(repo, 'rev-parse', '--verify', 'HEAD'), 40)


def gitlink(repo, sha):
    row = git(repo, 'ls-tree', identifier(sha, 40), '--', 'rodecomp')
    match = re.fullmatch(r'160000 commit ([a-f0-9]{40})\trodecomp', row)
    require(match, 'Expected plugin gitlink rodecomp')
    return match[1]


def pointers(lock):
    return dict(game=identifier(lock['game']['sha'], 40), plugins=identifier(lock['plugins']['sha'], 40),
                game_gitlink=identifier(lock['plugins']['game_gitlink'], 40))


def pair(base, game, plugins, link):
    lock = dict(schema=1, game=dict(url=base['game']['url'], sha=game),
                plugins=dict(url=base['plugins']['url'], sha=plugins, game_gitlink=link),
                # Both moved by hand: the port adapts these versions.
                scenes=dict(sha=identifier(base['scenes']['sha'], 40)),
                reshade=dict(url=base['reshade']['url'], sha=identifier(base['reshade']['sha'], 40)))
    if game != link:
        lock['comparison'] = pointers(lock)
    return lock


def fetch(repo, source, ref):
    git(repo, 'fetch', '--no-tags', '--no-recurse-submodules', '--depth=1', '--', source, ref)
    return identifier(git(repo, 'rev-parse', '--verify', 'FETCH_HEAD^{commit}'), 40)


def resolve(root, temp, base, game_ref=None):
    port = clean(root)
    old = pointers(base)
    tips = {}
    for key, name in REPOS.items():
        repo = temp / key
        repo.mkdir()
        git(repo, 'init', '--bare', '-q')
        source = base[key]['url']
        require(re.fullmatch(r'https://[\w.-]+/[\w./-]+', source) or Path(source).is_absolute() and
                not Path(source).drive.startswith('\\\\'), 'Expected HTTPS or absolute local Git path')
        local = root / 'upstream' / name
        if local.exists():
            clean(local)
            require(not git(local, 'status', '--porcelain', '--ignored'), f'Ignored files in {name}')
        tips[key] = fetch(repo, source, 'HEAD')
        if old[key] != tips[key]:
            require(fetch(repo, source, old[key]) == old[key], 'Missing baseline commit')
        if key == 'game' and game_ref is not None:
            if re.fullmatch('[a-f0-9]{40}', game_ref):
                ref = game_ref
            else:
                require(re.fullmatch(r'[A-Za-z0-9_][\w./-]*', game_ref), 'Unsafe game ref')
                ref = 'refs/heads/' + game_ref.removeprefix('refs/heads/')
                git(local, 'check-ref-format', ref)
            target = identifier(git(local, 'rev-parse', '--verify', ref + '^{commit}'), 40)
            require(fetch(repo, local, target) == target, 'Unavailable explicit game commit')
            tips[key] = target
    scenes = identifier(base['scenes']['sha'], 40)
    require(fetch(temp/'plugins', base['plugins']['url'], scenes) == scenes, 'Missing preview scenes commit')
    require(gitlink(temp/'plugins', old['plugins']) == old['game_gitlink'], 'Baseline pointer mismatch')
    link = gitlink(temp/'plugins', tips['plugins'])
    if link not in (tips['game'], old['game']):
        require(fetch(temp/'game', base['game']['url'], link) == link, 'Missing game gitlink target')
    g, p = old['game'], old['plugins']
    prior_port = identifier(base.get('port', port), 40)
    port_changes = git(root, 'diff', '--no-renames', '--name-only', '-z', prior_port, port).split('\0')
    return dict(port=port, previous_port=prior_port, port_changes=list(filter(None,port_changes)), tips=tips, pairs={
        'baseline': pair(base, g, p, old['game_gitlink']),
        'default': pair(base, link, tips['plugins'], link),
        'game-only': pair(base, tips['game'], p, old['game_gitlink']),
        'plugin-only': pair(base, g, tips['plugins'], link),
        'combined': pair(base, tips['game'], tips['plugins'], link)})


def checkout(target, source, sha):
    target.mkdir(parents=True)
    git(target, 'init', '-q')
    git(target, 'config', 'core.autocrlf', 'false')
    require(fetch(target, source, sha) == sha, 'Checkout mismatch')
    require(not re.search(r'^120000 ', git(target, 'ls-tree', '-r', sha), re.M), 'Linked input')
    git(target, 'checkout', '-q', '--detach', sha)


def frame(root, old, new):
    # Count candidates, including nested loops, before attempting any adaptation.
    from tree_sitter import Language, Parser
    import tree_sitter_cpp
    data = (root/'upstream/rodecomp'/FRAME).read_bytes()
    chunks = list(re.finditer(rb'(?m)^// FUNCTION: fn_21322\s*$', data))
    locations = []
    for match in chunks:
        end = data.find(b'\n// FUNCTION:', match.end())
        tree = Parser(Language(tree_sitter_cpp.language())).parse(data[match.start():None if end < 0 else end])
        node = tree.root_node
        require(not node.has_error, 'game-mode-frame: invalid C++')
        first = data.count(b'\n', 0, match.start()) + 1
        stack = [node]
        while stack:
            item = stack.pop()
            if item.type == 'while_statement':
                locations.append(f'{FRAME}:{first + item.start_point.row}:{1 + item.start_point.column}')
            stack.extend(reversed(item.named_children))
    require(len(chunks) == len(locations) == 1 and b'int CGameMode::Run()' in node.text,
            f'game-mode-frame owner=runtime {old} -> {new}: expected 1, actual {len(locations)} at {locations}')


def probe(root, ci):
    commands = ['audit.py --all', 'dependencies.py', 'adapt.py --profile viewer', 'adapt.py --profile client',
                'fixtures.py', 'viewer.py', 'check_viewer.py', 'sandbox.py em++ --version']
    if ci:
        commands += [f'verify.py --profile {profile} --browser chromium --compare'
                     for profile in ('viewer', 'client')]
        commands += ['contracts.py --before-link', 'link_modes.py', 'client_roots.py', '../tests/client/check.py']
    logs = root/'build/logs'
    logs.mkdir(parents=True)
    for index, command in enumerate(commands):
        log = logs/f'{index}.log'
        with log.open('wb') as stream:
            result = subprocess.run([sys.executable, '-B', *('scripts/'+command).split()], cwd=root,
                                    stdout=stream, stderr=subprocess.STDOUT)
        if result.returncode:
            with log.open(encoding='utf-8', errors='replace') as stream:
                first = next((line.strip() for line in stream if 'error:' in line.lower()), 'see local log')
            raise ValueError(f'python scripts/{command}: {first[:500].replace(str(root), "<root>")} ({log.name})')
        if command.startswith('verify.py '):
            profile = command.split()[2]
            for config in ('Debug', 'Release'):
                directory = root/'build/profiles'/profile/config
                for report in ('build.json','browser.json','equivalence.json'):
                    shutil.copyfile(directory/report, logs/f'{index}-{profile}-{config}-{report}')
        yield command


def signals(root):
    reports = root/'build/reports'
    rows = load(reports/'inventory.json')
    deps = load(reports/'dependencies.json')
    result = dict(units={r['source']:r['extra'] for r in rows},
                  shapes={r['source']:[r['shape'], r['arguments'], r['omitted']] for r in rows},
                  forced={r['source']:sorted(k for k in r['omitted'] if k.endswith('.h')) for r in rows},
                  syntax={r['source']:r.get('first_error') for r in rows}, imports=deps['imports'],
                  dependencies=deps['units'], services=deps['sites'], transformed={})
    for profile in ('viewer', 'client'):
        overlay = load(root/f'build/overlay/{profile}/sources.json')
        for path, data in overlay['files'].items():
            result['transformed'][profile+'/'+path] = [data['output'], data['edits']]
    return result


CATEGORIES = {'layouts':r'layout|\.h(pp)?$', 'shaders':r'shader|\.(fx|glsl|hlsl)$',
              'protocol':r'packet|network|gateway|protocol', 'services':r'service|imports|platform',
              'replacement':r'adapter|compat|renderer|gameMode|\.def$', 'baseline':r'fixture|golden|test'}


def changes(temp, before, after, baseline, current):
    result = {}
    for key in REPOS:
        paths = git(temp/key, 'diff', '--no-renames', '--name-only', '-z', before[key]['sha'], after[key]['sha']).split('\0')
        for path in filter(None, paths):
            tags = [name for name, pattern in CATEGORIES.items() if re.search(pattern, path, re.I)]
            for tag in tags or ['unknown']:
                result.setdefault(tag, []).append(key+'/'+path)
    for key, values in current.items():
        previous = baseline[key]
        changed = sorted(name for name in previous.keys() | values.keys()
                         if name not in previous or name not in values or previous[name] != values[name])
        if changed:
            result.setdefault(key, []).extend(changed)
    return result


def assets(path):
    manifest = load(path/'manifest.json')
    require(manifest['id'] and manifest['sha256'] == files(path/'data'), 'Missing, corrupt or mixed asset pack')
    return dict(id=manifest['id'], sha256=hash_file(path/'manifest.json'))


def package(root, out):
    for src, name in [('build/viewer','client'), ('gateway','gateway'), ('build/fixtures/probe-v1','assets')]:
        shutil.copytree(root/src, out/name, symlinks=True, ignore=shutil.ignore_patterns('__pycache__'))
    manifest = load(out/'assets/manifest.json')
    lock = load(root/'upstream.lock')
    text = (out/'client/version.js').read_text(encoding='utf-8').strip()
    require(text.startswith('export const ') and text.endswith(';'), 'Unknown viewer version format')
    info = json.loads(text.partition(' = ')[2][:-1])
    require(info['pins'] == {key:lock[key]['sha'] for key in REPOS} and info['content'] == manifest['id']
            and info['digests'] == manifest['sha256'], 'Mixed viewer source or asset pins')
    return dict(payload=files(out), assets=assets(out/'assets'), fixture=assets(root/'build/fixtures/probe-v1'),
                viewer=info['build'])


def build(root, temp, run, plan, ci):
    pairs = plan['pairs']
    old = pairs['baseline']
    results = {}
    seen = {}
    baseline = None
    for name, lock in pairs.items():
        key = (lock['game']['sha'], lock['plugins']['sha'])
        if key in seen:
            results[name] = results[seen[key]]
            continue
        seen[key] = name
        work = run/name
        entry = results[name] = dict(work=name, passed=False)
        try:
            checkout(work, root, plan['port'])
            for repo, folder in REPOS.items():
                checkout(work/'upstream'/folder, temp/repo, lock[repo]['sha'])
            checkout(work/'upstream/rodecomp-scenes', temp/'plugins', lock['scenes']['sha'])
            checkout(work/'upstream/reshade', lock['reshade']['url'], lock['reshade']['sha'])
            (work/'upstream.lock').write_bytes(encode(lock))
            frame(work, old['game']['sha'], key[0])
            entry['commands'] = []
            for command in probe(work, ci):
                entry['commands'].append(command)
                # Preserve the comparison even if a later runtime gate fails.
                if command == 'adapt.py --profile client':
                    current = signals(work)
                    entry['fingerprint'] = digest(encode(current))
                    if name == 'baseline':
                        baseline = current
                    require(baseline is not None, 'Baseline failed; comparison unavailable')
                    entry['changes'] = changes(temp, old, lock, baseline, current)
                    if plan['port_changes']:
                        entry['changes']['port'] = plan['port_changes']
            for repo, folder in REPOS.items():
                require(clean(work/'upstream'/folder) == lock[repo]['sha'], 'Input drift')
            for name in ('scenes', 'reshade'):
                folder = work/'upstream'/('rodecomp-scenes' if name == 'scenes' else name)
                require(clean(folder) == lock[name]['sha'], 'Input drift')
            if key == (plan['tips']['game'], plan['tips']['plugins']):
                entry.update(package(work, run/'payload'))
                entry['adapter'] = digest(encode(dict(rules=files(work/'adapters'),
                    scripts={name:hash_file(work/'scripts'/name) for name in ('adapt.py','structural.py','projection.py')})))
                entry['sdk'] = (work/'build/logs/7.log').read_text(encoding='utf8').strip()
                entry['profiles'] = {p.relative_to(work).as_posix():hash_file(p)
                                     for p in (work/'build/profiles').glob('*/*/build.json')}
                if ci:
                    require(len(entry['profiles']) == 4, 'Incomplete clean profile matrix')
                    entry['browser'] = {p.relative_to(work).as_posix():load(p)[0]
                                        for p in (work/'build/profiles').glob('*/*/browser.json')}
                    require(len(entry['browser']) == 4, 'Missing browser runs')
            entry['passed'] = True
        except (ValueError, KeyError, OSError) as exc:
            entry['failure'] = str(exc).replace(str(work), '<work>')
            entry['reproduce'] = (f'python scripts/update.py --frame {work.relative_to(root).as_posix()}'
                                  if 'game-mode-frame' in str(exc) else entry['failure'].split(': ',1)[0])
        finally:
            if (work/'build/logs').is_dir():
                entry['logs'] = files(work/'build/logs')
    report = dict(**plan, ci=ci, results=results)
    data = encode(report)
    (run/'report.json').write_bytes(data)
    print(digest(data), flush=True)
    return report


def version(store, key):
    directory = store/'versions'/identifier(key)
    lock = load(directory/'release.lock')
    require(digest(encode(lock)) == key, 'Release lock mismatch')
    require(pointers(lock) == lock['pointers'], 'Pointer mismatch')
    require(files(directory/'payload') == lock['payload'], 'Mixed or incomplete release')
    require(assets(directory/'payload/assets') == lock['assets'], 'Asset manifest mismatch')
    require(files(directory/'verification') == lock['verification'], 'Verification artifact mismatch')
    return lock


def active(store):
    path = store/'current.json'
    if not path.exists():
        return None
    pointer = load(path)
    lock = version(store, pointer['version'])
    require(pointer == dict(version=pointer['version'], pointers=lock['pointers']), 'Active pointer mismatch')
    return pointer['version']


def switch(store, expected, target):
    # One writer. A failed stage or replace never touches the current manifest.
    guard = store/'switch.lock'
    guard.mkdir()
    try:
        require(active(store) == expected, 'Stale release decision')
        lock = version(store, target)
        with tempfile.TemporaryDirectory(dir=store) as tmp:
            path = Path(tmp)/'current.json'
            with path.open('wb') as stream:
                stream.write(encode(dict(version=target, pointers=lock['pointers'])))
                stream.flush()
                os.fsync(stream.fileno())
            path.replace(store/'current.json')
    finally:
        guard.rmdir()


def rollback(store, target):
    key = active(store)
    require(key and version(store, key)['previous'] == target, 'Not the previous version')
    switch(store, key, target)


def review_gate(root, staged, report, previous):
    data = (staged/'review.json').read_bytes()
    review = json.loads(data)
    require(re.fullmatch(r'[\w.@-]+', review['reviewer']), 'Invalid reviewer')
    policy = root/'review/allowed_signers'
    git(root, 'ls-files', '--error-unmatch', 'review/allowed_signers')
    subprocess.run(['ssh-keygen','-Y','verify','-f',str(policy),'-I',review['reviewer'],
                    '-n','rodecomp-release','-s',str(staged/'review.json.sig')], input=data, check=True)
    require(review['artifact'] == digest(encode(report)) and review['previous'] == previous,
            'Review does not cover this run and predecessor')
    entry = report['results']['combined']
    required = set(entry['changes']) | {'baseline','replacement','layouts','services','protocol','unknown'}
    if 'comparison' in report['pairs']['combined']:
        required.add('divergence')
    for key in required:
        decision = review['dispositions'][key]
        require(decision['approved'] is True and decision['reason'].strip(), f'Review required: {key}')
    for key in GATES:
        record = review['gates'][key]
        evidence = staged/'evidence'/(key+'.json')
        require(hash_file(evidence) == identifier(record), f'Changed evidence: {key}')
        gate = load(evidence)
        require(gate['gate'] == key and gate['artifact'] == review['artifact'] and gate['passed'] is True
                and gate['observations'], f'Unverified gate: {key}')
    for key in ('protocol','server_profile','chromium','firefox','playwright'):
        require(isinstance(review[key],str) and review[key].strip(), f'Missing {key}')
    return review


def require_client(payload, lock):
    # Browser test success and reviewed assets do not prove a linked client.
    path = payload/'client'/'client-readiness.json'
    require(path.is_file() and not path.is_symlink(), 'Offline viewer is not a playable client')
    result = load(path)
    require(result.get('profile') == 'client' and result.get('pins') == pointers(lock),
            'Wrong client profile or revision')
    require(result.get('unresolved') == [] and result.get('link') == 'passed' and
            result.get('runtime') == 'passed', 'Incomplete application gates')
    require(result.get('wasm') == hash_file(payload/'client'/'runtime.wasm'), 'Untested WASM artifact')
    for key in ('identity', 'integrity', 'middleware', 'operator'):
        require(result.get('services', {}).get(key) == 'approved', f'Unsupported mandatory service: {key}')

def promote(root, store, run, review_path):
    report = load(run/'report.json')
    require(report['ci'] is True and all(report['results'][name]['passed'] is True for name in
            ('baseline','default','game-only','plugin-only','combined')), 'Incomplete or failed comparison')
    require(clean(root) == report['port'], 'Changed port revision')
    previous = active(store)
    base = version(store, previous) if previous else load(root/'upstream.lock')
    require(pointers(base) == pointers(report['pairs']['baseline']) and
            base.get('port',report['port']) == report['previous_port'], 'Stale baseline')
    lock = report['pairs']['combined'].copy()
    entry = report['results']['combined']
    work = run/entry['work']
    require(work.parent == run and work.name in ('baseline','default','game-only','plugin-only','combined') and
            report['pairs'][work.name] == lock, 'Unexpected build directory')
    require(load(work/'upstream.lock') == lock and git(work,'rev-parse','HEAD') == report['port'] and
            not git(work,'status','--porcelain','--untracked-files=all','--','.',':(exclude)upstream.lock'),
            'Build lock or source mismatch')
    for key, name in REPOS.items():
        require(clean(work/'upstream'/name) == report['tips'][key] == lock[key]['sha'] and
                lock[key]['url'] == base[key]['url'], 'Source pointer mismatch')
    require(gitlink(work/'upstream/rodecomp-plugins', lock['plugins']['sha']) == lock['plugins']['game_gitlink'],
            'Plugin pointer mismatch')
    require(files(run/'payload') == entry['payload'], 'Artifact drift')
    for component, source in [('client','build/viewer'), ('gateway','gateway'), ('assets','build/fixtures/probe-v1')]:
        require(files(run/'payload'/component) == files(work/source), 'Untested payload')
    require(entry['assets'] == assets(run/'payload/assets'), 'Asset drift')
    require_client(run/'payload', lock)
    manifest = load(run/'payload/assets/manifest.json')
    require(manifest.get('distribution') == 'approved' and manifest.get('nativeParity') == 'verified',
            'Local probe assets are not releasable')
    store.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=store) as tmp:
        stage = Path(tmp)/'version'
        verification = stage/'verification'
        verification.mkdir(parents=True)
        shutil.copyfile(review_path, verification/'review.json')
        shutil.copyfile(str(review_path)+'.sig', verification/'review.json.sig')
        shutil.copytree(review_path.parent/'evidence', verification/'evidence', symlinks=True)
        (verification/'report.json').write_bytes(encode(report))
        shutil.copytree(work/'build/logs', verification/'logs', symlinks=True)
        require(files(verification/'logs') == entry['logs'], 'Changed build evidence')
        files(verification)
        review = review_gate(root, verification, report, previous)
        require(set(entry['browser'].values()) == {review['chromium']}, 'Chromium version mismatch')
        profiles = {}
        for profile in ('viewer','client'):
            for config in ('Debug','Release'):
                name = f'build/profiles/{profile}/{config}/build.json'
                target = verification/name
                target.parent.mkdir(parents=True)
                shutil.copyfile(work/name, target)
                require(hash_file(target) == entry['profiles'][name], 'Profile drift')
                metadata = load(target)
                require(metadata['profile'] == profile and metadata['config'] == config and
                        all(metadata['inputs'][key]['commit'] == lock[key]['sha'] for key in REPOS),
                        'Profile pointer mismatch')
                profiles[name] = dict(image=metadata['image'], link=metadata['link'],
                                      flags=[o['arguments'] for o in metadata['objects']])
        lock.pop('comparison', None)
        lock.update(schema=2, previous=previous, port=report['port'], pointers=pointers(lock),
                    divergence=review['dispositions'].get('divergence'), artifact=review['artifact'],
                    protocol=review['protocol'], server_profile=review['server_profile'], profiles=profiles,
                    browsers={key:review[key] for key in ('chromium','firefox','playwright')},
                    verification=files(verification), **{k:entry[k] for k in
                    ('sdk','adapter','fixture','assets','fingerprint','payload','viewer')})
        shutil.copytree(run/'payload', stage/'payload', symlinks=True)
        require(files(stage/'payload') == lock['payload'], 'Interrupted staging')
        data = encode(lock)
        (stage/'release.lock').write_bytes(data)
        key = digest(data)
        dest = store/'versions'/key
        dest.parent.mkdir(exist_ok=True)
        if not dest.exists():
            stage.rename(dest)
        switch(store, previous, key)
        return key


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--check', action='store_true')
    group.add_argument('--build', action='store_true')
    group.add_argument('--promote', type=Path, metavar='RUN')
    group.add_argument('--rollback', metavar='VERSION')
    group.add_argument('--frame', type=Path, metavar='WORK')
    parser.add_argument('--game-ref')
    parser.add_argument('--ci', action='store_true')
    parser.add_argument('--review', type=Path)
    args = parser.parse_args()
    store = ROOT/'build/releases'
    if args.frame:
        plan = load(args.frame.parent/'report.json')
        frame(args.frame, plan['pairs']['baseline']['game']['sha'], plan['pairs'][args.frame.name]['game']['sha'])
    elif args.rollback:
        rollback(store, identifier(args.rollback))
    elif args.promote:
        require(args.review and not args.game_ref, 'Require --review, no ref overrides')
        print(promote(ROOT, store, args.promote.resolve(), args.review))
    else:
        key = active(store)
        base = version(store, key) if key else load(ROOT/'upstream.lock')
        with tempfile.TemporaryDirectory() as tmp:
            temp = Path(tmp)
            plan = resolve(ROOT, temp, base, args.game_ref)
            if args.check:
                print(encode(plan).decode())
            else:
                runs = ROOT/'build/updates'
                runs.mkdir(parents=True, exist_ok=True)
                run = Path(tempfile.mkdtemp(dir=runs))
                print(run, flush=True)
                report = build(ROOT, temp, run, plan, args.ci)
                for name, result in report['results'].items():
                    print(name, result.get('failure','probes passed'))
                require(all(r['passed'] for r in report['results'].values()), 'Candidate blocked')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
