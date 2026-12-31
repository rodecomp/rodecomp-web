"""Check the P0 ABI inventory and exercise reviewed declarations on wasm32."""
import hashlib
import json
import tomllib

from audit import GAME, OUT, load
from sandbox import BUILD, ROOT, run, snapshot


REPLAY = 'Source/Client/Replay/Replay.cpp'
STATE = 'Source/Contents/ClientState.cpp'
# Where the reviewed assertions of each type are.
TYPES = {'ReplayTaggedRecordHeader': (REPLAY, [25]), 'ReplayRecordHeader': (REPLAY, [26]), 'ReplayStatusPacket': (STATE, [87, 89])}
# The complete packed groups, the assertions and the out-of-line destructor that the test compiles.
EXTRACTS = (('Source/Client/Replay/Replay.h', 250, 278), (REPLAY, 13, 26), (REPLAY, 67, 71), (STATE, 52, 89))
# The only plugin folders the port compiles from; client_roots.py checks that this stays true.
PLUGINS = ('Plugins/Graphics/RendererCore/', 'Plugins/Graphics/RendererOpenGL/')


def reviewed(report):
    """Assertions of the game and of the plugin code the port uses, in a stable order."""
    return sorted((root, category, *site) for root, data in report['roots'].items()
                  for category, entries in data['sites'].items() if category.startswith('assert_')
                  for site in entries if root == 'game' or site[0].startswith(PLUGINS))


def sources():
    return {path: (GAME / path).read_text(encoding='utf-8').splitlines() for path in {path for path, *_ in EXTRACTS}}


def check(db, report, lines):
    if db['unknown'] != 'block' or db['test'] != 'tests/layouts/replay.cpp':
        raise ValueError('Unreviewed layout policy or test')
    sites = reviewed(report)
    indexed = {(path, line): assertion for root, _, path, line, assertion in sites if root == 'game'}
    pending = TYPES.copy()
    for item in db['layout']:
        name = item['type']
        source = item['source']
        if name not in pending or (source, item['lines']) != pending.pop(name) or item['policy'] != 'preserve' or not item['evidence'].strip():
            raise ValueError(f'{name}: unknown, duplicate or unreviewed layout; blocked')
        if len(item['assertions']) != len(item['lines']):
            raise ValueError(f'{name}: incomplete assertion coverage')
        for number, assertion in zip(item['lines'], item['assertions']):
            if (indexed.get((source, number)) != assertion or number > len(lines[source])
                    or lines[source][number - 1].strip() != assertion):
                raise ValueError(f'{source}:{number}: expected {assertion}; review layout drift')
    if pending:
        raise ValueError(f'Missing layout review: {sorted(pending)}')
    digest = hashlib.sha256(json.dumps(sites).encode()).hexdigest()
    if digest != db['assertions_sha256']:
        raise ValueError('Unknown ABI assertion inventory; diff build/reports/abi.json against reviewed pins before promotion')


def main():
    db = tomllib.loads((ROOT / 'adapters/layouts.toml').read_text(encoding='utf-8'))
    report = load(OUT / 'abi.json')
    if report['inputs'] != snapshot():
        raise ValueError('Stale abi.json: regenerate with dependencies.py and abi_review.py')
    lines = sources()
    check(db, report, lines)
    # Declarations that need Windows headers around them: extract them without changing their text.
    with (BUILD / 'replay_layouts.inc').open('w', encoding='utf-8') as out:
        for source, first, last in EXTRACTS:
            print(f'#line {first} "{source}"', *lines[source][first-1:last], sep='\n', file=out)
    run('em++', '-std=c++20', '-Ibuild', db['test'], '-o', 'build/layouts.js')
    run('node', 'build/layouts.js')


if __name__ == '__main__':
    main()
