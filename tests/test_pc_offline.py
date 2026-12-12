"""Frame Controls while the Frame is away: the remembered state, queued settings changes, and sending
them when it answers again; and the SteamVR settings this PC's companion service answers for."""
import json
import os
import stat
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'pc'))
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from pc_gui.bridge import FrameBridge  # noqa: E402
from pc_gui.frame_link import FrameLink  # noqa: E402
from pc_gui.offline import OfflineFrame, OfflineSync, apply, queueable  # noqa: E402
from pc_gui.theme import ThemeMixin  # noqa: E402
from customization import CLASSIC_COLORS, save_theme  # noqa: E402

HOST = 'steamos@frame'


def frame_state():
    return {'config': {'modules': {'dock_folders': {'icon_size': 'medium', 'dock_gap': 3, 'bar_gap': 3}}},
            'panel_state': {'available': True, 'zoom': .8,
                            'wrist': {'hand': 'left', 'side': -.035, 'handleFace': -1},
                            'wristSecondary': {'hand': 'right', 'on': False},
                            'bracer': {'tracked': True}, 'bracerSecondary': {'tracked': True}}}


class OfflineStoreTests(unittest.TestCase):
    def test_new_theme_survives_restart_and_syncs_with_an_older_frame(self):
        store = OfflineFrame(self.path)
        arg = {'name': 'Ocean dusk', 'colors': dict(CLASSIC_COLORS, accent='#804822')}
        store.queue(HOST, 'save_theme', arg)
        provisional = store.pending[0]['arg']['create_id']
        # Saved, then chosen with Save theme choice: the choice names the provisional id.
        store.queue(HOST, 'set_theme', {'theme': provisional})
        self.assertEqual(store.shown(HOST, offline=True)['config']['modules']['customization']['theme'], provisional)
        store = OfflineFrame(self.path)
        confirmed = frame_state()
        custom = confirmed['config']['modules']['customization'] = {'theme': 'classic'}
        # A Frame running an earlier release allocates its own profile id.
        actual = save_theme(custom, arg['name'], arg['colors'])
        sync = SimpleNamespace(window=SimpleNamespace(_offline_frame=store, frame_host=HOST), start=Mock(), sent=0)
        sync._answered = OfflineSync._answered.__get__(sync)
        with patch('pc_gui.offline.frame_link') as link:
            sync._answered(store.first(HOST), HOST, 0, {'ok': False, 'error': 'A theme already has that name'})
            host, req, checked = link.return_value.call.call_args.args
            self.assertEqual((host, req['action']), (HOST, 'get_state'))
            checked(0, {'ok': True, 'value': confirmed})
        self.assertEqual(store.pending, [{'action': 'set_theme', 'arg': {'theme': actual}}])
        self.assertEqual(store.shown(HOST)['config']['modules']['customization']['theme'], actual)
        custom['theme'] = actual
        OfflineSync._answered(sync, store.first(HOST), HOST, 0, {'ok': True, 'value': confirmed})
        again = OfflineFrame(self.path)
        self.assertEqual(again.pending, [])
        self.assertEqual(again.state['config']['modules']['customization'], custom)

    def test_the_status_checks_settings_reach_the_remembered_state(self):
        store = OfflineFrame(self.path)
        config = {'modules': {'dock_folders': {'icon_size': 'large'}, 'customization': {'theme': 'hev'}}}
        store.remember_config(HOST, config)
        self.assertIsNone(store.state, 'no state to show the pages with')
        store.remember(HOST, frame_state())
        store.remember_config('steamos@other', config)
        self.assertEqual(store.state, frame_state())
        store.remember_config(HOST, config)
        again = OfflineFrame(self.path)
        self.assertEqual(again.state['config'], config)
        self.assertIn('hev', [theme['id'] for theme in again.state['themes']])
        self.assertEqual(again.state['panel_state'], frame_state()['panel_state'])
        with patch.object(again, '_save') as save:
            again.remember_config(HOST, config)
        save.assert_not_called()

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / 'frame_offline.json'

    def test_panel_and_bracer_changes_queue_merge_and_show_on_the_remembered_state(self):
        store = OfflineFrame(self.path)
        self.assertFalse(store.queue(HOST, 'set_icon_size', {'size': 'small'}), 'nothing remembered to show it on')
        store.remember(HOST, frame_state())
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)
        self.assertTrue(store.queue(HOST, 'set_icon_size', {'size': 'small'}))
        self.assertTrue(store.queue(HOST, 'set_icon_size', {'size': 'large'}))
        self.assertTrue(store.queue(HOST, 'set_panel_gaps', {'dock_gap': 4}))
        self.assertTrue(store.queue(HOST, 'set_panel_gaps', {'bar_gap': 1}))
        self.assertTrue(store.queue(HOST, 'panel_action', {'action': 'wrist', 'side': -.05}))
        self.assertTrue(store.queue(HOST, 'panel_action', {'action': 'wrist', 'roll': 40, 'hand': 'right'}))
        self.assertTrue(store.queue(HOST, 'panel_action', {'action': 'wrist', 'bracer': 'secondary', 'on': True}))
        self.assertTrue(store.queue(HOST, 'panel_action', {'action': 'zoomTo', 'value': .96}))
        for action, arg in (('set_folder_name', {'name': 'x'}), ('panel_action', {'action': 'reset'}),
                            ('panel_action', {'action': 'wristTest', 'buzz': True}), ('set_icon_size', None)):
            self.assertFalse(queueable(action, arg), action)
            self.assertFalse(store.queue(HOST, action, arg), action)
        # One change per setting, in the order first made; a Bracer's changes are merged.
        self.assertEqual([(item['action'], item['arg']) for item in store.pending], [
            ('set_icon_size', {'size': 'large'}), ('set_panel_gaps', {'dock_gap': 4, 'bar_gap': 1}),
            ('panel_action', {'action': 'wrist', 'side': -.05, 'roll': 40, 'hand': 'right'}),
            ('panel_action', {'action': 'wrist', 'bracer': 'secondary', 'on': True}),
            ('panel_action', {'action': 'zoomTo', 'value': .96})])
        shown = store.shown(HOST, offline=True)
        self.assertEqual(shown['config']['modules']['dock_folders'],
                         {'icon_size': 'large', 'dock_gap': 4, 'bar_gap': 1})
        panel = shown['panel_state']
        self.assertEqual((panel['wrist']['side'], panel['wrist']['roll'], panel['wrist']['hand']), (-.05, 40, 'right'))
        self.assertEqual((panel['wristSecondary']['hand'], panel['wristSecondary']['on']), ('left', True),
                         'the other Bracer moves to the other arm')
        self.assertEqual(panel['zoom'], .96)
        self.assertIsNone(panel['bracer'], 'nothing live while the Frame is away')
        self.assertEqual(store.state, frame_state(), 'the remembered state is what the Frame sent')
        # Kept across app restarts.
        again = OfflineFrame(self.path)
        self.assertEqual(again.pending, store.pending)
        self.assertEqual(again.shown(HOST), store.shown(HOST))
        # Another Frame address starts afresh.
        self.assertIsNone(again.shown('steamos@other'))
        self.assertFalse(again.queue('steamos@other', 'set_icon_size', {'size': 'small'}))
        self.assertFalse(again.has_pending(HOST))

    def test_the_other_settings_queue_one_per_setting(self):
        store = OfflineFrame(self.path)
        state = frame_state()
        state['config']['modules'].update(cooling={'enabled': True, 'profile': 'quiet', 'performance': 'high'},
                                          control_strip={'enabled': True})
        state['visor'] = {'enabled': False, 'distance': 1.0, 'edges': {'side': 30, 'top': 20},
                          'items': {'clock': {'place': 'top', 'zone': {'left': 6, 'right': 6}}},
                          'look': {'ring': 3, 'calibration': {'points': [1], 'fit': 'spline'}}}
        store.remember(HOST, state)
        for action, arg in (
                ('set_sounds', {'enabled': False}), ('set_module_enabled', {'module_id': 'cooling', 'enabled': False}),
                ('set_module_enabled', {'module_id': 'screens', 'enabled': False}),
                ('set_module_enabled', {'module_id': 'screens', 'enabled': True}),
                ('set_strip_item', {'item': 'clock', 'enabled': False}), ('set_strip_item', {'item': 'wifi', 'enabled': True}),
                ('set_strip_hide_tray', {'enabled': False}), ('set_clock_size', {'size': 'large'}),
                ('set_strip_order', {'kind': 'cards', 'order': ['clock']}),
                ('set_strip_order', {'kind': 'cards', 'order': ['battery', 'clock']}),
                ('set_panel_sides', {'nav_side': 'left'}), ('set_panel_sides', {'dock_side': 'right'}),
                ('panel_action', {'action': 'stripPlace', 'place': 3}),
                ('set_visor', {'changes': {'enabled': True}}),
                ('set_visor', {'changes': {'items': {'clock': {'zone': {'left': 9}}}, 'edges': {'side': 40}}}),
                ('set_visor', {'changes': {'items': {'clock': {'zone': {'right': 2}, 'at': {'x': 1, 'y': 2}}}}}),
                ('set_visor', {'changes': {'look': {'calibration': None}}})):
            self.assertTrue(store.queue(HOST, action, arg), action)
        for action, arg in (('set_vr_setting', {'name': 'multilink', 'value': True}), ('set_visor', {'changes': {}}),
                            ('visor_unlock', {'on': True}), ('visor_calibrate', {'on': True}), ('set_module_enabled', {}),
                            ('set_strip_order', {'kind': 'tabs', 'order': []})):
            self.assertFalse(queueable(action, arg), action)
        self.assertEqual([item['action'] for item in store.pending].count('set_module_enabled'), 2)
        self.assertEqual([item['action'] for item in store.pending].count('set_strip_item'), 2)
        self.assertEqual([item['arg'] for item in store.pending if item['action'] == 'set_visor'], [{'changes': {
            'enabled': True, 'edges': {'side': 40}, 'look': {'calibration': None},
            'items': {'clock': {'zone': {'left': 9, 'right': 2}, 'at': {'x': 1, 'y': 2}}}}}])
        shown = store.shown(HOST, offline=True)
        modules = shown['config']['modules']
        self.assertEqual(modules['cooling'], {'enabled': False, 'profile': 'stock', 'performance': 'stock'})
        self.assertTrue(modules['screens']['enabled'])
        self.assertEqual(modules['control_strip'], {'enabled': True, 'items': {'clock': False, 'wifi': True},
                                                    'hide_tray': False, 'clock_size': 'large', 'card_order': ['battery', 'clock']})
        self.assertEqual([item['action'] for item in store.pending].count('set_strip_order'), 1, 'the latest order replaces')
        self.assertFalse(modules['dock_folders']['sound_enabled'])
        self.assertEqual((modules['dock_folders']['nav_side'], modules['dock_folders']['dock_side']), ('left', 'right'))
        self.assertEqual(shown['panel_state']['stripDock'], 3)
        self.assertEqual(shown['visor'], {
            'enabled': True, 'distance': 1.0, 'edges': {'side': 40, 'top': 20},
            'items': {'clock': {'place': 'top', 'zone': {'left': 9, 'right': 2}, 'at': {'x': 1, 'y': 2}}},
            'look': {'ring': 3, 'calibration': None}})

    def test_module_pages_changes_wait_with_the_frames_own_rules(self):
        """Apps' folders, Cooling, Capture's parts, the keyboard and any Controls setting, set from the PC
        app's Modules tab while the Frame is away: shown at once, sent in order, IDs kept."""
        store = OfflineFrame(self.path)
        state = frame_state()
        curve = [[40, 30], [55, 40], [70, 58], [80, 80], [90, 98]]
        state['config']['modules']['dock_folders'].update(
            folders=[{'id': 'folder_aaaaaaaaaaaa', 'name': 'Games', 'members': [{'key': 'app:1', 'label': 'One'}]}],
            root_members=[{'key': 'app:2', 'label': 'Two'}, {'key': 'app:3', 'label': 'Three'}], open_folders=[])
        state['config']['modules'].update(cooling={'enabled': True, 'profile': 'stock', 'saved_profiles': []},
                                          capture={'enabled': True}, customization={'theme': 'classic'})
        store.remember(HOST, state)
        store.queue(HOST, 'create_folder', {'name': 'Tools'})
        made = store.pending[-1]['arg']['create_id']
        self.assertRegex(made, r'^folder_[0-9a-f]{12}$')
        for action, arg in (
                ('rename_folder', {'folder_id': made, 'name': 'Utilities'}),
                ('place_member', {'folder_id': made, 'key': 'app:2', 'before_key': None}),
                ('rename_member', {'folder_id': '@panel', 'key': 'app:3', 'name': 'Third'}),
                ('reorder_folder', {'folder_id': made, 'before_folder_id': 'folder_aaaaaaaaaaaa'}),
                ('set_folder_open', {'folder_id': made, 'open': True}),
                ('save_cooling_profile', {'id': None, 'name': 'Quiet night', 'points': curve}),
                ('set_performance_profile', {'profile': 'battery_saver'}),
                ('set_capture_parts', {'parts': {'screenshots': False}}),
                ('set_keyboard_theme', {'changes': {'enabled': True, 'colors': {'key': '#AABBCC'}}}),
                ('set_controls', {'changes': [[['aux', 'enabled'], True]]})):
            self.assertTrue(store.queue(HOST, action, arg), action)
        fan = store.pending[6]['arg']['create_id']
        self.assertTrue(store.queue(HOST, 'use_cooling_profile', {'id': fan}))
        # The Frame's own rules: a change it would refuse is refused here at once.
        for action, arg in (('rename_folder', {'folder_id': 'folder_bbbbbbbbbbbb', 'name': 'X'}),
                            ('set_cooling_profile', {'profile': 'turbo'}),
                            ('reorder_member', {'folder_id': '@panel', 'key': 'app:3', 'direction': 1})):
            with self.subTest(action=action), self.assertRaises(ValueError):
                store.queue(HOST, action, arg)
        modules = OfflineFrame(self.path).shown(HOST, offline=True)['config']['modules']
        dock = modules['dock_folders']
        self.assertEqual([(f['id'], f['name']) for f in dock['folders']], [(made, 'Utilities'), ('folder_aaaaaaaaaaaa', 'Games')])
        self.assertEqual(dock['folders'][0]['members'], [{'key': 'app:2', 'label': 'Two'}])
        self.assertEqual(dock['root_members'], [{'key': 'app:3', 'label': 'Third'}])
        self.assertEqual(dock['open_folders'], [made])
        self.assertEqual(modules['cooling']['saved_profiles'], [{'id': fan, 'name': 'Quiet night', 'curve': curve}])
        self.assertEqual((modules['cooling']['profile'], modules['cooling']['active_profile'], modules['cooling']['performance']),
                         ('custom', fan, 'battery_saver'))
        self.assertEqual((modules['capture']['enabled'], modules['capture']['record'], modules['capture']['screenshots']),
                         (True, True, False))
        self.assertEqual(modules['customization']['keyboard'], {'enabled': True, 'colors': {'key': '#aabbcc'}})
        self.assertTrue(modules['controls']['aux']['enabled'])
        # An older Frame names the new folder and fan profile itself: the changes after them follow.
        sync = SimpleNamespace(window=SimpleNamespace(_offline_frame=store, frame_host=HOST), start=Mock(), sent=0, refused=[])
        confirmed = frame_state()
        confirmed['config']['modules']['dock_folders']['folders'] = [{'id': 'folder_cccccccccccc', 'name': 'Tools', 'members': []}]
        OfflineSync._answered(sync, store.first(HOST), HOST, 0, {'ok': True, 'value': confirmed})
        self.assertEqual(store.pending[0]['arg']['folder_id'], 'folder_cccccccccccc')
        self.assertEqual(store.pending[3]['arg']['before_folder_id'], 'folder_aaaaaaaaaaaa')

    def test_module_statuses_are_kept_for_their_pages_without_live_readings(self):
        store = OfflineFrame(self.path)
        store.remember(HOST, frame_state())
        store.remember_status(HOST, 'cooling_status', {'rpm_estimate': 4000, 'pwm': 50, 'hottest': {'celsius': 60},
                                                       'framework_controller': True})
        store.remember_status(HOST, 'diagnostics_status', {'cpu': 3})
        again = OfflineFrame(self.path)
        self.assertEqual(again.status(HOST, 'cooling_status'),
                         {'rpm_estimate': None, 'pwm': None, 'hottest': None, 'framework_controller': True, 'offline': True})
        self.assertIsNone(again.status(HOST, 'diagnostics_status'), 'live readings only')
        self.assertIsNone(again.status('steamos@other', 'cooling_status'))

    def test_a_change_on_its_way_is_not_merged_into_and_a_failed_send_keeps_it(self):
        store = OfflineFrame(self.path)
        store.remember(HOST, frame_state())
        store.queue(HOST, 'panel_action', {'action': 'wrist', 'side': -.05})
        sending = store.first(HOST)
        store.queue(HOST, 'panel_action', {'action': 'wrist', 'side': -.07})
        self.assertEqual(sending['arg'], {'action': 'wrist', 'side': -.05})
        self.assertEqual(len(store.pending), 2)
        store.release()
        self.assertIs(store.first(HOST), sending, 'not sent: it stays first')
        store.done(sending)
        self.assertEqual([item['arg']['side'] for item in store.pending], [-.07])
        self.assertEqual(store.shown(HOST)['panel_state']['wrist']['side'], -.07)


class OfflineBridgeTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = OfflineFrame(Path(folder.name) / 'frame_offline.json')
        self.page = Mock()
        self.view = Mock()
        self.view.page.return_value = self.page
        self.window = SimpleNamespace(frame_host=HOST, _offline_frame=self.store, frame_view=self.view, preview_view=None,
                                      _frame_online=True, _set_frame_status=Mock(), _battery=None,
                                      _apply_config_theme=Mock(), _theme_from_state=Mock(), message=Mock())
        self.window._frame_state_changed = lambda serial, online: setattr(self.window, '_frame_online', online)
        self.bridge = SimpleNamespace(window=self.window, view=self.view, _state_loaded=False, _refresh_pending=False,
                                      pending=set(), _run=Mock())
        self.companion = {'vr': {'values': {'multilink': True, 'osc': False}, 'held': []}}
        self.window.companion = Mock(side_effect=lambda method, path, payload, done: done(
            *((None, self.companion) if isinstance(self.companion, str) else (self.companion, None))))
        self.window.refresh_status = Mock()
        for name in ('_queue', '_deliver', '_deliver_remembered', '_finished', 'request', '_on_this_pc', '_deliver_tweaks',
                     '_tweaks'):
            setattr(self.bridge, name, getattr(FrameBridge, name).__get__(self.bridge))

    def scripts(self):
        return [call.args[0] for call in self.page.runJavaScript.call_args_list]

    def test_state_is_remembered_and_changes_wait_while_the_frame_is_away(self):
        self.bridge._deliver(5, {'ok': True, 'value': frame_state()})
        self.assertEqual(self.store.state, frame_state())
        self.window._frame_online = False
        self.page.reset_mock()
        self.bridge.request(json.dumps({'id': 6, 'action': 'panel_action', 'arg': {'action': 'wrist', 'side': -.05}}))
        self.bridge._run.assert_not_called()
        script = self.scripts()[0]
        self.assertIn('FrameWorkUI.receive(6,', script)
        self.assertIn('"side": -0.05', script)
        self.assertIn('connection?.(false)', script)
        # Anything else still goes to the Frame (and fails there as before).
        self.bridge.request(json.dumps({'id': 7, 'action': 'set_folder_name', 'arg': {'name': 'x'}}))
        self.bridge._run.assert_called_once()

    def test_frame_controls_open_from_the_remembered_state_when_the_frame_does_not_answer(self):
        self.store.remember(HOST, frame_state())
        self.bridge._finished(2147483647, 255, None, 'get_state', {'action': 'get_state'})
        self.assertFalse(self.window._frame_online)
        script = self.scripts()[0]
        self.assertIn('FrameWorkUI.receiveState(', script)
        self.assertIn('"bracer": null', script)
        self.window._set_frame_status.assert_not_called()
        # A change whose SSH failed (the Frame went away just now) waits rather than failing.
        self.page.reset_mock()
        self.bridge._finished(9, 255, None, 'set_icon_size', {'action': 'set_icon_size', 'arg': {'size': 'small'}})
        self.assertEqual(self.store.pending, [{'action': 'set_icon_size', 'arg': {'size': 'small'}}])
        self.assertIn('FrameWorkUI.receive(9,', self.scripts()[0])

    def ask(self, ident, rpc, **arg):
        self.page.reset_mock()
        self.bridge.request(json.dumps({'id': ident, 'action': rpc, 'arg': arg}))

    def answer(self, ident):
        """The reply just delivered for `ident`."""
        script = next(script for script in self.scripts() if f'FrameWorkUI.receive({ident},' in script)
        return json.JSONDecoder().raw_decode(script.split(f'FrameWorkUI.receive({ident},', 1)[1])[0]

    def from_frame(self, ident, action, value=None, code=0, **arg):
        self.page.reset_mock()
        self.bridge._finished(ident, code, {'ok': True, 'value': value} if code == 0 else None, action, {'id': ident, 'action': action, 'arg': arg})

    FRAME_VR = {'eye_tracking': True, 'dominant_eye': 1, 'foveated_sharpening': True}

    def test_offline_theme_stays_applied_through_refresh_and_reconnection(self):
        self.window._frame_online = False
        self.ask(1, 'set_theme', theme='hev')
        self.assertEqual(self.answer(1)['value']['config']['modules']['customization']['theme'], 'hev')
        config = self.window._apply_config_theme.call_args.args[0]
        self.assertEqual(config['modules']['customization']['theme'], 'hev')
        state = frame_state()
        state['config']['modules']['customization'] = {'theme': 'classic'}
        self.bridge._deliver(2, {'ok': True, 'value': state})
        self.assertEqual(self.window.frame_config['modules']['customization']['theme'], 'hev')
        self.assertEqual(self.window._theme_from_state.call_args.args[0], self.answer(2)['value'])
        win = Mock(frame_host=HOST, _offline_frame=self.store, frame_version='1.0.1')
        status = {'ok': True, 'value': {**state, 'version': '1.0.1',
                                       'battery': {'percent': 80, 'charging': False, 'plugged': False}}}
        ThemeMixin._theme_finished(win, 0, status, HOST, self.store.revision)
        self.assertEqual(win.apply_theme.call_args.args[0], 'HEV')
        self.assertEqual(OfflineFrame(self.store.path).shown(HOST)['config']['modules']['customization']['theme'], 'hev')
        # A status poll that started before the acknowledgement cannot restore classic.
        self.store.revision += 1
        with patch('pc_gui.theme.QTimer.singleShot') as retry:
            ThemeMixin._theme_finished(win, 0, status, HOST, self.store.revision - 1)
        retry.assert_called_once()
        win.apply_theme.assert_called_once()

    def frame_tweaks(self, **more):
        # (The Frame cannot reach this PC while it is not streaming.)
        return {'paired': True, 'error': 'PC companion unreachable: No streaming PC is connected',
                'frame_vr': {'values': dict(self.FRAME_VR)}, 'streaming': {'active': False, 'links': 0}, **more}

    def test_streaming_settings_come_from_this_pc_and_the_frame(self):
        self.ask(3, 'settings_status')
        self.bridge._run.assert_called_once()
        self.from_frame(3, 'settings_status', self.frame_tweaks())
        value = self.answer(3)['value']
        self.assertEqual(value['status'], self.companion)
        self.assertNotIn('error', value)
        self.assertEqual((value['desktop'], value['frame_away'], value['streaming']['active']), (True, False, False))
        self.assertEqual(value['frame_vr'], {'values': self.FRAME_VR})
        # The PC's own settings are set here, not through the Frame.
        self.bridge._run.reset_mock()
        self.ask(4, 'set_vr_setting', name='multilink', value=False)
        self.assertEqual(self.window.companion.call_args.args[:3],
                         ('POST', '/vr-setting', {'name': 'multilink', 'value': False}))
        self.assertEqual(self.answer(4)['value']['frame_vr'], {'values': self.FRAME_VR})
        for action, path, arg in (('set_desktop_fix', '/prevention', {'enabled': True}),
                                  ('repair_pc_desktop', '/repair', {'confirm': True}),
                                  ('stop_pc_game', '/stop-game', {'app_id': 1, 'scope': 's', 'confirm': True})):
            self.ask(5, action, **arg)
            self.assertEqual(self.window.companion.call_args.args[:3], ('POST', path, arg))
        self.window.refresh_status.assert_called_once()
        # Mirror Audio answers with itself alone: the settings are read from this PC again.
        self.ask(9, 'set_pc_audio_mirror', device='alsa_output.fiio')
        self.assertEqual([call.args[:3] for call in self.window.companion.call_args_list[-2:]],
                         [('POST', '/audio-mirror', {'device': 'alsa_output.fiio'}), ('GET', '/status', None)])
        self.assertEqual(self.answer(9)['value']['status'], self.companion)
        self.bridge._run.assert_not_called()
        # The Frame's are sent to it, to take at any time.
        self.ask(6, 'set_vr_setting', name='foveated_sharpening', value=False)
        self.assertEqual(self.bridge._run.call_args.args[0]['arg'],
                         {'name': 'foveated_sharpening', 'value': False, 'hold': True})
        # A companion service that does not answer is this PC's own.
        self.companion = 'The PC companion service is not running on this PC'
        self.ask(7, 'set_vr_setting', name='multilink', value=True)
        self.assertEqual(self.answer(7), {'ok': False, 'error': self.companion})
        self.from_frame(8, 'tweaks_status', self.frame_tweaks())
        self.assertEqual(self.answer(8)['value']['error'], self.companion)

    def test_tweaks_offline_edits_survive_restart_and_keep_the_controls_reply_shape(self):
        state = frame_state()
        state['config']['modules']['controls'] = {'screenshots': {'folder': '~/Photos', 'to_pc': False}}
        self.store.remember(HOST, state)
        self.window._frame_online = False
        self.ask(1, 'controls_status')
        self.assertEqual(self.answer(1)['value']['settings']['screenshots']['folder'], '~/Photos')
        self.ask(2, 'set_controls', changes=[[['screenshots', 'to_pc'], True]])
        self.ask(3, 'set_controls', changes=[[['osc', 'host'], '192.0.2.1'], [['osc', 'port'], 9010]])
        self.ask(4, 'set_controls', changes=[[['osc', 'port'], 9011]])
        self.assertEqual(self.answer(4)['value']['settings']['osc']['port'], 9011)
        self.ask(5, 'set_controls', changes=[[['osc', 'port'], -1]])
        self.assertFalse(self.answer(5)['ok'])
        again = OfflineFrame(self.store.path)
        settings = again.controls_status(HOST)['settings']
        self.assertEqual(settings['screenshots'], {'folder': '~/Photos', 'to_steam': True, 'to_pc': True})
        self.assertEqual(settings['osc']['host'], '192.0.2.1')
        self.assertEqual(again.pending[0]['arg']['changes'],
                         [[['screenshots', 'to_pc'], True], [['osc', 'host'], '192.0.2.1'], [['osc', 'port'], 9011]])
        self.bridge._run.assert_not_called()

    def test_first_connection_bar_edits_and_legacy_version_cache(self):
        self.window._frame_online = False
        self.ask(1, 'get_state')
        self.assertTrue(self.answer(1)['value']['bar_defaults'])
        self.ask(2, 'set_strip_item', item='wifi', enabled=False)
        self.assertFalse(self.answer(2)['value']['config']['modules']['control_strip']['items']['wifi'])
        self.ask(3, 'panel_action', action='stripPlace', place=3)
        self.assertEqual(self.answer(3)['value']['panel_state']['stripDock'], 3)
        self.store.remember(HOST, {**frame_state(), 'version': '1.2.3'})
        self.assertFalse(self.store.shown(HOST)['config']['modules']['control_strip']['items']['wifi'])
        self.store.remember_version(HOST, '1.2.4')
        again = OfflineFrame(self.store.path)
        self.assertEqual(again.known_version(HOST), '1.2.4')
        self.assertIsNone(again.known_version('steamos@other'))

    def test_steamvr_settings_can_be_changed_while_the_frame_is_away(self):
        self.store.remember(HOST, frame_state())
        self.from_frame(2, 'settings_status', self.frame_tweaks())
        # (Its SteamVR closed: as it last was.)
        self.from_frame(2, 'settings_status', self.frame_tweaks(
            frame_vr={'values': None, 'reason': 'SteamVR is not running'}, frame_vr_saved={'values': self.FRAME_VR}))
        self.assertEqual(OfflineFrame(self.store.path).frame_vr, self.FRAME_VR)
        # It goes away just now.
        self.from_frame(3, 'settings_status', code=255)
        self.assertFalse(self.window._frame_online)
        value = self.answer(3)['value']
        self.assertEqual((value['frame_away'], value['frame_vr']['values'], value['status']),
                         (True, self.FRAME_VR, self.companion))
        self.bridge._run.reset_mock()
        self.ask(4, 'set_vr_setting', name='multilink', value=False)
        self.assertTrue(self.answer(4)['ok'])
        self.ask(5, 'set_vr_setting', name='dominant_eye', value=0)
        self.assertEqual(self.answer(5)['value']['frame_vr']['values'], {**self.FRAME_VR, 'dominant_eye': 0})
        self.ask(6, 'set_vr_setting', name='eye_tracking', value=False)
        self.ask(7, 'set_vr_setting', name='dominant_eye', value=1)
        self.bridge._run.assert_not_called()
        self.assertEqual([item['arg'] for item in self.store.pending], [
            {'name': 'dominant_eye', 'value': 1, 'hold': True}, {'name': 'eye_tracking', 'value': False, 'hold': True}])
        self.assertEqual(self.store.state, frame_state())

    def test_a_frame_never_connected_to_says_so(self):
        self.window._frame_online = False
        self.ask(3, 'settings_status')
        self.assertIsNone(self.answer(3)['value']['frame_vr']['values'])
        self.assertIn('Connect the Frame', self.answer(3)['value']['frame_vr']['reason'])

    def test_the_frames_steamvr_settings_are_read_once_when_it_first_answers(self):
        for _ in range(2):
            self.bridge._deliver(2147483647, {'ok': True, 'value': frame_state()})
        self.bridge._run.assert_called_once()
        self.assertEqual(self.bridge._run.call_args.args[0]['action'], 'settings_status')

    def test_a_fresh_state_shows_changes_still_to_be_sent(self):
        self.store.remember(HOST, frame_state())
        self.store.queue(HOST, 'set_icon_size', {'size': 'small'})
        self.bridge._deliver(2147483647, {'ok': True, 'value': frame_state()})
        self.assertIn('"icon_size": "small"', self.scripts()[0])
        self.assertEqual(self.store.state['config']['modules']['dock_folders']['icon_size'], 'medium')


