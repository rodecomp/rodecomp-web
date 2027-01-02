// Classic worker: the linked client is a script, its host services are modules.
importScripts('modes.js');

const phases=[];
let client, scene=null, shown='', resting=false, waiting=false, picture=null, running=false, busy=false, stopped=false, leftButton=false, steps=0, stepTime=0, pasted='';
const post=(kind,fields={}) => postMessage({kind,...fields});
const enter=phase => { phases.push(phase); post('phase',{phase}); };
const stream=() => client.gameStream.state;
// The peer ended the connection. The client's own close reports 'closed' instead.
const lost=() => stream()==='failed' || stream()==='eof';

// Live textures, so a test can see whether repeated map visits retain any.
let textures=0;
const graphics=WebGL2RenderingContext.prototype, {createTexture,deleteTexture}=graphics;
graphics.createTexture=function() { ++textures; return createTexture.call(this); };
graphics.deleteTexture=function(texture) { if (texture) --textures; deleteTexture.call(this,texture); };

// canvas: the page's own, drawn from here.
// folder: the files the player selected, or null. stream: the address of the server's files, which are kept for
// the next visit, or ''. With neither, the files come from a test's content server.
// ports: the phase behind each port the game server names, such as {6121:'character',5121:'map'}.
// relay: {address,server} when a relay or a tunnel carries the connections instead of this page's server, or null.
// A tunnel is a server such as wss://play.example.com, and needs no relay. font: the address of the font.
// plugins: the plugins that are on, each with all its settings, such as {ActorLookup:{Verify:false}}.
// preview: the scene of a preview, as the RO_PREVIEW_ values that platform/plugins/preview/scene.cpp reads.
// No server is contacted.
async function start({canvas,content,folder,stream:streamed,windowState,plugins,ports,relay,font,preview}) {
    scene=preview;
    enter('capabilities');
    const probe=new OffscreenCanvas(1,1).getContext('webgl2');
    if (!probe) throw new Error('WebGL 2 is not available in this browser');
    probe.getExtension('WEBGL_lose_context')?.loseContext();
    enter('mount');
    const [{contentFs,fetchSync,openServer,playableFont},{Stream},{createText},{createSound,encodeScreenshot},{windowSettings}]=
        await Promise.all(['files','stream','text','media','window-settings'].map(name => import(`./${name}.js`)));
    const ways=relay && await import('./relay.js');
    const relayed=relay ? relay.server.startsWith('wss://') ? ways.openTunnel(relay.server) : ways.openRelay(relay) : null;
    // A scene plays a recording, and its login screen has no server to reach.
    const connection=scene ? {state:'closed',generation:0,pending:0,connect() { this.state='failed'; return ++this.generation; },
        close() { this.state='closed'; },read() { return this.state; },write() { return this.state; }} : new Stream(relayed ?? undefined);
    const list=name => JSON.parse(new TextDecoder().decode(fetchSync(name)));
    const remote=streamed ? await (await import('./remote.js')).openRemote(state => post('download',state),streamed,!scene) : null;
    const files=folder || remote ? await (await import('./folder.js')).openFolder(folder ?? remote.files,list('replaced.json')) : openServer(content);
    if (remote) {
        post('saving',{saving:remote.saving});
        await remote.prepare(files,list('startup.json'));
    }
    // The scenes' own maps, which no game client has.
    if (scene) {
        const bytes=fetchSync('rooms.bin'), length=new DataView(bytes.buffer).getUint32(0,true), rooms=new Map(), {read,find,place}=files;
        let at=4+length;
        for (const [path,size] of JSON.parse(new TextDecoder().decode(bytes.subarray(4,at)))) { rooms.set(path,bytes.subarray(at,at+size)); files.index.loose.push([path,size]); at+=size; }
        files.read=(root,path) => (root==='loose' && rooms.get(path)) || read(root,path);
        files.find=path => rooms.get(path) ?? find(path);
        files.place=path => rooms.has(path) ? null : place(path); // Nothing to download.
    }
    // Files that plugins have inside their DLL on the desktop: {plugin: {id: bytes}}.
    const resources={};
    await Promise.all(['CustomUI','DamageDigits','EnhancedWater','TorchFire'].filter(name => name in (plugins ?? {})).map(async name => {
        const response=await fetch(name+'.bin');
        if (!response.ok) throw new Error(`${name}.bin: HTTP ${response.status}`);
        const bytes=new Uint8Array(await response.arrayBuffer()), length=new DataView(bytes.buffer).getUint32(0,true), files=resources[name]={};
        let at=4+length;
        for (const [id,size] of JSON.parse(new TextDecoder().decode(bytes.subarray(4,at)))) files[id]=bytes.subarray(at,at+=size);
    }));
    const fonts=await createText([playableFont(fetchSync(font))]);
    const decoders=new Map([[949,'euc-kr'],[129,'euc-kr'],[65001,'utf-8'],[0,'windows-1252'],[874,'windows-874'],[932,'shift_jis'],[936,'gbk'],[950,'big5'],
        ...Array.from({length:9},(_,i) => [1250+i,`windows-${1250+i}`])]
        .map(([page,name]) => [page,new TextDecoder(name)]));
    // The client draws and measures the same few texts again on most frames.
    const runs=new Map();
    const sound=createSound(message => post('sound',{message}));
    self.soundEnded=sound.ended;
    const jpeg=(pixels,width,height,quality) => {
        for (let i=0;i<pixels.length;i+=4) { [pixels[i],pixels[i+2]]=[pixels[i+2],pixels[i]]; pixels[i+3]=255; }
        return encodeScreenshot(pixels,width,height,{bottomUp:false,quality});
    };
    client=await Module({
        canvas, sound, gameStream:connection, plugins, resources, preview:scene,
        preRun:[module => {
            for (const root of ['archive','loose']) {
                module.FS.mkdir('/'+root);
                module.FS.mount(contentFs(module.FS,files.index[root],path => { post('file',{path}); remote?.expect(files,path); return files.read(root,path); }),{},'/'+root);
            }
        }],
        print:text => post('log',{text}), printErr:text => post('log',{text}),
        onPhase:enter,
        modeNotice:reason => post('notice',{reason}),
        modeMessage:(caption,text) => post('log',{text:`[${decoders.get(949).decode(caption)}] ${decoders.get(949).decode(text)}`}),
        textRun(bytes,page,style) {
            const decoder=decoders.get(page);
            if (!decoder) throw new Error(`Unsupported code page ${page}`);
            const text=decoder.decode(bytes), key=`${style.size} ${style.face} ${style.weight} ${style.italic} ${text}`;
            let run=runs.get(key);
            if (run) runs.delete(key);
            else {
                run=fonts.layout(text,style);
                if (runs.size>=1024) runs.delete(runs.keys().next().value);
            }
            runs.set(key,run); // Last in the map is most recently used.
            return run;
        },
        uiSettings:windowSettings(windowState,raw => post('windowState',{raw})),
        copyText:text => post('copy',{text}), pastedText:() => pasted,
        // The server knows the real addresses. The page only says which phase comes next.
        takeGameRoute(address,port,override) {
            if (scene) return '';
            if (relayed) {
                const route=relayed.route(address,port,override);
                if (!route) post('log',{text:`The relay gave no pass for ${address}:${port}`});
                return route;
            }
            // The account server's port field is unset; its built-in address text names port 6900.
            const wanted=Number(override.split(':')[1]) || port;
            const phase=wanted===6900 ? 'login' : ports[wanted];
            if (!phase) {
                post('log',{text:`The game server named port ${wanted}, which is not in server.json`});
                return '';
            }
            try { return new TextDecoder().decode(fetchSync('/route/'+phase)); }
            catch { return ''; }
        },
        fadeMode:(logo,duration) => { post('fade',{duration}); return new Promise(resolve => setTimeout(resolve,duration)); },
        holdPointer:on => post('hold',{on}), beep:() => post('beep'),
        cancelEditorComposition() {}, modifierHeld:key => key===1 ? leftButton : !!self.held?.has(key), keyAt:scan => self.codes?.[scan] ?? 0,
        clipboard:async (read,text) => { if (read) return pasted; post('copy',{text}); return true; }, saveChat:() => false,
        saveScreenshot:async (path,pixels,width,height,quality) => post('image',{name:decoders.get(949).decode(path).split(/[\\/]/).at(-1),
            blob:await jpeg(pixels,width,height,quality/100)})
    });
    client._web_start_plugins();
    if (scene && !client._web_start_preview()) throw new Error('The preview scene could not start');
    enter('renderer');
    const code=await client.ccall('web_start','number',[],[],{async:true});
    if (code) throw new Error(`Startup step ${code} failed`);
    if (scene) client._web_prepare_preview();
    if (client._web_begin_login()) throw new Error('Login mode refused');
    running=true;
    if (scene) picture=() => canvas.convertToBlob({type:'image/webp'}).then(blob => post('picture',{blob}));
    post('started');
    again();
}

