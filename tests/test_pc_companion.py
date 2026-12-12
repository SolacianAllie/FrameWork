"""PC companion: stuck-capture detection, log following, auth, and the Frame-side client."""
import asyncio
import json
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'pc'))
import framework_pc as pc  # noqa: E402

from framework.config import Store  # noqa: E402
from framework.pc_companion import Companion, streaming_peers  # noqa: E402
from framework.server import FrameWork  # noqa: E402

HANG = """[2026-11-08 16:22:22] >>> Starting desktop stream
[2026-11-08 16:22:22] CDesktopCapturePipeWire: Start signal received.
[2026-11-08 16:22:23] CDesktopCapturePipeWire: PipeWire stream state changed to connecting
[2026-11-08 16:22:23] CDesktopCapturePipeWire: PipeWire stream state changed to streaming
[2026-11-08 16:22:35] CDesktopCapturePipeWire: Stopping capture session
[2026-11-08 16:22:35] >>> Stopped desktop stream
[2026-11-08 16:22:35] ../tier0/threadtools.cpp (3936) : Tried to create a thread that has already been created!
[2026-11-08 16:22:35] >>> Starting desktop stream
[2026-11-08 16:22:35] CDesktopCapturePipeWire: Start signal received.
"""
RESTART = '[2026-11-08 16:36:17] steam.sh[1]: Starting SteamRT3 Steam\n'


def feed(monitor, text):
    for line in text.splitlines():
        monitor.feed(line)


