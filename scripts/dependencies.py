"""Textual signals, not preprocessor results or confirmed ABI violations."""
from collections import defaultdict
import posixpath
import re

from audit import GAME, OUT, load, save
from sandbox import snapshot

HEADERS = {'windows.h', 'winsock2.h', 'd3d9.h', 'd3d.h', 'ddraw.h', 'd3d9types.h'}
INCLUDE = re.compile(r'^\s*#\s*include\s*([<"])([^>"]+)[>"]', re.M)
SIGNALS = {
    'assembly': r'\b(?:__asm|_asm|asm)\b',
    'seh': r'\b__(?:try|except|finally)\b',
    'intrinsic': r'\b(?:__rdtsc|__cpuid\w*|_mm\w*|_Interlocked\w*|_BitScan\w*|__lzcnt\w*)\b',
    'msvc_stl': r'\b_(?:Mypair|Myval\d*|Myfirst|Mylast|Myend|Bx|Ptr|Buf|Tree_node|Container_base\w*)\b',
    'address_candidate': r'\b0x[0-9a-fA-F]{6,8}\b',
    'integer_pointer_candidate': r'(?:reinterpret_cast<\s*(?:u?intptr_t|u?int32_t|DWORD|int|unsigned)|\((?:u?intptr_t|DWORD|int)\)\s*&)',
    'raw_cast': r'\breinterpret_cast\s*<',
    'copy_candidate': r'\b(?:memcpy|memmove|CopyMemory|ZeroMemory|memset)\s*\(',
    'encoding': r'\b(?:CP_\w+|MultiByteToWideChar|WideCharToMultiByte|IsDBCSLeadByte\w*|949|HANGUL_CHARSET)\b',
    'assertion': r'\bstatic_assert\s*\(',
    'binary_io_candidate': r'\b(?:fread|fwrite|ReadFile|WriteFile|Read|Write|Serialize|Deserialize)\s*\(',
    'dynamic_import': r'\b(?:LoadLibrary\w*|GetProcAddress|GetModuleHandle\w*)\s*\(',
}
SCAN = re.compile('|'.join(f'(?P<{key}>{value})' for key, value in SIGNALS.items()))


def fanout(source, roots, includes):
    direct, reached, seen = set(), set(), set()
    stack = [source]
    while stack:
        path = stack.pop()
        if path in seen:
            continue
        seen.add(path)
        for delimiter, name in includes[path]:
            name = name.replace('\\', '/')
            search = [posixpath.dirname(path), *roots] if delimiter == '"' else roots
            for directory in search:
                candidate = posixpath.normpath(posixpath.join(directory, name))
                if candidate in includes:
                    stack.append(candidate)
                    break
            else:
                if name.lower() in HEADERS:
                    reached.add(name.lower())
                    if path == source:
                        direct.add(name.lower())
    return {'direct': sorted(direct), 'reachable': sorted(reached)}


def main():
    before = snapshot()
    manifest = load(GAME / 'data/compile.json')
    includes = {}
    sites = defaultdict(list)
    for directory in ['Source', 'ThirdParty']:
        for path in sorted((GAME / directory).rglob('*')):
            if path.suffix.lower() not in {'.cpp', '.h', '.hpp', '.inl', '.c', '.inc', '.hxx'}:
                continue
            name = path.relative_to(GAME).as_posix()
            text = path.read_text(encoding='utf-8', errors='replace')
            includes[name] = INCLUDE.findall(text)
            if directory == 'Source':
                for number, line in enumerate(text.splitlines(), 1):
                    for key in sorted({m.lastgroup for m in SCAN.finditer(line)}):
                        sites[key].append([name, number, line.strip()[:200]])
    results = {}
    for source, index in sorted(manifest['units'].items()):
        if source.startswith('Source/'):
            roots = [flag[9:] for flag in manifest['shapes'][index] if flag.startswith('-I${SRC}/')]
            results[source] = fanout(source, roots, includes)
    counts = {kind: sum(bool(row[kind]) for row in results.values()) for kind in ('direct', 'reachable')}
    imports = {p.name: [line.strip() for line in p.read_text().splitlines()
                        if line.strip() and not line.lstrip().startswith((';', 'LIBRARY', 'EXPORTS'))]
               for p in (GAME / 'scripts/exe/imports').glob('*.def')}
    if snapshot() != before:
        raise RuntimeError('Source inputs changed')
    OUT.mkdir(exist_ok=True, parents=True)
    save(OUT / 'dependencies.json', dict(inputs=before, headers=sorted(HEADERS), counts=counts,
         method='Literal includes, exact paths, all conditional branches, no forced preludes; text candidates only',
         units=results, sites=sites, imports=imports))
    # CI retains the dependency graph, not the source excerpts in sites.
    save(OUT / 'dependency-graph.json', dict(inputs=before, units=results,
         imports={name: sorted(values) for name, values in imports.items()},
         signals={key: len(rows) for key, rows in sites.items()}))
    print(len(results), counts, {k: len(v) for k,v in sites.items()})


if __name__ == '__main__':
    main()