class OfflineSyncTests(unittest.TestCase):
    def test_queued_changes_are_sent_in_order_once_the_frame_answers(self):
        from PySide6.QtCore import QEvent
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication([])
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        store = OfflineFrame(root / 'frame_offline.json')
        store.remember(HOST, frame_state())
        store.queue(HOST, 'set_icon_size', {'size': 'small'})
        store.queue(HOST, 'panel_action', {'action': 'wrist', 'side': 9})
        store.queue(HOST, 'set_hide_over_pc_tabs', {'enabled': False})
        tweaks = {'changes': [[['screenshots', 'folder'], '~/VRShots'], [['osc', 'port'], 9012]]}
        store.queue(HOST, 'set_controls', tweaks)
        store.queue(HOST, 'set_strip_item', {'item': 'audio', 'enabled': False})
        # A stand-in for ssh: records each request; the Frame refuses the out-of-range Bracer change.
        log = root / 'sent.jsonl'
        fake = root / 'ssh'
        fake.write_text('#!/usr/bin/env python3\nimport json,sys\nprint(json.dumps({"ready":1}),flush=True)\n'
                        'for line in sys.stdin:\n message=json.loads(line); request=message["request"]\n'
                        f' open({str(log)!r},"a").write(json.dumps(request)+"\\n")\n'
                        ' ok=request["arg"].get("side")!=9\n'
                        ' print(json.dumps({"seq":message["seq"],"reply":{"ok":ok,**({} if ok else '
                        '{"error":"Choose a place on the arm"})}}),flush=True)\n')
        fake.chmod(0o700)
        bridges = [Mock(), Mock()]
        window = SimpleNamespace(frame_host=HOST, _offline_frame=store, message=Mock(),
                                 frame_bridge=bridges[0], preview_bridge=bridges[1])
        sync = OfflineSync(None)
        sync.window = window
        link = window._frame_link = FrameLink()
        link.PROGRAM = str(fake)
        self.addCleanup(lambda: (link.stop(), app.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)))
        sync.start()
        deadline = time.monotonic() + 20
        while store.pending and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(.01)
        app.processEvents()
        sent = [json.loads(line) for line in log.read_text().splitlines()]
        self.assertEqual([(item['action'], item['arg']) for item in sent], [
            ('set_icon_size', {'size': 'small'}), ('panel_action', {'action': 'wrist', 'side': 9}),
            ('set_hide_over_pc_tabs', {'enabled': False}), ('set_controls', tweaks),
            ('set_strip_item', {'item': 'audio', 'enabled': False})])
        saved = OfflineFrame(store.path)
        self.assertEqual(saved.controls_status(HOST)['settings']['osc']['port'], 9012)
        self.assertFalse(saved.state['config']['modules']['control_strip']['items']['audio'])
        self.assertEqual(store.pending, [])
        self.assertIn('did not take 1 of 5 changes', window.message.setText.call_args.args[0])
        self.assertIn('Choose a place on the arm', window.message.setText.call_args.args[0])
        for bridge in bridges:
            bridge.refresh.assert_called_once()


