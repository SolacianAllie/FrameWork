import asyncio
import base64
import copy
import hashlib
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from framework.config import Store
from framework.monitor_input import MonitorGripInput

_real_leftovers = MonitorGripInput.leftover_mailboxes  # (before setUpModule replaces it)
from framework.screen_docking import validate_attachments
from framework.server import FrameWork


def setUpModule():
    # The reader's search of SteamVR's log for older subscriptions: none, without running journalctl.
    patcher = patch.object(MonitorGripInput, 'leftover_mailboxes', staticmethod(lambda runner=None: []))
    patcher.start()
    unittest.addModuleCleanup(patcher.stop)


def event(**components):
    return {'type': 'update_component_states', 'device': '/user/hand/right', 'components': components}


class GripSourceTests(unittest.TestCase):
    def setUp(self):
        self.now = 100.0
        self.source = MonitorGripInput(clock=lambda: self.now)
        self.source.set_enabled(True)
        self.source.connected = True

    def test_physical_click_and_partial_squeeze_updates_release_correctly(self):
        source = self.source
        source.ingest(event(**{'/input/grip/click': False, '/input/grip/value': 0}))
        self.assertFalse(source.snapshot({'right'})['hands']['right']['grip'])
        source.ingest(event(**{'/input/grip/value': 0.396728754}))
        self.assertTrue(source.snapshot({'right'})['hands']['right']['grip'])
        source.ingest(event(**{'/input/grip/value': 0.06}))
        self.assertTrue(source.snapshot({'right'})['hands']['right']['grip'])
        source.ingest(event(**{'/input/grip/click': True, '/input/grip/value': 1}))
        source.ingest(event(**{'/input/grip/click': False}))
        self.assertTrue(source.snapshot({'right'})['hands']['right']['grip'])
        source.ingest(event(**{'/input/grip/value': 0}))
        self.assertFalse(source.snapshot({'right'})['hands']['right']['grip'])

    def test_held_input_stays_live_on_device_updates_and_expires_on_feed_loss(self):
        self.source.ingest(event(**{'/input/grip/click': True}))
        for _ in range(30):
            self.now += 0.2
            self.source.ingest(event(**{'/input/capsense/grip': 0.4}))
            self.assertTrue(self.source.snapshot({'right'})['hands']['right']['grip'])
        self.now += 0.501
        self.assertFalse(self.source.snapshot({'right'})['hands']['right']['known'])

    def test_tracking_loss_disconnect_and_disable_clear_the_modifier(self):
        for action in ('tracking', 'disconnect', 'disable'):
            self.source.set_enabled(True)
            self.source.connected = True
            self.source.ingest(event(**{'/input/grip/click': True}))
            if action == 'tracking':
                state = self.source.snapshot({})
            else:
                if action == 'disconnect':
                    self.source.connected = False
                else:
                    self.source.set_enabled(False)
                state = self.source.snapshot({'right'})
            self.assertFalse(state['hands']['right']['known'])
            self.assertFalse(state['hands']['right']['grip'])
        self.assertFalse(self.source.snapshot({'right'})['hands']['left']['grip'])

    def test_capsense_and_trigger_do_not_enable_rotation_and_bad_values_are_rejected(self):
        for values in (
            {'/input/capsense/grip': 1},
            {'/input/trigger/click': True},
            {'/input/grip/value': float('nan')},
            {'/input/grip/value': True},
            {'/input/grip/value': -1},
            {'/input/grip/click': 1},
        ):
            self.source.ingest(event(**values))
            self.assertFalse(self.source.snapshot({'right'})['hands']['right']['grip'])
        self.source.ingest({'type': 'update_component_states', 'device': [], 'components': {'x': 1}})

    def test_packet_schema_and_sequence_are_bounded_and_role_specific(self):
        self.source.ingest(event(**{'/input/grip/click': True}))
        packet = {
            'runtime_session_id': 'pc-session',
            'space_revision': 0,
            'attachments': [],
            'controller_input': {
                'frame_session': 'frame-session',
                'pc_clock_ms': 1000,
                **self.source.snapshot({'right'}),
            },
        }
        self.assertEqual(validate_attachments(packet), packet)
        self.assertFalse(packet['controller_input']['hands']['left']['known'])
        self.assertTrue(packet['controller_input']['hands']['right']['grip'])
        for key, value in (
            ('sample_id', True),
            ('pc_clock_ms', -1),
            ('frame_session', ''),
            ('hands', {'right': {'known': True, 'grip': True}}),
        ):
            bad = copy.deepcopy(packet)
            bad['controller_input'][key] = value
            with self.assertRaises(ValueError):
                validate_attachments(bad)
        bad = copy.deepcopy(packet)
        bad['controller_input']['hands']['right'] = {'known': False, 'grip': True}
        with self.assertRaises(ValueError):
            validate_attachments(bad)

    def test_trigger_drag_joystick_and_ui_occlusion_share_fresh_role_sample(self):
        self.source.ingest(
            event(**{'/input/trigger/value': 0.8, '/input/thumbstick/x': 0.25, '/input/thumbstick/y': -0.75})
        )
        state = self.source.snapshot({'right'}, pointer=True, distances={'right': 1.25})
        hand = state['hands']['right']
        self.assertTrue(hand['trigger_known'] and hand['trigger'])
        self.assertFalse(hand['grip'])
        self.assertEqual(hand['stick'], [0.25, -0.75])
        self.assertEqual(hand['ui_distance'], 1.25)
        packet = {
            'runtime_session_id': 'pc-session',
            'space_revision': 0,
            'attachments': [],
            'controller_input': {'frame_session': 'frame-session', 'pc_clock_ms': 1000, **state},
        }
        self.assertEqual(validate_attachments(packet), packet)
        self.source.ingest(event(**{'/input/trigger/value': 0.46}))
        self.assertTrue(self.source.snapshot({'right'}, pointer=True)['hands']['right']['trigger'])
        self.source.ingest(event(**{'/input/trigger/value': 0}))
        self.assertFalse(self.source.snapshot({'right'}, pointer=True)['hands']['right']['trigger'])
        for field, value in (('trigger', 1), ('stick', [float('nan'), 0]), ('ui_distance', -1)):
            bad = copy.deepcopy(packet)
            bad['controller_input']['hands']['right'][field] = value
            with self.assertRaises(ValueError):
                validate_attachments(bad)
        self.now += 0.501
        hand = self.source.snapshot({'right'}, pointer=True, distances={'right': 1.25})['hands']['right']
        self.assertFalse(hand['trigger_known'])
        self.assertIsNone(hand['stick'])
        self.assertIsNone(hand['ui_distance'])


