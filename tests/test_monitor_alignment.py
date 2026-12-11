import copy
import asyncio
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from framework.screen_docking import (
    RuntimeAlignment,
    compose,
    inverse,
    validate_dock,
    panel_target,
    validate_attachments,
)
from framework.config import Store
from framework.server import FrameWork

I = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0]]


def spaces():
    remote = {
        'session': 'pc-session',
        'revision': 0,
        'still': True,
        'head': copy.deepcopy(I),
        'left': [[1, 0, 0, -0.3], [0, 1, 0, -0.4], [0, 0, 1, -0.3]],
    }
    transform = [[0, 0, 1, 2], [0, 1, 0, 0.5], [-1, 0, 0, -3]]
    local = {**remote, 'session': 'frame-session', **{k: compose(transform, remote[k]) for k in ('head', 'left')}}
    return local, remote, transform


class AlignmentTests(unittest.TestCase):
    def test_measured_origin_rotation_translation_and_stillness(self):
        local, remote, expected = spaces()
        align = RuntimeAlignment()
        self.assertIsNone(align.update(local, remote))
        self.assertIsNone(align.update(local, remote))
        self.assertEqual(align.update(local, remote), expected)
        # A fast moving hand after calibration does not move or hide the dock.
        local['left'][0][3] += 0.2
        local['still'] = remote['still'] = False
        self.assertEqual(align.update(local, remote), expected)
        # Recenter invalidates the cached transform; moving cannot recalibrate it.
        remote['revision'] = 1
        self.assertIsNone(align.update(local, remote))
        self.assertIsNone(align.transform)

    def test_disagreement_missing_tracking_and_invalid_identity_cannot_calibrate(self):
        local, remote, _ = spaces()
        align = RuntimeAlignment()
        local['left'][0][3] += 0.4
        for _ in range(4):
            self.assertIsNone(align.update(local, remote))
        local, remote, _ = spaces()
        del local['head']
        self.assertIsNone(align.update(local, remote))
        with self.assertRaises(ValueError):
            align.update(None, remote)
        local, remote, _ = spaces()
        remote['revision'] = True
        with self.assertRaises(ValueError):
            align.update(local, remote)

    def test_dock_preferences_and_rigid_inverse(self):
        self.assertEqual(validate_dock({'screen': 'monitor-0'})['side'], 'right')
        for invalid in ({'screen': 'valve.steam.gamepadui.main'}, {'side': 'behind'}, {'bar': 'unknown'}, {'pose': I}):
            with self.assertRaises(ValueError):
                validate_dock(invalid)
        _local, _remote, transform = spaces()
        self.assertEqual(compose(transform, inverse(transform)), I)


