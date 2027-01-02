// Carries the web client's connections to any Ragnarok server, and nothing else.
//
//   /v1/login?server=ro.example.com[:6900]   starts at a login server
//   /v1/pass/<pass>                          goes on to a server that the one before it named
//
// Binary messages are the game's bytes. A text message is a pass, sent before the packet that needs it:
// {"phase":"character","address":"1.2.3.4:6121","pass":"..."}
import { DurableObject } from 'cloudflare:workers';
import { connect } from 'cloudflare:sockets';
import { CLIENT, MAP_REPLIES, Moves, Packets, SERVER, characterServers, join, mapServer, word } from './protocol.js';

const PROTOCOL = 'rodecomp.relay.v1';
const MESSAGE = 16384;
const CONNECT = 5000, HANDSHAKE = 15000;
const RATE = 1 << 20; // Bytes per second from one browser.
const WAITING = 1 << 18; // Bytes that one side has not taken yet. All players share the object's 128 MB.
const STALL = 10000; // Time for a browser to take enough of what is waiting for it.
const LIFETIME = 12 * 3600; // The game menu returns to character selection without a new login.

class Refused extends Error {
  constructor(status, message) { super(message); this.status = status; }
}

const list = value => (value ?? '').toLowerCase().split(/\s+/).filter(Boolean);
const IPV4 = /^(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)(?:\.(?!$)|$)){4}$/;

function isPrivate(address) {
  const [a, b, c] = address.split('.').map(Number);
  return a === 0 || a === 10 || a === 127 || a >= 224 || (a === 100 && b >= 64 && b < 128) || (a === 169 && b === 254)
    || (a === 172 && b >= 16 && b < 32) || (a === 192 && b === 168) || (a === 192 && b === 0 && (c === 0 || c === 2))
    || (a === 198 && (b === 18 || b === 19)) || (a === 198 && b === 51 && c === 100) || (a === 203 && b === 0 && c === 113);
}

