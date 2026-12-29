"""Check the P0 ABI inventory and exercise reviewed declarations on wasm32."""
import hashlib
import json
import tomllib

from audit import GAME, OUT, load
from sandbox import BUILD, ROOT, run, snapshot


TYPES = {'ReplayMetadataTag': 99, 'ReplayRecordHeader': 100, 'ReplayStatusPacket': 101}
# The only plugin folders the port compiles from; client_roots.py checks that this stays true.
PLUGINS = ('Plugins/Graphics/RendererCore/', 'Plugins/Graphics/RendererOpenGL/')


def reviewed(report):
    """Assertions of the game and of the plugin code the port uses, in a stable order."""
    return sorted((root, category, *site) for root, data in report['roots'].items()
                  for category, entries in data['sites'].items() if category.startswith('assert_')
                  for site in entries if root == 'game' or site[0].startswith(PLUGINS))


def check(db, report, lines):
    if db['unknown'] != 'block' or db['source'] != 'Source/Client/Replay/Replay.cpp' or db['test'] != 'tests/layouts/replay.cpp':
        raise ValueError('Unreviewed layout policy, source or test')
    sites = reviewed(report)
    indexed = {(path, line): assertion for root, _, path, line, assertion in sites if root == 'game'}
    pending = TYPES.copy()
    for item in db['layout']:
        name = item['type']
        if name not in pending or item['line'] != pending.pop(name) or item['policy'] != 'preserve' or not item['evidence'].strip():
            raise ValueError(f'{name}: unknown, duplicate or unreviewed layout; blocked')
        if len(item['assertions']) != (2 if name == 'ReplayStatusPacket' else 1):
            raise ValueError(f'{name}: incomplete assertion coverage')
        for number, assertion in enumerate(item['assertions'], item['line']):
            if (indexed.get((db['source'], number)) != assertion or number > len(lines)
                    or lines[number - 1].strip() != assertion):
                raise ValueError(f"{db['source']}:{number}: expected {assertion}; review layout drift")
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
    lines = (GAME / db['source']).read_text(encoding='utf-8').splitlines()
    check(db, report, lines)
    # Local declarations in a Windows TU: extract the complete packed group,
    # selected assertions and out-of-line destructor without changing their text.
    with (BUILD / 'replay_layouts.inc').open('w', encoding='utf-8') as out:
        for first, last in ((38, 94), (99, 102), (148, 152)):
            print(f"#line {first} \"{db['source']}\"", *lines[first-1:last], sep='\n', file=out)
    run('em++', '-std=c++20', '-Ibuild', db['test'], '-o', 'build/layouts.js')
    run('node', 'build/layouts.js')


if __name__ == '__main__':
    main()
