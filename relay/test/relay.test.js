// Runs the Worker in Cloudflare's local runtime.
// The first test needs rAthena with packet version 20260219 on this machine, and its account tester2.
import assert from 'node:assert/strict';
import { spawn, spawnSync } from 'node:child_process';
import { once } from 'node:events';
import { mkdtempSync, rmSync } from 'node:fs';
import net from 'node:net';
import { tmpdir } from 'node:os';
import { join as path } from 'node:path';
import { fileURLToPath } from 'node:url';
import { after, before, test } from 'node:test';
import { Moves, Packets, SERVER, join, mapServer, word } from '../src/protocol.js';

const ORIGIN = 'https://play.example.com', PROTOCOL = 'rodecomp.relay.v1';
const root = fileURLToPath(new URL('..', import.meta.url));
const workers = [], servers = [], state = mkdtempSync(path(tmpdir(), 'relay-'));
let local, strict, visitors = 0;

async function worker(port, ...vars) {
  const child = spawn(process.execPath, ['node_modules/wrangler/bin/wrangler.js', 'dev', '--ip', '127.0.0.1', '--port', port, '--inspector-port', port + 100, '--persist-to', path(state, String(port)),
    '--var', 'SECRET:test', `ORIGINS:${ORIGIN}`, ...vars], { cwd: root, env: { ...process.env, CI: '1', WRANGLER_SEND_METRICS: 'false' }, stdio: ['ignore', 'pipe', 'pipe'] });
  workers.push(child);
  let log = '';
  await new Promise((ready, fail) => {
    const read = data => { log += data; if (/Ready on/.test(log)) ready(); };
    child.stdout.on('data', read);
    child.stderr.on('data', read);
    child.on('exit', () => fail(new Error(log)));
  });
  return `127.0.0.1:${port}`;
}

before(async () => {
  [local, strict] = await Promise.all([worker(18787, 'ALLOW_PRIVATE:yes', 'BLOCKED:127.0.0.9'), worker(18788)]);
}, { timeout: 90000 });
after(() => {
  // On Windows, ending Wrangler alone leaves its runtime behind.
  for (const child of workers) process.platform === 'win32' ? spawnSync('taskkill', ['/pid', child.pid, '/t', '/f']) : child.kill();
  for (const server of servers) server.close();
  rmSync(state, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 });
});

const visitor = () => `198.18.0.${++visitors}`;

/** A WebSocket whose messages can be awaited one by one. */
async function dial(path, from = visitor(), host = local) {
  const socket = new WebSocket(`ws://${host}${path}`, { protocols: [PROTOCOL], headers: { Origin: ORIGIN, 'CF-Connecting-IP': from } });
  socket.binaryType = 'arraybuffer';
  const messages = [], waiting = [];
  let closed = null;
  const wake = () => { while (waiting.length && (messages.length || closed)) waiting.shift()(messages.shift() ?? null); };
  socket.onmessage = ({ data }) => { messages.push(typeof data === 'string' ? JSON.parse(data) : new Uint8Array(data)); wake(); };
  const ended = new Promise(done => { socket.onclose = ({ code, reason }) => { closed = { code, reason }; wake(); done(closed); }; });
  await new Promise((open, fail) => { socket.onopen = open; socket.onerror = () => fail(new Error('refused')); });
  return { socket, ended, send: bytes => socket.send(bytes), next: () => new Promise(done => { waiting.push(done); wake(); }) };
}

/** The HTTP status of a refused upgrade. */
function refusal(path, { host = local, origin = ORIGIN, from = visitor() } = {}) {
  return new Promise((done, fail) => {
    const [name, port] = host.split(':'), socket = net.connect(Number(port), name);
    socket.on('error', fail);
    socket.once('data', data => { done(Number(String(data).split(' ')[1])); socket.destroy(); });
    socket.write(`GET ${path} HTTP/1.1\r\nHost: ${host}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nOrigin: ${origin}\r\nCF-Connecting-IP: ${from}\r\n`
      + `Sec-WebSocket-Key: AAAAAAAAAAAAAAAAAAAAAA==\r\nSec-WebSocket-Version: 13\r\nSec-WebSocket-Protocol: ${PROTOCOL}\r\n\r\n`);
  });
}

async function fake(handle) {
  const received = [];
  const server = net.createServer(socket => {
    socket.on('error', () => {});
    socket.on('data', data => { received.push(data); handle(socket, data); });
  }).listen(0, '127.0.0.1');
  servers.push(server);
  await once(server, 'listening');
  return { port: server.address().port, received };
}

