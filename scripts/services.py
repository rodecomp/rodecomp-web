"""Offline P0 import candidates and forced-header surface, not a linker map."""
from collections import Counter, defaultdict
import re

from audit import GAME, OUT, load, save
from sandbox import snapshot

# Policy is shared by all exports in a family; the symbol gives the operation.
POLICY = {
    'BaseSDK': ('client/Stove', 'launch, user, token and shutdown callbacks', 'provider web identity', 'provider and operator approval', 'reject launch, expire token, shutdown'),
    'IAPSDK': ('client/Stove', 'terms, catalog, orders and confirmation', 'provider web checkout', 'commerce and operator approval', 'deny terms, cancel, duplicate confirmation'),
    'D3DX9_43': ('viewer/client', 'LH projection, surface transfer, filtering and capture', 'portable math and WebGL2 pixel adapters', 'review math and codec licenses', 'projection, rounding, mips, pitch and crop goldens'),
    'Mss32': ('client/audio', 'driver, samples, streams, spatial mix and codec lifetime', 'Web Audio and portable decoders', 'audio and decoder licenses', 'gesture denial, ADPCM, pan, loop, fade, mute and map change'),
    'binkw32': ('client; viewer if movie', 'audio backend, seek, frame timing and copy', 'approved transcode or licensed decoder', 'movie, codec and conversion grant', 'seek, pause, skip, AV sync and EOF'),
    'granny2': ('client; viewer if GR2', 'version, file, mesh, texture, pose, control and deformation', 'own runtime in platform/mode_granny.cpp', 'granny-ro-js and blendergranny MIT notices, asset rights', 'compare indices, RGBA, poses, skinning, loops and malformed files'),
    'ijl15': ('viewer/client if JPEG', 'JPEG dimensions, pixels and encoding', 'portable JPEG codec', 'codec and image rights', 'truncation, orientation, channel order and quality'),
    'process': ('client', 'process enumeration and privilege checks', 'blocked pending sanctioned browser policy', 'security provider and operator approval', 'denied or unavailable policy stops protected launch'),
    'GDI32': ('client', 'text API integrity check', 'blocked pending sanctioned integrity service', 'security provider approval', 'policy mismatch and denial'),
    'ws2_32': ('client', 'connection integrity and socket IO', 'approved integrity service plus WSS transport', 'security and operator approval', 'deny unsupported check; fragmentation and disconnect'),
    'dbghelp': ('client', 'exception stack and modules', 'redacted WASM stack and source maps', 'diagnostic privacy consent', 'trap, symbolization and redaction'),
    'IMESCHLP': ('client', 'IME helper query', 'DOM composition events', 'review input privacy', 'Korean composition, cancellation and focus loss'),
    'libcurl': ('client', 'HTTP lifecycle, options, forms and response info', 'async fetch to approved origins', 'endpoint and data consent', 'CORS denial, timeout, cancellation and status'),
    't2embed': ('client; viewer if text', 'embedded font load and release', 'licensed web font and metrics', 'font web embedding rights', 'missing glyphs, metrics, unload'),
    'SCSKAppLink': ('client', 'keyboard protection load, start, stop and key translation', 'blocked pending sanctioned browser policy', 'security provider and operator approval', 'missing library leaves input unprotected'),
    'Lua': ('viewer/client if scripts', 'runtime native module and symbol resolution', 'statically register approved modules only', 'audit each module license', 'known require and rejected native module'),
    'self': ('client', 'process resource or module handle', 'DOM resources and WASM diagnostics', 'resource rights and privacy', 'missing UI resource and crash report'),
}
DYNAMIC = re.compile(r'\b(LoadLibrary(?:Ex)?[AW]?|GetProcAddress|GetModuleHandle(?:Ex)?[AW]?|dlopen|dlsym|NSLinkModule|NSLookupSymbolInModule)\s*\(')
FAMILIES = {'UnhandledExceptionHandler.cpp': 'dbghelp', 'SecureGamePack.cpp': 'IMESCHLP',
            'CheckGDISchedule.cpp': 'GDI32', 'Connection.cpp': 'ws2_32', 'CURLMgr.cpp': 'libcurl',
            'EmbedFont.cpp': 't2embed', 'KeyboardSecurity.cpp': 'SCSKAppLink', 'MilesRuntime.h': 'Mss32', 'loadlib.c': 'Lua'}
FORMATS = ('rsm', 'rsm2', 'gr2', 'rsw', 'grf', 'bik')
LITERAL = re.compile(r'"([^"\n]*?\.(' + '|'.join(FORMATS) + r'))"', re.I)


def definitions():
    for path in sorted((GAME / 'scripts/exe/imports').glob('*.def')):
        for number, line in enumerate(path.read_text().splitlines(), 1):
            words = line.partition(';')[0].split()
            if not words or words[0] in ('LIBRARY', 'EXPORTS'):
                continue
            symbol = words[0]
            # MSVC ctor/dtor/assignment may be implicit. Index type use, not a guessed call.
            key = re.sub(r'^\?\?[014]|^\?', '', symbol.split('@')[0])
            yield dict(policy=path.stem, definition=[path.relative_to(GAME).as_posix(), number],
                       symbol=symbol, export=words[2] if 'EXPORTAS' in words else symbol,
                       lookup=key, data='DATA' in words)


