self.onmessage = async ({data}) => {
    const reply = result => postMessage({version: 1, id: data.id, ...result});
    try {
        if (data.version !== 1) return reply({error: 'protocol'});
        if (data.kind !== 'square' || !Number.isInteger(data.value) || data.value < 0 || data.value > 0xffffffff)
            return reply({error: 'input'});
        importScripts('smoke.js');
        const wasm = await createSmoke();
        const grid = Array.from({length: 9}, (_, i) => [wasm._grid_coordinate(i, 0), wasm._grid_coordinate(i, 1)]);
        const result = {value: wasm._square(data.value) >>> 0, grid};
        if (wasm._parse_probe) {
            result.hex = wasm._parse_probe();
            result.backends = wasm._backend_probe();
            if (wasm._queue_probe) result.queue = wasm._queue_probe();
            const before = wasm.HEAPU8.byteLength;
            const value = wasm._allocation_probe(24 * 1024 * 1024);
            const after = wasm.HEAPU8.byteLength;
            result.heap = {before, after, value, failure: wasm._allocation_probe(80 * 1024 * 1024)};
        }
        reply(result);
    } catch (error) {
        reply({error: 'startup', detail: String(error)});
    } finally {
        self.close();
    }
};
