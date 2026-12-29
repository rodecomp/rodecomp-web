"""Inventory on host, then probe all units in the pinned Linux sandbox."""
import argparse
import ast
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import json
from pathlib import Path
import re
import shlex
import subprocess

from sandbox import ROOT, BUILD, run

GAME = ROOT / 'upstream/rodecomp'
OUT = BUILD / 'reports'
BASE = 'upstream/rodecomp/'
OMIT = {
    'desktop code generation': '/FS /GS /Gy /MD -MD /O2 /Ob1 /Ob2 /Oy- /Zc:inline /arch:IA32 /nologo -c /fp:fast',
    'MSVC runtime': '-D_CRT_SECURE_NO_WARNINGS -D_ITERATOR_DEBUG_LEVEL=0',
    'Windows selection': '/DWIN32 /D_WINDOWS',
    'requires SEH review': '/EHa',
    'CP949 execution literals require conversion; probing UTF-8': '/execution-charset:.949',
    'UTF-8 input default': '/source-charset:utf-8',
}
REASONS = {flag: reason for reason, flags in OMIT.items() for flag in flags.split()}
DEFINES = {'NDEBUG', 'NOMINMAX', 'WIN32_LEAN_AND_MEAN', 'PNG_STATIC', 'JSON_NO_AUTOLINK'}


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def save(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + '\n', encoding='utf-8')


@lru_cache(None)
def names(directory):
    return {entry.name for entry in directory.iterdir()}


def check(root, name, directory=False):
    path = root
    for part in name.split('/'):
        if not part or ':' in part or '\\' in part or part in ('.', '..') or part not in names(path):
            raise ValueError(f'Invalid path or spelling: {name}')
        path = path / part
        if not path.resolve().is_relative_to(root):
            raise ValueError(f'Escaping path: {name}')
    if not (path.is_dir() if directory else path.is_file()):
        raise ValueError(f'Wrong path type: {name}')


def translate(root, source, flags):
    lang = {'.c': 'c', '.cpp': 'c++'}.get(Path(source).suffix)
    args, omitted = [], {}
    for flag in flags:
        if flag in ('/TC', '/TP'):
            lang = 'c' if flag == '/TC' else 'c++'
        elif flag.startswith('-I${SRC}/'):
            check(root, flag[9:], True)
            args.append('-I' + BASE + flag[9:])
        elif flag.startswith(('-D', '/D')) and flag[2:] in DEFINES:
            args.append('-D' + flag[2:])
        elif flag == '-std:c++20':
            args.append('-std=c++20')
        elif flag in ('/EHsc', '/EHa'):
            args.append('-fexceptions')
            if flag == '/EHa':
                omitted[flag] = REASONS[flag]
        elif flag in REASONS:
            omitted[flag] = REASONS[flag]
        else:
            raise ValueError(f'Unreviewed flag: {flag}')
    if not lang:
        raise ValueError('Unknown language')
    return ['emcc' if lang == 'c' else 'em++', '-x', lang, '-fsyntax-only', *args, BASE + source], omitted


def inventory(root, manifest, extras, linkage):
    units = manifest['units']
    seen = set()
    rows = []
    for source in sorted([*units, *extras]):
        if source.casefold() in seen:
            raise ValueError(f'Path collision: {source}')
        seen.add(source.casefold())
        check(root, source)
        donor, includes = extras.get(source, (source, []))
        index = units[donor]
        if type(index) is not int or not 0 <= index < len(manifest['shapes']):
            raise ValueError(f'{source}: invalid shape {index}')
        flags = manifest['shapes'][index]
        try:
            args, omitted = translate(root, source, flags + ['-I${SRC}/' + x for x in includes])
        except ValueError as error:
            raise ValueError(f'{source} shape {index}: {error}') from error
        prelude = f'{linkage}/{source}.h'
        if linkage and (root / prelude).is_file():
            check(root, prelude)
            omitted[prelude] = 'MSVC forced linkage declarations; requires portable linkage review'
        extra = source in extras
        status = 'desktop-only: not in manifest; service review required' if extra else 'unmodified syntax probe only'
        rows.append(dict(source=source, shape=index, donor=donor, extra=extra, arguments=args,
                         omitted=omitted, profiles=dict(viewer=status, client=status), owner='platform',
                         rules=['desktop-extra' if extra else 'manifest'], stage='syntax',
                         object='not attempted', link='not attempted', runtime='not attempted'))
    return rows