def dynamic(file, number, api, expression):
    if api.startswith('GetModuleHandle'):
        return 'self', ['current module']
    if file == 'Launcher.cpp':
        name, = re.findall(r'(\w+)Name\(\)\(\)\.Text', expression)
        return 'process', [{'Kernel32Library': 'kernel32.dll', 'PsapiLibrary': 'psapi.dll',
                            'CreateSnapshot': 'CreateToolhelp32Snapshot'}.get(name, name)]
    if file == 'ProcessSecurity.cpp':
        return 'process', ['advapi32.dll'] if api.startswith('Load') else [
            'OpenProcessToken', 'LookupPrivilegeValueA', 'AdjustTokenPrivileges']  # :75-76
    family = FAMILIES[file]
    if family == 'Lua':
        return family, ['runtime path' if api in ('dlopen', 'LoadLibraryA', 'NSLinkModule') else 'runtime symbol']
    if 'names[index]' in expression:
        return family, ['connect', 'closesocket', 'send', 'select']  # Connection.cpp:95
    strings = re.findall(r'"([^"]+)"', expression)
    if not strings:
        raise ValueError((file, number, api))
    return family, [strings[-1] if api == 'GetProcAddress' else strings[0]]


def main():
    pins = snapshot()
    root = load(GAME / 'data/decomp.json')['unitPrelude']
    units = load(GAME / 'data/compile.json')['units']
    imports = list(definitions())
    keys = {row['lookup'] for row in imports}
    token = re.compile(r'\b[A-Za-z_]\w*\b')
    refs = defaultdict(list)
    headers, lookups = {}, []
    files = Counter()
    literals = defaultdict(list)
    for path in sorted(GAME.rglob('*')):
        suffix = path.suffix.lower().lstrip('.')
        if suffix in FORMATS:
            files[suffix] += 1
        name = path.relative_to(GAME).as_posix()
        if not name.startswith(('Source/', 'ThirdParty/', 'Recovered/')):
            continue
        forced = name.startswith(root + '/')
        if not suffix or (not forced and suffix not in ('h', 'hpp', 'hxx', 'c', 'cpp', 'cc', 'inl', 'inc')):
            continue
        lines = path.read_text(encoding='utf-8', errors='replace').splitlines()
        if forced:
            unit = name[len(root)+1:-2]
            headers[name] = dict(unit=unit, manifest=unit in units, lines=len(lines), includes=[], body=[])
        for number, raw in enumerate(lines, 1):
            line = raw.strip()
            if not line or line.startswith('//'):
                continue
            if forced:
                if line.startswith('#include'):
                    headers[name]['includes'].append([number, line[8:].strip()])
                elif line != '#pragma once':
                    headers[name]['body'].append(number)
            if name.startswith('Source/') and '"' in line:
                for value, ext in LITERAL.findall(line):
                    literals[ext.lower()].append([name, number, value])
            for key in sorted(keys.intersection(token.findall(line))):
                kind = 'forced' if forced else 'declaration' if 'dllimport' in line else 'candidate'
                refs[key].append([name, number, kind])
            for match in DYNAMIC.finditer(line):
                # Exclude two quoted connection failure messages, not actual calls.
                if line[:match.start()].count('"') % 2:
                    continue
                api = match[1]
                policy, names = dynamic(path.name, number, api, line[match.end():])
                module = policy
                if path.name == 'Launcher.cpp':
                    module = 'kernel32' if number < 287 else 'psapi'
                elif path.name == 'ProcessSecurity.cpp':
                    module = 'advapi32'
                elif policy == 'Lua':
                    module = 'runtime path'
                lookups.append(dict(caller=[name, number], api=api, policy=policy, module=module, names=names))
    for row in imports:
        row['references'] = refs[row['lookup']]
    used = {row['policy'] for row in imports + lookups}
    if used != POLICY.keys() or snapshot() != pins:
        raise RuntimeError('Policy coverage or input mismatch')
    formats = {ext: dict(files=files[ext], literals=literals[ext],
                         unique=len({item[2] for item in literals[ext]})) for ext in FORMATS}
    policies = {key: dict(zip(('profile', 'behavior', 'replacement', 'rights', 'test'), values))
                for key, values in POLICY.items()}
    OUT.mkdir(parents=True, exist_ok=True)
    save(OUT / 'services.json', dict(pins=pins, policies=policies, definitions=imports,
                                    dynamic=lookups, linkage=headers, formats=formats))
    print(len(headers), 'headers;', len(imports), 'DEF entries;', len(lookups), 'dynamic sites')
    print({ext: (row['files'], len(row['literals']), row['unique']) for ext, row in formats.items()})


if __name__ == '__main__':
    main()
