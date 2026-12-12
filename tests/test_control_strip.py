"""Control Strip: config, module gating, the cached status RPC and collapse."""
import asyncio
import copy
import tempfile
import unittest
from pathlib import Path

from framework import config
from framework.config import Store
from framework.server import FrameWork


class ConfigTests(unittest.TestCase):
    def test_default_validation_and_older_layouts(self):
        data = config.default()
        self.assertEqual(data['modules']['control_strip'], {'enabled': True, 'collapsed': False, 'hide_tray': True})
        config.validate(data)
        older = copy.deepcopy(data)
        del older['modules']['control_strip']
        config.validate(older)
        for bad in ({'enabled': 'yes'}, {'enabled': True, 'collapsed': 1}, {'enabled': True, 'extra': 1},
                    {'enabled': True, 'hide_tray': 'no'}, []):
            broken = copy.deepcopy(data)
            broken['modules']['control_strip'] = bad
            with self.assertRaisesRegex(ValueError, 'Control Strip'):
                config.validate(broken)


class RpcTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.app = FrameWork(Store(Path(self.tmp.name) / 'layout.json'))
        from unittest.mock import AsyncMock
        self.app.steam_audio.evaluate = AsyncMock(return_value=None)
        self.app.publish = lambda: asyncio.sleep(0)
        self.reads = []

        async def frame_vr():
            self.reads.append('frame')
            return {'values': {'eye_tracking': True}}

        async def pc_status():
            return {'paired': True, 'status': {'vr': {'values': {'multilink': False}}}}

        async def devices_state(tracked=True):
            self.assertFalse(tracked, 'the strip never reads tracked devices')
            return {'available': True, 'enabled': True, 'paired': [{'connected': True}, {'connected': False}]}
        self.app.frame_vr_settings = frame_vr
        self.app.pc_status = pc_status
        self.app.devices.state = devices_state
        self.radio_calls = []

        async def radio_state():
            self.reads.append('radios')
            return {'wifi': True, 'airplane': False}

        async def radio_set(name, enabled):
            self.radio_calls.append((name, enabled))
        self.app.radios.state = radio_state
        self.app.radios.set = radio_set
        self.js = []

        async def send_js(which, expression, require_truthy=False):
            self.js.append((which, expression))
            return True
        self.app.send_js = send_js

    async def asyncTearDown(self):
        self.tmp.cleanup()

    async def test_current_steam_audio_channels_drive_the_matching_controls(self):
        from unittest.mock import AsyncMock, patch
        from framework.steam_audio import READ
        values = {'main': {'available': True, 'muted': False, 'volume': .71},
                'mirror': {'available': True, 'muted': False, 'volume': .45},
                'microphone': {'available': True, 'muted': True, 'volume': 1}}
        self.app.steam_audio.evaluate = AsyncMock(side_effect=lambda expression: values if expression == READ else True)
        state = await self.app.rpc('main', {'action': 'strip_status'})
        self.assertEqual(state['audio'], {'available': True, 'muted': False, 'volume': 71, 'backend': 'steam_vr'})
        self.assertEqual(state['audio_mirror']['volume'], 45)
        self.assertTrue(state['microphone']['muted'])
        with patch('framework.server.audio.set_volume') as legacy:
            for name, method in (('volume', 'SetMainVolumeSettings'), ('mirror_volume', 'SetAudioMirrorVolumeSettings'), ('mic_volume', 'SetMicrophoneVolumeSettings')):
                reply = await self.app.rpc('main', {'action': 'strip_action', 'arg': {'name': name, 'value': 42, 'live': True}})
                self.assertEqual(reply, {'volume': 42})
                self.assertIn(method, self.app.steam_audio.evaluate.call_args.args[0])
            legacy.assert_not_called()

    async def test_mirror_audio_switches_the_paired_pcs_loopback(self):
        from unittest.mock import AsyncMock
        self.app.steam_audio.evaluate = AsyncMock(return_value={
            'main': {'available': True, 'muted': False, 'volume': .5}, 'mirror': {'available': False, 'muted': False, 'volume': 0},
            'microphone': {'available': True, 'muted': False, 'volume': 1}})
        calls = []

        class PC:
            def paired(self):
                return True

            def __init__(self):
                self.mirror = {'on': False, 'active': False, 'speakers': 'FiiO K5 Pro', 'reason': ''}

            def call(self, method, path, body=None):
                calls.append((method, path, body))
                if path == '/status':
                    return {'audio_mirror': dict(self.mirror)}
                if 'device' in body:
                    self.mirror = {**self.mirror, 'device': body['device']}
                else:
                    self.mirror = {**self.mirror, 'on': body['enabled'], 'active': body['enabled']}
                return dict(self.mirror)
        self.app.pc = PC()
        del self.app.pc_status  # the real one, asking the PC above
        self.app.pc_status_last = {'audio_mirror': {'on': False, 'active': False, 'speakers': 'FiiO K5 Pro'}}
        state = await self.app.rpc('main', {'action': 'strip_status', 'arg': {'fresh': True}})
        self.assertEqual(state['pc_audio_mirror'], {'on': False, 'active': False, 'speakers': 'FiiO K5 Pro', 'reason': ''})
        state = await self.app.rpc('main', {'action': 'strip_action', 'arg': {'name': 'pc_audio_mirror', 'enabled': True}})
        self.assertEqual(calls, [('POST', '/audio-mirror', {'enabled': True})])
        self.assertTrue(state['pc_audio_mirror']['on'])
        # The Controls/Bracer action switches it the other way, from the PC's own state read then (the
        # last poll may be older: here it still says off).
        self.app.pc_status_last = {'audio_mirror': {'on': False}}
        self.assertEqual((await self.app.set_pc_audio_mirror())['on'], False)
        self.assertEqual(calls[-2:], [('GET', '/status', None), ('POST', '/audio-mirror', {'enabled': False})])
        with self.assertRaises(ValueError):
            await self.app.set_pc_audio_mirror('on')
        # A Linux PC lists its outputs: the Audio card chooses the Mirror Device from them.
        self.app.pc.mirror['devices'] = [{'name': 'alsa_output.fiio', 'label': 'FiiO K5 Pro'}, {'name': 7, 'label': 'bad'}]
        state = await self.app.rpc('main', {'action': 'strip_action',
                                            'arg': {'name': 'pc_audio_mirror_device', 'device': 'alsa_output.fiio'}})
        self.assertEqual(calls[-1], ('POST', '/audio-mirror', {'device': 'alsa_output.fiio'}))
        self.assertEqual((state['pc_audio_mirror']['device'], state['pc_audio_mirror']['devices']),
                         ('alsa_output.fiio', [{'name': 'alsa_output.fiio', 'label': 'FiiO K5 Pro'}]))
        for bad in (None, 7, 'x' * 300):
            with self.assertRaises(ValueError):
                await self.app.set_pc_audio_mirror_device(bad)
        # Settings → General switches it too, and the bar rereads.
        serial = self.app.strip_serial
        status = await self.app.rpc('main', {'action': 'set_pc_audio_mirror', 'arg': {'device': ''}})
        self.assertEqual(calls[-2], ('POST', '/audio-mirror', {'device': ''}))
        self.assertEqual(status['status']['audio_mirror']['device'], '')
        self.assertEqual(self.app.strip_serial, serial + 1)

    async def test_a_status_poll_from_before_a_mirror_switch_does_not_undo_it(self):
        """The PC's status poll runs every few seconds: one asked before the switch answers with the
        old Mirror Audio, which used to put the bar's switch back and make the next press repeat it."""
        import threading
        asked, answer = threading.Event(), threading.Event()

        class PC:
            def paired(self):
                return True

            def call(self, method, path, body=None):
                if path == '/status':
                    asked.set()
                    answer.wait(5)
                    return {'audio_mirror': {'on': False}, 'capture': {}}
                return {'on': body['enabled'], 'active': True}
        self.app.pc = PC()
        del self.app.pc_status  # the real one, asking the PC above
        self.app.pc_status_last = {'audio_mirror': {'on': False}}
        poll = asyncio.create_task(self.app.pc_status())
        while not asked.is_set():
            await asyncio.sleep(0.01)
        await self.app.set_pc_audio_mirror(True)
        answer.set()
        await poll
        self.assertTrue(self.app.pc_status_last['audio_mirror']['on'])

    async def test_a_headset_button_makes_the_panel_reread_the_bar(self):
        from framework.input_worker import InputWorker
        pushes = []

        async def publish():
            pushes.append(self.app.strip_serial)
        self.app.publish = publish
        self.app._strip = (1e12, {'cached': True})
        worker = InputWorker(self.app, binary=Path('/nonexistent'))

        async def perform(action, conf, held):
            return 'muted'
        worker.perform = perform
        self.assertEqual(await worker.run('mic_mute_toggle', {}), 'muted')
        self.assertEqual((pushes, self.app._strip, self.app.state()['strip_serial']), ([1], None, 1))
        await worker.run('screenshot', {})
        self.assertEqual(pushes, [1], 'only for what the bar shows')

    async def test_the_pc_keyboard_action_switches_keyboard_to_frame(self):
        calls = []

        class PC:
            def paired(self):
                return True

            def call(self, method, path, body=None):
                calls.append((method, path, body))
                return {'on': body['on']}
        self.app.pc = PC()
        self.app.health.streaming = False
        with self.assertRaises(ValueError):
            await self.app.set_pc_keyboard_passthrough()
        self.app.health.streaming = True
        self.assertTrue(await self.app.set_pc_keyboard_passthrough())
        self.app.pc_keys.on = True   # the PC handed it over (the collector saw it)
        self.assertFalse(await self.app.set_pc_keyboard_passthrough())
        self.assertEqual(calls, [('POST', '/keyboard/switch', {'on': True}), ('POST', '/keyboard/switch', {'on': False})])

    async def test_the_keyboard_page_switches_both_ways_of_typing_across(self):
        calls = []

        class PC:
            def paired(self):
                return True

            def call(self, method, path, body=None):
                calls.append((method, path, body))
                if path == '/status':
                    return {'keyboard': {'available': True, 'enabled': True, 'on': False, 'keep': False, 'hotkey': 'Ctrl+Alt+K'}}
                if path == '/keyboard/switch':
                    return {'available': True, 'enabled': True, 'on': body['on'], 'keep': False, 'hotkey': 'Ctrl+Alt+K'}
                return {'available': True, 'enabled': True, 'on': False, 'keep': body['keep'], 'hotkey': 'Ctrl+Alt+K'}
        self.app.pc = PC()
        del self.app.pc_status  # the real one, asking the PC above
        self.app.health.streaming = True
        status = await self.app.rpc('main', {'action': 'pc_keyboard_status'})
        self.assertEqual(status, {'paired': True, 'type_on_pc': False, 'streaming': True, 'to_frame': False,
                                  'available': True, 'keep': False, 'hotkey': 'Ctrl+Alt+K', 'text_fields_reason': ''})
        status = await self.app.rpc('main', {'action': 'pc_keyboard_switch', 'arg': {'on': True}})
        self.assertTrue(status['to_frame'])
        status = await self.app.rpc('main', {'action': 'pc_keyboard_keep', 'arg': {'keep': True}})
        self.assertTrue(status['keep'])
        self.assertEqual(calls[1:], [('POST', '/keyboard/switch', {'on': True}), ('POST', '/keyboard/settings', {'keep': True})])
        for action, arg in (('pc_keyboard_switch', {'on': 'yes'}), ('pc_keyboard_keep', {}), ('pc_keyboard_keep', {'keep': 1})):
            with self.assertRaises(ValueError):
                await self.app.rpc('main', {'action': action, 'arg': arg})

    async def test_a_text_field_focused_on_the_pc_opens_the_keyboard_typing_there(self):
        from unittest.mock import AsyncMock
        self.assertEqual(self.app.pc_keys.text_field, self.app.pc_text_field)
        self.app.rpc = AsyncMock(return_value=None)
        self.app.framework_keyboard.mode = 'text'
        await self.app.pc_text_field()
        self.app.rpc.assert_awaited_once_with('main', {'action': 'desktop_keyboard', 'arg': {'on': True}})
        keyboard = self.app.framework_keyboard
        keyboard.mode, keyboard.target = 'desktop', 'pc'  # already typing on the PC: left as it is
        await self.app.pc_text_field()
        keyboard.target = 'frame'  # open, typing on the Frame: on the PC now, without reopening
        await self.app.pc_text_field()
        self.assertEqual((self.app.rpc.await_count, keyboard.target), (1, 'pc'))
        keyboard.mode = 'text'
        self.app.rpc.side_effect = ValueError('Restart SteamVR and approve desktop keyboard access')
        await self.app.pc_text_field()  # logged, not raised into the key poll

    async def test_the_keyboards_keys_go_to_the_pc_or_the_frame(self):
        from unittest.mock import AsyncMock, MagicMock
        self.app.rpc = AsyncMock(return_value=None)
        self.app.frame_typing = MagicMock()
        keyboard = self.app.framework_keyboard
        keyboard.on_target = self.app.frame_typing.target  # never a real keyboard device in a test
        keyboard.pc_streaming = lambda: True
        keyboard.set_mode('desktop')                       # streaming: opens on the PC
        await self.app.keyboard_key({'text': 'a'})
        self.app.rpc.assert_awaited_once_with('main', {'action': 'desktop_key', 'arg': {'text': 'a'}})
        await self.app.keyboard_key({'switch': 'target'})  # the Type on key
        await self.app.keyboard_key({'key': 'Enter'})
        self.app.frame_typing.type.assert_called_once_with({'key': 'Enter'})
        self.assertEqual(self.app.rpc.await_count, 1)
        # Type on PC while it is open on the Frame: it types on the PC, nothing reopens.
        self.app.pc.call = MagicMock(return_value={'input': {'desktop_keyboard': True}})
        self.app.overlay.send = AsyncMock()
        self.app.rpc = FrameWork.rpc.__get__(self.app)
        await self.app.rpc('main', {'action': 'desktop_keyboard', 'arg': {'on': True}})
        self.assertTrue(keyboard.typing_on_pc)
        self.app.overlay.send.assert_not_awaited()
        keyboard.set_mode('text')

    async def test_status_follows_enabled_modules_and_is_cached(self):
        status = await self.app.rpc('main', {'action': 'strip_status'})
        self.assertEqual(status['bluetooth'], {'available': True, 'enabled': True, 'connected': 1})
        self.assertEqual(status['radios'], {'wifi': True, 'airplane': False})
        self.assertNotIn('eye_tracking', status)
        self.assertNotIn('multilink', status)
        self.assertNotIn('health', status, 'the streaming button replaces the health chip')
        self.assertEqual(status['stream_links'], 0)
        self.assertIn('percent', status['battery'])
        await self.app.rpc('main', {'action': 'strip_status'})
        self.assertEqual(len(self.reads), 1, 'polls within a few seconds reuse the reading')
        await self.app.rpc('main', {'action': 'strip_status', 'arg': {'fresh': True}})
        self.assertEqual(len(self.reads), 2, 'after an action the strip rereads at once')
        for module in ('tweaks', 'devices', 'diagnostics'):
            await self.app.rpc('main', {'action': 'set_module_enabled', 'arg': {'module_id': module, 'enabled': False}})
        status = await self.app.rpc('main', {'action': 'strip_status', 'arg': {'fresh': True}})
        self.assertEqual(set(status), {'battery', 'radios', 'tray', 'stream_links', 'stream', 'wifi_signal', 'audio',
                                       'microphone', 'notifications', 'clock', 'items', 'pc_stuck'},
                         'controls for turned-off modules are not shown')

    async def test_items_can_be_switched_off_one_by_one(self):
        status = await self.app.rpc('main', {'action': 'strip_status'})
        self.assertTrue(all(status['items'].values()), 'every item is shown until it is switched off')
        self.assertIn('audio', status)
        state = await self.app.rpc('main', {'action': 'set_strip_item', 'arg': {'item': 'audio', 'enabled': False}})
        self.assertEqual(state['config']['modules']['control_strip']['items'], {'audio': False})
        status = await self.app.rpc('main', {'action': 'strip_status'})
        self.assertFalse(status['items']['audio'])
        self.assertNotIn('audio', status, 'a switched-off item is not read at all')
        self.assertIn('"audio": false', self.app.bar_state_js(), "Steam's own icon stays when the item is off")
        for bad in ({'item': 'launcher', 'enabled': False}, {'item': 'audio', 'enabled': 'no'}):
            with self.assertRaisesRegex(ValueError, 'Invalid Command Bar item'):
                await self.app.rpc('main', {'action': 'set_strip_item', 'arg': bad})

    async def test_cards_and_buttons_keep_their_order(self):
        from framework.config import validate
        state = await self.app.rpc('main', {'action': 'set_strip_order', 'arg': {'kind': 'cards', 'order': ['battery', 'clock']}})
        state = await self.app.rpc('main', {'action': 'set_strip_order',
                                            'arg': {'kind': 'buttons', 'order': ['notifications', 'wifi', 'record']}})
        strip = state['config']['modules']['control_strip']
        self.assertEqual((strip['card_order'], strip['button_order']), (['battery', 'clock'], ['notifications', 'wifi', 'record']))
        validate(self.app.store.state)
        for bad in ({'kind': 'cards', 'order': ['clock', 'clock']}, {'kind': 'cards', 'order': ['wifi']},
                    {'kind': 'buttons', 'order': 'wifi'}, {'kind': 'tabs', 'order': []}):
            with self.assertRaises(ValueError, msg=bad):
                await self.app.rpc('main', {'action': 'set_strip_order', 'arg': bad})

    async def test_stop_streaming_needs_confirmation_and_presses_steams_button(self):
        from unittest.mock import patch
        with self.assertRaisesRegex(ValueError, 'Confirm'):
            await self.app.rpc('main', {'action': 'strip_action', 'arg': {'name': 'stop_streaming'}})
        pressed = []

        async def fake_press(open_popup):
            await open_popup()
            pressed.append(True)
            return True
        with patch('framework.rpc.strip.press_stop', fake_press):
            await self.app.rpc('main', {'action': 'strip_action', 'arg': {'name': 'stop_streaming', 'confirm': True}})
        self.assertEqual(pressed, [True])
        self.assertEqual(self.js[-1], ('bar', 'window.FrameWorkBar&&FrameWorkBar.pressTray("streaming")'))

        async def missing(open_popup):
            return False
        with patch('framework.rpc.strip.press_stop', missing):
            with self.assertRaisesRegex(ValueError, 'not available'):
                await self.app.rpc('main', {'action': 'strip_action', 'arg': {'name': 'stop_streaming', 'confirm': True}})

    async def test_start_streaming_uses_steams_vr_stream_for_an_online_pc(self):
        from unittest.mock import patch
        from framework import stream_indicator
        self.assertEqual(stream_indicator.parse_hosts([
            {'name': 'Desk-PC', 'id': '5780172204865573184', 'status': 'Connected', 'vr': True},
            {'name': 'Laptop', 'id': '12', 'status': 'Offline', 'vr': True},
            {'name': 'Deck', 'id': '13', 'status': 'Connected', 'vr': False},
            {'name': 'Bad', 'id': '1; alert(1)', 'status': 'Connected', 'vr': True}]),
            [{'name': 'Desk-PC', 'id': '5780172204865573184', 'online': True},
             {'name': 'Laptop', 'id': '12', 'online': False}])

        async def hosts():
            return [{'name': 'Desk-PC', 'id': '57', 'online': True}]
        with patch('framework.server.read_hosts', hosts):
            status = await self.app.rpc('main', {'action': 'strip_status', 'arg': {'fresh': True}})
        self.assertEqual(status['stream']['hosts'], [{'name': 'Desk-PC', 'id': '57', 'online': True}])
        self.assertFalse(status['stream']['active'])
        started = []

        async def start(client):
            started.append(client)
        with patch('framework.rpc.strip.start_stream', start):
            await self.app.rpc('main', {'action': 'strip_action', 'arg': {'name': 'start_streaming', 'host': '57'}})
            self.assertEqual(started, ['57'])
            self.app.health.streaming = True
            with self.assertRaisesRegex(ValueError, 'Already streaming'):
                await self.app.rpc('main', {'action': 'strip_action', 'arg': {'name': 'start_streaming', 'host': '57'}})

    async def test_start_stream_checks_the_pc_before_calling_steam(self):
        from unittest.mock import patch
        from framework import stream_indicator
        sent = []

        async def evaluate(tab, expression):
            sent.append(expression)
            if expression == stream_indicator.HOSTS_EXPRESSION:
                return [{'name': 'Desk-PC', 'id': '57', 'status': 'Connected', 'vr': True},
                        {'name': 'Laptop', 'id': '12', 'status': 'Offline', 'vr': True}]
            return True

        async def shared():
            return {'webSocketDebuggerUrl': 'ws://x'}
        with patch.object(stream_indicator, '_evaluate', evaluate), patch.object(stream_indicator, '_shared', shared):
            for bad, message in (('abc', 'Choose a PC'), ('99', 'not paired'), ('12', 'not available')):
                with self.assertRaisesRegex(ValueError, message):
                    await stream_indicator.start_stream(bad)
            self.assertEqual((await stream_indicator.start_stream('57'))['name'], 'Desk-PC')
        self.assertEqual(sent[-1], '(() => { SteamClient.Apps.StreamGame(250820, "57", -1); return true; })()')

    async def test_volume_actions_are_validated(self):
        calls = []

        def runner(command, **_):
            calls.append(command)

            class Result:
                returncode = 0
                stdout = 'Volume: 0.40 [MUTED]\n'
            return Result()
        from framework import audio
        self.assertEqual(audio.status(runner), {'available': True, 'volume': 40, 'muted': True})
        audio.set_volume(65, runner)
        audio.set_muted(False, runner)
        self.assertEqual(calls[1:], [['wpctl', 'set-volume', '@DEFAULT_AUDIO_SINK@', '0.65'],
                                     ['wpctl', 'set-mute', '@DEFAULT_AUDIO_SINK@', '0']])
        for bad in (-1, 101, '50', True):
            with self.assertRaises(ValueError):
                audio.set_volume(bad, runner)
        with self.assertRaises(ValueError):
            audio.set_muted('yes', runner)
        # While the slider moves, a volume change answers at once without rereading the bar.
        from unittest.mock import patch
        with patch('framework.server.audio.set_volume') as set_volume:
            reply = await self.app.rpc('main', {'action': 'strip_action', 'arg': {'name': 'volume', 'value': 55, 'live': True}})
        set_volume.assert_called_once_with(55)
        self.assertEqual(reply, {'volume': 55})

    async def test_tray_report_actions_and_hiding(self):
        await self.app.rpc('bar', {'action': 'tray', 'arg': {
            'room_view': {'present': True, 'active': True, 'label': '', 'icon': [{'d': 'M1 1L2 2Z', 'evenodd': True}, {'d': '<script>'}]},
            'streaming': {'present': True, 'label': 'Streaming from PC'},
            'launcher': {'present': True}, 'playspace': 'junk'}})
        self.assertEqual(self.app.tray, {'room_view': {'present': True, 'active': True, 'label': '',
                                                       'icon': [{'d': 'M1 1L2 2Z', 'evenodd': True}]},
                                         'streaming': {'present': True, 'active': False, 'label': 'Streaming from PC', 'icon': []}},
                         'only SVG path data is kept from the page')
        status = await self.app.rpc('main', {'action': 'strip_status'})
        self.assertTrue(status['tray']['room_view']['active'])
        self.assertEqual(status['clock']['hour24'], None, "Steam's clock format is unknown until the bar reports it")
        for clock, hour24 in (({'hour24': True}, True), ({'hour24': 'yes'}, None), ({'hour24': False}, False)):
            await self.app.rpc('bar', {'action': 'tray', 'arg': {'clock': clock}})
            status = await self.app.rpc('main', {'action': 'strip_status'})
            self.assertEqual(status['clock']['hour24'], hour24)
        await self.app.rpc('main', {'action': 'strip_action', 'arg': {'name': 'room_view'}})
        self.assertEqual(self.js[-1], ('bar', 'window.FrameWorkBar&&FrameWorkBar.pressTray("room_view")'))
        await self.app.rpc('main', {'action': 'strip_action', 'arg': {'name': 'wifi', 'enabled': False}})
        self.assertEqual(self.radio_calls, [('wifi', False)])
        with self.assertRaisesRegex(ValueError, 'Invalid Control Strip action'):
            await self.app.rpc('main', {'action': 'strip_action', 'arg': {'name': 'launch_program'}})
        with self.assertRaises(Exception):
            await self.app.rpc('bar', {'action': 'strip_action', 'arg': {'name': 'wifi', 'enabled': False}})
        self.assertIn('"hide_tray": true', self.app.bar_state_js())
        await self.app.rpc('main', {'action': 'set_strip_hide_tray', 'arg': {'enabled': False}})
        self.assertIn('"hide_tray": false', self.app.bar_state_js())
        await self.app.rpc('main', {'action': 'set_strip_hide_tray', 'arg': {'enabled': True}})
        await self.app.rpc('main', {'action': 'set_module_enabled', 'arg': {'module_id': 'control_strip', 'enabled': False}})
        self.assertIn('"hide_tray": false', self.app.bar_state_js(), 'tray buttons come back when the strip is off')

    async def test_collapse_and_module_toggle(self):
        state = await self.app.rpc('main', {'action': 'set_strip_collapsed', 'arg': {'collapsed': True}})
        self.assertTrue(state['config']['modules']['control_strip']['collapsed'])
        with self.assertRaisesRegex(ValueError, 'Invalid Control Strip'):
            await self.app.rpc('main', {'action': 'set_strip_collapsed', 'arg': {'collapsed': 'yes'}})
        await self.app.rpc('main', {'action': 'set_module_enabled', 'arg': {'module_id': 'control_strip', 'enabled': False}})
        with self.assertRaisesRegex(ValueError, 'disabled'):
            await self.app.rpc('main', {'action': 'strip_status'})
        with self.assertRaises(Exception):
            await self.app.rpc('bar', {'action': 'strip_status'})


