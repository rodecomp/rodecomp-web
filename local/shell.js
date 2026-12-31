import {createAudio,connectSound} from './media.js';
import {storageKey} from './window-settings.js';
import {choose,progress,end,megabytes} from './landing.js';

// The hidden field holds the keyboard focus, so input methods can compose text.
const canvas=document.querySelector('#game canvas'), editor=document.querySelector('textarea'), status=document.querySelector('output');
const worker=new Worker(new URL('client.js',import.meta.url));
const state=window.client={events:[],frames:0,files:0,fades:0,stats:[],measure:() => worker.postMessage({kind:'stats'}),phase:'boot',error:null};
const landing=document.querySelector('#landing'), game=document.querySelector('#game');
const previewing=!!document.body.dataset.preview;
let downloading=false, notSaving=false;
// Before the game starts, the landing page shows what happens; a preview has only the line below the game.
const show=(text,done,total) => { if (previewing || state.started) status.textContent=text; else progress(text,done,total); };
const running=() => show(notSaving ? 'The game files are not being saved: another tab uses them, the browser has no room left, or this window does not allow it.' : '');
function close(title,text) {
    if (previewing) return parent.postMessage({failed:text || title},location.origin);
    game.hidden=true; landing.hidden=false;
    end(title,text);
}
const ended=channel => worker.postMessage({kind:'soundEnded',channel});
const audio=createAudio(() => {},{ended}), sounds=connectSound(audio,ended);

// In a preview, the page around this one passes the input on to the other side.
const input=message => {
    worker.postMessage(message);
    if (document.body.dataset.preview) parent.postMessage({input:message},location.origin);
};

