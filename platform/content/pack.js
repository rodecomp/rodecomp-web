// The entry point supplies a reviewed manifest hash, never a user URL or a route.
const limit = 32 * 1024 * 1024;
async function hash(data) {
    const digest = new Uint8Array(await crypto.subtle.digest('SHA-256',data));
    return Array.from(digest,n=>n.toString(16).padStart(2,'0')).join('');
}
function verify(condition,reason) {
    if (!condition) throw Error(reason);
}
async function readBounded(response,size,digest) {
    verify(response.status===200 && response.body,'Missing content');
    const advertised = response.headers.get('Content-Length');
    if (advertised && !response.headers.get('Content-Encoding')) verify(Number(advertised)===size,'Length mismatch');
    const output = new Uint8Array(size);
    let offset=0;
    const reader=response.body.getReader();
    try {
        for (;;) {
            const {done,value}=await reader.read();
            if (done) break;
            verify(value.length<=size-offset,'Oversized content');
            output.set(value,offset); offset+=value.length;
        }
    } finally {await reader.cancel();}
    verify(offset===size && await hash(output)===digest,'Content verification failed');
    return output;
}
async function obtain(cache, spec, signal) {
    const url=new URL(`/assets/${spec.digest}`,location.origin);
    const cached=await cache.match(url);
    if (cached) {
        try {return await readBounded(cached,spec.size,spec.digest);}
        catch {await cache.delete(url);}
    }
    for (let attempt=0;attempt<2;++attempt) {
        let response;
        try {response=await fetch(url,{signal,credentials:'omit',redirect:'error',cache:'no-store'});}
        catch (error) {
            if (signal?.aborted || attempt || !(error instanceof TypeError)) throw error;
            continue;
        }
        if (!attempt && [502,503,504].includes(response.status)) {await response.body?.cancel(); continue;}
        const bytes=await readBounded(response,spec.size,spec.digest);
        await cache.put(url,new Response(bytes));
        return bytes;
    }
}

// A single cache.put publishes the complete pointer. Old mounted generations
// own their File handles and remain usable after eviction or a failed update.
export async function mountPack(descriptor, signal, expected) {
    verify(location.protocol==='https:', 'HTTPS required');
    const valid=spec => spec && /^[a-f0-9]{64}$/.test(spec.digest) && Number.isSafeInteger(spec.size) && spec.size>0;
    verify(valid(descriptor) && descriptor.size<=65536,'Invalid manifest descriptor');
    const cache=await caches.open('rodecomp-verified-assets-v1');
    const bytes=await obtain(cache,descriptor,signal);
    const manifest=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(bytes));
    verify(manifest.id===descriptor.id && Array.isArray(manifest.files) && manifest.files.length>0 && manifest.files.length<=1024,'Invalid pack revision');
    verify(manifest.files.length===Object.keys(expected).length,'Incomplete asset set');
    const paths=new Set();
    let total=0;
    for (const file of manifest.files) {
        verify(valid(file) && /^data\/(?:[A-Za-z0-9_-]+\/)*[A-Za-z0-9_-]+\.[A-Za-z0-9]+$/.test(file.path) &&
               !paths.has(file.path.toLowerCase()),'Invalid pack path');
        verify(expected[file.path.slice(5)]===file.digest,'Mixed asset revision');
        paths.add(file.path.toLowerCase());
        total+=file.size;
        verify(total<=limit,'Pack exceeds mount budget');
    }
    const files=[];
    for (const spec of manifest.files) {
        signal?.throwIfAborted();
        const data=await obtain(cache,spec,signal);
        files.push({path:spec.path,file:new File([data],spec.path.split('/').pop())});
    }
    signal?.throwIfAborted();
    await cache.put('/assets/active',new Response(JSON.stringify(descriptor)));
    return files;
}