function packet(size, id, fill = () => {}) {
  const bytes = Buffer.alloc(size);
  bytes.writeUInt16LE(id);
  fill(bytes);
  return bytes;
}
const login = (name, password) => packet(55, 0x64, b => { b.write(name, 6); b.write(password, 30); });
const accept = port => packet(224, 0xac4, b => { b.writeUInt16LE(224, 2); b.set([127, 0, 0, 1], 64); b.writeUInt16LE(port, 68); });

/** Reads until done(id, packet, pass) gives a value. */
async function until(stream, sizes, done) {
  const packets = new Packets(sizes);
  let pass, result;
  while (result === undefined) {
    const message = await stream.next();
    assert.ok(message, 'the connection ended early');
    if (message instanceof Uint8Array) packets.push(message, (id, bytes) => { result ??= done(id, bytes, pass); });
    else pass = message;
  }
  return result;
}

test('logs in, selects a character and enters the map on rAthena', { timeout: 60000 }, async () => {
  const from = visitor();
  const account = await dial('/v1/login?server=127.0.0.1', from);
  account.send(login('tester2', 'tester2'));
  const entry = await until(account, SERVER.login, (id, bytes, pass) => {
    assert.equal(id, 0xac4, `login refused with packet 0x${id.toString(16)}, code ${bytes[2]}`);
    return { bytes: Buffer.from(bytes), pass };
  });
  account.socket.close();
  assert.equal(entry.pass.phase, 'character');
  assert.equal(entry.pass.address, '127.0.0.1:6121');
  const code = entry.bytes.readUInt32LE(4), id = entry.bytes.readUInt32LE(8), level = entry.bytes.readUInt32LE(12), sex = entry.bytes[46];

  const characters = await dial('/v1/pass/' + entry.pass.pass, from);
  characters.send(packet(17, 0x65, b => { b.writeUInt32LE(id, 2); b.writeUInt32LE(code, 6); b.writeUInt32LE(level, 10); b[16] = sex; }));
  assert.equal(Buffer.from(await characters.next()).readUInt32LE(0), id);
  let asked = false;
  const slot = await until(characters, SERVER.character, (kind, bytes) => {
    assert.notEqual(kind, 0x6c, 'character server refused');
    if (!asked) { asked = true; characters.send(packet(2, 0x9a1)); }
    if (kind === 0xb72 && bytes.length > 4) return bytes[4 + 138];
    if (kind === 0xb72) characters.send(packet(36, 0xa39, b => { b.write('Relay' + Date.now() % 1e6, 2); b.writeUInt16LE(1, 29); b[35] = sex; }));
    if (kind === 0xb6f) return bytes[2 + 138];
    assert.notEqual(kind, 0x6e, 'character not created');
  });
  characters.send(packet(3, 0x66, b => { b[2] = slot; }));
  const zone = await until(characters, SERVER.character, (kind, bytes, pass) => kind === 0xac5 ? { bytes: Buffer.from(bytes), pass } : undefined);
  characters.socket.close();
  assert.equal(zone.pass.phase, 'map');
  assert.equal(zone.pass.address, mapServer(zone.bytes).shown);

  const map = await dial('/v1/pass/' + zone.pass.pass, from);
  map.send(packet(23, 0x436, b => { b.writeUInt32LE(id, 2); b.writeUInt32LE(zone.bytes.readUInt32LE(2), 6); b.writeUInt32LE(code, 10); b[22] = sex; }));
  let seen = new Uint8Array(0), loaded = false, clock;
  // The answer to a clock request proves that the map server accepted the player and both directions work.
  while (!(loaded && Buffer.from(seen).includes(Buffer.from([0x7f, 0])))) {
    const message = await map.next();
    assert.ok(message, 'the map connection ended early');
    if (!(message instanceof Uint8Array)) continue;
    seen = join(seen, message);
    if (!loaded && Buffer.from(seen).includes(Buffer.from([0xeb, 2]))) {
      loaded = true;
      seen = new Uint8Array(0);
      map.send(packet(2, 0x7d));
      // The server ignores everything else until the character has loaded.
      clock = setInterval(() => map.send(packet(6, 0x360)), 250);
    }
  }
  clearInterval(clock);
  map.socket.close();
});

test('a wrong password reaches the player', async () => {
  const stream = await dial('/v1/login?server=127.0.0.1');
  stream.send(login('tester2', 'wrong-one'));
  await until(stream, SERVER.login, (id, bytes) => { assert.equal(id, 0x83e); assert.equal(bytes[2], 1); return true; });
  stream.socket.close();
});

