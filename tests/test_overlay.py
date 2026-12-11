"""Native panel state bridge tests; OpenVR rendering is checked on hardware."""
import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from framework.config import Store
from framework.overlay import OverlayWorker, steamvr_running
from framework.server import FrameWork


class NativeOverlayTests(unittest.IsolatedAsyncioTestCase):
    async def test_helper_is_started_ahead_of_the_first_press_and_only_with_steamvr(self):
        class App:
            sessions = {}
        worker = OverlayWorker(App())
        worker.start = AsyncMock(return_value=True)
        worker.native_available = lambda: True
        stop = asyncio.Event()
        with patch('framework.overlay.steamvr_running', return_value=False), \
                patch('framework.overlay.WARM_CHECK_SECONDS', 0.01):
            task = asyncio.create_task(worker.keep_warm(stop))
            await asyncio.sleep(0.03)
            worker.start.assert_not_awaited()
        with patch('framework.overlay.steamvr_running', return_value=True), \
                patch('framework.overlay.WARM_CHECK_SECONDS', 0.01):
            await asyncio.sleep(0.05)
            worker.start.assert_awaited()
            stop.set()
            await task

    async def test_native_state_copies_same_origin_thumbnail_without_mutating_main_state(self):
        class Bar:
            async def evaluate(self, expression):
                self_expression = expression
                assert 'local.utility.panel' in self_expression
                return json.dumps({'overlay:local.utility.panel':
                                   'data:image/png;base64,' + 'a' * 120})

        class App:
            sessions = {'bar': Bar()}

        state = {'candidates': [{'key': 'overlay:local.utility.panel',
                                 'label': 'Utility', 'icon': '/overlays/thumbnail?key=local.utility.panel'}]}
        worker = OverlayWorker(App())
        native = await worker.native_state(state)
        self.assertTrue(native['candidates'][0]['icon'].startswith('data:image/png;base64,'))
        self.assertEqual(state['candidates'][0]['icon'],
                         '/overlays/thumbnail?key=local.utility.panel')

    async def test_native_state_bounds_total_icon_size_and_prunes_cache(self):
        class App:
            sessions = {}

        worker = OverlayWorker(App())
        big = 'data:image/png;base64,' + 'b' * 90_000
        keys = ['overlay:app%d' % i for i in range(32)]
        worker.icons = {key: big for key in keys}
        worker.icons['overlay:gone'] = big
        state = {'config': {'x': 1}, 'candidates': [{'key': key, 'label': key, 'icon': ''} for key in keys]}
        native = await worker.native_state(state)
        self.assertNotIn('overlay:gone', worker.icons)
        message = json.dumps({'type': 'state', 'state': native}).encode()
        self.assertLess(len(message), 2 * 1024 * 1024)
        icons = [c['icon'] for c in native['candidates']]
        self.assertTrue(icons[0].startswith('data:image/png'))
        self.assertEqual(icons[-1], '')

    async def test_program_icons_share_the_pipe_budget(self):
        class App:
            sessions = {}

        worker = OverlayWorker(App())
        icon = 'data:image/png;base64,' + 'c' * 60_000
        state = {'candidates': [], 'programs': [{'key': 'program:%d' % i, 'label': str(i), 'icon': icon}
                                                for i in range(64)]}
        native = await worker.native_state(state)
        self.assertLess(len(json.dumps({'type': 'state', 'state': native})), 2 * 1024 * 1024)
        self.assertTrue(native['programs'][0]['icon'])
        self.assertEqual(native['programs'][-1]['icon'], '')
        self.assertEqual(state['programs'][-1]['icon'], icon)

    async def test_panel_placement_is_validated_and_persisted(self):
        with tempfile.TemporaryDirectory() as tmp:
            class App:
                store = Store(Path(tmp) / 'layout.json')
                sessions = {}

            worker = OverlayWorker(App())
            self.assertIsNone(worker.load_placement())
            good = {'width': 0.5, 'right': -0.2, 'up': -0.1, 'ahead': 0.9}
            self.assertTrue(worker.save_placement(good))
            self.assertEqual(worker.load_placement(), good)
            self.assertEqual((Path(tmp) / 'native_panel.json').stat().st_mode & 0o777, 0o600)
            for bad in ({**good, 'width': 9}, {**good, 'ahead': float('nan')}, {**good, 'extra': 1},
                        {**good, 'up': True}, 'x'):
                self.assertFalse(worker.save_placement(bad))
            self.assertEqual(worker.load_placement(), good)
            attached = {**good, 'height': 0.9, 'zoom': 1.2, 'attached': True, 'ratio': 0.6}
            self.assertTrue(worker.save_placement(attached))
            self.assertEqual(worker.load_placement(), attached)
            for bad in ({**attached, 'height': 3}, {**attached, 'attached': 1}, {**attached, 'ratio': 0}):
                self.assertFalse(worker.save_placement(bad))
            # Each docked place keeps its own size.
            places = {**attached, 'places': {'steam': {'width': 0.4, 'height': 0.7}, 'monitor': {'width': 0.3, 'height': 0.5},
                                             'above': {'width': 0.9, 'height': 0.3}}}
            self.assertTrue(worker.save_placement(places))
            self.assertEqual(worker.load_placement(), places)
            for bad in ({**attached, 'places': {'wall': {'width': 0.4, 'height': 0.7}}},
                        {**attached, 'places': {'steam': {'width': 0.1, 'height': 0.7}}},
                        {**attached, 'places': {'steam': {'width': 0.4}}}, {**attached, 'places': []}):
                self.assertFalse(worker.save_placement(bad))
            (Path(tmp) / 'native_panel.json').write_text('{broken')
            self.assertIsNone(worker.load_placement())

    async def test_bracer_tests_reach_the_helper_and_its_state_comes_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            class App:
                store = Store(Path(tmp) / 'layout.json')
                sessions = {}

            worker = OverlayWorker(App())
            # SteamVR closed: nothing to test on.
            with self.assertRaisesRegex(ValueError, 'while SteamVR runs'):
                await worker.panel_action({'action': 'wristTest', 'page': 'cooling'})
            for bad in ({'page': 'nowhere'}, {'page': 'cooling', 'buzz': 'yes'}, {}, {'open': 1}):
                with self.assertRaisesRegex(ValueError, 'Choose a module'):
                    await worker.panel_action({'action': 'wristTest', **bad})
            sent = []

            async def send(message):
                sent.append(message)
                worker.placement_waiters[-1].set_result(True)
                return True
            worker.process = type('Process', (), {'returncode': None})()
            worker.ready = asyncio.get_running_loop().create_future()
            worker.ready.set_result(True)
            worker.send = send
            await worker.panel_action({'action': 'wristTest', 'buzz': True})
            await worker.panel_action({'action': 'wristTest', 'page': 'cooling'})
            await worker.panel_action({'action': 'wristTest', 'open': False})
            self.assertEqual([m['panel'] for m in sent], [{'action': 'wristTest', 'buzz': True},
                                                         {'action': 'wristTest', 'buzz': False, 'page': 'cooling'},
                                                         {'action': 'wristTest', 'buzz': False, 'open': False}])
            self.assertIsNone(worker.panel_summary({})['bracer'])
            worker.bracer = {'on': True, 'tracked': True, 'shown': True, 'open': True, 'module': 'cooling'}
            self.assertEqual(worker.panel_summary({})['bracer']['module'], 'cooling')
            worker.process = None
            self.assertIsNone(worker.panel_summary({})['bracer'], 'no helper, no live state')

    async def test_press_during_native_start_does_not_open_dashboard_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = FrameWork(Store(Path(tmp) / 'layout.json'))
            fallback = []

            class Main:
                async def evaluate(self, expression):
                    fallback.append(expression)
                    return True

            app.sessions['main'] = Main()
            started = asyncio.Event()
            release = asyncio.Event()

            async def slow_start():
                async with app.overlay.lock:
                    started.set()
                    await release.wait()
                return False

            app.overlay.start = slow_start
            first = asyncio.create_task(app.rpc('bar', {'action': 'toggle_menu', 'arg': {}}))
            await started.wait()
            second = await app.rpc('bar', {'action': 'toggle_menu', 'arg': {}})
            self.assertEqual(second, {'ok': True, 'open': False})
            self.assertFalse(any('toggleMenu' in e for e in fallback))
            release.set()
            await first  # Native unavailable: only now may the dashboard panel be used.
            self.assertTrue(any('toggleMenu' in e for e in fallback))

    async def test_bar_toggle_prefers_native_panel_when_available(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = FrameWork(Store(Path(tmp) / 'layout.json'))

            async def toggle(*, dashboard=False):
                self.assertTrue(dashboard)
                return True

            app.overlay.toggle = toggle
            result = await app.rpc('bar', {'action': 'toggle_menu', 'arg': {}})
            self.assertEqual(result, {'ok': True, 'open': True})

    async def test_dashboard_summon_message_preserves_ordinary_scene_toggles(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = FrameWork(Store(Path(tmp) / 'layout.json'))
            worker = app.overlay
            sent = []

            async def send(message):
                sent.append(message)
                worker.toggle_reply.set_result(True)
                return True

            with patch.object(worker, 'start', new=AsyncMock(return_value=True)), \
                    patch.object(worker, 'send', side_effect=send):
                self.assertTrue(await worker.toggle(dashboard=True))
                self.assertTrue(await worker.toggle())
            self.assertEqual(sent, [{'type': 'toggle', 'dashboard': True}, {'type': 'toggle'}])


if __name__ == '__main__':
    unittest.main()


class PlacementTests(unittest.TestCase):
    def test_control_bar_dock_places_include_across_the_window(self):
        from framework.overlay import valid_placement
        base = {'width': 0.5, 'right': 0, 'up': 0, 'ahead': 1}
        strip = {'detached': True, 'right': 0, 'up': 0.2, 'ahead': 1}
        for dock in (-1, 0, 1, 2, 3):
            self.assertEqual(valid_placement({**base, 'strip': {**strip, 'dock': dock}})['strip']['dock'], dock)
        for dock in (4, -2, '3', True):
            self.assertIsNone(valid_placement({**base, 'strip': {**strip, 'dock': dock}}))

    def test_control_bar_keeps_its_own_width_and_where_it_was(self):
        from framework.overlay import valid_placement
        base = {'width': 0.5, 'right': 0, 'up': 0, 'ahead': 1}
        strip = {'detached': False, 'right': 0, 'up': 0.2, 'ahead': 1, 'dock': -1}
        saved = valid_placement({**base, 'strip': {**strip, 'width': 0.8, 'lastDock': 2, 'placed': True}})['strip']
        self.assertEqual((saved['width'], saved['lastDock'], saved['placed']), (0.8, 2, True))
        self.assertNotIn('width', valid_placement({**base, 'strip': {**strip, 'width': 0}})['strip'], '0: the panel width')
        for bad in ({'width': 0.1}, {'width': 3}, {'width': float('nan')}, {'lastDock': 5}, {'placed': 1}, {'extra': 1}):
            self.assertIsNone(valid_placement({**base, 'strip': {**strip, **bad}}), bad)
        # Dragged out to a docked window's end, the bar keeps the window's whole width.
        self.assertEqual(valid_placement({**base, 'strip': {**strip, 'width': 8.0}})['strip']['width'], 8.0)

    def test_wrist_button_settings(self):
        from framework.overlay import valid_placement
        base = {'width': 0.5, 'right': 0, 'up': 0, 'ahead': 1}
        wrist = {'on': True, 'hand': 'left', 'size': 0.045, 'angle': 45, 'along': 0.1, 'lift': 0.03}
        self.assertEqual(valid_placement({**base, 'wrist': wrist})['wrist'], {**wrist, 'angle': 45.0})
        self.assertEqual(valid_placement({**base, 'wrist': {}})['wrist'], {})
        menu = {'rail': ['cooling', 'manage'], 'railTurn': -90, 'panelWidth': 0.3, 'panelZoom': 1.2, 'anim': 0,
                'panelInput': 'laser'}
        self.assertEqual(valid_placement({**base, 'wrist': menu})['wrist'],
                         {**menu, 'railTurn': -90.0, 'anim': 0.0})
        # A placement saved with the retired Settings window keeps the rest.
        self.assertEqual(valid_placement({**base, 'wrist': {'floatWidth': 0.5, 'size': 0.04}})['wrist'], {'size': 0.04})
        # How the wrist and arm buttons are pressed, and whether things can be picked up and moved.
        self.assertEqual(valid_placement({**base, 'wrist': {'buttonInput': 'both', 'locked': False}})['wrist'],
                         {'buttonInput': 'both', 'locked': False})
        # Retracting by itself: out of view, or after a time with nothing open.
        self.assertEqual(valid_placement({**base, 'wrist': {'retractAway': True, 'retractAfter': 30}})['wrist'],
                         {'retractAway': True, 'retractAfter': 30.0})
        for bad in ({'retractAway': 1}, {'retractAfter': -1}, {'retractAfter': 601}, {'retractAfter': 'never'}):
            self.assertIsNone(valid_placement({**base, 'wrist': bad}), bad)
        # Each side's Default Location.
        homes = {'homes': {'inner': {'side': -0.04, 'roll': 60}, 'watch': {'spin': -30}}}
        self.assertEqual(valid_placement({**base, 'wrist': homes})['wrist'],
                         {'homes': {'inner': {'side': -0.04, 'roll': 60.0}, 'watch': {'spin': -30.0}}})
        # The side of the wrist, and the other side's own placement kept for switching back.
        sides = {'place': 'watch', 'otherSide': {'side': -0.035, 'roll': 65, 'panelY': 0.02}}
        self.assertEqual(valid_placement({**base, 'wrist': sides})['wrist'],
                         {'place': 'watch', 'otherSide': {'side': -0.035, 'roll': 65.0, 'panelY': 0.02}})
        turned = {'side': -0.02, 'tilt': -30, 'roll': 170, 'spin': -180, 'touch': 0.03}
        self.assertEqual(valid_placement({**base, 'wrist': turned})['wrist'],
                         {'side': -0.02, 'tilt': -30.0, 'roll': 170.0, 'spin': -180.0, 'touch': 0.03})
        for bad in ({'hand': 'middle'}, {'on': 1}, {'size': 0.5}, {'angle': 90}, {'along': float('inf')}, {'extra': 1},
                    {'side': 0.4}, {'tilt': 95}, {'spin': 181}, {'touch': 0.001}, {'touch': 0.1},
                    {'rail': ['home', 'home']}, {'rail': ['games']}, {'rail': 'home'},
                    {'panelWidth': 0.9}, {'anim': -1}, {'panelInput': 'gaze'}, {'place': 'ankle'},
                    {'otherSide': {'size': 0.04}}, {'otherSide': {'roll': 200}}, {'otherSide': []},
                    {'buttonInput': 'gaze'}, {'locked': 'no'}, {'homes': {'ankle': {}}}, {'homes': {'inner': {'size': 1}}},
                    {'homes': []}):
            self.assertIsNone(valid_placement({**base, 'wrist': {**wrist, **bad}}), bad)


class SteamVRRunningTests(unittest.TestCase):
    def test_remembers_the_compositor_and_notices_it_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = Path(tmp)
            for pid, name in (('100', 'bash'), ('200', 'vrcompositor'), ('self', 'python3')):
                (proc / pid).mkdir()
                (proc / pid / 'comm').write_text(name + '\n')
            self.assertTrue(steamvr_running(proc))
            # Found again from its PID alone: the other processes are not read.
            with patch.object(Path, 'iterdir', side_effect=AssertionError('scanned every process')):
                self.assertTrue(steamvr_running(proc))
            (proc / '200' / 'comm').write_text('bash\n')  # ended; its PID reused
            self.assertFalse(steamvr_running(proc))
            (proc / '300').mkdir()
            (proc / '300' / 'comm').write_text('vrcompositor\n')
            self.assertTrue(steamvr_running(proc))

