"""Build the contract slices and check them in a browser worker."""
import argparse
from functools import partial
import hashlib
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import tempfile
from threading import Thread

from playwright.sync_api import sync_playwright

from audit import load, save
from sandbox import BUILD, snapshot
from adapt import PROFILES
from build import build, CONFIGS
from viewer import Handler


def verify(directory, profile):
    with ThreadingHTTPServer(('127.0.0.1', 0), partial(Handler, directory=directory)) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch()
        page = browser.new_page()
        log = [browser.version]
        page.on('console', lambda msg: log.append(msg.text))
        try:
            page.goto(f'http://127.0.0.1:{server.server_port}/')
            grid = [[2, -2], [3, -3], [3, -1], [4, -2]] # The cells of a circle with radius 1 around (3, -2).
            for version, expected in [(1, {'grid': grid}), (2, {'error': 'protocol'}), (1, {'error': 'startup'})]:
                if expected.get('error') == 'startup':
                    page.route('**/probe.js', lambda route: route.abort())
                result = page.evaluate('''version => new Promise((resolve, reject) => {
                    const worker = new Worker('/worker.js');
                    const timer = setTimeout(() => {worker.terminate(); reject(Error('timeout'));}, 10000);
                    worker.onerror = e => reject(Error(e.message));
                    worker.onmessage = e => {clearTimeout(timer); worker.terminate(); resolve(e.data);};
                    worker.postMessage({version, id:37});
                })''', version)
                log.append(result)
                if 'grid' in expected:
                    expected.update(hex=0xab09)
                    if profile == 'client':
                        expected['queue'] = 0
                    heap = result['heap']
                    if not (heap['before'] < heap['after'] <= 64 * 1024 * 1024 and heap['value'] == 37 and heap['failure'] == -1):
                        raise RuntimeError(heap)
                    expected['heap'] = heap
                if {k:v for k,v in result.items() if k != 'detail'} != dict(version=1, id=37, **expected):
                    raise RuntimeError(result)
            print(log)
        finally:
            (directory / 'browser.json').write_text(json.dumps(log, indent=2))
            browser.close()
            server.shutdown()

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
            evidence.append(dict(wasm=hashlib.sha256((out/'probe.wasm').read_bytes()).hexdigest(),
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
