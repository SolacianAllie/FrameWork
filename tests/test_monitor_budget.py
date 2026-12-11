import asyncio
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pc'))
import screensctl
import stream_budget


class MonitorBudgetTests(unittest.TestCase):
    def test_multilink_uses_driver_measurement_without_adding_paths(self):
        links = stream_budget.clean_links({'links': [
            {'name': 'Wireless Adapter', 'connected': True, 'quality': 'Excellent', 'packet_loss_percent': 0, 'ping_ms': 4},
            {'name': 'Wi-Fi Connection', 'connected': True, 'quality': 'Good', 'packet_loss_percent': 0, 'ping_ms': 7}]})
        single = stream_budget.describe(200, links[:1], 100, now=101)
        multi = stream_budget.describe(200, links, 100, now=101)
        self.assertEqual(single['usable_mbps'], 160)
        self.assertEqual(multi['usable_mbps'], 160)
        self.assertEqual(multi['active_links'], 2)
        self.assertFalse(stream_budget.describe(200, links, 100, now=116)['measured'])
        self.assertFalse(stream_budget.describe(float('nan'), links, 100, now=101)['measured'])
        links[0].update(quality='Poor', packet_loss_percent=8, ping_ms=90)
        self.assertFalse(stream_budget.describe(200, links, 100, now=101)['degraded'])
        self.assertTrue(stream_budget.describe(200, links[:1], 100, now=101)['degraded'])

    def test_invalid_transport_samples_are_rejected(self):
        for value in ({}, {'links': [] , 'capacity': 1000}, {'links': [{'name': 'Wi-Fi', 'connected': 1}]},
                      {'links': [{'name': 'Wi-Fi', 'connected': True, 'ping_ms': float('nan')}]},
                      {'links': [{'name': 'Wi-Fi', 'connected': True, 'packet_loss_percent': True}]}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                stream_budget.clean_links(value)

    def test_capacity_comes_from_existing_settings_page_only(self):
        socket = type('Socket', (), {})()
        socket.send = AsyncMock()
        socket.recv = AsyncMock(return_value={'id': 1, 'result': {'result': {'value': 250}}})
        socket.close = AsyncMock()
        with patch.object(stream_budget.cdp, 'pages', AsyncMock(return_value=[{'webSocketDebuggerUrl': 'ws://127.0.0.1:8087/test'}])), \
                patch.object(stream_budget.cdp.WebSocket, 'connect_discovered', AsyncMock(return_value=socket)) as connect:
            self.assertEqual(asyncio.run(stream_budget.read_capacity()), 250)
            self.assertEqual(connect.call_args.kwargs['port'], 8087)
            self.assertIn('network_tested_bandwidth', socket.send.call_args.args[0]['params']['expression'])
            socket.close.assert_awaited_once()

    def test_with_steamvr_off_monitors_are_added_removed_and_paced_for_the_next_session(self):
        # The PC app sets these with SteamVR closed; the helper picks them up when it starts.
        with tempfile.TemporaryDirectory() as tmp, patch.object(screensctl, 'state_dir', return_value=Path(tmp)), \
                patch.object(screensctl, 'status', return_value={'connected': False}):
            state = Path(tmp)
            screensctl.atomic_json(state / 'screens.json', {**screensctl.DEFAULTS, 'enabled': True, 'virtual_count': 1, 'screens': [
                {'id': 'monitor-0', 'source_id': 'DP-3'}, {'id': 'monitor-1', 'source_id': 'managed-virtual:1'},
                {'id': 'monitor-2', 'source_id': 'HDMI-1'}]})
            screensctl.atomic_json(state / 'screens_links.json', {'schema_version': 1, 'edges': [['monitor-0', 'monitor-2'], ['monitor-1', 'monitor-0']]})
            self.assertEqual(screensctl.configure('set', screen='monitor-2', settings={'fps': 60})['screens'][2]['fps'], 60)
            # Shown and sized for the next session; unlinked, though linking needs the monitors in view.
            self.assertFalse(screensctl.configure('hide', screen='monitor-2')['screens'][2]['visible'])
            self.assertEqual(screensctl.configure('set', screen='monitor-2', settings={'width': 2.5, 'curvature': 0.1})['screens'][2]['width'], 2.5)
            self.assertEqual(screensctl.saved_links(), [['monitor-0', 'monitor-2'], ['monitor-1', 'monitor-0']])
            screensctl.configure('unlink', screen='monitor-1')
            self.assertEqual(screensctl.saved_links(), [['monitor-0', 'monitor-2']])
            with self.assertRaisesRegex(ValueError, 'Start SteamVR'):
                screensctl.configure('link', screen='monitor-1')
            self.assertEqual(screensctl.configure('virtual_add')['virtual_count'], 2)
            after = screensctl.configure('remove', screen='monitor-1', value=True)
            self.assertEqual(after['virtual_count'], 1, 'one virtual monitor fewer is made')
            self.assertEqual([s['id'] for s in after['screens']], ['monitor-0', 'monitor-2'])
            after = screensctl.configure('remove', screen='monitor-2', value=True)
            self.assertEqual(json.loads((state / 'screens_removed.json').read_text()), ['HDMI-1'], 'the display is left out')
            self.assertEqual(json.loads((state / 'screens_links.json').read_text())['edges'], [], 'and unlinked')
            self.assertEqual(after['selection_revision'], 1)
            self.assertEqual(screensctl.read_config()['screens'][0]['id'], 'monitor-0')
            with self.assertRaises(ValueError):
                screensctl.configure('remove', screen='monitor-9', value=True)
            with self.assertRaises(ValueError):
                screensctl.configure('remove', screen='monitor-0')   # not confirmed

    def test_closed_list_waiting_virtuals_displays_and_choosing(self):
        """With SteamVR closed: the list's data (screensctl.closed_workspace) and what its rows do."""
        outputs = [{'id': 1, 'name': 'DP-3', 'connected': True, 'enabled': True, 'priority': 1, 'pos': {'x': 0, 'y': 0},
                    'currentModeId': '2', 'modes': [{'id': '1', 'name': '3440x1440@60', 'size': {'width': 3440, 'height': 1440}},
                                                    {'id': '2', 'name': '3440x1440@144', 'size': {'width': 3440, 'height': 1440}}]},
                   {'id': 2, 'name': 'HDMI-A-1', 'connected': True, 'enabled': True, 'pos': {'x': 3440, 'y': 0},
                    'currentModeId': '5', 'modes': [{'id': '5', 'name': '1920x1080@60', 'size': {'width': 1920, 'height': 1080}}]},
                   {'id': 3, 'name': 'Virtual-virtual-xdp-kde-steam', 'connected': True, 'enabled': True, 'pos': {'x': -1920, 'y': 0},
                    'currentModeId': '9', 'modes': []}]
        with tempfile.TemporaryDirectory() as tmp, patch.object(screensctl, 'state_dir', return_value=Path(tmp)), \
                patch.object(screensctl.hostos, 'WINDOWS', False), \
                patch.object(screensctl, 'status', return_value={'connected': False}), \
                patch.object(screensctl, 'kde_outputs', return_value=outputs), \
                patch('subprocess.run') as run:
            state = Path(tmp)
            # Everything removed, as the user had it: two virtual monitors still asked for, DP-3 left out.
            screensctl.atomic_json(state / 'screens.json', {**screensctl.DEFAULTS, 'enabled': True, 'virtual_count': 2, 'selection_revision': 4})
            screensctl.atomic_json(state / 'screens_removed.json', ['DP-3'])
            screensctl.atomic_json(state / 'screens_token_meta.json', {'selection_revision': 4})
            away = screensctl.closed_workspace(screensctl.read_config())
            self.assertEqual([d['name'] for d in away['displays']], ['DP-3', 'HDMI-A-1'], 'FrameWork\'s virtual displays are not the PC\'s')
            self.assertEqual(away['displays'][0]['pixels'], [3440, 1440])
            self.assertEqual(away['displays'][0]['mode'], '2')
            self.assertEqual(away['removed'], ['DP-3'])
            self.assertEqual(away['virtual_waiting'], 2, 'the waiting virtual monitors are listed')
            self.assertFalse(away['selection_pending'])
            # Each waiting one can be removed, down to none; then there is nothing to cancel.
            self.assertEqual(screensctl.configure('virtual_cancel')['virtual_count'], 1)
            self.assertEqual(screensctl.configure('virtual_cancel').get('virtual_count', 0), 0)
            self.assertEqual(screensctl.closed_workspace(screensctl.read_config())['virtual_waiting'], 0)
            with self.assertRaisesRegex(ValueError, 'No new virtual monitor'):
                screensctl.configure('virtual_cancel')
            # A removed display comes back.
            screensctl.configure('restore', value='DP-3')
            self.assertEqual(json.loads((state / 'screens_removed.json').read_text()), [])
            with self.assertRaisesRegex(ValueError, 'not removed'):
                screensctl.configure('restore', value='DP-3')
            # One of the PC's displays made primary before SteamVR starts: saved for it (the helper binds it by source).
            config = screensctl.configure('primary', value='HDMI-A-1')
            self.assertEqual(config['primary_screen'], 'monitor-0')
            self.assertEqual(config['screens'][0]['source_id'], 'HDMI-A-1')
            self.assertEqual(screensctl.configure('primary', value='HDMI-A-1')['screens'], config['screens'], 'saved once')
            with self.assertRaisesRegex(ValueError, 'no longer connected'):
                screensctl.configure('primary', value='DP-9')
            # Its resolution: the PC display's own mode, set now through KDE.
            screensctl.configure('resolution', screen='monitor-0', value='5')
            self.assertEqual(run.call_args.args[0], ['kscreen-doctor', 'output.2.mode.5'])
            # Choose Monitors works with SteamVR closed and the selection then opens when it starts.
            self.assertEqual(screensctl.configure('select')['selection_revision'], 5)
            self.assertTrue(screensctl.closed_workspace(screensctl.read_config())['selection_pending'])
            # A virtual monitor's size is kept for when it is made.
            screensctl.atomic_json(state / 'screens.json', {**screensctl.read_config(), 'screens': [
                *screensctl.read_config()['screens'], {'id': 'monitor-1', 'source_id': 'managed-virtual:1'}]})
            screensctl.configure('resolution', screen='monitor-1', value='2560x1440')
            self.assertEqual(json.loads((state / 'screens_resolutions.json').read_text()), {'managed-virtual:1': [2560, 1440]})
            self.assertEqual(screensctl.closed_workspace(screensctl.read_config())['virtual_sizes'], {'monitor-1': [2560, 1440]})
            with self.assertRaisesRegex(ValueError, 'Unsupported'):
                screensctl.configure('resolution', screen='monitor-1', value='999x999')

    def test_independent_120fps_persistence_and_primary_selection(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(screensctl, 'state_dir', return_value=Path(tmp)):
            screensctl.atomic_json(Path(tmp) / 'screens.json', {**screensctl.DEFAULTS, 'enabled': True, 'screens': [
                {'id': 'monitor-0', 'source_id': 'DP-3'}, {'id': 'monitor-1', 'source_id': 'Virtual-1'}]})
            live = {'connected': True, 'features': {'per_monitor_controls': True, 'per_monitor_fps': True, 'monitor_budget': True}}
            with patch.object(screensctl, 'status', return_value=live):
                a = screensctl.configure('set', screen='monitor-0', settings={'fps': 120})
                self.assertEqual(a['fps'], 30)
                self.assertEqual(a['screens'][0]['fps'], 120)
                self.assertNotIn('fps', a['screens'][1])
                b = screensctl.configure('set', screen='monitor-1', settings={'fps': 15})
                self.assertEqual(b['screens'][0]['fps'], 120)
                self.assertEqual(b['screens'][1]['fps'], 15)
                self.assertEqual(screensctl.configure('primary', screen='monitor-1')['primary_screen'], 'monitor-1')
                self.assertEqual(screensctl.configure('set', screen='monitor-0', settings={'fps': 0})['screens'][0]['fps'], 0)
                before = (Path(tmp) / 'screens.json').read_bytes()
                with self.assertRaises(ValueError):
                    screensctl.configure('set', screen='monitor-0', settings={'fps': 145})
                self.assertEqual((Path(tmp) / 'screens.json').read_bytes(), before)

    @unittest.skipUnless(shutil.which('g++'), 'requires g++')
    def test_geometry_and_priority_budget(self):
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp) / 'layout'
            subprocess.run(['g++', '-std=c++17', '-O2', '-Wall', '-Wextra', '-Werror',
                            str(ROOT / 'tests/bracer_layout_test.cpp'), '-o', str(binary)], check=True, capture_output=True)
            result = subprocess.run([str(binary)], check=True, capture_output=True, text=True)
            self.assertIn('passed', result.stdout)

    @unittest.skipUnless(shutil.which('g++') and Path('/tmp/framework-openvr-sdk/openvr.h').is_file(), 'requires OpenVR headers')
    def test_stream_ceiling_readback_and_preference_restoration(self):
        source = r'''
#include "screens_network_budget.hpp"
#include <cassert>
struct Settings {
 bool automatic=true,ignoreMode=false,ignoreLimit=false,fail=false;float limit=230;
 bool GetBool(const char*,const char*,vr::EVRSettingsError *e){*e=fail?vr::VRSettingsError_ReadFailed:vr::VRSettingsError_None;return automatic;}
 float GetFloat(const char*,const char*,vr::EVRSettingsError *e){*e=fail?vr::VRSettingsError_ReadFailed:vr::VRSettingsError_None;return limit;}
 void SetBool(const char*,const char*,bool v,vr::EVRSettingsError *e){*e=vr::VRSettingsError_None;if(!ignoreMode)automatic=v;}
 void SetFloat(const char*,const char*,float v,vr::EVRSettingsError *e){*e=vr::VRSettingsError_None;if(!ignoreLimit)limit=v;}
};
int main(){
 Settings s;ScreensNetworkBudget guard;
 assert(guard.apply(&s,160,true) && !s.automatic && s.limit==160);
 assert(guard.apply(&s,120,true) && s.limit==120);
 guard.restore(&s);assert(s.automatic && s.limit==230);
 s.automatic=false;s.limit=230;assert(guard.automatic(&s,true) && s.automatic);guard.restore(&s);assert(!s.automatic && s.limit==230);
 s.automatic=false;s.limit=100;assert(guard.apply(&s,160,true) && s.limit==100);guard.restore(&s);assert(!s.automatic && s.limit==100);
 s.automatic=true;s.limit=230;s.ignoreMode=true;assert(!guard.apply(&s,160,true));s.ignoreMode=false;
 s.ignoreLimit=true;assert(!guard.apply(&s,120,true));s.ignoreLimit=false;
 s.fail=true;assert(!guard.apply(&s,100,true));s.fail=false;
 assert(guard.apply(&s,100,true));s.limit=75;guard.restore(&s);assert(s.limit==75);
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            cpp = Path(tmp) / 'test.cpp'
            cpp.write_text(source)
            binary = Path(tmp) / 'test'
            subprocess.run(['g++', '-std=c++17', '-O2', '-I/tmp/framework-openvr-sdk', '-I' + str(ROOT / 'pc/native'), str(cpp), '-o', str(binary)], check=True, capture_output=True)
            subprocess.run([str(binary)], check=True)


if __name__ == '__main__':
    unittest.main()
