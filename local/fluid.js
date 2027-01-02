// The glowing fluid inside the buttons: amber in the main one, sapphire in the others. It swirls around the mouse, and the longer the mouse stays,
// the brighter it gets and the more of the runes below the surface can be seen.
// The styles use what it writes to the button: --power (0 to 1), --glow, --tx and --ty (-1 to 1).

const VERTEX=`#version 300 es
in vec2 at; out vec2 uv; void main() { uv=at*.5+.5; gl_Position=vec4(at,0,1); }`;
const FRAGMENT=`#version 300 es
precision highp float;
in vec2 uv; out vec4 color;
uniform float time,power,flash,wide; uniform vec2 mouse; uniform vec3 deep,body,hot; uniform sampler2D runes;
float hash(vec2 p) { p=fract(p*vec2(123.34,456.21)); p+=dot(p,p+45.32); return fract(p.x*p.y); }
float noise(vec2 p) {
    vec2 i=floor(p), f=fract(p); f=f*f*(3.-2.*f);
    return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x),f.y);
}
float cloud(vec2 p) { float v=0., a=.5; for (int i=0;i<4;++i) { v+=a*noise(p); p=mat2(1.6,1.2,-1.2,1.6)*p+3.7; a*=.5; } return v; }
void main() {
    vec2 p=vec2(uv.x*wide,uv.y), away=p-mouse;
    float near=exp(-dot(away,away)*1.4), turn=near*power*2.6, s=sin(turn), c=cos(turn);
    vec2 q=mouse+mat2(c,s,-s,c)*away;
    // Noise moved by noise: the folds look like a thick liquid.
    vec2 fold=vec2(cloud(q*1.5+vec2(time*.16,-time*.1)),cloud(q*1.5+vec2(5.2-time*.13,1.3+time*.12)));
    float n=cloud(q*1.7+fold*2.6+vec2(-time*.22,time*.06));
    float thread=pow(1.-abs(2.*n-.98),9.), veil=pow(1.-abs(2.*fold.x-1.),6.);
    // Mostly one clear color, brighter towards the bottom like light caught in a stone; the folds only hint at depth.
    vec3 lit=mix(deep,body,.34+.5*smoothstep(.2,.75,n)+.3*pow(1.-uv.y,2.));
    // Behind the words the light stays lower, so they can be read.
    float words=exp(-pow((uv.x-.5)*3.2,4.))*exp(-pow((uv.y-.5)*2.6,4.));
    float calm=1.-.62*words;
    lit+=hot*(thread*(.13+.6*power)+veil*.07)*calm;
    lit+=hot*near*power*.45*calm;
    // Runes come up from the deep, first around the mouse.
    float rune=texture(runes,vec2(uv.x,1.-uv.y)+(fold-.5)*vec2(.018,.16)).a;
    lit+=(hot*.8+.25)*rune*smoothstep(.15,1.,power)*(.3+1.1*near)*(.75+.25*sin(time*3.+uv.x*14.))*(1.-.75*words);
    // Small lights that rise.
    vec2 grid=vec2(p.x*5.,p.y*5.-time*(.45+.3*hash(vec2(floor(p.x*5.),7.)))), cell=floor(grid);
    float h=hash(cell), dot_=length(fract(grid)-.25-.5*vec2(h,fract(h*7.)));
    lit+=(hot+.3)*step(.62,h)*smoothstep(.13,0.,dot_)*(.35+.65*sin(time*2.+h*40.))*(.5+power)*calm;
    // Polished glass in the frame's shape: the frame's shadow, mostly from above, a thin bright edge and a soft reflection.
    vec2 side=min(uv,1.-uv)*vec2(234.,38.);
    float edge=min(min(side.x,side.y),(side.x*12.+side.y*14.-168.)/18.44);
    lit*=.3+.7*smoothstep(-.5,mix(3.5,7.,uv.y),edge);
    lit+=(hot*.6+.4)*smoothstep(1.,2.2,edge)*smoothstep(3.6,2.2,edge)*mix(.5,.12,uv.y);
    float arc=uv.y-.56-.1*pow(abs(uv.x-.5)*2.,2.);
    lit+=vec3(1.,.98,.94)*smoothstep(0.,.05,arc)*(.07+.4*max(arc,0.))*smoothstep(2.,4.5,edge);
    color=vec4(lit*(1.+.18*power)+flash*(hot*.7+.3),1);
}`;
// "Ragnarok" in Younger Futhark. Drawn, because few fonts have runes.
const RUNES=['M0 1V0L.5 .25L0 .5L.5 1','M.25 0V1M.05 .6L.45 .4','M0 1V0M0 .6L.5 .15','M.25 0V1M.05 .4L.45 .6','M.25 0V1M.05 .6L.45 .4','M0 1V0L.5 .25L0 .5L.5 1','M0 1V0L.5 .3V1','M0 1V0M0 .6L.5 .15'];

function runes() {
    const picture=new OffscreenCanvas(1024,160), pen=picture.getContext('2d');
    pen.lineWidth=.09; pen.lineCap=pen.lineJoin='round'; pen.shadowColor='#fff'; pen.shadowBlur=14; pen.strokeStyle='#fff';
    RUNES.forEach((shape,i) => { pen.setTransform(84,0,0,84,62+i*122,38); pen.stroke(new Path2D(shape)); });
    return picture;
}

