import {openContent} from './store.js';

const path = 'data/texture/abc.bmp';
const text = data => new TextDecoder().decode(data);
const loose = (name = path, value = 'abc') => ({path:name, file:new File([value], 'picked')});
function assert(value, reason) { if (!value) throw Error(reason); }
async function fails(code, operation) {
    try { await operation(); }
    catch (error) {
        if (error.code === code || error.name === code) return;
        throw Error(`expected ${code}, got ${error.stack}`);
    }
    throw Error(`expected failure ${code}`);
}
async function compress(parts) {
    const stream = new Blob(parts).stream().pipeThrough(new CompressionStream('deflate'));
    return new Uint8Array(await new Response(stream).arrayBuffer());
}
async function grf({name=path, value='xyz', flags=1, version=512, offset=0, size=value.length,
                    tableSize, truncate=false, count=1, damage=false, stored, duplicate=false} = {}) {
    const data = await compress([value]);
    const record = new Uint8Array(17), fields = new DataView(record.buffer);
    fields.setUint32(0, stored ?? data.length, true);
    fields.setUint32(4, data.length, true);
    fields.setUint32(8, size, true);
    fields.setUint8(12, flags);
    fields.setUint32(13, offset, true);
    const row = new Blob([name, '\0', record]);
    const table = new Blob(duplicate ? [row, row] : [row]);
    const compressed = await compress([table]);
    if (damage) data[3] ^= 0x80;
    const file = new Blob(['Master of Magic\0', new Uint8Array(14),
        new Uint32Array([data.length, 0, count + 7, version]), data,
        new Uint32Array([compressed.length, tableSize ?? table.size]), compressed]);
    return loose('pack.grf', truncate ? file.slice(0, -1) : file);
}

async function run(file) {
    const mounted = await openContent([{path:'selected.grf', file}]);
    assert(text(await mounted.read('DATA\\Texture\\한.BMP')) === 'abc', 'large file CP949 read');
    await mounted.close();
    const first = await grf(), last = {...await grf({value:'new'}), path:'patch.grf'};
    const overlay = await openContent([first, last, loose()]);
    assert(text(await overlay.read(path)) === 'new', 'last archive before loose');
    await overlay.close();
    for (const bad of ['../item.bmp','c:/file.bmp','/data/a.bmp','data\\..\\a.bmp','data//a.bmp',
                       'data/a.bmp.', 'data/e\u0301.bmp','data/\0.bmp','data/./a.bmp','\\\\host\\a.bmp']) {
        await fails('INVALID_PATH', () => openContent([loose(bad)]));
    }
    await fails('AMBIGUOUS_PATH', () => openContent([loose(), loose('DATA\\TEXTURE\\ABC.bmp')]));
    await fails('UNSUPPORTED_FORMAT', () => openContent([loose('other.zip')]));
    for (const [code, options] of [
        ['UNSUPPORTED_FLAGS',{flags:3}], ['UNSUPPORTED_ARCHIVE',{version:0x300}],
        ['INVALID_PATH',{name:'data/../bad'}], ['INVALID_ENCODING',{name:new Uint8Array([0xff])}],
        ['AMBIGUOUS_PATH',{duplicate:true,count:2}], ['CORRUPT',{offset:0xffffffff}],
        ['CORRUPT',{truncate:true}], ['CORRUPT',{count:2}], ['CORRUPT',{tableSize:1}],
        ['TABLE_LIMIT',{tableSize:0xffffffff}], ['ASSET_LIMIT',{stored:0xffffffff}],
        ['ASSET_LIMIT',{size:0xffffffff}]]) {
        const source = await grf(options);
        await fails(code, () => openContent([source]));
    }
    for (const opts of [{damage:true},{size:5},{value:'a'.repeat(100000), size:2}]) {
        const source = await openContent([await grf(opts)]);
        await fails('CORRUPT', () => source.read(path));
        await fails('NOT_RESIDENT', () => source.withReady(path, text));
        await source.close();
    }
    const events = [], other = 'data/other.act';
    const choices = [loose(), loose(other,'def')];
    const root = await navigator.storage.getDirectory();
    const store = await openContent(choices, {memoryBytes:3, onProgress:e => events.push(e)});
    assert(store.names().includes(path) && events.some(e => e.done === 2), 'index');
    await fails('MISSING', () => store.read('data/absent.bmp'));
    const one = store.read(path), two = store.read(path);
    await fails('PENDING', () => store.withReady(path, text));
    const cold = await one;
    assert(text(cold) === 'abc', 'cold local');
    structuredClone(cold, {transfer:[cold.buffer]});
    assert(text(await two) === 'abc' && store.withReady(path, text) === 'abc', 'independent views');
    await fails('Error', () => store.withReady(path, () => { throw Error('decoder failed'); }));
    assert(text(await store.read(other)) === 'def', 'evict');
    await fails('NOT_RESIDENT', () => store.withReady(path, text));
    const proto = FileSystemSyncAccessHandle.prototype;
    const {read, write} = proto;
    let hits = 0;
    proto.read = function(...args) { ++hits; return read.apply(this, args); };
    assert(text(await store.read(path)) === 'abc' && hits === 1, 'OPFS warm');
    assert(text(await store.read(path)) === 'abc' && hits === 1, 'memory warm');
    proto.read = () => 0;
    assert(text(await store.read(other)) === 'def' && events.at(-1).reason === 'CACHE_LOST', 'loss recovery');
    proto.read = read;
    await store.close();
    await fails('AbortError', () => store.read(path));
    proto.write = function(data, options) {
        write.call(this, data.subarray(0,1), options);
        throw new DOMException('quota', 'QuotaExceededError');
    };
    const quota = await openContent(choices, {memoryBytes:0, onProgress:e => events.push(e)});
    assert(text(await quota.read(path)) === 'abc' && events.at(-1).reason === 'QuotaExceededError', 'quota fallback');
    proto.write = write;
    assert(text(await quota.read(path)) === 'abc', 'no partial cache');
    await quota.close();
    const stop = new AbortController();
    await fails('AbortError', () => openContent(choices, {signal:stop.signal, onProgress:() => stop.abort()}));
    const active = new AbortController();
    const cancelled = await openContent([first], {signal:active.signal});
    const pending = cancelled.read(path);
    active.abort();
    await fails('AbortError', () => pending);
    await cancelled.close();
    const restored = await openContent([await grf({value:'z'.repeat(4 * 1024 * 1024)})]);
    const slice = File.prototype.slice;
    let heartbeat = false;
    // Gate the real File read on a worker task, independent of OS I/O timing.
    File.prototype.slice = function(...args) {
        const part = slice.apply(this, args);
        part.arrayBuffer = async function() {
            await new Promise(resolve => setTimeout(resolve, 0));
            heartbeat = true;
            return Blob.prototype.arrayBuffer.call(this);
        };
        return part;
    };
    const result = await restored.read(path);
    File.prototype.slice = slice;
    assert(heartbeat && result.length === 4194304 && result.at(-1) === 122, 'worker responsive during load');
    await restored.close();
    for await (const name of root.keys()) assert(!name.startsWith('local-'), 'scratch leaked');
    return 'content: ok';
}
self.onmessage = ({data}) => run(data).then(result => postMessage(result), error => postMessage({error:error.stack}));