def probe(cmd):
    result = subprocess.run(cmd['arguments'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    log = OUT / 'logs' / (cmd['file'] + '.log')
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_bytes(result.stdout)
    return result.returncode


def summarize(rows, codes):
    groups = defaultdict(list)
    for row, code in zip(rows, codes, strict=True):
        row.update(syntax='failed' if code else 'passed', first_error=None, dependency=None)
        if not code:
            continue
        text = (OUT / 'logs' / (BASE + row['source'] + '.log')).read_text(errors='replace')
        errors = re.findall(r'^(.*?): (?:fatal )?error: (.+)$', text, re.M)
        if not errors:
            raise RuntimeError(f"Compiler infrastructure failed: {row['source']}\n{text[:500]}")
        row['first_error'] = ': '.join(errors[0])
        keys = set()
        for loc, message in errors:
            match = re.search(r"'([^']+)' file not found", message)
            dep = match[1] if match else message
            if row['dependency'] is None:
                row['dependency'] = dep
            keys.update([('include' if match else 'diagnostic', dep), ('location', loc)])
            for symbol in re.findall(r"'([A-Za-z_]\w*(?:::\w+)*)'", message) if not match else []:
                keys.add(('symbol', symbol))
        for key in keys:
            groups[key].append(row)
    clusters = [dict(kind=k[0], key=k[1], count=len(v), callers=[r['source'] for r in v[:3]],
                     reproduce='python scripts/sandbox.py ' + shlex.join(v[0]['arguments']))
                for k,v in sorted(groups.items(), key=lambda item: (-len(item[1]), item[0]))]
    save(OUT / 'inventory.json', rows)
    save(OUT / 'diagnostics.json', clusters)
    lines = ['Manifest syntax: ' + str(dict(Counter(r['syntax'] for r in rows if not r['extra']))),
             'Desktop extras: ' + str(dict(Counter(r['syntax'] for r in rows if r['extra']))),
             'Objects, link and runtime: not attempted']
    lines.extend(f"{c['count']} {c['kind']}: {c['key']}" for c in clusters[:20])
    (OUT / 'summary.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('\n'.join(lines))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--all', action='store_true', required=True)
    parser.add_argument('--previous', type=Path, help='previous inventory.json')
    args = parser.parse_args()
    execute(BUILD, load(args.previous) if args.previous else None)


def execute(destination, previous=None):
    global OUT
    OUT = destination / 'reports'
    tree = ast.parse((GAME / 'scripts/exe/build_exe.py').read_text(encoding='utf-8'))
    assignment, = [n for n in tree.body if isinstance(n, ast.Assign) and any(
        isinstance(t, ast.Name) and t.id == 'EXE_ONLY_UNITS' for t in n.targets)]
    rows = inventory(GAME, load(GAME / 'data/compile.json'), ast.literal_eval(assignment.value),
                     load(GAME / 'data/decomp.json').get('unitPrelude'))
    OUT.mkdir(parents=True, exist_ok=True)
    if previous is not None:
        old, new = ({r['source'] for r in data} for data in (previous, rows))
        save(OUT / 'changes.json', dict(added=sorted(new-old), removed=sorted(old-new)))
    save(OUT / 'adaptations.json', {r['source']:r['omitted'] for r in rows})
    save(destination / 'compile_commands.json', [dict(directory='/src', file=BASE+r['source'], arguments=r['arguments']) for r in rows])
    run('python3', '-B', '-c', 'import sys; sys.path.insert(0,"scripts"); import audit; '
        'audit.sweep(audit.BUILD / sys.argv[1])', destination.relative_to(BUILD).as_posix())
    summarize(rows, load(OUT / 'codes.json'))


def sweep(destination):
    global OUT
    OUT = destination / 'reports'
    with ThreadPoolExecutor(max_workers=6) as pool:
        save(OUT / 'codes.json', list(pool.map(probe, load(destination / 'compile_commands.json'))))


if __name__ == '__main__':
    main()
