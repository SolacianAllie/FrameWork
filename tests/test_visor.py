"""Visor: settings, the button chord, the controller feed's buttons, and the service's part."""
import asyncio
import json
import tempfile
import unittest
from pathlib import Path

from framework.config import Store, default, validate
from framework.monitor_input import MonitorGripInput
from framework.overlay import calibration_report
from framework.server import FrameWork
from framework.visor import (BUTTON_IDS, DEFAULTS, ChordDetector, change_visor, pressed_buttons, validate_visor,
                             visor_settings)


class VisorSettingsTest(unittest.TestCase):
    def test_defaults(self):
        settings = visor_settings(None)
        self.assertFalse(settings['enabled'], 'off until switched on')
        self.assertEqual(settings['chord'], {'buttons': ['left.grip', 'right.grip', 'left.thumbstick', 'right.thumbstick'],
                                             'hold_ms': 2000}, 'both grips and L3 + R3, held two seconds')
        self.assertNotIn('follow', settings, 'always fixed in view')
        self.assertEqual(settings['edges'], {'side': 30, 'top': 20, 'bottom': 20})
        self.assertEqual(settings['look'], {'dwell_ms': 300, 'linger_ms': 1500, 'ring': 3, 'ring_show': 'moving'})
        self.assertEqual(set(settings['items']), {'bar', 'panel', 'clock', 'battery', 'diagnostics', 'system',
                                                  'controllers', 'network', 'notifications', 'recording'})
        # The newer cards start off; each has the settings every module has.
        for card in ('diagnostics', 'system', 'controllers', 'network', 'notifications'):
            self.assertFalse(settings['items'][card]['on'])
            self.assertEqual(set(settings['items'][card]), {'on', 'place', 'show', 'opacity', 'zone'})
        self.assertEqual((settings['items']['bar']['place'], settings['items']['panel']['place']), ('top', 'right'))
        validate_visor(DEFAULTS)

    def test_changes_merge_and_validate(self):
        modules = {}
        change_visor(modules, {'enabled': True})
        change_visor(modules, {'items': {'clock': {'place': 'bottom-left'}}})
        change_visor(modules, {'items': {'clock': {'show': 'armed'}}})
        change_visor(modules, {'chord': {'buttons': ['right.a', 'right.b']}})
        change_visor(modules, {'chord': {'hold_ms': 0}})
        change_visor(modules, {'edges': {'side': 52}})
        change_visor(modules, {'edges': {'bottom': 41}})
        change_visor(modules, {'items': {'battery': {'show': 'look'}}, 'look': {'dwell_ms': 0}})
        self.assertEqual(modules['visor'], {'enabled': True,
                                            'items': {'clock': {'place': 'bottom-left', 'show': 'armed'},
                                                      'battery': {'show': 'look'}},
                                            'chord': {'buttons': ['right.a', 'right.b'], 'hold_ms': 0},
                                            'edges': {'side': 52, 'bottom': 41}, 'look': {'dwell_ms': 0}})
        settings = visor_settings(modules['visor'])
        self.assertEqual(settings['items']['clock'], {'on': True, 'place': 'bottom-left', 'show': 'armed', 'opacity': 90,
                                                      'zone': {'left': 6, 'right': 6, 'up': 6, 'down': 6}})
        self.assertEqual(settings['items']['panel']['place'], 'right', 'others keep their defaults')
        self.assertEqual(settings['edges'], {'side': 52, 'top': 20, 'bottom': 41})
        self.assertEqual(settings['look'], {'dwell_ms': 0, 'linger_ms': 1500, 'ring': 3, 'ring_show': 'moving'})

    def test_a_follow_mode_from_an_older_layout_is_dropped(self):
        modules = {'visor': {'enabled': True, 'follow': 'soft'}}
        validate_visor(modules['visor'])
        self.assertNotIn('follow', visor_settings(modules['visor']))
        change_visor(modules, {'follow': 'hard', 'distance': 1.2})
        self.assertEqual(modules['visor'], {'enabled': True, 'distance': 1.2})

    def test_gaze_calibration(self):
        modules = {}
        fit = {'yaw': [1.23, 0.02, 5.7], 'pitch': [-0.01, 1.26, 0.3]}
        change_visor(modules, {'look': {'calibration': fit}})
        self.assertEqual(visor_settings(modules['visor'])['look'], {'dwell_ms': 300, 'linger_ms': 1500, 'ring': 3, 'ring_show': 'moving', 'calibration': fit})
        # Other look settings leave it alone; None clears it.
        change_visor(modules, {'look': {'dwell_ms': 500}})
        self.assertEqual(modules['visor']['look']['calibration'], fit)
        change_visor(modules, {'look': {'calibration': None}})
        self.assertIsNone(visor_settings(modules['visor'])['look']['calibration'])
        # A curved fit: six terms on each axis, the square terms gentle.
        curved = {'yaw': [0.98, 0.04, 0.5, 0.0012, -0.0003, 0.0021], 'pitch': [0.01, 1.05, -1.7, -0.0008, 0.0015, 0.004]}
        change_visor(modules, {'look': {'calibration': curved}})
        self.assertEqual(modules['visor']['look']['calibration'], curved)
        for bad in ({'yaw': [1, 0, 0]}, {'yaw': [1, 0], 'pitch': [0, 1, 0]}, {'yaw': [3, 0, 0], 'pitch': [0, 1, 0]},
                    {'yaw': [1, 0, 0, 0, 0, 0], 'pitch': [0, 1, 0]}, {'yaw': [1, 0, 0, 0.03, 0, 0], 'pitch': [0, 1, 0, 0, 0, 0]},
                    {'yaw': [1, 0, 0, 0, 0], 'pitch': [0, 1, 0, 0, 0]}, {'yaw': 'curved', 'pitch': [0, 1, 0]},
                    {'yaw': [1, 0.9, 0], 'pitch': [0, 1, 0]}, {'yaw': [1, 0, 0], 'pitch': [0, 1, 20]},
                    {'yaw': [1, 0, float('nan')], 'pitch': [0, 1, 0]}, {'yaw': ['1', 0, 0], 'pitch': [0, 1, 0]}, [1]):
            with self.assertRaises(ValueError, msg=bad):
                change_visor({}, {'look': {'calibration': bad}})

    def test_spline_calibration_ring_and_panel_direction(self):
        # The headset's 25 readings and the fit made from them; the service keeps them as they are.
        points = [[round(0.8 * x - 3, 2), round(0.8 * y + 1, 2), x, y] for x in (-28, -14, 0, 14, 28) for y in (-18, -9, 0, 9, 18)]
        for fix in ({'points': points, 'fit': 'spline', 'smooth': 16}, {'points': points[:9], 'fit': 'straight'}):
            self.assertEqual(change_visor({}, {'look': {'calibration': fix}})['visor']['look']['calibration'], fix)
        for bad in ({'points': points, 'fit': 'spline'},                          # a spline needs its smoothing
                    {'points': points, 'fit': 'straight', 'smooth': 16},
                    {'points': points, 'fit': 'spline', 'smooth': 5},
                    {'points': points[:8], 'fit': 'straight'},                    # too few readings
                    {'points': points + points, 'fit': 'straight'},               # too many
                    {'points': [[0, 0, 40, 0]] * 9, 'fit': 'straight'},           # a reading far from its target
                    {'points': [[0, 0, 0]] * 9, 'fit': 'straight'}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                change_visor({}, {'look': {'calibration': bad}})
        # The quick check's correction rides on the calibration, or stands alone.
        drift = {'x': 1.5, 'y': -2.25, 'roll': -6.9}
        for fix in ({'points': points, 'fit': 'spline', 'smooth': 16, 'drift': drift}, {'drift': drift},
                    {'yaw': [1, 0, 0], 'pitch': [0, 1, 0], 'drift': drift}):
            self.assertEqual(change_visor({}, {'look': {'calibration': fix}})['visor']['look']['calibration'], fix)
        for bad in ({'drift': {'x': 16, 'y': 0, 'roll': 0}}, {'drift': {'x': 0, 'y': 0}}, {'drift': [0, 0, 0]},
                    {'drift': {'x': 0, 'y': 0, 'roll': float('nan')}}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                change_visor({}, {'look': {'calibration': bad}})
        # The open Panel moved on its own, and back beside its button.
        moved = change_visor({}, {'items': {'panel': {'open_at': {'x': -12.5, 'y': 20}}}})
        self.assertEqual(moved['visor']['items']['panel']['open_at'], {'x': -12.5, 'y': 20})
        self.assertIsNone(change_visor(moved, {'items': {'panel': {'open_at': None}}})['visor']['items']['panel']['open_at'])
        for bad in ({'panel': {'open_at': {'x': 90, 'y': 0}}}, {'panel': {'open_at': [1, 2]}}, {'clock': {'open_at': None}}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                change_visor({}, {'items': bad})
        # The gaze ring: 0 to 15 degrees, shown while moving modules, always or never.
        look = change_visor({}, {'look': {'ring': 6, 'ring_show': 'always'}})['visor']['look']
        self.assertEqual((look['ring'], look['ring_show']), (6, 'always'))
        for bad in ({'ring': 16}, {'ring': -1}, {'ring': 2.5}, {'ring_show': 'sometimes'}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                change_visor({}, {'look': bad})
        # Which way the Visor's Panel opens: one axis at a time; only the Panel has it.
        modules = change_visor({}, {'items': {'panel': {'expand': {'y': 'up'}}}})
        modules = change_visor(modules, {'items': {'panel': {'expand': {'x': 'left'}}}})
        self.assertEqual(modules['visor']['items']['panel']['expand'], {'x': 'left', 'y': 'up'})
        self.assertEqual(visor_settings({'items': {'panel': {'expand': {'y': 'down'}}}})['items']['panel']['expand'],
                         {'x': 'auto', 'y': 'down'})
        for bad in ({'panel': {'expand': {'y': 'sideways'}}}, {'panel': {'expand': {'z': 'up'}}},
                    {'clock': {'expand': {'y': 'up'}}}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                change_visor({}, {'items': bad})

    def test_free_places_and_look_zones(self):
        modules = {}
        change_visor(modules, {'items': {'clock': {'place': 'free', 'at': {'x': -12.5, 'y': 4}}}})
        change_visor(modules, {'items': {'bar': {'place': 'free', 'at': {'x': 0, 'y': 18}}}})
        change_visor(modules, {'items': {'panel': {'place': 'free', 'at': {'x': 20, 'y': -3}}}})
        # A zone reaches the same way round: any side given sets every side.
        change_visor(modules, {'items': {'clock': {'zone': {'left': 12}}}})
        self.assertEqual(visor_settings(modules['visor'])['items']['clock']['zone'],
                         {'left': 12, 'right': 12, 'up': 12, 'down': 12})
        change_visor(modules, {'items': {'clock': {'zone': {'up': 0}}}})
        settings = visor_settings(modules['visor'])
        self.assertEqual(settings['items']['clock']['at'], {'x': -12.5, 'y': 4})
        self.assertEqual(settings['items']['clock']['zone'], {'left': 0, 'right': 0, 'up': 0, 'down': 0})
        # An uneven zone saved by an older Visor reads as its widest side, all round.
        modules['visor']['items']['clock']['zone'] = {'left': 0, 'right': 2, 'up': 0, 'down': 2}
        self.assertEqual(visor_settings(modules['visor'])['items']['clock']['zone'],
                         {'left': 2, 'right': 2, 'up': 2, 'down': 2})
        self.assertEqual(settings['items']['battery']['zone'], {'left': 6, 'right': 6, 'up': 6, 'down': 6})
        for bad in ({'clock': {'at': {'x': 61, 'y': 0}}}, {'clock': {'at': {'x': 0}}}, {'clock': {'at': {'x': 'a', 'y': 0}}},
                    {'clock': {'at': {'x': float('nan'), 'y': 0}}}, {'clock': {'zone': {'left': 31}}},
                    {'clock': {'zone': {'left': 1.5}}}, {'clock': {'zone': {'middle': 1}}}, {'clock': {'zone': 5}}):
            with self.assertRaises(ValueError, msg=bad):
                change_visor(json.loads(json.dumps(modules)), {'items': bad})

    def test_invalid_changes_change_nothing(self):
        modules = {'visor': {'enabled': True}}
        for bad in ({'distance': 3}, {'distance': '1'}, {'idle_seconds': -1},
                    {'items': {'dock': {'on': True}}}, {'items': {'clock': {'place': 'middle'}}},
                    {'items': {'bar': {'place': 'left'}}}, {'items': {'panel': {'place': 'top'}}},
                    {'items': {'panel': {'place': 'bottom-right'}}},
                    {'items': {'clock': {'opacity': 5}}}, {'items': {'clock': {'show': 'never'}}},
                    {'chord': {'buttons': []}}, {'chord': {'buttons': ['left.grip', 'left.grip']}},
                    {'chord': {'buttons': ['left.system']}}, {'chord': {'buttons': ['left.a']}},
                    {'chord': {'buttons': ['left.grip', 'right.grip', 'left.trigger', 'right.trigger', 'right.a']}},
                    {'chord': {'hold_ms': 5100}}, {'chord': {'hold_ms': 150}}, {'chord': {'hold_ms': 1.5}},
                    {'edges': {'side': 9}}, {'edges': {'side': 61}}, {'edges': {'top': 4}}, {'edges': {'bottom': 51}},
                    {'edges': {'top': 20.5}}, {'edges': {'left': 30}}, {'edges': {}}, {'edges': 30},
                    {'look': {'dwell_ms': 2100}}, {'look': {'linger_ms': 150}}, {'look': {'linger_ms': -100}},
                    {'look': {'glance': 1}}, {'items': {'clock': {'show': 'gaze'}}},
                    {'enabled': 'yes'}, {'unknown': 1}, {}, None):
            with self.assertRaises(ValueError, msg=bad):
                change_visor(json.loads(json.dumps(modules)), bad)
        self.assertEqual(modules, {'visor': {'enabled': True}})
        self.assertIn('left.thumbstick', BUTTON_IDS)
        self.assertNotIn('left.system', BUTTON_IDS, "Steam's own button is left alone")

    def test_config_validation(self):
        config = default()
        validate(config)
        config['modules']['visor'] = {'enabled': True, 'chord': {'hold_ms': 0}}
        validate(config)
        config['modules']['visor'] = {'chord': {'buttons': ['nope']}}
        with self.assertRaises(ValueError):
            validate(config)


class ChordTest(unittest.TestCase):
    CHORD = ('left.grip', 'right.grip', 'left.thumbstick', 'right.thumbstick')

    def test_held_for_the_hold_time(self):
        chord = ChordDetector(self.CHORD, 2000)
        all_down = set(self.CHORD)
        self.assertFalse(chord.update(all_down, 10.0))
        self.assertFalse(chord.update(all_down, 11.0))
        self.assertAlmostEqual(chord.progress, 0.5)
        self.assertFalse(chord.update(all_down - {'left.grip'}, 11.5), 'a button let go starts again')
        self.assertEqual(chord.progress, 0)
        self.assertFalse(chord.update(all_down | {'right.a'}, 12.0), 'other buttons may be down too')
        self.assertFalse(chord.update(all_down, 13.9))
        self.assertTrue(chord.update(all_down, 14.0))
        self.assertFalse(chord.update(all_down, 20.0), 'once per hold')
        self.assertFalse(chord.update(set(), 20.1))
        self.assertFalse(chord.update(all_down, 20.2))
        self.assertTrue(chord.update(all_down, 22.2), 'again after letting go')

    def test_instant(self):
        chord = ChordDetector(['right.a'], 0)
        self.assertFalse(chord.update({'right.b'}, 1.0))
        self.assertTrue(chord.update({'right.a'}, 1.0), 'no hold time: fires on the press')
        self.assertFalse(chord.update({'right.a'}, 1.5))

    def test_reconfigured_starts_again(self):
        chord = ChordDetector(['right.a'], 1000)
        chord.update({'right.a'}, 0.0)
        chord.configure(['right.a'], 1000)
        self.assertTrue(chord.update({'right.a'}, 1.0), 'the same settings keep the hold')
        chord.configure(['right.b'], 1000)
        self.assertFalse(chord.update({'right.b'}, 1.0))
        self.assertEqual(chord.since, 1.0)


class FeedButtonsTest(unittest.TestCase):
    def test_every_click_is_recorded(self):
        feed = MonitorGripInput(clock=lambda: 5.0)
        feed.ingest({'type': 'update_component_states', 'device': '/user/hand/left',
                     'components': {'/input/grip/click': True, '/input/thumbstick/click': True,
                                    '/input/trigger/value': 0.2, '/input/view/click': False}})
        feed.ingest({'type': 'update_component_states', 'device': '/user/hand/right',
                     'components': {'/input/grip/click': True, '/input/thumbstick/click': True, '/input/a/click': True}})
        self.assertEqual(pressed_buttons(feed.hands), {'left.grip', 'left.thumbstick', 'right.grip',
                                                       'right.thumbstick', 'right.a'})
        feed.ingest({'type': 'update_component_states', 'device': '/user/hand/right',
                     'components': {'/input/a/click': False}})
        self.assertNotIn('right.a', pressed_buttons(feed.hands), 'a release is recorded')
        self.assertIn('right.grip', pressed_buttons(feed.hands), 'buttons not in an update stay as they were')
        feed.ingest({'type': 'update_component_states', 'device': '/user/hand/left',
                     'components': {'/input/system/click': True, '/input/x/click': True}})
        self.assertEqual(pressed_buttons(feed.hands) & {'left.system', 'left.x'}, set(), 'not chord buttons')

    def test_owners_share_the_feed(self):
        feed = MonitorGripInput()
        feed.want('monitors', True)
        feed.want('visor', True)
        feed.want('monitors', False)
        self.assertTrue(feed.enabled, 'the Visor still wants it')
        feed.want('visor', False)
        self.assertFalse(feed.enabled)


class RestingTest(unittest.IsolatedAsyncioTestCase):
    async def test_pause_is_longer_while_resting_and_ends_when_put_on(self):
        with tempfile.TemporaryDirectory() as directory:
            app = FrameWork(Store(Path(directory) / 'layout.json'))
            loop = asyncio.get_running_loop()
            started = loop.time()
            await app.pause(0.05, 5)
            self.assertLess(loop.time() - started, 1, 'in use: the short wait')
            app.overlay.set_resting(True)
            self.assertTrue(app.resting())
            waiting = asyncio.create_task(app.pause(0.05, 5))
            await asyncio.sleep(0.2)
            self.assertFalse(waiting.done(), 'resting: the long wait')
            app.overlay.set_resting(False)
            await asyncio.wait_for(waiting, 1)
            self.assertFalse(app.resting())


class VisorServiceTest(unittest.IsolatedAsyncioTestCase):
    async def test_bind_reads_overlapping_buttons_and_ignores_the_press_used_to_start(self):
        grip = MonitorGripInput()
        grip.connected = True

        def feed(hand, button, down):
            grip.ingest({'type': 'update_component_states', 'device': '/user/hand/' + hand,
                         'components': {'/input/' + button + '/click': down}})
        feed('right', 'trigger', True)
        task = asyncio.create_task(grip.capture_chord())
        await asyncio.sleep(0)
        feed('right', 'trigger', False)
        feed('left', 'grip', True)
        feed('right', 'a', True)
        feed('left', 'grip', False)
        self.assertFalse(task.done())
        feed('right', 'a', False)
        self.assertEqual(await task, ['left.grip', 'right.a'])
        self.assertIsNone(grip.chord_listener)

    async def test_rpc_and_chord(self):
        with tempfile.TemporaryDirectory() as directory:
            app = FrameWork(Store(Path(directory) / 'layout.json'))

            async def send(which, expr, require_truthy=False):
                return True
            app.send_js = send
            rpc = lambda action, **arg: app.rpc('main', {'action': action, 'arg': arg})
            self.assertFalse(app.state()['visor']['enabled'])
            state = await rpc('set_visor', changes={'enabled': True, 'chord': {'hold_ms': 0, 'buttons': ['right.a']}})
            self.assertEqual(state['config']['modules']['visor'],
                             {'enabled': True, 'chord': {'hold_ms': 0, 'buttons': ['right.a']}})
            self.assertEqual(state['visor']['buttons']['left'][0], 'grip')
            self.assertFalse(state['visor']['armed'])
            self.assertEqual(state['visor']['gaze'], 'off', 'no eye tracking until a module shows on a look')
            with self.assertRaises(ValueError):
                await rpc('set_visor', changes={'chord': {'hold_ms': 9000}})
            self.assertEqual(app.store.state['modules']['visor']['chord']['hold_ms'], 0, 'unchanged')

            # The chord, read from the controller feed, reaches the native overlay.
            grip = MonitorGripInput()
            grip.connected = True
            app.monitor_grip = grip
            sent = []

            async def capture(message):
                sent.append(message)
                return True
            app.overlay.send = capture

            async def status(fresh=False):
                return {'battery': {'percent': 64, 'charging': True}, 'clock': {'hour24': True}}
            app.strip_status = status
            task = asyncio.create_task(app.watch_visor())
            await asyncio.sleep(0.1)
            self.assertIn('visor', grip.owners, 'the Visor keeps the feed on')
            self.assertIn({'type': 'visor_status', 'battery': 64, 'charging': True, 'hour24': True}, sent)
            grip.ingest({'type': 'update_component_states', 'device': '/user/hand/right',
                         'components': {'/input/a/click': True}})
            await asyncio.sleep(0.1)
            self.assertEqual([m for m in sent if m['type'] == 'visor_chord'], [{'type': 'visor_chord'}])
            # Held still, with no updates (SteamVR sends only changes) and the feed resubscribing
            # part way through, a hold completes.
            grip.ingest({'type': 'update_component_states', 'device': '/user/hand/right',
                         'components': {'/input/a/click': False}})
            await rpc('set_visor', changes={'chord': {'hold_ms': 1000, 'buttons': ['right.a']}})
            await asyncio.sleep(0.1)
            sent.clear()
            grip.ingest({'type': 'update_component_states', 'device': '/user/hand/right',
                         'components': {'/input/a/click': True}})
            await asyncio.sleep(0.6)
            grip.connected = False
            grip.hands.clear()
            await asyncio.sleep(0.2)
            grip.connected = True
            await asyncio.sleep(0.1)
            grip.ingest({'type': 'update_component_states', 'device': '/user/hand/right',
                         'components': {'/input/a/click': True}})
            await asyncio.sleep(0.4)
            self.assertEqual([m for m in sent if m['type'] == 'visor_chord'], [{'type': 'visor_chord'}])
            # The headset resting (taken off): the feed is let go; put on again, it is back at once.
            app.overlay.set_resting(True)
            await asyncio.sleep(0.1)
            self.assertNotIn('visor', grip.owners, 'resting: no controllers to read')
            app.overlay.set_resting(False)
            await asyncio.sleep(0.1)
            self.assertIn('visor', grip.owners, 'in use again: straight back')
            await rpc('set_visor', changes={'enabled': False})
            await asyncio.sleep(0.1)
            self.assertNotIn('visor', grip.owners, 'off: the feed is let go')
            app.stop.set()
            await asyncio.wait_for(task, 3)

            # Unlocking is asked of the headset (not saved); it needs the Visor on.
            with self.assertRaises(ValueError):
                await rpc('visor_unlock', on=True)
            await rpc('set_visor', changes={'enabled': True})
            state = await rpc('visor_unlock', on=True)
            self.assertIn({'type': 'visor_unlock', 'on': True}, sent)
            self.assertTrue(state['visor']['unlocked'])
            self.assertNotIn('unlocked', app.store.state['modules']['visor'])
            with self.assertRaises(ValueError):
                await rpc('visor_unlock', on='yes')
            self.assertIsNone(state['visor']['bar_size'])

            # The eye tracking calibration: asked of the headset, its progress and result reported.
            self.assertIsNone(state['visor']['calibration'])
            state = await rpc('visor_calibrate', on=True)
            self.assertIn({'type': 'visor_calibrate', 'on': True, 'quick': False}, sent)
            self.assertEqual(state['visor']['calibration'], {'state': 'running', 'step': 0, 'of': 25})
            # Past the 20th of 25 targets, the progress still shows.
            report = {'type': 'visor', 'calibration': {'state': 'done', 'step': 25, 'of': 25, 'points': 23,
                                                         'before': 6.42, 'after': 1.07, 'curved': True, 'junk': 'x'}}
            app.overlay.visor_calibration = calibration_report(report['calibration'])
            self.assertEqual(app.state()['visor']['calibration'],
                             {'state': 'done', 'step': 25, 'of': 25, 'points': 23, 'before': 6.4, 'after': 1.1,
                              'curved': True})
            # The quick check: five targets.
            state = await rpc('visor_calibrate', on=True, quick=True)
            self.assertIn({'type': 'visor_calibrate', 'on': True, 'quick': True}, sent)
            self.assertEqual(state['visor']['calibration'], {'state': 'running', 'step': 0, 'of': 5, 'check': True})
            self.assertEqual(calibration_report({'state': 'done', 'step': 5, 'of': 5, 'check': True})['check'], True)
            with self.assertRaises(ValueError):
                await rpc('visor_calibrate', on=True, quick='yes')
            self.assertNotIn('curved', calibration_report({'state': 'done', 'curved': 'yes'}))
            self.assertIsNone(calibration_report({'state': 'exploded'}))
            with self.assertRaises(ValueError):
                await rpc('visor_calibrate', on=1)
            await rpc('set_visor', changes={'enabled': False})
            with self.assertRaises(ValueError):
                await rpc('visor_calibrate', on=True)


if __name__ == '__main__':
    unittest.main()