test('other protocols get nothing through', async () => {
  const web = await fake(socket => socket.write('HTTP/1.1 200 OK\r\n\r\nsecret'));
  const request = await dial(`/v1/login?server=127.0.0.1:${web.port}`);
  request.send(Buffer.from('GET / HTTP/1.1\r\n\r\n'));
  assert.equal((await request.ended).code, 1008);
  assert.equal(web.received.length, 0);
  // A real login packet sent to something that is not a login server.
  const reply = await dial(`/v1/login?server=127.0.0.1:${web.port}`);
  reply.send(login('a', 'b'));
  assert.equal(await reply.next(), null);
  assert.equal((await reply.ended).code, 1011);
  // A character server's sign-in.
  const inside = await dial(`/v1/login?server=127.0.0.1:${web.port}`);
  inside.send(packet(86, 0x2710));
  assert.equal((await inside.ended).code, 1008);
  assert.equal(web.received.length, 1);
});

test('carries many players at once without mixing them', async () => {
  const server = await fake((socket, data) => socket.write(accept(data.readUInt32LE(2))));
  const players = await Promise.all(Array.from({ length: 30 }, () => dial(`/v1/login?server=127.0.0.1:${server.port}`)));
  players.forEach((player, i) => player.send(packet(55, 0x64, b => b.writeUInt32LE(7000 + i, 2))));
  for (const [i, player] of players.entries()) {
    assert.equal((await player.next()).address, `127.0.0.1:${7000 + i}`);
    assert.deepEqual(Buffer.from(await player.next()), accept(7000 + i));
  }
  for (const { socket } of players) socket.close();
});

test('splits long answers into messages that the client accepts', async () => {
  const long = packet(32000, 0x1dc, b => { b.writeUInt16LE(32000, 2); b.fill(7, 4); });
  const server = await fake(socket => socket.write(long));
  const stream = await dial(`/v1/login?server=127.0.0.1:${server.port}`), parts = [];
  stream.send(login('a', 'b'));
  while (Buffer.concat(parts).length < long.length) parts.push(await stream.next());
  assert.ok(parts.every(part => part.length <= 16384));
  assert.deepEqual(Buffer.concat(parts), long);
  stream.socket.close();
});

test('a player who stops reading holds up the game server, then is cut off', { timeout: 60000 }, async () => {
  const part = packet(16000, 0x1dc, b => b.writeUInt16LE(16000, 2));
  let taken = 0, closed;
  const ended = new Promise(done => { closed = done; });
  const server = await fake(socket => {
    socket.on('close', closed);
    const more = () => { if (!socket.destroyed && taken < 1 << 28) socket.write(part, error => { if (!error) { taken += part.length; more(); } }); };
    more();
  });
  const [name, port] = local.split(':'), player = net.connect(Number(port), name);
  player.on('error', () => {});
  player.write(`GET /v1/login?server=127.0.0.1:${server.port} HTTP/1.1\r\nHost: ${local}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nOrigin: ${ORIGIN}\r\n`
    + `CF-Connecting-IP: ${visitor()}\r\nSec-WebSocket-Key: AAAAAAAAAAAAAAAAAAAAAA==\r\nSec-WebSocket-Version: 13\r\nSec-WebSocket-Protocol: ${PROTOCOL}\r\n\r\n`);
  await once(player, 'data');
  player.pause();
  player.write(Buffer.concat([Buffer.from([0x82, 0x80 | 55, 0, 0, 0, 0]), login('a', 'b')]));
  await ended;
  player.destroy();
  console.log(`taken from the game server: ${(taken / 1e6).toFixed(1)} MB`);
  assert.ok(taken < 1 << 25, `${taken} bytes were taken`);
});

test('packets may arrive in pieces', async () => {
  const server = await fake(async socket => {
    const reply = accept(6121);
    socket.write(reply.subarray(0, 3));
    setTimeout(() => socket.write(reply.subarray(3)), 50);
  });
  const stream = await dial(`/v1/login?server=127.0.0.1:${server.port}`), request = login('a', 'b');
  stream.send(request.subarray(0, 20));
  stream.send(request.subarray(20));
  assert.equal((await stream.next()).phase, 'character');
  assert.deepEqual(Buffer.from(await stream.next()), accept(6121));
  assert.deepEqual(Buffer.concat(server.received), request);
  stream.socket.close();
});

