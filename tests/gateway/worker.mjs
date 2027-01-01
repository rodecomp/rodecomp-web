import assert from 'node:assert/strict';
import {Stream} from '../../gateway/worker.mjs';
import create from '../../build/gateway/queue.mjs';

let now = 0, socket;
globalThis.location = new URL('https://127.0.0.1:1111');
globalThis.WebSocket = class {
  static OPEN = 1;
  bufferedAmount = 0;
  readyState = 1;
  sent = [];
  constructor(url, protocol) {
    assert.equal(url, 'wss://127.0.0.1:1111/game/v1/' + route);
    this.protocol = protocol;
    socket = this;
  }
  send(bytes) { this.sent.push(bytes.slice()); this.bufferedAmount += bytes.length; }
  receive(bytes) { this.onmessage({data: bytes.buffer}); }
  close() { this.readyState = 3; }
};
const stream = new Stream(), route = 'a'.repeat(32), bytes = new Uint8Array(16384);
const wasm = await create();
globalThis.performance = {now: () => now};
wasm.gameStream = stream;
wasm.deliver = () => socket.receive(Uint8Array.of(5, 0, 65, 2, 0, 4, 0));
wasm.burst = () => { for (const size of [16384, 16384, 7232]) socket.receive(new Uint8Array(size).fill(7)); };
assert.throws(() => stream.connect('host:80'));
stream.connect(route);
assert.equal(stream.read(bytes), 'connecting');
socket.onopen();
socket.receive(Uint8Array.of(1, 0));
wasm._exercise();
assert.deepEqual(socket.sent[1], Uint8Array.of(90));
assert.equal(stream.write(bytes), 16384);
assert.equal(stream.write(bytes), 16384);
assert.equal(stream.write(bytes), 16383);
assert.equal(stream.write(bytes), 'would-block');
socket.bufferedAmount = 16385;
assert.equal(stream.write(bytes), 'would-block');
socket.bufferedAmount--;
assert.equal(stream.write(bytes), 16384);
stream.write(bytes);
stream.write(bytes);
now += 6000;
assert.deepEqual(stream.poll(), {state: 'failed', generation: 1});
assert.equal(stream.poll(), null);
stream.connect(route);
const lateOpen = socket.onopen;
now += 9000;
lateOpen();
assert.equal(stream.poll().state, 'failed');
stream.connect(route);
socket.onopen();
socket.receive(bytes);
const lateClose = socket.onclose, lateMessage = socket.onmessage;
stream.connect(route);
socket.onopen();
lateClose({wasClean: true, code: 1000});
lateMessage({data: bytes.buffer});
assert.equal(stream.read(bytes), 'would-block');
assert.deepEqual(socket.sent, []);
socket.receive(Uint8Array.of(7, 8, 9));
socket.onclose({wasClean: true, code: 1000});
assert.equal(stream.poll(), null);
assert.equal(stream.read(bytes.subarray(0, 1)), 1);
assert.equal(bytes[0], 7);
assert.equal(stream.read(bytes), 2);
assert.deepEqual(bytes.slice(0, 2), Uint8Array.of(8, 9));
assert.equal(stream.read(bytes), 'eof');
assert.deepEqual(stream.poll(), {state: 'eof', generation: 4});
assert.equal(stream.poll(), null);
stream.connect(route);
socket.onopen();
// A burst larger than the buffer, arriving while its contents wrap around the end, keeps its order.
const part = i => new Uint8Array(16384).fill(i);
for (let i = 0; i < 4; i++) socket.receive(part(i));
assert.equal(stream.read(bytes), 16384);
for (let i = 4; i < 20; i++) socket.receive(part(i));
assert.equal(stream.pending, 19 * 16384);
for (let i = 1; i < 20; i++) {
  assert.equal(stream.read(bytes), 16384);
  assert.deepEqual(bytes, part(i));
}
assert.equal(stream.read(bytes), 'would-block');
socket.receive(new Uint8Array(16385));
assert.equal(stream.poll().state, 'failed');
assert.equal(stream.pending, 0);
stream.connect(route);
socket.onopen();
const close = socket.onclose;
socket.onerror();
close({wasClean: false});
assert.equal(stream.poll().state, 'failed');
assert.equal(stream.poll(), null);
console.log('worker and wasm PacketQueue passed');
