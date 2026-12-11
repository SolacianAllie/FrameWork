"""Cooling curve safety and root controller handoff inputs."""
import importlib.util
import os
import sys
import tempfile
import unittest
from pathlib import Path

from framework.config import Store
from framework.cooling import DEFAULT_CUSTOM, MAX_PWM, PROFILES, target_pwm, upgrade_legacy_curve, validate_curve
from framework.server import FrameWork

TOOLS = Path(__file__).resolve().parents[1] / 'tools'
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'framework'))
spec = importlib.util.spec_from_file_location('cooling_controller', TOOLS / 'cooling_controller.py')
controller = importlib.util.module_from_spec(spec)
spec.loader.exec_module(controller)


class CurveTests(unittest.TestCase):
    def test_curve_interpolation_charging_and_emergency_floor(self):
        points = [[40, 30], [55, 40], [70, 58], [80, 78], [90, 98]]
        self.assertEqual(target_pwm(points, 62.5), 49)
        self.assertEqual(target_pwm(points, 40, charging=True), 40)
        self.assertEqual(target_pwm(points, 79.9), 78)
        self.assertEqual(target_pwm(points, 95), 98)
        self.assertEqual(MAX_PWM, 98)
        for temperature in (20, 40, 55, 75, 95):
            self.assertEqual(target_pwm(PROFILES['full'], temperature), 98)

    def test_invalid_curve_rejects_low_hot_speed_and_reversal(self):
        for bad in (
            [[40, 30], [55, 40], [70, 58], [80, 77], [90, 98]],
            [[40, 30], [55, 40], [70, 39], [80, 78], [90, 98]],
            [[40, 30], [55, 40], [70, 58], [80, 78], [90, 97]],
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                validate_curve(bad)

    def test_root_reads_valid_private_configuration_and_rejects_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'layout.json'
            store = Store(path)
            store.mutate(lambda value: value['modules']['cooling'].update(
                profile='custom', custom_curve=DEFAULT_CUSTOM))
            self.assertEqual(controller.read_profile(path, os.getuid()), ('custom', DEFAULT_CUSTOM))
            path.chmod(0o644)
            with self.assertRaises(ValueError):
                controller.read_profile(path, os.getuid())
            path.chmod(0o600)
            link = Path(tmp) / 'link.json'
            link.symlink_to(path)
            with self.assertRaises(OSError):
                controller.read_profile(link, os.getuid())
            path.write_text('{"modules":{"dock_folders":{}}}', encoding='utf-8')
            self.assertEqual(controller.read_profile(path, os.getuid()), ('stock', None))

    def test_legacy_custom_curve_migrates_without_losing_folder_layout(self):
        legacy = [[40, 30], [55, 35], [70, 43], [80, 52], [90, 55]]
        upgraded = [[40, 30], [55, 35], [70, 58], [80, 78], [90, 98]]
        self.assertEqual(upgrade_legacy_curve(legacy), upgraded)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'layout.json'
            base = Store(path)
            base.state['modules']['cooling'].update(profile='custom', custom_curve=legacy)
            base.state['modules']['dock_folders']['folders'][0]['name'] = 'Kept Folder'
            base.write(base.state)
            loaded = Store(path)
            self.assertEqual(loaded.state['modules']['cooling']['custom_curve'], upgraded)
            self.assertEqual(loaded.state['modules']['dock_folders']['folders'][0]['name'], 'Kept Folder')
            self.assertEqual(controller.read_profile(path, os.getuid()), ('custom', upgraded))


class ProfileRpcTests(unittest.IsolatedAsyncioTestCase):
    async def test_conflict_blocks_custom_cooling_but_allows_stock(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = FrameWork(Store(Path(tmp) / 'layout.json'))

            async def no_publish():
                return None

            async def fan_conflict(fresh=False):
                return {'fan_safe': False, 'issues': [{'name': 'Other fan override'}]}
            app.publish = no_publish
            app.conflicts_status = fan_conflict
            with self.assertRaisesRegex(ValueError, 'fan-control conflict'):
                await app.rpc('main', {'action': 'set_cooling_profile', 'arg': {'profile': 'quiet'}})
            with self.assertRaisesRegex(ValueError, 'fan-control conflict'):
                await app.rpc('main', {'action': 'set_cooling_curve', 'arg': {'points': DEFAULT_CUSTOM}})
            await app.rpc('main', {'action': 'set_cooling_profile', 'arg': {'profile': 'stock'}})

    async def test_profile_and_curve_persist_and_disabling_restores_stock(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = FrameWork(Store(Path(tmp) / 'layout.json'))

            async def no_publish():
                return None

            async def safe_conflicts(fresh=False):
                return {'fan_safe': True, 'issues': []}
            app.publish = no_publish
            app.conflicts_status = safe_conflicts
            await app.rpc('main', {'action': 'set_cooling_profile', 'arg': {'profile': 'quiet'}})
            self.assertEqual(app.store.state['modules']['cooling']['profile'], 'quiet')
            await app.rpc('main', {'action': 'set_cooling_profile', 'arg': {'profile': 'full'}})
            self.assertEqual(app.store.state['modules']['cooling']['profile'], 'full')
            await app.rpc('main', {'action': 'set_cooling_curve', 'arg': {'points': DEFAULT_CUSTOM}})
            self.assertEqual(app.store.state['modules']['cooling']['profile'], 'custom')
            await app.rpc('main', {'action': 'set_module_enabled', 'arg': {'module_id': 'cooling', 'enabled': False}})
            self.assertEqual(app.store.state['modules']['cooling']['profile'], 'stock')
            with self.assertRaises(ValueError):
                await app.rpc('main', {'action': 'set_cooling_curve', 'arg': {'points': [[40, 30]]}})

    async def test_named_fan_profiles_are_saved_chosen_and_removed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'layout.json'
            app = FrameWork(Store(path))

            async def no_publish():
                return None

            async def safe_conflicts(fresh=False):
                return {'fan_safe': True, 'issues': []}
            app.publish = no_publish
            app.conflicts_status = safe_conflicts
            cooling = lambda: app.store.state['modules']['cooling']
            quiet = [[40, 30], [55, 32], [70, 50], [80, 80], [90, 98]]
            loud = [[40, 60], [55, 70], [70, 80], [80, 90], [90, 98]]
            await app.rpc('main', {'action': 'save_cooling_profile', 'arg': {'id': None, 'name': ' Night ', 'points': quiet}})
            night = cooling()['saved_profiles'][0]
            self.assertEqual((night['name'], night['curve']), ('Night', quiet))
            self.assertEqual((cooling()['profile'], cooling()['custom_curve'], cooling()['active_profile']),
                             ('custom', quiet, night['id']), 'saving a profile makes it the running curve')
            await app.rpc('main', {'action': 'save_cooling_profile', 'arg': {'id': None, 'name': 'Games', 'points': loud}})
            with self.assertRaisesRegex(ValueError, 'already has that name'):
                await app.rpc('main', {'action': 'save_cooling_profile', 'arg': {'id': None, 'name': 'night', 'points': loud}})
            with self.assertRaisesRegex(ValueError, 'name'):
                await app.rpc('main', {'action': 'save_cooling_profile', 'arg': {'id': None, 'name': '  ', 'points': loud}})
            await app.rpc('main', {'action': 'use_cooling_profile', 'arg': {'id': night['id']}})
            self.assertEqual(cooling()['custom_curve'], quiet)
            await app.rpc('main', {'action': 'save_cooling_profile', 'arg': {'id': night['id'], 'name': 'Night', 'points': loud}})
            self.assertEqual(cooling()['saved_profiles'][0]['curve'], loud, 'an existing profile is updated in place')
            self.assertEqual(len(cooling()['saved_profiles']), 2)
            await app.rpc('main', {'action': 'set_cooling_profile', 'arg': {'profile': 'quiet'}})
            self.assertEqual(cooling()['active_profile'], '', 'a built-in profile is not shown under a saved name')
            await app.rpc('main', {'action': 'use_cooling_profile', 'arg': {'id': night['id']}})
            # What the root controller reads stays a plain custom curve.
            self.assertEqual(controller.read_profile(path, os.getuid()), ('custom', loud))
            await app.rpc('main', {'action': 'delete_cooling_profile', 'arg': {'id': night['id']}})
            self.assertEqual((cooling()['profile'], cooling()['active_profile']), ('stock', ''),
                             'removing the running profile returns the fan to stock control')
            self.assertEqual([item['name'] for item in cooling()['saved_profiles']], ['Games'])
            with self.assertRaisesRegex(ValueError, 'no longer exists'):
                await app.rpc('main', {'action': 'use_cooling_profile', 'arg': {'id': night['id']}})
            self.assertEqual(Store(path).state['modules']['cooling']['saved_profiles'][0]['name'], 'Games')

    async def test_panel_sides_are_saved_and_validated(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = FrameWork(Store(Path(tmp) / 'layout.json'))

            async def no_publish():
                return None
            app.publish = no_publish
            state = await app.rpc('main', {'action': 'set_panel_sides', 'arg': {'dock_side': 'left'}})
            self.assertEqual(state['config']['modules']['dock_folders']['dock_side'], 'left')
            await app.rpc('main', {'action': 'set_panel_sides', 'arg': {'nav_side': 'left'}})
            dock = app.store.state['modules']['dock_folders']
            self.assertEqual((dock['dock_side'], dock['nav_side']), ('left', 'left'))
            await app.rpc('main', {'action': 'set_panel_gaps', 'arg': {'dock_gap': 1.26, 'bar_gap': 0}})
            self.assertEqual((dock['dock_side'], app.store.state['modules']['dock_folders']['dock_gap'],
                              app.store.state['modules']['dock_folders']['bar_gap']), ('left', 1.3, 0.0))
            for bad in ({}, {'dock_gap': 16}, {'bar_gap': -1}, {'dock_gap': '3'}, {'dock_gap': True}):
                with self.assertRaisesRegex(ValueError, '0 to 15 cm'):
                    await app.rpc('main', {'action': 'set_panel_gaps', 'arg': bad})
            for bad in ({}, {'dock_side': 'top'}, {'nav_side': 1}):
                with self.assertRaisesRegex(ValueError, 'left or right'):
                    await app.rpc('main', {'action': 'set_panel_sides', 'arg': bad})

    async def test_ignored_app_persists_and_can_be_restored(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'layout.json'
            app = FrameWork(Store(path))

            async def no_publish():
                return None
            app.publish = no_publish
            app.candidates = [{'key': 'stream:desktop', 'label': 'Computer Desktop', 'icon': ''}]
            await app.rpc('main', {'action': 'ignore_app', 'arg': {'key': 'stream:desktop'}})
            self.assertEqual(Store(path).state['modules']['dock_folders']['ignored_apps'],
                             [{'key': 'stream:desktop', 'label': 'Computer Desktop'}])
            with self.assertRaisesRegex(ValueError, 'Restore this app'):
                await app.rpc('main', {'action': 'add_member', 'arg': {
                    'folder_id': '@panel', 'key': 'stream:desktop'}})
            await app.rpc('main', {'action': 'restore_app', 'arg': {'key': 'stream:desktop'}})
            await app.rpc('main', {'action': 'add_member', 'arg': {
                'folder_id': '@panel', 'key': 'stream:desktop'}})
            self.assertEqual(Store(path).state['modules']['dock_folders']['root_members'][0]['key'],
                             'stream:desktop')


class PerformanceControllerTests(unittest.TestCase):
    def setUp(self):
        self.applied = []
        self.fail = False
        fake = type('P', (), {})()
        fake.validate = lambda name: name if name in ('stock', 'responsive') else (_ for _ in ()).throw(ValueError('x'))

        def apply(name):
            if self.fail:
                raise OSError('Permission denied')
            self.applied.append(name)
        fake.apply = apply
        self.saved = controller.perf_profiles, dict(controller.PERFORMANCE)
        controller.perf_profiles = fake
        controller.PERFORMANCE.update(profile=None, detail='')

    def tearDown(self):
        controller.perf_profiles = self.saved[0]
        controller.PERFORMANCE.clear()
        controller.PERFORMANCE.update(self.saved[1])

    def test_applies_once_per_change_and_retries_after_a_failure(self):
        controller.set_performance('stock')
        controller.set_performance('stock')
        controller.set_performance('responsive')
        self.assertEqual(self.applied, ['stock', 'responsive'])
        self.fail = True
        controller.set_performance('stock')
        self.assertIn('not applied', controller.PERFORMANCE['detail'])
        self.assertEqual(controller.PERFORMANCE['profile'], 'responsive')
        self.fail = False
        controller.set_performance('stock')
        self.assertEqual((controller.PERFORMANCE['profile'], controller.PERFORMANCE['detail']), ('stock', ''))

    def test_reads_the_choice_from_cooling_settings(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / 'layout.json'
            store = Store(path)
            store.mutate(lambda c: c['modules']['cooling'].update(performance='responsive'))
            os.chmod(path, 0o600)
            self.assertEqual(controller.read_performance(path, os.getuid()), 'responsive')
            store.mutate(lambda c: c['modules']['cooling'].update(enabled=False))
            self.assertEqual(controller.read_performance(path, os.getuid()), 'stock')


class PerformanceRpcTests(unittest.IsolatedAsyncioTestCase):
    async def test_profile_is_validated_and_saved(self):
        with tempfile.TemporaryDirectory() as root:
            app = FrameWork(Store(Path(root) / 'layout.json'))

            async def send_js(*_args, **_kwargs):
                return None
            app.send_js = send_js
            with self.assertRaises(ValueError):
                await app.rpc('main', {'action': 'set_performance_profile', 'arg': {'profile': 'overclock'}})
            await app.rpc('main', {'action': 'set_performance_profile', 'arg': {'profile': 'battery_saver'}})
            self.assertEqual(app.store.state['modules']['cooling']['performance'], 'battery_saver')
            await app.rpc('main', {'action': 'set_module_enabled', 'arg': {'module_id': 'cooling', 'enabled': False}})
            self.assertEqual(app.store.state['modules']['cooling']['performance'], 'stock')


class ControllerInstallTests(unittest.TestCase):
    """The Cooling controller installs with FrameWork and goes with it (user request, v1.1.3-beta.4)."""
    ROOT = Path(__file__).resolve().parents[1]

    def test_the_installed_controller_is_current_only_with_this_releases_code(self):
        from framework.cooling import CONTROLLER_FILES, controller_current
        with tempfile.TemporaryDirectory() as folder:
            installed = Path(folder)
            self.assertFalse(controller_current(self.ROOT, installed))
            for source, copy in CONTROLLER_FILES:
                (installed / copy).write_bytes((self.ROOT / source).read_bytes())
            self.assertTrue(controller_current(self.ROOT, installed))
            (installed / 'cooling.py').write_text('# an older release\n')
            self.assertFalse(controller_current(self.ROOT, installed))

    def test_install_checks_the_same_files_and_never_lets_cooling_undo_the_install(self):
        from framework.cooling import CONTROLLER_FILES
        script = (self.ROOT / 'install.sh').read_text()
        for source, copy in CONTROLLER_FILES:
            self.assertIn(f'{source}:{copy}', script)
        committed = script.index('COMMITTED=true\n# FrameWork itself is installed')
        self.assertGreater(script.index('cooling_install()'), committed)
        self.assertIn("sudo -S -p ''", script)
        self.assertIn("SUDO_PASSWORD=''\nif [[ \"$CLEAN_INSTALL\"", script, 'forgotten once used')
        root = (self.ROOT / 'tools/install-cooling-root.sh').read_text()
        self.assertNotIn('save a setting first', root, 'a fresh install has no saved settings yet')
        self.assertIn('--uninstall', root)

    def test_uninstall_puts_stock_fan_control_back_before_removing_anything(self):
        script = (self.ROOT / 'uninstall.sh').read_text()
        restore = script.index('systemctl restart deckard-fan-control.service')
        self.assertLess(restore, script.index('systemctl --user disable --now framework.service'))
        self.assertLess(restore, script.index('rm -rf -- "$ROOT"'))
        self.assertLess(script.index("rm -f -- '$COOLING_DROPIN'"), restore)
        self.assertGreater(script.index("rm -rf -- '$COOLING_CODE'"), restore)
