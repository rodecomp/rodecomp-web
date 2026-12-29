import assert from 'node:assert/strict';
import create from '../../build/gateway/parser.mjs';
const module = await create();
const pending = [], outgoing = [];
module.gameStream = {
    read(view) {
        if (!pending.length) return 'would-block';
        const bytes = pending.shift();
        view.set(bytes); return bytes.length;
    },
    write(view) {outgoing.push(view[0]); return 1;}
};
const address = module._malloc(32);
const packet = () => module._stream_packet(address,32);
const feed = (...bytes) => {
    pending.push(bytes);
    assert.equal(module._stream_receive(),bytes.length);
};
assert.equal(module._stream_receive(),0);
feed(0x87); assert.equal(packet(),0);
feed(1,2,3); assert.equal(packet(),0);
feed(4,5,0xdc,1,6,0,9,10);
assert.equal(module._stream_packet(address,5),-3);
assert.equal(packet(),6);
assert.deepEqual([...module.HEAPU8.subarray(address,address+6)],[0x87,1,2,3,4,5]);
assert.equal(packet(),6);
assert.deepEqual([...module.HEAPU8.subarray(address,address+6)],[0xdc,1,6,0,9,10]);
assert.equal(module._stream_send(address,2),1);
assert.equal(module._stream_send(0,0),1);
assert.deepEqual(outgoing,[0xdc,1]);
for (const malformed of [[0xdc,1,0,0],[0xdc,1,255,255],[255,255,4,0]]) {
    feed(...malformed); assert.equal(packet(),-3); module._stream_reset(); assert.equal(packet(),0);
}
module._free(address);
console.log('Native packet parser: fixed, variable, fragmented, coalesced, partial writes and bounds passed');
