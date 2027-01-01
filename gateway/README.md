# Controlled stream v1

`local/serve.py` runs this gateway for the game page, with the game server, listening address and page address from `server.json`. The rest of this page describes the defaults and the synthetic tests, which use loopback only. Client date, packet version, server options, game login, encoding, content revision, address binding, endpoint ownership and supported reconnect policy require operator confirmation before gameplay. `review/services.md` describes a candidate local server, observed but not confirmed. TLS protects only the browser hop.

Python 3.11 + `websockets==13.1`. In one event loop construct `Gateway({logical_identity: Route(phase, port)})`, then `await gateway.start(server_tls_context)` (ephemeral port by default). `Route` also takes a host, and `start` a listening address, the page's public authority and, behind an HTTPS proxy, no TLS context. No browser endpoint accepts config. `issue(ttl=60)` returns a controller token and HTTPS Set-Cookie value (`__Host-rodecomp`, Secure, HttpOnly, SameSite=Strict, Path=/; 1–300 seconds). No token goes to JS. Browser authorization is not game login. The fixture injects the cookie header directly. For a trusted handoff, the controller calls `grant(token, phase, logical_identity)` and gives only the opaque result to the worker. Login → character → map, map → character for the game's Character Select, or regrant the current phase after disconnect. A grant replaces the previous grant and is spent on dial, including failure. One active stream per session. Never grant based solely on client claims.

Exact Host `127.0.0.1:<port>` and Origin `https://127.0.0.1:<port>`; WSS `/game/v1/<32 base64url characters>` with only `rodecomp.stream.v1`. No query. TLS ≥1.2. HTTP 101 only after TCP connect (3 s; 6 s total upgrade); malformed handshake 400, policy 403, admission 429, upstream unavailable 502, deadline 504. Binary only, no compression or packet framing. TCP EOF 1000, text 1003, expiry/rate 1008, oversized message 1009, upstream failure 1011, write stall 1013; worker local failure 4000. Non-clean closes fail. No retry or replay. Library frame logging disabled; only numeric outcomes logged.

64 sessions by default, and 64 for one client address; when full, the oldest one that never connected makes room, then the oldest idle one. 10 accepted upgrades in 3 s and 128 open connections for one address. Behind a proxy the address is the last `X-Forwarded-For` entry, and connections are left to the proxy. 6 s to send a request; a connection with more than 256 KiB of unread answers is cut. 1024 data fragments and 1 MiB/s per inbound stream, fixed windows. 16 KiB messages, 4/1 frame receive watermarks, 64/16 KiB write watermarks, 64 KiB asyncio reader limit, 5 s write deadline, ping 15 s + 10 s timeout. Watermarks pause producers, not hard kernel memory limits. Worker input buffer starts at 64 KiB and grows, because a WebSocket cannot be paused during a slow frame; browser `bufferedAmount` high/low 64/16 KiB. Poll each tick, including after suspension.

Attach a `Stream` from `worker.mjs` as `module.gameStream` on the instantiated module. Call `connect(route)` for a new generation; reset all native queues on handoff. Include `transport.h` in one transport translation unit. `controlled::Receive(input)` and `Flush(output)` replace only socket I/O at the `Connection.cpp` boundary, not the native parser. Positive counts advance the original `CPacketQueue`; 0 would block, −1 connecting, −2 EOF (writes also stop while draining), −3 failed, −4 closed. `Receive` takes everything that has arrived and the input queue grows, as in the native client; output stays within 0xA000. Drain input before EOF notification. `poll()` returns one `{generation,state}` terminal event or null; superseded generations are discarded. No desktop source is patched or game mode wired here.

From repository root (OpenSSL CLI, Node 24, pinned sandbox):

```sh
python -B -m unittest discover -s tests/gateway -v
python scripts/sandbox.py sh -ec 'mkdir -p build/gateway; em++ -std=c++20 -I. -Iupstream/rodecomp/Source tests/gateway/queue.cpp upstream/rodecomp/Source/Network/Connection/PacketQueue.cpp -sMODULARIZE -sEXPORT_ES6 -sENVIRONMENT=node -o build/gateway/queue.mjs'
node tests/gateway/worker.mjs
```

Python uses real TLS and TCP, injecting dial refusal and stalled drain for deterministic faults. Node drives controlled socket callbacks and a virtual clock against wasm32 with the original packet queue; it does not exercise browser cookie provisioning or the game packet table.

For the browser parser proof, use `python gateway/parser.py` and then:

```sh
python scripts/sandbox.py em++ -std=c++20 -fdeclspec -Ibuild/gateway -Iupstream/rodecomp/Source gateway/connection.cpp upstream/rodecomp/Source/Network/Connection/PacketQueue.cpp upstream/rodecomp/Source/Network/Packets/PacketLengths.cpp -sMODULARIZE -sEXPORT_ES6 -sENVIRONMENT=node,worker -sEXPORTED_FUNCTIONS=_malloc,_free -sEXPORTED_RUNTIME_METHODS=HEAPU8 -o build/gateway/parser.mjs
node tests/gateway/parser.mjs
python tests/gateway/browser.py
```

This separate test serves a same-origin HTTPS worker and issues a disposable HttpOnly cookie from a loopback controller. Chromium trusts only the additional test certificate's public key for this run. The controller authorizes four sequential synthetic streams. The worker resets the C++ queues at each change, uses `Stream` for transport and parses 16 test packets with original `PacketLengths`, `GetPacketSize`, `ReadPacket` and `PacketQueue` logic. The test checks the bytes received by the TCP peer. It does not authenticate a game user, contact a game service or exercise gameplay.
