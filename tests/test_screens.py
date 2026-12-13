"""M1 configuration/registration and native lifetime without a live OpenVR client."""

import contextlib
import io
import json
import os
from pathlib import Path
import re
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pc'))
import screensctl as screens


class ConfigTests(unittest.TestCase):
    def test_windows_autostart_is_saved_after_steamvr_exits(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app, config, state = root / 'app', root / 'Steam/config', root / 'state'
            binary = app / 'native/framework_screens.exe'
            binary.parent.mkdir(parents=True)
            binary.touch()
            with (
                patch.object(screens.hostos, 'WINDOWS', True),
                patch.object(screens, 'steam_config', return_value=config),
                patch.object(screens, 'state_dir', return_value=state),
                patch.object(screens, 'steamvr_running', return_value=True) as running,
            ):
                queued = screens.monitor_startup(app, True)
                self.assertTrue(queued['pending'])
                self.assertTrue(queued['enabled'])
                self.assertFalse((config / 'appconfig.json').exists())
                running.return_value = False
                self.assertTrue(screens.monitor_startup(app)['enabled'])
                self.assertTrue(screens.autostart_enabled(app, config))
                self.assertFalse((state / 'screens_startup.json').exists())
                manifest = screens.read_object(app / 'framework_screens.vrmanifest')
                self.assertEqual(manifest['applications'][0]['binary_path_windows'], str(binary))
                running.return_value = True
                self.assertTrue(screens.monitor_startup(app, False)['pending'])
                self.assertTrue(screens.autostart_enabled(app, config))
                running.return_value = False
                self.assertFalse(screens.monitor_startup(app)['enabled'])
                self.assertFalse(screens.autostart_enabled(app, config))

    def test_startup_follows_the_monitors_switch(self):
        # Monitors on with no start with SteamVR (switched on before the two went together, as on
        # 2026-12-04's Windows test): the companion puts SteamVR's startup right once it is closed.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app, config, state = root / 'app', root / 'Steam/config', root / 'state'
            binary = app / 'native/framework_screens.exe'
            with (
                patch.object(screens.hostos, 'WINDOWS', True),
                patch.object(screens, 'steam_config', return_value=config),
                patch.object(screens, 'state_dir', return_value=state),
                patch.object(screens, 'steamvr_running', return_value=True) as running,
            ):
                screens.atomic_json(state / 'screens.json', {**screens.DEFAULTS, 'enabled': True})
                self.assertIsNone(screens.follow_service(app), 'no helper: nothing to start')
                binary.parent.mkdir(parents=True)
                binary.touch()
                self.assertTrue(screens.follow_service(app)['pending'], 'SteamVR is open: queued')
                self.assertFalse((config / 'appconfig.json').exists())
                running.return_value = False
                self.assertTrue(screens.follow_service(app)['enabled'])
                self.assertTrue(screens.autostart_enabled(app, config))
                running.reset_mock()
                self.assertTrue(screens.follow_service(app)['enabled'])
                running.assert_not_called()  # in step: no process scan every few seconds
                screens.atomic_json(state / 'screens.json', {**screens.DEFAULTS, 'enabled': False})
                self.assertFalse(screens.follow_service(app)['enabled'])
                self.assertFalse(screens.autostart_enabled(app, config))

    def test_master_disable_preserves_layout_and_reports_restart_boundary(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(screens, 'state_dir', return_value=Path(tmp)):
            original = {
                **screens.DEFAULTS,
                'enabled': True,
                'virtual_count': 2,
                'screens': [{'id': 'monitor-0', 'source_id': 'DP-3', 'width': 1.7, 'visible': False}],
            }
            screens.atomic_json(Path(tmp) / 'screens.json', original)
            before = screens.read_config()
            with patch.object(screens, 'status', return_value={'connected': True}):
                result = screens.set_service_enabled(False)
                self.assertFalse(result['enabled'])
                self.assertTrue(result['restart_required'])
            expected = {**before, 'enabled': False}
            self.assertEqual(screens.read_config(), expected)
            with patch.object(screens, 'status', return_value={'connected': False}):
                self.assertFalse(screens.service_status()['restart_required'])
                self.assertTrue(screens.set_service_enabled(True)['restart_required'])
            with self.assertRaises(ValueError):
                screens.set_service_enabled(1)

    def test_master_disable_remains_saved_when_runtime_status_is_unavailable(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(screens, 'state_dir', return_value=Path(tmp)):
            with patch.object(screens, 'status', side_effect=OSError('socket unavailable')):
                result = screens.set_service_enabled(False)
            self.assertFalse(screens.read_config()['enabled'])
            self.assertIsNone(result['running'])
            self.assertIn('socket unavailable', result['error'])

    def test_action_bindings_cover_both_hands_and_separate_frame_bumper_from_trigger(self):
        folder = ROOT / 'pc/input'
        manifest = json.loads((folder / 'actions.json').read_text())
        actions = {a['name']: a['type'] for a in manifest['actions']}
        self.assertEqual(
            {b['controller_type'] for b in manifest['default_bindings']},
            {'frame_controller', 'oculus_touch', 'knuckles', 'vive_controller', 'holographic_controller'},
        )
        for binding in manifest['default_bindings']:
            data = json.loads((folder / binding['binding_url']).read_text())
            self.assertEqual(data['controller_type'], binding['controller_type'])
            sources = data['bindings']['/actions/monitors']['sources']
            for hand in ('left', 'right'):
                own = [s for s in sources if s['path'].startswith('/user/hand/' + hand + '/')]
                outputs = {i['output'] for s in own for i in s['inputs'].values()}
                self.assertTrue(
                    {'/actions/monitors/in/trigger', '/actions/monitors/in/rotate', '/actions/monitors/in/stick'}
                    <= outputs
                )
                self.assertTrue(outputs <= actions.keys())
                if data['controller_type'] == 'frame_controller':
                    bumper = [s for s in own if s['path'].endswith('/bumper')]
                    self.assertEqual(len(bumper), 1)
                    self.assertEqual(bumper[0]['inputs'], {'click': {'output': '/actions/monitors/in/bumper'}})
                    grip = [s for s in own if s['path'].endswith('/grip')]
                    self.assertEqual(len(grip), 1)
                    self.assertEqual(grip[0]['mode'], 'trigger')
                    self.assertEqual(
                        grip[0]['inputs'],
                        {
                            'click': {'output': '/actions/monitors/in/rotate'},
                            'pull': {'output': '/actions/monitors/in/squeeze'},
                        },
                    )
                    self.assertNotIn('click_activate_threshold', grip[0].get('parameters', {}))

    def test_linked_scale_respects_every_monitor_limit_before_saving(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(screens, 'state_dir', return_value=Path(tmp)):
            path = Path(tmp) / 'screens.json'
            screens.atomic_json(
                path,
                {
                    **screens.DEFAULTS,
                    'enabled': True,
                    'screens': [{'id': 'monitor-0', 'width': 4}, {'id': 'monitor-1', 'width': 8}],
                },
            )
            live = {
                'connected': True,
                'features': {'per_monitor_controls': True, 'monitor_linking': True},
                'screens': [
                    {'id': 'monitor-0', 'linked_right': 'monitor-1'},
                    {'id': 'monitor-1', 'linked_left': 'monitor-0'},
                ],
            }
            before = path.read_bytes()
            with patch.object(screens, 'status', return_value=live):
                with self.assertRaisesRegex(ValueError, 'size limit'):
                    screens.configure('scale', screen='monitor-0', value=1.1)
                self.assertEqual(path.read_bytes(), before)
                self.assertEqual(screens.configure('scale', screen='monitor-0', value=0.5)['screens'][0]['width'], 2)

    def test_pause_and_theme_preserve_layout_and_old_helper_configuration(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(screens, 'state_dir', return_value=Path(tmp)):
            path = Path(tmp) / 'screens.json'
            screens.atomic_json(path, {**screens.DEFAULTS, 'enabled': True})
            before = path.read_bytes()
            with (
                patch.object(screens, 'status', return_value={'connected': True, 'features': {'stream_pause': True}}),
                patch.object(screens, 'request') as request,
            ):
                screens.configure('pause')
                request.assert_called_with({'action': 'pause'})
                screens.configure('resume')
                request.assert_called_with({'action': 'resume'})
            with (
                patch.object(screens, 'status', return_value={'connected': True, 'features': {'center_view': True}}),
                patch.object(screens, 'request') as request,
            ):
                screens.configure('center_view')
                request.assert_called_with({'action': 'center_view'})
                with self.assertRaises(ValueError):
                    screens.configure('center_view', screen='monitor-0')
            with (
                patch.object(screens, 'status', return_value={'connected': True, 'features': {}}),
                patch.object(screens, 'request') as request,
                self.assertRaisesRegex(ValueError, 'Restart SteamVR'),
            ):
                screens.configure('center_view')
            request.assert_not_called()
            self.assertEqual(path.read_bytes(), before)
            colors = {'inactive': '#aabbcc', 'accent': '#123456'}
            screens.set_theme(colors)
            theme = Path(tmp) / 'screens_theme.json'
            stamp = theme.stat().st_mtime_ns
            screens.set_theme(colors)
            self.assertEqual(theme.stat().st_mtime_ns, stamp)
            self.assertEqual(path.read_bytes(), before)
            with self.assertRaises(ValueError):
                screens.set_theme({'accent': 'red', 'inactive': '#000000'})
            with (
                patch.object(screens, 'status', return_value={'connected': True, 'features': {}}),
                self.assertRaisesRegex(ValueError, 'Restart SteamVR'),
            ):
                screens.configure('pause')

    def test_tilt_roundtrip_and_old_helper_compatibility(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(screens, 'state_dir', return_value=Path(tmp)):
            screens.atomic_json(
                Path(tmp) / 'screens.json',
                {
                    **screens.DEFAULTS,
                    'enabled': True,
                    'screens': [{'id': 'monitor-0', 'source_id': 'display-a', 'width': 2}],
                },
            )
            with patch.object(
                screens, 'status', return_value={'connected': True, 'features': {'per_monitor_controls': True}}
            ):
                screens.configure('lock', value=True)
                saved = json.loads((Path(tmp) / 'screens.json').read_text())
                self.assertNotIn('pitch', saved)
                self.assertNotIn('roll', saved['screens'][0])
                before = (Path(tmp) / 'screens.json').read_bytes()
                with self.assertRaisesRegex(ValueError, 'tilt support'):
                    screens.configure('set', screen='monitor-0', settings={'pitch': 80})
                self.assertEqual(before, (Path(tmp) / 'screens.json').read_bytes())
            with patch.object(
                screens,
                'status',
                return_value={'connected': True, 'features': {'per_monitor_controls': True, 'orientation': True}},
            ):
                screens.configure('set', screen='monitor-0', settings={'pitch': 90, 'roll': 35})
                saved = screens.read_config()
                self.assertEqual((saved['screens'][0]['pitch'], saved['screens'][0]['roll']), (90, 35))
                before = (Path(tmp) / 'screens.json').read_bytes()
                for bad in ({'pitch': 91}, {'pitch': True}, {'roll': 181}, {'roll': float('nan')}):
                    with self.subTest(bad=bad), self.assertRaises(ValueError):
                        screens.configure('set', screen='monitor-0', settings=bad)
                    self.assertEqual(before, (Path(tmp) / 'screens.json').read_bytes())

    def test_carried_monitor_mount_and_place_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(screens, 'state_dir', return_value=Path(tmp)):
            path = Path(tmp) / 'screens.json'
            screens.atomic_json(
                path,
                {
                    **screens.DEFAULTS,
                    'enabled': True,
                    'screens': [{'id': 'monitor-0', 'source_id': 'display-a', 'width': 2}],
                },
            )
            with patch.object(
                screens, 'status', return_value={'connected': True, 'features': {'per_monitor_controls': True}}
            ):
                before = path.read_bytes()
                with self.assertRaisesRegex(ValueError, 'Visor and Bracers'):
                    screens.configure('set', screen='monitor-0', settings={'mount': 'visor'})
                self.assertEqual(before, path.read_bytes())
            with patch.object(
                screens,
                'status',
                return_value={'connected': True, 'features': {'per_monitor_controls': True, 'mounting': True}},
            ):
                with self.assertRaisesRegex(ValueError, 'Choose the monitor'):
                    screens.configure('set', settings={'mount': 'visor'})
                place = {'x': 0.1, 'y': -0.05, 'z': -1, 'yaw': 0, 'pitch': -10, 'roll': 0}
                screens.configure(
                    'set', screen='monitor-0', settings={'mount': 'visor', 'mount_at': place, 'opacity': 0.6}
                )
                saved = screens.read_config()
                self.assertEqual(saved['screens'][0]['mount'], 'visor')
                self.assertEqual(saved['screens'][0]['mount_at'], {k: float(v) for k, v in place.items()})
                self.assertEqual(saved['screens'][0]['opacity'], 0.6)
                self.assertNotIn('mount', saved, 'a carried place stays on the monitor, not the shared defaults')
                # Moved to a Bracer: placed afresh there; the Visor's place and size are remembered.
                screens.configure('set', screen='monitor-0', settings={'mount': 'left'})
                self.assertNotIn('mount_at', screens.read_config()['screens'][0])
                self.assertEqual(
                    screens.read_config()['screens'][0]['mount_places']['visor'],
                    {**{k: float(v) for k, v in place.items()}, 'width': 2.0},
                )
                screens.configure('set', screen='monitor-0', settings={'width': 0.4, 'x': 0.5})
                screens.configure('set', screen='monitor-0', settings={'mount': ''})
                saved = json.loads(path.read_text())['screens'][0]
                self.assertNotIn('mount', saved, 'back in the room')
                self.assertEqual(
                    (saved['width'], saved['x']), (2.0, 0.0), 'where (and how big) it stood before it was docked'
                )
                screens.configure('set', screen='monitor-0', settings={'mount': 'visor'})
                saved = screens.read_config()['screens'][0]
                self.assertEqual(
                    (saved['mount_at'], saved['width']),
                    ({k: float(v) for k, v in place.items()}, 2.0),
                    'back where it was on the Visor',
                )
                screens.configure('set', screen='monitor-0', settings={'mount': ''})
                before = path.read_bytes()
                for bad in (
                    {'mount': 'hip'},
                    {'mount_at': {**place, 'x': 4}},
                    {'mount_at': {'x': 0}},
                    {'opacity': 0.05},
                    {'mount_at': {**place, 'pitch': float('nan')}},
                ):
                    with self.subTest(bad=bad), self.assertRaises(ValueError):
                        screens.configure('set', screen='monitor-0', settings=bad)
                    self.assertEqual(before, path.read_bytes())

    def test_viewing_angle_per_monitor(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(screens, 'state_dir', return_value=Path(tmp)):
            path = Path(tmp) / 'screens.json'
            screens.atomic_json(
                path,
                {
                    **screens.DEFAULTS,
                    'enabled': True,
                    'screens': [{'id': 'monitor-0', 'source_id': 'display-a', 'width': 2}],
                },
            )
            with patch.object(
                screens, 'status', return_value={'connected': True, 'features': {'per_monitor_controls': True}}
            ):
                with self.assertRaisesRegex(ValueError, 'Restart SteamVR'):
                    screens.configure('set', screen='monitor-0', settings={'view_angle': 45})
            with patch.object(
                screens,
                'status',
                return_value={'connected': True, 'features': {'per_monitor_controls': True, 'view_angle': True}},
            ):
                screens.configure('set', screen='monitor-0', settings={'view_angle': 45})
                self.assertEqual(screens.read_config()['screens'][0]['view_angle'], 45)
                self.assertNotIn('view_angle', screens.read_config(), 'per monitor only')
                for bad in (5, 91, True, float('nan')):
                    with self.subTest(bad=bad), self.assertRaises(ValueError):
                        screens.configure('set', screen='monitor-0', settings={'view_angle': bad})
                with self.assertRaises(ValueError):
                    screens.configure('set', settings={'view_angle': 45})

    def test_lock_place_per_monitor_shared_by_links(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(screens, 'state_dir', return_value=Path(tmp)):
            path = Path(tmp) / 'screens.json'
            monitors = [{'id': 'monitor-%d' % i, 'source_id': 'display-%d' % i, 'width': 2} for i in range(3)]
            screens.atomic_json(path, {**screens.DEFAULTS, 'enabled': True, 'screens': monitors})
            screens.atomic_json(
                Path(tmp) / 'screens_links.json', {'schema_version': 1, 'edges': [['monitor-0', 'monitor-1']]}
            )
            with patch.object(
                screens, 'status', return_value={'connected': True, 'features': {'per_monitor_controls': True}}
            ):
                with self.assertRaisesRegex(ValueError, 'Restart SteamVR'):
                    screens.configure('set', screen='monitor-0', settings={'lock_place': 'top-left'})
            with patch.object(
                screens,
                'status',
                return_value={'connected': True, 'features': {'per_monitor_controls': True, 'lock_place': True}},
            ):
                screens.configure('set', screen='monitor-1', settings={'lock_place': 'top-left'})
                saved = {item['id']: item.get('lock_place', 'row') for item in screens.read_config()['screens']}
                self.assertEqual(
                    saved,
                    {'monitor-0': 'top-left', 'monitor-1': 'top-left', 'monitor-2': 'row'},
                    'linked monitors share one lock',
                )
                self.assertNotIn('lock_place', screens.read_config(), 'per monitor only')
                before = path.read_bytes()
                for bad in ('middle', '', 3, None):
                    with self.subTest(bad=bad), self.assertRaises(ValueError):
                        screens.configure('set', screen='monitor-2', settings={'lock_place': bad})
                    self.assertEqual(before, path.read_bytes())
                with self.assertRaises(ValueError):
                    screens.configure('set', settings={'lock_place': 'top-left'})

    def test_portrait_virtual_sizes(self):
        self.assertIn((1080, 1920), screens.VIRTUAL_MODES)
        self.assertEqual(len(set(screens.VIRTUAL_MODES)), len(screens.VIRTUAL_MODES))
        self.assertTrue(all((h, w) in screens.VIRTUAL_MODES for w, h in screens.VIRTUAL_MODES))

    def test_defaults_disabled_and_invalid_settings_fail_closed(self):
        self.assertFalse(screens.DEFAULTS['enabled'])
        for change in (
            {'schema_version': 2},
            {'schema_version': True},
            {'enabled': 1},
            {'arrange': 'on'},
            {'fps': 30.5},
            {'fps': True},
            {'width': float('nan')},
            {'x': 11},
            {'opacity': 0},
            {'capture_command': 'arbitrary'},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                screens.validate({**screens.DEFAULTS, **change})

    def test_offline_registration_preserves_other_apps_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            install = home / 'app'
            (install / 'native').mkdir(parents=True)
            binary = install / 'native/framework_screens'
            binary.write_text('fake executable')
            binary.chmod(0o700)
            config = home / 'Steam/config'
            config.mkdir(parents=True)
            appconfig = {'manifest_paths': ['/other/app.vrmanifest'], 'unrelated': 42}
            screens.atomic_json(config / 'appconfig.json', appconfig)
            with (
                patch.object(screens, 'steamvr_running', return_value=False),
                patch.object(Path, 'home', return_value=home),
            ):
                screens.register(install, config)
                screens.register(install, config)
            value = json.loads((config / 'appconfig.json').read_text())
            self.assertEqual(
                value['manifest_paths'], ['/other/app.vrmanifest', str(install / 'framework_screens.vrmanifest')]
            )
            self.assertEqual(value['unrelated'], 42)
            self.assertEqual(json.loads((config / 'appconfig.json.framework-before-screens').read_text()), appconfig)
            app = json.loads((install / 'framework_screens.vrmanifest').read_text())['applications'][0]
            self.assertEqual(app['arguments'], '--steamvr')
            self.assertTrue(app['is_dashboard_overlay'])
            auto = config / 'vrappconfig/com.framework.screens.vrappconfig'
            self.assertTrue(screens.autostart_enabled(install, config))
            screens.atomic_json(auto, {'autolaunch': True, 'unrelated': 'kept'})
            with (
                patch.object(screens, 'steamvr_running', return_value=False),
                patch.object(Path, 'home', return_value=home),
            ):
                screens.set_autostart(False, install, config)
                self.assertFalse(screens.autostart_enabled(install, config))
                self.assertEqual(screens.read_object(auto), {'autolaunch': False, 'unrelated': 'kept'})
                screens.set_autostart(True, install, config)
            self.assertTrue(screens.autostart_enabled(install, config))
            self.assertEqual(screens.read_object(config / 'appconfig.json'), value)

    def test_windows_registration_survives_updates_and_uninstall(self):
        import hostos

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'FrameWork PC'
            config = Path(tmp) / 'Program Files (x86)/Steam/config'
            config.mkdir(parents=True)
            screens.atomic_json(config / 'appconfig.json', {'manifest_paths': ['C:/other.vrmanifest']})

            def version(name):
                app = root / 'versions' / name / 'app'
                (app / 'native').mkdir(parents=True)
                (app / hostos.INSTALL_MARKER).write_text(json.dumps({'version': name, 'runtime': 'rt'}))
                (app / 'native/framework_screens.exe').write_text('fake')
                return app

            old = version('1.2.0-beta.1')
            with patch.object(hostos, 'WINDOWS', True), patch.object(screens, 'steamvr_running', return_value=False):
                screens.register(old, config)  # Steam's configuration need not be under the home folder
                manifest = root / 'framework_screens.vrmanifest'
                self.assertEqual(screens.manifest_path(old), manifest, 'at the install root, not in a version folder')
                app = json.loads(manifest.read_text())['applications'][0]
                self.assertEqual(app['binary_path_windows'], str(old / 'native/framework_screens.exe'))
                self.assertNotIn('binary_path_linux', app)
                new = version('1.2.0-beta.2')
                self.assertTrue(screens.autostart_enabled(new, config), 'an update keeps the registration')
                screens.repoint_manifest(new)
                app = json.loads(manifest.read_text())['applications'][0]
                self.assertEqual(app['binary_path_windows'], str(new / 'native/framework_screens.exe'))
                screens.unregister(new, config)
            self.assertEqual(screens.read_object(config / 'appconfig.json')['manifest_paths'], ['C:/other.vrmanifest'])
            self.assertFalse(manifest.exists())
            with patch.object(hostos, 'WINDOWS', True):
                screens.repoint_manifest(new)
            self.assertFalse(manifest.exists(), 'an update never registers a helper the user did not')

    def test_windows_pipe_client_reads_one_line_and_times_out(self):
        with tempfile.TemporaryDirectory() as tmp:
            fifo = Path(tmp) / 'pipe'
            os.mkfifo(fifo)
            # A FIFO opened for reading and writing hands the request back: the reply is read up
            # to its newline.
            self.assertEqual(screens.exchange_pipe(b'{"ok":true}\n', str(fifo)), b'{"ok":true}\n')
            with self.assertRaisesRegex(ValueError, 'did not answer'):
                screens.exchange_pipe(b'no newline', str(fifo), timeout=0.3)
            with self.assertRaises(FileNotFoundError):
                screens.exchange_pipe(b'x\n', str(Path(tmp) / 'missing'))

    def test_windows_resolutions_come_from_the_helper(self):
        import hostos

        report = {
            'ok': True,
            'features': {'resolution': True},
            'screens': [
                {
                    'id': 'monitor-0',
                    'kind': 'physical',
                    'width': 2560,
                    'height': 1440,
                    'display_modes': [[1920, 1080], [2560, 1440], 'bad', [0, 5]],
                },
                {
                    'id': 'monitor-1',
                    'kind': 'virtual',
                    'width': 1920,
                    'height': 1080,
                    'display_modes': [[1280, 720], [1920, 1080], [2560, 1440]],
                },
                {'id': 'monitor-2', 'kind': 'virtual', 'width': 1920, 'height': 1080},
            ],
        }
        sent = []
        with (
            patch.object(hostos, 'WINDOWS', True),
            patch.object(screens, 'status', return_value=report),
            patch.object(screens, 'request', side_effect=lambda payload: sent.append(payload) or {'ok': True}),
            patch.object(screens, 'read_config', return_value={}),
        ):
            shown = screens.resolution_status(json.loads(json.dumps(report)))['screens']
            self.assertEqual([m['id'] for m in shown[0]['resolution_modes']], ['1920x1080', '2560x1440'])
            self.assertEqual(shown[0]['resolution_current'], '2560x1440')
            self.assertEqual(
                [m['id'] for m in shown[1]['resolution_modes']],
                ['1280x720', '1920x1080', '2560x1440'],
                'FrameWork\'s sizes the driver offers',
            )
            self.assertEqual(len(shown[2]['resolution_modes']), len(screens.VIRTUAL_MODES))
            screens.set_resolution('monitor-0', '1920x1080')
            with self.assertRaisesRegex(ValueError, 'refresh the list'):
                screens.set_resolution('monitor-1', '3840x2160')
        self.assertEqual(sent, [{'action': 'resolution', 'screen': 'monitor-0', 'size': [1920, 1080]}])

    def test_registration_while_steamvr_runs_changes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(screens, 'steamvr_running', return_value=True):
            path = Path(tmp)
            for enabled in (True, False):
                with self.subTest(enabled=enabled), self.assertRaisesRegex(ValueError, 'Stop SteamVR'):
                    screens.set_autostart(enabled, path / 'app', path / 'config')
            self.assertEqual(list(path.iterdir()), [])

    def test_malformed_steam_configuration_does_not_change_registration(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            install = home / 'app'
            (install / 'native').mkdir(parents=True)
            binary = install / 'native/framework_screens'
            binary.write_text('fake')
            binary.chmod(0o700)
            config = home / 'config'
            config.mkdir()
            (config / 'appconfig.json').write_text('{"manifest_paths":false}')
            with (
                patch.object(screens, 'steamvr_running', return_value=False),
                patch.object(Path, 'home', return_value=home),
            ):
                with self.assertRaisesRegex(ValueError, 'manifest_paths'):
                    screens.register(install, config)
            self.assertFalse((install / 'framework_screens.vrmanifest').exists())
            self.assertFalse((config / 'vrappconfig').exists())

    def test_atomic_write_permissions_symlinks_and_disable_without_launch(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp)
            target = state / 'screens.json'
            screens.atomic_json(target, {**screens.DEFAULTS, 'enabled': True})
            self.assertEqual(target.stat().st_mode & 0o777, 0o600)
            with patch.object(screens, 'state_dir', return_value=state), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(screens.main(['disable']), 0)
            self.assertFalse(screens.read_config(target)['enabled'])
            target.unlink()
            target.symlink_to(state / 'other.json')
            with self.assertRaises(ValueError):
                screens.atomic_json(target, screens.DEFAULTS)

    def test_procfs_identifies_a_running_runtime_without_loading_openvr(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = Path(tmp)
            (proc / '123').mkdir()
            (proc / '123/comm').write_text('vrserver\n')
            self.assertTrue(screens.steamvr_running(proc))
            (proc / '123/comm').write_text('bash\n')
            self.assertFalse(screens.steamvr_running(proc))

    def test_per_monitor_validation_controls_and_rejected_changes_preserve_layout(self):
        live = {
            'connected': True,
            'features': {'per_monitor_controls': True, 'multi_monitor': True},
            'input': {'controller_arrangement': True},
        }
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(screens, 'state_dir', return_value=Path(tmp)),
            patch.object(screens, 'status', return_value=live),
        ):
            path = Path(tmp) / 'screens.json'
            initial = screens.validate(
                {
                    **screens.DEFAULTS,
                    'enabled': True,
                    'screens': [
                        {'id': 'monitor-0', 'source_id': 'a', 'x': -2, 'yaw': 30},
                        {'id': 'monitor-1', 'source_id': 'b', 'x': 2, 'width': 3, 'yaw': -30},
                    ],
                }
            )
            screens.atomic_json(path, initial)
            for bad in (
                [{'id': 'monitor-1', 'width': 0}],
                [{'id': 'monitor-0', 'locked': 1}],
                [{'id': 'monitor-0', 'source_id': 'a'}, {'id': 'monitor-1', 'source_id': 'a'}],
                [{'id': 'monitor-0'}, {'id': 'monitor-0'}],
                [{'id': 'monitor-32'}],
            ):
                with self.subTest(bad=bad), self.assertRaises(ValueError):
                    screens.validate({**initial, 'screens': bad})
            result = screens.configure('lock', screen='monitor-1', value=False)
            self.assertTrue(result['arrange'])
            self.assertTrue(result['screens'][0]['locked'])
            self.assertFalse(result['screens'][1]['locked'])
            result = screens.configure('scale', screen='monitor-1', value=0.5)
            self.assertEqual(result['screens'][0]['width'], 2)
            self.assertEqual(result['screens'][1]['width'], 1.5)
            self.assertEqual(result['screens'][1]['x'], 2)
            self.assertEqual(result['screens'][1]['yaw'], -30)
            before = path.read_bytes()
            with self.assertRaises(ValueError):
                screens.configure('scale', screen='monitor-1', value=0.05)
            self.assertEqual(path.read_bytes(), before)
            with patch.object(screens, 'status', return_value={'connected': True}):
                with self.assertRaisesRegex(ValueError, 'multi-monitor update'):
                    screens.configure('hide', screen='monitor-1')
            self.assertEqual(path.read_bytes(), before)
            screens.configure('hide', screen='monitor-0')
            result = screens.configure('show')
            self.assertTrue(all(s['visible'] for s in result['screens']))
            screens.configure('lock', value=True)
            self.assertFalse(screens.read_config()['arrange'])

    def test_existing_session_can_be_reenabled_without_registration_or_launch(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(screens, 'state_dir', return_value=Path(tmp)),
            patch.object(screens, 'status', return_value={'connected': True}),
            patch.object(screens, 'register') as register,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(screens.main(['enable']), 0)
            self.assertTrue(screens.read_config()['enabled'])
            register.assert_not_called()

    def test_arrange_checks_helper_capability_and_preserves_old_helper_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp)
            screens.atomic_json(
                state / 'screens.json',
                {key: value for key, value in {**screens.DEFAULTS, 'enabled': True}.items() if key != 'arrange'},
            )
            with patch.object(screens, 'state_dir', return_value=state), contextlib.redirect_stdout(io.StringIO()):
                with patch.object(screens, 'status', return_value={'connected': False}):
                    output = io.StringIO()
                    with contextlib.redirect_stdout(output):
                        self.assertEqual(screens.main(['arrange', 'on']), 1)
                    self.assertIn('Start SteamVR normally', json.loads(output.getvalue())['error'])
                    self.assertNotIn('Update the Screens helper', output.getvalue())
                with patch.object(screens, 'status', return_value={'connected': True}):
                    output = io.StringIO()
                    with contextlib.redirect_stdout(output):
                        self.assertEqual(screens.main(['arrange', 'on']), 1)
                    self.assertIn('Update the Screens helper', json.loads(output.getvalue())['error'])
                self.assertNotIn('arrange', json.loads((state / 'screens.json').read_text()))
                with patch.object(
                    screens, 'status', return_value={'connected': True, 'input': {'controller_arrangement': True}}
                ):
                    self.assertEqual(screens.main(['arrange', 'on']), 0)
                self.assertTrue(screens.read_config()['arrange'])
                self.assertEqual(screens.main(['arrange', 'off']), 0)
                self.assertNotIn('arrange', json.loads((state / 'screens.json').read_text()))
                self.assertEqual(screens.main(['hide']), 0)
                self.assertNotIn('arrange', json.loads((state / 'screens.json').read_text()))


@unittest.skipUnless(
    shutil.which('g++')
    and shutil.which('pkg-config')
    and subprocess.run(['pkg-config', '--exists', 'Qt6Core'], check=False).returncode == 0,
    'needs g++ and Qt 6 development files',
)
class FrameTests(unittest.TestCase):
    def test_outside_controls_follow_attached_content_and_expire(self):
        flags = subprocess.check_output(['pkg-config', '--cflags', '--libs', 'Qt6Core'], text=True).split()
        with tempfile.TemporaryDirectory() as tmp:
            binary = str(Path(tmp) / 'monitor-controls-test')
            subprocess.run(
                [
                    'g++',
                    '-std=c++17',
                    '-O2',
                    '-fPIC',
                    '-Wall',
                    '-Werror',
                    str(ROOT / 'tests/monitor_controls_test.cpp'),
                    *flags,
                    '-o',
                    binary,
                ],
                check=True,
                capture_output=True,
            )
            result = subprocess.run([binary], capture_output=True, text=True, timeout=5)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_optional_monitor_identity_and_ambiguity(self):
        flags = subprocess.check_output(['pkg-config', '--cflags', '--libs', 'Qt6Core'], text=True).split()
        with tempfile.TemporaryDirectory() as tmp:
            binary = str(Path(tmp) / 'source-test')
            subprocess.run(
                [
                    'g++',
                    '-std=c++17',
                    '-O2',
                    '-fPIC',
                    '-pie',
                    '-Wall',
                    '-Werror',
                    str(ROOT / 'tests/screens_source_test.cpp'),
                    *flags,
                    '-o',
                    binary,
                ],
                check=True,
                capture_output=True,
            )
            result = subprocess.run([binary], capture_output=True, text=True, timeout=5)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_shm_bounds_stride_and_channels(self):
        with tempfile.TemporaryDirectory() as tmp:
            binary = str(Path(tmp) / 'frame-test')
            subprocess.run(
                [
                    'g++',
                    '-std=c++17',
                    '-O2',
                    '-Wall',
                    '-Werror',
                    str(ROOT / 'tests/screens_frame_test.cpp'),
                    '-o',
                    binary,
                ],
                check=True,
                capture_output=True,
            )
            result = subprocess.run([binary], capture_output=True, text=True, timeout=5)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_arrange_geometry_resize_and_laser_lifetime(self):
        with tempfile.TemporaryDirectory() as tmp:
            binary = str(Path(tmp) / 'arrange-test')
            subprocess.run(
                [
                    'g++',
                    '-std=c++17',
                    '-O2',
                    '-Wall',
                    '-Werror',
                    str(ROOT / 'tests/screens_arrange_test.cpp'),
                    '-o',
                    binary,
                ],
                check=True,
                capture_output=True,
            )
            result = subprocess.run([binary], capture_output=True, text=True, timeout=5)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


# Opt-in native lifecycle integration: the linked OpenVR library is intercepted by
# a fake runtime. No calls reach SteamVR, even if SteamVR happens to be running.
NATIVE = os.environ.get('FRAMEWORK_TEST_SCREENS_BINARY')
HEADERS = os.environ.get('FRAMEWORK_OPENVR_HEADERS')


@unittest.skipUnless(NATIVE and HEADERS, 'set FRAMEWORK_TEST_SCREENS_BINARY and FRAMEWORK_OPENVR_HEADERS')
class NativeLifecycleTests(unittest.TestCase):
    def test_framework_header_button_reflects_panel_state(self):
        binary = self.base / 'monitor-chrome-test'
        definitions = [
            f'-D{macro}={self.method_index("IVROverlay", method)}'
            for macro, method in [('OVERLAY_CREATE', 'CreateOverlay'), ('OVERLAY_RAW', 'SetOverlayRaw')]
        ]
        subprocess.run(
            [
                'g++',
                '-std=c++17',
                '-O2',
                '-Wall',
                '-Werror',
                '-I' + HEADERS,
                *definitions,
                str(ROOT / 'tests/monitor_chrome_test.cpp'),
                '-o',
                str(binary),
            ],
            check=True,
            capture_output=True,
        )
        result = subprocess.run([str(binary)], capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_reused_command_bar_page_reports_its_size_after_return_and_detach(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / 'tests/bar_page_cycle_test.py')], capture_output=True, text=True, timeout=12
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.base = Path(cls.tmp.name)
        header = (Path(HEADERS) / 'openvr.h').read_text()

        def index(interface, method):
            text = header.split('class ' + interface, 1)[1].split('static const char', 1)[0]
            text = re.sub(r'/\*.*?\*/|//[^\n]*', '', text, flags=re.S)
            names = re.findall(r'virtual\s+[^;]+?\b(\w+)\s*\(', text)
            return names.index(method)

        cls.method_index = staticmethod(index)
        setup = []
        for interface, method, function in (
            ('IVRSystem', 'PollNextEvent', 'poll'),
            ('IVRSystem', 'AcknowledgeQuit_Exiting', 'ack'),
            ('IVRSystem', 'GetFloatTrackedDeviceProperty', 'refresh'),
            ('IVRSystem', 'GetDeviceToAbsoluteTrackingPose', 'devicePoses'),
            ('IVRSystem', 'GetRawZeroPoseToStandingAbsoluteTrackingPose', 'rawZero'),
            ('IVRSystem', 'GetUint64TrackedDeviceProperty', 'universe'),
            ('IVROverlay', 'CreateOverlay', 'create'),
            ('IVROverlay', 'SetOverlayInputMethod', 'inputMethod'),
            ('IVROverlay', 'SetOverlayFlag', 'overlayFlag'),
            ('IVROverlay', 'PollNextOverlayEvent', 'overlayEvent'),
            ('IVROverlay', 'SetOverlayCurvature', 'curve'),
            ('IVROverlay', 'DestroyOverlay', 'destroy'),
            ('IVROverlay', 'SetOverlayRaw', 'raw'),
            ('IVROverlay', 'SetOverlayTexture', 'texture'),
            ('IVRSystem', 'GetOutputDevice', 'output'),
            ('IVRCompositor', 'GetVulkanInstanceExtensionsRequired', 'extensions'),
            ('IVRCompositor', 'GetVulkanDeviceExtensionsRequired', 'deviceExtensions'),
            ('IVRSettings', 'GetBool', 'getSetting'),
            ('IVRSettings', 'SetBool', 'setSetting'),
        ):
            table = {
                'IVRSystem': 'systemTable',
                'IVROverlay': 'overlayTable',
                'IVRCompositor': 'compositorTable',
                'IVRSettings': 'settingsTable',
            }[interface]
            setup.append(f'{table}[{index(interface, method)}] = reinterpret_cast<void *>({function});')
        setup.append(
            f'overlayTable[{index("IVROverlay", "IsDashboardVisible")}] = reinterpret_cast<void *>(dashboard);'
        )
        setup.append(f'overlayTable[{index("IVROverlay", "ShowOverlay")}] = reinterpret_cast<void *>(show);')
        setup.append(f'overlayTable[{index("IVROverlay", "HideOverlay")}] = reinterpret_cast<void *>(hide);')
        setup.append(f'overlayTable[{index("IVROverlay", "IsOverlayVisible")}] = reinterpret_cast<void *>(isVisible);')
        source = r'''
#include <openvr.h>
#include "VULKAN_FIXTURE"
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <set>
#include <unistd.h>
static void log(const char *s) { FILE *f = fopen(getenv("FRAMEWORK_TEST_VR_LOG"), "a"); if (f) { fprintf(f, "%s\n", s); fclose(f); } }
static uintptr_t noop(void *, ...) { return 0; }
static bool dashboard(void *) {const char *path=getenv("FRAMEWORK_TEST_DASHBOARD");return path && access(path,F_OK)==0;}
static std::set<vr::VROverlayHandle_t> visibleHandles;
static bool isVisible(void *,vr::VROverlayHandle_t h){return visibleHandles.count(h);}
static vr::EVROverlayError show(void *,vr::VROverlayHandle_t h){visibleHandles.insert(h);log(("show-"+std::to_string(h)).c_str());return vr::VROverlayError_None;}
static vr::EVROverlayError hide(void *,vr::VROverlayHandle_t h){visibleHandles.erase(h);log(("hide-"+std::to_string(h)).c_str());return vr::VROverlayError_None;}
static bool overlayEvent(void *,vr::VROverlayHandle_t handle,vr::VREvent_t *event,uint32_t){
  const char *path=getenv("FRAMEWORK_TEST_LOCK_CLICK");static int delivered=0;static bool release=false;
  if(handle!=2 || !path)return false;
  if(release){*event={};event->eventType=vr::VREvent_MouseButtonUp;event->data.mouse.button=vr::VRMouseButton_Left;release=false;return true;}
  FILE *file=fopen(path,"r");if(!file)return false;int click=0;fscanf(file,"%d",&click);fclose(file);
  if(click<=delivered)return false;delivered=click;release=true;
  *event={};event->eventType=vr::VREvent_MouseButtonDown;event->trackedDeviceIndex=0;event->data.mouse.button=vr::VRMouseButton_Left;
  event->data.mouse.x=1536*(0.5f+0.25f/1.44f);event->data.mouse.y=64; // padlock region on the shared header
  log("lock-click");return true;
}
static void *settingsTable[32]{};
static bool floorReflections=true;
static bool getSetting(void *,const char *section,const char *key,vr::EVRSettingsError *error){
  if(strcmp(section,"dashboard") || strcmp(key,"enableLTCReflections"))std::abort();*error=vr::VRSettingsError_None;return floorReflections;}
static void setSetting(void *,const char *section,const char *key,bool value,vr::EVRSettingsError *error){
  if(strcmp(section,"dashboard") || strcmp(key,"enableLTCReflections") || value)std::abort();floorReflections=value;*error=vr::VRSettingsError_None;log("floor-reflections-disabled");}
static long long universeFile();
static bool poll(void *, vr::VREvent_t *event, uint32_t) {
  static bool delivered = false;
  static bool recentered = false;
  static bool sceneChanged = false;
  const char *scene = getenv("FRAMEWORK_TEST_VR_SCENE");
  if (!sceneChanged && scene && access(scene, F_OK) == 0) {
    sceneChanged = true; event->eventType = vr::VREvent_SceneApplicationChanged; log("scene-changed"); return true;
  }
  static long long universeSeen = -1;
  if (getenv("FRAMEWORK_TEST_UNIVERSE_FILE")) {
    const long long now = universeFile();
    if (universeSeen < 0) universeSeen = now;
    else if (now > 0 && now != universeSeen) {
      universeSeen = now; event->eventType = vr::VREvent_ChaperoneUniverseHasChanged; log("universe-changed"); return true;
    }
  }
  const char *recenter = getenv("FRAMEWORK_TEST_VR_RECENTER");
  if (!recentered && recenter && access(recenter, F_OK) == 0) {
    recentered = true; event->eventType = vr::VREvent_StandingZeroPoseReset; log("recenter"); return true;
  }
  if (!delivered && access(getenv("FRAMEWORK_TEST_VR_QUIT"), F_OK) == 0) {
    delivered = true; event->eventType = vr::VREvent_Quit; log("quit"); return true;
  } return false;
}
static void ack(void *) { log("ack"); }
// A tracked headset only when FRAMEWORK_TEST_HMD_POSE names a file of "x y z yaw" (degrees).
static void devicePoses(void *,vr::ETrackingUniverseOrigin,float,vr::TrackedDevicePose_t *poses,uint32_t count){
  for(uint32_t i=0;i<count;++i)poses[i]={};
  const char *path=getenv("FRAMEWORK_TEST_HMD_POSE");FILE *file=path && count?fopen(path,"r"):nullptr;if(!file)return;
  float x=0,y=0,z=0,yaw=0;const int read=fscanf(file,"%f %f %f %f",&x,&y,&z,&yaw);fclose(file);if(read!=4)return;
  const float r=yaw*3.14159265f/180,c=cosf(r),s=sinf(r);
  const vr::HmdMatrix34_t m{{{c,0,s,x},{0,1,0,y},{-s,0,c,z}}};
  poses[0].mDeviceToAbsoluteTracking=m;poses[0].bPoseIsValid=poses[0].bDeviceIsConnected=true;
}
static vr::HmdMatrix34_t rawZero(void *){vr::HmdMatrix34_t m{{{1,0,0,0},{0,1,0,0},{0,0,1,0}}};return m;}
// The universe: FRAMEWORK_TEST_UNIVERSE_FILE's number when set (a change there is a new universe,
// see poll), else FRAMEWORK_TEST_UNIVERSE.
static long long universeFile(){
  const char *path=getenv("FRAMEWORK_TEST_UNIVERSE_FILE");FILE *file=path?fopen(path,"r"):nullptr;long long value=-1;
  if(file){if(fscanf(file,"%lld",&value)!=1)value=-1;fclose(file);}
  return value;
}
static uint64_t universe(void *,vr::TrackedDeviceIndex_t,vr::ETrackedDeviceProperty property,vr::ETrackedPropertyError *error){
  if(error)*error=vr::TrackedProp_Success;const char *value=getenv("FRAMEWORK_TEST_UNIVERSE");
  if(property!=vr::Prop_CurrentUniverseId_Uint64)return 0;
  if(getenv("FRAMEWORK_TEST_UNIVERSE_FILE")){const long long u=universeFile();return u>0?uint64_t(u):0;}
  return value?strtoull(value,nullptr,10):0;
}
static float refresh(void *, ...) {const char *marker=getenv("FRAMEWORK_TEST_HMD_144");if(marker && access(marker,F_OK)==0)return 144.f;const char *hz=getenv("FRAMEWORK_TEST_HMD_HZ");return hz?float(atof(hz)):90.f;}
static vr::EVROverlayError curve(void *,vr::VROverlayHandle_t,float value){if(value<0 || value>0.35f)std::abort();if(value>0)log("curvature-set");return vr::VROverlayError_None;}
static vr::EVROverlayError destroy(void *, vr::VROverlayHandle_t) { log("destroy"); return vr::VROverlayError_None; }
static vr::EVROverlayError inputMethod(void *, vr::VROverlayHandle_t, vr::VROverlayInputMethod mode) {
  // Surfaces always accept laser mouse input; only the laser flag takes a game's controllers.
  if (mode == vr::VROverlayInputMethod_Mouse) { log("input-mouse"); return vr::VROverlayError_None; }
  if (mode != vr::VROverlayInputMethod_None) std::abort();
  log("input-none");
  if (getenv("FRAMEWORK_TEST_QUIT_RELEASE_FAILURE") && access(getenv("FRAMEWORK_TEST_VR_QUIT"), F_OK) == 0)
    return vr::VROverlayError_UnknownOverlay;
  return vr::VROverlayError_None;
}
static vr::EVROverlayError overlayFlag(void *, vr::VROverlayHandle_t, vr::VROverlayFlags flag, bool enabled) {
  if(flag==vr::VROverlayFlags_VisibleInDashboard && enabled){log("picture-persistent");return vr::VROverlayError_None;}
  if (getenv("FRAMEWORK_TEST_MULTI_PORTAL") && flag == vr::VROverlayFlags_SendVRSmoothScrollEvents) return vr::VROverlayError_None;
  if (flag == vr::VROverlayFlags_SendVRSmoothScrollEvents && !enabled) return vr::VROverlayError_None;
  if (flag != vr::VROverlayFlags_MakeOverlaysInteractiveIfVisible || enabled) std::abort();
  log("laser-disabled"); return vr::VROverlayError_None;
}
static vr::EVROverlayError create(void *, const char *key, const char *, vr::VROverlayHandle_t *handle) {
  if (getenv("FRAMEWORK_TEST_CREATE_OVERLAY")) {
    char *end=nullptr; const auto slot=strtoul(key+strlen("com.framework.screen."),&end,10);
    const auto part=!strcmp(end,".move")?1:!strcmp(end,".resize")?2:!strcmp(end,".lock")?3:!strcmp(end,".bend-left")?4:!strcmp(end,".bend-right")?5:!strcmp(end,".remove")?6:!strcmp(end,".link")?7:0;
    log("overlay-created"); *handle=1+slot*8+part;return vr::VROverlayError_None;
  }
  log("overlay-failure"); return vr::VROverlayError_UnknownOverlay;
}
static vr::EVROverlayError raw(void *, vr::VROverlayHandle_t h, void *, uint32_t w, uint32_t height, uint32_t) {
  if((h-1)%8==0 || w>1536 || height>256)std::abort(); // Pictures must never use raw uploads.
  return vr::VROverlayError_None;
}
static vr::EVROverlayError texture(void *,vr::VROverlayHandle_t h,const vr::Texture_t *value){
  static const void *device=nullptr;
  const auto *data=static_cast<vr::VRVulkanTextureData_t *>(value->handle);
  if(device && device!=data->m_pDevice)std::abort();
  device=data->m_pDevice;
  const auto *p=mappedPixels.data();
  const bool reuse=getenv("FRAMEWORK_TEST_REMOVE_REUSE"),ultrawide=getenv("FRAMEWORK_TEST_ULTRAWIDE");
  if((ultrawide?(data->m_nHeight!=1440 || data->m_nWidth!=3440):(data->m_nHeight!=2 || (!reuse && data->m_nWidth!=(h==1?2u:4u)))) ||
     (!reuse && p[0]!=10*((h-1)/8+1)) || p[1]!=2 || p[2]!=3 || p[3]!=255)std::abort();
  log(h==1?"texture-a":"texture-b");return vr::VROverlayError_None;
}
static void output(void *,uint64_t *out,vr::ETextureType,VkInstance_T *){*out=1;}
static uint32_t extensions(void *,char *out,uint32_t n){if(out&&n)out[0]=0;return 1;}
static uint32_t deviceExtensions(void *,VkPhysicalDevice_T *,char *out,uint32_t n){return extensions(nullptr,out,n);}
static void *systemTable[128], *overlayTable[192], *appTable[128],*compositorTable[128];
struct Object { void **table; };
static Object settingsObject{settingsTable};
static Object systemObject{systemTable}, overlayObject{overlayTable}, appObject{appTable},compositorObject{compositorTable};
namespace vr {
extern "C" uint32_t VR_InitInternal2(EVRInitError *error, EVRApplicationType, const char *) {
  log("init"); *error = VRInitError_None;
  for (auto &f: systemTable) f = reinterpret_cast<void *>(noop);
  for (auto &f: overlayTable) f = reinterpret_cast<void *>(noop);
  for (auto &f: appTable) f = reinterpret_cast<void *>(noop);
  SETUP
  return 1;
}
extern "C" bool VR_IsInterfaceVersionValid(const char *) { return true; }
extern "C" uint32_t VR_GetInitToken() { return 1; }
extern "C" void VR_ShutdownInternal() {if(devicesCreated>1)std::abort();if(devicesCreated==1)log("one-vulkan-device");log("shutdown"); }
extern "C" void *VR_GetGenericInterface(const char *name, EVRInitError *error) {
  *error = VRInitError_None;
  if (strncmp(name, "IVRSystem_", 10) == 0) return &systemObject;
  if (strncmp(name, "IVROverlay_", 11) == 0) return &overlayObject;
  if (strncmp(name, "IVRApplications_", 16) == 0) return &appObject;
  if (strncmp(name, "IVRCompositor_", 14) == 0) return &compositorObject;
  if (strncmp(name, "IVRSettings_", 12) == 0) return &settingsObject;
  log("unexpected-interface"); return nullptr;
}
}
'''.replace('SETUP', '\n'.join(setup)).replace('VULKAN_FIXTURE', str(ROOT / 'tests/screens_vulkan_fixture.hpp'))
        path = cls.base / 'fake_vr.cpp'
        path.write_text(source)
        cls.library = cls.base / 'fake_vr.so'
        subprocess.run(
            ['g++', '-shared', '-fPIC', '-std=c++17', '-I' + HEADERS, str(path), '-o', str(cls.library)],
            check=True,
            capture_output=True,
        )

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def environment(self, base):
        config = base / 'config/framework-pc'
        config.mkdir(parents=True)
        runtime = base / 'runtime'
        runtime.mkdir(mode=0o700)
        env = os.environ.copy()
        env.update(
            {
                'XDG_CONFIG_HOME': str(base / 'config'),
                'XDG_RUNTIME_DIR': str(runtime),
                'LD_PRELOAD': str(self.library),
                'FRAMEWORK_TEST_VR_LOG': str(base / 'vr.log'),
                'FRAMEWORK_TEST_VR_RECENTER': str(base / 'recenter'),
                'FRAMEWORK_TEST_VR_QUIT': str(base / 'quit'),
            }
        )
        return env, config / 'screens.json'

    def test_arrange_native_controller_events_do_not_hold_input_when_hidden_or_aimed_away(self):
        definitions = []
        for define, interface, method in (
            ('SYSTEM_ROLE', 'IVRSystem', 'GetTrackedDeviceIndexForControllerRole'),
            ('SYSTEM_POSES', 'IVRSystem', 'GetDeviceToAbsoluteTrackingPose'),
            ('SYSTEM_MODEL', 'IVRSystem', 'GetStringTrackedDeviceProperty'),
            ('SYSTEM_STATE', 'IVRSystem', 'GetControllerState'),
            ('SYSTEM_AXIS', 'IVRSystem', 'GetInt32TrackedDeviceProperty'),
            ('OVERLAY_INTERSECT', 'IVROverlay', 'ComputeOverlayIntersection'),
            ('OVERLAY_EVENT', 'IVROverlay', 'PollNextOverlayEvent'),
            ('OVERLAY_FLAG', 'IVROverlay', 'SetOverlayFlag'),
            ('OVERLAY_INPUT', 'IVROverlay', 'SetOverlayInputMethod'),
            ('INPUT_MANIFEST', 'IVRInput', 'SetActionManifestPath'),
            ('INPUT_SET', 'IVRInput', 'GetActionSetHandle'),
            ('INPUT_HANDLE', 'IVRInput', 'GetActionHandle'),
            ('INPUT_SOURCE', 'IVRInput', 'GetInputSourceHandle'),
            ('INPUT_UPDATE', 'IVRInput', 'UpdateActionState'),
            ('INPUT_DIGITAL', 'IVRInput', 'GetDigitalActionData'),
            ('INPUT_ANALOG', 'IVRInput', 'GetAnalogActionData'),
        ):
            definitions.append(f'-D{define}={self.method_index(interface, method)}')
        binary = self.base / 'arrange-vr-test'
        subprocess.run(
            [
                'g++',
                '-std=c++17',
                '-O2',
                '-Wall',
                '-Werror',
                '-I' + HEADERS,
                *definitions,
                str(ROOT / 'tests/screens_arrange_vr_test.cpp'),
                '-o',
                str(binary),
            ],
            check=True,
            capture_output=True,
        )
        result = subprocess.run([str(binary)], capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_vulkan_upload_discards_a_frame_when_quit_arrives_during_its_gpu_copy(self):
        definitions = []
        for macro, interface, method in (
            ('SYSTEM_OUTPUT', 'IVRSystem', 'GetOutputDevice'),
            ('COMPOSITOR_INSTANCE_EXTENSIONS', 'IVRCompositor', 'GetVulkanInstanceExtensionsRequired'),
            ('COMPOSITOR_DEVICE_EXTENSIONS', 'IVRCompositor', 'GetVulkanDeviceExtensionsRequired'),
            ('OVERLAY_TEXTURE', 'IVROverlay', 'SetOverlayTexture'),
        ):
            definitions.append(f'-D{macro}={self.method_index(interface, method)}')
        flags = subprocess.check_output(['pkg-config', '--cflags', '--libs', 'Qt6Core', 'vulkan'], text=True).split()
        # The test defines every used Vulkan entry point; link QtCore only.
        flags = [flag for flag in flags if flag != '-lvulkan']
        binary = self.base / 'texture-test'
        subprocess.run(
            [
                'g++',
                '-std=c++17',
                '-pthread',
                '-I' + HEADERS,
                *definitions,
                str(ROOT / 'tests/screens_texture_test.cpp'),
                *flags,
                '-o',
                str(binary),
            ],
            check=True,
            capture_output=True,
        )
        result = subprocess.run([str(binary)], capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_screens_only_install_stages_atomically_without_starting_services(self):
        self._check_screens_install()

    def test_floor_mesh_crash_guard_uses_existing_settings_interface(self):
        binary = self.base / 'screens-guard-test'
        definitions = [
            f'-DSETTINGS_GET_BOOL={self.method_index("IVRSettings", "GetBool")}',
            f'-DSETTINGS_SET_BOOL={self.method_index("IVRSettings", "SetBool")}',
        ]
        subprocess.run(
            [
                'g++',
                '-std=c++17',
                '-O2',
                '-I' + HEADERS,
                *definitions,
                str(ROOT / 'tests/screens_guard_test.cpp'),
                '-o',
                str(binary),
            ],
            check=True,
            capture_output=True,
        )
        result = subprocess.run([str(binary)], capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_desktop_pointer_clicks_release_and_joystick_scrolling(self):
        binary = self.base / 'desktop-test'
        definitions = [
            f'-D{macro}={self.method_index("IVRSystem", method)}'
            for macro, method in [
                ('SYSTEM_STATE', 'GetControllerState'),
                ('SYSTEM_AXIS', 'GetInt32TrackedDeviceProperty'),
            ]
        ]
        subprocess.run(
            [
                'g++',
                '-std=c++17',
                '-Wall',
                '-Werror',
                '-I' + HEADERS,
                *definitions,
                str(ROOT / 'tests/screens_desktop_test.cpp'),
                '-o',
                str(binary),
            ],
            check=True,
            capture_output=True,
        )
        result = subprocess.run([str(binary)], capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_monitor_attachment_geometry_follows_rendered_curved_edges(self):
        binary = self.base / 'monitor-surface-test'
        flags = subprocess.check_output(['pkg-config', '--cflags', '--libs', 'Qt6Core'], text=True).split()
        subprocess.run(
            [
                'g++',
                '-std=c++17',
                '-fPIC',
                '-Wall',
                '-Werror',
                '-I' + HEADERS,
                str(ROOT / 'tests/monitor_surface_test.cpp'),
                *flags,
                '-o',
                str(binary),
            ],
            check=True,
            capture_output=True,
        )
        result = subprocess.run([str(binary)], capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_actual_frame_panel_edge_drop_and_drag_away(self):
        binary = self.base / 'monitor-drag-test'
        definitions = [
            f'-D{macro}={self.method_index(interface, method)}'
            for macro, interface, method in (
                ('SYSTEM_POSES', 'IVRSystem', 'GetDeviceToAbsoluteTrackingPose'),
                ('SYSTEM_CLASS', 'IVRSystem', 'GetTrackedDeviceClass'),
                ('SYSTEM_ROLE', 'IVRSystem', 'GetTrackedDeviceIndexForControllerRole'),
                ('SYSTEM_MODEL', 'IVRSystem', 'GetStringTrackedDeviceProperty'),
                ('SYSTEM_AXIS', 'IVRSystem', 'GetInt32TrackedDeviceProperty'),
                ('OVERLAY_FLAG', 'IVROverlay', 'SetOverlayFlag'),
                ('OVERLAY_WIDTH', 'IVROverlay', 'SetOverlayWidthInMeters'),
                ('OVERLAY_CURVE', 'IVROverlay', 'SetOverlayCurvature'),
                ('OVERLAY_TRANSFORM', 'IVROverlay', 'SetOverlayTransformAbsolute'),
                ('SYSTEM_STATE', 'IVRSystem', 'GetControllerState'),
                ('OVERLAY_FIND', 'IVROverlay', 'FindOverlay'),
                ('OVERLAY_VISIBLE', 'IVROverlay', 'IsOverlayVisible'),
                ('OVERLAY_KEY', 'IVROverlay', 'GetOverlayKey'),
                ('OVERLAY_SCALE', 'IVROverlay', 'GetOverlayMouseScale'),
                ('OVERLAY_COORDS', 'IVROverlay', 'GetTransformForOverlayCoordinates'),
                ('OVERLAY_HIT', 'IVROverlay', 'ComputeOverlayIntersection'),
            )
        ]
        flags = subprocess.check_output(
            ['pkg-config', '--cflags', '--libs', 'Qt6WebEngineWidgets', 'Qt6Svg', 'vulkan'], text=True
        ).split()
        subprocess.run(
            [
                'g++',
                '-std=c++17',
                '-O0',
                '-fPIC',
                '-ffunction-sections',
                '-fdata-sections',
                '-I' + HEADERS,
                *definitions,
                str(ROOT / 'tests/monitor_drag_test.cpp'),
                *flags,
                '-Wl,--gc-sections',
                '-o',
                str(binary),
            ],
            check=True,
            capture_output=True,
        )
        result = subprocess.run([str(binary)], capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def _check_screens_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            fake_bin = base / 'bin'
            fake_bin.mkdir()
            log = base / 'forbidden.log'
            for command in ('systemctl', 'steam', 'kill'):
                executable = fake_bin / command
                executable.write_text('#!/bin/sh\necho forbidden >> "$FRAMEWORK_TEST_FORBIDDEN_LOG"\nexit 99\n')
                executable.chmod(0o755)
            dest = base / 'data/framework-pc'
            (dest / 'native').mkdir(parents=True)
            target = dest / 'native/framework_screens'
            target.write_bytes(b'old helper inode')
            library = os.environ.get(
                'FRAMEWORK_OPENVR_LIB', str(Path.home() / '.local/share/Steam/steamapps/common/SteamVR/bin/linux64')
            )
            env = os.environ.copy()
            env.update(
                {
                    'HOME': str(base),
                    'XDG_DATA_HOME': str(base / 'data'),
                    'XDG_CONFIG_HOME': str(base / 'config'),
                    'FRAMEWORK_OPENVR_HEADERS': HEADERS,
                    'FRAMEWORK_OPENVR_LIB': library,
                    'FRAMEWORK_TEST_FORBIDDEN_LOG': str(log),
                    'PATH': str(fake_bin) + os.pathsep + env.get('PATH', ''),
                }
            )
            with target.open('rb') as old_inode:
                result = subprocess.run(
                    ['bash', str(ROOT / 'pc/install-screens.sh')], env=env, capture_output=True, text=True, timeout=30
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(old_inode.read(), b'old helper inode')
            self.assertTrue(target.read_bytes().startswith(b'\x7fELF'))
            self.assertEqual((dest / 'screensctl.py').read_bytes(), (ROOT / 'pc/screensctl.py').read_bytes())
            self.assertEqual((dest / 'framework_gui.py').read_bytes(), (ROOT / 'pc/framework_gui.py').read_bytes())
            for source in ('pc/hostos.py', 'pc/selfsigned.py', 'pc/frame_install.py', 'framework/release_files.py'):
                self.assertEqual((dest / Path(source).name).read_bytes(), (ROOT / source).read_bytes())
            for part in (ROOT / 'pc/pc_gui').glob('*.py'):
                self.assertEqual((dest / 'pc_gui' / part.name).read_bytes(), part.read_bytes())
            for source in (ROOT / 'pc/input').glob('*.json'):
                self.assertEqual((dest / 'native/input-r18' / source.name).read_bytes(), source.read_bytes())
            self.assertFalse(log.exists())
            self.assertFalse((base / 'config/framework-pc/screens.json').exists())
            self.assertFalse((dest / 'framework_screens.vrmanifest').exists())

    def test_disabled_and_manual_launch_never_initialize_openvr(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            env, config = self.environment(base)
            for value in (None, {**screens.DEFAULTS, 'enabled': False}):
                if value:
                    screens.atomic_json(config, value)
                result = subprocess.run([NATIVE, '--steamvr'], env=env, capture_output=True, timeout=5)
                self.assertEqual(result.returncode, 0, result.stderr)
            screens.atomic_json(config, {**screens.DEFAULTS, 'enabled': True})
            result = subprocess.run([NATIVE], env=env, capture_output=True, timeout=5)
            self.assertEqual(result.returncode, 2)
            self.assertFalse((base / 'vr.log').exists())

    def test_failed_overlay_status_disable_and_sigterm_keep_connection_until_quit(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            env, config = self.environment(base)
            screens.atomic_json(config, {**screens.DEFAULTS, 'enabled': True})
            process = subprocess.Popen([NATIVE, '--steamvr'], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

            def query():
                with patch.dict(os.environ, env):
                    return screens.status()

            try:
                deadline = time.monotonic() + 5
                report = {}
                while time.monotonic() < deadline:
                    report = query()
                    if report.get('connected'):
                        break
                    if process.poll() is not None:
                        break
                    time.sleep(0.05)
                self.assertTrue(
                    report.get('connected'), process.communicate(timeout=1) if process.poll() is not None else report
                )
                self.assertIn('create monitor overlay', report['error'])
                self.assertEqual((base / 'vr.log').read_text().splitlines(), ['init', 'overlay-failure'])
                screens.atomic_json(config, screens.DEFAULTS)
                process.send_signal(signal.SIGTERM)
                deadline = time.monotonic() + 3
                while query().get('enabled') and time.monotonic() < deadline:
                    time.sleep(0.1)
                self.assertFalse(query()['enabled'])
                self.assertIsNone(process.poll())
                self.assertNotIn('shutdown', (base / 'vr.log').read_text())
                (base / 'quit').touch()
                stdout, stderr = process.communicate(timeout=5)
                self.assertEqual(process.returncode, 0, (stdout, stderr))
                self.assertEqual(
                    (base / 'vr.log').read_text().splitlines(), ['init', 'overlay-failure', 'quit', 'ack', 'shutdown']
                )
            finally:
                if process.poll() is None:
                    (base / 'quit').touch()
                    try:
                        process.communicate(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.communicate()

    @unittest.skipUnless(shutil.which('dbus-daemon') and shutil.which('pkg-config'), 'needs session-bus test tools')
    def test_multiple_streams_controls_layout_restart_and_game_launch(self):
        for mode in ('id', 'mapping', 'empty-id', 'duplicate-id', 'position', 'area', 'workspace', 'virtual'):
            with self.subTest(identity=mode):
                self._exercise_multiple_streams(mode)

    def test_live_120fps_increase_and_headset_rate_change_without_reconnecting(self):
        self._exercise_multiple_streams('id', high_rate=True)

    def test_eight_displays_share_one_openvr_connection_and_restore_layout(self):
        self._exercise_multiple_streams('virtual', additional=True)

    def test_cancelled_additional_virtual_display_keeps_existing_monitors_connected(self):
        self._exercise_multiple_streams('virtual', additional='cancel')

    def test_remote_desktop_permissions_use_the_same_capture_sessions(self):
        self._exercise_multiple_streams('virtual', remote=True)

    def test_three_3440x1440_monitors_share_device_and_survive_pause_resume(self):
        self._exercise_multiple_streams('virtual', ultrawide=True)

    def test_remove_and_add_reuses_overlays_and_keeps_one_connection(self):
        self._exercise_multiple_streams('virtual', removal=True)

    def test_dashboard_keeps_pictures_capture_and_monitor_controls_available(self):
        self._exercise_multiple_streams('id', dashboard=True)

    def _exercise_multiple_streams(
        self,
        identity_mode,
        additional=False,
        dashboard=False,
        remote=False,
        removal=False,
        ultrawide=False,
        high_rate=False,
    ):
        flags = subprocess.check_output(['pkg-config', '--cflags', '--libs', 'gio-unix-2.0'], text=True).split()
        fixture = self.base / 'multi-portal'
        subprocess.run(
            ['g++', '-std=c++17', str(ROOT / 'tests/screens_portal_fixture.cpp'), *flags, '-o', str(fixture)],
            check=True,
            capture_output=True,
        )
        flags = subprocess.check_output(['pkg-config', '--cflags', '--libs', 'libpipewire-0.3'], text=True).split()
        pw = self.base / 'fake-pw.so'
        subprocess.run(
            [
                'g++',
                '-shared',
                '-fPIC',
                '-std=c++17',
                str(ROOT / 'tests/screens_pipewire_fixture.cpp'),
                *flags,
                '-o',
                str(pw),
            ],
            check=True,
            capture_output=True,
        )
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            env, config = self.environment(base)
            env.update(
                {
                    'FRAMEWORK_TEST_CREATE_OVERLAY': '1',
                    'FRAMEWORK_TEST_MULTI_PORTAL': '1',
                    'FRAMEWORK_TEST_SOURCE_IDENTITY': identity_mode,
                    'FRAMEWORK_TEST_PORTAL_LOG': str(base / 'portal.log'),
                    'FRAMEWORK_TEST_PW_LOG': str(base / 'pw.log'),
                    'FRAMEWORK_TEST_VR_SCENE': str(base / 'scene'),
                    'FRAMEWORK_TEST_LOCK_CLICK': str(base / 'lock-click'),
                    'LD_PRELOAD': f'{self.library}:{pw}',
                }
            )
            if high_rate:
                env.update(FRAMEWORK_TEST_HMD_HZ='120', FRAMEWORK_TEST_HMD_144=str(base / 'hmd-144'))
            if additional == 'cancel':
                env['FRAMEWORK_TEST_CANCEL_EXTRA'] = '1'
            if dashboard:
                env['FRAMEWORK_TEST_DASHBOARD'] = str(base / 'dashboard')
            if ultrawide:
                env['FRAMEWORK_TEST_ULTRAWIDE'] = '1'
                config.parent.mkdir(parents=True, exist_ok=True)
                screens.atomic_json(
                    config.parent / 'screens_resolutions.json',
                    {'display-b': [3440, 1440], 'managed-virtual:1': [3440, 1440]},
                )
            if removal:
                env['FRAMEWORK_TEST_REMOVE_REUSE'] = '1'
            if remote:
                env['FRAMEWORK_TEST_REMOTE_DESKTOP'] = '1'
                config.parent.mkdir(parents=True, exist_ok=True)
                (config.parent / 'screens_input_token').write_text('old-pointer-only-token')
                screens.atomic_json(
                    config.parent / 'screens_input_token_meta.json',
                    {'multiple': True, 'selection_revision': 0, 'virtual_slot': '', 'input_devices': 2},
                )
            screens.atomic_json(config, {**screens.DEFAULTS, 'enabled': True, 'x': 0.4, 'width': 2.4})
            daemon = subprocess.Popen(
                ['dbus-daemon', '--session', '--nofork', '--print-address=1'],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            portal = process = None
            wanted_screens = 2
            try:
                self.assertTrue(select.select([daemon.stdout], [], [], 3)[0])
                env['DBUS_SESSION_BUS_ADDRESS'] = daemon.stdout.readline().decode().strip()

                def wait_for(predicate):
                    deadline = time.monotonic() + 6
                    report = {}
                    with patch.dict(os.environ, env):
                        while time.monotonic() < deadline:
                            self.assertIsNone(process.poll(), 'native helper exited')
                            report = screens.status()
                            if predicate(report):
                                return report
                            time.sleep(0.05)
                    self.fail('Timed out waiting for multi-monitor status: ' + json.dumps(report))

                def by_id(report):
                    return {item['id']: item for item in report['screens']}

                def change(action, **kwargs):
                    with patch.dict(os.environ, env):
                        return screens.configure(action, **kwargs)

                def start():
                    nonlocal portal, process
                    (base / 'portal.log').unlink(missing_ok=True)
                    portal = subprocess.Popen([str(fixture)], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                    deadline = time.monotonic() + 3
                    while not (base / 'portal.log').exists() and time.monotonic() < deadline:
                        time.sleep(0.05)
                    self.assertTrue((base / 'portal.log').exists())
                    process = subprocess.Popen(
                        [NATIVE, '--steamvr'], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE
                    )
                    return wait_for(
                        lambda r: (
                            len(r.get('screens', [])) == wanted_screens
                            and all(s['frames_submitted'] > 0 and s['visible'] for s in r['screens'])
                        )
                    )

                def stop():
                    nonlocal process, portal
                    (base / 'quit').touch()
                    out, err = process.communicate(timeout=6)
                    self.assertEqual(process.returncode, 0, (out, err))
                    process = None
                    portal.terminate()
                    portal.communicate(timeout=3)
                    portal = None

                report = start()
                if high_rate:
                    pid = report['pid']
                    change('set', screen='monitor-0', settings={'fps': 120})
                    change('set', screen='monitor-1', settings={'fps': 120})
                    report = wait_for(
                        lambda r: by_id(r)['monitor-0']['fps_cap'] == 120 and by_id(r)['monitor-1']['fps_cap'] == 15
                    )
                    self.assertEqual(report['pid'], pid)
                    deadline = time.monotonic() + 3
                    while 'fps-120' not in (base / 'pw.log').read_text() and time.monotonic() < deadline:
                        time.sleep(0.05)
                    self.assertIn('fps-120', (base / 'pw.log').read_text())
                    change('set', screen='monitor-0', settings={'fps': 144})
                    wait_for(lambda r: by_id(r)['monitor-0']['fps_cap'] == 120)
                    (base / 'hmd-144').touch()
                    report = wait_for(lambda r: by_id(r)['monitor-0']['fps_cap'] == 144)
                    self.assertEqual(report['pid'], pid)
                    self.assertEqual((base / 'vr.log').read_text().splitlines().count('init'), 1)
                    change('set', screen='monitor-0', settings={'fps': 0})
                    change('set', screen='monitor-1', settings={'fps': 0})
                if ultrawide:
                    change('virtual_add')
                    report = wait_for(
                        lambda r: (
                            len(r['screens']) == 3
                            and all(s['visible'] and s['width'] == 3440 and s['height'] == 1440 for s in r['screens'])
                        )
                    )
                    self.assertEqual([s['kind'] for s in report['screens']], ['physical', 'virtual', 'virtual'])
                    self.assertTrue(report['compositor_guard']['active'])
                    pid = report['pid']
                    for _ in range(5):
                        change('pause')
                        wait_for(lambda r: not r['wanted'])
                        change('resume')
                        report = wait_for(
                            lambda r: all(s['visible'] and s['phase'] == 'capturing' for s in r['screens'])
                        )
                    self.assertEqual(report['pid'], pid)
                    self.assertTrue(all(s['texture'] == 'vulkan-shm' for s in report['screens']))
                    log = (base / 'vr.log').read_text().splitlines()
                    self.assertEqual(log.count('init'), 1)
                    self.assertLess(log.index('floor-reflections-disabled'), log.index('texture-a'))
                    stop()
                    return
                if remote:
                    self.assertTrue(report['input']['desktop_control'])
                    self.assertTrue(report['input']['desktop_keyboard'])
                    with patch.dict(os.environ, env):
                        self.assertTrue(screens.request({'action': 'keyboard', 'text': 'aé'})['ok'])
                        self.assertTrue(screens.request({'action': 'keyboard', 'key': 'Enter'})['ok'])
                        with self.assertRaises(ValueError):
                            screens.request({'action': 'keyboard', 'key': 'arbitrary'})
                    deadline = time.monotonic() + 2
                    while (
                        'NotifyKeyboardKeysym' not in (base / 'portal.log').read_text() and time.monotonic() < deadline
                    ):
                        time.sleep(0.01)
                    self.assertIn('NotifyKeyboardKeysym', (base / 'portal.log').read_text())
                    self.assertTrue(all(s['desktop_control'] for s in report['screens'] if s['kind'] == 'physical'))
                    self.assertTrue(
                        all(
                            not s['desktop_control'] and s['input_error']
                            for s in report['screens']
                            if s['kind'] == 'virtual'
                        )
                    )
                    portal_log = (base / 'portal.log').read_text()
                    self.assertIn('SelectDevices types=3', portal_log)
                    self.assertNotIn(
                        'restore-requested',
                        portal_log,
                        'pointer-only permission must be renewed before desktop keyboard use',
                    )
                    self.assertIn('RemoteDesktop.Start', portal_log)
                    self.assertIn('persist=0', portal_log)
                    attachment_request = {
                        'action': 'attachments',
                        'runtime_session_id': report['docking']['runtime_session_id'],
                        'space_revision': report['docking']['space_revision'],
                        'attachments': [{'screen': 'monitor-0', 'kind': 'panel', 'side': 'right', 'extent': 0.63}],
                    }
                    with patch.dict(os.environ, env):
                        positioned = screens.request(attachment_request)
                        self.assertAlmostEqual(
                            by_id(positioned)['monitor-0']['controls']['right_extent'], 0.63, places=5
                        )
                        with self.assertRaisesRegex(ValueError, 'origin changed'):
                            screens.request(
                                {**attachment_request, 'space_revision': attachment_request['space_revision'] + 1}
                            )
                        physical = {
                            'frame_session': 'frame-session',
                            'sample_id': 1,
                            'pc_clock_ms': positioned['controller_input']['clock_ms'],
                            'hands': {'left': {'known': False, 'grip': False}, 'right': {'known': True, 'grip': True}},
                        }
                        screens.request({**attachment_request, 'controller_input': physical})
                        relayed = wait_for(lambda r: r['controller_input']['hands'][1]['headset_grip'])
                        self.assertFalse(relayed['controller_input']['hands'][1]['grip'])
                        wait_for(lambda r: not r['controller_input']['hands'][1]['headset_known'])
                        screens.request({**attachment_request, 'attachments': []})
                    change('set', screen='monitor-0', settings={'pitch': 70, 'roll': 15})
                    report = wait_for(
                        lambda r: by_id(r)['monitor-0'].get('pitch') == 70 and by_id(r)['monitor-0'].get('roll') == 15
                    )
                    self.assertLess(
                        next(t for t in report['docking']['targets'] if t['id'] == 'monitor-0')['pose'][1][2], -0.9
                    )
                    saved_bytes = config.read_bytes()
                    helper_pid = report['pid']
                    change('pause')
                    report = wait_for(
                        lambda r: (
                            not r['streaming']
                            and all(
                                not s['wanted'] and not s['visible'] and s['phase'] == 'paused' for s in r['screens']
                            )
                        )
                    )
                    time.sleep(0.2)
                    stopped = report['frames_submitted']
                    time.sleep(0.2)
                    self.assertEqual(wait_for(lambda r: not r['wanted'])['frames_submitted'], stopped)
                    self.assertEqual(config.read_bytes(), saved_bytes)
                    change('resume')
                    report = wait_for(
                        lambda r: r['streaming'] and all(s['visible'] and s['wanted'] for s in r['screens'])
                    )
                    self.assertEqual(report['pid'], helper_pid)
                    self.assertEqual((base / 'vr.log').read_text().splitlines().count('init'), 1)
                    (base / 'pw.log').write_text('')  # later assertions concern individual monitor hides
                if dashboard:
                    change('lock', value=False)
                    wait_for(
                        lambda r: (
                            all(not s['locked'] for s in r['screens'])
                            and all(f'show-{h}' in (base / 'vr.log').read_text().splitlines() for h in range(1, 17))
                        )
                    )
                    # A floating padlock click without a source index still
                    # toggles just this monitor and persists its choice.
                    (base / 'lock-click').write_text('1')
                    wait_for(lambda r: by_id(r)['monitor-0']['locked'] and not by_id(r)['monitor-1']['locked'])
                    self.assertTrue(screens.read_config(config)['screens'][0]['locked'])
                    time.sleep(0.3)
                    (base / 'lock-click').write_text('2')
                    wait_for(lambda r: not by_id(r)['monitor-0']['locked'])
                    (base / 'lock-click').unlink()  # A later helper restart must not replay the test click.
                    # Dashboard/passthrough retains both pictures and handles.
                    # This fixture has no tracked hands, so aim gating stays off.
                    pauses = (base / 'pw.log').read_text().count('pause ')
                    before = (base / 'vr.log').read_text().splitlines()
                    (base / 'dashboard').touch()
                    time.sleep(0.3)
                    report = wait_for(
                        lambda r: all(s['visible'] and s['wanted'] and s['phase'] == 'capturing' for s in r['screens'])
                    )
                    self.assertFalse(report['input']['laser_requested'])
                    after = (base / 'vr.log').read_text().splitlines()[len(before) :]
                    self.assertFalse(any(line.startswith('hide-') for line in after), after)
                    self.assertEqual((base / 'pw.log').read_text().count('pause '), pauses)
                    (base / 'dashboard').unlink()
                    wait_for(lambda r: all(s['visible'] and s['wanted'] for s in r['screens']))
                    # Pinning no longer changes Dashboard interaction eligibility.
                    change('set', screen='monitor-0', settings={'pinned': True})
                    self.assertTrue(screens.read_config(config)['pinned'])
                    time.sleep(0.6)  # Allow the settings poll to apply the pin.
                    (base / 'dashboard').touch()
                    report = wait_for(
                        lambda r: all(s['visible'] for s in r['screens']) and not r['input']['laser_requested']
                    )
                    self.assertFalse(report['input']['laser_requested'])
                    self.assertFalse(report['input']['dragging'])
                    self.assertFalse(any(s['input']['aimed'] for s in report['screens']))
                    (base / 'dashboard').unlink()
                    wait_for(lambda r: all(s['visible'] for s in r['screens']))
                    self.assertEqual((base / 'vr.log').read_text().splitlines().count('init'), 1)
                    change('set', screen='monitor-0', settings={'pinned': False})
                    report = wait_for(
                        lambda r: not by_id(r)['monitor-0']['visible'] and by_id(r)['monitor-1']['visible']
                    )
                    (base / 'dashboard').touch()
                    wait_for(lambda r: all(s['visible'] for s in r['screens']))
                    (base / 'dashboard').unlink()
                    wait_for(lambda r: not by_id(r)['monitor-0']['visible'])
                    change('set', screen='monitor-0', settings={'pinned': True})
                    change('lock', value=True)
                    report = wait_for(lambda r: all(s['locked'] and s['visible'] for s in r['screens']))
                    (base / 'pw.log').write_text('')  # Later checks inspect per-monitor pauses independently.
                self.assertEqual(report['error'], '')
                self.assertTrue(report['compositor_guard']['active'])
                self.assertIn('floor-reflections-disabled', (base / 'vr.log').read_text())
                self.assertEqual([s['id'] for s in report['screens']], ['monitor-0', 'monitor-1'])
                self.assertEqual([s['width'] for s in report['screens']], [2, 4])
                saved = screens.read_config(config)
                expected_sources = {
                    'position': ['desktop-position:0,0', 'desktop-position:2,0'],
                    'area': ['desktop-area:2x2', 'desktop-area:4x2'],
                    'workspace': ['display-a', 'desktop-area:4x2'],
                }.get(identity_mode, ['display-a', 'display-b'])
                self.assertEqual([s['source_id'] for s in saved['screens']], expected_sources)
                self.assertAlmostEqual(saved['screens'][0]['x'], 0.4)
                self.assertTrue(all(s['locked'] for s in report['screens']))
                self.assertEqual(len(report['docking']['targets']), 2)
                expected_kinds = ['physical', 'virtual' if identity_mode == 'virtual' else 'physical']
                self.assertEqual([s['kind'] for s in report['screens']], expected_kinds)
                self.assertEqual([t['kind'] for t in report['docking']['targets']], expected_kinds)
                self.assertEqual(
                    [s['source_type'] for s in report['capture_sources']],
                    [1, 4] if identity_mode == 'virtual' else [1, 1],
                )
                self.assertIn('texture-a', (base / 'vr.log').read_text())
                self.assertIn('texture-b', (base / 'vr.log').read_text())
                # Isolated unlock: unlocking B must leave A placement-locked.
                change('lock', screen='monitor-1', value=False)
                wait_for(lambda r: by_id(r)['monitor-0']['locked'] and not by_id(r)['monitor-1']['locked'])
                change('lock', value=True)
                wait_for(lambda r: all(s['locked'] for s in r['screens']))
                # Hiding A pauses only its PipeWire node and releases its input.
                change('hide', screen='monitor-0')
                report = wait_for(lambda r: by_id(r)['monitor-0']['phase'] == 'paused')
                self.assertFalse(by_id(report)['monitor-0']['visible'])
                self.assertTrue(by_id(report)['monitor-1']['visible'])
                self.assertEqual(by_id(report)['monitor-0']['input']['requested_mode'], 'none')
                self.assertIn('pause 10', (base / 'pw.log').read_text())
                self.assertNotIn('pause 20', (base / 'pw.log').read_text())
                change('scale', screen='monitor-1', value=0.5)
                report = wait_for(lambda r: abs(by_id(r)['monitor-1']['width_m'] - 1.2) < 0.001)
                target = next(t for t in report['docking']['targets'] if t['id'] == 'monitor-1')
                self.assertAlmostEqual(target['height_m'], 0.6, places=5)
                change('set', screen='monitor-1', settings={'curvature': 0.15})
                report = wait_for(lambda r: abs(by_id(r)['monitor-1']['curvature'] - 0.15) < 0.001)
                curved = next(t for t in report['docking']['targets'] if t['id'] == 'monitor-1')
                self.assertEqual(curved['attachment_support'], 'cylinder-v1')
                self.assertIn('curvature-set', (base / 'vr.log').read_text())
                change('set', screen='monitor-1', settings={'curvature': 0})
                report = wait_for(lambda r: by_id(r)['monitor-1']['curvature'] == 0)
                # Launching a game must neither recenter nor reset any geometry.
                layout = report['docking']['targets']
                (base / 'scene').touch()
                time.sleep(0.15)
                report = wait_for(lambda r: len(r['docking']['targets']) == 2)
                self.assertEqual(report['docking']['targets'], layout)
                change('show', screen='monitor-0')
                wait_for(lambda r: by_id(r)['monitor-0']['frames_submitted'] >= 2 and by_id(r)['monitor-0']['visible'])
                change('hide')
                wait_for(lambda r: not r['wanted'])
                change('show')
                report = wait_for(lambda r: all(s['visible'] for s in r['screens']))
                if remote:
                    before_links = screens.read_config(config)
                    change('lock', value=False)
                    change(
                        'set',
                        screen='monitor-0',
                        settings={
                            'x': 0,
                            'y': 1.4,
                            'z': -1.5,
                            'yaw': 0,
                            'pitch': 0,
                            'roll': 0,
                            'width': 2,
                            'curvature': 0,
                        },
                    )
                    change(
                        'set',
                        screen='monitor-1',
                        settings={
                            'x': 2.1,
                            'y': 1.4,
                            'z': -1.5,
                            'yaw': 0,
                            'pitch': 0,
                            'roll': 0,
                            'width': 2,
                            'curvature': 0,
                        },
                    )
                    wait_for(lambda r: by_id(r)['monitor-0'].get('link_candidate') == 'monitor-1')
                    change('link', screen='monitor-0')
                    report = wait_for(lambda r: by_id(r)['monitor-0']['linked_right'] == 'monitor-1')
                    self.assertEqual(sum(s.get('group_header', False) for s in report['screens']), 1)
                    change('set', screen='monitor-0', settings={'curvature': 0.12})
                    wait_for(lambda r: all(abs(s['curvature'] - 0.12) < 0.001 for s in r['screens']))
                    change('scale', screen='monitor-0', value=0.75)
                    wait_for(lambda r: all(abs(s['width_m'] - 1.5) < 0.001 for s in r['screens']))
                    change('lock', screen='monitor-0', value=True)
                    wait_for(lambda r: all(s['locked'] for s in r['screens']))
                    change('unlink', screen='monitor-0')
                    report = wait_for(lambda r: not any(s['linked_left'] or s['linked_right'] for s in r['screens']))
                    self.assertEqual(sum(s.get('group_header', False) for s in report['screens']), 2)
                    screens.atomic_json(config, before_links)
                    report = wait_for(
                        lambda r: all(
                            abs(s['width_m'] - next(n['width'] for n in before_links['screens'] if n['id'] == s['id']))
                            < 0.001
                            and s['locked']
                            for s in r['screens']
                        )
                    )
                if removal:
                    change('virtual_add')
                    report = wait_for(lambda r: len(r['screens']) == 3 and all(s['visible'] for s in r['screens']))
                    created = (base / 'vr.log').read_text().splitlines().count('overlay-created')
                    with patch.dict(os.environ, env):
                        with self.assertRaisesRegex(ValueError, 'Confirm'):
                            screens.request({'action': 'remove', 'screen': 'monitor-2'})
                        with self.assertRaisesRegex(ValueError, 'Confirm'):
                            screens.configure('remove', screen='monitor-2')
                    self.assertEqual(len(screens.read_config(config)['screens']), 3)
                    for _ in range(3):
                        change('remove', screen='monitor-2', value=True)
                        report = wait_for(lambda r: len(r['screens']) == 2)
                        self.assertNotIn('monitor-2', by_id(report))
                        self.assertEqual(len(screens.read_config(config)['screens']), 2)
                        change('virtual_add')
                        report = wait_for(lambda r: len(r['screens']) == 3 and all(s['visible'] for s in r['screens']))
                        self.assertEqual((base / 'vr.log').read_text().splitlines().count('overlay-created'), created)
                        self.assertEqual((base / 'vr.log').read_text().splitlines().count('init'), 1)
                    # Removing the primary display does not close its sibling stream.
                    change('remove', screen='monitor-0', value=True)
                    report = wait_for(lambda r: len(r['screens']) == 2 and all(s['visible'] for s in r['screens']))
                    self.assertNotIn('monitor-0', by_id(report))
                    change('virtual_add')
                    report = wait_for(lambda r: len(r['screens']) == 3 and all(s['visible'] for s in r['screens']))
                    self.assertEqual(by_id(report)['monitor-0']['kind'], 'virtual')
                    self.assertEqual((base / 'vr.log').read_text().splitlines().count('overlay-created'), created)
                    for identity in list(by_id(report)):
                        change('remove', screen=identity, value=True)
                    report = wait_for(lambda r: not r['screens'])
                    self.assertFalse(screens.read_config(config)['screens'])
                    change('virtual_add')
                    report = wait_for(lambda r: len(r['screens']) == 1 and r['screens'][0]['visible'])
                    self.assertEqual((base / 'vr.log').read_text().splitlines().count('overlay-created'), created)
                    self.assertEqual((base / 'vr.log').read_text().splitlines().count('init'), 1)
                    # A removed virtual monitor's portal session (its desktop output) stays while SteamVR
                    # runs: SteamVR's compositor exits if an output vanishes under it (PortalParking).
                    self.assertNotIn('Close ', (base / 'portal.log').read_text())
                    stop()
                    self.assertGreaterEqual((base / 'portal.log').read_text().count('Close '), 3)
                    self.assertIn('destroy 10', (base / 'pw.log').read_text())
                    return
                if additional == 'cancel':
                    change('virtual_add')
                    report = wait_for(lambda r: any(s['error'] for s in r.get('virtual_sessions', [])))
                    self.assertEqual(len(report['screens']), 2)
                    self.assertTrue(all(s['visible'] and not s['error'] for s in report['screens']))
                    self.assertEqual((base / 'vr.log').read_text().splitlines().count('init'), 1)
                elif additional:
                    for count in range(3, 9):
                        change('virtual_add')
                        wanted_screens = count
                        report = wait_for(
                            lambda r: len(r.get('screens', [])) == count and all(s['visible'] for s in r['screens'])
                        )
                    self.assertEqual(sum(s['kind'] == 'virtual' for s in report['screens']), 7)
                    self.assertEqual(len(report['virtual_sessions']), 6)
                    self.assertTrue(all(not s['error'] for s in report['virtual_sessions']))
                    self.assertEqual((base / 'vr.log').read_text().splitlines().count('init'), 1)
                    with self.assertRaisesRegex(ValueError, 'eight displays'):
                        change('virtual_add')
                expected = {t['id']: t for t in report['docking']['targets']}
                session_id = report['docking']['runtime_session_id']
                stop()
                # Same monitor identities, reversed portal/node order, new VR session.
                (base / 'quit').unlink()
                env['FRAMEWORK_TEST_REVERSE_SOURCES'] = '1'
                report = start()
                self.assertEqual([s['id'] for s in report['screens']][:2], ['monitor-1', 'monitor-0'])
                self.assertNotEqual(session_id, report['docking']['runtime_session_id'])
                self.assertEqual({t['id']: t for t in report['docking']['targets']}, expected)
                self.assertTrue(all(s['locked'] for s in report['screens']))
                self.assertIn('restore-requested', (base / 'portal.log').read_text())
                change('select')
                wait_for(lambda r: r['selection_pending'])
                self.assertEqual((base / 'vr.log').read_text().splitlines().count('shutdown'), 1)
                stop()
                log = (base / 'vr.log').read_text().splitlines()
                self.assertEqual(log.count('init'), 2)
                self.assertEqual(log.count('shutdown'), 2)
                self.assertEqual(log.count('scene-changed'), 2)
                # Each session destroys every overlay it created before OpenVR shuts down: SteamVR's
                # client frees its image copies on the helper's Vulkan device, which must still exist.
                second = log[log.index('shutdown') + 1 :]
                self.assertEqual(second.count('destroy'), second.count('overlay-created'))
                self.assertGreater(second.count('destroy'), 0)
                self.assertLess(max(i for i, item in enumerate(second) if item == 'destroy'), second.index('shutdown'))
                # Monitors and handles are laser targets, but nothing aimed, so the laser never took input.
                self.assertIn('input-mouse', log)
            finally:
                if process and process.poll() is None:
                    (base / 'quit').touch()
                    try:
                        process.communicate(timeout=6)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.communicate()
                if portal:
                    portal.terminate()
                    portal.communicate(timeout=3)
                daemon.terminate()
                daemon.communicate(timeout=3)

    @unittest.skipUnless(shutil.which('dbus-daemon') and shutil.which('pkg-config'), 'needs session-bus test tools')
    def test_another_playspace_brings_saved_monitors_into_view_and_the_same_one_keeps_them(self):
        flags = subprocess.check_output(['pkg-config', '--cflags', '--libs', 'gio-unix-2.0'], text=True).split()
        fixture = self.base / 'portal-fixture'
        subprocess.run(
            ['g++', '-std=c++17', str(ROOT / 'tests/screens_portal_fixture.cpp'), *flags, '-o', str(fixture)],
            check=True,
            capture_output=True,
        )
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            env, config = self.environment(base)
            behind = {
                'id': 'monitor-0',
                'source_id': 'display-a',
                'visible': True,
                'locked': False,
                'width': 2.0,
                'x': 0.0,
                'y': 1.4,
                'z': 3.0,
                'yaw': 180.0,
            }
            screens.atomic_json(config, {**screens.DEFAULTS, 'enabled': True, 'screens': [behind]})
            space = config.parent / 'screens_space.json'
            space.write_text(json.dumps({'schema_version': 1, 'universe': '7', 'origin': [0, 0, 0]}))
            (base / 'head').write_text('1 1.7 -1 90')
            (base / 'universe').write_text('8')
            env.update(
                {
                    'FRAMEWORK_TEST_CREATE_OVERLAY': '1',
                    'FRAMEWORK_TEST_PORTAL_LOG': str(base / 'portal.log'),
                    'FRAMEWORK_TEST_HMD_POSE': str(base / 'head'),
                    'FRAMEWORK_TEST_UNIVERSE_FILE': str(base / 'universe'),
                }
            )
            daemon = subprocess.Popen(
                ['dbus-daemon', '--session', '--nofork', '--print-address=1'],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            portal = process = None

            def wait_for(predicate, seconds=4):
                deadline = time.monotonic() + seconds
                report = {}
                with patch.dict(os.environ, env):
                    while time.monotonic() < deadline:
                        report = screens.status()
                        if predicate(report):
                            return report
                        time.sleep(0.05)
                self.fail('Timed out: ' + json.dumps(report))

            def saved():
                return json.loads(config.read_text())['screens'][0]

            try:
                self.assertTrue(select.select([daemon.stdout], [], [], 3)[0], 'test bus did not start')
                env['DBUS_SESSION_BUS_ADDRESS'] = daemon.stdout.readline().decode().strip()
                portal = subprocess.Popen([str(fixture)], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                deadline = time.monotonic() + 3
                while not (base / 'portal.log').exists() and time.monotonic() < deadline:
                    time.sleep(0.05)
                process = subprocess.Popen(
                    [NATIVE, '--steamvr'], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE
                )
                # Another universe: the monitor saved behind the old origin comes 1.5 m in front of
                # the wearer, facing them, raised with their eyes; the new playspace and viewer are kept.
                report = wait_for(lambda r: r.get('placement', {}).get('carried') == 1)
                self.assertTrue(report['placement']['playspace_checked'])
                monitor = saved()
                self.assertAlmostEqual(monitor['x'], -0.5, places=3)
                self.assertAlmostEqual(monitor['z'], -1.0, places=3)
                self.assertAlmostEqual(monitor['y'], 1.6, places=3)
                self.assertAlmostEqual(monitor['yaw'], 90.0, places=2)
                self.assertEqual(monitor['width'], 2.0)
                recorded = json.loads(space.read_text())
                self.assertEqual([entry['universe'] for entry in recorded['spaces']], ['8', '7'], 'the one left kept')
                self.assertEqual([round(v, 3) for v in recorded['spaces'][0]['viewer']], [1.0, 1.7, -1.0, 90.0])
                self.assertEqual([round(v, 3) for v in recorded['spaces'][1]['placements']['monitor-0'][:4]], [0.0, 1.4, 3.0, 180.0])
                # A reset in the same playspace (nothing moved) leaves the placement alone.
                (base / 'recenter').touch()
                wait_for(lambda r: r['docking']['space_revision'] == 1)
                time.sleep(0.3)
                self.assertEqual(wait_for(lambda r: r['placement']['playspace_checked'])['placement']['carried'], 1)
                self.assertEqual(saved(), monitor)
                # Bring In Front of Me: wherever the wearer now looks.
                (base / 'head').write_text('0 1.6 0 0')
                with patch.dict(os.environ, env):
                    screens.configure('center_view')
                monitor = saved()
                self.assertAlmostEqual(monitor['x'], 0.0, places=3)
                self.assertAlmostEqual(monitor['z'], -1.5, places=3)
                self.assertAlmostEqual(monitor['y'], 1.5, places=3)
                self.assertAlmostEqual(monitor['yaw'], 0.0, places=2)
                self.assertEqual(wait_for(lambda r: True)['placement']['carried'], 2)
                placed_here = saved()
                # Back in the first playspace: the monitor goes back to where it was there, not carried.
                (base / 'universe').write_text('7')
                wait_for(lambda r: r['placement']['restored'] == 1)
                self.assertEqual([round(saved()[k], 3) for k in ('x', 'y', 'z', 'yaw')], [0.0, 1.4, 3.0, 180.0])
                self.assertEqual(saved()['width'], 2.0)
                # And to the second again: where Bring In Front of Me put it there.
                (base / 'universe').write_text('8')
                report = wait_for(lambda r: r['placement']['restored'] == 2)
                self.assertEqual(report['placement']['carried'], 2, 'restored, never carried')
                for key in ('x', 'y', 'z', 'yaw'):
                    self.assertAlmostEqual(saved()[key], placed_here[key], places=3)
                (base / 'quit').touch()
                stdout, stderr = process.communicate(timeout=5)
                self.assertEqual(process.returncode, 0, (stdout, stderr))
                process = None
                self.assertEqual((base / 'vr.log').read_text().splitlines().count('init'), 1)
            finally:
                if process and process.poll() is None:
                    process.kill()
                    process.communicate()
                if portal:
                    portal.terminate()
                    portal.communicate(timeout=3)
                daemon.terminate()
                daemon.communicate(timeout=3)

    @unittest.skipUnless(shutil.which('dbus-daemon') and shutil.which('pkg-config'), 'needs session-bus test tools')
    def test_portal_selection_uses_supported_display_types_and_cancellation_retains_connection(self):
        for virtual_supported in (False, True):
            with self.subTest(virtual_supported=virtual_supported):
                self._exercise_cancelled_portal(virtual_supported)

    def _exercise_cancelled_portal(self, virtual_supported):
        flags = subprocess.check_output(['pkg-config', '--cflags', '--libs', 'gio-unix-2.0'], text=True).split()
        fixture = self.base / 'portal-fixture'
        subprocess.run(
            ['g++', '-std=c++17', str(ROOT / 'tests/screens_portal_fixture.cpp'), *flags, '-o', str(fixture)],
            check=True,
            capture_output=True,
        )
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            env, config = self.environment(base)
            if not virtual_supported:
                env['FRAMEWORK_TEST_MONITOR_ONLY_PORTAL'] = '1'
            screens.atomic_json(config, {**screens.DEFAULTS, 'enabled': True})
            daemon = subprocess.Popen(
                ['dbus-daemon', '--session', '--nofork', '--print-address=1'],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            portal = process = None
            try:
                self.assertTrue(select.select([daemon.stdout], [], [], 3)[0], 'test bus did not start')
                env['DBUS_SESSION_BUS_ADDRESS'] = daemon.stdout.readline().decode().strip()
                env['FRAMEWORK_TEST_CREATE_OVERLAY'] = '1'
                env['FRAMEWORK_TEST_QUIT_RELEASE_FAILURE'] = '1'
                env['FRAMEWORK_TEST_PORTAL_LOG'] = str(base / 'portal.log')
                portal = subprocess.Popen([str(fixture)], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                deadline = time.monotonic() + 3
                while not (base / 'portal.log').exists() and time.monotonic() < deadline:
                    time.sleep(0.05)
                self.assertTrue((base / 'portal.log').exists(), 'portal fixture did not acquire its bus name')
                process = subprocess.Popen(
                    [NATIVE, '--steamvr'], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE
                )
                deadline = time.monotonic() + 5
                report = {}
                with patch.dict(os.environ, env):
                    while time.monotonic() < deadline:
                        report = screens.status()
                        if report.get('phase') == 'error':
                            break
                        time.sleep(0.05)
                self.assertIn('selection cancelled', report.get('error', ''))
                self.assertEqual(report['input']['requested_mode'], 'none')
                self.assertFalse(report['input']['laser_requested'])
                self.assertEqual(report['docking']['coordinate_space'], 'steamvr.pc.standing')
                self.assertEqual(report['docking']['targets'], [])
                self.assertIn('input-none', (base / 'vr.log').read_text())
                self.assertIn('laser-disabled', (base / 'vr.log').read_text())
                self.assertEqual(report['docking']['space_revision'], 0)
                session = report['docking']['runtime_session_id']
                (base / 'recenter').touch()
                deadline = time.monotonic() + 2
                with patch.dict(os.environ, env):
                    while time.monotonic() < deadline:
                        updated = screens.status()
                        if updated['docking']['space_revision'] == 1:
                            break
                        time.sleep(0.05)
                self.assertEqual(updated['docking']['space_revision'], 1)
                self.assertEqual(updated['docking']['runtime_session_id'], session)
                portal_lines = (base / 'portal.log').read_text().splitlines()
                self.assertTrue(any(line.startswith('Register org.framework.Screens sender=') for line in portal_lines))
                self.assertEqual(
                    [line for line in portal_lines if not line.startswith('Register ')],
                    [
                        'ready',
                        'CreateSession',
                        f'SelectSources types={5 if virtual_supported else 1} multiple=1 persist=2',
                    ],
                )
                self.assertIsNone(process.poll())
                self.assertNotIn('shutdown', (base / 'vr.log').read_text())
                (base / 'quit').touch()
                stdout, stderr = process.communicate(timeout=5)
                self.assertEqual(process.returncode, 0, (stdout, stderr))
                log = (base / 'vr.log').read_text().splitlines()
                self.assertEqual(
                    [item for item in log if item in ('quit', 'ack', 'shutdown')], ['quit', 'ack', 'shutdown']
                )
                self.assertEqual(log.count('init'), 1)
                # A vanished overlay at Quit must not prevent acknowledgement/shutdown.
                self.assertLess(log.index('quit'), max(i for i, item in enumerate(log) if item == 'input-none'))
                self.assertLess(max(i for i, item in enumerate(log) if item == 'input-none'), log.index('ack'))
            finally:
                if process and process.poll() is None:
                    (base / 'quit').touch()
                    try:
                        process.communicate(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.communicate()
                if portal:
                    portal.terminate()
                    portal.communicate(timeout=3)
                daemon.terminate()
                daemon.communicate(timeout=3)


if __name__ == '__main__':
    unittest.main()
