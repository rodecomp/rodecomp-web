import asyncio
import ssl
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from websockets.asyncio.client import connect
from websockets.datastructures import Headers
from websockets.exceptions import InvalidStatus, ConnectionClosed
from websockets.http11 import Request
from gateway import stream as g


# Bounds a hang on a busy machine. The gateway's own limits are what the tests check.
DEADLINE = 30


class Transport(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as path:
            pem = str(Path(path) / 'cert.pem')
            key = str(Path(path) / 'key.pem')
            subprocess.run(['openssl', 'req', '-newkey', 'rsa:2048', '-nodes', '-x509', '-days', '1',
                            '-subj', '/CN=localhost', '-addext', 'subjectAltName=IP:127.0.0.1',
                            '-keyout', key, '-out', pem], check=True, capture_output=True)
            cls.tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            cls.tls.load_cert_chain(pem, key)
            cls.client = ssl.create_default_context(cafile=pem)

    async def asyncSetUp(self):
        self.connections = asyncio.Queue()
        self.tcp = await asyncio.start_server(lambda r, w: self.connections.put_nowait((r, w)), g.HOST, 0)
        self.addAsyncCleanup(self.stop, self.tcp)
        port = self.tcp.sockets[0].getsockname()[1]
        self.gateway = g.Gateway({p: g.Route(p, port) for p in ('login', 'character', 'map')})
        self.server = await self.gateway.start(self.tls)
        self.addAsyncCleanup(self.stop, self.server)
        self.host = f'{g.HOST}:{self.server.sockets[0].getsockname()[1]}'
        self.token, cookie = self.gateway.issue()
        self.cookie = cookie.split(';')[0]
        self.route = self.gateway.grant(self.token, 'login', 'login')

    async def stop(self, server):
        server.close()
        await server.wait_closed()
        while not self.connections.empty():
            self.connections.get_nowait()[1].close()

    def open(self, route=None, origin=None, cookie=None, protocol=g.PROTOCOL):
        return connect(f'wss://{self.host}/game/v1/{route or self.route}', ssl=self.client,
                       origin=origin or 'https://' + self.host, subprotocols=[protocol], open_timeout=DEADLINE,
                       additional_headers={'Cookie': cookie or self.cookie})

    async def denied(self, status, **kwargs):
        with self.assertRaises(InvalidStatus) as error:
            await self.open(**kwargs)
        self.assertEqual(error.exception.response.status_code, status)

    async def test_authorization(self):
        with self.assertRaises(ValueError):
            await self.gateway.start(None)
        for phase, identity in [('map', 'map'), ('login', 'character'), ('login', '127.0.0.1:99')]:
            with self.assertRaises(ValueError):
                self.gateway.grant(self.token, phase, identity)
        other, _ = self.gateway.issue()
        with self.assertLogs(g.log, 'INFO') as logs:
            await self.denied(403, cookie=f'{g.COOKIE}={other}')
            await self.denied(403, cookie=self.cookie + '; ' + self.cookie)
            await self.denied(403, origin='https://localhost')
            await self.denied(403, route=self.route + '?port=80')
            await self.denied(400, protocol='unsupported')
            self.assertFalse(self.gateway.attempts)
            self.gateway.attempts[g.HOST] = g.ATTEMPTS
            self.gateway.window = g.time.monotonic() + DEADLINE
            await self.denied(429)
            self.gateway.sessions[self.token].expires = 0
            await self.denied(403)
        for secret in (self.token, self.route, other):
            self.assertNotIn(secret, str(logs.output))
        self.assertTrue(self.connections.empty())

    async def test_session_limits(self):
        gateway = g.Gateway({}, limit=100)
        player, _ = gateway.issue(address='player')
        gateway.sessions[player].phase = 'login'
        for _ in range(2 * g.SESSIONS):
            gateway.issue(address='one')
        self.assertEqual(sum(s.address == 'one' for s in gateway.sessions.values()), g.SESSIONS)
        for i in range(200):
            gateway.issue(address=f'other {i}')
        self.assertEqual(len(gateway.sessions), 100)
        self.assertIn(player, gateway.sessions)
        for session in gateway.sessions.values():
            session.busy = True
        with self.assertRaises(RuntimeError):
            gateway.issue(address='late')

    async def test_proxy_address(self):
        class Peer:
            remote_address = ('127.0.0.1', 1)
        def client(*values):
            headers = Headers([('X-Forwarded-For', value) for value in values])
            return self.gateway.client(Peer, Request('/', headers))
        self.assertEqual(client('203.0.113.9'), '127.0.0.1')
        self.gateway.proxy = True
        self.assertEqual(client('198.51.100.1, 203.0.113.9'), '203.0.113.9')
        self.assertEqual(client('198.51.100.1', '203.0.113.9'), '203.0.113.9')
        self.assertEqual(client('2001:db8::1'), client('2001:db8::2'))
        self.assertIsNone(client())

    async def test_silent_request(self):
        with patch.object(g, 'REQUEST', .1):
            reader, writer = await asyncio.open_connection(*self.host.split(':'), ssl=self.client)
            writer.write(b'GET / HTTP/1.1\r\n')
            self.assertEqual(await asyncio.wait_for(reader.read(), g.REQUEST + 5), b'')
            writer.close()

    async def test_unread_answers(self):
        async with asyncio.timeout(DEADLINE), self.open() as ws:
            _, writer = await self.connections.get()
            self.addCleanup(writer.close)
            server, = self.server.connections
            with patch.object(server.transport, 'get_write_buffer_size', return_value=4 * g.HIGH + 1):
                await ws.ping()
                await ws.wait_closed()
            self.assertEqual(ws.protocol.close_code, 1006)
        while self.gateway.sessions[self.token].busy:
            await asyncio.sleep(.01)

    async def test_order_and_eof(self):
        async with asyncio.timeout(DEADLINE), self.open() as ws:
            reader, writer = await self.connections.get()
            self.addCleanup(writer.close)
            await self.denied(403)
            await ws.send([b'\x01', b'\x00'])
            await ws.send(b'\x05\x00A\x02\x00\x04\x00')
            self.assertEqual(await reader.readexactly(9), b'\x01\x00\x05\x00A\x02\x00\x04\x00')
            data = bytes(range(256)) * 129
            writer.write(data)
            writer.close()
            self.assertEqual(b''.join([part async for part in ws]), data)
            self.assertEqual(ws.protocol.close_rcvd.code, 1000)
        await self.denied(403)
        self.gateway.grant(self.token, 'character', 'character')

    async def test_phase_order(self):
        session = self.gateway.sessions[self.token]
        for current, following, allowed in [('login', 'map', False), ('character', 'login', False), ('character', 'map', True),
                                            ('map', 'character', True), ('map', 'login', False)]:
            session.phase = current
            with self.subTest(current=current, following=following):
                if allowed:
                    self.gateway.grant(self.token, following, following)
                else:
                    with self.assertRaises(ValueError):
                        self.gateway.grant(self.token, following, following)

    async def test_connect_failure(self):
        with patch.object(asyncio, 'open_connection', side_effect=ConnectionRefusedError):
            await self.denied(502)
        self.route = self.gateway.grant(self.token, 'login', 'login')
        with patch.object(g, 'CONNECT', 0):
            await self.denied(504)

    async def check_close(self, payload, expected):
        async with asyncio.timeout(DEADLINE), self.open() as ws:
            if payload is not None:
                await ws.send(payload)
            with self.assertRaises(ConnectionClosed) as error:
                await ws.recv()
            self.assertEqual(error.exception.rcvd.code, expected)

    async def test_text(self):
        await self.check_close('secret', 1003)

    async def test_oversize(self):
        await self.check_close(bytes(g.MESSAGE + 1), 1009)

    async def test_expiry(self):
        # Exercise established-session expiry, not a race against the TLS handshake.
        original = self.gateway.handle
        async def expire(ws):
            self.gateway.sessions[self.token].expires = g.time.monotonic()
            await original(ws)
        self.server.close()
        await self.server.wait_closed()
        with patch.object(self.gateway, 'handle', expire):
            self.server = await self.gateway.start(self.tls)
        self.addAsyncCleanup(self.stop, self.server)
        self.host = f'{g.HOST}:{self.server.sockets[0].getsockname()[1]}'
        await self.check_close(None, 1008)

    async def test_slow_peer(self):
        async def stalled(_):
            await asyncio.Event().wait()
        async with self.open() as ws:
            with patch.object(asyncio.StreamWriter, 'drain', stalled), patch.object(g, 'STALL', .02):
                await ws.send(b'x')
                with self.assertRaises(ConnectionClosed) as error:
                    await asyncio.wait_for(ws.recv(), DEADLINE)
                self.assertEqual(error.exception.rcvd.code, 1013)
