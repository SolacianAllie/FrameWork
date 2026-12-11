"""Monitor geometry follows its source pose and never treats PC/Frame origins as equal."""

import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from framework.config import Store
from framework.screen_docking import SPACE, attachment_poses, validate_snapshot, validate_dock
from framework.server import FrameWork


def snapshot():
    return {
        'schema_version': 1,
        'coordinate_space': SPACE,
        'runtime_session_id': 'runtime-session-1',
        'space_revision': 0,
        'sample_id': 1,
        'targets': [
            {
                'id': 'monitor-0',
                'overlay_key': 'com.framework.screen.0',
                'kind': 'physical',
                'visible': True,
                'attachment_support': 'flat-v1',
                'curvature': 0,
                'width_m': 2,
                'height_m': 1.125,
                'pixels': [1920, 1080],
                'pose': [[1, 0, 0, 0], [0, 1, 0, 1.4], [0, 0, 1, -1.5]],
            }
        ],
    }


class DockingTests(unittest.TestCase):
    def test_panel_feedback_is_optional_and_validated(self):
        from framework.screen_docking import validate_attachments

        base = {'runtime_session_id': 'runtime-session-1', 'space_revision': 0, 'attachments': []}
        for panel in ({'open': True, 'screen': 'monitor-0'}, {'open': False, 'screen': None}):
            self.assertEqual(validate_attachments({**base, 'panel': panel})['panel'], panel)
        for panel in ({'open': 1, 'screen': 'monitor-0'}, {'open': True, 'screen': 'wrong'}, {'open': False}):
            with self.assertRaises(ValueError):
                validate_attachments({**base, 'panel': panel})

    def test_bracer_dock_points_are_validated(self):
        from framework.screen_docking import validate_attachments, validate_bracer_spots

        pose = [1, 0, 0, 0, 0, 1, 0, 0.123456, 0, 0, 1, 0]
        spots = {
            'left': [{'spot': 'panel', 'base': True, 'pose': pose}, {'spot': 'outer', 'base': False, 'pose': pose}]
        }
        clean = validate_bracer_spots(spots)
        self.assertEqual(clean['left'][0]['pose'][7], 0.1235, 'rounded for the PC')
        base = {'runtime_session_id': 'runtime-session-1', 'space_revision': 0, 'attachments': []}
        self.assertEqual(validate_attachments({**base, 'bracers': spots})['bracers'], clean)
        self.assertEqual(validate_bracer_spots(None), {})
        for bad in (
            {'hip': []},
            {'left': []},
            {'left': [{'spot': 'panel', 'base': True, 'pose': pose[:11]}]},
            {'left': [{'spot': 'elbow', 'base': True, 'pose': pose}]},
            {'left': [{'spot': 'panel', 'base': 1, 'pose': pose}]},
            {'left': [{'spot': 'panel', 'base': True, 'pose': pose}, {'spot': 'panel', 'base': True, 'pose': pose}]},
            {'left': [{'spot': 'panel', 'base': True, 'pose': [*pose[:3], float('nan'), *pose[4:]]}]},
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                validate_bracer_spots(bad)

    def poses(self, value, **kwargs):
        return attachment_poses(value, 'monitor-0', panel_width=0.6, bar_width=2, bar_height=0.1, **kwargs)

    def test_panel_top_and_independent_steam_bar_preferences_validate(self):
        self.assertEqual(
            validate_dock({'screen': 'monitor-0', 'side': 'top-center', 'bar': 'steam-right'})['bar'], 'steam-right'
        )
        from framework.overlay import valid_placement, DEFAULT_PLACEMENT

        self.assertEqual(valid_placement({**DEFAULT_PLACEMENT, 'top': 2})['top'], 2)
        for value in (True, 3, 'left'):
            self.assertIsNone(valid_placement({**DEFAULT_PLACEMENT, 'top': value}))

    def test_panel_beside_screen_and_command_bar_above_it(self):
        value = self.poses(snapshot())
        self.assertAlmostEqual(value['panel']['pose'][0][3], 1.32)
        self.assertAlmostEqual(value['panel']['height_m'], 1.125)
        self.assertAlmostEqual(value['command_bar']['pose'][1][3], 2.0325)
        self.assertEqual(value['runtime_session_id'], 'runtime-session-1')
        self.assertEqual(value['space_revision'], 0)
        left = self.poses(snapshot(), side='left')
        self.assertAlmostEqual(left['panel']['pose'][0][3], -1.32)

    def test_moved_rotated_monitor_carries_both_attachments(self):
        value = snapshot()
        value['targets'][0]['pose'] = [[0, 0, 1, 2], [0, 1, 0, 1.4], [-1, 0, 0, -1.5]]
        poses = self.poses(value)
        self.assertAlmostEqual(poses['panel']['pose'][0][3], 2)
        self.assertAlmostEqual(poses['panel']['pose'][2][3], -2.82)
        self.assertAlmostEqual(poses['command_bar']['pose'][0][3], 2)
        self.assertEqual([row[:3] for row in poses['panel']['pose']], [[0, 0, 1], [0, 1, 0], [-1, 0, 0]])

    def test_different_runtime_spaces_require_explicit_mapping(self):
        with self.assertRaisesRegex(ValueError, 'PC-to-Frame transform'):
            self.poses(snapshot(), coordinate_space='steamvr.frame.standing')
        value = snapshot()
        value['coordinate_space'] = 'steamvr.frame.standing'
        with self.assertRaisesRegex(ValueError, 'PC standing'):
            validate_snapshot(value)

    def test_missing_hidden_and_invalid_targets_never_attach(self):
        for change in ('missing', 'hidden'):
            value = snapshot()
            if change == 'missing':
                value['targets'] = []
            else:
                value['targets'][0]['visible'] = False
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, 'hidden or unavailable'):
                self.poses(value)
        with self.assertRaises(ValueError):
            self.poses(snapshot(), gap=-0.01)

    def test_finite_dimensions_aspect_rotation_identity_and_version_are_validated(self):
        variants = []
        for field, bad in (
            ('width_m', float('nan')),
            ('height_m', 3),
            ('visible', 1),
            ('curvature', 0.4),
            ('overlay_key', 'valve.steam.gamepadui.main'),
            ('kind', 'arbitrary'),
            ('pixels', [True, 1080]),
            ('pose', [[1, 0, 0, 0]]),
            ('pose', [[-1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0]]),
            ('pose', [[1, 0, 0, 0], [0, 2, 0, 0], [0, 0, 1, 0]]),
        ):
            value = snapshot()
            value['targets'][0][field] = bad
            variants.append(value)
        value = snapshot()
        value['targets'].append(copy.deepcopy(value['targets'][0]))
        variants.append(value)
        for field, bad in (
            ('schema_version', True),
            ('schema_version', 2),
            ('sample_id', 0),
            ('runtime_session_id', ''),
            ('targets', 'bad'),
            ('space_revision', -1),
        ):
            value = snapshot()
            value[field] = bad
            variants.append(value)
        for value in variants:
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_snapshot(value)


