// The parts of the Ragnarok protocol (packet version 20260219) that the relay checks.
// Sizes are whole packets, id included. VARIABLE packets have their size in bytes 2 and 3.
const VARIABLE = 0;
const LONGEST = 32768;

export const CLIENT = {
  login: new Map([[0x64, 55], [0x204, 18], [0x200, 26], [0x277, 84], [0x2b0, 85], [0x825, VARIABLE], [0xacf, 68]]),
  // Without 0x2af8, with which a map server signs in.
  character: new Map([[0x65, 17], [0x66, 3], [0x187, 6], [0x1fb, 56], [0x28d, 34], [0x827, 6], [0x829, 12], [0x82b, 6],
    [0x841, 4], [0x8b8, 10], [0x8ba, 10], [0x8be, 14], [0x8c5, 6], [0x8d4, 8], [0x8fc, 30], [0x9a1, 2], [0xa39, 36]]),
  map: new Map([[0x436, 23]]),
};

export const SERVER = {
  login: new Map([[0x81, 3], [0x1dc, VARIABLE], [0x83e, 26], [0xac4, VARIABLE], [0xae3, VARIABLE]]),
  character: new Map([[0x6b, VARIABLE], [0x6c, 3], [0x6e, 3], [0x6f, 2], [0x70, 3], [0x81, 3], [0x20d, VARIABLE],
    [0x28e, 4], [0x828, 14], [0x82a, 10], [0x82c, 10], [0x82d, VARIABLE], [0x840, VARIABLE], [0x8b9, 12], [0x8fd, 6],
    [0x9a0, 6], [0xac5, 156], [0xb6f, 177], [0xb70, VARIABLE], [0xb72, VARIABLE]]),
};

// What a map server may say first.
export const MAP_REPLIES = new Set([0x6a, 0x73, 0x74, 0x81, 0x283, 0x2eb, 0xa18, 0xb18]);

export const word = (bytes, at) => bytes[at] | bytes[at + 1] << 8;

export function join(a, b) {
  if (!a.length) return b;
  const both = new Uint8Array(a.length + b.length);
  both.set(a);
  both.set(b, a.length);
  return both;
}

/** Cuts a stream into whole packets. Throws on one that is not in sizes. */
export class Packets {
  #rest = new Uint8Array(0);
  constructor(sizes) { this.sizes = sizes; }

  get pending() { return this.#rest.length; }

  /** Calls each(id, packet) for every whole packet, and returns their bytes together. */
  push(chunk, each) {
    const bytes = join(this.#rest, chunk);
    let at = 0;
    while (bytes.length - at >= 2) {
      const id = word(bytes, at);
      let size = this.sizes.get(id);
      if (size === undefined) throw new Error(`unexpected packet 0x${id.toString(16)}`);
      if (size === VARIABLE) {
        if (bytes.length - at < 4) break;
        size = word(bytes, at + 2);
        if (size < 4 || size > LONGEST) throw new Error(`bad size of packet 0x${id.toString(16)}`);
      }
      if (bytes.length - at < size) break;
      each?.(id, bytes.subarray(at, at + size));
      at += size;
    }
    this.#rest = bytes.slice(at);
    return bytes.subarray(0, at);
  }
}

const text = bytes => {
  const end = bytes.indexOf(0);
  return new TextDecoder().decode(end < 0 ? bytes : bytes.subarray(0, end));
};

// The address in bytes, and the "host:port" text after it, which wins when it is set.
function endpoint(bytes, ip, port, domain) {
  const named = /^([^:]+):(\d+)$/.exec(text(bytes.subarray(domain, domain + 128)));
  const shown = `${bytes.subarray(ip, ip + 4).join('.')}:${word(bytes, port)}`;
  return named ? { shown, host: named[1], port: Number(named[2]) }
    : { shown, host: bytes.subarray(ip, ip + 4).join('.'), port: word(bytes, port) };
}

/** The character servers in a login reply. */
export function characterServers(packet) {
  const found = [];
  for (let at = 64; at + 160 <= packet.length; at += 160) found.push(endpoint(packet, at, at + 4, at + 32));
  return found;
}

/** The map server a character server sends the player to. */
export const mapServer = packet => endpoint(packet, 22, 26, 28);

const MOVE = 156;

/** Finds orders to change map server in a map stream, without knowing the other packets. */
export class Moves {
  #rest = new Uint8Array(0);

  push(chunk, each) {
    const bytes = join(this.#rest, chunk);
    for (let at = bytes.indexOf(0xc7); at >= 0 && at + MOVE <= bytes.length; at = bytes.indexOf(0xc7, at + 1))
      if (bytes[at + 1] === 0x0a && /^[\w@#-]+\.gat$/.test(text(bytes.subarray(at + 2, at + 18))))
        each(endpoint(bytes, at + 22, at + 26, at + 28));
    this.#rest = bytes.slice(Math.max(0, bytes.length - MOVE + 1));
  }
}