// Browsers stop the animation frames of a page that nobody sees. The game must go on slowly then: the game
// server drops a client that says nothing for a minute. Timers of a worker keep running.
let timer=0, request=0;
function again() {
    if (waiting || resting || !running) return;
    waiting=true;
    request=requestAnimationFrame(frame);
    if (!scene) timer=setTimeout(frame,250);
}

// These calls only queue input. They must also run while a frame is suspended, because
// a native message box waits for its answer inside one frame.
function deliver(m) {
    if (m.kind==='mouse') {
        if (scene) client._web_preview_mouse(m.across,m.down,m.buttons,m.wheel);
        else client._web_mouse(m.x,m.y,m.buttons,m.wheel);
        client._web_mouse_move(m.movedX,m.movedY);
    } else if (m.kind==='key') {
        if (scene && client._web_preview_key(m.key,m.down)) return;
        client._web_key(m.key,m.scan,m.down,m.repeat,m.alt);
    }
    else if (m.kind==='text') type(m.text);
    else if (m.kind==='cancel') { if (scene) client._web_preview_leave(1); client._web_input_cancel(); client._web_mouse_cancel(); }
    else if (m.kind==='leave') client._web_preview_leave(0);
    // Both sides of a comparison play from the same moment, and look the same way.
    else if (m.kind==='pair') client._web_preview_pair(Math.max(0,Date.now()-m.from),Date.now()-m.start,m.control);
    else if (m.kind==='mute') client._web_preview_mute(m.on);
    else if (m.kind==='rest') { resting=m.on; again(); }
    else if (m.kind==='picture') wanted=true;
    else if (m.kind==='view') view(m.values);
    else if (m.kind==='resetView') client._web_preview_reset_view();
}

