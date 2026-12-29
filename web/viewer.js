import createRuntime from './runtime.js';
import {windowSettings} from './window-settings.js';
import {build, version, content, digests} from './version.js';
import {openContent} from './store.js';
import {createText} from './text.js';
import {createSound, encodeScreenshot} from './media.js';
import {mountPack} from './pack.js';

let generation, runtime, canvas, controller, stopped = false, lost = false, paused = false;
let modifiers=0;
let startup, loading, desiredLoad;
let captureJob;
let fonts;
const decoders=new Map([[949,new TextDecoder('euc-kr',{fatal:true})],[65001,new TextDecoder('utf-8',{fatal:true})],
    [1252,new TextDecoder('windows-1252',{fatal:true})]]);
function textRun(bytes,page,style) {
    if (!fonts || !decoders.has(page)) throw new Error('Unsupported font or code page');
    return fonts.layout(decoders.get(page).decode(bytes),style);
}
function encodeScene(bytes,width,height) {
    // RendererCore surfaces are top-down BGRA; scene alpha is opaque.
    for (let i=0;i<bytes.length;i+=4) {
        const blue=bytes[i]; bytes[i]=bytes[i+2]; bytes[i+2]=blue; bytes[i+3]=255;
    }
    // encodeScreenshot copies into the canvas before yielding to the encoder.
    return encodeScreenshot(bytes,width,height,{bottomUp:false});
}
function capture(bytes,width,height) {
    captureJob=encodeScene(bytes,width,height);
}
const sound = createSound(message => postMessage({...message,kind:'sound',generation,version}));
const callbacks = new AbortController();
let last = 0, clock = 0, sequence = 0;
let jobs = 0, loads = 0, asset = null, loadMs = 0, cacheHits = 0, cacheMisses = 0;
function reply(kind, id, fields = {}) {
    postMessage({kind,id,generation,version,...fields});
}
function transition(phase) {
    reply('phase',sequence,{phase});
}
function check(code) {
    if (code !== 0) throw new Error(['Invalid runtime state','GPU operation failed','Unsupported content'][Math.abs(code)-1] || 'Runtime error');
}
function ready(id) {
    const gl = canvas.getContext('webgl2');
    if (!gl) throw new Error('Worker WebGL 2 unavailable');
    reply('ready',id,{width:canvas.width,height:canvas.height,limit:gl.getParameter(gl.MAX_TEXTURE_SIZE),
        storage:navigator.storage?.getDirectory ? 'OPFS available' : 'memory cache',
        renderbuffer:gl.getParameter(gl.MAX_RENDERBUFFER_SIZE),precision:gl.getShaderPrecisionFormat(gl.FRAGMENT_SHADER,gl.HIGH_FLOAT).precision,
        extensions:gl.getSupportedExtensions()});
}
async function init(m) {
    if (m.build !== build || m.content !== content || m.locale !== 'en_US') throw new Error('Incompatible build, locale or content version');
    transition('capabilities');
    canvas = m.canvas; canvas.width = m.width; canvas.height = m.height;
    canvas.addEventListener('webglcontextlost', e => {
        e.preventDefault(); lost = true; controller?.abort(); reply('lost',m.id);
    },{signal:callbacks.signal});
    canvas.addEventListener('webglcontextrestored', () => {
        if (stopped) return;
        try {
            check(runtime._web_init(canvas.width,canvas.height));
            last = 0; lost = false; ready(m.id);
        } catch { reply('error',m.id,{fatal:true,message:'Graphics restoration failed. Restart the viewer.'}); }
    },{signal:callbacks.signal});
    transition('renderer');
    runtime = await createRuntime({canvas,onPhase:transition,capture,textRun,sound,
        uiSettings:windowSettings(m.windowState,raw=>reply('windowState',sequence,{raw})),
        modeNotice:reason => reply('modeNotice',sequence,{reason}),
        cancelEditorComposition:() => reply('cancelEditorComposition',sequence),
        saveChat:(name,page,text) => {
            const encoding=decoders.get(page)?.encoding;
            if (!encoding) return false;
            // A saved log keeps its readable text even when a line has bad bytes.
            const decoder=new TextDecoder(encoding);
            reply('chatLog',sequence,{name:decoder.decode(name),blob:new Blob([decoder.decode(text)],{type:'text/plain;charset=utf-8'})});
            return true;
        },
        saveScreenshot:async (path,pixels,width,height) => {
            const blob=await encodeScene(pixels,width,height);
            reply('savedImage',sequence,{name:decoders.get(949).decode(path).split(/[\\/]/).pop(),blob});
        },
        // The page keeps Tab for focus, and the viewer has no window that drags.
        modifierHeld:key => key>=16 && !!(modifiers & (3 << ((key-16)*2))),
        clipboard:(read,text) => new Promise(resolve => {
            if (callbacks.signal.aborted) return resolve(false);
            const {port1,port2}=new MessageChannel();
            const finish=ok => {
                clearTimeout(timer);
                callbacks.signal.removeEventListener('abort',cancel);
                port1.close(); resolve(ok);
            };
            const cancel=() => finish(false);
            const timer=setTimeout(cancel,5000);
            callbacks.signal.addEventListener('abort',cancel,{once:true});
            port1.onmessage=event => finish(read ? event.data : event.data===true);
            postMessage({kind:'clipboard',generation,version,read,text,port:port2},[port2]);
        }),
        fadeMode:async logo => {
            if (logo) throw new Error('Required fade asset unavailable: rag_logo.bmp');
            reply('fade',sequence);
            await new Promise(resolve => setTimeout(resolve,255));
        }});
    if (stopped) return;
    if (runtime._web_init(m.width,m.height)) throw new Error('Worker WebGL 2 initialization failed. Check GPU support.');
    transition('ready');
    ready(m.id);
}
async function open(m) {
    controller?.abort();
    const current = controller = new AbortController();
    const start = performance.now();
    ++jobs;
    const signal = current.signal;
    transition('mount');
    let store;
    const staged = [];
    let label=0;
    try {
        let lastProgress = -Infinity;
        const files = m.pack ? await mountPack(m.pack,signal,digests) : m.files;
        store = await openContent(files,{signal,onProgress:() => {
            if (performance.now()-lastProgress > 100) { reply('progress',m.id); lastProgress = performance.now(); }
        }});
        let remaining=32*1024*1024;
        let audio;
        for (const name of ['texture/corners.bmp','sprite/probe.spr','sprite/probe.act','probe.rsw','model/marker.rsm','probe.gnd','probe.gat','probe.ttf','probe.wav']) {
            let bytes;
            asset = name;
            try { bytes = await store.read('data/'+name); }
            catch (error) { throw new Error(`${name}: ${error.code || 'read failed'}`); }
            const hash = new Uint8Array(await crypto.subtle.digest('SHA-256',bytes));
            signal.throwIfAborted();
            if (Array.from(hash,n=>n.toString(16).padStart(2,'0')).join('') !== digests[name])
                throw new Error(`Content revision mismatch: ${name}`);
            if (name==='probe.wav') {audio=bytes.buffer; continue;}
            if (name==='probe.ttf') {
                if (!fonts) {
                    const loaded=await createText([bytes]);
                    if (signal.aborted) {loaded.close();signal.throwIfAborted();}
                    fonts=loaded;
                }
                label=runtime._malloc(128*32*4);
                if (!label) throw new Error('Out of WASM memory');
                check(runtime._web_map_label(label));
                continue;
            }
            remaining-=bytes.length;
            if (remaining<0) throw new Error('Scene exceeds the decoded file limit');
            const target='/loose/data/'+name;
            runtime.FS.mkdirTree(target.slice(0,target.lastIndexOf('/')));
            runtime.FS.writeFile(target,bytes,{canOwn:true});
            staged.push(target);
        }
        transition('loading');
        check(runtime._web_load_ready(label,128*32*4)); clock = last = 0;
        check(runtime._web_step(0));
        ++loads; loadMs = performance.now()-start;
        cacheHits += store.stats.hits; cacheMisses += store.stats.misses;
        transition('viewer');
        postMessage({kind:'loaded',id:m.id,generation,version,audio},[audio]);
    } catch (error) {
        if (!stopped) reply('error',m.id,{fatal:false,message:signal.aborted ? 'Load cancelled' : error.message});
    } finally {
        if (label) runtime._free(label);
        for (const path of staged) runtime.FS.unlink(path);
        await store?.close();
        --jobs;
        if (controller === current) controller = null;
    }
}
self.onmessage = async ({data:m}) => {
    if (stopped || (generation !== undefined && generation !== m.generation)) return;
    generation ??= m.generation;
    if (m.id <= sequence) return;
    sequence = m.id;
    try {
        if (m.version !== version) throw new Error('Protocol mismatch');
        if (m.kind === 'stop') {
            transition('stopping');
            stopped = true; callbacks.abort(); controller?.abort();
            await Promise.allSettled([startup,loading]);
            runtime?._web_shutdown();
            fonts?.close(); fonts=undefined;
            transition('stopped');
            reply('stopped',m.id,{jobs,textures:runtime?._web_textures() ?? 0});
            close(); return;
        }
        if (m.kind === 'init') {
            if (canvas) throw new Error('Duplicate initialization');
            startup = init(m); await startup; return;
        }
        if (m.kind === 'pause' || m.kind === 'resume') {
            paused = m.kind === 'pause'; modifiers=0; last = 0;
            runtime?._web_mouse_cancel(); return;
        }
        if (m.kind === 'soundEnded') { sound.ended(m.channel); return; }
        if (m.kind==='modifier') {
            if (!Number.isInteger(m.index) || m.index<0 || m.index>8) throw Error('Invalid modifier');
            const bit=1<<m.index;
            modifiers=m.down && !paused ? modifiers|bit : modifiers&~bit;
            return;
        }
        if (!runtime || lost) return;
        switch (m.kind) {
        case 'openContent': {
            // Supersede prior requests without allowing stacked mounts or lost cleanup.
            desiredLoad=m.id;
            controller?.abort();
            const current=Promise.resolve(loading).then(() => {
                if (!stopped && !lost && desiredLoad===m.id) return open(m);
            });
            loading=current;
            await current;
            if (loading===current) loading=null;
            break;
        }
        case 'cancel':
            if (!controller && desiredLoad) reply('error',desiredLoad,{fatal:false,message:'Load cancelled'});
            desiredLoad=undefined; controller?.abort(); break;
        case 'pointer':
            if (m.cancelled) runtime._web_mouse_cancel();
            else if (!paused) check(runtime._web_mouse(m.x,m.y,m.buttons,0));
            break;
        case 'input': check(runtime._web_enqueue_event(m.type,m.x,m.y)); break;
        case 'resize':
            if (!m.width || !m.height) break;
            if (m.width !== canvas.width || m.height !== canvas.height) {
                check(runtime._web_resize(m.width,m.height)); canvas.width=m.width; canvas.height=m.height;
            }
            reply('resized',m.id,{width:canvas.width,height:canvas.height}); break;
        case 'capture':
            if (captureJob) break;
            try {
                check(runtime._web_capture());
                const blob=await captureJob;
                if (!stopped) reply('screenshot',m.id,{blob});
            } catch {
                if (!stopped) reply('screenshot',m.id,{error:'JPEG capture unavailable. Try a smaller viewport.'});
            } finally {captureJob=null;}
            break;
        case 'metrics':
            reply('metrics',m.id,{jobs,loads,asset,loadMs,cacheHits,cacheMisses,
                heap:runtime.HEAPU8.byteLength,textures:runtime._web_textures(),
                decodedTextureBytes:runtime._web_texture_bytes(),
                gpuColorDepthAndTextureBytes:canvas.width*canvas.height*8+runtime._web_texture_bytes()});
            break;
        case 'frame':
            if (!paused) {
                if (last) clock += Math.max(0, Math.min(100,m.time-last));
                last = m.time; check(runtime._viewer_mouse_step()); check(runtime._web_step(clock));
            }
            reply('frameDone',m.id,{clock}); break;
        default: throw new Error('Unknown worker message');
        }
    } catch (error) {
        transition('error');
        reply('error',m.id,{fatal:true,message:error.message});
    }
};
