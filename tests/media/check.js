import {createAudio, createSound, connectSound, encodeScreenshot} from './media.js';

function check(ok, label) { if (!ok) throw Error(label); }
const errors = [], gains = [], pans = [], elements = [];
let context, unlock;
let finished = () => {};
const audio = createAudio(({error}) => { if (error) errors.push(error.name); }, {cacheBytes: 30000, ended: channel => finished(channel)});
const send = (op, fields = {}) => audio.command({op, channel: 'probe', ...fields});
// The audio thread applies changes at its own pace, so wait for the result, not a fixed time.
async function eventually(test, label) {
    const deadline = performance.now() + 5000;
    while (!test()) {
        check(performance.now() < deadline, label);
        await new Promise(resolve => setTimeout(resolve, 10));
    }
}
const blob = () => document.querySelector('input').files[0];

export async function locked() {
    check(!await send('unlock') && errors.pop() === 'NotAllowedError', 'pre-gesture unlock');
    const Native = window.AudioContext;
    window.AudioContext = class extends Native {
        constructor() { super(); context = this; }
        createGain() { const gain = super.createGain(); gains.push(gain); return gain; }
        createStereoPanner() { const pan = super.createStereoPanner(); pans.push(pan); return pan; }
        createMediaElementSource(el) { elements.push(el); return super.createMediaElementSource(el); }
        resume() { return Promise.reject(new DOMException('Denied', 'NotAllowedError')); }
    };
    document.querySelector('button').onclick = () => { unlock = send('unlock'); };
}

export async function denied() {
    check(!await unlock && errors.pop() === 'NotAllowedError', 'permission denial');
    delete window.AudioContext.prototype.resume;
}

import {openVideo} from './video.js';

export async function videoPlayback() {
    const file = document.querySelector('input').files[0];
    const playback = openVideo(file,{loop:true});
    const {video,ready,close} = playback;
    try {
        const info = await ready;
        check(info.width===64 && info.height===32 && video.loop,'video dimensions');
        const ctx = new OffscreenCanvas(64,32).getContext('2d');
        const pixel = () => {
            ctx.drawImage(video,0,0);
            return ctx.getImageData(32,16,1,1).data;
        };
        check(pixel()[0]>240 && pixel()[2]<10,'red first frame');
        const seek = new Promise(resolve=>video.onseeked=resolve);
        // Two red and two blue frames of a quarter second each. This is the middle of the first blue one,
        // because a time on the edge between two frames may show either.
        video.currentTime=.625;
        await seek;
        // The browser may report the seek before it shows the new frame.
        await eventually(() => { const now=pixel(); return now[2]>240 && now[0]<10; },'blue frame after seeking');
        video.muted=true;
        await video.play();
        check(!video.paused,'video playing');
    } finally { close(); }
    check(video.paused && !video.getAttribute('src'),'video released');
    const controller = new AbortController();
    const cancelled = openVideo(file,{signal:controller.signal});
    controller.abort();
    check(await cancelled.ready.then(()=>false,e=>e.name==='AbortError'),'video cancel');
    const malformed = openVideo(new Blob(['bad'],{type:'video/webm'}));
    check(await malformed.ready.then(()=>false,e=>e.message==='Video decode failed'),'invalid video');
}

