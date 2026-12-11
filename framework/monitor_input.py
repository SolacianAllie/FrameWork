"""Physical headset Grip state for monitors whose PC input is masked by streaming.

Uses the same loopback input-server subscription as SteamVR's controller
visualizer. This is a websocket reader, not an OpenVR client. Physical controller state leaves
this reader; it never injects buttons or changes SteamVR bindings.

SteamVR's input server keeps sending a subscription's updates until it is cancelled
(cancel_input_state_updates, as SteamVR's own pages do): closing the websocket does not end it, and
an uncancelled one streams every controller update into a mailbox nobody reads, logged by SteamVR's
web helper each time, until SteamVR restarts (seen on the Frame, 2026-11-22: ~90 a second per
leftover subscription, headset resting). So the mailbox has one fixed name, each connection
cancels before it subscribes and before it closes, and the first one also cancels what older
FrameWork versions left under names of their own (found in SteamVR's log).
"""
import asyncio
import base64
import hashlib
import json
import os
import re
import subprocess
import time

from .cdp import WebSocket
from .visor import MAX_CHORD, pressed_buttons

# The reader's mailbox at SteamVR's input server, the same for every connection and process.
MAILBOX = 'framework_monitor_grip/frame'
LEFTOVER = re.compile(r'framework_monitor_grip/[0-9a-f]{32}')
READ_CHECK_SECONDS = 0.5
SUBSCRIPTION_STALE_SECONDS = 2.0
RETRY_SECONDS = 1.0