// Each character goes in as the service's alphabet has it: whole, with its Vietnamese tone apart, or without its
// accents, which is what Windows sends when the alphabet lacks them.
function type(text) {
    for (const character of text.normalize('NFC')) {
        const parts=character.normalize('NFD'), tone=/[\u0300\u0301\u0303\u0309\u0323]/;
        const forms=[character,parts.replace(tone,'').normalize('NFC')+(parts.match(tone)?.[0] ?? ''),parts.replace(/[\u0300-\u036f]/g,'').normalize('NFC')];
        forms.some(form => form && client.ccall('web_text','number',['string'],[form])===0);
    }
}

// The camera of a scene as five numbers, or null when it has none. With values: look that way.
function view(values) {
    const at=client._malloc(20);
    if (values) client.HEAPF32.set(values,at>>2);
    const known=client._web_preview_view(at,values ? 1 : 0), now=known ? [...client.HEAPF32.subarray(at>>2,(at>>2)+5)] : null;
    client._free(at);
    return now;
}

// What the page around a preview shows beside it.
function report() {
    if (!client._web_preview_ready()) return;
    const rows=client.UTF8ToString(client._web_preview_info()).split('\n').filter(Boolean).map(row => row.split('\t')), now={rows,view:view(),control:client._web_preview_control()}, text=JSON.stringify(now);
    if (text!==shown) { shown=text; post('scene',{...now,start:Date.now()-client._web_preview_age()}); }
}

// The native frame may suspend, for example during a fade. Never enter it twice.
let wanted=false, tick=0;
async function frame() {
    clearTimeout(timer); cancelAnimationFrame(request);
    waiting=false;
    if (!running || busy) return;
    // Scenes draw 30 pictures a second, on a common clock: both sides of a comparison show the same moments.
    const now=Math.floor(Date.now()/33);
    if (scene && now===tick && client._web_preview_ready() && !client._web_preview_smooth()) return again();
    tick=now;
    busy=true;
    try {
        const started=performance.now();
        const result=await client.ccall('web_step_mode','number',['number'],[lost() ? 1 : 0],{async:true});
        ++steps; stepTime+=performance.now()-started;
        post('frame');
        if (result!==1) { running=false; post('stopped',{result}); }
        else if (scene && steps%6===0) report();
        // The canvas keeps its picture only until this frame ends.
        if (wanted) { wanted=false; picture(); }
    } catch (error) { fail(error); }
    busy=false;
    again();
}

function fail(error) {
    running=false; stopped=true;
    if (phases.at(-1)!=='error') enter('error');
    // A C++ exception arrives as a bare number.
    const message=typeof error==='number' ? client?.getExceptionMessage?.(error)?.join(': ') : error?.stack;
    post('error',{message:String(message ?? error),phases});
}

self.onmessage=({data:m}) => {
    if (stopped) return;
    if (m.kind==='start') return void start(m).catch(fail);
    if (m.kind==='soundEnded') return self.soundEnded?.(m.channel);
    if (m.kind==='held') { self.held=new Set(m.keys); self.codes=m.codes; return; }
    if (m.kind==='pasted') { pasted=m.text; return; }
    if (m.kind==='stats') return post('stats',{heap:client.HEAPU8.length,textures,steps,stepTime});
    if (m.kind==='mouse') leftButton=!!(m.buttons&1);
    if (m.kind==='cancel') leftButton=false;
    if (running) deliver(m);
};
