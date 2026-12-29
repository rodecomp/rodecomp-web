"""Index source evidence for review/abi.md, never rewrite upstream assertions."""
from collections import Counter, defaultdict
import re

from audit import GAME, OUT, load, save
from dependencies import SIGNALS
from sandbox import snapshot

# Mask comments and ordinary quoted literals without moving line numbers.
MASK = re.compile(r'''//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*' ''', re.X)
RULES = {
    **{key: SIGNALS[key] for key in ('assembly', 'seh', 'intrinsic', 'msvc_stl', 'raw_cast',
                                    'copy_candidate', 'binary_io_candidate', 'encoding')},
    'extension': r'\b(?:__declspec|__forceinline|__assume|__debugbreak|__unaligned|__uuidof|__pragma|__int\d+)\b',
    'calling_convention': r'\b(?:__(?:stdcall|cdecl|thiscall|fastcall|vectorcall)|WINAPI|CALLBACK|APIENTRY)\b',
    'pack': r'#\s*pragma\s+pack\b',
    'integer_cast': r'(?:reinterpret_cast\s*<\s*(?:std::)?|\()(?:u?intptr_t|u?int32_t|U?LONG_PTR|DWORD(?:_PTR)?|int|unsigned(?: int)?|LPARAM|WPARAM)\s*[>)]',
    'callback_candidate': r'(?:GWLP_WNDPROC|reinterpret_cast\s*<[^>]*\(\s*\w*\s*\*|GetProcAddress\s*\()',
    'hex_literal': r'\b0x[\da-fA-F]{6,8}[uUlL]*\b',
    'absolute_pointer_candidate': r'(?:reinterpret_cast\s*<[^>]*>\s*\(|\([^()]*\*\s*\)\s*)\s*0x[\da-fA-F]{6,8}',
    'offset_cast': r'reinterpret_cast\s*<[^>]*>\s*\([^;]*\+\s*(?:0x)?\d',
    'object_copy_candidate': r'\b(?:memcpy|memmove|CopyMemory)\s*\(\s*(?:this\s*,|&)|\b(?:memcpy|memmove|CopyMemory)\s*\([^;]*sizeof\s*\(',
    'text_runtime': r'\b(?:_setmbcp|_getmbcp|GetACP|setlocale|_mb\w*|g_textCodePage|wchar_t)\b',
    'stream_candidate': r'\b(?:send|recv|Send|Receive|read|write|ReadBytes|WriteBytes|ReadData|WriteData|glBufferData|glNamedBufferSubData)\s*\(',
    'assertion': SIGNALS['assertion'],
}
SCAN = re.compile('|'.join(RULES.values()))
MATCHERS = {key: re.compile(pattern) for key, pattern in RULES.items()}


def catalogue(root):
    sites = defaultdict(list)
    files = 0
    for path in sorted(root.rglob('*')):
        if path.suffix.lower() not in {'.cpp', '.h', '.hpp', '.inl', '.c', '.inc', '.hxx', '.cc', '.cxx'}:
            continue
        files += 1
        name = path.relative_to(root.parent).as_posix()
        text = path.read_text(encoding='utf-8', errors='replace')
        code = MASK.sub(lambda m: ' ' + '\n' * m[0].count('\n'), text)
        for number, (line, original) in enumerate(zip(code.split('\n'), text.split('\n')), 1):
            if not SCAN.search(line):
                continue
            keys = {key for key, matcher in MATCHERS.items() if matcher.search(line)}
            if 'assertion' in keys:
                keys.remove('assertion')
                kind = next((k for k in ('offsetof', 'alignof', 'sizeof') if k in line), 'other')
                keys.add('assert_' + kind)
            for key in sorted(keys):
                sites[key].append([name, number, original.strip() if key.startswith('assert_') else original.strip()[:200]])
    return dict(files=files, counts={k: len(v) for k, v in sites.items()}, sites=sites)


def main():
    pins = snapshot()
    dependencies = load(OUT / 'dependencies.json')
    if dependencies['inputs'] != pins:
        raise RuntimeError('Regenerate dependencies.json for these pins')
    raw = {k: len(v) for k, v in dependencies['sites'].items()}
    manifest = load(GAME / 'data/compile.json')
    flags = Counter(flag for path, index in manifest['units'].items() if path.startswith('Source/')
                    for flag in manifest['shapes'][index] if flag.startswith(('/EH', '/Z', '/fp:', '/arch:',
                        '/source-charset:', '/execution-charset:', '/utf-8', '-D_ITERATOR_DEBUG_LEVEL')))
    plugins = GAME.parent / 'rodecomp-plugins'
    roots = {'game': GAME / 'Source', 'plugins': plugins / 'Plugins', 'loader': plugins / 'loader'}
    results = {key: catalogue(root) for key, root in roots.items()}
    if snapshot() != pins:
        raise RuntimeError('Source inputs changed')
    save(OUT / 'abi.json', dict(inputs=pins, dependency_lines=raw, game_flag_occurrences=flags,
         method='Lexical line candidates; see review/abi.md for coverage and exceptions', roots=results))
    print('Game flags:', dict(flags))
    for key, result in results.items():
        print(key, result['files'], result['counts'])


if __name__ == '__main__':
    main()
