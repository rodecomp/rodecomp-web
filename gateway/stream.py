"""Carries game connections between the browser and the configured game server.

Only the server that owns the Gateway can issue grants; a browser never names a destination.
"""
import asyncio
import ipaddress
import logging
import secrets
import ssl
import time
from collections import Counter
from dataclasses import dataclass
from http import HTTPStatus

from websockets.asyncio.server import ServerConnection, serve
from websockets.exceptions import ConnectionClosed

HOST = '127.0.0.1'
PROTOCOL = 'rodecomp.stream.v1'
COOKIE = '__Host-rodecomp'
MESSAGE = 16384
HIGH, LOW = 65536, 16384
CONNECT, STALL = 3, 5
# Seconds to send a request.
REQUEST = 6
# Limits for one client address. rAthena also refuses the 11th connection within 3 seconds, but it
# sees every player at the gateway's address.
ATTEMPTS, WINDOW = 10, 3
SESSIONS = 64
CONNECTIONS = 128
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
    address: str = ''


class Client(ServerConnection):
    """A browser's connection, limited where the library is not."""
    gateway = None

    def connection_made(self, transport):
        super().connection_made(transport)
        self.peer = '' if self.gateway.proxy else self.remote_address[0]
        self.gateway.peers[self.peer] += 1
        if self.peer and self.gateway.peers[self.peer] > CONNECTIONS:
            transport.abort()

    def connection_lost(self, error):
        self.gateway.peers[self.peer] -= 1
        if not self.gateway.peers[self.peer]:
            del self.gateway.peers[self.peer]
        super().connection_lost(error)

    def data_received(self, data):
        super().data_received(data)
        # The library answers every ping, even when the browser reads none of the answers.
        if hasattr(self, 'upstream') and self.transport.get_write_buffer_size() > 4 * HIGH:
            self.transport.abort()

    async def handshake(self, *args):
        async with asyncio.timeout(REQUEST):
            await asyncio.wait([self.request_rcvd, self.connection_lost_waiter], return_when=asyncio.FIRST_COMPLETED)
        await super().handshake(*args)

    async def download(self, response, body):
        """Send a large body in parts, as fast as the browser reads it. The connection is then closed."""
        try:
            self.transport.write(response.serialize())
            body = memoryview(body)
            for start in range(0, len(body), HIGH):
                if self.connection_lost_waiter.done():
                    return
                self.transport.write(body[start:start + HIGH])
                await self.drain()
                await asyncio.sleep(0)
            self.transport.close()
            await asyncio.wait([self.connection_lost_waiter])
        except asyncio.CancelledError:
            self.transport.abort()
            raise


class Gateway:
    def __init__(self, routes, longest=300, limit=64):
        self.routes = dict(routes)
        self.longest = longest
        self.limit = limit
        self.authority = None
        if not all(isinstance(k, str) and type(v) is Route for k, v in self.routes.items()):
            raise ValueError('expected logical identity -> Route')
        self.sessions = {}
        self.attempts = Counter()
        self.window = 0
        self.proxy = False
        self.peers = Counter()

    def client(self, ws, request):
        """The browser's address, or None when the proxy does not send it. An IPv6 user has a whole /64."""
        name = ws.remote_address[0]
        if self.proxy:
            # Only the last entry was written by the proxy itself.
            name = ','.join(request.headers.get_all('X-Forwarded-For')).rpartition(',')[2].strip()
        try:
            address = ipaddress.ip_address(name)
        except ValueError:
            return None
        return str(address if address.version == 4 else ipaddress.ip_network((address, 64), strict=False))

    def issue(self, ttl=60, address=''):
        if type(ttl) is not int or not 1 <= ttl <= self.longest:
            raise ValueError('invalid lifetime')
        now = time.monotonic()
        self.sessions = {k: v for k, v in self.sessions.items() if v.expires > now}
        own = [k for k, v in self.sessions.items() if v.address == address]
        if len(own) >= SESSIONS or len(self.sessions) >= self.limit:
            # Closed pages leave idle sessions behind. The oldest one makes room, and one that never
            # connected goes first: a player is idle for a moment between two game servers.
            idle = min((k for k in (own if len(own) >= SESSIONS else self.sessions) if not self.sessions[k].busy),
                       key=lambda k: bool(self.sessions[k].phase), default=None)
            if idle is None:
                raise RuntimeError('session limit')
            del self.sessions[idle]
        token = secrets.token_urlsafe(32)
        self.sessions[token] = Session(now + ttl, address=address)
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
        self.proxy = tls is None and bool(authority)
        if self.proxy:
            timeout = None
        elif not isinstance(tls, ssl.SSLContext) or tls.protocol != ssl.PROTOCOL_TLS_SERVER:
            raise ValueError('server TLS required')
        else:
            tls.minimum_version = ssl.TLSVersion.TLSv1_2
            timeout = 5
        # Closing TLS waits this long for the browser to read the end of an answer.
        ending = {'ssl_shutdown_timeout': answer} if tls else {}
        connection = type('Client', (Client,), {'gateway': self})
        return await serve(self.handle, listen, port, ssl=tls, ssl_handshake_timeout=timeout,
                           **ending, create_connection=connection,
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
        # Only what would reach the game server counts, so another website cannot use up a player's share.
        if now >= self.window:
            self.window, self.attempts = now + WINDOW, Counter()
        address = self.client(ws, request)
        self.attempts[address] += 1
        if self.attempts[address] > ATTEMPTS:
            return deny(429)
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
            try:
                async with asyncio.timeout(STALL):
                    await ws.close(code)
            except TimeoutError:
                pass
            ws.transport.abort()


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
