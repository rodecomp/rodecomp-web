import argparse
import hashlib
from pathlib import Path
import tempfile
from audit import load, save
from sandbox import BUILD, snapshot
from adapt import PROFILES
from build import build, CONFIGS
from smoke import verify

def compare(profile, config):
    pins = snapshot()
    BUILD.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=BUILD) as scratch:
        evidence = []
        for incremental in (False, True):
            out = build(profile, config, cache=Path(scratch))
            verify(out, profile)
            metadata = load(out / 'build.json')
            objects = metadata['objects']
            if not objects or any(item['cached'] != incremental for item in objects):
                raise RuntimeError(f'{profile}/{config}: unexpected cache disposition')
            evidence.append(dict(wasm=hashlib.sha256((out/'smoke.wasm').read_bytes()).hexdigest(),
                                 overlay=hashlib.sha256((BUILD/'overlay'/profile/'sources.json').read_bytes()).hexdigest(),
                                 dependencies={item['unit']:item['dependencies'] for item in objects},
                                 keys=[item['key'] for item in objects]))
        if evidence[0] != evidence[1] or snapshot() != pins:
            raise RuntimeError(f'{profile}/{config}: incremental build or input drift')
        save(out/'equivalence.json',dict(inputs=pins,profile=profile,config=config,**evidence[0]))

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--profile', choices=PROFILES, required=True)
    parser.add_argument('--browser', choices=['chromium'], required=True)
    parser.add_argument('--config', choices=CONFIGS, action='append')
    parser.add_argument('--compare', action='store_true', help='Require cold misses, warm hits and identical WASM')
    args = parser.parse_args()
    for config in args.config or ['Debug', 'Release']:
        print(args.profile, config, flush=True)
        if args.compare:
            compare(args.profile, config)
        else:
            verify(build(args.profile, config), args.profile)