class MonitorGripInput:
    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.enabled = False
        self.connected = False
        self.socket = None
        self.wake = asyncio.Event()
        # Set by every controller update (the Visor's chord waits on it rather than polling).
        self.changed = asyncio.Event()
        self.chord_listener = None
        # Connections in a row that heard nothing at all (the controllers asleep): each waits
        # twice as long before trying again, up to 16 s, instead of reconnecting every 3 s.
        self.quiet = 0
        self.sequence = 0
        self.last_message = float('-inf')
        self.error = ''
        self.hands = {}
        self.required_roles = set()
        self.owners = set()

    def want(self, owner, wanted):
        """The feed runs while any owner (the monitors, the Visor) wants it."""
        (self.owners.add if wanted else self.owners.discard)(owner)
        self.set_enabled(bool(self.owners))

    def set_enabled(self, enabled):
        if self.enabled == enabled:
            return
        self.enabled = enabled
        self.hands.clear()
        self.required_roles.clear()
        self.last_message = float('-inf')
        self.wake.set()

    def ingest(self, message):
        if not isinstance(message, dict) or message.get('type') != 'update_component_states':
            return
        device = message.get('device')
        role = {'/user/hand/left': 'left', '/user/hand/right': 'right'}.get(device) if isinstance(device, str) else None
        components = message.get('components')
        if role is None or not isinstance(components, dict) or not components:
            return
        self.last_message = self.clock()
        self.changed.set()
        hand = self.hands.setdefault(role, {'known': False, 'click': False, 'value': 0.0, 'grip': False})
        for path, kind in (('/input/grip/click', 'click'), ('/input/grip/value', 'value')):
            if path not in components:
                continue
            value = components[path]
            valid = type(value) is bool if kind == 'click' else type(value) in (int, float) and 0 <= value <= 1
            if not valid:
                self.hands.pop(role, None)
                return
            hand[kind] = value
            hand['known'] = True
        hand['grip'] = hand['click'] or hand['value'] >= (0.05 if hand['grip'] else 0.10)
        for path, key in (('/input/trigger/click', 'trigger_click'), ('/input/trigger/value', 'trigger_value')):
            if path in components:
                value = components[path]
                if not (type(value) is bool if key.endswith('click') else type(value) in (int, float) and 0 <= value <= 1):
                    self.hands.pop(role, None)
                    return
                hand[key] = value
                hand['trigger_known'] = True
        hand['trigger'] = hand.get('trigger_click', False) or hand.get('trigger_value', 0) >= (0.45 if hand.get('trigger') else 0.5)
        # Every button's click, for the Visor's chord (framework/visor.py): the names held now.
        held = hand.setdefault('buttons', set())
        for path, value in components.items():
            if isinstance(path, str) and path.startswith('/input/') and path.endswith('/click') and type(value) is bool:
                name = path[7:-6]
                if '/' not in name and len(name) <= 24:
                    (held.add if value else held.discard)(name)
        for axis in ('x', 'y'):
            path = '/input/thumbstick/' + axis
            if path not in components:
                continue
            value = components[path]
            if type(value) not in (int, float) or not -1 <= value <= 1:
                self.hands.pop(role, None)
                return
            hand['stick_' + axis] = value

        if self.chord_listener:
            self.chord_listener(pressed_buttons(self.hands))

    async def capture_chord(self):
        """Read one simultaneous chord, committing the largest held combination on release."""
        if self.chord_listener:
            raise ValueError('A chord is already being recorded')
        if not self.connected or not self.hands:
            raise ValueError('Wake the Frame controllers and try again')
        result = asyncio.get_running_loop().create_future()
        ready = not pressed_buttons(self.hands)
        buttons = set()

        def sample(held):
            nonlocal ready, buttons
            if result.done():
                return
            if held is None:
                result.set_exception(ValueError('Controller connection lost. Try binding again.'))
            elif not ready:
                ready = not held
            elif len(held) > MAX_CHORD:
                result.set_exception(ValueError(f'Use up to {MAX_CHORD} buttons for a chord'))
            elif not held and buttons:
                result.set_result(sorted(buttons))
            elif buttons <= held:
                buttons = held
            elif not held <= buttons:
                result.set_exception(ValueError('Press the buttons together and release them'))

        self.chord_listener = sample
        try:
            return await asyncio.wait_for(result, 15)
        except TimeoutError:
            raise ValueError('Binding timed out. Click Bind to try again.') from None
        finally:
            self.chord_listener = None

    def snapshot(self, tracked, pointer=False, distances=None):
        self.sequence += 1
        live = self.enabled and self.connected and self.clock() - self.last_message <= 0.5
        self.required_roles = {role for role in ('left', 'right') if role in tracked}
        hands = {}
        for role in ('left', 'right'):
            if role not in tracked:
                self.hands.pop(role, None)
            state = self.hands.get(role, {})
            known = live and role in tracked and state.get('known', False)
            hands[role] = {'known': bool(known), 'grip': bool(known and state.get('grip'))}
            if pointer:
                trigger_known = bool(live and role in tracked and state.get('trigger_known'))
                hands[role].update(trigger_known=trigger_known, trigger=bool(trigger_known and state.get('trigger')),
                                   stick=[state['stick_x'], state['stick_y']] if live and role in tracked and 'stick_x' in state and 'stick_y' in state else None)
            if pointer and distances is not None:
                distance = distances.get(role)
                hands[role]['ui_distance'] = distance if live and role in tracked and type(distance) in (int, float) and 0 < distance <= 6 else None
        return {'sample_id': self.sequence, 'hands': hands}

    def status(self, tracked=()):
        age = self.clock() - self.last_message
        return {'connected': self.connected, 'enabled': self.enabled, 'error': self.error,
                'feed_live': self.enabled and self.connected and age <= 0.5,
                'age_ms': round(max(0, age) * 1000) if age != float('inf') else None,
                **self.snapshot(tracked)}

    async def connect(self):
        reader, writer = await asyncio.wait_for(asyncio.open_connection('127.0.0.1', 27062), 3)
        key = base64.b64encode(os.urandom(16)).decode('ascii')
        request = ('GET / HTTP/1.1\r\nHost: 127.0.0.1:27062\r\n'
                   'Origin: http://127.0.0.1:27062\r\nUpgrade: websocket\r\n'
                   'Connection: Upgrade\r\nSec-WebSocket-Key: ' + key +
                   '\r\nSec-WebSocket-Version: 13\r\n\r\n')
        try:
            writer.write(request.encode('ascii'))
            await writer.drain()
            header = await asyncio.wait_for(reader.readuntil(b'\r\n\r\n'), 3)
            expected = base64.b64encode(hashlib.sha1((key + '258EAFA5-E914-47DA-95CA-C5AB0DC85B11').encode()).digest())
            accepts = [line.split(b':', 1)[1].strip() for line in header.split(b'\r\n')
                       if line.lower().startswith(b'sec-websocket-accept:')]
            if len(header) > 32768 or b' 101 ' not in header.split(b'\r\n')[0] or accepts != [expected]:
                raise ConnectionError('SteamVR input websocket handshake rejected')
            return WebSocket(reader, writer)
        except BaseException:
            writer.close()
            await writer.wait_closed()
            raise

    @staticmethod
    def leftover_mailboxes(runner=subprocess.run):
        """Mailboxes older FrameWork versions subscribed under names of their own and SteamVR sent
        updates to (its web helper logs each one) since the Frame started. Cancelling one that has
        already ended does nothing, and a leftover sends only while the controllers report changes,
        so its last 20,000 lines this boot are read rather than the last minute (while leftovers
        are being sent they fill it)."""
        try:
            result = runner(['journalctl', '-b', '-n', '20000', '--no-pager', '-o', 'cat', '-t', 'vrwebhelper_main'],
                            capture_output=True, text=True, timeout=5, check=False)
        except (OSError, subprocess.SubprocessError):
            return []
        return sorted(set(LEFTOVER.findall(result.stdout or '')))[:32]

    @staticmethod
    async def subscribe(socket, request, mailbox=MAILBOX):
        """Asks the input server to start (`request`) or stop sending `mailbox` both hands' updates."""
        kind = 'request_input_state_updates' if request else 'cancel_input_state_updates'
        for role in ('left', 'right'):
            message = {'type': kind, 'device_path': '/user/hand/' + role, 'returnAddress': mailbox}
            await socket._frame(1, ('mailbox_send input_server ' + json.dumps(message)).encode())

    async def run(self):
        name = MAILBOX
        leftovers = await asyncio.to_thread(self.leftover_mailboxes)
        try:
            while True:
                if not self.enabled:
                    self.wake.clear()
                    await self.wake.wait()
                    continue
                socket = None
                receive = None
                heard = False
                try:
                    socket = await self.connect()
                    self.socket = socket
                    await socket._frame(1, ('mailbox_open ' + name).encode())
                    for old in leftovers:
                        await self.subscribe(socket, False, old)
                    leftovers = []
                    # (Cancelled first: one left by a connection that could not cancel it.)
                    await self.subscribe(socket, False, name)
                    await self.subscribe(socket, True, name)
                    self.connected = True
                    self.error = ''
                    subscribed_at = self.clock()
                    receive = asyncio.create_task(socket.recv())
                    while self.enabled:
                        done, _ = await asyncio.wait({receive}, timeout=READ_CHECK_SECONDS)
                        if done:
                            message = receive.result()
                            if message is None:
                                raise ConnectionError('SteamVR input subscription closed')
                            self.ingest(message)
                            if self.last_message >= subscribed_at:
                                heard, self.quiet = True, 0
                            receive = asyncio.create_task(socket.recv())
                        # The input_server mailbox can restart before the websocket
                        # does. Reopen a silent subscription, or request a full
                        # state again after tracking loss cleared a held modifier.
                        # Keep one read pending: cancelling recv on every timeout
                        # can split a websocket frame and corrupt the connection.
                        now = self.clock()
                        missing = any(not self.hands.get(role, {}).get('known') for role in self.required_roles)
                        stale = SUBSCRIPTION_STALE_SECONDS * 2 ** self.quiet
                        if now - subscribed_at >= stale and (
                                now - self.last_message >= SUBSCRIPTION_STALE_SECONDS or missing):
                            raise ConnectionError('SteamVR controller subscription stalled; reconnecting')
                except (OSError, ValueError, ConnectionError, TimeoutError, asyncio.IncompleteReadError) as exc:
                    self.error = str(exc)[:200] or type(exc).__name__
                    if not heard:
                        self.quiet = min(self.quiet + 1, 3)
                finally:
                    if receive:
                        receive.cancel()
                        await asyncio.gather(receive, return_exceptions=True)
                    if self.chord_listener:
                        self.chord_listener(None)
                    self.connected = False
                    self.hands.clear()
                    self.last_message = float('-inf')
                    self.socket = None
                    if socket:
                        # Closing does not end the server's subscription: it is cancelled first.
                        try:
                            await asyncio.wait_for(self.subscribe(socket, False, name), 1)
                        except (OSError, ConnectionError, TimeoutError, asyncio.CancelledError):
                            pass
                        await socket.close()
                if self.enabled:
                    await asyncio.sleep(RETRY_SECONDS)
        finally:
            self.connected = False
            self.hands.clear()
