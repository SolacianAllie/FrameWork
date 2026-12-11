"""Loopback-only simulated CDP protocol test; never binds Steam's real 8080 port."""
import asyncio
import base64
import hashlib
import json
import struct
import unittest
from unittest.mock import patch

from framework.cdp import WebSocket, pages


class CDPTransportTests(unittest.IsolatedAsyncioTestCase):
    async def test_http_discovery_websocket_handshake_and_masked_eval(self):
        frames = []

        async def handler(reader, writer):
            try:
                request = await reader.readuntil(b'\r\n\r\n')
                if request.startswith(b'GET /json/list '):
                    host = next(line.split(b':', 1)[1].strip() for line in request.split(b'\r\n')
                                if line.lower().startswith(b'host:'))
                    self.assertEqual(host, b'127.0.0.1:8080')
                    data = json.dumps([{'url': 'https://steam.local/?vrOverlayKey=valve.steam.gamepadui.bar',
                                        'type': 'page',
                                        'webSocketDebuggerUrl': f'ws://{host.decode()}/devtools/page/mock'}]).encode()
                    writer.write(b'HTTP/1.1 200 OK\r\nContent-Length: ' + str(len(data)).encode() +
                                 b'\r\nConnection: close\r\n\r\n' + data)
                    await writer.drain()
                    return
                key = next(line.split(b':', 1)[1].strip() for line in request.split(b'\r\n')
                           if line.lower().startswith(b'sec-websocket-key:'))
                accept = base64.b64encode(hashlib.sha1(key + b'258EAFA5-E914-47DA-95CA-C5AB0DC85B11').digest())
                writer.write(b'HTTP/1.1 101 Switching Protocols\r\n'
                             b'Upgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: '
                             + accept + b'\r\n\r\n')
                await writer.drain()
                h = await reader.readexactly(2)
                self.assertTrue(h[1] & 0x80, 'Client frames must be masked')
                n = h[1] & 127
                if n == 126:
                    n = struct.unpack('!H', await reader.readexactly(2))[0]
                elif n == 127:
                    n = struct.unpack('!Q', await reader.readexactly(8))[0]
                mask = await reader.readexactly(4)
                payload = await reader.readexactly(n)
                data = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
                frames.append(json.loads(data))
                message = json.dumps({'id': 1, 'result': {'result': {'value': 'ready'}}}).encode()
                writer.write(bytes([0x81, len(message)]) + message)
                await writer.drain()
                # Close after emitting answer; client may send a close frame.
                await asyncio.sleep(.05)
            finally:
                writer.close()
                try:
                    await writer.wait_closed()
                except ConnectionError:
                    pass

        server = await asyncio.start_server(handler, '127.0.0.1', 0)
        port = server.sockets[0].getsockname()[1]
        original = asyncio.open_connection

        async def redirect(host, requested_port, *a, **k):
            self.assertEqual(host, '127.0.0.1')
            self.assertEqual(requested_port, 8080)
            return await original('127.0.0.1', port, *a, **k)
        try:
            with patch('asyncio.open_connection', new=redirect):
                discovered = await pages()
                self.assertEqual(len(discovered), 1)
                ws = await WebSocket.connect_discovered(discovered[0]['webSocketDebuggerUrl'])
                await ws.send({'id': 1, 'method': 'Runtime.evaluate',
                               'params': {'expression': 'typeof window.FrameWorkBar'}})
                response = await ws.recv()
                self.assertEqual(response['result']['result']['value'], 'ready')
                await ws.close()
            self.assertEqual(frames[0]['method'], 'Runtime.evaluate')
        finally:
            server.close()
            await server.wait_closed()
