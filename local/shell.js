import {createAudio,connectSound} from './media.js';
import {storageKey} from './window-settings.js';
import {chooseFolder} from './choose.js';

// The hidden field holds the keyboard focus, so input methods can compose text.
const canvas=document.querySelector('canvas'), editor=document.querySelector('textarea'), status=document.querySelector('output');
const worker=new Worker('/client.js');
const state=window.client={events:[],frames:0,files:0,fades:0,stats:[],measure:() => worker.postMessage({kind:'stats'}),phase:'boot',error:null};
const show=text => { status.textContent=text; };
const ended=channel => worker.postMessage({kind:'soundEnded',channel});
const audio=createAudio(() => {},{ended}), sounds=connectSound(audio,ended);

worker.onerror=event => { state.error=event.message; show(event.message); };
worker.onmessage=({data:m}) => {
    if (m.kind==='frame') { ++state.frames; return; }
    if (m.kind==='picture') return showPicture(m.bitmap);
    if (m.kind==='file') { ++state.files; state.lastFile=m.path; if (!state.started) show(`Loading ${m.path}`); return; }
    if (m.kind==='sound') return sounds.receive(m.message);
    if (m.kind==='windowState') return localStorage.setItem(storageKey,m.raw);
    if (m.kind==='fade') { ++state.fades; canvas.animate([{filter:'brightness(1)'},{filter:'brightness(0)'}],{duration:255}); return; }
    if (m.kind==='image') {
        const link=document.createElement('a');
        link.href=URL.createObjectURL(m.blob);
        link.download=m.name;
        link.click();
        setTimeout(() => URL.revokeObjectURL(link.href),60000);
        return;
    }
    if (m.kind==='stats') { const {kind,...stats}=m; state.stats.push(stats); return; }
    state.events.push(m);
    if (m.kind==='phase') state.phase=m.phase;
    // The game draws its own cursor.
    if (m.kind==='started') { state.started=true; canvas.classList.add('playing'); show('Running'); }
    if (m.kind==='stopped' || m.kind==='error') canvas.classList.remove('playing');
    if (m.kind==='log') console.log(m.text);
    if (m.kind==='notice') show(`Client notice: ${m.reason}`);
    if (m.kind==='stopped') show('Client closed');
    if (m.kind==='error') { state.error=m.message; show(m.message); console.error(m.message); }
};

// Windows virtual keys by hardware position.
const keys={Backspace:8,Tab:9,Enter:13,NumpadEnter:13,ShiftLeft:16,ShiftRight:16,ControlLeft:17,ControlRight:17,AltLeft:18,AltRight:18,
    PrintScreen:44,Pause:19,CapsLock:20,Escape:27,Space:32,PageUp:33,PageDown:34,End:35,Home:36,ArrowLeft:37,ArrowUp:38,ArrowRight:39,ArrowDown:40,
    Insert:45,Delete:46,Semicolon:186,Equal:187,Comma:188,Minus:189,Period:190,Slash:191,Backquote:192,BracketLeft:219,Backslash:220,
    BracketRight:221,Quote:222,NumpadMultiply:106,NumpadAdd:107,NumpadSubtract:109,NumpadDecimal:110,NumpadDivide:111};
for (let i=0;i<26;++i) keys['Key'+String.fromCharCode(65+i)]=65+i;
for (let i=0;i<10;++i) { keys['Digit'+i]=48+i; keys['Numpad'+i]=96+i; }
for (let i=1;i<=12;++i) keys['F'+i]=111+i;
const held=new Set();
const controls={Backspace:'\b',Tab:'\t',Enter:'\r',Escape:'\x1b'};

