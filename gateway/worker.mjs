const high = 65536, low = 16384, message = 16384;

// The gateway of the server that the page comes from.
const gateway = {protocol: 'rodecomp.stream.v1', url: route => `wss://${location.host}/game/v1/${route}`};

// One instance per CConnection. Only a game-loop poll consumes terminal events.
export class Stream {
  #service;
  #socket;
  #state = 'closed';
  #generation = 0;
  #input = new Uint8Array(high);
  #head = 0;
  #size = 0;
  #deadline = Infinity;
  #notified = true;

  // service: the gateway, or a relay or tunnel as local/relay.js makes them. Only a relay has text, which takes its text messages.
  // plain: a tunnel, which has its own message size and does not tell why a connection ended.
  constructor(service = gateway) { this.#service = service; }

  get generation() { return this.#generation; }
  get state() { return this.#state === 'eof' && this.#size ? 'draining' : this.#state; }
  get pending() { return this.#size; }

  connect(route) {
    if (typeof route !== 'string' || !/^[\w-]{32}$/.test(route) || location.protocol !== 'https:')
      throw new TypeError('invalid route or origin');
    this.close();
    this.#generation++;
    this.#notified = false;
    this.#state = 'connecting';
    this.#deadline = performance.now() + 6000;
    try {
      const {url, protocol, text, plain} = this.#service;
      const socket = this.#socket = new WebSocket(url(route), protocol || []);
      socket.binaryType = 'arraybuffer';
      socket.onopen = () => {
        if (socket !== this.#socket) return;
        if (socket.protocol !== protocol || performance.now() >= this.#deadline) return this.#finish('failed');
        this.#state = 'open';
        this.#deadline = Infinity;
      };
      socket.onmessage = ({data}) => {
        if (socket !== this.#socket) return;
        if (text && typeof data === 'string') return text(data);
        if (!(data instanceof ArrayBuffer) || data.byteLength > message && !plain) return this.#finish('failed');
        const bytes = new Uint8Array(data);
        // Messages keep arriving while a slow frame reads none, and a WebSocket cannot be paused.
        while (bytes.length > this.#input.length - this.#size) this.#grow();
        const tail = (this.#head + this.#size) % this.#input.length;
        const first = Math.min(this.#input.length - tail, bytes.length);
        this.#input.set(bytes.subarray(0, first), tail);
        if (first < bytes.length) this.#input.set(bytes.subarray(first));
        this.#size += bytes.length;
      };
      socket.onerror = () => { if (socket === this.#socket) this.#finish('failed'); };
      socket.onclose = ({code, wasClean}) => {
        if (socket === this.#socket) this.#finish(wasClean && code === 1000 || plain && this.#state === 'open' ? 'eof' : 'failed');
      };
    } catch { this.#finish('failed'); }
    return this.#generation;
  }

  #grow() {
    const input = new Uint8Array(this.#input.length * 2);
    input.set(this.#input.subarray(this.#head));
    input.set(this.#input.subarray(0, this.#head), this.#input.length - this.#head);
    this.#input = input;
    this.#head = 0;
  }

  #finish(state) {
    const socket = this.#socket;
    this.#socket = undefined;
    this.#state = state;
    this.#deadline = Infinity;
    if (state !== 'eof') this.#head = this.#size = 0;
    if (socket) {
      socket.onopen = socket.onmessage = socket.onerror = socket.onclose = null;
      socket.close(state === 'failed' ? 4000 : 1000);
    }
  }

  close() { this.#finish('closed'); }

  #update() {
    if (this.#state === 'open' && this.#socket.bufferedAmount <= low) this.#deadline = Infinity;
    if (performance.now() >= this.#deadline) this.#finish('failed');
  }

  poll() {
    this.#update();
    if (this.#notified || this.#socket || this.#size) return null;
    this.#notified = true;
    return { generation: this.#generation, state: this.#state };
  }

  read(out) {
    if (!(out instanceof Uint8Array)) throw new TypeError('expected bytes');
    this.#update();
    if (!this.#size) return this.#state === 'open' ? 'would-block' : this.#state;
    const count = Math.min(out.length, this.#size);
    const first = Math.min(this.#input.length - this.#head, count);
    out.set(this.#input.subarray(this.#head, this.#head + first));
    if (first < count) out.set(this.#input.subarray(0, count - first), first);
    this.#head = (this.#head + count) % this.#input.length;
    this.#size -= count;
    return count;
  }

  write(bytes) {
    this.#update();
    if (this.#state !== 'open') return this.state;
    if (!(bytes instanceof Uint8Array)) throw new TypeError('expected bytes');
    const socket = this.#socket;
    if (socket.readyState !== WebSocket.OPEN || this.#deadline !== Infinity) return 'would-block';
    const count = Math.min(bytes.length, message, high - socket.bufferedAmount);
    try {
      if (count > 0) socket.send(bytes.subarray(0, count));
    } catch {
      this.#finish('failed');
      return 'failed';
    }
    if (socket.bufferedAmount >= high) this.#deadline = performance.now() + 5000;
    return count > 0 ? count : 'would-block';
  }
}