class OfflinePlayspacesTest(unittest.TestCase):
    """Playspaces' settings change with the Frame away (the Frame's own rules, shipped with the PC App);
    saving, using or tying one to a room needs SteamVR, so the Frame."""
    def state(self):
        item = {'id': 'abcdef012345', 'name': 'Living Room', 'kind': 'room', 'travel': False, 'universe': '42'}
        return {'config': {'modules': {'playspaces': {'enabled': True, 'items': [item], 'active': {'42': item['id']}}}}}

    def test_rename_options_and_remove_apply_offline(self):
        state = self.state()
        self.assertTrue(queueable('playspace_edit', {'id': 'abcdef012345', 'changes': {'name': 'Den'}}))
        apply(state, 'playspace_edit', {'id': 'abcdef012345', 'changes': {'name': ' Den ', 'travel': True}})
        item = state['config']['modules']['playspaces']['items'][0]
        self.assertEqual((item['name'], item['travel']), ('Den', True))
        with self.assertRaisesRegex(ValueError, 'name'):
            apply(state, 'playspace_edit', {'id': 'abcdef012345', 'changes': {'name': ''}})
        apply(state, 'playspace_remove', {'id': 'abcdef012345'})
        self.assertTrue(queueable('playspace_options', {'changes': {'hide_seated_bounds': False}}))
        apply(state, 'playspace_options', {'changes': {'hide_seated_bounds': False}})
        self.assertEqual(state['config']['modules']['playspaces'],
                         {'enabled': True, 'hide_seated_bounds': False, 'items': [], 'active': {}})

    def test_saving_and_using_wait_for_the_frame(self):
        for action in ('playspace_save', 'playspace_use', 'playspace_room', 'playspace_recenter', 'playspace_travel'):
            self.assertFalse(queueable(action, {}), action)


if __name__ == '__main__':
    unittest.main()
