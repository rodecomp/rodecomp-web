// Local picker only. Loose data files and unencrypted Master of Magic GRF 2.0
// (46-byte header, zlib table, NUL-terminated CP949 names + 17-byte records).
const MiB = 1024 * 1024;
const maxAsset = 32 * MiB, maxTable = 8 * MiB, maxEntries = 65536;
const yieldTask = () => new Promise(resolve => setTimeout(resolve, 0));

function requireValue(condition, code = 'CORRUPT') {
    if (!condition) throw Object.assign(new Error(`Local content: ${code}`), {code});
}

function identity(path) {
    requireValue(typeof path === 'string' && path.length <= 512 && path === path.normalize('NFC') &&
        !/[\p{Cc}\p{Cf}\p{Cs}\uFFFD:*?"<>|]/u.test(path), 'INVALID_PATH');
    const name = path.replaceAll('\\', '/');
    for (const part of name.split('/')) {
        requireValue(part && !/[. ]$/.test(part) && !part.startsWith(' '), 'INVALID_PATH');
    }
    return {name, key: name.replace(/[A-Z]/g, c => c.toLowerCase())};
}

function range(file, offset, length) {
    requireValue(Number.isSafeInteger(file.size) && offset >= 0n &&
        offset + BigInt(length) <= BigInt(file.size));
}

async function bytes(file, offset, length, check) {
    range(file, offset, length);
    check();
    const result = new Uint8Array(await file.slice(Number(offset), Number(offset) + length).arrayBuffer());
    check();
    requireValue(result.length === length);
    return result;
}

// Feed small chunks: a single native inflate transform can enqueue its entire
// output before applying backpressure. Never collect an unchecked Response.
async function inflate(source, size, check) {
    requireValue(typeof DecompressionStream === 'function', 'UNSUPPORTED_COMPRESSION');
    let input = 0, output = 0;
    const stream = new ReadableStream({pull(controller) {
        if (input === source.length) return controller.close();
        const end = Math.min(input + 1024, source.length);
        controller.enqueue(source.subarray(input, end));
        input = end;
    }});
    const reader = stream.pipeThrough(new DecompressionStream('deflate')).getReader();
    const decoded = new Uint8Array(size);
    let deadline = performance.now() + 8;
    try {
        while (true) {
            check();
            const {done, value} = await reader.read();
            if (done) break;
            requireValue(value.length <= size - output);
            decoded.set(value, output);
            output += value.length;
            if (performance.now() >= deadline) {
                await yieldTask();
                deadline = performance.now() + 8;
            }
        }
        requireValue(output === size);
        return decoded;
    } catch (error) {
        await reader.cancel().catch(() => {}); // an errored stream rejects cancellation too
        check();
        if (error instanceof TypeError) requireValue(false);
        throw error;
    }
}

async function archive(file, register, check) {
    const header = await bytes(file, 0n, 46, check);
    const view = new DataView(header.buffer);
    requireValue(new TextDecoder().decode(header.subarray(0, 16)) === 'Master of Magic\0' &&
        view.getUint32(42, true) === 0x200, 'UNSUPPORTED_ARCHIVE');
    const count = view.getUint32(38, true) - view.getUint32(34, true) - 7;
    requireValue(count > 0 && count <= maxEntries, 'INVALID_COUNT');
    const at = 46n + BigInt(view.getUint32(30, true));
    const lengths = new DataView((await bytes(file, at, 8, check)).buffer);
    const packed = lengths.getUint32(0, true), size = lengths.getUint32(4, true);
    requireValue(packed && size && packed <= maxTable && size <= maxTable, 'TABLE_LIMIT');
    const table = await inflate(await bytes(file, at + 8n, packed, check), size, check);
    const records = new DataView(table.buffer);
    const decoder = new TextDecoder('euc-kr', {fatal:true}); // WHATWG Windows-949
    const seen = new Set(), spans = [];
    let cursor = 0;
    for (let i = 0; i < count; ++i) {
        if (i && i % 1024 === 0) { await yieldTask(); check(); }
        const end = table.indexOf(0, cursor);
        requireValue(end > cursor && end - cursor < 260 && end + 18 <= size);
        let path;
        try { path = decoder.decode(table.subarray(cursor, end)); }
        catch { requireValue(false, 'INVALID_ENCODING'); }
        const id = identity(path);
        requireValue(id.key.startsWith('data/'), 'UNSUPPORTED_ROOT');
        requireValue(!seen.has(id.key), 'AMBIGUOUS_PATH');
        seen.add(id.key);
        const stored = records.getUint32(end + 1, true), aligned = records.getUint32(end + 5, true);
        const decoded = records.getUint32(end + 9, true);
        requireValue(table[end + 13] === 1, 'UNSUPPORTED_FLAGS');
        const offset = 46n + BigInt(records.getUint32(end + 14, true));
        requireValue(stored > 0 && stored <= aligned && aligned <= maxAsset && decoded <= maxAsset, 'ASSET_LIMIT');
        range(file, offset, aligned);
        requireValue(offset + BigInt(aligned) <= at);
        spans.push([offset, offset + BigInt(aligned)]);
        register({...id, file, offset, stored, decoded, compression:'deflate'});
        cursor = end + 18;
    }
    requireValue(cursor === size);
    spans.sort((a,b) => Number(a[0] - b[0]));
    for (let i = 1; i < spans.length; ++i) requireValue(spans[i-1][1] <= spans[i][0]);
}

// Private scratch per mount, not a persistent authority. Only publish a range
// after a complete flush. Losing the file simply reverts to the selected File.
async function scratch(report) {
    if (!navigator.storage?.getDirectory || !globalThis.FileSystemFileHandle?.prototype.createSyncAccessHandle) {
        report({stage:'cache', reason:'OPFS_UNAVAILABLE'});
        return null;
    }
    const name = `local-${crypto.randomUUID()}`;
    let root, handle, tail = 0;
    const ranges = new Map();
    async function close() {
        ranges.clear();
        handle?.close();
        if (root) await root.removeEntry(name).catch(error => {
            if (error.name !== 'NotFoundError') report({stage:'cache', reason:error.name});
        });
    }
    try {
        root = await navigator.storage.getDirectory();
        const file = await root.getFileHandle(name, {create:true});
        handle = await file.createSyncAccessHandle();
    } catch (error) {
        await close();
        report({stage:'cache', reason:error.name});
        return null;
    }
    return {
        close,
        get(entry) {
            if (!ranges.has(entry)) return null;
            const result = new Uint8Array(entry.decoded);
            requireValue(handle.read(result, {at:ranges.get(entry)}) === result.length, 'CACHE_LOST');
            return result;
        },
        put(entry, data) {
            if (tail + data.length > 64 * MiB) {
                ranges.clear();
                handle.truncate(0);
                tail = 0;
            }
            requireValue(handle.write(data, {at:tail}) === data.length, 'CACHE_SHORT_WRITE');
            handle.flush();
            ranges.set(entry, tail);
            tail += data.length;
        }
    };
}

export async function openContent(files, {signal, onProgress = () => {}, memoryBytes = maxAsset} = {}) {
    const index = new Map(), selected = new Set(), cache = new Map(), pending = new Map();
    let closed = false, disk, cleanup, used = 0, entries = 0;
    function check() {
        signal?.throwIfAborted();
        if (closed) throw new DOMException('Content closed', 'AbortError');
    }
    function report(event) { if (!closed && !signal?.aborted) onProgress(event); }
    function register(entry) {
        requireValue(++entries <= maxEntries, 'INDEX_LIMIT');
        // PakRegistry pushes each newly registered archive to the front.
        if (entry.compression || !index.has(entry.key)) index.set(entry.key, entry);
    }
    check();
    requireValue(Array.isArray(files) && files.length && files.length <= maxEntries, 'INVALID_SELECTION');
    requireValue(Number.isSafeInteger(memoryBytes) && memoryBytes >= 0 && memoryBytes <= 64 * MiB, 'CACHE_LIMIT');
    let done = 0, totalBytes = 0n;
    for (const {path, file} of files) {
        check();
        requireValue(file instanceof File && Number.isSafeInteger(file.size), 'INVALID_FILE');
        const id = identity(path);
        requireValue(!selected.has(id.key), 'AMBIGUOUS_PATH');
        selected.add(id.key);
        if (id.key.endsWith('.grf')) await archive(file, register, check);
        else {
            requireValue(id.key === 'manifest.json' || /^data\/.+\.(bmp|spr|act|gat|gnd|rsw|rsm|ttf|wav)$/.test(id.key), 'UNSUPPORTED_FORMAT');
            requireValue(file.size <= maxAsset, 'ASSET_LIMIT');
            register({...id, file, offset:0n, stored:file.size, decoded:file.size, compression:null});
        }
        totalBytes += BigInt(file.size);
        if (++done % 256 === 0 || done === files.length || id.key.endsWith('.grf')) {
            report({stage:'index', done, total:files.length, bytes:totalBytes.toString(), entries});
            await yieldTask();
        }
    }
    check();
    selected.clear();
    disk = await scratch(report);
    function close() {
        if (!closed) {
            closed = true;
            signal?.removeEventListener('abort', close);
            index.clear(); cache.clear(); pending.clear();
            if (disk) cleanup = disk.close();
            disk = null;
        }
        return cleanup;
    }
    if (signal?.aborted) { await close(); check(); }
    signal?.addEventListener('abort', close, {once:true});

    function storage(operation) {
        if (!disk) return null;
        try { return operation(disk); }
        catch (error) {
            cleanup = disk.close();
            disk = null;
            report({stage:'cache', reason:error instanceof DOMException ? error.name : error.code});
            check();
            return null;
        }
    }
    const stats = {hits:0, misses:0};
    async function load(entry) {
        const saved = storage(d => d.get(entry));
        if (saved) {++stats.hits; return saved;}
        ++stats.misses;
        const raw = await bytes(entry.file, entry.offset, entry.stored, check);
        const result = entry.compression ? await inflate(raw, entry.decoded, check) : raw;
        check();
        if (result.length) storage(d => d.put(entry, result));
        return result;
    }
    function retain(entry, data) {
        if (!data.length || data.length > memoryBytes) return;
        for (const [key, item] of cache) {
            if (used + data.length <= memoryBytes) break;
            if (!item.refs) { used -= item.data.length; cache.delete(key); }
        }
        if (used + data.length <= memoryBytes) {
            cache.set(entry, {data, refs:0});
            used += data.length;
        }
    }
    // Synchronous ready-only borrow. Callback must neither retain nor mutate
    // the view. A pending read and an absent resource are distinct failures.
    function withReady(path, consume) {
        check();
        const entry = index.get(identity(path).key);
        requireValue(entry, 'MISSING');
        const item = cache.get(entry);
        requireValue(item, pending.has(entry) ? 'PENDING' : 'NOT_RESIDENT');
        cache.delete(entry); cache.set(entry, item);
        ++item.refs;
        try { return consume(item.data); }
        finally { --item.refs; }
    }
    async function read(path) {
        check();
        const entry = index.get(identity(path).key);
        requireValue(entry, 'MISSING');
        if (cache.has(entry)) {++stats.hits; return withReady(path, data => data.slice());}
        let request = pending.get(entry);
        if (!request) {
            requireValue(pending.size < 4, 'BUSY');
            request = load(entry).then(data => {
                check();
                retain(entry, data);
                return data;
            }).finally(() => pending.delete(entry));
            pending.set(entry, request);
        }
        const result = await request;
        check();
        return result.slice(); // owned, transferable; never detach a shared view
    }
    return {read, withReady, close, stats, names() { check(); return Array.from(index.values(), entry => entry.name); }};
}