class WatchTests(unittest.IsolatedAsyncioTestCase):
    async def test_actual_ui_extents_use_session_bound_existing_poll_channel(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = FrameWork(Store(Path(tmp) / 'config.json'))
            app.store.mutate(
                lambda c: c['modules']['screens'].update(dock={'screen': 'monitor-0', 'side': 'right', 'bar': 'center'})
            )
            local, remote, _ = spaces()
            local['attachments'] = [
                {'screen': 'monitor-0', 'kind': 'panel', 'side': 'right', 'extent': 0.63},
                {'screen': 'monitor-0', 'kind': 'bar', 'side': 'top', 'extent': 0.15},
            ]
            target = {
                'id': 'monitor-0',
                'overlay_key': 'com.framework.screen.0',
                'kind': 'physical',
                'visible': True,
                'width_m': 2,
                'height_m': 1.125,
                'pixels': [1920, 1080],
                'curvature': 0,
                'attachment_support': 'flat-v1',
                'pose': I,
            }
            snapshot = {
                'schema_version': 1,
                'coordinate_space': 'steamvr.pc.standing',
                'runtime_session_id': remote['session'],
                'space_revision': 0,
                'sample_id': 1,
                'targets': [target],
            }
            calls = []
            messages = []

            def report(*args):
                calls.append(args)
                app.overlay.monitor_tracking = local
                app.overlay.monitor_tracking_at = time.monotonic()
                if args[0] == 'POST':
                    app.stop.set()
                return {
                    'snapshot': snapshot,
                    'tracking': {**remote, 'age_ms': 0},
                    'features': {'external_controls': True},
                }

            async def send(message):
                messages.append(message)
                return True

            with patch.object(app.pc, 'call', side_effect=report), patch.object(app.overlay, 'send', side_effect=send):
                await asyncio.wait_for(app.watch_monitors(), 2)
            posted = next(args[2] for args in calls if args[0] == 'POST')
            self.assertEqual(validate_attachments(posted)['attachments'], local['attachments'])
            self.assertEqual(posted['runtime_session_id'], remote['session'])
            self.assertTrue(next(m for m in reversed(messages) if m.get('target'))['target']['external_controls'])
            for change in (
                {'space_revision': True},
                {'attachments': local['attachments'] * 2},
                {'runtime_session_id': ''},
            ):
                with self.assertRaises(ValueError):
                    validate_attachments({**posted, **change})

    async def test_stopped_capture_keeps_resume_panel_and_linked_edges_use_outside_anchor(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = FrameWork(Store(Path(tmp) / 'config.json'))
            app.store.mutate(
                lambda c: c['modules']['screens'].update(dock={'screen': 'monitor-0', 'side': 'right', 'bar': 'center'})
            )
            local, remote, _ = spaces()
            a = {
                'id': 'monitor-0',
                'overlay_key': 'com.framework.screen.0',
                'kind': 'physical',
                'visible': False,
                'width_m': 2,
                'height_m': 1.125,
                'pixels': [1920, 1080],
                'curvature': 0.1,
                'attachment_support': 'cylinder-v1',
                'pose': I,
                'linked_right': 'monitor-1',
            }
            b = {
                **a,
                'id': 'monitor-1',
                'overlay_key': 'com.framework.screen.1',
                'linked_right': '',
                'linked_left': 'monitor-0',
            }
            snapshot = {
                'schema_version': 1,
                'coordinate_space': 'steamvr.pc.standing',
                'runtime_session_id': remote['session'],
                'space_revision': 0,
                'sample_id': 1,
                'targets': [a, b],
            }

            def report(*_):
                app.overlay.monitor_tracking = local
                app.overlay.monitor_tracking_at = time.monotonic()
                return {'snapshot': snapshot, 'tracking': {**remote, 'age_ms': 0}, 'streaming': False}

            messages = []

            async def send(m):
                if m['type'] == 'monitor_dock':
                    messages.append(m)
                    if m.get('target'):
                        app.stop.set()
                return True

            with patch.object(app.pc, 'call', side_effect=report), patch.object(app.overlay, 'send', side_effect=send):
                await asyncio.wait_for(app.watch_monitors(), 2)
            self.assertEqual(messages[-1]['targets'], [])
            self.assertEqual(messages[-1]['target']['id'], 'monitor-1')
            self.assertTrue(messages[-1]['target']['visible'])
            self.assertEqual(messages[-1]['bar_target']['id'], 'monitor-0')
            self.assertEqual(panel_target([a, b], 'monitor-0', 'top-center')['id'], 'monitor-0')

    async def test_slow_pc_keeps_one_request_and_invalidates_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = FrameWork(Store(Path(tmp) / 'config.json'))
            app.store.mutate(lambda conf: conf['modules']['screens'].update(dock={'screen': 'monitor-0'}))
            release = threading.Event()
            messages = []

            def blocked(*_args):
                release.wait(3)
                return {}

            async def send(message):
                if message['type'] == 'monitor_dock':
                    messages.append(message)
                    if len(messages) == 2:
                        app.stop.set()
                return True

            try:
                with (
                    patch.object(app.pc, 'call', side_effect=blocked) as call,
                    patch.object(app.overlay, 'send', side_effect=send),
                ):
                    await asyncio.wait_for(app.watch_monitors(), 2)
                    self.assertEqual(call.call_count, 1)
                self.assertTrue(all(m['target'] is None for m in messages))
                self.assertFalse(app.monitor_dock_status['ready'])
            finally:
                release.set()

    async def back_off_calls(self, answer):
        """Requests the watcher makes in 1.2 s while the PC keeps giving `answer`."""
        with tempfile.TemporaryDirectory() as tmp:
            app = FrameWork(Store(Path(tmp) / 'config.json'))

            async def send(_message):
                return True

            with (
                patch.object(app.pc, 'paired', return_value=True),
                patch.object(app.pc, 'call', side_effect=answer) as call,
                patch.object(app.overlay, 'send', side_effect=send),
            ):
                watcher = asyncio.create_task(app.watch_monitors())
                await asyncio.sleep(1.2)
                app.stop.set()
                await asyncio.wait_for(watcher, 2)
            self.assertFalse(app.monitor_dock_status['ready'])
            return call.call_count

    async def test_paired_pc_without_monitors_is_asked_once_a_second(self):
        # The PC's monitor helper is not running: no geometry. At the 10 Hz docking rate this was
        # a new TLS connection to the PC every 100 ms while nothing could be docked.
        none = {
            'available': False,
            'snapshot': None,
            'frame_attachment_ready': False,
            'reason': 'Monitor geometry is unavailable',
        }
        self.assertLessEqual(await self.back_off_calls(lambda *_: none), 2)

    async def test_unreachable_pc_is_asked_once_a_second(self):
        self.assertLessEqual(await self.back_off_calls(ConnectionError('PC companion unreachable')), 2)

    async def test_unpaired_pc_does_not_stop_docking_watcher(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = FrameWork(Store(Path(tmp) / 'config.json'))
            app.store.mutate(lambda conf: conf['modules']['screens'].update(dock={'screen': 'monitor-0'}))

            async def send(message):
                if message['type'] == 'monitor_dock':
                    app.stop.set()
                return True

            with (
                patch.object(app.pc, 'call', side_effect=LookupError('PC companion is not paired')),
                patch.object(app.overlay, 'send', side_effect=send),
            ):
                await asyncio.wait_for(app.watch_monitors(), 2)
            self.assertFalse(app.monitor_dock_status['ready'])
            self.assertIn('not paired', app.monitor_dock_status['reason'])

    async def test_curved_target_is_mapped_only_after_alignment_and_bound_to_frame_origin(self):
        with tempfile.TemporaryDirectory() as directory:
            app = FrameWork(Store(Path(directory) / 'config.json'))
            app.store.mutate(
                lambda conf: conf['modules']['screens'].update(
                    dock={'screen': 'monitor-0', 'side': 'left', 'bar': 'across'}
                )
            )
            local, remote, transform = spaces()
            target = {
                'id': 'monitor-0',
                'overlay_key': 'com.framework.screen.0',
                'kind': 'virtual',
                'visible': True,
                'width_m': 2,
                'height_m': 1.125,
                'pixels': [1920, 1080],
                'curvature': 0.2,
                'attachment_support': 'cylinder-v1',
                'pose': I,
            }
            snapshot = {
                'schema_version': 1,
                'coordinate_space': 'steamvr.pc.standing',
                'runtime_session_id': remote['session'],
                'space_revision': remote['revision'],
                'sample_id': 1,
                'targets': [target],
            }

            def report(*_args):
                app.overlay.monitor_tracking = local
                app.overlay.monitor_tracking_at = time.monotonic()
                return {'snapshot': snapshot, 'tracking': {**remote, 'age_ms': 0}}

            messages = []

            async def send(message):
                messages.append(message)
                if message.get('target'):
                    app.stop.set()
                return True

            with patch.object(app.pc, 'call', side_effect=report), patch.object(app.overlay, 'send', side_effect=send):
                import asyncio

                await asyncio.wait_for(app.watch_monitors(), 2)
            targets = [m for m in messages if m['type'] == 'monitor_dock']
            self.assertIsNone(targets[0]['target'])
            self.assertEqual(targets[-1]['target']['pose'], transform)
            self.assertEqual(targets[-1]['target']['curvature'], 0.2)
            self.assertEqual(targets[-1]['frame_session'], 'frame-session')
            self.assertEqual(targets[-1]['frame_revision'], 0)
            self.assertTrue(app.monitor_dock_status['ready'])

    async def test_dock_rpc_persists_choice_and_opens_panel_without_accepting_a_pose(self):
        with tempfile.TemporaryDirectory() as directory:
            app = FrameWork(Store(Path(directory) / 'config.json'))
            with (
                patch.object(app.overlay, 'scene', new=AsyncMock()),
                patch.object(app.overlay, 'send', new=AsyncMock()),
                patch.object(app, 'publish', new=AsyncMock()),
            ):
                result = await app.rpc(
                    'main', {'action': 'screens_dock', 'arg': {'screen': 'monitor-0', 'side': 'left', 'bar': 'right'}}
                )
                self.assertEqual(result['dock']['screen'], 'monitor-0')
                self.assertEqual(app.store.state['modules']['screens']['dock']['side'], 'left')
                app.overlay.scene.assert_awaited_once_with(opened=True)
                with self.assertRaises(ValueError):
                    await app.rpc('main', {'action': 'screens_dock', 'arg': {'screen': 'monitor-0', 'pose': I}})


class DragDockTests(unittest.IsolatedAsyncioTestCase):
    async def test_dragging_components_preserves_the_other_attachment(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = FrameWork(Store(Path(tmp) / 'config.json'))
            app.store.mutate(lambda c: c['modules']['screens'].update(dock={'screen': 'monitor-0', 'bar': 'right'}))
            with patch.object(app.overlay, 'scene', new=AsyncMock()), patch.object(app, 'publish', new=AsyncMock()):
                result = await app.rpc(
                    'main', {'action': 'screens_snap', 'arg': {'component': 'panel', 'screen': None}}
                )
                self.assertIsNone(result['dock']['screen'])
                self.assertEqual(result['dock']['bar_screen'], 'monitor-0')
                result = await app.rpc(
                    'main',
                    {'action': 'screens_snap', 'arg': {'component': 'panel', 'screen': 'monitor-1', 'side': 'left'}},
                )
                self.assertEqual(result['dock']['bar_screen'], 'monitor-0')
                result = await app.rpc(
                    'main',
                    {'action': 'screens_snap', 'arg': {'component': 'bar', 'screen': 'monitor-2', 'bar': 'center'}},
                )
                self.assertEqual(result['dock']['screen'], 'monitor-1')
                self.assertEqual(result['dock']['bar_screen'], 'monitor-2')
                result = await app.rpc('main', {'action': 'screens_snap', 'arg': {'component': 'bar', 'screen': None}})
                self.assertEqual(result['dock']['screen'], 'monitor-1')
                self.assertEqual(result['dock']['bar'], 'free')

    async def test_panel_transfers_preserve_a_bar_docked_to_steam(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = FrameWork(Store(Path(tmp) / 'config.json'))
            with patch.object(app.overlay, 'scene', new=AsyncMock()), patch.object(app, 'publish', new=AsyncMock()):
                await app.rpc(
                    'main',
                    {'action': 'screens_snap', 'arg': {'component': 'bar', 'screen': None, 'bar': 'steam-center'}},
                )
                result = await app.rpc(
                    'main',
                    {
                        'action': 'screens_snap',
                        'arg': {'component': 'panel', 'screen': 'monitor-0', 'side': 'top-left'},
                    },
                )
                self.assertEqual(result['dock']['bar'], 'steam-center')
                self.assertEqual(result['dock']['side'], 'top-left')
                result = await app.rpc(
                    'main',
                    {'action': 'screens_snap', 'arg': {'component': 'panel', 'screen': None, 'side': 'top-right'}},
                )
                self.assertEqual(result['dock']['bar'], 'steam-center')
                self.assertIsNone(result['dock']['bar_screen'])
                self.assertIsNone(result['dock']['screen'])

    async def test_discovery_supplies_drag_targets_before_any_menu_attachment(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = FrameWork(Store(Path(tmp) / 'config.json'))
            local, remote, transform = spaces()
            target = {
                'id': 'monitor-0',
                'overlay_key': 'com.framework.screen.0',
                'kind': 'virtual',
                'visible': True,
                'width_m': 2,
                'height_m': 1.125,
                'pixels': [1920, 1080],
                'curvature': 0,
                'attachment_support': 'flat-v1',
                'pose': I,
            }
            snapshot = {
                'schema_version': 1,
                'coordinate_space': 'steamvr.pc.standing',
                'runtime_session_id': remote['session'],
                'space_revision': remote['revision'],
                'sample_id': 1,
                'targets': [target],
            }

            def report(*_args):
                app.overlay.monitor_tracking = local
                app.overlay.monitor_tracking_at = time.monotonic()
                return {'snapshot': snapshot, 'tracking': {**remote, 'age_ms': 0}}

            messages = []

            async def send(message):
                messages.append(message)
                if message.get('targets'):
                    app.stop.set()

            with (
                patch.object(app.pc, 'paired', return_value=True),
                patch.object(app.pc, 'call', side_effect=report),
                patch.object(app.overlay, 'send', side_effect=send),
            ):
                await asyncio.wait_for(app.watch_monitors(), 2)
            discovered = messages[-1]
            self.assertFalse(discovered['requested'])
            self.assertFalse(discovered['bar_requested'])
            self.assertEqual(discovered['targets'][0]['pose'], transform)

    async def test_startup_watcher_runs_with_the_panel_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = FrameWork(Store(Path(tmp) / 'config.json'))
            app.overlay.open = False

            async def refresh():
                app.stop.set()

            with (
                patch.object(app.pc, 'paired', return_value=True),
                patch.object(app, 'refresh_active_frame', side_effect=refresh) as read,
            ):
                await asyncio.wait_for(app.watch_active_frame(), 1)
                read.assert_awaited_once()

    async def test_headset_library_default_runs_once_and_only_for_a_visible_pc_tab(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = FrameWork(Store(Path(tmp) / 'config.json'))
            view = {'keys': [], 'pc_tab': True, 'stream_session': 'pc-session', 'headset_tab': 17, 'visible': False}
            with (
                patch('framework.server.read_active_frame', new=AsyncMock(side_effect=lambda: dict(view))),
                patch.object(app, 'send_js', new=AsyncMock(return_value=True)) as send,
                patch.object(app.overlay, 'send', new=AsyncMock()),
            ):
                await app.refresh_active_frame()
                send.assert_not_awaited()
                view['visible'] = True
                await app.refresh_active_frame()
                await app.refresh_active_frame()
                send.assert_awaited_once_with(
                    'bar', 'Boolean(window.FrameWorkBar&&FrameWorkBar.preferHeadsetLibrary(17))', True
                )
                view['stream_session'] = 'pc-next-session'
                await app.refresh_active_frame()
                self.assertEqual(send.await_count, 2)
