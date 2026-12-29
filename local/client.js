// Classic worker: the linked client is a script, its host services are modules.
importScripts('/modes.js');

const phases=[];
let client, running=false, busy=false, stopped=false, leftButton=false, steps=0, stepTime=0;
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

// Sends each presented picture to the page. The native client also presents while a
// message box holds one frame open, so this follows the draw and not the frame.
function sendPictures(canvas) {
    const {bindFramebuffer,blitFramebuffer}=graphics;
    let screen=true;
    graphics.bindFramebuffer=function(target,framebuffer) {
        if (target!==this.READ_FRAMEBUFFER) screen=!framebuffer;
        bindFramebuffer.call(this,target,framebuffer);
    };
    graphics.blitFramebuffer=function(...area) {
        blitFramebuffer.apply(this,area);
        if (!screen) return;
        const bitmap=canvas.transferToImageBitmap();
        postMessage({kind:'picture',bitmap},[bitmap]);
    };
}

// canvas: the page's own, or null to send pictures instead.
// folder: the files the player selected, or null to read them from the content server.
// ports: the phase behind each port the game server names, such as {6121:'character',5121:'map'}.
// plugins: the page's plugin choices, such as {'ActorLookup.Verify':1} or {ActorLookup:0}.
async function start({canvas,size,content,folder,windowState,plugins,ports}) {
    enter('capabilities');
    const probe=new OffscreenCanvas(1,1).getContext('webgl2');
    if (!probe) throw new Error('WebGL 2 is not available in this browser');
    probe.getExtension('WEBGL_lose_context')?.loseContext();
    if (!canvas) sendPictures(canvas=new OffscreenCanvas(size.width,size.height));
    enter('mount');
    const [{contentFs,fetchSync,openServer},{Stream},{createText},{createSound,encodeScreenshot},{windowSettings}]=
        await Promise.all(['files','stream','text','media','window-settings'].map(name => import(`/${name}.js`)));
    const files=folder ? await (await import('/folder.js')).openFolder(folder,JSON.parse(new TextDecoder().decode(fetchSync('/replaced.json'))))
        : openServer(content);
    const fonts=await createText([fetchSync('/font')]);
    const decoders=new Map([[949,'euc-kr'],[65001,'utf-8'],[1252,'windows-1252'],[0,'windows-1252']]
        .map(([page,name]) => [page,new TextDecoder(name)]));
    // The client draws and measures the same few texts again on most frames.
    const runs=new Map();
    const sound=createSound(message => post('sound',{message}));
    self.soundEnded=sound.ended;
    const jpeg=(pixels,width,height) => {
        for (let i=0;i<pixels.length;i+=4) { [pixels[i],pixels[i+2]]=[pixels[i+2],pixels[i]]; pixels[i+3]=255; }
        return encodeScreenshot(pixels,width,height,{bottomUp:false});
    };
    client=await Module({
        canvas, sound, gameStream:new Stream(), pluginChoices:plugins,
        preRun:[module => {
            for (const root of ['archive','loose']) {
                module.FS.mkdir('/'+root);
                module.FS.mount(contentFs(module.FS,files.index[root],path => { post('file',{path}); return files.read(root,path); }),{},'/'+root);
            }
        }],
        print:text => post('log',{text}), printErr:text => post('log',{text}),
        onPhase:enter,
        modeNotice:reason => post('notice',{reason}),
        modeMessage:(caption,text) => post('log',{text:`[${decoders.get(949).decode(caption)}] ${decoders.get(949).decode(text)}`}),
        textRun(bytes,page,style) {
            const decoder=decoders.get(page);
            if (!decoder) throw new Error(`Unsupported code page ${page}`);
            const text=decoder.decode(bytes), key=`${style.size} ${style.bold} ${style.italic} ${text}`;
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
        // The server knows the real addresses. The page only says which phase comes next.
        takeGameRoute(address,port,override) {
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
        fadeMode:() => { post('fade'); return new Promise(resolve => setTimeout(resolve,255)); },
        cancelEditorComposition() {}, modifierHeld:key => key===1 ? leftButton : !!self.held?.has(key),
        clipboard:async () => false, saveChat:() => false,
        saveScreenshot:async (path,pixels,width,height) => post('image',{name:decoders.get(949).decode(path).split(/[\\/]/).at(-1),
            blob:await jpeg(pixels,width,height)})
    });
    if (client._web_start_plugins?.()) throw new Error('A plugin failed to start');
    enter('renderer');
    const code=await client.ccall('web_start','number',[],[],{async:true});
    if (code) throw new Error(`Startup step ${code} failed`);
    if (client._web_begin_login()) throw new Error('Login mode refused');
    running=true;
    post('started');
    requestAnimationFrame(frame);
}

// These calls only queue input. They must also run while a frame is suspended, because
// a native message box waits for its answer inside one frame.
function deliver(m) {
    if (m.kind==='mouse') client._web_mouse(m.x,m.y,m.buttons,m.wheel);
    else if (m.kind==='key') client._web_key(m.key,m.scan,m.down,m.repeat,m.alt);
    else if (m.kind==='text') client.ccall('web_text','number',['string'],[m.text]);
    else if (m.kind==='cancel') { client._web_input_cancel(); client._web_mouse_cancel(); }
}

// The native frame may suspend, for example during a fade. Never enter it twice.
async function frame() {
    if (!running || busy) return;
    busy=true;
    try {
        const started=performance.now();
        const result=await client.ccall('web_step_mode','number',['number'],[lost() ? 1 : 0],{async:true});
        ++steps; stepTime+=performance.now()-started;
        post('frame');
        if (result!==1) { running=false; post('stopped',{result}); }
    } catch (error) { fail(error); }
    busy=false;
    if (running) requestAnimationFrame(frame);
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
    if (m.kind==='held') { self.held=new Set(m.keys); return; }
    if (m.kind==='stats') return post('stats',{heap:client.HEAPU8.length,textures,steps,stepTime});
    if (m.kind==='mouse') leftButton=!!(m.buttons&1);
    if (m.kind==='cancel') leftButton=false;
    if (running) deliver(m);
};
