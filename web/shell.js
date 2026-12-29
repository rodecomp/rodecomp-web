import {build, version, content, pins} from './version.js';
import {bindInput} from './input.js';
import {loadSettings, saveSettings} from './settings.js';
import {createAudio,connectSound} from './media.js';
import {storageKey} from './window-settings.js';
const $ = id => document.getElementById(id);
$('fixture').textContent=content;
let canvas, worker, generation = 0, request = 0, frame = 0, raf = 0, ready = false, paused = false;
let rotation = 0, map = true, toggle = false;
let resize, motion, observer, loadId, timer, zoom = 1, reset = false;
let diagnostics, previous, nextSample, inputAt;
const intervals = [];
// Two entries per Windows key code from VK_SHIFT; VK_PAUSE is unused.
const modifierCodes=['ShiftLeft','ShiftRight','ControlLeft','ControlRight','AltLeft','AltRight','','','CapsLock'];
const settings = loadSettings();
let audio, sounds, audioBlob, input, framebuffer;
$('volume').value = Math.round(settings.volume*100);
$('volume').oninput = () => {
    settings.volume = Number($('volume').value)/100;
    if (!saveSettings(settings)) report('error','Volume applies to this session only.');
};
$('capture').onclick = () => {
    if (!ready) return;
    $('capture').disabled = true;
    send('capture');
};
$('sound').onclick = async () => {
    if (!await audio.command({op:'unlock'})) return;
    await sounds.enabled();
    await audio.command({op:'play',channel:'probe',blob:audioBlob,gain:settings.volume});
};
function recordFrame() {
    const now = performance.now();
    if (!diagnostics.firstFrameMs) diagnostics.firstFrameMs = now;
    if (previous) {
        if (intervals.length === 180) intervals.shift();
        intervals.push(now-previous);
    }
    previous = now;
    if (inputAt) {diagnostics.inputToFrameMs = now-inputAt; inputAt = 0;}
    if (now >= nextSample) {nextSample = now+500; send('metrics');}
}
function report(state, text) {
    diagnostics.lastTransition = state;
    if (state === 'error') diagnostics.errorCategory = 'viewer';
    $('status').dataset.state = state;
    $('status').textContent = text;
}
function send(kind, props = {}, transfer = []) {
    worker?.postMessage({kind, version, generation, id: ++request, ...props}, transfer);
    return request;
}
function dimensions() {
    const {width,height} = canvas.getBoundingClientRect();
    const scale = Math.min(devicePixelRatio, 2);
    return {width: Math.round(width * scale), height: Math.round(height * scale), scale};
}
function schedule() {
    if (!ready || frame || raf || paused || document.hidden) return;
    raf = requestAnimationFrame(time => {
        raf = 0;
        if (resize?.width && resize.height) { send('resize',resize); resize = null; }
        if (reset) {send('input',{type:3,x:0,y:0}); reset = false;}
        if (toggle) {send('input',{type:5,x:0,y:0}); toggle = false;}
        if (rotation) {send('input',{type:4,x:rotation,y:0}); rotation = 0;}
        if (motion) { send('input',motion); motion = null; }
        if (zoom !== 1) {send('input',{type:2,x:zoom,y:0}); zoom = 1;}
        frame = send('frame',{time});
    });
}
function suspend() {
    cancelAnimationFrame(raf); raf = 0;
    previous = 0;
    if (paused || document.hidden) send('pause');
    else { send('resume'); schedule(); }
}
function stop() {
    clearTimeout(timer);
    cancelAnimationFrame(raf); raf = frame = 0;
    observer?.disconnect();
    input?.dispose(); input = null;
    audio?.command({op:'close'}); audio = audioBlob = null; $('sound').disabled = true;
    $('capture').disabled = true;
    if (worker) {
        const last = worker;
        const timeout = setTimeout(() => last.terminate(), 1500);
        last.onmessage = ({data}) => {
            if (data.kind === 'stopped') {clearTimeout(timeout); last.terminate();}
        };
        send('stop'); worker = null;
    }
    ready = false;
}
function download(blob,name) {
    const anchor=document.createElement('a');
    anchor.href=URL.createObjectURL(blob);
    anchor.download=name;
    anchor.click();
    setTimeout(()=>URL.revokeObjectURL(anchor.href),1000);
}
function fail(text) { stop(); report('error', text); }
function start() {
    stop(); generation++; paused = reset = false; resize = motion = null; zoom = 1;
    $('cancel').hidden = true; $('pause').textContent = 'Pause';
    rotation = 0; map = true; toggle = false; $('mode').textContent = 'Sprite detail';
    diagnostics = {build, pins, content, phase:'boot', backend:'WebGL 2', locale:'en_US'};
    previous = nextSample = inputAt = intervals.length = 0;
    report('starting', 'Starting WebGL 2…');
    const ended = channel => { if (channel!=='probe') send('soundEnded',{channel}); };
    audio = createAudio(({error}) => { if (error) report('error','Audio unavailable. Check playback permission.'); },{ended});
    sounds = connectSound(audio,ended);
    canvas = $('canvas').cloneNode(false); $('canvas').replaceWith(canvas);
    if (!globalThis.WebAssembly || !globalThis.Worker || !canvas.transferControlToOffscreen)
        return fail('This browser needs WebAssembly and transferable worker canvases.');
    const current = new Worker('./viewer.js', {type:'module'});
    worker = current;
    current.onerror = () => { if (current === worker) fail('Worker failed. Check the browser console and restart.'); };
    current.onmessage = ({data:m}) => {
        if (current !== worker || m.generation !== generation || m.version !== version) return;
        if (m.kind === 'phase') {diagnostics.phase=m.phase;return;}
        if (m.kind === 'sound') return sounds.receive(m);
        if (m.kind === 'cancelEditorComposition') {
            input?.clear();
            return;
        }
        if (m.kind === 'clipboard') {
            const transfer=m.read ? input.readClipboard() : input.copy(m.text);
            transfer.then(value => {
                m.port.postMessage(current===worker && m.generation===generation ? value : false);
                m.port.close();
            });
            return;
        }
        if (m.kind === 'windowState') {
            try { localStorage.setItem(storageKey,m.raw); }
            catch { report('error','Window settings could not be saved.'); }
            return;
        }
        if (m.kind === 'chatLog' || m.kind === 'savedImage') return download(m.blob,m.name);
        if (m.kind === 'modeNotice') {
            report('error',m.reason==='external-navigation-denied' ? 'External navigation blocked.' :
                m.reason==='native-error' ? 'Client initialization or resource error.' : 'Integrity service error. Restart the client.');
            return;
        }
        if (m.kind === 'fade') {
            canvas.animate([{filter:'brightness(1)'},{filter:'brightness(0)'}],{duration:255});
            audio?.command({op:'fadeAll'});
            return;
        }
        if (m.kind === 'frameDone') {
            if (m.id !== frame) return;
            frame = 0; recordFrame(); schedule(); return;
        }
        if (m.kind === 'ready') {
            clearTimeout(timer); ready = true;
            framebuffer = {width:m.width,height:m.height};
            diagnostics.capabilities = {texture:m.limit,renderbuffer:m.renderbuffer,precision:m.precision,storage:m.storage};
            report('ready', `WebGL 2 · ${m.width} × ${m.height} · texture limit ${m.limit} · ${m.storage} · ${build}`);
            schedule();
        }
        if (m.kind === 'screenshot') {
            $('capture').disabled=false;
            if (m.error) return report('error',m.error);
            return download(m.blob,`${content}-${m.id}.jpg`);
        }
        if (m.kind === 'metrics') {
            const times = intervals.slice().sort((a,b)=>a-b);
            const percentile = p => times[Math.floor((times.length-1)*p)];
            $('metrics').textContent = JSON.stringify({...diagnostics,...m,mode:map?'map':'sprite',frames:times.length,
                p50:percentile(.5),p95:percentile(.95),p99:percentile(.99),pendingFrames:frame ? 1 : 0,
                jsHeap:performance.memory?.usedJSHeapSize,elapsedMs:performance.now()},null,2);
        }
        if (m.kind === 'resized') {
            framebuffer = {width:m.width,height:m.height};
            canvas.dataset.size = `${m.width}x${m.height}`;
        }
        if (m.kind === 'lost') {ready = false; frame = 0; report('lost','Graphics context lost. Waiting for recovery…');}
        if (m.kind === 'error' && m.fatal) return fail(m.message);
        if (m.id === loadId) {
            if (m.kind === 'progress') return report('loading','Reading local content…');
            $('cancel').hidden = true;
            if (m.kind === 'loaded') {
                audio.command({op:'map'}); audioBlob = new Blob([m.audio],{type:'audio/wav'});
                $('sound').disabled = false;
                $('capture').disabled = false;
                report('loaded', `Playing ${content} · two sprite frames`);
            }
            if (m.kind === 'error') report('error', m.message);
        }
    };
    const offscreen = canvas.transferControlToOffscreen();
    let windowState;
    try { windowState=localStorage.getItem(storageKey); } catch { /* Session-only settings. */ }
    send('init',{canvas:offscreen, ...dimensions(),build,content,locale:'en_US',windowState},[offscreen]);
    timer = setTimeout(() => fail('Startup timed out. Restart to try again.'),30000);
    observer = new ResizeObserver(() => {resize = dimensions();}); observer.observe(canvas);
    input = bindInput(canvas,$('editor'),e => {
        const index=e.code ? modifierCodes.indexOf(e.code) : -1;
        if (index!==-1 && (e.kind==='keydown'||e.kind==='keyup')) {
            if (!e.repeat) send('modifier',{index,down:e.kind==='keydown'});
            return;
        }
        if (!ready || paused) return;
        if (e.kind.startsWith('pointer')) {
            if (e.buttons) inputAt ||= performance.now();
            send('pointer',{x:e.x,y:e.y,buttons:e.buttons,cancelled:e.cancelled});
        } else if (e.kind==='wheel') {
            inputAt ||= performance.now();
            zoom = Math.min(16,Math.max(1/16,zoom*Math.exp(-Math.sign(e.dy)*.12)));
        } else if (e.kind==='keydown') {
            if (e.code==='KeyR') rotation+=Math.PI/8;
            const delta={ArrowLeft:[-10,0],ArrowRight:[10,0],ArrowUp:[0,-10],ArrowDown:[0,10]}[e.code];
            if (delta) {motion ??= {type:1,x:0,y:0}; motion.x+=delta[0]; motion.y+=delta[1];}
        }
    },()=>framebuffer || dimensions());
}
$('picker').onchange = e => {
    const files = Array.from(e.target.files,file => ({file,path:file.webkitRelativePath.split('/').slice(1).join('/')}));
    e.target.value = '';
    if (!ready || !files.length) return report('error','Wait for the viewer to be ready and select the folder again.');
    $('cancel').hidden = false;
    loadId = send('openContent',{files});
};
if (location.protocol==='https:') {
    fetch('/current.json',{cache:'no-cache'}).then(response => response.json()).then(manifest => {
        if (!manifest.pack || manifest.pack.id!==content || manifest.entry!==location.pathname) return;
        $('hosted').hidden=false;
        $('hosted').onclick=()=>{
            if (!ready) return;
            $('cancel').hidden=false;
            loadId=send('openContent',{pack:manifest.pack});
        };
    }).catch(()=>report('error','Hosted content unavailable. Select a local folder.'));
}
$('cancel').onclick = () => send('cancel');
$('pause').onclick = () => {paused = !paused; $('pause').textContent = paused ? 'Resume' : 'Pause'; suspend();};
$('reset').onclick = () => {motion = null; zoom = 1; rotation = 0; reset = true;};
$('rotate').onclick = () => {rotation += Math.PI/8;};
$('mode').onclick = () => {
    toggle = !toggle; map = !map;
    $('mode').textContent = map ? 'Sprite detail' : 'Map view';
};
$('retry').onclick = start;
document.addEventListener('visibilitychange', suspend);
window.addEventListener('pagehide',stop);
window.addEventListener('pageshow',e => { if (e.persisted) start(); });
start();
