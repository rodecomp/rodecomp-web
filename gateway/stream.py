"""Carries game connections between the browser and the configured game server.

Only the server that owns the Gateway can issue grants; a browser never names a destination.
"""
import asyncio
import logging
import secrets
import ssl
import time
from dataclasses import dataclass
from http import HTTPStatus

from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed

HOST = '127.0.0.1'
PROTOCOL = 'rodecomp.stream.v1'
COOKIE = '__Host-rodecomp'
MESSAGE = 16384
HIGH, LOW = 65536, 16384
CONNECT, STALL = 3, 5
# Library DEBUG traces can contain headers, frames and user supplied close reasons.
_quiet = logging.Logger('controlled.stream')
_quiet.disabled = True
log = logging.getLogger('gateway.events')


@dataclass(frozen=True)
class Route:
    phase: str
    port: int
    host: str = HOST

    def __post_init__(self):
        if (self.phase not in ('login', 'character', 'map') or type(self.port) is not int
                or not 1 <= self.port <= 65535 or not self.host):
            raise ValueError('invalid route')


@dataclass
class Session:
    expires: float
    phase: str = ''
    next_phase: str = ''
    route: str = ''
    host: str = HOST
    port: int = 0
    busy: bool = False


class Gateway:
    def __init__(self, routes, longest=300, limit=64):
        self.routes = dict(routes)
        self.longest = longest
        self.limit = limit
        self.authority = None
        if not all(isinstance(k, str) and type(v) is Route for k, v in self.routes.items()):
            raise ValueError('expected logical identity -> Route')
        self.sessions = {}
        self.attempts = 0
        self.window = 0

    def issue(self, ttl=60):
        if type(ttl) is not int or not 1 <= ttl <= self.longest:
            raise ValueError('invalid lifetime')
        now = time.monotonic()
        self.sessions = {k: v for k, v in self.sessions.items() if v.expires > now}
        if len(self.sessions) >= self.limit:
            # Closed pages leave idle sessions behind. The oldest one makes room.
            idle = next((k for k, v in self.sessions.items() if not v.busy), None)
            if idle is None:
                raise RuntimeError('session limit')
            del self.sessions[idle]
        token = secrets.token_urlsafe(32)
        self.sessions[token] = Session(now + ttl)
        return token, f'{COOKIE}={token}; Path=/; Secure; HttpOnly; SameSite=Strict; Max-Age={int(ttl)}'

    def grant(self, token, phase, identity):
        session = self.sessions.get(token)
        route = self.routes.get(identity)
        # The game menu returns from the map to character selection without a new login.
        previous = {'login': ('', 'login'), 'character': ('login', 'character', 'map'), 'map': ('character', 'map')}
        if (not session or session.busy or session.expires <= time.monotonic() or not route
                or route.phase != phase or session.phase not in previous[phase]):
            raise ValueError('handoff denied')
        session.route = secrets.token_urlsafe(24)
        session.host, session.port = route.host, route.port
        session.next_phase = phase
        return session.route

    async def start(self, tls, port=0, listen=HOST, authority=None, answer=6):
        """authority: the host[:port] in the page's address, when it is not the listening one.
        Without TLS a reverse proxy must provide HTTPS for that address.
        answer: seconds until a request must be answered, downloads included."""
        self.authority = authority
        if tls is None and authority:
            timeout = None
        elif not isinstance(tls, ssl.SSLContext) or tls.protocol != ssl.PROTOCOL_TLS_SERVER:
            raise ValueError('server TLS required')
        else:
            tls.minimum_version = ssl.TLSVersion.TLSv1_2
            timeout = 5
        return await serve(self.handle, listen, port, ssl=tls, ssl_handshake_timeout=timeout,
                           subprotocols=[PROTOCOL], process_response=self.authorize,
                           compression=None, max_size=MESSAGE, max_queue=(4, 1), write_limit=(HIGH, LOW),
                           open_timeout=answer, close_timeout=1, ping_interval=15, ping_timeout=10,
                           server_header=None, logger=_quiet)

    async def authorize(self, ws, request, response):
        def deny(status):
            log.info('upgrade denied %d', status)
            return ws.respond(HTTPStatus(status), 'unavailable\n')

        if response.status_code != 101:
            return deny(400)
        now = time.monotonic()
        if now >= self.window:
            self.window, self.attempts = now + 1, 0
        self.attempts += 1
        if self.attempts > 32:
            return deny(429)
        headers = request.headers
        authority = self.authority or f'{HOST}:{ws.local_address[1]}'
        cookies = [c.strip().partition('=')[2] for h in headers.get_all('Cookie') for c in h.split(';')
                   if c.strip().partition('=')[0] == COOKIE]
        session = self.sessions.get(cookies[0]) if len(cookies) == 1 else None
        if (headers.get_all('Host') != [authority] or headers.get_all('Origin') != ['https://' + authority]
                or headers.get_all('Sec-WebSocket-Protocol') != [PROTOCOL]
                or not session or session.busy or session.expires <= now or not session.route
                or request.path != '/game/v1/' + session.route):
            return deny(403)
        session.busy = True
        session.route = ''
        writer = None
        try:
            async with asyncio.timeout(min(CONNECT, session.expires - now)):
                reader, writer = await asyncio.open_connection(session.host, session.port, limit=HIGH)
            if ws.transport.is_closing() or session.expires <= time.monotonic():
                return deny(403)
            writer.transport.set_write_buffer_limits(HIGH, LOW)
            ws.upstream = reader, writer, session
            session.phase = session.next_phase
            # Covers disconnects during the HTTP 101 write, before handle runs.
            def release(_):
                writer.close()
                session.busy = False
            ws.connection_lost_waiter.add_done_callback(release)
            return response
        except TimeoutError:
            return deny(504)
        except OSError:
            return deny(502)
        finally:
            if not hasattr(ws, 'upstream'):
                if writer:
                    writer.close()
                session.busy = False

    async def handle(self, ws):
        reader, writer, session = ws.upstream
        tasks = [asyncio.create_task(pump) for pump in (to_tcp(ws, writer), to_browser(reader, ws))]
        code = 1008
        try:
            done, _ = await asyncio.wait(tasks, timeout=max(0, session.expires - time.monotonic()),
                                         return_when=asyncio.FIRST_COMPLETED)
            if done:
                code = max(task.result() for task in done)
        except ConnectionClosed:
            code = 1000
        except TimeoutError:
            code = 1013
        except OSError:
            code = 1011
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            if code == 1000:
                writer.close()
                try:
                    async with asyncio.timeout(STALL):
                        await writer.wait_closed()
                except (TimeoutError, OSError):
                    writer.transport.abort()
                    code = 1011
            else:
                writer.transport.abort()
            log.info('stream ended %d', code)
            await ws.close(code)


async def to_tcp(ws, writer):
    reset = 0
    while True:
        async for part in ws.recv_streaming():
            if not isinstance(part, bytes):
                return 1003
            now = time.monotonic()
            if now >= reset:
                reset, frames, remaining = now + 1, 1024, 1 << 20
            frames -= 1
            remaining -= len(part)
            if frames < 0 or remaining < 0:
                return 1008
            writer.write(part)
            async with asyncio.timeout(STALL):
                await writer.drain()


async def to_browser(reader, ws):
    while chunk := await reader.read(MESSAGE):
        async with asyncio.timeout(STALL):
            await ws.send(chunk)
    return 1000