// The worker's sound calls before and after the user enables sound.
async function bridge() {
    let running = false, page;
    const sound = createSound(message => page.receive(message));
    finished = sound.ended;
    page = connectSound({get running() { return running; }, command: message => audio.command(message)}, sound.ended);
    const sample = sound.load(new Uint8Array(await blob().arrayBuffer()));
    const count = elements.length;
    check(!sound.playing(sound.play(sample, 1, 0, false, false)), 'locked effect skipped');
    const cancelled = sound.play(sample, 1, 0, true, true), music = sound.play(sample, 1, 0, true, true);
    sound.stop(cancelled);
    sound.gain(music, 0.5);
    check(sound.playing(music) && !sound.playing(cancelled) && elements.length === count, 'locked music waits');
    running = true;
    await page.enabled();
    check(elements.length === count + 1 && !elements[count].paused && gains.at(-1).gain.value === 0.5, 'waiting music starts');
    sound.pause(music, true);
    check(elements[count].paused && sound.playing(music), 'music pause');
    sound.pause(music, false);
    await eventually(() => !elements[count].paused, 'music continues');
    sound.stop(music);
    check(!sound.playing(music), 'music stop');
    const effect = sound.play(sample, 1, -1, false, false);
    check(sound.playing(effect), 'effect starts');
    await eventually(() => !sound.playing(effect), 'effect end reported');
    sound.release(sample);
    check(!sound.playing(sound.play(sample, 1, 0, false, false)), 'released sample');
}

export async function playback() {
    check(await unlock, 'gesture retry');
    check(!await send('play', {blob: 'https://invalid/'}) && errors.pop() === 'TypeError', 'URL rejected');
    const play = {blob: blob(), loop: true};
    check(await send('play', play), 'decode');
    const bytes = audio.cacheBytes;
    check(bytes > 0 && bytes <= 30000, 'cache size');
    check(await send('play', {...play, channel: 'second', blob: blob().slice()}), 'mix');
    check(audio.cacheBytes === bytes && audio.active === 2, 'cache eviction');
    check(await send('position', {value: -0.5}) && pans[0].pan.value === -0.5, 'pan');
    check(await send('gain', {value: 0.75}), 'gain');
    await eventually(() => gains[1].gain.value === 0.75, 'gain value');
    check(await send('fade', {value: 0.25, seconds: 0.06}), 'fade');
    await eventually(() => gains[1].gain.value === 0.25, 'fade');
    check(audio.active === 2, 'loop');
    check(await send('mute', {value: true}) && gains[0].gain.value === 0, 'mute');
    check(await send('mute', {value: false}) && gains[0].gain.value === 1, 'unmute');
    check(await send('loop', {value: false}), 'stop looping');
    await eventually(() => audio.active === 1, 'natural end');
    check(await send('stop', {channel: 'second'}), 'stop');
    check(await send('play', {...play, music: true}), 'music');
    check(elements[0].src.startsWith('blob:') && !elements[0].paused, 'local stream');
    await bridge();
    check(await send('suspend') && context.state === 'suspended' && elements[0].paused, 'suspend');
}

export async function resume() {
    check(await unlock && !elements[0].paused, 'resume');
    const pending = send('play', {channel: 'next', blob: blob().slice()});
    check(await send('map') && !await pending, 'cancel stale decode');
    check(!audio.active && !audio.cacheBytes && !elements[0].src, 'map disposal');
    check(await send('close') && context.state === 'closed' && !errors.length, 'close');
    const pixels = new Uint8Array(64 * 32 * 4);
    for (let y = 0; y < 32; y++) for (let x = 0; x < 64; x++)
        pixels.set([x < 32 ? 255 : 0, y < 16 ? 255 : 0, 0, 255], (y * 64 + x) * 4);
    for (const bottomUp of [true, false]) {
        const jpeg = await encodeScreenshot(pixels, 64, 32, {bottomUp, quality: 0.95});
        const image = await createImageBitmap(jpeg);
        check(jpeg.type === 'image/jpeg' && image.width === 64 && image.height === 32, 'JPEG dimensions');
        const ctx = new OffscreenCanvas(64, 32).getContext('2d');
        ctx.drawImage(image, 0, 0);
        image.close();
        for (const y of [8, 24]) for (const x of [8, 56]) {
            const [r, g] = ctx.getImageData(x, y, 1, 1).data;
            check((r > 128) === (x < 32) && (g > 128) === ((y < 16) !== bottomUp), 'JPEG orientation');
        }
    }
}