class MonitorTests(unittest.TestCase):
    def test_thread_assertion_before_start_is_stuck_until_steam_restarts(self):
        m = pc.CaptureMonitor()
        feed(m, HANG)
        self.assertEqual(m.public()['state'], 'stuck')
        self.assertEqual(m.hangs, 1)
        feed(m, '[2026-11-08 16:23:00] CDesktopCapturePipeWire: Start signal received.\n')
        self.assertEqual(m.public()['state'], 'stuck', 'only a Steam restart clears it')
        feed(m, RESTART)
        self.assertEqual(m.public()['state'], 'idle')

    def test_start_that_never_connects_times_out(self):
        m = pc.CaptureMonitor()
        feed(m, '[2026-11-08 10:00:00] CDesktopCapturePipeWire: Start signal received.\n')
        start = m.since
        m.check(start + 5)
        self.assertEqual(m.state, 'starting')
        m.check(start + pc.STUCK_AFTER + 1)
        self.assertEqual(m.state, 'stuck')

    def test_normal_quick_restart_is_not_stuck(self):
        m = pc.CaptureMonitor()
        feed(m, HANG.replace('../tier0/threadtools.cpp (3936) : Tried to create a thread that has already been created!',
                             'unrelated') + '[2026-11-08 16:22:36] CDesktopCapturePipeWire: PipeWire stream state changed to connecting\n')
        self.assertEqual(m.state, 'streaming')
        self.assertEqual(m.hangs, 0)

    def test_follower_reads_appends_and_resets_on_rotation(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / 'console-linux.txt'
            log.write_text(HANG[:200])
            m = pc.CaptureMonitor()
            follower = pc.LogFollower(log, m)
            follower.poll()
            with log.open('a') as stream:
                stream.write(HANG[200:])
            follower.poll()
            self.assertEqual(m.state, 'stuck')
            log.unlink()
            log.write_text('')
            follower.poll()
            self.assertEqual(m.state, 'idle')


class RuleTests(unittest.TestCase):
    def test_rule_detection_and_commands(self):
        with tempfile.TemporaryDirectory() as tmp:
            rules = Path(tmp) / 'kwinrulesrc'
            rules.write_text('[General]\nOrder=other\n\n[other]\nwmclass=x\n')
            self.assertFalse(pc.rule_installed(rules))
            commands = []

            def run(cmd, **_):
                commands.append(cmd)
                if cmd[0] == 'kwriteconfig6' and cmd[-1] != '--delete':
                    text = rules.read_text()
                    if cmd[4] == 'General':
                        text = text.replace('Order=other', 'Order=' + cmd[-1])
                    elif '[%s]' % pc.RULE not in text:
                        text += '\n[%s]\nwmclass=vrmonitor\n' % pc.RULE
                    rules.write_text(text)
            self.assertTrue(pc.set_rule(True, rules, run))
            self.assertIn(['kwriteconfig6', '--file', 'kwinrulesrc', '--group', 'General', '--key', 'Order',
                           'other,' + pc.RULE], commands)
            self.assertEqual(commands[-1][:3], ['qdbus6', 'org.kde.KWin', '/KWin'])


class ApiTests(unittest.TestCase):
    def test_transport_uses_validated_fresh_links_and_expires_capacity(self):
        self.service.monitor_capacity = 250
        with patch.object(pc.time, 'time', return_value=1000), \
                patch.object(pc.stream_budget.time, 'time', return_value=1000), \
                patch.object(pc.screensctl, 'state_dir', return_value=self.tmp):
            self.service.monitor_capacity_at = 999
            body = {'links': [{'name': 'Adapter', 'connected': True, 'quality': 'Excellent',
                               'packet_loss_percent': 0, 'ping_ms': 3}]}
            result = self.client.call('POST', '/screens/transport', body)
            self.assertTrue(result['measured'])
            self.assertEqual(result['usable_mbps'], 200)
            self.assertEqual(json.loads((self.tmp / 'screens_transport.json').read_text()), result)
            with self.assertRaisesRegex(ValueError, 'Invalid'):
                self.client.call('POST', '/screens/transport', {'links': [{'connected': True, 'name': 'Adapter', 'ping_ms': -1}]})
            self.assertEqual(self.client.call('GET', '/screens/transport')['active_links'], 1)
            self.service.monitor_capacity_at = 980
            self.assertFalse(self.client.call('GET', '/screens/transport')['measured'])

    def test_monitor_service_switch_accepts_only_a_boolean(self):
        with patch.object(pc.screensctl, 'service_status', return_value={'enabled': False}) as status, \
                patch.object(pc.screensctl, 'set_service_enabled', return_value={'enabled': False}) as change, \
                patch.object(pc.screensctl, 'monitor_startup', return_value={'enabled': False}) as startup:
            self.assertFalse(self.service.handle('GET', '/screens/service', {})['enabled'])
            status.assert_called_once_with()
            startup.reset_mock()
            result = self.service.handle('POST', '/screens/service', {'enabled': False})
            change.assert_called_once_with(False)
            startup.assert_called_once_with(Path(pc.__file__).resolve().parent, False)
            self.assertFalse(result['autostart']['enabled'])
            self.service.handle('POST', '/screens/startup', {'enabled': True})
            startup.assert_called_with(Path(pc.__file__).resolve().parent, True)
            for body in ({}, {'enabled': 0}, {'enabled': 'off'}, {'enabled': False, 'launch': True}):
                for path in ('/screens/service', '/screens/startup'):
                    with self.subTest(body=body, path=path), self.assertRaises(ValueError):
                        self.service.handle('POST', path, body)

    def test_screens_controls_are_validated_and_never_open_an_openvr_client(self):
        receipt = {'connected': True, 'features': {'curvature': True}}
        settings = {'schema_version': 1, 'screens': []}
        with patch.object(pc.screensctl, 'read_config', return_value=settings), patch.object(pc.screensctl, 'status', return_value=receipt), \
                patch.object(pc.screensctl, 'configure', return_value=settings) as configure:
            self.assertEqual(self.service.handle('GET', '/screens/controls', {}),
                             {'settings': settings, 'status': {**receipt, 'platform': 'linux', 'steamvr_running': True},
                              'budget': self.service.monitor_budget(), 'links': [], 'closed': None})
            body = {'action': 'set', 'screen': 'monitor-1', 'settings': {'curvature': 0.15}}
            self.assertEqual(self.service.handle('POST', '/screens/control', body)['settings'], settings)
            configure.assert_called_once_with('set', screen='monitor-1', value=None, settings={'curvature': 0.15})
            for action in ('pause', 'resume', 'link', 'unlink'):
                self.service.handle('POST', '/screens/control', {'action': action, 'screen': 'monitor-0'} if action in ('link', 'unlink') else {'action': action})
            for action in ('enable', 'disable', 'register', 'launch', 'quit', 'arbitrary'):
                with self.subTest(action=action), self.assertRaises(ValueError):
                    self.service.handle('POST', '/screens/control', {'action': action})
        # SteamVR closed: the list's data comes with the settings (screensctl.closed_workspace).
        self.vr['down'] = True
        with patch.object(pc.screensctl, 'read_config', return_value=settings), patch.object(pc.screensctl, 'status', return_value={'connected': False}), \
                patch.object(pc.screensctl, 'closed_workspace', return_value={'displays': []}) as away:
            report = self.service.handle('GET', '/screens/controls', {})
            self.assertEqual(report['closed'], {'displays': []})
            self.assertFalse(report['status']['steamvr_running'])
            away.assert_called_once_with(settings)

    def test_windows_steamvr_can_be_running_before_the_monitor_helper_connects(self):
        with patch.object(pc.hostos, 'WINDOWS', True), \
                patch.object(pc.screensctl, 'status', return_value={'connected': False}), \
                patch.object(pc.screensctl, 'closed_workspace', return_value={'displays': []}), \
                patch.object(pc.screensctl, 'state_dir', return_value=self.tmp):
            live = self.service.handle('GET', '/screens/controls', {})['status']
        self.assertEqual(live, {'connected': False, 'steamvr_running': True, 'platform': 'windows'})
        self.assertEqual(self.vr['calls'], [])

    def test_windows_mirror_device_is_written_to_steamvrs_audio_settings(self):
        import windows_audio
        fiio = '{0.0.0.00000000}.{11111111-0000-4000-8000-000000000001}'
        settings = {'audio_mirror': ('audio', 'enablePlaybackMirror', 'bool', False, None, None),
                    'audio_mirror_device': ('audio', 'playbackMirrorDevice', 'string', '', None, 255),
                    'audio_mirror_device_name': ('audio', 'playbackMirrorDeviceName', 'string', '', None, 255)}
        with patch.dict(pc.PC_SETTINGS, settings):
            self.service.vr_cache = (-pc.VR_CACHE, None)
            self.service.audio_mirror = windows_audio.SteamVRMirror(
                lambda: self.service.vr_settings().get('values') or {}, self.service.set_vr_setting, lambda: True,
                outputs=lambda: [{'name': fiio, 'label': 'Speakers (FiiO K5 Pro)'}])
            self.client.call('POST', '/audio-mirror', {'enabled': True})
            status = self.client.call('POST', '/audio-mirror', {'device': fiio})
            self.assertEqual((status['device'], status['speakers'], status['active']), (fiio, 'Speakers (FiiO K5 Pro)', True))
            self.assertEqual({key: value for (section, key), value in self.vr['store'].items() if section == 'audio'},
                             {'enablePlaybackMirror': True, 'playbackMirrorDevice': fiio,
                              'playbackMirrorDeviceName': 'Speakers (FiiO K5 Pro)'})
            self.assertEqual(self.client.call('GET', '/status')['audio_mirror']['device'], fiio)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        (self.tmp / 'log.txt').write_text(HANG)
        self.service = pc.Service('secret-token-0123456789abcdef', self.tmp / 'log.txt', self.tmp / 'rules', self.tmp)
        self.service.follower.poll()
        # A fake SteamVR: OpenVR calls go to fake_call, and like vrserver it saves what is set to
        # config/steamvr.vrsettings, which is where status polls read from.
        self.vr = {'store': {('driver_vrlink', 'allowMultipleLinks'): True}, 'calls': [], 'down': False,
                   'saves': True}
        self.service.steam = self.tmp / 'Steam'
        (self.service.steam / 'config').mkdir(parents=True)

        def save():
            saved = {}
            for (section, key), value in self.vr['store'].items():
                saved.setdefault(section, {})[key] = value
            (self.service.steam / 'config' / 'steamvr.vrsettings').write_text(json.dumps(saved))
        save()

        def fake_call(ops):
            self.vr['calls'].append(ops)
            if self.vr['down']:
                raise RuntimeError('SteamVR is not running')
            replies = []
            for section, key, kind, value in ops:
                if value is not None:
                    self.vr['store'][(section, key)] = value
                replies.append({'value': self.vr['store'].get((section, key))})
            if self.vr['saves']:
                save()
            return replies
        self.service.vr.call = fake_call
        self.service.vr_up = lambda: not self.vr['down']
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), pc.make_handler(self.service))
        self.addCleanup(self.server.server_close)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.shutdown)
        self.port = self.server.server_address[1]
        self.pairing = self.tmp / 'pc_companion.json'
        self.pairing.write_text(json.dumps({'token': 'secret-token-0123456789abcdef', 'port': self.port,
                                            'hosts': ['127.0.0.1']}))
        self.client = Companion(self.pairing, self.tmp / 'no-tcp-table')

    def test_status_round_trip(self):
        status = self.client.call('GET', '/status')
        self.assertEqual(status['capture']['state'], 'stuck')

    def test_screens_status_uses_private_socket_adapter_only(self):
        receipt = {'ok': True, 'connected': True, 'phase': 'capturing'}
        with patch.object(pc.screensctl, 'status', return_value=receipt) as status:
            self.assertEqual(self.client.call('GET', '/screens'), receipt)
            status.assert_called_once_with()

    def test_screens_docking_endpoint_handles_an_older_helper(self):
        with patch.object(pc.screensctl, 'status', return_value={'connected': True}):
            receipt = self.client.call('GET', '/screens/docking')
        self.assertFalse(receipt['available'])
        self.assertFalse(receipt['frame_attachment_ready'])
        self.assertIsNone(receipt['snapshot'])

    def test_wrong_token_refused(self):
        self.pairing.write_text(json.dumps({'token': 'x' * 30, 'port': self.port, 'hosts': ['127.0.0.1']}))
        with self.assertRaisesRegex(ValueError, 'Not paired'):
            self.client.call('GET', '/status')

    def test_repair_requires_confirmation(self):
        with patch.object(self.service.repairer, 'start') as start:
            with self.assertRaisesRegex(ValueError, 'confirmation'):
                self.client.call('POST', '/repair', {})
            start.assert_not_called()
            self.client.call('POST', '/repair', {'confirm': True})
            start.assert_called_once()

    def test_stop_game_endpoint_requires_confirmation_and_exact_scope(self):
        calls = []
        self.service.run = lambda command, **kwargs: calls.append(command)
        game = {'app_id': 620, 'scope': 'app-steam-app620-4.scope', 'name': 'Portal 2'}
        with patch.object(pc, 'running_games', return_value=[game]):
            with self.assertRaisesRegex(ValueError, 'confirmation'):
                self.client.call('POST', '/stop-game', {'app_id': 620, 'scope': game['scope']})
            with self.assertRaisesRegex(ValueError, 'no longer running'):
                self.client.call('POST', '/stop-game', {'app_id': 620,
                    'scope': 'app-steam-app620-5.scope', 'confirm': True})
            self.assertEqual(calls, [])
            self.client.call('POST', '/stop-game', {'app_id': 620,
                'scope': game['scope'], 'confirm': True})
        self.assertEqual(calls[-1][-1], game['scope'])

    def test_vr_settings_read_with_defaults_and_write(self):
        values = self.client.call('GET', '/status')['vr']['values']
        self.assertTrue(values['multilink'])
        self.assertEqual(values['foveated_angle'], 0, 'unset settings report their default')
        self.assertEqual(values['encode_sharpening_strength'], 0.45)
        self.assertTrue(values['floor_reflections'], 'floor reflections default on')
        status = self.client.call('POST', '/vr-setting', {'name': 'floor_reflections', 'value': False})
        self.assertFalse(status['vr']['values']['floor_reflections'])
        self.assertIn([['dashboard', 'enableLTCReflections', 'bool', False]], self.vr['calls'])
        status = self.client.call('POST', '/vr-setting', {'name': 'foveated_angle', 'value': -6})
        self.assertEqual(status['vr']['values']['foveated_angle'], -6)
        self.assertIn([['steamvr', 'preferredFoveatedAngle', 'int', -6]], self.vr['calls'])
        status = self.client.call('POST', '/multilink', {'enabled': False})
        self.assertFalse(status['vr']['values']['multilink'], 'the 1.0.14 Multi-Link endpoint still works')

    def test_status_polls_never_connect_to_steamvr(self):
        for _ in range(4):
            self.service.vr_cache = (-1e9, None)
            self.assertTrue(self.client.call('GET', '/status')['vr']['values']['multilink'])
        self.assertEqual(self.vr['calls'], [], 'reads come from the settings file, not an OpenVR client')

    def test_a_written_value_shows_before_steamvr_saves_it(self):
        self.vr['saves'] = False
        status = self.client.call('POST', '/vr-setting', {'name': 'osc', 'value': True})
        self.assertTrue(status['vr']['values']['osc'], 'the file still says off')
        self.vr['saves'] = True
        self.client.call('POST', '/vr-setting', {'name': 'osc_face', 'value': True})
        self.service.vr_cache = (-1e9, None)
        self.assertTrue(self.client.call('GET', '/status')['vr']['values']['osc'])
        self.assertEqual(self.service.vr_pending, {}, 'saved values replace the pending ones')

    def test_vr_settings_are_allowlisted_and_range_checked(self):
        for body, message in (({'name': 'steamvr/anything', 'value': True}, 'Unknown setting'),
                              ({'name': 'foveated_angle', 'value': 45}, 'out of range'),
                              ({'name': 'foveated_angle', 'value': 1.5}, 'whole number'),
                              ({'name': 'osc', 'value': 'yes'}, 'on or off'),
                              ({'name': 'encode_sharpening_strength', 'value': True}, 'number')):
            with self.assertRaisesRegex(ValueError, message):
                self.client.call('POST', '/vr-setting', body)
        self.assertFalse([ops for ops in self.vr['calls'] if ops[0][3] is not None], 'nothing invalid was written')

    def test_vr_settings_set_while_steamvr_is_down_wait_for_it(self):
        self.vr['down'] = True
        self.service.vr_cache = (-1e9, None)
        vr = self.client.call('GET', '/status')['vr']
        self.assertTrue(vr['values']['multilink'], 'as SteamVR last saved them')
        self.assertEqual(vr['held'], [])
        vr = self.client.call('POST', '/vr-setting', {'name': 'osc', 'value': True})['vr']
        self.assertEqual((vr['values']['osc'], vr['held']), (True, ['osc']))
        with self.assertRaisesRegex(ValueError, 'out of range'):
            self.client.call('POST', '/vr-setting', {'name': 'foveated_angle', 'value': 45})
        self.assertEqual(self.vr['calls'], [], 'nothing connects to a SteamVR that is not running')
        # Kept across a restart of the service.
        again = pc.Service('x' * 32, self.tmp / 'log.txt', self.tmp / 'rules', self.tmp)
        self.assertEqual(again.held.values, {'osc': True})
        # Written once SteamVR has settled, through the running vrserver as always.
        clock = [1000.]
        self.service.held.clock = lambda: clock[0]
        self.service.apply_held()
        self.vr['down'] = False
        self.service.apply_held()
        self.assertEqual(self.vr['calls'], [], 'not while SteamVR is still starting')
        clock[0] += 21
        self.service.apply_held()
        self.assertEqual(self.vr['calls'], [[['driver_vrlink', 'useOSC', 'bool', True]]])
        vr = self.client.call('GET', '/status')['vr']
        self.assertEqual((vr['values']['osc'], vr['held']), (True, []))
        self.service.apply_held()
        self.assertEqual(len(self.vr['calls']), 1)

    def test_vr_settings_without_steamvr_installed(self):
        (self.service.steam / 'config' / 'steamvr.vrsettings').unlink()
        self.service.vr_cache = (-1e9, None)
        self.assertEqual(self.client.call('GET', '/status')['vr'], {'values': None, 'reason': 'SteamVR is not installed'})

    def test_vr_devices_endpoint_is_cached_and_survives_steamvr_down(self):
        calls = []

        def tracked():
            calls.append(1)
            if len(calls) > 1:
                raise RuntimeError('SteamVR is not running')
            return [{'index': 3, 'class': 'tracker', 'model': 'VIVE Tracker'}]
        with patch.object(pc.vrsettings, 'tracked', tracked):
            self.assertEqual(self.client.call('GET', '/vr-devices')['devices'][0]['model'], 'VIVE Tracker')
            self.client.call('GET', '/vr-devices')
            self.assertEqual(len(calls), 1, 'Frame polls reuse a recent reading')
            self.service.tracked_cache = (-1e9, [])
            self.assertEqual(self.client.call('GET', '/vr-devices'), {'devices': []})
            self.vr['down'] = True
            self.service.tracked_cache = (-1e9, [])
            self.assertEqual(self.client.call('GET', '/vr-devices'), {'devices': []})
            self.assertEqual(len(calls), 2, 'nothing is started while SteamVR is not running')

    def test_unreachable_is_connection_error(self):
        self.server.shutdown()
        self.server.server_close()
        with self.assertRaises(ConnectionError):
            self.client.call('GET', '/status')


