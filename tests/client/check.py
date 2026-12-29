"""Load the linked client in a worker and check that startup passes the launcher's checks.

--content names a local client folder. Its System tables are mounted before the session is
constructed and must all load. They are served from that folder and never copied.
"""
import argparse
import functools
import http.server
import json
from pathlib import Path
import threading
from urllib.parse import unquote

from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[2]
WORKER=b"""importScripts('modes.js');
const phases=[],notices=[];
(async () => {
    const files=await Promise.all((await (await fetch('/files.json')).json()).map(async name =>
        [name,new Uint8Array(await (await fetch('/content/'+encodeURIComponent(name))).arrayBuffer())]));
    const mount=module => {
        for (const [name,bytes] of files) {
            const path='/loose/'+name;
            module.FS.mkdirTree(path.slice(0,path.lastIndexOf('/')));
            module.FS.writeFile(path,bytes,{canOwn:true});
        }
    };
    const [{windowSettings},{createSound}]=await Promise.all(['/window-settings.js','/media.js'].map(name => import(name)));
    // A canvas without WebGL ends startup at the game window, after every launcher check.
    const client=await Module({canvas:{getContext:() => null},uiSettings:windowSettings(null,() => {}),sound:createSound(() => {}),preRun:[mount],onPhase:phase => phases.push(phase),modeNotice:reason => notices.push(reason)});
    const loading=notices.splice(0);
    const start=[client._web_start(),client._web_start()];
    postMessage({start,login:client._web_begin_login(),step:client._web_step_mode(0),phases,notices,loading});
})().catch(error => postMessage({error:String(error.stack||error),phases,notices}));
"""


class Handler(http.server.SimpleHTTPRequestHandler):
    content={}
    def log_message(self,*args): pass

    def do_GET(self):
        page={'/':(b'<!doctype html>','text/html'),'/worker.js':(WORKER,'text/javascript'),
              **{f'/{Path(name).name}':((ROOT/name).read_bytes(),'text/javascript')
                 for name in ('platform/input/window-settings.js','platform/media/media.js')},
              '/files.json':(json.dumps(list(self.content)).encode(),'application/json')}.get(self.path)
        if self.path.startswith('/content/'):
            page=self.content[unquote(self.path[9:])].read_bytes(),'application/octet-stream'
        if page is None: return super().do_GET()
        self.send_response(200)
        self.send_header('Content-Type',page[1])
        self.end_headers()
        self.wfile.write(page[0])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--content',type=Path)
    content=parser.parse_args().content
    if content:
        Handler.content={path.relative_to(content).as_posix():path for path in (content/'System').rglob('*')
                         if path.suffix.lower() in ('.lua','.lub')}
        assert Handler.content,'No System tables found'
    server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(ROOT/'build/modes')))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as playwright:
            browser=playwright.chromium.launch()
            page=browser.new_page()
            page.goto(f'http://127.0.0.1:{server.server_port}/')
            result=page.evaluate("""() => new Promise(resolve => {
                const worker=new Worker('worker.js');
                worker.onmessage=event => resolve(event.data);
                worker.onerror=event => resolve({error:event.message});
            })""")
            version=browser.version
            browser.close()
    finally:
        server.shutdown()
    print(version,result)
    assert 'error' not in result
    if content: assert not result['loading'],'A System table failed to load'
    # -7 is the game window. A failed start is not repeatable, and no direct mode call may get past it.
    assert result['start']==[-7,-10]
    assert result['login']==-1 and result['step']==-1
    # Without game files the client reports each missing table, but no integrity error.
    assert set(result['notices'])<={'native-error'}
    assert set(result['phases'])=={'error'}


if __name__=='__main__': main()
