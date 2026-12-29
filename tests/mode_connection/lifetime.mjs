import assert from 'node:assert/strict';
import {Stream} from '../../gateway/worker.mjs';
import create from '../../build/modes/connection-test.mjs';

// Cancel real WebSocket attempts synchronously, before any upgrade.
globalThis.location = new URL('https://127.0.0.1:1111');
const module = await create();
const stream = module.gameStream = new Stream();
let requests = 0;
module.takeGameRoute = (host, port, override) => {
    assert.deepEqual([host, port, override], ['127.0.0.1', 6900, '']);
    return requests++ ? 'a'.repeat(32) : null;
};
module._exercise_connection();
assert.equal(stream.state, 'closed');
assert.deepEqual(stream.poll(), {generation: 4, state: 'closed'});
assert.equal(stream.poll(), null);