const encode = bytes => btoa(String.fromCharCode(...bytes)).replaceAll('+', '-').replaceAll('/', '_').replaceAll('=', '');
const decode = text => Uint8Array.from(atob(text.replaceAll('-', '+').replaceAll('_', '/')), c => c.charCodeAt(0));
const key = env => crypto.subtle.importKey('raw', new TextEncoder().encode(env.SECRET), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign', 'verify']);

async function sign(env, fields) {
  const body = new TextEncoder().encode(JSON.stringify(fields));
  return `${encode(body)}.${encode(new Uint8Array(await crypto.subtle.sign('HMAC', await key(env), body)))}`;
}

async function open(env, pass, visitor) {
  let fields;
  try {
    const [body, signature] = pass.split('.').map(decode);
    if (await crypto.subtle.verify('HMAC', await key(env), signature, body)) fields = JSON.parse(new TextDecoder().decode(body));
  } catch { /* Not a pass. */ }
  if (!fields || fields.visitor !== visitor || fields.expires < Date.now() / 1000) throw new Refused(403, 'This pass is not valid.');
  return fields;
}

/** The IPv4 address to dial. Dialling the checked address itself leaves no second lookup to trick. */
async function resolve(env, host, port) {
  if (!Number.isInteger(port) || port < 1024 || port > 65535) throw new Refused(400, 'The port must be from 1024 to 65535.');
  const blocked = list(env.BLOCKED);
  if (blocked.includes(host)) throw new Refused(403, 'The owner of this server does not allow this relay.');
  let address = host;
  if (!IPV4.test(host)) {
    if (!/^(?=.{1,253}$)([a-z\d]([a-z\d-]{0,61}[a-z\d])?\.)+[a-z][a-z\d-]*[a-z\d]$/.test(host)) throw new Refused(400, 'Enter a server name or an IPv4 address.');
    const answer = await fetch(`https://cloudflare-dns.com/dns-query?type=A&name=${host}`, { headers: { Accept: 'application/dns-json' } });
    address = answer.ok && (await answer.json()).Answer?.find(record => record.type === 1)?.data;
    if (!address) throw new Refused(502, 'This server name has no IPv4 address.');
  }
  if (blocked.includes(address)) throw new Refused(403, 'The owner of this server does not allow this relay.');
  if (isPrivate(address) && env.ALLOW_PRIVATE !== 'yes') throw new Refused(403, 'This address is not public.');
  return address;
}

async function allow(limiter, key) {
  if (!(await limiter.limit({ key })).success) throw new Refused(429, 'Too many connections. Try again in a minute.');
}

// An IPv6 user has a whole /64.
function visitorOf(request) {
  const address = request.headers.get('CF-Connecting-IP') ?? 'local';
  if (!address.includes(':')) return address;
  const [head, tail] = address.split('::'), left = head.split(':');
  const right = tail === undefined ? [] : tail.split(':').filter(Boolean);
  return [...left, ...Array(Math.max(0, 8 - left.length - right.length)).fill('0'), ...right].slice(0, 4).join(':');
}

async function destination(request, env, visitor) {
  const url = new URL(request.url);
  if (url.pathname === '/v1/login') {
    const named = /^([^:]+)(?::(\d{1,5}))?$/.exec((url.searchParams.get('server') ?? '').toLowerCase());
    if (!named) throw new Refused(400, 'Enter a server name or an IPv4 address.');
    return { phase: 'login', host: named[1], port: Number(named[2] ?? 6900), origin: named[1] };
  }
  if (url.pathname.startsWith('/v1/pass/')) return open(env, url.pathname.slice(9), visitor);
  throw new Refused(404, 'Not found.');
}

export default {
  async fetch(request, env) {
    try {
      if (!env.SECRET) throw new Refused(500, 'The relay has no SECRET.');
      if (request.headers.get('Upgrade')?.toLowerCase() !== 'websocket') throw new Refused(426, 'This is a game relay. It accepts WebSockets only.');
      if (!list(env.ORIGINS).includes(request.headers.get('Origin')?.toLowerCase())) throw new Refused(403, 'This page may not use the relay.');
      if (request.headers.get('Sec-WebSocket-Protocol') !== PROTOCOL) throw new Refused(400, 'Unknown protocol.');
      const visitor = visitorOf(request);
      await allow(env.VISITOR, visitor);
      const target = await destination(request, env, visitor);
      const address = await resolve(env, target.host, target.port);
      if (target.phase === 'login') await allow(env.LOGIN, `${visitor} ${address}`);
      await allow(env.SERVER, address);
      const checked = new Request(request);
      checked.headers.set('Relay-Target', JSON.stringify({ phase: target.phase, origin: target.origin, port: target.port, address, visitor }));
      return await env.RELAY.get(env.RELAY.idFromName('relay')).fetch(checked);
    } catch (error) {
      if (!(error instanceof Refused)) throw error;
      return new Response(error.message + '\n', { status: error.status });
    }
  },
};

/**
 * Holds every connection. A plain Worker has 10 ms of CPU per connection on the free plan; here each message
 * brings new time. One object for all, because the free plan pays for the hours of about one.
 * Only the Worker above can reach it, after its checks.
 */
export class Relay extends DurableObject {
  async fetch(request) {
    const target = JSON.parse(request.headers.get('Relay-Target'));
    const socket = connect({ hostname: target.address, port: target.port });
    let timer;
    try {
      await Promise.race([socket.opened, new Promise((_, fail) => { timer = setTimeout(() => fail(new Error('timeout')), CONNECT); })]);
    } catch {
      socket.close().catch(() => {});
      return new Response('The game server does not answer.\n', { status: 502 });
    } finally { clearTimeout(timer); }

    const [client, server] = Object.values(new WebSocketPair());
    server.binaryType = 'arraybuffer';
    server.accept();
    relay(server, socket, target, fields => sign(this.env, { ...fields, visitor: target.visitor, expires: Math.floor(Date.now() / 1000) + LIFETIME }));
    return new Response(null, { status: 101, webSocket: client, headers: { 'Sec-WebSocket-Protocol': PROTOCOL } });
  }
}

function relay(browser, socket, { phase, origin }, sign) {
  const writer = socket.writable.getWriter();
  let over = false, greeted = false, answered = false;
  const end = (code, reason = '') => {
    if (over) return;
    over = true;
    clearTimeout(timer);
    try { browser.close(code, reason); } catch { /* Already closed. */ }
    socket.close().catch(() => {});
  };
  const timer = setTimeout(() => end(1008, 'no game handshake'), HANDSHAKE);

  // Browser to server.
  const requests = new Packets(CLIENT[phase]);
  const first = { character: 0x65, map: 0x436 }[phase];
  let start = 0, sent = 0, early = new Uint8Array(0);
  let waiting = 0;
  const write = bytes => {
    if (!bytes.length) return;
    if ((waiting += bytes.length) > WAITING) return end(1013, 'the game server is too slow');
    writer.write(bytes).then(() => { waiting -= bytes.length; }, () => end(1011, 'server connection lost'));
  };
  browser.addEventListener('message', ({ data }) => {
    if (over) return;
    if (typeof data === 'string' || data.byteLength > MESSAGE) return end(1003, 'unexpected message');
    const now = Date.now();
    if (now - start >= 1000) { start = now; sent = 0; }
    if ((sent += data.byteLength) > RATE) return end(1008, 'too much data');
    const bytes = new Uint8Array(data);
    // After entering, a map stream has hundreds of kinds of packets, and the server checks them.
    // They wait here until the answer shows that it is a map server.
    if (phase === 'map' && greeted) {
      if (answered) return write(bytes);
      early = join(early, bytes);
      if (early.length > MESSAGE) end(1008, 'too much data before the answer');
      return;
    }
    try {
      if (phase === 'map') {
        early = join(early, bytes);
        if (early.length >= 2 && word(early, 0) !== first) throw new Error('wrong first packet');
        const size = CLIENT.map.get(first);
        if (early.length < size) return;
        greeted = true;
        write(early.slice(0, size));
        early = early.slice(size);
        return;
      }
      write(requests.push(bytes, id => {
        if (!greeted && first && id !== first) throw new Error('wrong first packet');
        greeted = true;
      }));
    } catch (error) { end(1008, error.message); }
  });
  browser.addEventListener('close', () => end(1000));
  browser.addEventListener('error', () => end(1011));

  // Server to browser. While too much waits for the browser, nothing more is read from the game server.
  const send = async bytes => {
    for (let at = 0; at < bytes.length && !over; at += MESSAGE) browser.send(bytes.subarray(at, at + MESSAGE));
    const limit = Date.now() + STALL;
    while (!over && browser.bufferedAmount > WAITING) {
      if (Date.now() > limit) return end(1013, 'the browser is too slow');
      await new Promise(done => setTimeout(done, 50));
    }
  };
  const pass = async (next, { shown, host, port }) => {
    // Many servers give a private address here. The one the player typed is then the public one.
    if (IPV4.test(host) && isPrivate(host)) host = origin;
    browser.send(JSON.stringify({ phase: next, address: shown, pass: await sign({ phase: next, host: host.toLowerCase(), port, origin }) }));
  };
  const answer = () => {
    if (answered) return;
    answered = true;
    clearTimeout(timer);
    write(early);
    early = null;
  };

  async function packets(reader) {
    const replies = new Packets(SERVER[phase]);
    // A character server first repeats the account number, without a packet id.
    let account = phase === 'character' ? new Uint8Array(0) : null;
    for (;;) {
      let { done, value } = await reader.read();
      if (done || over) return;
      if (account) {
        account = join(account, value);
        if (account.length < 4) continue;
        const number = account.slice(0, 4);
        value = account.subarray(4);
        account = null;
        await send(number);
      }
      const named = [];
      const whole = replies.push(value, (id, packet) => {
        if (id === 0xac4) named.push(...characterServers(packet).map(server => ['character', server]));
        else if (id === 0xac5) named.push(['map', mapServer(packet)]);
      });
      if (!whole.length) continue;
      answer();
      for (const [next, server] of named) await pass(next, server);
      await send(whole);
    }
  }

  async function stream(reader) {
    const moves = new Moves();
    let held = new Uint8Array(0);
    for (;;) {
      let { done, value } = await reader.read();
      if (done || over) return;
      if (!answered) {
        held = value = join(held, value);
        if (value.length < 2) continue;
        if (!greeted || !MAP_REPLIES.has(word(value, 0))) throw new Error(`unexpected packet 0x${word(value, 0).toString(16)}`);
        answer();
      }
      const named = [];
      moves.push(value, server => named.push(server));
      for (const server of named) await pass('map', server);
      await send(value);
    }
  }

  (phase === 'map' ? stream : packets)(socket.readable.getReader())
    .then(() => end(1000), error => end(1011, String(error.message).slice(0, 100)));
}