class GripBridgeTests(unittest.IsolatedAsyncioTestCase):
    async def test_reader_recovers_silent_mailbox_without_socket_disconnect(self):
        await self._recover_subscription('silent')

    async def test_reader_recovers_held_grip_after_tracking_clears_cached_state(self):
        await self._recover_subscription('tracking')

    async def test_reader_reconnects_on_clean_websocket_eof(self):
        await self._recover_subscription('eof')

    async def _recover_subscription(self, mode):
        class Socket:
            writer = type('Writer', (), {'close': lambda self: None})()

            def __init__(self):
                self.queue = asyncio.Queue()
                self.closed = False
                self.reads = 0
                self.cancelled = 0

            async def _frame(self, *_):
                pass

            async def recv(self):
                self.reads += 1
                try:
                    return await self.queue.get()
                except asyncio.CancelledError:
                    self.cancelled += 1
                    raise

            async def close(self):
                self.closed = True

        now = [0.0]
        source = MonitorGripInput(clock=lambda: now[0])
        source.set_enabled(True)
        first, second = Socket(), Socket()
        second.queue.put_nowait(event(**{'/input/grip/click': True, '/input/grip/value': 1}))

        async def until(predicate):
            async with asyncio.timeout(1):
                while not predicate():
                    await asyncio.sleep(0.001)

        with (
            patch.object(source, 'connect', new=AsyncMock(side_effect=[first, second])) as connect,
            patch('framework.monitor_input.READ_CHECK_SECONDS', 0.005),
            patch('framework.monitor_input.RETRY_SECONDS', 0.001),
        ):
            task = asyncio.create_task(source.run())
            try:
                await until(lambda: first.reads > 0)
                if mode == 'tracking':
                    first.queue.put_nowait(event(**{'/input/grip/click': True}))
                    await until(lambda: source.hands.get('right', {}).get('grip'))
                    source.snapshot({})
                    self.assertFalse(source.snapshot({'right'})['hands']['right']['known'])
                    # Capsense updates keep the socket/feed live, but cannot
                    # reconstruct the Grip state erased during tracking loss.
                    now[0] = 3
                    first.queue.put_nowait(event(**{'/input/capsense/grip': 0.4}))
                elif mode == 'eof':
                    first.queue.put_nowait(None)
                else:
                    now[0] = 3
                await until(lambda: connect.await_count == 2 and source.hands.get('right', {}).get('grip'))
                self.assertTrue(first.closed)
                self.assertTrue(source.snapshot({'right'})['hands']['right']['grip'])
                self.assertTrue(source.status({'right'})['feed_live'])
            finally:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
            self.assertTrue(second.closed)
            self.assertEqual(second.cancelled, 1)

    async def test_reader_backs_off_while_the_controllers_say_nothing(self):
        # Controllers asleep: a connection that hears nothing waits twice as long before the next
        # (2 s, 4 s, 8 s...), not a new connection every few seconds all day; one that hears
        # something brings back the quick check.
        class Socket:
            writer = type('Writer', (), {'close': lambda self: None})()

            def __init__(self):
                self.queue = asyncio.Queue()

            async def _frame(self, *_):
                pass

            async def recv(self):
                return await self.queue.get()

            async def close(self):
                pass

        now = [0.0]
        source = MonitorGripInput(clock=lambda: now[0])
        source.set_enabled(True)
        sockets = [Socket() for _ in range(4)]

        async def settle():
            await asyncio.sleep(0.03)

        with (
            patch.object(source, 'connect', new=AsyncMock(side_effect=sockets)) as connect,
            patch('framework.monitor_input.READ_CHECK_SECONDS', 0.005),
            patch('framework.monitor_input.RETRY_SECONDS', 0.001),
        ):
            task = asyncio.create_task(source.run())
            try:
                await settle()
                self.assertEqual(connect.await_count, 1)
                now[0] = 2.1
                await settle()
                self.assertEqual(
                    (connect.await_count, source.quiet), (2, 1), 'heard nothing: tries again, then waits longer'
                )
                now[0] = 5.0
                await settle()
                self.assertEqual(connect.await_count, 2, 'still inside the longer wait')
                now[0] = 6.2
                await settle()
                self.assertEqual((connect.await_count, source.quiet), (3, 2))
                sockets[2].queue.put_nowait(event(**{'/input/grip/click': False}))
                await settle()
                self.assertEqual(source.quiet, 0, 'a controller spoke: back to the quick check')
            finally:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)

    async def test_reader_keeps_a_single_pending_read_and_healthy_held_state(self):
        class Socket:
            writer = type('Writer', (), {'close': lambda self: None})()

            def __init__(self):
                self.queue = asyncio.Queue()
                self.reads = 0

            async def _frame(self, *_):
                pass

            async def recv(self):
                self.reads += 1
                return await self.queue.get()

            async def close(self):
                pass

        now = [0.0]
        source = MonitorGripInput(clock=lambda: now[0])
        source.set_enabled(True)
        socket = Socket()
        socket.queue.put_nowait(event(**{'/input/grip/click': True}))
        with (
            patch.object(source, 'connect', new=AsyncMock(return_value=socket)) as connect,
            patch('framework.monitor_input.READ_CHECK_SECONDS', 0.005),
        ):
            task = asyncio.create_task(source.run())
            try:
                async with asyncio.timeout(1):
                    while not source.hands.get('right', {}).get('grip'):
                        await asyncio.sleep(0.001)
                source.snapshot({'right'})
                now[0] = 3
                socket.queue.put_nowait(event(**{'/input/capsense/grip': 0.4}))
                await asyncio.sleep(0.03)
                self.assertEqual(connect.await_count, 1)
                self.assertEqual(socket.reads, 3)
                self.assertTrue(source.snapshot({'right'})['hands']['right']['grip'])
            finally:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)

    async def test_header_button_closes_same_monitor_group_and_opens_other_targets(self):
        for opened, docked, linked in (
            (True, 'monitor-0', False),
            (True, 'monitor-1', True),
            (False, 'monitor-0', False),
            (False, None, False),
            (True, 'monitor-1', False),
        ):
            with tempfile.TemporaryDirectory() as tmp:
                app = FrameWork(Store(Path(tmp) / 'layout.json'))
                app.store.mutate(
                    lambda c: c['modules']['screens'].update(
                        dock={'screen': docked, 'side': 'right', 'bar': 'free', 'bar_screen': None}
                    )
                )
                app.overlay.open = opened
                app.monitor_header_request = ('pc-session', 0)
                matrix = [[1, 0, 0, 0], [0, 1, 0, 1.5], [0, 0, 1, -1]]
                local = {'session': 'frame-session', 'revision': 0, 'head': matrix, 'right': matrix}
                remote = {'session': 'pc-session', 'revision': 0, 'head': matrix, 'right': matrix, 'age_ms': 0}
                targets = [
                    {
                        'id': f'monitor-{i}',
                        'overlay_key': f'com.framework.screen.{i}',
                        'kind': 'virtual',
                        'visible': True,
                        'width_m': 2,
                        'height_m': 1.125,
                        'pixels': [1920, 1080],
                        'curvature': 0,
                        'attachment_support': 'flat-v1',
                        'pose': matrix,
                    }
                    for i in range(2)
                ]
                if linked:
                    targets[0]['linked_right'] = 'monitor-1'
                    targets[1]['linked_left'] = 'monitor-0'
                snapshot = {
                    'schema_version': 1,
                    'coordinate_space': 'steamvr.pc.standing',
                    'runtime_session_id': 'pc-session',
                    'space_revision': 0,
                    'sample_id': 1,
                    'targets': targets,
                }

                def reply(*_):
                    app.overlay.monitor_tracking = local
                    app.overlay.monitor_tracking_at = time.monotonic()
                    return {
                        'snapshot': snapshot,
                        'tracking': remote,
                        'framework_request': {'id': 1, 'screen': 'monitor-0'},
                    }

                async def scene(**kw):
                    app.stop.set()
                    return {'open': kw['opened']}

                with (
                    patch.object(app.pc, 'paired', return_value=True),
                    patch.object(app.pc, 'call', side_effect=reply),
                    patch.object(app.overlay, 'send', new=AsyncMock()) as sent,
                    patch.object(app.overlay, 'scene', side_effect=scene) as toggle,
                    patch.object(app, 'rpc', new=AsyncMock()) as rpc,
                    patch.object(MonitorGripInput, 'run', new=AsyncMock()),
                ):
                    await asyncio.wait_for(app.watch_monitors(), 2)
                same = docked == 'monitor-0' or (linked and docked == 'monitor-1')
                toggle.assert_awaited_once_with(opened=not opened if same else True)
                sent.assert_any_await({'type': 'cue', 'kind': 'tab' if (not opened if same else True) else 'close'})
                if same:
                    rpc.assert_not_awaited()
                else:
                    rpc.assert_awaited_once_with(
                        'main',
                        {
                            'action': 'screens_snap',
                            'arg': {'component': 'panel', 'screen': 'monitor-0', 'side': 'right'},
                        },
                    )

    async def test_fixed_loopback_websocket_handshake_validates_signature(self):
        for valid in (True, False):
            reader = asyncio.StreamReader()

            class Writer:
                closed = False

                def write(self, data):
                    if not data.startswith(b'GET '):
                        return
                    key = next(
                        line.split(b':', 1)[1].strip()
                        for line in data.split(b'\r\n')
                        if line.startswith(b'Sec-WebSocket-Key:')
                    )
                    signature = base64.b64encode(hashlib.sha1(key + b'258EAFA5-E914-47DA-95CA-C5AB0DC85B11').digest())
                    if not valid:
                        signature = b'wrong'
                    reader.feed_data(
                        b'HTTP/1.1 101 Switching Protocols\r\nSec-WebSocket-Accept: ' + signature + b'\r\n\r\n'
                    )

                async def drain(self):
                    pass

                def close(self):
                    self.closed = True

                async def wait_closed(self):
                    pass

            writer = Writer()
            source = MonitorGripInput()
            with patch(
                'framework.monitor_input.asyncio.open_connection', new=AsyncMock(return_value=(reader, writer))
            ) as connect:
                if valid:
                    socket = await source.connect()
                    await socket.close()
                else:
                    with self.assertRaises(ConnectionError):
                        await source.connect()
                connect.assert_awaited_once_with('127.0.0.1', 27062)
            self.assertTrue(writer.closed)

    async def test_grip_is_forwarded_before_geometry_alignment_without_synthesizing_trigger(self):
        await self._exercise_bridge()

    async def test_release_is_sampled_before_send_instead_of_one_poll_late(self):
        await self._exercise_bridge(release=True)

    async def _exercise_bridge(self, release=False):
        with tempfile.TemporaryDirectory() as tmp:
            app = FrameWork(Store(Path(tmp) / 'layout.json'))
            matrix = [[1, 0, 0, 0], [0, 1, 0, 1.5], [0, 0, 1, -1]]
            local = {'session': 'frame-session', 'revision': 1, 'head': matrix, 'right': matrix, 'still': False}
            remote = {
                'session': 'pc-session',
                'revision': 0,
                'head': matrix,
                'right': matrix,
                'age_ms': 0,
                'still': False,
            }
            snapshot = {
                'schema_version': 1,
                'coordinate_space': 'steamvr.pc.standing',
                'runtime_session_id': 'pc-session',
                'space_revision': 0,
                'sample_id': 1,
                'targets': [],
            }
            snapshot['targets'] = [
                {
                    'id': 'monitor-0',
                    'overlay_key': 'com.framework.screen.0',
                    'kind': 'physical',
                    'visible': True,
                    'width_m': 2,
                    'height_m': 1.125,
                    'pixels': [1920, 1080],
                    'curvature': 0,
                    'attachment_support': 'flat-v1',
                    'pose': matrix,
                }
            ]
            posted = []

            def report(method, path, *body):
                app.overlay.monitor_tracking = local
                app.overlay.monitor_tracking_at = time.monotonic()
                source = app.monitor_grip
                source.connected = True
                source.ingest(event(**{'/input/grip/click': True}))
                if method == 'POST':
                    posted.append(body[0])
                    app.stop.set()
                return {
                    'snapshot': snapshot,
                    'tracking': remote,
                    'features': {'headset_grip': True},
                    'input_clock_ms': 1234,
                }

            async def send(message):
                if release and message.get('type') == 'monitor_dock':
                    app.monitor_grip.ingest(event(**{'/input/grip/click': False, '/input/grip/value': 0}))
                return True

            with (
                patch.object(app.pc, 'paired', return_value=True),
                patch.object(app.pc, 'call', side_effect=report),
                patch.object(app.overlay, 'send', side_effect=send),
                patch.object(MonitorGripInput, 'run', new=AsyncMock()),
            ):
                await asyncio.wait_for(app.watch_monitors(), 2)
            self.assertEqual(len(posted), 1)
            value = validate_attachments(posted[0])
            self.assertEqual(value['attachments'], [])
            self.assertEqual(value['controller_input']['pc_clock_ms'], 1234)
            self.assertEqual(value['controller_input']['hands']['right']['grip'], not release)
            self.assertFalse(app.monitor_grip.enabled)

    async def test_reader_unregisters_by_closing_and_clears_state_on_cancel(self):
        class Writer:
            def close(self):
                pass

        class Socket:
            writer = Writer()

            def __init__(self):
                self.sent = []
                self.once = False
                self.wait = asyncio.Event()
                self.closed = False

            async def _frame(self, opcode, data):
                self.sent.append(data.decode())

            async def recv(self):
                if not self.once:
                    self.once = True
                    return event(**{'/input/grip/click': True})
                self.wait.set()
                await asyncio.Future()

            async def close(self):
                self.closed = True

        source = MonitorGripInput()
        socket = Socket()
        source.set_enabled(True)
        with patch.object(source, 'connect', new=AsyncMock(return_value=socket)):
            task = asyncio.create_task(source.run())
            await asyncio.wait_for(socket.wait.wait(), 1)
            self.assertTrue(source.snapshot({'right'})['hands']['right']['grip'])
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        self.assertTrue(socket.closed)
        self.assertFalse(source.connected)
        self.assertFalse(source.hands)
        self.assertEqual(sum('request_input_state_updates' in s for s in socket.sent), 2)
        # SteamVR keeps sending until a subscription is cancelled (closing does not end it): the
        # reader cancels its fixed mailbox's subscriptions before it subscribes and before it closes.
        kinds = [s.split('"type": "')[1].split('"')[0] for s in socket.sent if s.startswith('mailbox_send')]
        self.assertEqual(
            kinds,
            ['cancel_input_state_updates'] * 2
            + ['request_input_state_updates'] * 2
            + ['cancel_input_state_updates'] * 2,
        )
        self.assertTrue(all('framework_monitor_grip/frame' in s for s in socket.sent))

    async def test_reader_cancels_older_versions_leftover_subscriptions_once(self):
        old = 'framework_monitor_grip/' + 'ab' * 16

        class Socket:
            writer = type('Writer', (), {'close': lambda self: None})()

            def __init__(self):
                self.sent = []

            async def _frame(self, opcode, data):
                self.sent.append(data.decode())

            async def recv(self):
                return None  # (closed at once: the reader connects again)

            async def close(self):
                pass

        sockets = [Socket(), Socket()]
        source = MonitorGripInput()
        source.set_enabled(True)
        with (
            patch.object(MonitorGripInput, 'leftover_mailboxes', staticmethod(lambda runner=None: [old])),
            patch.object(source, 'connect', new=AsyncMock(side_effect=sockets + [asyncio.CancelledError()])),
            patch('framework.monitor_input.RETRY_SECONDS', 0.001),
        ):
            await asyncio.gather(source.run(), return_exceptions=True)
        self.assertEqual(sum(old in s and 'cancel_input_state_updates' in s for s in sockets[0].sent), 2)
        self.assertFalse(any(old in s for s in sockets[1].sent))

    def test_leftover_mailboxes_come_from_steamvrs_log(self):
        one, two = 'framework_monitor_grip/' + '1f' * 16, 'framework_monitor_grip/' + '7c' * 16
        log = ''.join(
            f'[Info] - Unhandled message of type update_component_states was sent to {name}, but there '
            'was nothing to start\n'
            for name in (one, two, one, 'framework_monitor_grip/frame')
        )
        calls = []

        def runner(command, **_):
            calls.append(command)
            return type('Result', (), {'stdout': log})()

        self.assertEqual(_real_leftovers(runner), [one, two])
        self.assertIn('vrwebhelper_main', calls[0])

        def missing(*_, **__):
            raise FileNotFoundError('journalctl')

        self.assertEqual(_real_leftovers(missing), [])


class MonitorRequestWaitTest(unittest.TestCase):
    def test_monitor_requests_are_awaited_without_shield(self):
        # Python logs a shielded task's failure after its waiter timed out as an unhandled
        # traceback (seen on the Frame whenever the PC was unreachable): the monitor watcher waits
        # with asyncio.wait and reads the result itself.
        source = (Path(__file__).resolve().parents[1] / 'framework' / 'monitor_dock.py').read_text()
        self.assertNotIn('asyncio.shield(', source)
        body = source[source.index('    async def _monitor_answer(self') :]
        body = body[: body.index('\n    def ', 10)]
        self.assertIn('done, _ = await asyncio.wait({poll.pending}, timeout=ANSWER_WAIT)', body)
        self.assertIn('return poll.pending.result()', body)