worker.onerror=event => { state.error=event.message; close('The game stopped',event.message); };
worker.onmessage=({data:m}) => {
    if (m.kind==='frame') { ++state.frames; if (downloading) { downloading=false; running(); } return; }
    if (m.kind==='file') { ++state.files; state.lastFile=m.path; if (!state.started) show('Starting the game…'); return; }
    if (m.kind==='download') {
        if (m.full) { state.full=notSaving=true; return; }
        state.downloaded=(state.downloaded ?? 0)+(m.bytes ?? 0);
        if (m.total) { state.prepared=m.done; show('Downloading the game files…',m.done,m.total); }
        else if (m.bytes) { downloading=state.started; show(`Downloading ${megabytes(m.bytes)}…`); }
        return;
    }
    if (m.kind==='scene') { const {kind,...scene}=m; state.scene=scene; parent.postMessage({scene},location.origin); return; }
    if (m.kind==='picture') return parent.postMessage({picture:m.blob},location.origin);
    if (m.kind==='saving') { state.saving=m.saving; notSaving=!m.saving; return; }
    if (m.kind==='sound') return sounds.receive(m.message);
    if (m.kind==='windowState') { if (!document.body.dataset.preview) localStorage.setItem(storageKey,m.raw); return; }
    if (m.kind==='fade') { ++state.fades; canvas.animate([{filter:'brightness(1)'},{filter:'brightness(0)'}],{duration:m.duration}); return; }
    if (m.kind==='hold') { hold=m.on; if (hold) holdPointer(); else if (document.pointerLockElement===canvas) document.exitPointerLock(); return; }
    if (m.kind==='beep') { beep(); return; }
    if (m.kind==='copy') { navigator.clipboard?.writeText(m.text).catch(() => {}); return; }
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
    if (m.kind==='started') {
        state.started=true; landing.hidden=true; game.hidden=false;
        canvas.classList.add('playing'); running();
        editor.focus({preventScroll:true});
    }
    if (m.kind==='stopped' || m.kind==='error') canvas.classList.remove('playing');
    if (m.kind==='log') console.log(m.text);
    if (m.kind==='notice') show(`Client notice: ${m.reason}`);
    if (m.kind==='stopped') close('Thanks for playing','');
    if (m.kind==='error') { state.error=m.message; close('The game stopped',m.message); console.error(m.message); }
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

let paste=null;
function key(event,down) {
    const code=keys[event.code];
    if (!code || (down && (event.isComposing || event.key==='Process'))) return;
    // The browser only gives the clipboard to its own paste, right after this. The game gets the key once it has the text.
    if (down && code===86 && event.ctrlKey && !event.altKey && !paste) {
        const timer=setTimeout(() => { input({kind:'pasted',text:''}); paste(); },50);
        paste=() => { clearTimeout(timer); key(event,true); paste=null; };
        return;
    }
    if (!down && code===86) paste?.();
    event.preventDefault();
    if (down) held.add(code); else held.delete(code);
    input({kind:'held',keys:[...held]});
    input({kind:'key',key:code,scan:0,down:+down,repeat:+event.repeat,alt:+event.altKey});
    // Windows follows a key press with its character.
    const text=controls[event.key] ?? (event.key.length===1 && !event.ctrlKey && !event.altKey ? event.key : '');
    if (down && text) input({kind:'text',text});
}
editor.addEventListener('keydown',event => key(event,true));
editor.addEventListener('keyup',event => key(event,false));
editor.addEventListener('paste',event => {
    event.preventDefault();
    input({kind:'pasted',text:event.clipboardData.getData('text/plain').slice(0,16384)});
    paste?.();
});
// Composed or inserted text that no key press reported.
function commit(text) {
    editor.value='';
    if (!text) return;
    // Windows announces input method text with this key, which activates the chat field.
    input({kind:'key',key:229,scan:0,down:1,repeat:0,alt:0});
    // The client's Korean code page has no accented Latin letters; Windows sends the plain ones.
    input({kind:'text',text:text.normalize('NFD').replace(/[\u0300-\u036f]/g,'').normalize('NFC')});
}
editor.addEventListener('compositionend',event => commit(event.data));
editor.addEventListener('input',event => { if (!event.isComposing) commit(editor.value); });
canvas.addEventListener('mousedown',event => event.preventDefault());
// Firefox ignores the focus call of the press that brings the keyboard into a preview's frame.
canvas.addEventListener('click',() => { if (document.activeElement!==editor) { editor.blur(); editor.focus({preventScroll:true}); } });
editor.addEventListener('blur',() => { held.clear(); input({kind:'held',keys:[]}); input({kind:'cancel'}); });

// Some plugins turn the view with the mouse and hold the pointer in the game. Browsers may want a click first.
let hold=false;
const holdPointer=() => { canvas.requestPointerLock()?.catch?.(() => {}); };
let beeper=null;
function beep() {
    beeper??=new AudioContext();
    const tone=beeper.createOscillator(), level=beeper.createGain(), now=beeper.currentTime;
    tone.frequency.value=660; level.gain.setValueAtTime(.15,now); level.gain.exponentialRampToValueAtTime(.001,now+.25);
    tone.connect(level).connect(beeper.destination);
    tone.start(now); tone.stop(now+.25);
}

function mouse(event,wheel=0) {
    const box=canvas.getBoundingClientRect();
    input({kind:'mouse',x:Math.floor((event.clientX-box.left)*size.width/box.width),
        y:Math.floor((event.clientY-box.top)*size.height/box.height),buttons:event.buttons,wheel,
        movedX:(wheel ? 0 : event.movementX)*size.width/box.width,movedY:(wheel ? 0 : event.movementY)*size.height/box.height,
        across:(event.clientX-box.left)/box.width,down:(event.clientY-box.top)/box.height});
}
if (previewing) canvas.addEventListener('pointerleave',() => input({kind:'leave'}));
canvas.addEventListener('pointerdown',async event => {
    editor.focus({preventScroll:true});
    if (!hold) canvas.setPointerCapture(event.pointerId);
    else if (document.pointerLockElement!==canvas) holdPointer();
    mouse(event);
    if (!audio.running && await audio.command({op:'unlock'})) await sounds.enabled();
});
for (const type of ['pointermove','pointerup']) canvas.addEventListener(type,event => mouse(event));
canvas.addEventListener('wheel',event => { event.preventDefault(); mouse(event,-Math.sign(event.deltaY)*120); },{passive:false});
canvas.addEventListener('contextmenu',event => event.preventDefault());

// The server's choices, as {ActorLookup:{on:true,settings:{Verify:false}}}. ?ActorLookup=0 turns one
// off for this page, ?ActorLookup.Verify=1 changes a setting. A list is written with commas.
const plugins=JSON.parse(document.body.dataset.plugins);
for (const [name,value] of new URLSearchParams(location.search)) {
    const [plugin,key]=name.split('.');
    if (!Object.hasOwn(plugins,plugin)) continue;
    const chosen=plugins[plugin];
    if (!key) { chosen.on=value!=='0'; continue; }
    if (!Object.hasOwn(chosen.settings,key)) continue;
    const now=chosen.settings[key];
    chosen.settings[key]=Array.isArray(now) ? (value ? value.split(',') : []) : typeof now==='string' ? value : Number(value);
}
// In the dashboard's preview, the dashboard's page around this one sends the folder and the plugins.
const preview=document.body.dataset.preview ? await new Promise(resolve => {
    addEventListener('message',({source,origin,data}) => { if (source!==parent || origin!==location.origin) return; if (data.input) worker.postMessage(data.input); else resolve(data); });
    parent.postMessage('ready',location.origin);
}) : null;
document.body.classList.toggle('preview',!!preview);
if (preview) { landing.hidden=true; game.hidden=false; [canvas.width,canvas.height]=preview.size; }
const {folder=null,stream=false}=preview ?? (document.body.dataset.choose ? await choose(!!document.body.dataset.stream) : {});
// The game fills the window it starts in, with one game pixel on one screen pixel: anything between blurs the
// text. Very dense screens use a whole number of screen pixels. The game's windows need at least 1024x768.
const dense=() => Math.max(1,Math.floor(devicePixelRatio));
if (!preview) {
    canvas.width=Math.max(1024,Math.floor(innerWidth*devicePixelRatio/dense()));
    canvas.height=Math.max(768,Math.floor(innerHeight*devicePixelRatio/dense()));
}
const size={width:canvas.width,height:canvas.height};
// The game keeps its size. When the window changes later, the whole picture is scaled into it.
function fit() {
    const exact=dense()/devicePixelRatio, room=Math.min(innerWidth/size.width,innerHeight/size.height);
    const scale=room>=exact && room<exact*1.01 ? exact : room;
    const place=(whole,part) => `${Math.round((whole-part*scale)/2*devicePixelRatio)/devicePixelRatio}px`;
    canvas.style.width=`${size.width*scale}px`; canvas.style.height=`${size.height*scale}px`;
    canvas.style.left=place(innerWidth,size.width); canvas.style.top=place(innerHeight,size.height);
    canvas.style.imageRendering=Number.isInteger(scale*devicePixelRatio) ? 'pixelated' : 'auto';
}
if (!preview) { fit(); addEventListener('resize',fit); }
const offscreen=canvas.transferControlToOffscreen();
show('Starting the game…');
worker.postMessage({kind:'start',canvas:offscreen,content:document.body.dataset.content,folder,stream,
    ports:JSON.parse(document.body.dataset.ports),
    plugins:preview ? preview.plugins : Object.fromEntries(Object.entries(plugins).filter(([,{on}]) => on).map(([name,{settings}]) => [name,settings])),
    preview:preview?.scene,
    windowState:preview ? null : localStorage.getItem(storageKey)},[offscreen]);
