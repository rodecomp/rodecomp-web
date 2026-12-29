from http.client import HTTPSConnection
from pathlib import Path
import base64
import hashlib
import json
import ssl
import subprocess
import tempfile
from threading import Thread
from playwright.sync_api import sync_playwright, expect
from https_viewer import make_server, PUBLIC
from viewer import BUILD


def main():
    with tempfile.TemporaryDirectory() as tmp:
        key,cert = Path(tmp)/'key.pem',Path(tmp)/'cert.pem'
        subprocess.run(['openssl','req','-newkey','rsa:2048','-nodes','-x509','-days','1','-subj','/CN=localhost',
                        '-addext','subjectAltName=IP:127.0.0.1','-keyout',key,'-out',cert],check=True,capture_output=True)
        with make_server(PUBLIC,cert,key,0,fixture=True) as server, sync_playwright() as pw:
            Thread(target=server.serve_forever,daemon=True).start()
            conn=HTTPSConnection('127.0.0.1',server.server_port,context=ssl.create_default_context(cafile=str(cert)))
            def fetch(path,code=200,**headers):
                conn.request('GET',path,headers=headers)
                response=conn.getresponse()
                assert response.status==code, (path,response.status)
                return response.headers,response.read()
            try:
                headers,data=fetch('/current.json')
                assert headers['Cache-Control']=='no-cache'
                fetch('/current.json',304,**{'If-None-Match':headers['ETag']})
                manifest=json.loads(data)
                for name,digest in manifest['sha256'].items():
                    headers,data=fetch('/build/'+manifest['version']+'/'+name,Origin='https://invalid.example')
                    assert hashlib.sha256(data).hexdigest()==digest
                    assert 'immutable' in headers['Cache-Control'] and 'Access-Control-Allow-Origin' not in headers
                    assert headers['Cross-Origin-Resource-Policy']=='same-origin'
                    if name.endswith('.wasm'): assert headers['Content-Type']=='application/wasm'
                    if name.endswith('.js'): assert headers['Content-Type']=='text/javascript'
                fetch('/build/old/runtime.wasm',404)
                fetch('/build/'+manifest['version']+'/../upstream.lock',404)
                public=subprocess.check_output(['openssl','x509','-in',cert,'-pubkey','-noout'])
                der=subprocess.check_output(['openssl','pkey','-pubin','-outform','DER'],input=public)
                pin=base64.b64encode(hashlib.sha256(der).digest()).decode()
                browser=pw.chromium.launch(args=['--enable-unsafe-swiftshader','--ignore-certificate-errors-spki-list='+pin])
                page=browser.new_page()
                page.goto(f'https://127.0.0.1:{server.server_port}/')
                page.wait_for_selector('[data-state=ready]',timeout=10000)
                page.locator('#picker').set_input_files(BUILD/'fixtures/probe-v1')
                page.wait_for_selector('[data-state=loaded]',timeout=10000)
                expect(page.locator('#metrics')).to_contain_text('"loads": 1,')
                page.click('#hosted')
                expect(page.locator('#metrics')).to_contain_text('"loads": 2,',timeout=8000)
                active = page.evaluate("async () => (await (await caches.open('rodecomp-verified-assets-v1')).match('/assets/active')).json()")
                assert active == manifest['pack']
                # Evict one blob, then see that a bad response cannot replace a mounted pack.
                target=json.loads((BUILD/'fixtures/probe-v1/manifest.json').read_bytes())['sha256']['probe.gnd']
                page.evaluate("async id => (await caches.open('rodecomp-verified-assets-v1')).delete('/assets/'+id)",target)
                page.route('**/assets/'+target,lambda route:route.fulfill(status=200,body=b'corrupt'))
                page.click('#hosted')
                page.wait_for_selector('[data-state=error]',timeout=8000)
                assert page.evaluate("async () => (await (await caches.open('rodecomp-verified-assets-v1')).match('/assets/active')).json()") == active
                page.unroute('**/assets/'+target)
                page.click('#hosted')
                expect(page.locator('#metrics')).to_contain_text('"loads": 3,',timeout=8000)
                blocked=page.evaluate('''async () => {
                    const blocked = new Promise(resolve => addEventListener('securitypolicyviolation',e=>resolve(e.effectiveDirective),{once:true}));
                    try {await fetch('https://invalid.example/test')} catch {}
                    return blocked;
                }''')
                assert blocked=='connect-src'
                browser.close()
                print('HTTPS, version isolation, MIME, CSP and worker: PASS')
            finally:
                conn.close(); server.shutdown()


if __name__=='__main__':
    main()
