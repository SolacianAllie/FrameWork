import copy
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'pc'))
import screensctl


class ResolutionTests(unittest.TestCase):
    def setUp(self):
        self.outputs = [{'id': 7, 'connected': True, 'pos': {'x': 1920, 'y': 0}, 'currentModeId': '3',
                       'modes': [{'id': '3', 'name': '2560x1440@60', 'size': {'width': 2560, 'height': 1440}}]}]
        self.report = {'connected': True, 'features': {'resolution': True}, 'screens': [
            {'id': 'monitor-0', 'kind': 'physical', 'desktop_position': [1920, 0], 'width': 2560, 'height': 1440},
            {'id': 'monitor-1', 'kind': 'virtual', 'width': 1920, 'height': 1080}]}

    def test_modes_are_matched_to_desktop_identity_not_list_order(self):
        with patch.object(screensctl, 'desktop_outputs', return_value=self.outputs):
            report = screensctl.resolution_status(copy.deepcopy(self.report))
            self.assertEqual(report['screens'][0]['resolution_current'], '3')
            self.assertEqual(report['screens'][0]['resolution_modes'][0]['size'], [2560, 1440])
            self.assertEqual(report['screens'][1]['resolution_current'], '1920x1080')
            self.assertIn('3840x2160', [m['id'] for m in report['screens'][1]['resolution_modes']])
            duplicate = copy.deepcopy(self.outputs[0])
            duplicate['id'] = 8
            self.outputs.append(duplicate)
            report = screensctl.resolution_status(copy.deepcopy(self.report))
            self.assertEqual(report['screens'][0]['resolution_modes'], [])

    def test_virtual_resolution_renegotiates_the_existing_stream_only(self):
        with patch.object(screensctl, 'status', return_value=self.report), patch.object(screensctl, 'request') as request, patch.object(screensctl, 'read_config', return_value={}), patch('subprocess.run') as run:
            screensctl.set_resolution('monitor-1', '2560x1440')
            request.assert_called_once_with({'action': 'resolution', 'screen': 'monitor-1', 'size': [2560, 1440]})
            run.assert_not_called()
            for mode in ('99999x99999', '1920x1080;shutdown', 1, None):
                with self.assertRaises(ValueError):
                    screensctl.set_resolution('monitor-1', mode)
            self.assertEqual(request.call_count, 1)

    def test_physical_resolution_uses_only_current_advertised_mode(self):
        with patch.object(screensctl, 'status', return_value=self.report), patch.object(screensctl, 'desktop_outputs', return_value=self.outputs), patch.object(screensctl, 'read_config', return_value={}), patch('subprocess.run') as run:
            screensctl.set_resolution('monitor-0', '3')
            self.assertEqual(run.call_args.args[0], ['kscreen-doctor', 'output.7.mode.3'])
            with self.assertRaises(ValueError):
                screensctl.set_resolution('monitor-0', 'arbitrary')
            self.assertEqual(run.call_count, 1)

    def test_vertical_groups_unlock_together_and_share_scale_limits(self):
        import tempfile
        report = {'connected': True, 'features': {'monitor_linking': True, 'per_monitor_controls': True, 'scaling': True},
                'input': {'controller_arrangement': True}, 'screens': [{'id': 'monitor-0', 'linked_above': 'monitor-1'}, {'id': 'monitor-1', 'linked_below': 'monitor-0'}]}
        with tempfile.TemporaryDirectory() as tmp, patch.object(screensctl, 'state_dir', return_value=Path(tmp)), patch.object(screensctl, 'status', return_value=report):
            initial = {**screensctl.DEFAULTS, 'enabled': True, 'arrange': True, 'screens': [{'id': 'monitor-0', 'locked': True, 'width': 2}, {'id': 'monitor-1', 'locked': True, 'width': 3}]}
            screensctl.atomic_json(Path(tmp) / 'screens.json', screensctl.validate(initial))
            result = screensctl.configure('lock', screen='monitor-0', value=False)
            self.assertTrue(all(not s['locked'] for s in result['screens']))
            result = screensctl.configure('scale', screen='monitor-0', value=1.2)
            self.assertAlmostEqual(result['screens'][0]['width'], 2.4)
            result['screens'][1]['width'] = 8
            screensctl.atomic_json(Path(tmp) / 'screens.json', result)
            before = (Path(tmp) / 'screens.json').read_bytes()
            with self.assertRaisesRegex(ValueError, 'size limit'):
                screensctl.configure('scale', screen='monitor-0', value=1.2)
            self.assertEqual((Path(tmp) / 'screens.json').read_bytes(), before)