class FrameBridgeTests(unittest.IsolatedAsyncioTestCase):
    async def test_screens_module_controls_use_the_paired_pc_bridge(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = FrameWork(Store(Path(tmp) / 'layout.json'))
            receipt = {'settings': {'screens': []}, 'status': {'connected': True}}
            with patch.object(app.pc, 'call', return_value=receipt) as call:
                value = await app.rpc('main', {'action': 'screens_status'})
                self.assertEqual(value['settings'], receipt['settings'])
                self.assertEqual(value['status'], receipt['status'])
                self.assertIsNone(value['dock']['screen'])
                call.assert_called_once_with('GET', '/screens/controls')
            command = {'action': 'lock', 'screen': 'monitor-0', 'value': True}
            with patch.object(app.pc, 'call', return_value=receipt) as call:
                self.assertEqual(await app.rpc('main', {'action': 'screens_action', 'arg': command}), receipt)
                call.assert_called_once_with('POST', '/screens/control', command)
            with self.assertRaises(ValueError):
                await app.rpc('main', {'action': 'screens_action', 'arg': {'action': 'launch'}})
            app.store.mutate(lambda c: c['modules']['screens'].update(enabled=False))
            with self.assertRaisesRegex(ValueError, 'turned off'):
                await app.rpc('main', {'action': 'screens_status'})

    async def test_geometry_bridge_does_not_add_pc_handles_to_frame_targets(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = FrameWork(Store(Path(tmp) / 'layout.json'))
            receipt = {'available': True, 'snapshot': snapshot(), 'frame_attachment_ready': True}
            with patch.object(app.pc, 'call', return_value=receipt) as call, patch.object(app.overlay, 'send') as send:
                result = await app.rpc('main', {'action': 'screens_docking'})
            call.assert_called_once_with('GET', '/screens/docking')
            self.assertTrue(result['available'])
            self.assertFalse(result['frame_attachment_ready'], 'PC data cannot grant a Frame-space mapping')
            self.assertEqual(result['snapshot']['targets'][0]['id'], 'monitor-0')
            self.assertEqual(app.active_window_keys, [])
            send.assert_not_called()

    async def test_old_helper_missing_and_malformed_snapshots_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = FrameWork(Store(Path(tmp) / 'layout.json'))
            with patch.object(app.pc, 'call', return_value={'available': False, 'snapshot': None}):
                value = await app.rpc('main', {'action': 'screens_docking'})
                self.assertFalse(value['available'])
            for reply in (
                {'available': True, 'snapshot': None},
                {'available': True, 'snapshot': {}},
                {'available': 'yes', 'snapshot': snapshot()},
            ):
                with (
                    self.subTest(reply=reply),
                    patch.object(app.pc, 'call', return_value=reply),
                    self.assertRaises(ValueError),
                ):
                    await app.rpc('main', {'action': 'screens_docking'})


if __name__ == '__main__':
    unittest.main()


class RemovalAttachmentTests(unittest.TestCase):
    def test_removed_monitor_releases_utilities_without_affecting_other_attachments(self):
        from framework.screen_docking import detach_removed

        dock = {'screen': 'monitor-0', 'side': 'right', 'bar': 'center', 'bar_screen': None}
        self.assertEqual(detach_removed(dock, [])['bar'], 'free')
        self.assertIsNone(detach_removed(dock, [])['screen'])
        independent = {**dock, 'bar_screen': 'monitor-1'}
        self.assertEqual(detach_removed(independent, ['monitor-1']), {**independent, 'screen': None})
        self.assertEqual(detach_removed(dock, ['monitor-0']), dock)
        self.assertEqual(detach_removed({**dock, 'bar': 'steam-center'}, [])['bar'], 'steam-center')
