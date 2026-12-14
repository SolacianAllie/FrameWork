"""Controls: settings, the import from Frame Aux Shortcuts and KnockThru, and the worker's dispatch."""
import asyncio
import json
import sys
import tempfile
import unittest
from types import SimpleNamespace
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from framework import controls, config  # noqa: E402
from framework.input_worker import InputWorker  # noqa: E402

# The user's Frame Aux Shortcuts and KnockThru files, as found on the Frame on 2026-11-15.
AUX_CONFIG = {
    "version": 3, "long_press_ms": 600, "multi_press_gap_ms": 350, "brightness_levels": [100, 60, 40],
    "sound": {"enabled": True}, "hud": {"enabled": True, "mute_badge": True},
    "screenshot_dir": "~/Pictures/frame-aux-shortcuts", "screenshot_to_steam": True, "run_in_background": True,
    "original_aux_on_head_pointer": False, "language": "en", "update_check": True,
    "commands": [], "command_order": [],
    "actions": {"press_1": {"type": "mic_mute_toggle"}, "press_2": {"type": "none"},
                "press_3": {"type": "screenshot"}, "press_4": {"type": "perf_overlay_toggle"},
                "press_5": {"type": "none"}, "long_press": {"type": "recenter"},
                "tap_2": {"type": "none"}, "tap_3": {"type": "none"}}}
KNOCK_CALIBRATION = {"headset": {"approach": 0.15778585375817483, "peak": 21.438355532820452, "peaks": [], "speeds": []},
                     "surface": {"approach": 0.31378315633231135, "peak": 50.0, "peaks": [], "speeds": []},
                     "together": {"approach": 0.16147594894520628, "peak": 30.0, "peaks": [], "speeds": []}}


