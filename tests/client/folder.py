"""Compare the page's own client folder reader with local/serve.py, file by file.

    python tests/client/folder.py --content <client folder> [--samples 300]

Both must list the same files, and return the same bytes for a sample of every archive entry kind.
"""
import asyncio
import hashlib
import random

from playwright.async_api import async_playwright

from login import arguments, serve
from local.content import Content

READ='''async ({names}) => {
    const files=Array.from(document.querySelector('input').files,file => [file.webkitRelativePath.split('/').slice(1).join('/'),file]);
    const source=`onmessage=async ({data:{files,names,origin}}) => {
        try {
            const {openFolder}=await import(origin+'/folder.js');
            const started=performance.now();
            const folder=await openFolder(files,await (await fetch(origin+'/replaced.json')).json());
            const opened=performance.now()-started, hashes=[];
            for (const [root,name] of names) {
                const digest=await crypto.subtle.digest('SHA-256',folder.read(root,name));
                hashes.push(Array.from(new Uint8Array(digest),byte => byte.toString(16).padStart(2,'0')).join(''));
            }
            postMessage({opened,hashes,index:folder.index});
        } catch (error) { postMessage({error:String(error.stack ?? error)}); }
    }`;
    const worker=new Worker(URL.createObjectURL(new Blob([source],{type:'text/javascript'})),{type:'module'});
    return new Promise((resolve,reject) => {
        worker.onmessage=event => resolve(event.data);
        worker.onerror=event => reject(new Error(event.message));
        worker.postMessage({files,names,origin:location.origin});
    });
}'''


async def read(address,pin,folder,names,engine):
    async with async_playwright() as playwright:
        options=dict(args=['--ignore-certificate-errors-spki-list='+pin]) if engine=='chromium' else {}
        browser=await getattr(playwright,engine).launch(**options)
        page=await browser.new_page(ignore_https_errors=engine!='chromium')
        await page.goto(address+'/replaced.json')
        await page.set_content('<input type=file webkitdirectory>')
        await page.set_input_files('input',folder)
        result=await page.evaluate(READ,dict(names=names))
        await browser.close()
    return result


async def main():
    parser=arguments(__doc__)
    parser.add_argument('--samples',type=int,default=300)
    parser.add_argument('--browser',choices=('chromium','firefox'),default='chromium')
    options=parser.parse_args()
    content=Content(options.content)
    kinds={}
    for name,entry in content.archive.items(): kinds.setdefault(entry[5],[]).append(['archive',name])
    kinds['loose']=[['loose',name] for name in content.loose]
    source=random.Random(1)
    names=[item for group in kinds.values() for item in source.sample(group,min(options.samples,len(group)))]
    async with serve(None,options.font) as (address,pin):
        result=await asyncio.to_thread(asyncio.run,read(address,pin,options.content,names,options.browser))
    assert 'error' not in result,result['error']
    assert dict(result['index']['archive'])=={name:entry[3] for name,entry in content.archive.items()}
    assert dict(result['index']['loose'])=={name:path.stat().st_size for name,path in content.loose.items()}
    different=[name for name,found in zip(names,result['hashes'],strict=True) if hashlib.sha256(content.read(*name)).hexdigest()!=found]
    assert not different,different[:10]
    print(f"{options.browser}: {len(content.archive)} archive and {len(content.loose)} loose files listed alike, opened in "
          f"{result['opened']/1000:.1f} s; {len(names)} files identical ({', '.join(f'{kind}: {len(group)}' for kind,group in kinds.items())})")


if __name__=='__main__':
    with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner: runner.run(main())
