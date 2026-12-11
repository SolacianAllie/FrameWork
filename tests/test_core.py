"""Local tests: persistence, validation, RPC, recovery, failure isolation."""
import asyncio
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from framework.config import Store, validate, default, MODULE_PAGES
from framework.server import FrameWork
from framework.cdp import WebSocket, local_discovery_url


class ConfigTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'subdir' / 'layout.json'

    def test_initial_and_reload(self):
        store = Store(self.path)
        self.assertEqual(store.state['schema'], 1)
        store.mutate(lambda state: state['modules']['dock_folders']['folders'].append(
            {'id': 'tools', 'name': 'My Tools', 'members': [{'key': 'label:knockthrough', 'label': 'Knockthrough'}]}))
        self.assertEqual(Store(self.path).state, store.state)
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)

    def test_legacy_pc_steam_uses_the_existing_library_identity(self):
        store = Store(self.path)
        store.mutate(lambda c: c['modules']['dock_folders']['root_members'].append({'key': 'stream:steam', 'label': 'Computer Steam'}))
        self.assertEqual(Store(self.path).state['modules']['dock_folders']['root_members'], [{'key': 'stream:library', 'label': 'PC Library'}])
        store.mutate(lambda c: c['modules']['dock_folders']['folders'][0]['members'].append({'key': 'stream:library', 'label': 'PC Library'}))
        saved = Store(self.path).state['modules']['dock_folders']
        self.assertEqual(saved['root_members'], [])
        self.assertEqual(saved['folders'][0]['members'][0]['key'], 'stream:library')

    def test_reject_invalid_and_atomic(self):
        store = Store(self.path)
        store.write(default())
        original = self.path.read_bytes()
        with self.assertRaises(ValueError):
            store.mutate(lambda state: state['modules']['dock_folders']['folders'].append(
                {'id': 'utilities', 'name': 'Duplicate', 'members': []}))
        self.assertEqual(original, self.path.read_bytes())

    def test_backup_on_corruption(self):
        store = Store(self.path)
        store.write(default())
        store.mutate(lambda s: s['modules']['dock_folders']['folders'][0].update(name='Tools'))
        self.path.write_text('{corrupted')
        recovered = Store(self.path)
        self.assertTrue(recovered.recovered)
        self.assertEqual(recovered.state['modules']['dock_folders']['folders'][0]['name'], 'Utilities')
        self.assertEqual(self.path.read_text(), '{corrupted')

    def test_invalid_members(self):
        base = default()
        base['modules']['dock_folders']['folders'][0]['members'] = [{'key': '', 'label': 'a'}]
        with self.assertRaises(ValueError):
            validate(base)

    def test_existing_layout_gains_empty_panel_without_losing_folders(self):
        legacy = default()
        del legacy['modules']['dock_folders']['root_members']
        del legacy['modules']['dock_folders']['sound_enabled']
        del legacy['modules']['cooling']
        self.path.parent.mkdir(parents=True)
        self.path.write_text(json.dumps(legacy))
        loaded = Store(self.path).state['modules']['dock_folders']
        self.assertEqual(loaded['root_members'], [])
        self.assertTrue(loaded['sound_enabled'])
        self.assertEqual(loaded['folders'][0]['id'], 'utilities')
        self.assertTrue(Store(self.path).state['modules']['cooling']['enabled'])

    def test_cooling_toggle_persists_and_rejects_invalid_values(self):
        store = Store(self.path)
        store.mutate(lambda state: state['modules']['cooling'].update(enabled=False))
        self.assertFalse(Store(self.path).state['modules']['cooling']['enabled'])
        with self.assertRaises(ValueError):
            store.mutate(lambda state: state['modules']['cooling'].update(enabled='off'))

    def test_sound_preference_persists_and_rejects_invalid_values(self):
        store = Store(self.path)
        self.assertTrue(store.state['modules']['dock_folders']['sound_enabled'])
        store.mutate(lambda state: state['modules']['dock_folders'].update(sound_enabled=False))
        self.assertFalse(Store(self.path).state['modules']['dock_folders']['sound_enabled'])
        with self.assertRaises(ValueError):
            store.mutate(lambda state: state['modules']['dock_folders'].update(sound_enabled='off'))

    def test_icon_size_persists_and_rejects_invalid_values(self):
        store = Store(self.path)
        self.assertEqual(store.state['modules']['dock_folders']['icon_size'], 'medium')
        store.mutate(lambda state: state['modules']['dock_folders'].update(icon_size='small'))
        self.assertEqual(Store(self.path).state['modules']['dock_folders']['icon_size'], 'small')
        with self.assertRaises(ValueError):
            store.mutate(lambda state: state['modules']['dock_folders'].update(icon_size='tiny'))

    def test_panel_and_folder_cannot_duplicate_an_app(self):
        base = default()
        member = {'key': 'overlay:aux', 'label': 'Aux'}
        base['modules']['dock_folders']['root_members'] = [member]
        base['modules']['dock_folders']['folders'][0]['members'] = [member]
        with self.assertRaises(ValueError):
            validate(base)

    def test_saved_consolidation_survives_restart_but_waits_for_the_menu(self):
        store = Store(self.path)
        store.mutate(lambda state: state['modules']['dock_folders'].update(hide_grouped_icons=True))
        app = FrameWork(Store(self.path))
        self.assertTrue(app.store.state['modules']['dock_folders']['hide_grouped_icons'])
        # Nothing is hidden until both the bar and a FrameWork menu are attached.
        self.assertIn('"hide_grouped_icons": false', app.bar_state_js())
        app.sessions = {'bar': object()}
        self.assertIn('"hide_grouped_icons": false', app.bar_state_js())
        app.sessions['main'] = object()
        self.assertIn('"hide_grouped_icons": true', app.bar_state_js())


class RPCTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.app = FrameWork(Store(Path(self.tmp.name) / 'config.json'))
        self.sent = []

        async def send(which, expr, require_truthy=False):
            self.sent.append((which, expr))
            return True
        self.app.send_js = send
        await self.app.rpc('bar', {'action': 'report', 'arg': {'candidates': [
            {'key': 'label:knockthrough', 'label': 'Knockthrough'},
            {'key': 'label:aux', 'label': 'Auxiliary Button'}]}})

    def fake_steamvr(self):
        """SteamVR's settings as a dict, behind the real allowlist."""
        from framework import vrsettings
        stored = {}

        def call(requests):
            out = []
            for section, key, _kind, value in requests:
                if value is not None:
                    stored[(section, key)] = value
                out.append({'value': stored.get((section, key))})
            return out
        self.app.appearance = vrsettings.Catalog(vrsettings.APPEARANCE_SETTINGS, call=call)
        stored[('steamvr', 'contentAwareRoomviewMonochromeTint')] = True
        return stored

    async def test_match_tint_to_theme_follows_the_theme_until_a_tint_is_picked(self):
        from framework.customization import THEMES, CLASSIC_COLORS, passthrough_hue
        stored = self.fake_steamvr()
        auto, hue = ('steamvr', 'contentAwareRoomviewMonochromeTint'), ('camera', 'monochromeTintHue')
        conf = lambda: self.app.store.state['modules']['customization']
        await self.app.rpc('main', {'action': 'set_theme_tint', 'arg': {'enabled': True}})
        self.assertTrue(conf()['passthrough_theme'])
        values = self.app.appearance.read()
        self.assertEqual((stored[auto], values['passthrough_hue']), (False, passthrough_hue(THEMES['classic']['colors'])))
        await self.app.rpc('main', {'action': 'set_theme', 'arg': {'theme': 'ember'}})
        self.assertEqual(stored[hue], passthrough_hue(THEMES['ember']['colors']))
        # Editing the theme's tint moves the room with it; a reset brings back the theme's own.
        colors = {**CLASSIC_COLORS, **THEMES['ember']['colors'], 'passthrough': '#00ff00'}
        state = await self.app.rpc('main', {'action': 'save_theme', 'arg': {'id': 'ember', 'name': 'Ember', 'colors': colors}})
        self.assertTrue(next(item for item in state['themes'] if item['id'] == 'ember')['edited'])
        self.assertEqual(stored[hue], 0.333)
        await self.app.rpc('main', {'action': 'reset_theme', 'arg': {'id': 'ember'}})
        self.assertEqual(stored[hue], passthrough_hue(THEMES['ember']['colors']))
        # SteamVR changed elsewhere (or was closed during a change): reading catches up.
        stored[hue] = 0.1
        reply = await self.app.rpc('main', {'action': 'appearance_status', 'arg': {}})
        self.assertEqual(reply['values']['passthrough_hue'], passthrough_hue(THEMES['ember']['colors']))
        # Picking a tint by hand turns matching off; theme changes then leave the room alone.
        await self.app.rpc('main', {'action': 'set_appearance', 'arg': {'changes': {'passthrough_hue': 0.5}}})
        self.assertFalse(conf()['passthrough_theme'])
        await self.app.rpc('main', {'action': 'set_theme', 'arg': {'theme': 'mint'}})
        self.assertEqual(stored[hue], 0.5)

    async def test_monitor_passthrough_mode_is_validated_and_preserves_theme(self):
        stored = self.fake_steamvr()
        await self.app.rpc('main', {'action': 'set_appearance', 'arg': {'changes': {'passthrough_style': 4}}})
        self.assertEqual(stored[('camera', 'roomViewStyle')], 4)
        for value in (-1, 5, True, 'opaque'):
            with self.assertRaises(ValueError):
                await self.app.rpc('main', {'action': 'set_appearance', 'arg': {'changes': {'passthrough_style': value}}})
        self.assertEqual(stored[('camera', 'roomViewStyle')], 4)
        # Monitors in passthrough: the camera at the room's edge (drawn over monitors past it) off,
        # and on again; it is SteamVR's own setting, read back as it is.
        reply = await self.app.rpc('main', {'action': 'set_appearance', 'arg': {'changes': {'passthrough_style': 4, 'passthrough_room_edge': False}}})
        self.assertIs(stored[('camera', 'enableCameraForCollisionBounds')], False)
        self.assertIs(reply['values']['passthrough_room_edge'], False)
        await self.app.rpc('main', {'action': 'set_appearance', 'arg': {'changes': {'passthrough_room_edge': True}}})
        self.assertIs(stored[('camera', 'enableCameraForCollisionBounds')], True)
        with self.assertRaises(ValueError):
            await self.app.rpc('main', {'action': 'set_appearance', 'arg': {'changes': {'passthrough_room_edge': 1}}})

    async def test_match_tint_to_theme_needs_steamvr(self):
        def closed(_requests):
            raise RuntimeError('SteamVR is not running')
        from framework import vrsettings
        self.app.appearance = vrsettings.Catalog(vrsettings.APPEARANCE_SETTINGS, call=closed)
        with self.assertRaises(ValueError):
            await self.app.rpc('main', {'action': 'set_theme_tint', 'arg': {'enabled': True}})
        self.assertFalse(self.app.store.state['modules']['customization'].get('passthrough_theme', False))

    async def test_exit_requires_main_panel_and_stops_service(self):
        with self.assertRaises(PermissionError):
            await self.app.rpc('bar', {'action': 'exit_framework', 'arg': {}})
        self.assertFalse(self.app.stop.is_set())
        self.assertEqual(await self.app.rpc('main', {'action': 'exit_framework', 'arg': {}}), {'ok': True})
        await asyncio.wait_for(self.app.stop.wait(), timeout=1)

    async def test_about_reads_the_installed_license_and_notices(self):
        text = (await self.app.rpc('main', {'action': 'license_text', 'arg': {'which': 'license'}}))['text']
        self.assertIn('GNU GENERAL PUBLIC LICENSE', text)
        notices = (await self.app.rpc('main', {'action': 'license_text', 'arg': {'which': 'notices'}}))['text']
        self.assertIn('Copyright © 2026 ZoliSoft', notices)
        with self.assertRaises(ValueError):
            await self.app.rpc('main', {'action': 'license_text', 'arg': {'which': '../../etc/passwd'}})

    async def test_desktop_status_has_live_battery_and_transfer_listing(self):
        battery = {'percent': 37, 'state': 'On battery', 'charging': False, 'plugged': False}
        with patch('framework.rpc.desktop.frame_battery', return_value=battery):
            status = await self.app.rpc('main', {'action': 'desktop_status', 'arg': {}})
        self.assertEqual(status['battery'], battery)
        self.assertEqual(status['config'], self.app.store.snapshot())
        with patch('framework.rpc.desktop.list_transfer_files', return_value={'files': [], 'directories': []}) as listing:
            await self.app.rpc('main', {'action': 'list_transfer_files', 'arg': {'relative': 'subfolder'}})
        listing.assert_called_once_with(self.app.store.state['modules']['customization']['transfer_folder'], 'subfolder')
        with patch('framework.rpc.desktop.transfer_folder', return_value=Path(self.tmp.name)):
            with patch('framework.rpc.desktop.create_directory') as create:
                with patch('framework.rpc.desktop.list_transfer_files', return_value={'relative': '', 'files': []}):
                    await self.app.rpc('main', {'action': 'create_transfer_directory', 'arg': {'name': 'new'}})
            create.assert_called_once_with(Path(self.tmp.name), '', 'new')
            with patch('framework.rpc.desktop.delete_entries') as delete:
                with patch('framework.rpc.desktop.list_transfer_files', return_value={'relative': '', 'files': []}):
                    await self.app.rpc('main', {'action': 'delete_transfer_entries', 'arg': {'names': ['old.zip']}})
            delete.assert_called_once_with(Path(self.tmp.name), '', ['old.zip'])

    async def test_backup_saves_and_restores_frame_settings_with_confirmation(self):
        home = Path(self.tmp.name)
        app = FrameWork(Store(home / 'cfg' / 'layout.json'))
        app.send_js = self.app.send_js
        sounds = lambda: app.store.state['modules']['dock_folders'].get('sound_enabled', True)
        with patch('pathlib.Path.home', return_value=home):
            await app.rpc('main', {'action': 'set_sounds', 'arg': {'enabled': False}})
            (home / 'cfg' / 'native_panel.json').write_text(json.dumps(
                {'width': 0.5, 'right': 0.1, 'up': 0.0, 'ahead': 1.0, 'attached': True}))
            (home / 'cfg' / 'pc_companion.json').write_text('{"token": "secret"}')
            status = await app.rpc('main', {'action': 'backup_save', 'arg': {}})
            self.assertEqual(status['count'], 1)
            saved = json.loads((home / 'Documents/FrameWork/Backups' / status['latest']).read_text())
            self.assertEqual(sorted(saved['files']), ['layout.json', 'native_panel.json'])
            self.assertNotIn('secret', json.dumps(saved))
            exported = await app.rpc('main', {'action': 'backup_export', 'arg': {}})
            await app.rpc('main', {'action': 'set_sounds', 'arg': {'enabled': True}})
            with self.assertRaises(ValueError):
                await app.rpc('main', {'action': 'backup_restore', 'arg': {'bundle': exported}})
            with self.assertRaises(ValueError):
                await app.rpc('main', {'action': 'backup_restore', 'arg': {'bundle': {'kind': 'other'}, 'confirm': True}})
            broken = json.loads(json.dumps(exported))
            broken['files']['layout.json'] = {'schema': 99}
            with self.assertRaises(ValueError):
                await app.rpc('main', {'action': 'backup_restore', 'arg': {'bundle': broken, 'confirm': True}})
            self.assertTrue(sounds())
            result = await app.rpc('main', {'action': 'backup_restore', 'arg': {'bundle': exported, 'confirm': True}})
            self.assertEqual(result['restored'], ['layout.json', 'native_panel.json'])
            self.assertFalse(sounds())
            # The settings that were replaced are kept as a backup too.
            self.assertGreaterEqual((await app.rpc('main', {'action': 'backup_status', 'arg': {}}))['count'], 1)

    async def test_incident_capture_is_off_until_turned_on_and_saved(self):
        home = Path(self.tmp.name)
        app = FrameWork(Store(home / 'cfg' / 'layout.json'))
        app.incidents.logs = lambda: []
        self.assertFalse(app.incidents.enabled)
        with self.assertRaises(ValueError):
            await app.rpc('main', {'action': 'set_incident_capture', 'arg': {'enabled': 'yes'}})
        status = await app.rpc('main', {'action': 'set_incident_capture', 'arg': {'enabled': True}})
        self.assertTrue(status['enabled'])
        self.assertTrue(app.store.state['modules']['diagnostics']['incident_capture'])
        self.assertTrue(FrameWork(Store(home / 'cfg' / 'layout.json')).incidents.enabled, 'kept across restarts')
        app.health.add('wifi', 'bad', 'Wi-Fi disconnected')
        app.incidents.tick(app.incidents.clock() + 60)
        listed = (await app.rpc('main', {'action': 'incidents_status', 'arg': {}}))['incidents']
        self.assertEqual([item['trigger'] for item in listed], ['Wi-Fi disconnected'])
        with patch('pathlib.Path.home', return_value=home):
            exported = await app.rpc('main', {'action': 'incident_export', 'arg': {}})
        self.assertTrue(exported['exported'].endswith('.zip'))
        with self.assertRaises(ValueError):
            await app.rpc('main', {'action': 'incident_delete', 'arg': {'all': True}})
        await app.rpc('main', {'action': 'incident_delete', 'arg': {'all': True, 'confirm': True}})
        self.assertEqual((await app.rpc('main', {'action': 'incidents_status', 'arg': {}}))['incidents'], [])

    async def test_content_folders_are_created_and_mapped_together(self):
        with patch('pathlib.Path.home', return_value=Path(self.tmp.name)):
            result = await self.app.rpc('main', {'action': 'set_content_folders', 'arg': {
                'frame_root': '~/Documents/FrameWork',
                'pc_transfer_folder': '/home/pc/Documents/FrameWork/Transfer'}})
        conf = result['config']['modules']['customization']
        self.assertEqual(conf['transfer_folder'], '~/Documents/FrameWork/Transfer')
        self.assertEqual(conf['movie_folder'], '~/Documents/FrameWork/Boot_Videos')
        self.assertEqual(conf['splash_folder'], '~/Documents/FrameWork/Splash_Images')
        self.assertEqual(conf['pc_transfer_folder'], '/home/pc/Documents/FrameWork/Transfer')
        for name in ('Transfer', 'Logs', 'Boot_Videos', 'Splash_Images'):
            self.assertTrue((Path(self.tmp.name) / 'Documents/FrameWork' / name).is_dir())
        with self.assertRaises(ValueError):
            await self.app.rpc('main', {'action': 'set_content_folders', 'arg': {
                'frame_root': '~/Documents/../escape', 'pc_transfer_folder': '/home/pc/Transfer'}})

    async def test_mismatched_frame_content_folders_are_rejected(self):
        folders = {'transfer': '~/Documents/FrameWork/Transfer', 'logs': '~/Logs/FrameWork',
                   'boot_videos': '~/Videos/Boot_Videos', 'splash_images': '~/Pictures/Splash_Images'}
        with self.assertRaises(ValueError):
            await self.app.rpc('main', {'action': 'set_content_folders', 'arg': {
                'frame_folders': folders,
                'pc_transfer_folder': '/home/pc/FrameWork/Transfer'}})

    async def test_panel_dock_state_is_shared_with_desktop_controls(self):
        with patch.object(self.app.overlay, 'native_available', return_value=True), \
                patch.object(self.app.overlay, 'send', new_callable=AsyncMock) as send:
            state = await self.app.rpc('main', {'action': 'set_panel_attachment', 'arg': {'attached': True}})
        self.assertTrue(state['panel_attachment']['attached'])
        self.assertTrue(self.app.overlay.load_placement()['attached'])
        send.assert_awaited_once_with({'type': 'attach', 'attached': True})
        with self.assertRaises(ValueError):
            await self.app.rpc('main', {'action': 'set_panel_attachment', 'arg': {'attached': 'true'}})
        with self.assertRaises(ValueError):
            await self.app.rpc('main', {'action': 'set_panel_attachment', 'arg': {'attached': False}})

    async def test_panel_settings_from_the_pc_reach_the_saved_headset_panel(self):
        # Without a running helper (SteamVR closed) the saved placement changes for its next start.
        with patch.object(self.app.overlay, 'native_available', return_value=True):
            state = await self.app.rpc('main', {'action': 'panel_action', 'arg': {'action': 'zoomTo', 'value': 0.96}})
            self.assertEqual(state['panel_state']['zoom'], 0.96)
            state = await self.app.rpc('main', {'action': 'panel_action', 'arg': {'action': 'stripPlace', 'place': 3}})
            self.assertEqual((state['panel_state']['stripDetached'], state['panel_state']['stripDock']), (True, 3))
            state = await self.app.rpc('main', {'action': 'panel_action', 'arg': {'action': 'strip', 'on': False}})
            self.assertEqual((state['panel_state']['stripDetached'], state['panel_state']['stripDock']), (False, -1))
            state = await self.app.rpc('main', {'action': 'panel_action', 'arg': {'action': 'reset'}})
            self.assertEqual(state['panel_state']['zoom'], 0.81)
            self.assertFalse(state['panel_state']['attached'])
            for bad in ({'action': 'zoomTo', 'value': 9}, {'action': 'zoomTo', 'value': True},
                        {'action': 'strip', 'on': 'yes'}, {'action': 'stripPlace', 'place': 7},
                        {'action': 'grab', 'mode': 'move'}, {'action': 'exit'}):
                with self.assertRaises(ValueError):
                    await self.app.rpc('main', {'action': 'panel_action', 'arg': bad})
        with patch.object(self.app.overlay, 'native_available', return_value=False), self.assertRaises(ValueError):
            await self.app.rpc('main', {'action': 'panel_action', 'arg': {'action': 'reset'}})

    async def test_wrist_button_settings_from_the_pc(self):
        with patch.object(self.app.overlay, 'native_available', return_value=True):
            state = self.app.state()
            self.assertEqual(state['panel_state']['wrist']['hand'], 'left', 'the left hand by default')
            state = await self.app.rpc('main', {'action': 'panel_action', 'arg': {'action': 'wrist', 'hand': 'right', 'angle': 30}})
            self.assertEqual((state['panel_state']['wrist']['hand'], state['panel_state']['wrist']['angle']), ('right', 30.0))
            saved = self.app.overlay.load_placement()
            self.assertEqual({key: saved['wrist'][key] for key in ('hand', 'angle')}, {'hand': 'right', 'angle': 30.0})
            self.assertEqual(saved['wristSecondary']['hand'], 'left')
            for bad in ({'action': 'wrist'}, {'action': 'wrist', 'hand': 'both'}, {'action': 'wrist', 'angle': 5},
                        {'action': 'wrist', 'on': 'no'}, {'action': 'wrist', 'colour': 'red'}):
                with self.assertRaises(ValueError):
                    await self.app.rpc('main', {'action': 'panel_action', 'arg': bad})

    async def test_running_helper_applies_pc_panel_settings_and_reports_back(self):
        overlay = self.app.overlay
        overlay.process = type('Process', (), {'returncode': None})()
        overlay.ready = asyncio.get_running_loop().create_future()
        overlay.ready.set_result(True)
        sent = []

        async def send(message):
            sent.append(message)
            # The helper answers with its saved placement.
            asyncio.get_running_loop().call_soon(lambda: [w.set_result(True) for w in overlay.placement_waiters if not w.done()])
            return True
        with patch.object(overlay, 'native_available', return_value=True), patch.object(overlay, 'send', side_effect=send):
            await self.app.rpc('main', {'action': 'panel_action', 'arg': {'action': 'strip', 'on': True}})
        self.assertIn({'type': 'panel', 'panel': {'action': 'strip', 'on': True}}, sent)
        overlay.process = None

    async def test_state_serial_tells_the_pc_its_copy_is_old(self):
        with patch('framework.rpc.desktop.frame_battery', return_value={'percent': 50, 'state': '', 'charging': False, 'plugged': False}):
            first = (await self.app.rpc('main', {'action': 'desktop_status', 'arg': {}}))['state_serial']
            await self.app.publish()
            second = (await self.app.rpc('main', {'action': 'desktop_status', 'arg': {}}))['state_serial']
        self.assertGreater(second, first)

    def test_frame_time_zone_comes_from_localtime(self):
        from framework.server import frame_time_zone
        zone_dir = Path(self.tmp.name) / 'usr/share/zoneinfo/America'
        zone_dir.mkdir(parents=True)
        (zone_dir / 'Los_Angeles').write_bytes(b'TZif')
        link = Path(self.tmp.name) / 'localtime'
        link.symlink_to(zone_dir / 'Los_Angeles')
        self.assertEqual(frame_time_zone(link), 'America/Los_Angeles')
        self.assertEqual(frame_time_zone(Path(self.tmp.name) / 'missing'), '')

    async def test_dashboard_status_limits_requested_modules(self):
        with patch.object(self.app, 'cooling_status', new_callable=AsyncMock, return_value={'rpm_estimate': 3200}):
            result = await self.app.rpc('main', {'action': 'dashboard_status', 'arg': {'widgets': ['cooling']}})
        self.assertEqual(result, {'cooling': {'rpm_estimate': 3200}})
        with self.assertRaises(ValueError):
            await self.app.rpc('main', {'action': 'dashboard_status', 'arg': {'widgets': ['secret']}})

    async def test_dashboard_files_and_capture(self):
        """The Files widget gets the Transfer folder, its newest files and every name there; Capture its state."""
        folder = Path(self.tmp.name) / 'Transfer'
        folder.mkdir()
        for index, name in enumerate(('old.txt', 'new.txt')):
            (folder / name).write_text(name)
            os.utime(folder / name, (1000 + index, 1000 + index))
        (folder / 'Inbox').mkdir()
        with patch('framework.rpc.desktop.transfer_folder', return_value=folder), \
                patch('framework.desktop_utilities.transfer_folder', return_value=folder):
            result = await self.app.rpc('main', {'action': 'dashboard_status', 'arg': {'widgets': ['files', 'capture']}})
        files = result['files']
        self.assertEqual(files['path'], str(folder))
        self.assertEqual([item['name'] for item in files['newest']], ['new.txt', 'old.txt'])
        self.assertEqual(sorted(files['names']), ['Inbox', 'new.txt', 'old.txt'])
        self.assertEqual((files['files'], files['folders']), (2, 1))
        self.assertFalse(result['capture']['recording'])
        self.assertIn('screenshot_folder', result['capture'])

    async def test_dashboard_controls_reading(self):
        self.app.controls.events.appendleft({'at': 1.0, 'text': 'Surface knock twice: Passthrough on/off',
                                             'ok': True, 'detail': 'on'})
        result = await self.app.rpc('main', {'action': 'dashboard_status', 'arg': {'widgets': ['controls']}})
        reading = result['controls']
        self.assertFalse(reading['running'])
        self.assertTrue(reading['aux'])
        self.assertEqual(reading['last'], {'text': 'Surface knock twice: Passthrough on/off', 'ok': True, 'at': 1.0})
        self.assertNotIn('detail', reading['last'], 'only what the widget shows leaves the Frame')

    async def test_dashboard_diagnostics_has_every_reading(self):
        sample = {'system': {'battery': {'percent': 80}, 'cpu_percent': 12.5, 'gpu': {'percent': 30},
                             'memory': {'used_mib': 1024, 'total_mib': 4096},
                             'storage': {'free_gib': 100.0, 'total_gib': 200.0},
                             'system_storage': {'free_gib': 5.0, 'total_gib': 10.0}}}
        cooling = {'temperatures_c': {'cpu0_thermal': 50.0, 'cpu7_middle_thermal': 55.5, 'gpuss_0_thermal': 44.0,
                                      'gpuss_4_thermal': None}, 'pwm': 49, 'pwm_max': 98}
        with patch('framework.rpc.desktop.diagnostic_collect', return_value=(sample, None)), \
                patch.object(self.app, 'cooling_status', new_callable=AsyncMock, return_value=cooling) as read:
            result = await self.app.rpc('main', {'action': 'dashboard_status', 'arg': {'widgets': ['cooling', 'diagnostics']}})
        self.assertEqual(read.await_count, 1, 'one fan reading serves both widgets')
        self.assertEqual(result['diagnostics'], {
            'battery': {'percent': 80}, 'cpu_percent': 12.5, 'gpu_percent': 30,
            'memory': {'used_mib': 1024, 'total_mib': 4096}, 'storage': {'free_gib': 100.0, 'total_gib': 200.0},
            'system_storage': {'free_gib': 5.0, 'total_gib': 10.0},
            'cpu_temp_c': 55.5, 'gpu_temp_c': 44.0, 'fan_percent': 50})

    async def test_panel_scene_checks_its_request(self):
        with patch.object(self.app.overlay, 'scene', new_callable=AsyncMock, return_value={'open': True}) as scene, \
                patch.object(self.app, 'refresh_active_frame', new_callable=AsyncMock):
            self.assertEqual(await self.app.rpc('main', {'action': 'panel_scene',
                                                         'arg': {'open': True, 'page': 'diagnostics'}}), {'open': True})
            scene.assert_awaited_once_with(True, 'diagnostics')
            await self.app.rpc('main', {'action': 'panel_scene', 'arg': {}})
            scene.assert_awaited_with(None, None)
            for bad in ({'page': 'javascript:alert(1)'}, {'open': 'yes'}):
                with self.assertRaises(ValueError):
                    await self.app.rpc('main', {'action': 'panel_scene', 'arg': bad})

    async def test_several_folders_stay_open(self):
        await self.app.rpc('main', {'action': 'create_folder', 'arg': {'name': 'Games'}})
        games = self.app.store.state['modules']['dock_folders']['folders'][-1]['id']
        for folder_id in ('utilities', games):
            await self.app.rpc('main', {'action': 'set_folder_open', 'arg': {'folder_id': folder_id, 'open': True}})
        dock = lambda: self.app.store.state['modules']['dock_folders']
        self.assertEqual(dock()['open_folders'], ['utilities', games])
        await self.app.rpc('main', {'action': 'set_folder_open', 'arg': {'folder_id': 'utilities', 'open': False}})
        self.assertEqual(dock()['open_folders'], [games])
        with self.assertRaises(ValueError):
            await self.app.rpc('main', {'action': 'set_folder_open', 'arg': {'folder_id': 'nope', 'open': True}})
        with self.assertRaises(ValueError):
            await self.app.rpc('main', {'action': 'set_folder_open', 'arg': {'folder_id': games, 'open': 'yes'}})
        await self.app.rpc('main', {'action': 'delete_folder', 'arg': {'folder_id': games}})
        self.assertEqual(dock()['open_folders'], [])

    async def test_cooling_status_and_optional_module_toggle(self):
        reading = {'stock_service': 'active', 'stock_control': True, 'rpm_estimate': 3300}
        with patch.object(FrameWork, 'cooling_status', return_value=reading):
            self.assertEqual(await self.app.rpc('main', {'action': 'cooling_status', 'arg': {}}), reading)
        with self.assertRaises(PermissionError):
            await self.app.rpc('bar', {'action': 'cooling_status', 'arg': {}})
        with self.assertRaises(PermissionError):
            await self.app.rpc('bar', {'action': 'set_module_enabled', 'arg': {
                'module_id': 'cooling', 'enabled': False}})
        with self.assertRaises(ValueError):
            await self.app.rpc('main', {'action': 'set_module_enabled', 'arg': {
                'module_id': 'cooling', 'enabled': 'off'}})
        await self.app.rpc('main', {'action': 'set_module_enabled', 'arg': {
            'module_id': 'cooling', 'enabled': False}})
        self.assertFalse(Store(self.app.store.path).state['modules']['cooling']['enabled'])
        module = next(item for item in self.app.state()['modules'] if item['id'] == 'cooling')
        self.assertEqual(module['icon'], 'fan')
        self.assertFalse(module['enabled'])

    async def test_cooling_status_reports_stock_service_and_scaled_rpm(self):
        class Process:
            returncode = 0

            async def communicate(self):
                return (b'ActiveState=active\nFragmentPath=/usr/lib/systemd/system/deckard-fan-control.service\n'
                        b'DropInPaths=\nExecStart=/usr/share/deckard-fan-control/fancontrol.py --run\n', None)

        sample = {'rpm_raw': 6650, 'rpm_estimate': 3325, 'pwm_raw': 30, 'fan_alarm': 0,
                  'temperatures_c': {'cpu0_thermal': 50.0, 'cpu7_middle_thermal': 55.7}}
        with patch('framework.server.fan_sample', return_value=sample), \
             patch('framework.server.asyncio.create_subprocess_exec', new=AsyncMock(return_value=Process())):
            reading = await FrameWork.cooling_status()
        self.assertTrue(reading['stock_control'])
        self.assertEqual(reading['rpm_estimate'], 3325)
        self.assertEqual(reading['hottest'], {'sensor': 'cpu7_middle_thermal', 'celsius': 55.7})

    async def test_panel_module_order_persists_and_rejects_missing_duplicate_or_foreign_pages(self):
        order = list(reversed(MODULE_PAGES))
        await self.app.rpc('main', {'action': 'set_module_order', 'arg': {'order': order}})
        self.assertEqual(Store(self.app.store.path).state['modules']['dock_folders']['module_order'], order)
        before = self.app.store.path.read_bytes()
        for bad in (order[:-1], order[:-1] + [order[0]], order[:-1] + ['manage'], None, 'screens'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                await self.app.rpc('main', {'action': 'set_module_order', 'arg': {'order': bad}})
            self.assertEqual(self.app.store.path.read_bytes(), before)
        with self.assertRaises(PermissionError):
            await self.app.rpc('bar', {'action': 'set_module_order', 'arg': {'order': order}})

    async def test_create_add_move_persist(self):
        await self.app.rpc('main', {'action': 'create_folder', 'arg': {'name': 'Apps'}})
        folders = self.app.store.state['modules']['dock_folders']['folders']
        new_id = folders[-1]['id']
        await self.app.rpc('main', {'action': 'add_member', 'arg': {
            'folder_id': 'utilities', 'key': 'label:knockthrough'}})
        await self.app.rpc('main', {'action': 'add_member', 'arg': {
            'folder_id': new_id, 'key': 'label:knockthrough'}})
        folders = self.app.store.state['modules']['dock_folders']['folders']
        self.assertEqual(len(folders[0]['members']), 0)
        self.assertEqual(folders[1]['members'][0]['label'], 'Knockthrough')
        self.assertEqual(Store(self.app.store.path).state, self.app.store.state)

    async def test_folder_order_persists_and_rejects_invalid_target(self):
        for name in ('Games', 'Tools'):
            await self.app.rpc('main', {'action': 'create_folder', 'arg': {'name': name}})
        folders = self.app.store.state['modules']['dock_folders']['folders']
        games_id, tools_id = folders[1]['id'], folders[2]['id']
        await self.app.rpc('main', {'action': 'reorder_folder', 'arg': {
            'folder_id': tools_id, 'before_folder_id': 'utilities'}})
        self.assertEqual([f['name'] for f in self.app.store.state['modules']['dock_folders']['folders']],
                         ['Tools', 'Utilities', 'Games'])
        await self.app.rpc('main', {'action': 'reorder_folder', 'arg': {
            'folder_id': tools_id, 'before_folder_id': None}})
        self.assertEqual([f['name'] for f in Store(self.app.store.path).state['modules']['dock_folders']['folders']],
                         ['Utilities', 'Games', 'Tools'])
        with self.assertRaises(ValueError):
            await self.app.rpc('main', {'action': 'reorder_folder', 'arg': {
                'folder_id': games_id, 'before_folder_id': games_id}})

    async def test_reorder_panel_and_folder_members(self):
        for key in ('label:aux', 'label:knockthrough'):
            await self.app.rpc('main', {'action': 'add_member', 'arg': {'folder_id': '@panel', 'key': key}})
        await self.app.rpc('main', {'action': 'reorder_member', 'arg': {
            'folder_id': '@panel', 'key': 'label:knockthrough', 'direction': -1}})
        self.assertEqual([m['key'] for m in self.app._members('@panel')],
                         ['label:knockthrough', 'label:aux'])
        await self.app.rpc('main', {'action': 'add_member', 'arg': {
            'folder_id': 'utilities', 'key': 'label:aux'}})
        self.assertEqual([m['key'] for m in self.app._members('@panel')], ['label:knockthrough'])
        self.assertEqual([m['key'] for m in self.app._members('utilities')], ['label:aux'])
        with self.assertRaisesRegex(ValueError, 'edge'):
            await self.app.rpc('main', {'action': 'reorder_member', 'arg': {
                'folder_id': '@panel', 'key': 'label:knockthrough', 'direction': -1}})

    async def test_named_add_and_drag_placement(self):
        for key, name in (('label:aux', 'Aux'), ('label:knockthrough', 'Knock')):
            await self.app.rpc('main', {'action': 'add_member', 'arg': {
                'folder_id': '@panel', 'key': key, 'name': name}})
        self.assertEqual([m['label'] for m in self.app._members('@panel')], ['Aux', 'Knock'])
        await self.app.rpc('main', {'action': 'place_member', 'arg': {
            'folder_id': '@panel', 'key': 'label:knockthrough', 'before_key': 'label:aux'}})
        self.assertEqual([m['label'] for m in self.app._members('@panel')], ['Knock', 'Aux'])
        await self.app.rpc('main', {'action': 'place_member', 'arg': {
            'folder_id': 'utilities', 'key': 'label:aux', 'before_key': None}})
        self.assertEqual([m['label'] for m in self.app._members('@panel')], ['Knock'])
        self.assertEqual([m['label'] for m in self.app._members('utilities')], ['Aux'])
        self.assertEqual(Store(self.app.store.path).state, self.app.store.state)
        with self.assertRaisesRegex(ValueError, 'Invalid drop target'):
            await self.app.rpc('main', {'action': 'place_member', 'arg': {
                'folder_id': 'utilities', 'key': 'label:aux', 'before_key': 'label:aux'}})
        with self.assertRaisesRegex(ValueError, 'Name must'):
            await self.app.rpc('main', {'action': 'add_member', 'arg': {
                'folder_id': '@panel', 'key': 'label:aux', 'name': '  '}})

    async def test_candidate_icon_is_same_origin_only(self):
        await self.app.rpc('bar', {'action': 'report', 'arg': {'candidates': [
            {'key': 'overlay:aux', 'label': 'Aux', 'icon': '/overlays/thumbnail?key=aux'},
            {'key': 'overlay:perf', 'label': 'Perf', 'icon': 'https://remote.example/icon.png'}]}})
        self.assertEqual(self.app.candidates[0]['icon'], '/overlays/thumbnail?key=aux')
        self.assertEqual(self.app.candidates[1]['icon'], '')

    async def test_panel_member_opens_and_moves_when_unavailable(self):
        await self.app.rpc('main', {'action': 'add_member', 'arg': {
            'folder_id': '@panel', 'key': 'label:aux'}})
        panel = self.app.store.state['modules']['dock_folders']['root_members']
        self.assertEqual(panel[0]['label'], 'Auxiliary Button')
        await self.app.rpc('main', {'action': 'rename_member', 'arg': {
            'folder_id': '@panel', 'key': 'label:aux', 'name': 'Aux'}})
        await self.app.rpc('main', {'action': 'activate_member', 'arg': {
            'folder_id': '@panel', 'key': 'label:aux'}})
        self.assertEqual(self.app.state()['verified_keys'], ['label:aux'])
        await self.app.rpc('bar', {'action': 'report', 'arg': {'candidates': []}})
        await self.app.rpc('main', {'action': 'add_member', 'arg': {
            'folder_id': 'utilities', 'key': 'label:aux'}})
        self.assertEqual(self.app.store.state['modules']['dock_folders']['root_members'], [])
        self.assertEqual(self.app.store.state['modules']['dock_folders']['folders'][0]['members'][0]['label'],
                         'Aux')

    async def test_running_overlay_can_keep_a_user_label(self):
        key = 'overlay:example.utility.123'
        await self.app.rpc('bar', {'action': 'report', 'arg': {'candidates': [
            {'key': key, 'label': 'utility 123'}]}})
        await self.app.rpc('main', {'action': 'add_member', 'arg': {
            'folder_id': 'utilities', 'key': key}})
        await self.app.rpc('main', {'action': 'rename_member', 'arg': {
            'folder_id': 'utilities', 'key': key, 'name': 'Aux Button'}})
        member = Store(self.app.store.path).state['modules']['dock_folders']['folders'][0]['members'][0]
        self.assertEqual(member, {'key': key, 'label': 'Aux Button'})
        with self.assertRaisesRegex(ValueError, 'Invalid member name'):
            await self.app.rpc('main', {'action': 'rename_member', 'arg': {
                'folder_id': 'utilities', 'key': 'overlay:other', 'name': 'Wrong'}})

    async def test_hide_toggle_restores_via_publish(self):
        await self.app.rpc('main', {'action': 'set_consolidation', 'arg': {'enabled': True}})
        self.assertTrue(self.app.store.state['modules']['dock_folders']['hide_grouped_icons'])
        self.assertEqual(self.app.state()['verified_keys'], [])
        await self.app.rpc('main', {'action': 'add_member', 'arg': {
            'folder_id': 'utilities', 'key': 'label:knockthrough'}})
        await self.app.rpc('main', {'action': 'activate_member', 'arg': {
            'folder_id': 'utilities', 'key': 'label:knockthrough'}})
        self.assertEqual(self.app.state()['verified_keys'], ['label:knockthrough'])
        self.assertTrue(self.app.store.state['modules']['dock_folders']['hide_grouped_icons'])
        self.assertTrue(any('FrameWorkBar.setState' in expr for _, expr in self.sent))
        await self.app.rpc('main', {'action': 'set_consolidation', 'arg': {'enabled': False}})
        self.assertFalse(self.app.store.state['modules']['dock_folders']['hide_grouped_icons'])

    async def test_sound_toggle_is_saved_and_requires_main_panel(self):
        with self.assertRaises(PermissionError):
            await self.app.rpc('bar', {'action': 'set_sounds', 'arg': {'enabled': False}})
        with self.assertRaises(ValueError):
            await self.app.rpc('main', {'action': 'set_sounds', 'arg': {'enabled': 'off'}})
        await self.app.rpc('main', {'action': 'set_sounds', 'arg': {'enabled': False}})
        self.assertFalse(Store(self.app.store.path).state['modules']['dock_folders']['sound_enabled'])

    async def test_icon_size_requires_main_panel_and_valid_choice(self):
        with self.assertRaises(PermissionError):
            await self.app.rpc('bar', {'action': 'set_icon_size', 'arg': {'size': 'small'}})
        with self.assertRaises(ValueError):
            await self.app.rpc('main', {'action': 'set_icon_size', 'arg': {'size': 'tiny'}})
        await self.app.rpc('main', {'action': 'set_icon_size', 'arg': {'size': 'large'}})
        self.assertEqual(Store(self.app.store.path).state['modules']['dock_folders']['icon_size'], 'large')

    async def test_role_and_available_member_validation(self):
        with self.assertRaises(PermissionError):
            await self.app.rpc('bar', {'action': 'create_folder', 'arg': {'name': 'test'}})
        with self.assertRaises(ValueError):
            await self.app.rpc('main', {'action': 'add_member', 'arg': {
                'folder_id': 'utilities', 'key': 'unknown'}})
        with self.assertRaises(ValueError):
            await self.app.rpc('bar', {'action': 'report', 'arg': {'candidates': 'not a list'}})

    async def test_activate_only_assigned(self):
        with self.assertRaises(ValueError):
            await self.app.rpc('main', {'action': 'activate_member', 'arg': {
                'folder_id': 'utilities', 'key': 'label:knockthrough'}})
        await self.app.rpc('main', {'action': 'add_member', 'arg': {
            'folder_id': 'utilities', 'key': 'label:knockthrough'}})
        out = await self.app.rpc('main', {'action': 'activate_member', 'arg': {
            'folder_id': 'utilities', 'key': 'label:knockthrough'}})
        self.assertIn('label:knockthrough', out['activation_attempts'])
        self.assertTrue(any('FrameWorkBar.activate' in expr for _, expr in self.sent))

    async def test_failed_native_click_does_not_enable_hiding(self):
        await self.app.rpc('main', {'action': 'add_member', 'arg': {
            'folder_id': 'utilities', 'key': 'label:knockthrough'}})

        async def failed_send(which, expr, require_truthy=False):
            return False if 'FrameWorkBar.activate' in expr else True
        self.app.send_js = failed_send
        with self.assertRaisesRegex(ValueError, 'native dashboard click'):
            await self.app.rpc('main', {'action': 'activate_member', 'arg': {
                'folder_id': 'utilities', 'key': 'label:knockthrough'}})
        self.assertEqual(self.app.state()['verified_keys'], [])

    async def test_candidate_change_clears_verification(self):
        await self.app.rpc('main', {'action': 'add_member', 'arg': {
            'folder_id': 'utilities', 'key': 'label:knockthrough'}})
        await self.app.rpc('main', {'action': 'activate_member', 'arg': {
            'folder_id': 'utilities', 'key': 'label:knockthrough'}})
        await self.app.rpc('bar', {'action': 'report', 'arg': {'candidates': []}})
        self.assertEqual(self.app.state()['verified_keys'], [])

    async def test_unrelated_candidate_change_keeps_activation_and_consolidation(self):
        await self.app.rpc('main', {'action': 'add_member', 'arg': {
            'folder_id': 'utilities', 'key': 'label:knockthrough'}})
        await self.app.rpc('main', {'action': 'activate_member', 'arg': {
            'folder_id': 'utilities', 'key': 'label:knockthrough'}})
        await self.app.rpc('main', {'action': 'set_consolidation', 'arg': {'enabled': True}})
        await self.app.rpc('bar', {'action': 'report', 'arg': {'candidates': [
            {'key': 'label:knockthrough', 'label': 'Knockthrough'},
            {'key': 'label:aux', 'label': 'Auxiliary Button'},
            {'key': 'label:perf', 'label': 'Perf'}]}})
        self.assertEqual(self.app.state()['verified_keys'], ['label:knockthrough'])
        self.assertTrue(self.app.store.state['modules']['dock_folders']['hide_grouped_icons'])

    async def test_removing_member_clears_its_activation(self):
        await self.app.rpc('main', {'action': 'add_member', 'arg': {
            'folder_id': 'utilities', 'key': 'label:knockthrough'}})
        await self.app.rpc('main', {'action': 'activate_member', 'arg': {
            'folder_id': 'utilities', 'key': 'label:knockthrough'}})
        await self.app.rpc('main', {'action': 'remove_member', 'arg': {
            'folder_id': 'utilities', 'key': 'label:knockthrough'}})
        self.assertEqual(self.app.state()['verified_keys'], [])
        await self.app.rpc('main', {'action': 'set_consolidation', 'arg': {'enabled': True}})
        self.assertTrue(self.app.store.state['modules']['dock_folders']['hide_grouped_icons'])

    async def test_capture_only_from_bar(self):
        with self.assertRaises(PermissionError):
            await self.app.rpc('main', {'action': 'capture', 'arg': {'folder_id': 'utilities', 'key': 'label:aux'}})
        await self.app.rpc('bar', {'action': 'capture', 'arg': {'folder_id': 'utilities', 'key': 'label:aux'}})
        self.assertEqual(self.app.store.state['modules']['dock_folders']['folders'][0]['members'][0]['label'],
                         'Auxiliary Button')

    async def test_create_limit_and_bad_name(self):
        with self.assertRaises(ValueError):
            await self.app.rpc('main', {'action': 'create_folder', 'arg': {'name': ''}})
        for n in range(15):
            await self.app.rpc('main', {'action': 'create_folder', 'arg': {'name': f'Folder {n}'}})
        with self.assertRaises(ValueError):
            await self.app.rpc('main', {'action': 'create_folder', 'arg': {'name': 'Too many'}})


class CDPSecurityTests(unittest.TestCase):
    def test_discovered_host_is_replaced_with_loopback(self):
        self.assertEqual(local_discovery_url('ws://frame.local:80/devtools/page/mock'),
                         'ws://127.0.0.1:8080/devtools/page/mock')
        self.assertEqual(local_discovery_url('ws://frame.local:80/devtools/page/mock', 8087),
                         'ws://127.0.0.1:8087/devtools/page/mock')
        with self.assertRaises(ValueError):
            local_discovery_url('ws://frame.local:80/devtools/page/mock', 9222)
        for uri in ('wss://frame.local/devtools/page/mock',
                    'ws://frame.local/other/page/mock',
                    'ws://frame.local/devtools/page/mock\r\nInjected: yes'):
            with self.assertRaises(ValueError):
                local_discovery_url(uri)

    def test_refuse_remote_websocket(self):
        for uri in ('ws://192.168.1.10:8080/devtools/page/id',
                    'ws://127.0.0.1:8088/devtools/page/id',
                    'wss://127.0.0.1:8080/devtools/page/id'):
            with self.assertRaises(ValueError):
                asyncio.run(WebSocket.connect(uri))


if __name__ == '__main__':
    unittest.main()