const AMBER={deep:[.5,.17,.01],body:[.93,.48,.05],hot:[1,.74,.26]}, SAPPHIRE={deep:[.02,.11,.42],body:[.1,.42,.9],hot:[.45,.8,1]};

function painter(canvas,colors) {
    const gl=canvas.getContext('webgl2',{alpha:false,antialias:false,depth:false});
    if (!gl) return null;
    const program=gl.createProgram();
    for (const [kind,source] of [[gl.VERTEX_SHADER,VERTEX],[gl.FRAGMENT_SHADER,FRAGMENT]]) {
        const shader=gl.createShader(kind); gl.shaderSource(shader,source); gl.compileShader(shader); gl.attachShader(program,shader);
    }
    gl.bindAttribLocation(program,0,'at'); gl.linkProgram(program);
    if (!gl.getProgramParameter(program,gl.LINK_STATUS)) return null;
    gl.useProgram(program);
    gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0,2,gl.FLOAT,false,0,0);
    gl.bindTexture(gl.TEXTURE_2D,gl.createTexture()); gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,runes());
    for (const side of [gl.TEXTURE_MIN_FILTER,gl.TEXTURE_MAG_FILTER]) gl.texParameteri(gl.TEXTURE_2D,side,gl.LINEAR);
    for (const side of [gl.TEXTURE_WRAP_S,gl.TEXTURE_WRAP_T]) gl.texParameteri(gl.TEXTURE_2D,side,gl.CLAMP_TO_EDGE);
    const at=Object.fromEntries(['time','power','flash','wide','mouse','deep','body','hot'].map(name => [name,gl.getUniformLocation(program,name)]));
    for (const name in colors) gl.uniform3fv(at[name],colors[name]);
    return ({time,power,flash,x,y}) => {
        const scale=Math.min(devicePixelRatio,2), width=Math.round(canvas.clientWidth*scale), height=Math.round(canvas.clientHeight*scale);
        if (!width || !height) return;
        if (canvas.width!==width || canvas.height!==height) { canvas.width=width; canvas.height=height; gl.viewport(0,0,width,height); }
        const wide=width/height;
        gl.uniform1f(at.time,time); gl.uniform1f(at.power,power); gl.uniform1f(at.flash,flash); gl.uniform1f(at.wide,wide); gl.uniform2f(at.mouse,x*wide,y);
        gl.drawArrays(gl.TRIANGLES,0,3);
    };
}

// Fills one button. gather(button) is called while power gathers, to draw in a small light.
export function pour(button,gather) {
    const canvas=document.createElement('canvas');
    canvas.className='fluid'; canvas.setAttribute('aria-hidden','true');
    const now={time:Math.random()*50,power:0,flash:0,x:.5,y:.5}, goal={x:.5,y:.5};
    let paint, frame=0, last=0, next=0;
    button.addEventListener('pointermove',event => {
        const box=button.getBoundingClientRect();
        goal.x=(event.clientX-box.x)/box.width; goal.y=1-(event.clientY-box.y)/box.height;
    });
    button.addEventListener('click',() => { now.flash=1; });
    const write=() => {
        const set=(name,value) => button.style.setProperty(name,value.toFixed(3));
        set('--power',now.power); set('--glow',Math.min(1,.3+.12*Math.sin(now.time*2.2)+.7*now.power+now.flash));
        set('--tx',(now.x*2-1)*now.power); set('--ty',(now.y*2-1)*now.power);
    };
    const step=stamp => {
        const passed=Math.min(.05,(stamp-last)/1000); last=stamp;
        const awake=button.matches(':hover,:focus-visible');
        // Power comes quickly at first and then keeps rising; it leaves slowly.
        now.power+=((awake ? 1 : 0)-now.power)*(1-Math.exp(-passed*(awake ? 2.6 : 2)));
        now.flash*=Math.exp(-passed*5);
        if (!button.matches(':hover')) goal.x=goal.y=.5;
        const follow=1-Math.exp(-passed*9); now.x+=(goal.x-now.x)*follow; now.y+=(goal.y-now.y)*follow;
        now.time+=passed*(1+1.6*now.power);
        if (awake && stamp>next) { next=stamp+190-120*now.power; gather(button); }
        write(); paint(now);
        frame=requestAnimationFrame(step);
    };
    const run=() => { cancelAnimationFrame(frame); last=performance.now(); frame=requestAnimationFrame(step); };
    // Hidden buttons, for example during the game, cost nothing.
    new IntersectionObserver(([entry]) => {
        if (!entry.isIntersecting) return cancelAnimationFrame(frame);
        if (paint===undefined) {
            const rays=document.createElement('i'); rays.className='rays';
            button.prepend(rays,canvas);
            paint=painter(canvas,button.classList.contains('main') ? AMBER : SAPPHIRE);
            if (!paint) { rays.remove(); canvas.remove(); }
        }
        if (paint) run();
    }).observe(button);
}
