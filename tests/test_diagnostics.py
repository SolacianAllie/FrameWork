"""Diagnostics readings have explicit sources and do not infer stream health."""
import tempfile
import unittest
from collections import namedtuple
from pathlib import Path
from unittest.mock import patch

from framework.config import Store
from framework.diagnostics import collect, visor_system
from framework.server import FrameWork
from framework.stream_indicator import parse_links, parse_store
from framework.steam_frame import active_view, pc_tab_selected, valid_keys


class CollectorTests(unittest.TestCase):
    def test_active_frame_keys_are_bounded(self):
        self.assertEqual(valid_keys(['valve.steam.desktop', 'valve.steam.desktop',
                                     '../bad', '', 'system.settings']),
                         ['valve.steam.desktop', 'system.settings'])

    def test_battery_reports_the_real_power_state(self):
        from framework.diagnostics import _battery
        with tempfile.TemporaryDirectory() as tmp:
            sys_root = Path(tmp)
            gauge = sys_root / 'class/power_supply/max1720x_bat'
            charger = sys_root / 'class/power_supply/pm8550b-charger'
            gauge.mkdir(parents=True)
            charger.mkdir(parents=True)
            (gauge / 'type').write_text('Battery\n')
            (charger / 'type').write_text('Unknown\n')

            def reading(capacity, status, online):
                (gauge / 'capacity').write_text(f'{capacity}\n')
                (gauge / 'status').write_text(status + '\n')
                (charger / 'online').write_text(online + '\n')
                return _battery(sys_root)
            paused = reading(97, 'Discharging', '1')
            self.assertEqual((paused['percent'], paused['state'], paused['charging'], paused['plugged']),
                             (97, 'Plugged in · not charging (full)', False, True),
                             'charging paused near full is not "Discharging"')
            self.assertEqual(reading(60, 'Not charging', '1')['state'], 'Plugged in · not charging')
            self.assertEqual(reading(60, 'Charging', '1')['state'], 'Charging')
            self.assertEqual(reading(60, 'Discharging', '0')['state'], 'On battery')

    def test_collects_bounded_system_and_local_link_readings(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sys_root, proc_root = root / 'sys', root / 'proc'
            battery = sys_root / 'class/power_supply/bat0'
            battery.mkdir(parents=True)
            (battery / 'type').write_text('Battery\n')
            (battery / 'capacity').write_text('76\n')
            (battery / 'status').write_text('Discharging\n')
            (proc_root / 'net').mkdir(parents=True)
            (proc_root / 'stat').write_text('cpu  100 0 100 800 0 0 0 0\n')
            (proc_root / 'meminfo').write_text('MemTotal: 4096000 kB\nMemAvailable: 2048000 kB\n')
            (proc_root / 'net/route').write_text(
                'Iface Destination Gateway Flags RefCnt Use Metric Mask\n'
                'wlan0 00000000 010A640A 0003 0 0 600 00000000\n')
            interface = sys_root / 'class/net/wlan0'
            interface.mkdir(parents=True)
            (interface / 'operstate').write_text('up\n')
            render_node = root / 'dev/dri/renderD128'
            render_node.parent.mkdir(parents=True)
            render_node.touch()
            gpu_debug = sys_root / 'kernel/debug/dri/128'
            gpu_debug.mkdir(parents=True)
            (gpu_debug / 'name').write_text('msm dev=ae01000.display-controller\n')
            (gpu_debug / 'load').write_text('37\n')
            Result = namedtuple('Result', 'returncode stdout')

            def runner(args, **kwargs):
                self.assertEqual(args, ['iw', 'dev', 'wlan0', 'link'])
                return Result(0, 'Connected to aa:bb\n freq: 5500.0\n signal: -41 dBm\n'
                              ' rx bitrate: 1200.9 MBit/s\n tx bitrate: 900.0 MBit/s\n')
            Disk = namedtuple('Disk', 'total used free')
            storage_path = root / 'home'
            system_storage_path = root / 'system'

            def usage(path):
                if path == storage_path:
                    return Disk(928 * 1024**3, 36 * 1024**3, 892 * 1024**3)
                self.assertEqual(path, system_storage_path)
                return Disk(10 * 1024**3, 4 * 1024**3, 6 * 1024**3)
            first, previous = collect(sys_root=sys_root, proc_root=proc_root, runner=runner,
                                      disk_usage=usage, storage_path=storage_path,
                                      system_storage_path=system_storage_path,
                                      dev_root=render_node.parent)
            self.assertIsNone(first['system']['cpu_percent'])
            self.assertEqual(first['system']['battery']['percent'], 76)
            self.assertEqual(first['system']['battery']['state'], 'On battery')
            self.assertEqual(first['system']['memory']['used_mib'], 2000)
            self.assertEqual(first['system']['storage']['total_gib'], 928)
            self.assertEqual(first['system']['storage']['free_gib'], 892)
            self.assertEqual(first['system']['system_storage']['total_gib'], 10)
            self.assertEqual(first['system']['system_storage']['free_gib'], 6)
            self.assertEqual(first['system']['gpu']['percent'], 37)
            self.assertEqual(first['connection']['interface'], 'wlan0')
            self.assertEqual(first['connection']['gateway'], '10.100.10.1')
            self.assertEqual(first['connection']['wifi']['signal_dbm'], -41)
            self.assertEqual(first['connection']['stream_telemetry'], 'unavailable')
            (proc_root / 'stat').write_text('cpu  200 0 200 900 0 0 0 0\n')
            second, _ = collect(previous, sys_root=sys_root, proc_root=proc_root, runner=runner,
                                disk_usage=usage, storage_path=storage_path,
                                system_storage_path=system_storage_path,
                                dev_root=render_node.parent)
            self.assertEqual(second['system']['cpu_percent'], 66.7)
            (gpu_debug / 'load').write_text('101\n')
            invalid, _ = collect(previous, sys_root=sys_root, proc_root=proc_root, runner=runner,
                                 disk_usage=usage, storage_path=storage_path,
                                 system_storage_path=system_storage_path,
                                 dev_root=render_node.parent)
            self.assertIsNone(invalid['system']['gpu']['percent'])
            # The card node's load is the GPU's (the render node's reads 0 on the Frame).
            (render_node.parent / 'card0').touch()
            card_debug = sys_root / 'kernel/debug/dri/0'
            card_debug.mkdir(parents=True)
            (card_debug / 'name').write_text('msm dev=ae01000.display-controller\n')
            (card_debug / 'load').write_text('29\n')
            (gpu_debug / 'load').write_text('0\n')
            # The Visor's System card: load, the hottest CPU and GPU zones, and memory.
            for n, (kind, milli) in enumerate((('cpu7-middle-thermal', 47900), ('cpuss0-thermal', 43600),
                                               ('gpuss-0-thermal', 41000), ('gpuss-2-thermal', 41500),
                                               ('ddr-thermal', 60000), ('cpu1-thermal', 'junk'))):
                zone = sys_root / f'class/thermal/thermal_zone{n}'
                zone.mkdir(parents=True)
                (zone / 'type').write_text(kind + '\n')
                (zone / 'temp').write_text(f'{milli}\n')
            card, ticks = visor_system(previous, sys_root=sys_root, proc_root=proc_root, dev_root=render_node.parent)
            self.assertEqual(card, {'cpu': 66.7, 'gpu': 29, 'cpu_c': 47.9, 'gpu_c': 41.5,
                                    'memory_used_mib': 2000, 'memory_total_mib': 4000})
            self.assertIsNotNone(ticks)

    def test_stream_indicator_preserves_separate_links_and_rejects_invalid_values(self):
        links = parse_links([
            {'name': 'Wireless Adapter', 'quality': 'Excellent connection',
             'loss': 'Packet Loss: 0.0%', 'ping': 'Ping: 23.0 ms'},
            {'name': 'Wi-Fi Connection', 'quality': 'Good connection',
             'loss': 'Packet Loss: 1.2%', 'ping': 'Ping: 10.1 ms'},
            {'name': 'Broken', 'quality': 'Unknown',
             'loss': 'Packet Loss: 200%', 'ping': 'Ping: -1 ms'}])
        self.assertEqual(links[0]['packet_loss_percent'], 0.0)
        self.assertEqual(links[0]['ping_ms'], 23.0)
        self.assertEqual(links[1]['name'], 'Wi-Fi Connection')
        self.assertEqual(links[1]['ping_ms'], 10.1)
        self.assertIsNone(links[2]['packet_loss_percent'])
        self.assertIsNone(links[2]['ping_ms'])

    def test_live_steam_store_supplies_both_paths_without_expanded_popup(self):
        links = parse_store({'bHasInfo': True, 'links': [
            {'type': 255, 'quality': 1, 'p100': 2.2, 'loss_ratio': 0, 'bActive': True},
            {'type': 2, 'quality': 1, 'p100': 2.2, 'loss_ratio': 0, 'bActive': True},
            {'type': 3, 'quality': 2, 'p100': 6.49, 'loss_ratio': 0.012, 'bActive': True}]})
        self.assertEqual([link['name'] for link in links], ['Wireless Adapter', 'Wi-Fi Connection'])
        self.assertEqual(links[0]['ping_ms'], 2.2)
        self.assertEqual(links[1]['packet_loss_percent'], 1.2)
        self.assertEqual(links[1]['quality'], 'Good')
        disconnected = parse_store({'bHasInfo': True, 'links': [
            {'type': 2, 'quality': 0, 'p100': 0, 'loss_ratio': 0, 'bActive': False}]})
        self.assertIsNone(disconnected[0]['ping_ms'])
        self.assertFalse(disconnected[1]['connected'])
        alternate_wifi = parse_store({'bHasInfo': True, 'links': [
            {'type': 3, 'quality': 0, 'p100': 0, 'loss_ratio': 0, 'bActive': False},
            {'type': 4, 'quality': 1, 'p100': 8.5, 'loss_ratio': 0, 'bActive': True}]})
        self.assertEqual(alternate_wifi[1]['ping_ms'], 8.5)


class DiagnosticRpcTests(unittest.IsolatedAsyncioTestCase):
    async def test_selected_steam_frame_updates_native_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = FrameWork(Store(Path(tmp) / 'layout.json'))
            sent = []

            async def send(message):
                sent.append(message)
            app.overlay.send = send
            with patch('framework.server.read_active_frame',
                       return_value={'keys': ['valve.steam.desktop'], 'pc_tab': False}):
                await app.refresh_active_frame()
                await app.refresh_active_frame()
            self.assertEqual(app.state()['active_window_keys'], ['valve.steam.desktop'])
            self.assertEqual(sent, [{'type': 'target', 'keys': ['valve.steam.desktop']}])

    async def test_panel_steps_aside_over_the_pc_tabs(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = FrameWork(Store(Path(tmp) / 'layout.json'))
            sent = []

            async def send(message):
                sent.append(message)
            app.overlay.send = send
            desktop = {'keys': [], 'pc_tab': True}
            with patch('framework.server.read_active_frame', return_value=desktop):
                await app.refresh_active_frame()
                await app.refresh_active_frame()
            self.assertEqual(sent, [{'type': 'covered', 'on': True}], 'said once')
            with patch('framework.server.read_active_frame', return_value={'keys': ['valve.steam.gamepadui.main'],
                                                                           'pc_tab': False}):
                await app.refresh_active_frame()
            self.assertEqual(sent[-1], {'type': 'covered', 'on': False})
            # Switched off in Settings: the panel stays over the PC's tabs.
            await app.rpc('main', {'action': 'set_hide_over_pc_tabs', 'arg': {'enabled': False}})
            sent.clear()
            with patch('framework.server.read_active_frame', return_value=desktop):
                await app.refresh_active_frame()
            self.assertNotIn({'type': 'covered', 'on': True}, sent)

    async def test_recent_stream_sample_survives_closing_steam_details(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = FrameWork(Store(Path(tmp) / 'layout.json'))
            sample = {'sampled_at': 100, 'system': {}, 'connection': {}}
            link = {'name': 'Wi-Fi Connection', 'quality': 'Excellent connection',
                    'packet_loss_percent': 0.0, 'ping_ms': 11.0}
            with patch('framework.server.read_indicator', side_effect=[[link], []]), \
                    patch('framework.rpc.system.diagnostic_collect', return_value=(sample, None)), \
                    patch.object(FrameWork, 'cooling_status', return_value={}):
                await app.sample_stream_indicator()  # The Steam popup is open before Diagnostics.
                result = await app.rpc('main', {'action': 'diagnostics_status'})
            self.assertEqual(result['connection']['stream_telemetry']['state'], 'last_seen')
            self.assertEqual(result['connection']['stream_telemetry']['links'], [link])

    async def test_module_toggle_and_status_are_read_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = FrameWork(Store(Path(tmp) / 'layout.json'))

            async def no_publish():
                return None
            app.publish = no_publish
            sample = {'sampled_at': 100, 'system': {'battery': {}},
                      'connection': {'interface': 'wlan0'}}
            cooling = {'rpm_estimate': 4200, 'pwm': 40, 'pwm_max': 98, 'fan_alarm': 0,
                       'hottest': {'sensor': 'cpu', 'celsius': 50.5},
                       'temperatures_c': {'cpu0_thermal': 48.5, 'cpu7_thermal': 50.5, 'gpuss0_thermal': 44.0}}
            with patch('framework.rpc.system.diagnostic_collect', return_value=(sample, (10, 5))), \
                    patch.object(FrameWork, 'cooling_status', return_value=cooling), \
                    patch('framework.server.read_indicator', return_value=[]):
                result = await app.rpc('main', {'action': 'diagnostics_status'})
            self.assertEqual(result['system']['fan']['rpm'], 4200)
            self.assertEqual(result['system']['temperature_c'], 50.5)
            self.assertEqual((result['system']['cpu_temp_c'], result['system']['gpu_temp_c']), (50.5, 44.0))
            self.assertEqual(result['connection']['framework']['dashboard'], False)
            self.assertEqual(result['connection']['stream_telemetry']['state'], 'unavailable')
            self.assertIn('diagnostics', app.store.state['modules'])
            self.assertEqual(next(m for m in app.state()['modules'] if m['id'] == 'diagnostics')['icon'], 'heartbeat')
            await app.rpc('main', {'action': 'set_module_enabled',
                                   'arg': {'module_id': 'diagnostics', 'enabled': False}})
            with self.assertRaises(ValueError):
                await app.rpc('main', {'action': 'diagnostics_status'})
            await app.rpc('main', {'action': 'set_module_enabled',
                                   'arg': {'module_id': 'dock_folders', 'enabled': False}})
            self.assertFalse(Store(app.store.path).state['modules']['dock_folders']['enabled'])
            await app.rpc('main', {'action': 'set_module_enabled',
                                   'arg': {'module_id': 'dock_folders', 'enabled': True}})
            self.assertTrue(Store(app.store.path).state['modules']['dock_folders']['enabled'])


class PcTabTests(unittest.TestCase):
    # As read on the Frame: its own Steam tab, an overlay's tab, and a streaming PC's three tabs.
    TABS = [{'name': 'Steam', 'overlay': '', 'tabId': 1071600003, 'frameId': 1071600001},
            {'name': 'Frame Perf', 'overlay': 'sasaken.frame-perf-overlay.settings', 'tabId': 1071600006,
             'frameId': 1071600004},
            {'name': 'Desktop', 'overlay': '', 'tabId': 1071600010, 'frameId': 1071600020},
            {'name': 'Library', 'overlay': '', 'tabId': 1071600011, 'frameId': 1071600021},
            {'name': 'Settings', 'overlay': '', 'tabId': 1071600012, 'frameId': 1071600022}]

    def test_the_streaming_pcs_tabs_count(self):
        for tab in (1071600010, 1071600011, 1071600012):
            self.assertTrue(pc_tab_selected(tab, self.TABS), 'Desktop, Library and Settings')
        self.assertFalse(pc_tab_selected(1071600003, self.TABS), "the Frame's own Steam")
        self.assertFalse(pc_tab_selected(1071600006, self.TABS), "an overlay's tab")
        self.assertFalse(pc_tab_selected(None, self.TABS))
        # Steam builds before November 2026: the PC's Desktop and Steam tabs.
        older = [self.TABS[0], {'name': 'Desktop', 'overlay': '', 'tabId': 20, 'frameId': 40},
                 {'name': 'Steam', 'overlay': '', 'tabId': 21, 'frameId': 41}]
        self.assertTrue(pc_tab_selected(21, older))
        self.assertFalse(pc_tab_selected(1071600003, older))

    def test_stable_steamvr_names_each_pc_monitor(self):
        # As the Frame read them on 2026-12-04 while streaming from a Windows PC on Stable SteamVR.
        tabs = [{'name': 'Steam', 'overlay': '', 'tabId': 1587500003, 'frameId': 1587500001},
                {'name': 'Steam', 'overlay': '', 'tabId': 2934483651, 'frameId': 2934483649},
                {'name': 'Desktop 1', 'overlay': '', 'tabId': 2934483652, 'frameId': 2934483650},
                {'name': 'Desktop 2', 'overlay': '', 'tabId': 2934483653, 'frameId': 2934483651}]
        self.assertEqual([pc_tab_selected(tab['tabId'], tabs) for tab in tabs], [False, True, True, True])
        view = active_view({'keys': [], 'selected': 2934483652, 'tabs': tabs, 'visible': True})
        self.assertEqual((view['headset_tab'], view['stream_session']),
                         (1587500003, '2934483651,2934483652,2934483653'))
        self.assertFalse(pc_tab_selected(5, [{'name': 'Desktop 1x', 'overlay': '', 'tabId': 5, 'frameId': 7},
                                             {'name': 'Steam', 'overlay': '', 'tabId': 6, 'frameId': 8}]))

    def test_a_lone_desktop_tab_is_not_the_pcs(self):
        alone = [self.TABS[0], {'name': 'Desktop', 'overlay': '', 'tabId': 50, 'frameId': 90}]
        self.assertFalse(pc_tab_selected(50, alone))
        overlay = [dict(self.TABS[2], overlay='some.app'), self.TABS[3]]
        self.assertFalse(pc_tab_selected(1071600010, overlay))

    def test_stream_startup_identifies_the_headset_library_separately(self):
        view = active_view({'keys': [], 'selected': 1071600011, 'tabs': self.TABS, 'visible': True})
        self.assertTrue(view['pc_tab'])
        self.assertEqual(view['headset_tab'], 1071600003)
        self.assertEqual(view['stream_session'], '1071600010,1071600011,1071600012')
        self.assertTrue(view['visible'])

    def test_older_and_odd_answers(self):
        self.assertEqual(active_view(['valve.steam.desktop']), {'keys': ['valve.steam.desktop'], 'pc_tab': False})
        self.assertEqual(active_view(None), {'keys': [], 'pc_tab': False})
        self.assertEqual(active_view({'keys': ['a b'], 'selected': 'x', 'tabs': 'no'}), {'keys': [], 'pc_tab': False})
        self.assertEqual(active_view({'keys': ['k'], 'selected': 1071600011, 'tabs': self.TABS}),
                         {'keys': ['k'], 'pc_tab': True})


if __name__ == '__main__':
    unittest.main()