function key(event,down) {
    const code=keys[event.code];
    if (!code || (down && (event.isComposing || event.key==='Process'))) return;
    event.preventDefault();
    if (down) held.add(code); else held.delete(code);
    worker.postMessage({kind:'held',keys:[...held]});
    worker.postMessage({kind:'key',key:code,scan:0,down:+down,repeat:+event.repeat,alt:+event.altKey});
    // Windows follows a key press with its character.
    const text=controls[event.key] ?? (event.key.length===1 && !event.ctrlKey && !event.altKey ? event.key : '');
    if (down && text) worker.postMessage({kind:'text',text});
}
editor.addEventListener('keydown',event => key(event,true));
editor.addEventListener('keyup',event => key(event,false));
// Composed or inserted text that no key press reported.
function commit(text) {
    editor.value='';
    if (!text) return;
    // Windows announces input method text with this key, which activates the chat field.
    worker.postMessage({kind:'key',key:229,scan:0,down:1,repeat:0,alt:0});
    // The client's Korean code page has no accented Latin letters; Windows sends the plain ones.
    worker.postMessage({kind:'text',text:text.normalize('NFD').replace(/[\u0300-\u036f]/g,'').normalize('NFC')});
}
editor.addEventListener('compositionend',event => commit(event.data));
editor.addEventListener('input',event => { if (!event.isComposing) commit(editor.value); });
canvas.addEventListener('mousedown',event => event.preventDefault());
editor.addEventListener('blur',() => { held.clear(); worker.postMessage({kind:'held',keys:[]}); worker.postMessage({kind:'cancel'}); });

function mouse(event,wheel=0) {
    const box=canvas.getBoundingClientRect();
    worker.postMessage({kind:'mouse',x:Math.floor((event.clientX-box.left)*size.width/box.width),
        y:Math.floor((event.clientY-box.top)*size.height/box.height),buttons:event.buttons,wheel});
}
canvas.addEventListener('pointerdown',async event => {
    editor.focus({preventScroll:true});
    canvas.setPointerCapture(event.pointerId);
    mouse(event);
    if (!audio.running && await audio.command({op:'unlock'})) await sounds.enabled();
});
for (const type of ['pointermove','pointerup']) canvas.addEventListener(type,event => mouse(event));
canvas.addEventListener('wheel',event => { event.preventDefault(); mouse(event,-Math.sign(event.deltaY)*120); },{passive:false});
canvas.addEventListener('contextmenu',event => event.preventDefault());

const size={width:canvas.width,height:canvas.height};
// Firefox 155 often shows black for a canvas that a worker draws, although the worker's
// picture is complete. There the worker sends each picture and the page shows it.
const pictures=navigator.userAgent.includes('Firefox/') ? canvas.getContext('bitmaprenderer') : null;
const offscreen=pictures ? null : canvas.transferControlToOffscreen();
let picture=null;
function showPicture(bitmap) {
    if (picture) picture.close();
    else requestAnimationFrame(() => { pictures.transferFromImageBitmap(picture); picture=null; });
    picture=bitmap;
}
// The server's choices, as {ActorLookup:{on:true,settings:{Verify:false}}}. ?ActorLookup=0 turns one
// off for this page, ?ActorLookup.Verify=1 changes a setting. A list is written with commas.
const plugins=JSON.parse(document.body.dataset.plugins);
for (const [name,value] of new URLSearchParams(location.search)) {
    const [plugin,key]=name.split('.'), chosen=plugins[plugin];
    if (!chosen) continue;
    if (!key) { chosen.on=value!=='0'; continue; }
    const now=chosen.settings[key];
    if (now===undefined) continue;
    chosen.settings[key]=Array.isArray(now) ? value.split(',').filter(Boolean) : typeof now==='string' ? value : Number(value);
}
const folder=document.body.dataset.choose ? await chooseFolder(document.querySelector('#folder'),show) : null;
show('Starting…');
worker.postMessage({kind:'start',canvas:offscreen,size,content:document.body.dataset.content,folder,
    ports:JSON.parse(document.body.dataset.ports),
    plugins:Object.fromEntries(Object.entries(plugins).filter(([,{on}]) => on).map(([name,{settings}]) => [name,settings])),
    windowState:localStorage.getItem(storageKey)},offscreen ? [offscreen] : []);