@unittest.skipUnless(__import__('shutil').which('node'), 'node is required to run the Steam-side script')
class RadioScriptTests(unittest.TestCase):
    def test_reads_and_sets_through_steam(self):
        import json, subprocess
        from framework import radios
        fake = r"""
const calls = [];
const network = {m_bWifiEnabled: true, SetWifiEnabled() {}};
const system = {AirplaneModeEnabled: {Value: false}, SetAirplaneMode() {}};
const window = {__fwSteam: {network, system}};
const SteamClient = {System: {SetAirplaneMode: v => calls.push(['airplane', v]),
  Network: {SetWifiEnabled: v => calls.push(['wifi', v])}}};
const out = [eval(%s), eval(%s), eval(%s)];
console.log(JSON.stringify({out, calls}));
""" % (json.dumps(radios.STATE), json.dumps(radios.SET % ('false', '"wifi"')), json.dumps(radios.SET % ('true', '"airplane"')))
        result = subprocess.run(['node', '-e', fake], capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(json.loads(data['out'][0]), {'wifi': True, 'airplane': False})
        self.assertEqual(data['out'][1:], ['ok', 'ok'])
        self.assertEqual(data['calls'], [['wifi', False], ['airplane', True]])

    def test_validation(self):
        from framework.radios import Radios
        sent = []

        async def evaluate(expr):
            sent.append(expr)
            return 'ok'
        r = Radios(evaluate)
        for name, value in (('bluetooth', True), ('wifi', 'off')):
            with self.assertRaises(ValueError):
                asyncio.run(r.set(name, value))
        self.assertEqual(sent, [])


if __name__ == '__main__':
    unittest.main()


class NotificationTests(unittest.IsolatedAsyncioTestCase):
    def test_steam_notifications_are_validated_and_described(self):
        from framework import notifications
        parsed = notifications.parse({'available': True, 'unviewed': 1,
            'items': [
                {'id': '198837809955', 'type': 8, 'timestamp': 1794265242, 'read': False, 'count': 1,
                 'body': '{"appid":2569760,"count":1,"appids":[2569760]}'},
                {'id': '197104407396', 'type': 5, 'timestamp': 1792656179, 'read': True, 'count': 1, 'body': '{"requestor_id":1}'},
                {'id': '1); alert(1', 'type': 5, 'timestamp': 1, 'read': False, 'body': ''},
                {'id': '5', 'type': 99, 'timestamp': 'soon', 'read': False, 'body': 'not json'}]})
        self.assertEqual(parsed['unread'], 2)
        self.assertEqual([item['id'] for item in parsed['items']], ['198837809955', '197104407396', '5'], 'newest first; bad ids dropped')
        self.assertEqual(parsed['items'][0], {'id': '198837809955', 'kind': 'sale', 'title': 'Wishlist sale',
            'detail': '1 game from your wishlist is on sale', 'timestamp': 1794265242, 'read': False, 'count': 1})
        self.assertEqual(parsed['items'][2]['title'], 'Steam notification')
        self.assertNotIn('summary', parsed, 'pending counts repeat the list, so they are not shown')
        self.assertEqual(notifications.parse(None)['available'], False)

    async def test_notification_actions_are_checked_before_steam_is_asked(self):
        from unittest.mock import patch
        from framework import notifications
        sent = []

        async def evaluate(tab, expression):
            sent.append(expression)
            return True

        async def shared():
            return {'webSocketDebuggerUrl': 'ws://x'}
        with patch.object(notifications, '_evaluate', evaluate), patch.object(notifications, '_shared', shared):
            for bad in (('delete', '1'), ('read', None), ('read', '1; x'), ('dismiss', 5)):
                with self.assertRaises(ValueError):
                    await notifications.act(*bad)
            self.assertEqual(sent, [])
            await notifications.act('read', '42')
            self.assertIn('store.MarkItemRead("42")', sent[-1])
            await notifications.act('dismiss', '42')
            self.assertIn('store.MarkItemHidden("42")', sent[-1])
            await notifications.act('read_all')
            self.assertIn('store.MarkAllItemsRead()', sent[-1])
            await notifications.act('viewed')
            self.assertIn('window.NotificationStore.Viewed()', sent[-1])
            with self.assertRaises(ValueError):
                await notifications.act('view', 'x')

    async def test_viewing_a_notification_marks_it_read_and_opens_its_page(self):
        from unittest.mock import patch
        from framework import notifications
        sent = []
        item = {'type': 5, 'body': '{"requestor_id":1}', 'steamid': '76561198000000001'}

        async def evaluate(tab, expression):
            sent.append(expression)
            return item if len(sent) == 1 else True

        async def shared():
            return {'webSocketDebuggerUrl': 'ws://x'}
        with patch.object(notifications, '_evaluate', evaluate), patch.object(notifications, '_shared', shared):
            await notifications.act('view', '42')
        self.assertIn('String(r.item.notification_id) === "42"', sent[0])
        self.assertIn('store.MarkItemRead("42")', sent[1])
        self.assertIn('nav.SteamWeb(target.url)', sent[1])
        self.assertIn('"https://steamcommunity.com/profiles/76561198000000001/friends/pending"', sent[1])
        sent.clear()
        item = None
        with patch.object(notifications, '_evaluate', evaluate), patch.object(notifications, '_shared', shared):
            with self.assertRaises(ValueError):
                await notifications.act('view', '42')

    def test_each_notification_opens_the_page_steam_opens(self):
        from framework import notifications as n
        me = '76561198000000001'
        self.assertEqual(n.target(8, '{"appid":2569760,"count":1,"appids":[2569760]}', me),
                         {'url': 'https://store.steampowered.com/app/2569760/'})
        self.assertEqual(n.target(8, '{"count":2,"appids":[10,20]}', me),
                         {'url': f'https://store.steampowered.com/wishlist/profiles/{me}/?wng=10,20#sort=discount'})
        self.assertEqual(n.target(5, '', 'bad'), {'url': 'https://steamcommunity.com/my/friends/pending'})
        self.assertEqual(n.target(9, '', me), {'url': f'https://steamcommunity.com/profiles/{me}/tradeoffers'})
        self.assertEqual(n.target(2, '', me), {'url': 'https://store.steampowered.com/gifts/'})
        self.assertEqual(n.target(22, '{"appid":440}', me), {'app': 440})
        self.assertEqual(n.target(10, '{"link":"https://store.steampowered.com/news/app/1"}', me),
                         {'url': 'https://store.steampowered.com/news/app/1'})
        # Only Steam's own sites; anything else is marked read without opening a page.
        self.assertIsNone(n.target(10, '{"link":"https://evil.example/"}', me))
        self.assertIsNone(n.target(10, '{"link":"javascript:alert(1)"}', me))
        self.assertIsNone(n.target(24, 'not json', me))

    def test_microphone_uses_the_default_source(self):
        from framework import audio
        calls = []

        def runner(command, **_):
            calls.append(command)

            class Result:
                returncode = 0
                stdout = 'Volume: 0.80\n'
            return Result()
        self.assertEqual(audio.status(runner, target=audio.SOURCE), {'available': True, 'volume': 80, 'muted': False})
        audio.set_volume(30, runner, target=audio.SOURCE)
        audio.set_muted(True, runner, target=audio.SOURCE)
        self.assertEqual(calls, [['wpctl', 'get-volume', '@DEFAULT_AUDIO_SOURCE@'],
                                 ['wpctl', 'set-volume', '@DEFAULT_AUDIO_SOURCE@', '0.30'],
                                 ['wpctl', 'set-mute', '@DEFAULT_AUDIO_SOURCE@', '1']])


class ClockSizeTests(unittest.IsolatedAsyncioTestCase):
    async def test_clock_size_is_one_of_three(self):
        import tempfile
        from pathlib import Path
        from framework.config import Store
        from framework.server import FrameWork
        with tempfile.TemporaryDirectory() as tmp:
            app = FrameWork(Store(Path(tmp) / 'layout.json'))

            async def publish():
                return None
            app.publish = publish
            await app.rpc('main', {'action': 'set_clock_size', 'arg': {'size': 'large'}})
            self.assertEqual(app.store.state['modules']['control_strip']['clock_size'], 'large')
            for bad in ('huge', None, ['small'], 3):
                with self.assertRaises(ValueError):
                    await app.rpc('main', {'action': 'set_clock_size', 'arg': {'size': bad}})
            self.assertEqual(app.store.state['modules']['control_strip']['clock_size'], 'large')
            await app.rpc('main', {'action': 'set_battery_size', 'arg': {'size': 'medium'}})
            strip = app.store.state['modules']['control_strip']
            self.assertEqual((strip['battery_size'], strip['clock_size']), ('medium', 'large'))
            for bad in ('tiny', None, {'size': 'large'}):
                with self.assertRaises(ValueError):
                    await app.rpc('main', {'action': 'set_battery_size', 'arg': {'size': bad}})
            self.assertEqual(app.store.state['modules']['control_strip']['battery_size'], 'medium')
