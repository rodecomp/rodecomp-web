"""Local viewer measurements. First frame means worker completion, not display scanout."""
from functools import partial
import gzip
from http.server import ThreadingHTTPServer
import json
import os
import platform
from threading import Thread
from playwright.sync_api import sync_playwright
from viewer import BUILD, Handler, PUBLIC


def sample(page, loads):
    page.wait_for_function('''n => {
        const state = JSON.parse(document.querySelector('#metrics').textContent || '{}');
        return state.loads === n && state.jobs === 0 && state.frames >= 10;
    }''',arg=loads,timeout=15000)
    return json.loads(page.locator('#metrics').text_content())


def main():
    with ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=PUBLIC)) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever,daemon=True).start()
        browser = pw.chromium.launch(args=['--enable-unsafe-swiftshader','--use-angle=swiftshader'])
        page = browser.new_page(viewport={'width':860,'height':650})
        try:
            page.goto(f'http://127.0.0.1:{server.server_port}/')
            cold = sample(page,0)
            if cold['textures'] != 0: raise RuntimeError('Unexpected startup texture')
            page.reload()
            warm = sample(page,0)
            samples=[]
            for i in range(1,6):
                page.locator('#picker').set_input_files(BUILD/'fixtures/probe-v1')
                page.locator('canvas').hover()
                page.mouse.wheel(0,-100)
                page.click('#reset')
                samples.append(sample(page,i))
            if len({(s['textures'],s['heap'],s['decodedTextureBytes']) for s in samples[1:]}) != 1:
                raise RuntimeError('Post-warmup growth')
            if samples[-1]['textures']!=6 or samples[-1]['pendingFrames']>1:
                raise RuntimeError('Unexpected ownership counts')
            page.click('#retry')
            page.wait_for_function("document.querySelector('#status').dataset.state === 'ready'")
            if sample(page,0)['textures'] != 0: raise RuntimeError('Restart retained textures')
            report = dict(browser=browser.version,renderer='SwiftShader',os=platform.platform(),cpu=platform.processor(),
                          logicalCores=os.cpu_count(),viewport=page.viewport_size,
                          gzipBytes=sum(len(gzip.compress(p.read_bytes(),mtime=0)) for p in PUBLIC.iterdir() if p.is_file()),
                          coldMs=cold['firstFrameMs'],reloadMs=warm['firstFrameMs'],samples=samples)
            report['limits'] = {'coldMs':1000, 'p95':33.3, 'heap':32*1024*1024}
            (BUILD/'viewer-metrics.json').write_text(json.dumps(report,indent=2))
            observed = {'coldMs':report['coldMs'], 'p95':samples[-1]['p95'],
                        'heap':max(sample['heap'] for sample in samples)}
            for metric,limit in report['limits'].items():
                if observed[metric] > limit:
                    raise RuntimeError(f'{metric}: {observed[metric]} exceeds reference budget {limit}')
            print('PASS: five loads, stable resident textures/heap, empty after restart')
        finally:
            browser.close()
            server.shutdown()


if __name__ == '__main__':
    main()