class SettingsTest(unittest.TestCase):
    def test_defaults_are_valid_and_off(self):
        conf = controls.validate(controls.default())
        self.assertFalse(conf['enabled'])
        config.validate(config.default())

    def test_older_layouts_gain_controls(self):
        layout = config.default()
        del layout['modules']['controls']
        config.validate(layout)
        partial = config.default()
        partial['modules']['controls'] = {'enabled': True, 'aux': {'enabled': False}}
        config.validate(partial)
        self.assertFalse(controls.merged(partial['modules']['controls'])['aux']['enabled'])
        self.assertEqual(controls.merged(partial['modules']['controls'])['aux']['gap_ms'], 350)

    def test_changes_are_validated(self):
        conf = controls.default()
        changed = controls.apply_changes(conf, [[['aux', 'actions', 'press_2'], 'brightness_cycle']])
        self.assertEqual(changed['aux']['actions']['press_2'], 'brightness_cycle')
        self.assertEqual(conf['aux']['actions']['press_2'], 'none', 'the original is untouched')
        for bad in ([[['aux', 'actions', 'press_2'], 'rm -rf']],
                    [[['aux', 'actions', 'press_2'], 'passthrough_peek']],   # needs the long press
                    [[['knocks', 'actions', 'double'], 'original_aux']],     # the aux button's own
                    [[['aux', 'long_press_ms'], 10]],
                    [[['aux', 'nope'], 1]],
                    [[['brightness_levels'], [100, 33]]],
                    [[['screenshots', 'folder'], '/etc']],
                    [[['osc', 'host'], 'example.com']],
                    [[['commands'], [{'id': 'x', 'name': 'X', 'argv': []}]]]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                controls.apply_changes(conf, bad)
        held = controls.apply_changes(conf, [[['aux', 'actions', 'long_press'], 'passthrough_peek']])
        self.assertEqual(held['aux']['actions']['long_press'], 'passthrough_peek')

    def test_commands_become_actions(self):
        conf = controls.apply_changes(controls.default(), [[['commands'], [{'id': 'lights', 'name': 'Lights', 'argv': ['/usr/bin/true']}]]])
        conf = controls.apply_changes(conf, [[['aux', 'actions', 'press_5'], 'command:lights']])
        self.assertIn('command:lights', {item['id'] for item in controls.catalog(conf)})
        with self.assertRaises(ValueError):
            controls.apply_changes(conf, [[['aux', 'actions', 'press_5'], 'command:other']])

    def test_helper_line(self):
        conf = controls.default()
        conf['knocks']['calibration'] = {'surface': {'peak': 50.0, 'approach': 0.31}}
        conf['knocks']['kinds']['headset'] = False
        line = controls.helper_config(conf)
        self.assertIn('cal.surface=50.000:0.310', line)
        self.assertIn('cal.headset=-', line)
        self.assertIn('kinds=together,surface', line)
        self.assertIn('taps=0', line)
        conf['knocks']['actions'] = {'double': 'none', 'triple': 'none'}
        self.assertIn('knocks=0', controls.helper_config(conf), 'knocks that do nothing are not listened for')


class ImportTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.aux = self.root / 'aux.json'
        self.knock = self.root / 'knockthru'
        self.knock.mkdir()

    def test_the_users_setup_carries_over(self):
        self.aux.write_text(json.dumps(AUX_CONFIG))
        (self.knock / 'calibration.json').write_text(json.dumps(KNOCK_CALIBRATION))
        (self.knock / 'config.json').write_text('{"tour_done": true}')
        (self.knock / 'state.json').write_text('{"paused": false, "tour_done": true}')
        conf, found = controls.import_existing(controls.default(), self.aux, self.knock)
        self.assertEqual(found, ['Frame Aux Shortcuts', 'KnockThru'])
        self.assertEqual(conf['aux']['actions'], {'press_1': 'mic_mute_toggle', 'press_2': 'none', 'press_3': 'screenshot',
                                                  'press_4': 'perf_graph_toggle', 'press_5': 'none', 'long_press': 'recenter'},
                         "Frame Perf Overlay's toggle becomes SteamVR's own performance graph")
        self.assertEqual(conf['knocks']['actions'], {'double': 'passthrough_toggle', 'triple': 'passthrough_style'})
        self.assertTrue(conf['knocks']['enabled'])
        self.assertFalse(conf['taps']['enabled'])
        self.assertEqual(conf['knocks']['calibration']['headset'], {'peak': 21.438, 'approach': 0.158})
        self.assertEqual(conf['knocks']['calibration']['surface']['peak'], 50.0)
        self.assertEqual(conf['brightness_levels'], [100, 60, 40])
        self.assertTrue(conf['screenshots']['to_steam'])

    def test_commands_osc_and_knock_actions(self):
        aux = dict(AUX_CONFIG, commands=[
            {'id': 'vrc', 'name': 'VRChat mute (PC)', 'argv': ['frame-aux-shortcuts', '--send-osc', 'auto:9000', '/input/Voice']},
            {'id': 'lamp', 'name': 'Lamp', 'argv': ['/home/me/lamp.sh', 'on']}])
        aux['actions'] = dict(aux['actions'], press_2={'type': 'command', 'command': 'vrc'},
                              press_5={'type': 'command', 'command': 'lamp'}, tap_2={'type': 'room_view_toggle'})
        self.aux.write_text(json.dumps(aux))
        (self.knock / 'config.json').write_text(json.dumps({'knock_types': ['surface'], 'blocked_apps': ['steam.app.1'],
                                                            'knock_actions': {'surface': {'2': 'perf_graph', '3': 'none'}}}))
        (self.knock / 'state.json').write_text('{"paused": true}')
        conf, _ = controls.import_existing(controls.default(), self.aux, self.knock)
        self.assertEqual(conf['aux']['actions']['press_2'], 'vrchat_mute')
        self.assertEqual(conf['aux']['actions']['press_5'], 'command:lamp')
        self.assertEqual([c['id'] for c in conf['commands']], ['lamp'])
        self.assertEqual(conf['osc'], {'host': 'auto', 'port': 9000, 'address': '/input/Voice'})
        self.assertEqual(conf['taps']['actions']['double'], 'passthrough_toggle')
        self.assertTrue(conf['taps']['enabled'])
        self.assertEqual(conf['knocks']['kinds'], {'together': False, 'surface': True, 'headset': False})
        self.assertEqual(conf['knocks']['blocked_apps'], ['steam.app.1'])
        self.assertEqual(conf['knocks']['actions'], {'double': 'perf_graph_toggle', 'triple': 'none'})
        self.assertFalse(conf['knocks']['enabled'], 'paused in KnockThru stays paused')

    def test_nothing_found_changes_nothing(self):
        conf, found = controls.import_existing(controls.default(), self.aux, self.knock)
        self.assertEqual(found, [])
        self.assertEqual(conf, controls.default())


class ReplacedAppsTest(unittest.TestCase):
    def test_takeover_unregisters_knockthru_and_keeps_its_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            app = home / 'Apps' / 'kt'
            app.mkdir(parents=True)
            log = home / 'ctl.log'
            (app / 'knockthru').write_text('#!/bin/sh\n')
            # Like knockthru-ctl: --uninstall removes the SteamVR manifest.
            (app / 'knockthru-ctl').write_text(
                f'#!/bin/sh\necho "$1" >> {log}\n'
                f'[ "$1" = --uninstall ] && rm -f {home}/kt/app.vrmanifest\nexit 0\n')
            for name in ('knockthru', 'knockthru-ctl'):
                (app / name).chmod(0o755)
            (home / 'kt').mkdir()
            (home / 'kt' / 'app.vrmanifest').write_text(json.dumps(
                {'applications': [{'binary_path_linux_arm': str(app / 'knockthru')}]}))
            with mock.patch.object(controls, 'HOME', home), \
                    mock.patch.object(controls, 'KNOCK_CONFIG', home / 'kt'), \
                    mock.patch.object(controls, '_systemctl', return_value=(1, 'not-found')), \
                    mock.patch.object(controls, 'pids', return_value=[]):
                done = controls.stop_replaced_apps()
                self.assertIn('KnockThru stopped and unregistered from SteamVR', done)
                self.assertFalse(controls.replaced_apps()['knockthru']['registered'])
            self.assertTrue((app / 'knockthru').is_file(), 'nothing is deleted')
            self.assertEqual(log.read_text().split(), ['--uninstall'])


class RetiredActionsTest(unittest.TestCase):
    def test_saved_settings_lose_actions_for_other_apps(self):
        conf = controls.merged({'aux': {'actions': {'press_4': 'perf_overlay_toggle', 'press_5': 'eye_fit'}},
                                'knocks': {'actions': {'triple': 'eye_recenter'}},
                                'taps': {'actions': {'double': 'eye_relearn'}}})
        self.assertEqual(conf['aux']['actions']['press_4'], 'perf_graph_toggle')
        self.assertEqual(conf['aux']['actions']['press_5'], 'none')
        self.assertEqual(conf['knocks']['actions']['triple'], 'none')
        self.assertEqual(conf['taps']['actions']['double'], 'none')
        for action in controls.RETIRED:
            self.assertNotIn(action, controls.ACTIONS)
        self.assertNotIn('perf_overlay_toggle', controls.default()['aux']['actions'].values())


class HelpersTest(unittest.TestCase):
    def test_brightness_steps(self):
        levels = [100, 60, 40]
        self.assertEqual(controls.next_brightness(levels, 1.0), 60)
        self.assertEqual(controls.next_brightness(levels, controls.brightness_gain(60)), 40)
        self.assertEqual(controls.next_brightness(levels, controls.brightness_gain(40)), 100)
        self.assertAlmostEqual(controls.brightness_gain(125), 1.25)

    def test_osc_message(self):
        message = controls.osc_message('/input/Voice', 1)
        self.assertEqual(message, b'/input/Voice\0\0\0\0,i\0\0\0\0\0\1')
        self.assertEqual(len(message) % 4, 0)


class FakeApp:
    def __init__(self, conf):
        self.store = mock.Mock()
        self.store.state = {'modules': {'controls': conf}}
        self.store.mutate = lambda func: func(self.store.state)
        self.tray = {'room_view': {'present': True, 'active': False}}
        self.pressed = []
        self.pc = None

    async def send_js(self, which, expression, require_truthy=False):
        self.pressed.append(expression)
        return True


class WorkerTest(unittest.TestCase):
    def worker(self, **changes):
        conf = controls.default()
        conf['enabled'] = True
        for path, value in changes.items():
            section, slot = path.split('__')
            conf[section]['actions'][slot] = value
        app = FakeApp(conf)
        worker = InputWorker(app, binary=Path('/nonexistent'))
        return worker, app

    def test_presses_and_knocks_run_their_actions(self):
        worker, _ = self.worker()
        ran = []

        async def run(action, conf=None, held=False):
            ran.append((action, held))
            return 'ok'

        worker.run = run
        worker.feedback = mock.AsyncMock()
        asyncio.run(worker.handle({'type': 'aux', 'press': 3}))
        asyncio.run(worker.handle({'type': 'aux', 'press': 'long'}))
        asyncio.run(worker.handle({'type': 'knock', 'kind': 'surface', 'count': 2, 'hand': 'left'}))
        asyncio.run(worker.handle({'type': 'knock', 'kind': 'surface', 'count': 4, 'hand': 'left'}))
        asyncio.run(worker.handle({'type': 'tap', 'count': 2}))  # taps are off by default
        self.assertEqual(ran, [('screenshot', False), ('recenter', True), ('passthrough_toggle', False)])
        self.assertEqual([e['ok'] for e in worker.events], [True, True, True])

    def test_visor_actions_use_the_visors_own_requests(self):
        worker, app = self.worker()
        calls = []

        async def rpc(which, req):
            calls.append((which, req['action'], req['arg']))
            if req['action'] == 'set_visor':
                from framework.visor import change_visor
                change_visor(app.store.state['modules'], req['arg']['changes'])
            return {}

        app.rpc = rpc
        app.overlay = mock.Mock(visor_armed=False, visor_unlocked=False)
        app.overlay.send = mock.AsyncMock(return_value=True)
        run = lambda action: asyncio.run(worker.run(action))
        # Off: only the switch and the Diagnostics card (which turns the Visor on) do anything.
        with self.assertRaisesRegex(ValueError, 'The Visor is off'):
            run('visor_access')
        self.assertEqual(run('visor_diagnostics'), 'shown')
        visor = app.store.state['modules']['visor']
        self.assertTrue(visor['enabled'] and visor['items']['diagnostics']['on'])
        self.assertEqual(run('visor_diagnostics'), 'hidden')
        visor = app.store.state['modules']['visor']
        self.assertTrue(visor['enabled'] and not visor['items']['diagnostics']['on'])
        # Access: the chord's own message to the headset.
        self.assertEqual(run('visor_access'), 'on')
        app.overlay.send.assert_awaited_with({'type': 'visor_chord'})
        self.assertEqual(run('visor_unlock'), 'unlocked')
        self.assertEqual(calls[-1], ('main', 'visor_unlock', {'on': True}))
        self.assertEqual(run('visor_quick_check'), 'started')
        self.assertEqual(calls[-1], ('main', 'visor_calibrate', {'on': True, 'quick': True}))
        self.assertEqual(run('visor_toggle'), 'off')
        self.assertFalse(app.store.state['modules']['visor']['enabled'])
        # Each is offered for the aux button, in a Visor group.
        for action in ('visor_access', 'visor_unlock', 'visor_diagnostics', 'visor_toggle', 'visor_quick_check'):
            self.assertEqual(controls.ACTIONS[action][1], 'Visor')

    def test_blocked_game_ignores_knocks(self):
        worker, app = self.worker()
        app.store.state['modules']['controls']['knocks']['blocked_apps'] = ['steam.app.42']
        worker.scene = {'key': 'steam.app.42', 'name': 'Beat It'}
        worker.run = mock.AsyncMock()
        asyncio.run(worker.handle({'type': 'knock', 'kind': 'surface', 'count': 2, 'hand': 'left'}))
        worker.run.assert_not_called()
        self.assertIn('ignored in Beat It', worker.events[0]['text'])

    def test_a_failed_action_is_reported(self):
        worker, _ = self.worker()
        worker.feedback = mock.AsyncMock()

        async def run(action, conf=None, held=False):
            raise ValueError('The microphone is not available')

        worker.run = run
        asyncio.run(worker.handle({'type': 'aux', 'press': 4}))
        self.assertFalse(worker.events[0]['ok'])
        self.assertEqual(worker.events[0]['detail'], 'The microphone is not available')
        worker.feedback.assert_awaited_with(False, 'aux', 'both', 0)

    def room(self, worker, initial=False, follows=True, sendable=True):
        """SteamVR's Room View: its setting, the mailbox message, and Steam's toggle button."""
        state = {'on': initial, 'sent': [], 'pressed': 0}

        def settings(ops):
            return [{'value': state['on']}]

        async def mailbox(want):
            if not sendable:
                raise ConnectionError('vrwebhelper is not answering')
            state['sent'].append(want)
            if follows:
                state['on'] = want

        async def press(which, expression, require_truthy=False):
            state['pressed'] += 1
            state['on'] = not state['on']
            return True

        worker.app.send_js = press
        patches = [mock.patch('framework.input_worker.vrsettings.call', settings),
                   mock.patch.object(controls, 'set_room_view', mailbox),
                   mock.patch('framework.input_worker.ROOM_VIEW_CONFIRM', 0.2)]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        return state

    def test_passthrough_alternates(self):
        worker, _ = self.worker()
        room = self.room(worker)

        async def knocks():
            return [await worker.passthrough(None) for _ in range(4)]

        self.assertEqual(asyncio.run(knocks()), ['on', 'off', 'on', 'off'])
        self.assertEqual(room['sent'], [True, False, True, False])
        self.assertEqual(room['pressed'], 0)

    def test_passthrough_stays_off_while_a_recording_blocks_it(self):
        worker, app = self.worker()
        room = self.room(worker)
        app.recorder = SimpleNamespace(blocks_room=lambda: True)
        with self.assertRaisesRegex(ValueError, 'stays off while recording'):
            asyncio.run(worker.passthrough(None))
        with self.assertRaisesRegex(ValueError, 'stays off while recording'):
            asyncio.run(worker.passthrough(True))
        self.assertEqual(room['sent'], [], 'nothing sent to SteamVR')
        room['on'] = True
        self.assertEqual(asyncio.run(worker.passthrough(False)), 'off', 'off is always allowed')
        app.recorder = SimpleNamespace(blocks_room=lambda: False)
        self.assertEqual(asyncio.run(worker.passthrough(True)), 'on')

    def test_the_control_bars_stale_copy_is_not_trusted(self):
        # The Command Bar still showed passthrough off; SteamVR had it on.
        worker, app = self.worker()
        app.tray['room_view'] = {'present': True, 'active': False}
        room = self.room(worker, initial=True)
        self.assertEqual(asyncio.run(worker.passthrough(None)), 'off')
        self.assertFalse(room['on'])

    def test_an_unconfirmed_switch_is_never_followed_by_steams_toggle(self):
        # Seen on the Frame: the message switched passthrough on, confirmation was slow, Steam's
        # button was pressed as well, and passthrough went straight back off.
        worker, _ = self.worker()
        room = self.room(worker, follows=False)
        self.assertEqual(asyncio.run(worker.passthrough(None)), 'on (not confirmed)')
        self.assertEqual(room['pressed'], 0)

    def test_helper_polling_uses_three_seconds_independently_of_calibration(self):
        worker, _ = self.worker()
        timeouts = []
        async def exercise():
            stop = asyncio.Event()
            async def wait(awaitable, timeout):
                timeouts.append(timeout)
                stop.set()
                return await awaitable
            with mock.patch('framework.input_worker.asyncio.wait_for', wait):
                await worker.keep_running(stop)
        asyncio.run(exercise())
        self.assertEqual(timeouts, [3.0])
        worker.calibration = {'state': 'checking', '_started': 0, '_check_started': 100}
        with mock.patch('framework.input_worker.time.monotonic', return_value=105):
            self.assertEqual(worker.public_calibration()['time_left'], 25)

    def test_startup_mailbox_retry_sets_the_same_state_without_toggling(self):
        worker, _ = self.worker()
        room = self.room(worker, follows=False)
        async def receiver(want):
            room['sent'].append(want)
            if len(room['sent']) == 2:
                room['on'] = want
        with mock.patch.object(controls, 'set_room_view', receiver):
            self.assertEqual(asyncio.run(worker.passthrough(None)), 'on')
        self.assertEqual(room['sent'], [True, True])
        self.assertEqual(room['pressed'], 0)

    def test_steams_button_only_when_the_message_cannot_be_sent(self):
        worker, _ = self.worker()
        room = self.room(worker, sendable=False)
        self.assertEqual(asyncio.run(worker.passthrough(None)), "on (Steam's button)")
        self.assertEqual(room['pressed'], 1)
        self.assertTrue(room['on'])

    def test_simultaneous_requests_take_turns(self):
        worker, _ = self.worker()
        room = self.room(worker)

        async def together():
            return await asyncio.gather(worker.passthrough(None), worker.passthrough(None))

        self.assertEqual(sorted(asyncio.run(together())), ['off', 'on'])
        self.assertFalse(room['on'], 'two toggles end where they started')

    def test_in_a_game_steamvrs_events_are_the_state(self):
        worker, _ = self.worker()
        room = self.room(worker, initial=False)
        worker.scene = {'key': 'steam.app.620', 'name': 'Portal 2'}
        worker.room_view = True
        self.assertTrue(asyncio.run(worker.room_view_now()))
        self.assertFalse(room['on'])

    def test_knocks_toggle_the_visible_forced_camera_when_manual_room_view_is_off(self):
        worker,app=self.worker()
        app.room_view_ui=mock.Mock()
        state={'showing':True,'enabled':False}
        app.room_view_ui.state=mock.AsyncMock(side_effect=lambda:dict(state))
        async def set_state(want):
            state['showing']=state['enabled']=want
            return True
        app.room_view_ui.set=mock.AsyncMock(side_effect=set_state)
        room=self.room(worker,initial=False)
        self.assertEqual(asyncio.run(worker.passthrough(None)),'off')
        app.room_view_ui.set.assert_awaited_once_with(False)
        self.assertEqual(room['sent'],[],'the old intent setting does not invert the explicit off gesture')

    def test_calibration_walkthrough(self):
        worker, app = self.worker()
        app.store.state['modules']['controls']['knocks']['calibration'] = {'surface': {'peak': 50.0, 'approach': 0.3}}
        worker.process = mock.Mock(returncode=None)
        written = []

        async def write(line):
            written.append(line)
            return True

        worker._write = write
        worker.buzz = mock.AsyncMock()

        async def flow():
            await worker.calibrate('surface')
            await worker.calibration_event({'type': 'calibration', 'state': 'heard', 'heard': 'too light',
                                            'count': 0, 'kind': 'surface', 'peak': 34.2, 'need': 50})
            light = worker.public_calibration()
            await worker.calibration_event({'type': 'calibration', 'state': 'done', 'kind': 'surface',
                                            'peak': 57.1, 'approach': 0.353})
            checking = worker.public_calibration()
            await worker.trial_event({'type': 'trial', 'kind': 'surface', 'count': 3, 'hand': 'left'})
            wrong = worker.public_calibration()['check']
            await worker.trial_event({'type': 'trial', 'kind': 'surface', 'count': 2, 'hand': 'left'})
            return light, checking, wrong

        with mock.patch.object(controls, 'play_sound'):
            light, checking, wrong = asyncio.run(flow())
        self.assertEqual(light['last'], {'heard': 'too light', 'kind': 'surface', 'peak': 34.2, 'need': 50.0})
        self.assertGreater(light['ready_in'], 0)
        self.assertEqual(checking['state'], 'checking')
        self.assertIn('trial surface 57.1 0.353', written)
        self.assertEqual(wrong, {'state': 'wrong_count', 'heard_count': 3, 'heard_kind': 'surface'})
        self.assertEqual(worker.calibration['state'], 'saved')
        saved = app.store.state['modules']['controls']['knocks']['calibration']['surface']
        self.assertEqual(saved, {'peak': 57.1, 'approach': 0.353})
        asyncio.run(worker.undo_calibration())
        self.assertEqual(app.store.state['modules']['controls']['knocks']['calibration']['surface'],
                         {'peak': 50.0, 'approach': 0.3})
        self.assertIsNone(worker.calibration)

    def test_peek_turns_passthrough_off_on_release(self):
        worker, app = self.worker(aux__long_press='passthrough_peek')
        worker.feedback = mock.AsyncMock()
        states = []

        async def passthrough(want):
            states.append(want)
            return 'on' if want else 'off'

        worker.passthrough = passthrough
        worker.room_view_now = mock.AsyncMock(return_value=False)
        asyncio.run(worker.handle({'type': 'aux', 'press': 'long'}))
        asyncio.run(worker.handle({'type': 'aux_state', 'down': False}))
        self.assertEqual(states, [True, False])

    def test_status_without_the_helper(self):
        worker, _ = self.worker()
        status = worker.public()
        self.assertFalse(status['available'])
        self.assertFalse(status['running'])
        with self.assertRaises(ValueError):
            asyncio.run(worker.helper('recenter'))


class BracerRunTests(unittest.TestCase):
    """A Bracer button set to a Controls action runs it, with Controls itself on or off."""
    def test_bracer_buttons_run_controls_actions(self):
        from types import SimpleNamespace
        from framework.server import FrameWork
        ran = []
        async def run(name):
            ran.append(name)
            return 'shot saved' if name == 'screenshot' else None
        conf = controls.merged({'enabled': False, 'commands': [{'id': 'open-steam', 'name': 'Steam', 'argv': ['steam']}]})
        fake = SimpleNamespace(controls_conf=lambda: conf, controls=SimpleNamespace(run=run))
        call = lambda arg: asyncio.run(FrameWork.controls_rpc(fake, 'controls_bracer_run', arg))
        with mock.patch.object(controls, 'command_folder_entries', return_value=[]):
            self.assertEqual(call({'action': 'screenshot'}), {'result': 'shot saved'})
            self.assertEqual(call({'action': 'command:open-steam'}), {'result': 'done'})
            for refused in ('passthrough_peek', 'original_aux', 'none', 'command:gone', 'rm -rf', None):
                with self.assertRaisesRegex(ValueError, 'no longer exists'):
                    call({'action': refused})
            # The rest of Controls still waits for Controls to be on.
            with self.assertRaisesRegex(ValueError, 'turned off'):
                asyncio.run(FrameWork.controls_rpc(fake, 'controls_run', {'action': 'screenshot'}))
        self.assertEqual(ran, ['screenshot', 'command:open-steam'])


class BracerAudioTests(unittest.TestCase):
    """The Audio quick action opens the Audio view, and closes it when pressed again."""
    def test_audio_button_opens_and_closes_its_page(self):
        from framework.server import FrameWork
        actions = []
        async def panel_action(arg):
            actions.append(arg)
        placement = {'wrist': {'rail': ['tweaks', 'run:audio_slider']},
                     'wristSecondary': {'rail': ['tweaks', 'run:audio_slider']}}
        overlay = SimpleNamespace(load_placement=lambda: placement, panel_action=panel_action,
                                  bracer={'open': False, 'module': ''},
                                  bracer_secondary={'open': False, 'module': ''})
        fake = SimpleNamespace(overlay=overlay)
        call = lambda arm=None: asyncio.run(FrameWork.controls_rpc(
            fake, 'controls_bracer_run', {'action': 'audio_slider', **({'bracer': arm} if arm else {})}))
        self.assertEqual(call(), {'result': 'opened'})
        self.assertEqual(actions[-1], {'action': 'wristTest', 'page': 'tweaks', 'active': 'run:audio_slider'})
        # The page is open on the Bracer: the same button closes it rather than reopening it.
        overlay.bracer = {'open': True, 'module': 'tweaks'}
        self.assertEqual(call(), {'result': 'closed'})
        self.assertEqual(actions[-1], {'action': 'wristTest', 'page': ''})
        # Closed again: the next press opens Audio afresh.
        overlay.bracer = {'open': False, 'module': ''}
        self.assertEqual(call(), {'result': 'opened'})
        # Each arm keeps its own view: Audio on the secondary opens and closes in place.
        overlay.bracer = {'open': False, 'module': ''}
        overlay.bracer_secondary = {'open': True, 'module': 'tweaks'}
        self.assertEqual(call('secondary'), {'result': 'opened'})
        self.assertEqual(actions[-1], {'action': 'wristTest', 'page': 'tweaks', 'active': 'run:audio_slider',
                                       'bracer': 'secondary'})
        self.assertEqual(call('secondary'), {'result': 'closed'})
        self.assertEqual(actions[-1], {'action': 'wristTest', 'page': '', 'bracer': 'secondary'})

    def test_audio_button_does_not_need_the_brightness_page(self):
        from framework.server import FrameWork
        actions = []
        async def panel_action(arg):
            actions.append(arg)
        overlay = SimpleNamespace(load_placement=lambda: {'wrist': {'rail': ['run:audio_slider']}},
                                  panel_action=panel_action,
                                  bracer={'open': False, 'module': ''},
                                  bracer_secondary={'open': False, 'module': ''})
        fake = SimpleNamespace(overlay=overlay)
        self.assertEqual(asyncio.run(FrameWork.controls_rpc(fake, 'controls_bracer_run',
                                                            {'action': 'audio_slider'})), {'result': 'opened'})
        self.assertEqual(actions[-1], {'action': 'wristTest', 'page': 'tweaks', 'active': 'run:audio_slider'})

    def test_audio_button_must_be_on_the_arm(self):
        from framework.server import FrameWork
        async def panel_action(arg):
            pass
        overlay = SimpleNamespace(load_placement=lambda: {'wrist': {'rail': []}},
                                  panel_action=panel_action)
        fake = SimpleNamespace(overlay=overlay)
        with self.assertRaisesRegex(ValueError, 'Audio quick action'):
            asyncio.run(FrameWork.controls_rpc(fake, 'controls_bracer_run', {'action': 'audio_slider'}))

    def test_fresh_open_starts_on_brightness_unless_audio_was_chosen(self):
        from framework.server import FrameWork
        async def panel_action(arg):
            pass
        placement = {'wrist': {'rail': ['tweaks', 'run:audio_slider']},
                     'wristSecondary': {'rail': ['tweaks', 'run:audio_slider']}}
        overlay = SimpleNamespace(load_placement=lambda: placement, panel_action=panel_action,
                                  bracer={'open': False, 'module': ''},
                                  bracer_secondary={'open': False, 'module': ''})
        fake = SimpleNamespace(overlay=overlay)
        call = lambda action, arm=None: asyncio.run(FrameWork.controls_rpc(
            fake, action, {'bracer': arm} if arm else {}))
        self.assertEqual(call('controls_bracer_page_mode'), {'mode': 'brightness'})
        self.assertEqual(call('controls_bracer_page_open'), {'mode': 'brightness'})
        # Audio's choice is waiting for the page the helper opened, and is used once.
        asyncio.run(FrameWork.controls_rpc(fake, 'controls_bracer_run', {'action': 'audio_slider'}))
        self.assertEqual(call('controls_bracer_page_mode', 'secondary'), {'mode': 'brightness'})
        self.assertEqual(call('controls_bracer_page_open'), {'mode': 'audio'})
        self.assertEqual(call('controls_bracer_page_open'), {'mode': 'brightness'})
        # The secondary arm's Audio choice stays on the secondary arm.
        asyncio.run(FrameWork.controls_rpc(fake, 'controls_bracer_run',
                                           {'action': 'audio_slider', 'bracer': 'secondary'}))
        self.assertEqual(call('controls_bracer_page_open'), {'mode': 'brightness'})
        self.assertEqual(call('controls_bracer_page_open', 'secondary'), {'mode': 'audio'})
        self.assertEqual(call('controls_bracer_page_mode', 'secondary'), {'mode': 'audio'})


if __name__ == '__main__':
    unittest.main()