class RouteTests(unittest.TestCase):
    def test_the_api_the_frames_use_is_kept(self):
        """Frames of every version call these, so none may disappear or change method."""
        self.assertEqual(set(pc.ROUTES), {
            'GET /status', 'GET /vr-devices', 'POST /vr-setting', 'POST /multilink', 'POST /prevention',
            'POST /auto-repair', 'POST /repair', 'POST /stop-game', 'POST /audio-mirror',
            'POST /keyboard/events', 'POST /keyboard/switch', 'POST /keyboard/settings',
            'GET /screens', 'GET /screens/controls', 'POST /screens/control', 'POST /screens/keyboard',
            'POST /screens/theme', 'GET /screens/transport', 'POST /screens/transport', 'GET /screens/service',
            'POST /screens/service', 'POST /screens/startup', 'GET /screens/docking', 'POST /screens/docking'})
        with self.assertRaises(LookupError):
            pc.Service.handle(None, 'DELETE', '/status', {})

    def test_switches_take_only_true_or_false(self):
        self.assertIs(pc.switch_value({'enabled': False}), False)
        self.assertIs(pc.switch_value({'enabled': True, 'other': 1}), True)
        for bad, exact in (({}, False), ({'enabled': 1}, False), ({'enabled': True, 'other': 1}, True)):
            with self.assertRaises(ValueError):
                pc.switch_value(bad, exact)