test('a pass works only unchanged and for its visitor', async () => {
  const server = await fake(socket => socket.write(accept(6121))), from = visitor();
  const stream = await dial(`/v1/login?server=127.0.0.1:${server.port}`, from);
  stream.send(login('a', 'b'));
  const { pass } = await stream.next();
  stream.socket.close();
  assert.equal(await refusal('/v1/pass/' + pass), 403);
  assert.equal(await refusal('/v1/pass/x' + pass, { from }), 403);
  const [body, signature] = pass.split('.');
  const other = Buffer.from(JSON.stringify({ ...JSON.parse(Buffer.from(body, 'base64url')), port: 3306 })).toString('base64url');
  assert.equal(await refusal(`/v1/pass/${other}.${signature}`, { from }), 403);
  assert.equal(await refusal('/v1/pass/' + pass, { from }), 101);
});

test('a map server gets only the entry packet until it answers as one', async () => {
  const enter = packet(23, 0x436), later = Buffer.from('anything');
  for (const [reply, through] of [[packet(6, 0x283), true], [Buffer.from('HTTP/1.1 400'), false]]) {
    const zone = await fake(socket => { if (zone.received.length === 1) setTimeout(() => socket.write(reply), 200); });
    const characters = await fake(socket => socket.write(Buffer.concat([Buffer.alloc(4),
      packet(156, 0xac5, b => { b.set([127, 0, 0, 1], 22); b.writeUInt16LE(zone.port, 26); })])));
    const account = await fake(socket => socket.write(accept(characters.port)));
    const from = visitor(), first = await dial(`/v1/login?server=127.0.0.1:${account.port}`, from);
    first.send(login('a', 'b'));
    const second = await dial('/v1/pass/' + (await first.next()).pass, from);
    second.send(packet(17, 0x65));
    await second.next();
    const map = await dial('/v1/pass/' + (await second.next()).pass, from);
    // The first data after the entry packet may come in the same message.
    map.send(enter.subarray(0, 9));
    map.send(Buffer.concat([enter.subarray(9), later.subarray(0, 3)]));
    map.send(later.subarray(3));
    if (through) assert.deepEqual(Buffer.from(await map.next()), reply);
    else assert.equal((await map.ended).code, 1011);
    await new Promise(done => setTimeout(done, 100));
    assert.deepEqual(Buffer.concat(zone.received), through ? Buffer.concat([enter, later]) : enter);
    for (const { socket } of [first, second, map]) socket.close();
  }
});
test('a map server can hand over to another, across two reads', () => {
  const move = packet(156, 0xac7, b => { b.write('prontera.gat', 2); b.set([8, 8, 4, 4], 22); b.writeUInt16LE(5122, 26); });
  const bytes = Buffer.concat([Buffer.from([0xc7, 0x0a, 1, 2]), move, Buffer.from([0x7f, 0])]), found = [];
  const moves = new Moves();
  moves.push(bytes.subarray(0, 60), server => found.push(server));
  moves.push(bytes.subarray(60), server => found.push(server));
  moves.push(Buffer.alloc(300), server => found.push(server));
  assert.deepEqual(found, [{ shown: '8.8.4.4:5122', host: '8.8.4.4', port: 5122 }]);
  assert.equal(word(move, 0), 0xac7);
});

test('refuses private, blocked and malformed destinations, and other pages', async () => {
  for (const address of ['127.0.0.1', '10.1.2.3', '172.16.0.1', '192.168.1.1', '169.254.169.254', '100.64.0.1', '0.0.0.0'])
    assert.equal(await refusal('/v1/login?server=' + address, { host: strict }), 403, address);
  // A public name that points to this machine.
  assert.equal(await refusal('/v1/login?server=localtest.me', { host: strict }), 403);
  assert.equal(await refusal('/v1/login?server=127.0.0.9'), 403);
  for (const address of ['', 'localhost', '127.1', '2130706433', '0x7f.0.0.1', '[::1]', 'a b', '127.0.0.1:80', '127.0.0.1:70000'])
    assert.equal(await refusal('/v1/login?server=' + encodeURIComponent(address)), 400, address);
  assert.equal(await refusal('/v1/login?server=127.0.0.1', { origin: 'https://evil.example' }), 403);
  assert.equal(await refusal('/v1/login?server=127.0.0.1:1999'), 502);
  assert.equal(await refusal('/'), 404);
});

test('limits logins from one visitor to one server', async () => {
  const server = await fake(() => {}), from = visitor(), results = [];
  for (let i = 0; i < 12; i++) results.push(await refusal(`/v1/login?server=127.0.0.1:${server.port}`, { from }));
  assert.deepEqual(results, [...Array(10).fill(101), 429, 429]);
});
