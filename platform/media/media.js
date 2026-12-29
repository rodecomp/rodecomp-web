function range(value, min, max) {
    if (!Number.isFinite(value) || value < min || value > max) throw RangeError('Invalid media parameter');
    return value;
}

// Only the host supplies authorized Blobs. Worker commands address channels, never URLs.
// ended reports each channel that finished or failed by itself.
export function createAudio(report, {cacheBytes = 16 * 1024 * 1024, ended = () => {}} = {}) {
    if (typeof report !== 'function') throw TypeError('Audio status callback required');
    range(cacheBytes, 0, Number.MAX_SAFE_INTEGER);
    const channels = new Map(), cache = new Map(), decoding = new Map();
    let context, output, bytes = 0, closed = false, epoch = 0;
    const status = (error = null) => report({state: closed ? 'closed' : context?.state ?? 'locked', error});

    function samples(blob) {
        const hit = cache.get(blob);
        if (hit) {
            cache.delete(blob);
            cache.set(blob, hit);
            return hit.buffer;
        }
        if (decoding.has(blob)) return decoding.get(blob);
        const generation = epoch;
        const pending = blob.arrayBuffer().then(data => context.decodeAudioData(data)).then(buffer => {
            const size = buffer.length * buffer.numberOfChannels * 4;
            if (generation === epoch && size <= cacheBytes) {
                while (bytes + size > cacheBytes) {
                    const oldest = cache.keys().next().value;
                    bytes -= cache.get(oldest).size;
                    cache.delete(oldest);
                }
                cache.set(blob, {buffer, size});
                bytes += size;
            }
            return buffer;
        }).finally(() => {
            if (generation === epoch) decoding.delete(blob);
        });
        decoding.set(blob, pending);
        return pending;
    }

    function stop(channel) {
        const voice = channels.get(channel);
        if (!voice) return;
        channels.delete(channel);
        if (voice.element) {
            voice.element.onended = voice.element.onerror = null;
            voice.element.pause();
            voice.element.removeAttribute('src');
            voice.element.load();
            URL.revokeObjectURL(voice.url);
        } else if (voice.started) {
            voice.source.onended = null;
            voice.source.stop();
        }
        voice.source?.disconnect();
        voice.volume.disconnect();
        voice.pan.disconnect();
    }

    function clearMap() {
        ++epoch;
        for (const channel of channels.keys()) stop(channel);
        cache.clear();
        decoding.clear();
        bytes = 0;
    }

    async function play(channel, {blob, music = false, gain = 1, position = 0, loop = false}) {
        if (!(blob instanceof Blob) || !blob.size) throw TypeError('Local audio Blob required');
        range(gain, 0, 1);
        range(position, -1, 1);
        stop(channel);
        const voice = {volume: context.createGain(), pan: context.createStereoPanner()};
        channels.set(channel, voice);
        const current = () => channels.get(channel) === voice;
        const end = () => { if (current()) { stop(channel); ended(channel); } };
        try {
            voice.volume.gain.value = gain;
            voice.pan.pan.value = position;
            voice.volume.connect(voice.pan).connect(output);
            if (music) {
                const element = voice.element = new Audio();
                element.onended = end;
                element.onerror = () => {
                    if (!current()) return;
                    const error = Error(element.error?.message || 'Music playback failed');
                    end();
                    status(error);
                };
                element.loop = loop;
                element.src = voice.url = URL.createObjectURL(blob);
                voice.source = context.createMediaElementSource(element);
                voice.source.connect(voice.volume);
                await element.play();
            } else {
                const buffer = await samples(blob);
                if (!current()) return false;
                const source = voice.source = context.createBufferSource();
                source.buffer = buffer;
                source.loop = voice.loop ?? loop;
                source.onended = end;
                source.connect(voice.volume);
                source.start();
                voice.started = true;
            }
            return current();
        } catch (error) {
            if (!current()) return false;
            end();
            throw error;
        }
    }

    // Call unlock directly in a click handler, including on retry after denial.
    async function command(message) {
        try {
            const {op, channel, value} = message;
            if (closed) throw Error('Audio closed');
            if (op === 'close' || op === 'map') {
                clearMap();
                if (op === 'close') {
                    closed = true;
                    if (context) {
                        context.onstatechange = null;
                        await context.close();
                    }
                    status();
                }
                return true;
            }
            if (op === 'unlock') {
                if (!navigator.userActivation.isActive) throw new DOMException('Enable sound with a click', 'NotAllowedError');
                if (!context) {
                    context = new AudioContext();
                    output = context.createGain();
                    output.connect(context.destination);
                    context.onstatechange = () => status();
                }
                await context.resume();
                for (const [id, voice] of channels) {
                    if (!voice.element?.paused || voice.held) continue;
                    try { await voice.element.play(); }
                    catch (error) { if (channels.get(id) === voice) throw error; }
                }
                status();
                return context.state === 'running';
            }
            if (!context) throw Error('Enable sound first');
            if (op === 'suspend') {
                for (const voice of channels.values()) voice.element?.pause();
                await context.suspend();
                status();
                return true;
            }
            if (op === 'fadeAll') {
                const now=context.currentTime;
                for (const voice of channels.values()) {
                    const gain=voice.volume?.gain;
                    if (!gain) continue;
                    gain.cancelScheduledValues(now);
                    gain.setValueAtTime(gain.value,now);
                    gain.linearRampToValueAtTime(0,now+0.255);
                }
                return true;
            }
            if (op === 'mute') {
                output.gain.value = value ? 0 : 1;
                return true;
            }
            if (typeof channel !== 'string' || !channel) throw TypeError('Audio channel required');
            if (op === 'play') {
                if (context.state !== 'running') throw Error('Resume sound first');
                return await play(channel, message);
            }
            const voice = channels.get(channel);
            if (!voice) return false;
            switch (op) {
            case 'stop': stop(channel); break;
            case 'loop':
                voice.loop = Boolean(value);
                if (voice.source) (voice.element ?? voice.source).loop = voice.loop;
                break;
            case 'pause':
                voice.held = Boolean(value);
                if (voice.held) voice.element?.pause();
                else await voice.element?.play();
                break;
            case 'position': voice.pan.pan.value = range(value, -1, 1); break;
            case 'fade':
            case 'gain': {
                const param = voice.volume.gain, now = context.currentTime;
                const duration = op === 'fade' ? range(message.seconds, 0, 3600) : 0;
                range(value, 0, 1);
                param.cancelAndHoldAtTime(now);
                if (duration) param.linearRampToValueAtTime(value, now + duration);
                else param.setValueAtTime(value, now);
                break;
            }
            default: throw Error('Unknown audio command');
            }
            return true;
        } catch (error) {
            status(error);
            return false;
        }
    }
    return {command, get running() { return context?.state === 'running'; }, get cacheBytes() { return bytes; }, get active() { return channels.size; }};
}