class EncryptedTransportTests(unittest.TestCase):
    """From the network the companion speaks TLS with a pinned certificate; the token never goes in the clear."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.cert, self.key = self.tmp / 'tls.crt', self.tmp / 'tls.key'
        context = pc.tls_context(self.cert, self.key)
        if context is None:
            self.skipTest('openssl is not available')
        (self.tmp / 'log.txt').write_text('')
        self.service = pc.Service('secret-token-0123456789abcdef', self.tmp / 'log.txt', self.tmp / 'rules', self.tmp)
        self.seen = []
        handle = self.service.handle
        self.service.handle = lambda *args: (self.seen.append(args[1]), handle(*args))[1]
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), pc.make_handler(self.service, context))
        self.addCleanup(self.server.server_close)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.shutdown)
        self.port = self.server.server_address[1]
        self.pairing = self.tmp / 'pc_companion.json'

    def _client(self, **extra):
        self.pairing.write_text(json.dumps({'token': 'secret-token-0123456789abcdef', 'port': self.port,
                                            'hosts': ['127.0.0.1'], **extra}))
        return Companion(self.pairing, self.tmp / 'no-tcp-table')

    def test_pinned_certificate_round_trip(self):
        pairing = pc.write_pairing('secret-token-0123456789abcdef', self.tmp / 'pairing.json', self.cert)
        self.assertRegex(pairing['fingerprint'], r'^[0-9a-f]{64}$')
        self.assertEqual(oct((self.tmp / 'pairing.json').stat().st_mode & 0o777), '0o600')
        self.assertEqual(oct(self.key.stat().st_mode & 0o777), '0o600')
        status = self._client(fingerprint=pairing['fingerprint']).call('GET', '/status')
        self.assertIn('capture', status)
        self.assertEqual(self.seen, ['/status'])

    def test_wrong_certificate_never_receives_the_token(self):
        with self.assertRaisesRegex(ConnectionError, 'different certificate'):
            self._client(fingerprint='0' * 64).call('GET', '/status')
        self.assertEqual(self.seen, [])

    def test_plain_http_from_the_network_is_refused(self):
        with patch.object(pc, 'is_loopback', return_value=False):
            with self.assertRaisesRegex(ValueError, 'encrypted connection'):
                self._client().call('GET', '/status')
        self.assertEqual(self.seen, [])

    def test_plain_http_on_this_pc_still_works_for_the_gui(self):
        self.assertIn('capture', self._client().call('GET', '/status'))

    def _pinned(self):
        # POST /prevention runs kwriteconfig6, which writes into ~/.config by file name: never for real.
        rule = patch.object(pc, 'set_rule', return_value=False)
        rule.start()
        self.addCleanup(rule.stop)
        pairing = pc.write_pairing('secret-token-0123456789abcdef', self.tmp / 'pairing.json', self.cert)
        client = self._client(fingerprint=pairing['fingerprint'])
        self.addCleanup(client.close)
        return client

    def test_one_tls_connection_serves_many_requests(self):
        import framework.pc_companion as companion
        client = self._pinned()
        with patch.object(companion, '_connect', wraps=companion._connect) as connect:
            for _ in range(5):
                self.assertIn('capture', client.call('GET', '/status'))
            client.call('POST', '/prevention', {'enabled': False})
        self.assertEqual(connect.call_count, 1, 'a handshake (and certificate check) once, not per request')
        self.assertEqual(self.seen, ['/status'] * 5 + ['/prevention'])
        # Past IDLE_SECONDS a kept connection is closed and a new one made.
        later = companion.time.monotonic() + companion.IDLE_SECONDS + 1
        with patch.object(companion, '_connect', wraps=companion._connect) as connect, \
                patch.object(companion.time, 'monotonic', return_value=later):
            client.call('GET', '/status')
        self.assertEqual(connect.call_count, 1)

    def test_an_error_reply_ends_its_connection(self):
        client = self._pinned()
        client.call('GET', '/status')
        self.assertEqual(len(client._kept), 1)
        with self.assertRaises(ValueError):
            client.call('POST', '/repair', {})  # refused without confirmation: 400 and Connection: close
        self.assertEqual(client._kept, [])
        self.assertIn('capture', client.call('GET', '/status'))

    def test_a_dropped_connection_is_retried_only_when_safe(self):
        import http.client
        import framework.pc_companion as companion
        client = self._pinned()
        client.call('GET', '/status')
        # The PC restarted: its end of the kept connection is gone and the reply never comes.
        stale = lambda: SimpleNamespace(request=lambda *a, **k: None, close=lambda: None,
                                        getresponse=lambda: (_ for _ in ()).throw(http.client.RemoteDisconnected('closed')))
        key = client._kept[0][0]
        client._kept = [(key, stale(), companion.time.monotonic())]
        self.seen.clear()
        self.assertIn('capture', client.call('GET', '/status'), 'a read is asked again on a new connection')
        self.assertEqual(self.seen, ['/status'])
        client._kept = [(key, stale(), companion.time.monotonic())]
        with self.assertRaises(ConnectionError):
            client.call('POST', '/prevention', {'enabled': False})
        self.assertEqual(self.seen, ['/status'], 'a change that may have arrived is never sent twice')
        # A request that could not even be written is safe to send on a new connection.
        unsent = SimpleNamespace(request=lambda *a, **k: (_ for _ in ()).throw(BrokenPipeError()), close=lambda: None)
        client._kept = [(key, unsent, companion.time.monotonic())]
        client.call('POST', '/prevention', {'enabled': False})
        self.assertEqual(self.seen, ['/status', '/prevention'])

    def test_paired_follows_the_pairing_file(self):
        # Asked with every published state (Monitors is greyed out without a PC), read again only on change.
        import framework.pc_companion as companion
        client = self._client()
        self.assertTrue(client.paired())
        with patch.object(companion, 'load_pairing', side_effect=AssertionError('read again')):
            self.assertTrue(client.paired(), 'unchanged: not read again')
        self.pairing.unlink()
        self.assertFalse(client.paired())
        self._client(fingerprint='not-hex')
        self.assertFalse(client.paired())
        self._client()
        self.assertTrue(client.paired())

    def test_malformed_fingerprint_is_not_a_pairing(self):
        client = self._client(fingerprint='not-hex')
        self.assertFalse(client.paired())
        with self.assertRaises(LookupError):
            client.call('GET', '/status')


class AutoRepairTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'auto_repair.json'
        self.games = []
        self.auto = pc.AutoRepair(self.path, games=lambda: self.games)
        self.monitor = pc.CaptureMonitor()
        self.starts = []
        self.repairer = SimpleNamespace(state='idle', start=lambda: self.starts.append(1))

    def stuck(self, at):
        self.monitor._stuck(at, 'Steam could not start a new capture thread')

    def step(self, now, steam=True):
        return self.auto.step(self.monitor, self.repairer, lambda: steam, now)

    def test_off_by_default_and_persisted(self):
        self.stuck(1000)
        self.assertIsNone(self.step(1100))
        self.auto.set_enabled(True)
        self.assertTrue(pc.AutoRepair(self.path).enabled)
        with self.assertRaises(ValueError):
            self.auto.set_enabled('yes')

    def test_waits_then_restarts_once_per_episode_and_judges_the_result(self):
        self.auto.set_enabled(True)
        self.stuck(1000)
        self.assertIsNone(self.step(1010), 'not stuck long enough yet')
        self.assertEqual(self.step(1025), 'restart')
        self.assertIsNone(self.step(1026), 'one restart per stuck episode')
        self.assertEqual(self.auto.history[-1]['result'], 'pending')
        self.monitor.reset()  # Steam came back: the capture is no longer stuck
        self.step(1025 + pc.AUTO_CHECK_AFTER)
        self.assertEqual(self.auto.history[-1]['result'], 'fixed')
        self.assertEqual(len(self.starts), 1)

    def test_never_while_a_game_runs(self):
        self.auto.set_enabled(True)
        self.games = [{'name': 'Half-Life: Alyx', 'app_id': 546560, 'scope': 'x'}]
        self.stuck(1000)
        self.assertEqual(self.step(1030), 'skipped')
        self.assertIn('game is running', self.auto.history[-1]['detail'])
        self.assertEqual(self.starts, [])

    def test_cooldown_and_daily_limit(self):
        self.auto.set_enabled(True)
        now = 10_000.0
        for _ in range(pc.AUTO_PER_DAY):
            self.stuck(now)
            self.assertEqual(self.step(now + 30), 'restart')
            self.stuck(now + 60)
            self.assertIsNone(self.step(now + 90), 'cooldown')
            now += pc.AUTO_COOLDOWN + 100
        self.stuck(now)
        self.assertEqual(self.step(now + 30), 'skipped')
        self.assertIn('times today', self.auto.history[-1]['detail'])
        self.assertEqual(len(self.starts), pc.AUTO_PER_DAY)

    def test_unfixed_restart_is_recorded(self):
        self.auto.set_enabled(True)
        self.stuck(1000)
        self.step(1030)
        self.step(1030 + pc.AUTO_CHECK_AFTER)  # still stuck
        self.assertEqual(self.auto.history[-1]['result'], 'not fixed')


class FakeSystem:
    """A fake /proc whose processes die when signalled, plus a clock that sleep advances."""

    def __init__(self, root):
        self.proc, self.home, self.now, self.commands = root / 'proc', root / 'home', 0.0, []
        self.proc.mkdir()
        (self.home / '.steam').mkdir(parents=True)
        self.steam = pc.STEAM_ROOT
        self.ignores_shutdown = True
        self.starts = True
        self.vr_starts = 1   # SteamVR appears after this many launch requests (0: never)

    def add(self, pid, exe, unit):
        d = self.proc / str(pid)
        d.mkdir()
        (d / 'fd').mkdir()
        (d / 'exe').symlink_to(exe)
        (d / 'cgroup').write_text('0::/user.slice/user@1000.service/app.slice/%s\n' % unit)
        (d / 'cmdline').write_bytes(b'\0'.join([str(exe).encode(), b'-pipewire', b'-vrlinkforceenable']) + b'\0')

    def remove(self, pid):
        d = self.proc / str(pid)
        if d.exists():
            for f in (d / 'fd').iterdir():
                f.unlink()
            (d / 'fd').rmdir()
            for f in d.iterdir():
                f.unlink()
            d.rmdir()

    def run(self, cmd, **_):
        self.commands.append(cmd)
        if cmd[:2] == ['steam', '-shutdown'] and not self.ignores_shutdown:
            self.remove(100)
        if cmd[:3] == ['systemctl', '--user', 'kill']:
            for d in list(self.proc.iterdir()):
                if any(u in (d / 'cgroup').read_text() for u in cmd[4:]):
                    self.remove(int(d.name))
        if cmd[:2] == ['steam', 'steam://rungameid/250820'] and self.vr_starts:
            self.vr_starts -= 1
            if not self.vr_starts:
                self.add(950, self.steam / 'steamapps/common/SteamVR/bin/linux64/vrserver', 'app-steam-app250820-10.scope')
        if cmd[0] == 'systemd-run' and self.starts:
            self.add(900, self.steam / 'steamrt64/steam', cmd[cmd.index('--unit') + 1] + '.service')
            (self.proc / '900/fd/5').symlink_to(self.home / '.steam/steam.pipe')
            (self.home / '.steam/steam.pid').write_text('900\n')

    def kill(self, pid, sig):
        self.remove(pid)

    def sleep(self, seconds):
        self.now += seconds

    def repairer(self):
        return pc.Repairer(run=self.run, proc=self.proc, sleep=self.sleep, clock=lambda: self.now,
                           kill=self.kill, home=self.home)


class RepairTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.sys = FakeSystem(Path(tmp.name))
        steam, client = self.sys.steam, 'app-steam@c1d1.service'
        self.sys.add(100, steam / 'steamrt64/steam', client)
        self.sys.add(101, steam / 'steamrt64/pv-runtime/srt-logger', client)
        self.sys.add(102, '/usr/lib/pressure-vessel/from-host/libexec/pv-adverb', client)
        self.sys.add(200, steam / 'steamapps/common/SteamVR/bin/linux64/vrserver', 'app-steam-app250820-9.scope')
        self.sys.add(201, '/usr/libexec/steam-runtime-tools-0/srt-logger', 'app-steam-app250820-9.scope')
        self.sys.add(300, steam / 'steamapps/common/SomeGame/game', 'app-steam-app620-4.scope')
        self.sys.add(301, '/usr/lib/pressure-vessel/from-host/libexec/pv-adverb', 'app-steam-app620-4.scope')
        self.sys.add(400, '/usr/bin/zsh', 'app-org.kde.konsole-1.scope')
        self.args = Path(tempfile.mkdtemp(dir=tmp.name)) / 'args.json'
        patcher = patch.object(pc, 'ARGS_FILE', self.args)
        patcher.start()
        self.addCleanup(patcher.stop)

    def alive(self):
        return sorted(int(d.name) for d in self.sys.proc.iterdir())

    def test_related_is_client_runtime_and_steamvr_only(self):
        pids, units = pc.steam_related(self.sys.proc)
        self.assertEqual(sorted(pids), [100, 101, 102, 200, 201])
        self.assertEqual(units, ['app-steam-app250820-9.scope', 'app-steam@c1d1.service'])

    def test_running_games_excludes_steamvr_and_protected_processes(self):
        self.assertEqual(pc.running_games(self.sys.proc), [
            {'app_id': 620, 'scope': 'app-steam-app620-4.scope', 'name': 'Steam app 620'}])
        self.sys.add(302, self.sys.steam / 'steamapps/common/SteamVR/bin/linux64/vrserver',
                     'app-steam-app620-4.scope')
        self.assertEqual(pc.running_games(self.sys.proc), [])

    def test_stop_game_rechecks_exact_scope_before_signalling(self):
        service = pc.Service('x' * 32)
        commands = []
        service.run = lambda command, **kwargs: commands.append(command)
        service.status = lambda: {'ok': True}
        with patch.object(pc, 'running_games', lambda: [
                {'app_id': 620, 'scope': 'app-steam-app620-4.scope', 'name': 'Steam app 620'}]):
            with self.assertRaisesRegex(ValueError, 'no longer running'):
                service.stop_game(620, 'app-steam-app620-5.scope')
            with self.assertRaisesRegex(ValueError, 'Invalid game identity'):
                service.stop_game(250820, 'app-steam-app250820-9.scope')
            self.assertEqual(service.stop_game(620, 'app-steam-app620-4.scope'), {'ok': True})
        self.assertEqual(commands, [[
            'systemctl', '--user', 'kill', '--signal=TERM', '--kill-whom=all',
            'app-steam-app620-4.scope']])

    def test_stalled_steam_and_steamvr_are_closed_then_steam_is_verified_up(self):
        r = self.sys.repairer()
        r._run()
        self.assertEqual((r.state, r.message), ('idle', 'Steam and SteamVR restarted'))
        self.assertEqual(self.alive(), [300, 301, 400, 900, 950], 'other games and terminals survive')
        order = [c[1] if c[0] == 'steam' else c[0] for c in self.sys.commands if c[0] in ('steam', 'systemd-run')]
        self.assertEqual(order, ['-shutdown', 'systemd-run', 'steam://rungameid/250820'])
        launch = next(c for c in self.sys.commands if c[0] == 'systemd-run')
        self.assertEqual(launch[-3:], ['steam', '-pipewire', '-vrlinkforceenable'])
        unit = launch[launch.index('--unit') + 1]
        self.assertRegex(unit, r'^app-steam@[0-9a-f]+\.service$', 'portal must see app id "steam"')
        self.assertRegex(unit, pc.STEAM_UNIT)
        self.assertRegex('app-steam@autostart.service', pc.STEAM_UNIT)
        kills = [c for c in self.sys.commands if c[:3] == ['systemctl', '--user', 'kill']]
        self.assertEqual(kills[0][3], '--signal=SIGTERM')

    def test_relaunch_that_never_comes_up_fails(self):
        self.sys.starts = False
        r = self.sys.repairer()
        r._run()
        self.assertEqual(r.state, 'failed')
        self.assertIn('did not start', r.message)

    def test_steamvr_launch_is_retried_once(self):
        self.sys.vr_starts = 2
        r = self.sys.repairer()
        r._run()
        self.assertEqual(r.state, 'idle')
        self.assertEqual(sum(c[:2] == ['steam', 'steam://rungameid/250820'] for c in self.sys.commands), 2)

    def test_steamvr_that_never_starts_fails_with_guidance(self):
        self.sys.vr_starts = 0
        r = self.sys.repairer()
        r._run()
        self.assertEqual(r.state, 'failed')
        self.assertIn('SteamVR did not start', r.message)

    def test_flags_remembered_after_steam_is_gone(self):
        self.assertEqual(pc.steam_args(self.sys.proc), ['-pipewire', '-vrlinkforceenable'])
        self.sys.remove(100)
        self.assertEqual(pc.steam_args(self.sys.proc), ['-pipewire', '-vrlinkforceenable'])


class ShareGrantTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.steam = Path(tmp.name)
        config = self.steam / 'userdata/42/config'
        config.mkdir(parents=True)
        (config / 'localconfig.vdf').write_text('"streaming_v2"\n{\n\t\t"DesktopCaptureRestoreToken"\t\t"QJcs7r_knn3x8hJej08ShA"\n}\n')
        self.store = {'QJcs7r_knn3x8hJej08ShA': {'': 'yes'}}
        self.calls = []

    def portal(self, cmd, **_):
        self.calls.append(cmd)
        method = cmd[cmd.index('--method') + 1].rsplit('.', 1)[1]
        if method == 'Lookup':
            token = cmd[-1]
            if token not in self.store:
                return SimpleNamespace(returncode=1, stdout='')
            apps = ', '.join("'%s': ['%s']" % kv for kv in self.store[token].items())
            return SimpleNamespace(returncode=0, stdout="({%s}, <('KDE', uint32 1, <[byte 0x00]>)>)\n" % apps)
        _, _, token, app, perms = cmd[-5:]
        self.store[token][app] = 'yes'
        return SimpleNamespace(returncode=0, stdout='()')

    def test_saved_token_is_granted_to_steam_and_unlabelled_launches(self):
        self.assertEqual(pc.saved_share_tokens(self.steam), ['QJcs7r_knn3x8hJej08ShA'])
        self.assertTrue(pc.keep_share_grants(self.steam, self.portal))
        self.assertEqual(self.store['QJcs7r_knn3x8hJej08ShA'], {'': 'yes', 'steam': 'yes'})
        sets = [c for c in self.calls if c[c.index('--method') + 1].endswith('SetPermission')]
        self.assertEqual(sets[0][-5:], ['screencast', 'false', 'QJcs7r_knn3x8hJej08ShA', 'steam', "['yes']"])
        self.calls.clear()
        self.assertTrue(pc.keep_share_grants(self.steam, self.portal))
        self.assertFalse([c for c in self.calls if 'SetPermission' in c[c.index('--method') + 1]], 'idempotent')

    def test_unknown_token_is_left_alone(self):
        self.store.clear()
        self.assertFalse(pc.keep_share_grants(self.steam, self.portal))
        self.assertFalse([c for c in self.calls if 'SetPermission' in c[c.index('--method') + 1]])


class ClientTests(unittest.TestCase):
    def test_streaming_peers_from_tcp_table(self):
        with tempfile.TemporaryDirectory() as tmp:
            table = Path(tmp) / 'tcp'
            # 10.35.78.1:39387 -> 10.35.78.21:27036 established; and an unrelated listen socket.
            table.write_text('  sl  local_address rem_address   st\n'
                             '   0: 014E230A:99DB 154E230A:699C 01 0\n'
                             '   1: 00000000:0016 00000000:0000 0A 0\n'
                             # 10.100.10.148:55255 -> 10.100.10.54:27037 (newer Steam clients).
                             '   2: 940A640A:D7D7 360A640A:699D 01 0\n'
                             # A closed 27037 connection is ignored.
                             '   3: 940A640A:D7D8 370A640A:699D 06 0\n')
            self.assertEqual(streaming_peers(table), ['10.35.78.21', '10.100.10.54'])


class TweaksRpcTests(unittest.IsolatedAsyncioTestCase):
    async def test_pc_capture_switch_remains_available_with_frame_monitors_disabled(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = FrameWork(Store(Path(tmp) / 'layout.json'))
            app.store.mutate(lambda c: c['modules']['screens'].update(enabled=False))
            calls = []
            app.pc.call = lambda *args: calls.append(args) or {'enabled': False}
            self.assertFalse((await app.rpc('main', {'action': 'screens_service_status'}))['enabled'])
            await app.rpc('main', {'action': 'screens_service_enabled', 'arg': {'enabled': False}})
            self.assertEqual(calls, [('GET', '/screens/service'), ('POST', '/screens/service', {'enabled': False})])
            with self.assertRaises(ValueError):
                await app.rpc('main', {'action': 'screens_service_enabled', 'arg': {'enabled': 1}})

    async def test_stop_pc_game_requires_confirmation_and_passes_exact_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = FrameWork(Store(Path(tmp) / 'layout.json'))
            calls = []
            app.pc.call = lambda method, path, body=None: calls.append((method, path, body)) or {}

            async def pc_status():
                return {'paired': True, 'status': {'games': []}}

            async def frame_vr_settings():
                return {'values': None}
            app.pc_status = pc_status
            app.frame_vr_settings = frame_vr_settings
            with self.assertRaisesRegex(ValueError, 'confirmation'):
                await app.rpc('main', {'action': 'stop_pc_game', 'arg': {
                    'app_id': 620, 'scope': 'app-steam-app620-4.scope'}})
            self.assertEqual(calls, [])
            await app.rpc('main', {'action': 'stop_pc_game', 'arg': {
                'app_id': 620, 'scope': 'app-steam-app620-4.scope', 'confirm': True}})
            self.assertEqual(calls, [('POST', '/stop-game', {
                'app_id': 620, 'scope': 'app-steam-app620-4.scope', 'confirm': True})])

    async def test_unpaired_and_disabled(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = FrameWork(Store(Path(tmp) / 'layout.json'))
            app.publish = lambda: asyncio.sleep(0)

            def frame_down(ops):
                raise RuntimeError('SteamVR is not running')
            app.frame_vr.call = frame_down

            async def not_streaming():
                return {'active': False, 'links': 0}
            app.streaming_active = not_streaming
            self.assertEqual(await app.rpc('main', {'action': 'tweaks_status'}),
                     {'paired': False, 'frame_vr': {'values': None, 'reason': 'SteamVR is not running'},
                      'frame_vr_saved': None, 'streaming': {'active': False, 'links': 0}, 'pc_vr_saved': None})
            with self.assertRaisesRegex(ValueError, 'confirmation'):
                await app.rpc('main', {'action': 'repair_pc_desktop', 'arg': {}})
            # Tweaks' settings are in Settings and Controls now: a saved Tweaks switch turns nothing off.
            await app.rpc('main', {'action': 'set_module_enabled', 'arg': {'module_id': 'tweaks', 'enabled': False}})
            self.assertEqual((await app.rpc('main', {'action': 'tweaks_status'}))['paired'], False)
            self.assertEqual((await app.rpc('main', {'action': 'settings_status'}))['streaming'], {'active': False, 'links': 0})
            writes = []
            app.frame_vr.write = lambda name, value: writes.append((name, value))
            await app.rpc('main', {'action': 'set_vr_setting', 'arg': {'name': 'eye_tracking', 'value': False}})
            self.assertEqual(writes, [('eye_tracking', False)], 'Settings remain usable when the Tweaks module is off')
            self.assertFalse(app.state()['pc_desktop']['stuck'])


if __name__ == '__main__':
    unittest.main()