// Worker side of the client's sound calls. Each started voice has its own number,
// so a late message about an old voice never affects a new one.
export function createSound(post) {
    let serial = 0;
    const voices = new Set();
    return {
        load(bytes) { post({op: 'load', sample: ++serial, blob: new Blob([bytes])}); return serial; },
        release(sample) { post({op: 'release', sample}); },
        play(sample, gain, position, music, loop) {
            voices.add(++serial);
            post({op: 'play', channel: String(serial), sample, gain, position, music, loop});
            return serial;
        },
        playing: voice => voices.has(voice),
        stop(voice) { if (voices.delete(voice)) post({op: 'stop', channel: String(voice)}); },
        gain(voice, value) { if (voices.has(voice)) post({op: 'gain', channel: String(voice), value}); },
        pause(voice, value) { if (voices.has(voice)) post({op: 'pause', channel: String(voice), value}); },
        ended(channel) { voices.delete(Number(channel)); }
    };
}

// Page side. Effects are skipped until the user enables sound; music starts then.
export function connectSound(audio, ended) {
    const samples = new Map(), waiting = new Map();
    function start(message) {
        const blob = samples.get(message.sample);
        if (!audio.running && message.music) return void waiting.set(message.channel, {...message, blob});
        if (!audio.running || !blob) return ended(message.channel);
        audio.command({...message, blob}).then(played => { if (!played) ended(message.channel); });
    }
    return {
        receive(message) {
            const {op, channel, sample, value} = message;
            const held = waiting.get(channel);
            if (op === 'load') samples.set(sample, message.blob);
            else if (op === 'release') samples.delete(sample);
            else if (op === 'play') start(message);
            else if (!held) audio.command(message);
            else if (op === 'stop') waiting.delete(channel);
            else held[op === 'pause' ? 'held' : 'gain'] = value;
        },
        async enabled() {
            for (const [channel, {held, ...message}] of waiting) {
                waiting.delete(channel);
                const played = await audio.command(message);
                if (!played) ended(channel);
                else if (held) await audio.command({op: 'pause', channel, value: true});
            }
        }
    };
}

// Input is tightly packed RGBA8. WebGL readPixels starts at the lower left.
export async function encodeScreenshot(rgba, width, height, {bottomUp = true, quality = 0.92} = {}) {
    range(quality, 0, 1);
    if (!(rgba instanceof Uint8Array || rgba instanceof Uint8ClampedArray) ||
        !Number.isSafeInteger(width) || !Number.isSafeInteger(height) || width <= 0 || height <= 0 ||
        rgba.byteLength !== width * height * 4) throw RangeError('Invalid screenshot dimensions');
    const canvas = new OffscreenCanvas(width, height);
    const ctx = canvas.getContext('2d');
    const pixels = new Uint8ClampedArray(rgba.buffer, rgba.byteOffset, rgba.byteLength);
    if (bottomUp) {
        const image = ctx.createImageData(width, height), stride = width * 4;
        for (let y = 0; y < height; ++y)
            image.data.set(pixels.subarray(y * stride, (y + 1) * stride), (height - y - 1) * stride);
        ctx.putImageData(image, 0, 0);
    } else ctx.putImageData(new ImageData(pixels, width, height), 0, 0);
    const blob = await canvas.convertToBlob({type: 'image/jpeg', quality});
    if (blob.type !== 'image/jpeg') throw Error('JPEG encoder unavailable');
    return blob;
}
