import tempfile
import unittest
import json
from pathlib import Path
from unittest.mock import patch

from framework.server import FrameWork

from framework.config import Store, default, validate
from framework.customization import (import_movie, importable_movies, movie_catalog, movie_name,
                                     movie_source_dir, save_movie_folder,
                                     remove_movie, theme_catalog, save_theme, delete_theme,
                                     theme_colors, CLASSIC_COLORS, THEMES, _probe, reset_theme,
                                     passthrough_hue)


class CustomizationTest(unittest.TestCase):
    def test_offline_theme_creation_can_be_retried(self):
        custom = default()['modules']['customization']
        create_id = 'user_' + 'a' * 32
        for _ in range(2):
            self.assertEqual(save_theme(custom, 'Night', CLASSIC_COLORS, create_id=create_id), create_id)
        self.assertEqual(len(custom['profiles']), 1)
        with self.assertRaisesRegex(ValueError, 'Invalid custom theme ID'):
            save_theme(custom, 'Other', CLASSIC_COLORS, create_id='classic')

    def test_local_video_duration_accepts_two_minutes(self):
        def result(seconds):
            payload = {'format': {'duration': str(seconds)}, 'streams': [
                {'codec_type': 'video', 'codec_name': 'vp9', 'width': 1280, 'height': 720},
                {'codec_type': 'audio', 'codec_name': 'opus'}]}
            return type('Result', (), {'stdout': json.dumps(payload)})()
        with patch('framework.customization.subprocess.run') as run:
            for seconds in (36.144, 59.652, 120):
                run.return_value = result(seconds)
                _probe(Path('/tmp/clip.webm'))
            run.return_value = result(120.001)
            with self.assertRaisesRegex(ValueError, 'up to 2 minutes'):
                _probe(Path('/tmp/clip.webm'))

    def test_new_theme_text_contrast_on_interactive_surfaces(self):
        def luminance(color):
            channels = [int(color[index:index + 2], 16) / 255 for index in (1, 3, 5)]
            linear = [value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
                      for value in channels]
            return sum(value * weight for value, weight in zip(linear, (0.2126, 0.7152, 0.0722)))
        for name in ('nature', 'ocean', 'moonlight', 'hev'):
            colors = {**CLASSIC_COLORS, **THEMES[name]['colors']}
            text = luminance(colors['text'])
            for surface in ('surface', 'surface-raised', 'control', 'control-hover', 'selected'):
                background = luminance(colors[surface])
                contrast = (max(text, background) + 0.05) / (min(text, background) + 0.05)
                self.assertGreaterEqual(contrast, 4.5, (name, surface))

    def test_theme_config_and_catalog(self):
        config = default()
        self.assertEqual(config['modules']['customization']['theme'], 'classic')
        self.assertEqual(config['modules']['customization']['movie_folder'], '~/Documents/FrameWork/Boot_Videos')
        self.assertIn('ember', {theme['id'] for theme in theme_catalog()})
        config['modules']['customization']['theme'] = 'ember'
        validate(config)
        config['modules']['customization']['theme'] = ['invalid']
        with self.assertRaises(ValueError):
            validate(config)
        config['modules']['customization']['theme'] = 'ember'
        config['modules']['customization']['movie_folder'] = '~/Videos/../outside'
        with self.assertRaises(ValueError):
            validate(config)

    def test_built_in_themes_can_be_edited_marked_and_reset(self):
        config = default()
        customization = config['modules']['customization']
        ember = next(item for item in theme_catalog(customization) if item['id'] == 'ember')
        self.assertFalse(ember['edited'])
        self.assertEqual(ember['colors']['passthrough'], THEMES['ember']['colors']['passthrough'])
        # The editor sends every colour; only the changed ones are kept, and the name stays.
        full = {**CLASSIC_COLORS, **THEMES['ember']['colors'], 'passthrough': '#00FF00'}
        self.assertEqual(save_theme(customization, 'Renamed', full, 'ember'), 'ember')
        self.assertEqual(customization['overrides'], {'ember': {'passthrough': '#00ff00'}})
        validate(config)
        customization['theme'] = 'ember'
        ember = next(item for item in theme_catalog(customization) if item['id'] == 'ember')
        self.assertEqual((ember['name'], ember['edited']), ('Ember', True))
        self.assertEqual(ember['defaults']['passthrough'], THEMES['ember']['colors']['passthrough'])
        self.assertEqual(theme_colors(customization)['accent'], THEMES['ember']['colors']['accent'])
        self.assertAlmostEqual(passthrough_hue(theme_colors(customization)), 1 / 3, places=2)
        # Saving the theme's own colours again is the same as a reset.
        save_theme(customization, 'Ember', {**CLASSIC_COLORS, **THEMES['ember']['colors']}, 'ember')
        self.assertNotIn('ember', customization['overrides'])
        save_theme(customization, 'Ember', {'accent': '#123456'}, 'ember')
        reset_theme(customization, 'ember')
        self.assertFalse(next(item for item in theme_catalog(customization) if item['id'] == 'ember')['edited'])
        with self.assertRaises(ValueError):
            reset_theme(customization, 'user_' + '0' * 32)
        with self.assertRaises(ValueError):
            save_theme(customization, 'Ember', {'accent': 'red'}, 'ember')
        customization['overrides'] = {'nope': {'accent': '#ffffff'}}
        with self.assertRaises(ValueError):
            validate(config)
        customization['overrides'] = {}
        customization['passthrough_theme'] = 'yes'
        with self.assertRaises(ValueError):
            validate(config)

    def test_theme_passthrough_hue(self):
        self.assertAlmostEqual(passthrough_hue(THEMES['classic']['colors']), 0.67, places=2)
        self.assertAlmostEqual(passthrough_hue({}), 0.67, places=2)
        # A custom theme from before themes had a tint takes its accent's hue; grey has none.
        self.assertAlmostEqual(passthrough_hue({'accent': '#ff0000'}), 0.0)
        self.assertAlmostEqual(passthrough_hue({'accent': '#808080'}), 0.67, places=2)
        customization = {'profiles': [{'id': 'user_' + 'a' * 32, 'name': 'Old', 'colors': {'accent': '#00ff00'}}]}
        old = next(item for item in theme_catalog(customization) if not item['builtin'])
        self.assertAlmostEqual(passthrough_hue({'passthrough': old['colors']['passthrough']}), 1 / 3, places=2)
        for theme in THEMES.values():
            self.assertRegex(theme['colors']['passthrough'], r'^#[0-9a-f]{6}$')

    def test_multiple_custom_themes_can_be_saved_edited_and_deleted(self):
        config = default()
        customization = config['modules']['customization']
        warm = save_theme(customization, 'Warm', {'accent': '#ff8844', 'surface': '#221122'})
        cool = save_theme(customization, 'Cool', {'accent': '#44aaff'})
        self.assertNotEqual(warm, cool)
        customization['theme'] = warm
        validate(config)
        self.assertEqual(theme_colors(customization)['accent'], '#ff8844')
        self.assertEqual({item['name'] for item in theme_catalog(customization) if not item['builtin']},
                         {'Warm', 'Cool'})
        save_theme(customization, 'Sunset', {'accent': '#ff9933'}, warm)
        self.assertEqual(theme_colors(customization)['accent'], '#ff9933')
        with self.assertRaises(ValueError):
            save_theme(customization, 'Bad', {'accent': 'red'})
        with self.assertRaises(ValueError):
            save_theme(customization, 'Cool', {'accent': '#ffffff'})
        delete_theme(customization, warm)
        self.assertEqual(customization['theme'], 'classic')
        self.assertEqual(len(customization['profiles']), 1)
        validate(config)
        self.assertEqual(CLASSIC_COLORS['surface'], '#111e2c')

    def test_custom_theme_validation_rejects_missing_active_and_duplicate_ids(self):
        config = default()
        customization = config['modules']['customization']
        theme_id = save_theme(customization, 'One', {'accent': '#ffffff'})
        customization['profiles'].append(dict(customization['profiles'][0]))
        with self.assertRaises(ValueError):
            validate(config)
        customization['profiles'].pop()
        customization['theme'] = 'user_' + 'f' * 32
        with self.assertRaises(ValueError):
            validate(config)
        customization['theme'] = theme_id
        validate(config)

    def test_custom_themes_survive_store_reload(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Store(Path(directory) / 'layout.json')

            def update(config):
                customization = config['modules']['customization']
                customization['theme'] = save_theme(customization, 'Deep Blue', {'surface': '#001122'})
                save_theme(customization, 'Sunset', {'surface': '#332211'})
            store.mutate(update)
            loaded = Store(store.path).state['modules']['customization']
            self.assertEqual(len(loaded['profiles']), 2)
            self.assertEqual(theme_colors(loaded)['surface'], '#001122')

    def test_custom_movie_import_is_owned_atomic_and_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            source = home / 'My Intro.webm'
            source.write_bytes(b'small validated sample')
            with patch('framework.customization._probe') as probe:
                filename = import_movie(str(source), home)
                self.assertEqual(filename, import_movie(str(source), home))
                self.assertEqual(probe.call_count, 2)
            target = home / '.local/share/Steam/config/uioverrides/movies' / filename
            self.assertEqual(target.read_bytes(), source.read_bytes())
            entries = movie_catalog(home)
            self.assertEqual(len(entries), 1)
            self.assertTrue(entries[0]['managed'])
            self.assertEqual(filename, f'framework_My_Intro_{filename.rsplit("_", 1)[1]}')
            self.assertEqual(entries[0]['name'], 'My Intro', 'its capitals kept')
            self.assertEqual(entries[0]['source'], 'Custom')
            self.assertEqual(entries[0]['steam_url'], '/uioverrides/movies/' + filename)
            self.assertTrue(entries[0]['selectable'])
            with tempfile.TemporaryDirectory() as outside:
                path = Path(outside) / 'outside.webm'
                path.write_bytes(b'outside')
                with self.assertRaises(ValueError):
                    import_movie(str(path), home)

    def test_older_lower_case_imports_keep_one_copy_and_their_original_name(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            folder = home / 'Documents/FrameWork/Boot_Videos'
            folder.mkdir(parents=True)
            source = folder / 'Half-Life VR.webm'
            source.write_bytes(b'small validated sample')
            with patch('framework.customization._probe'):
                filename = import_movie(str(source), home)
            # As an import before this release named it.
            target = home / '.local/share/Steam/config/uioverrides/movies'
            older = 'framework_half_life_vr_' + filename.rsplit('_', 1)[1]
            (target / filename).rename(target / older)
            with patch('framework.customization._probe'):
                self.assertEqual(import_movie(str(source), home), older, 'the same video: no second copy')
            self.assertEqual([p.name for p in target.iterdir()], [older])
            self.assertEqual(movie_catalog(home)[0]['name'], 'Half life vr', 'without its folder: as stored')
            self.assertEqual(movie_catalog(home, '~/Documents/FrameWork/Boot_Videos')[0]['name'], 'Half Life VR')

    def test_movie_names_hide_import_prefix_and_hash(self):
        self.assertEqual(movie_name('framework_steam_os_startup_8e89e1bced0df58f.webm'), 'Steam os startup')
        self.assertEqual(movie_name('oled_startup.webm'), 'Oled startup')
        self.assertEqual(movie_name('my-intro clip.webm'), 'My intro clip')
        # A name's own capitals are kept (only a name with none gets one at its start).
        self.assertEqual(movie_name('MyBoot_HD-Intro.webm'), 'MyBoot HD Intro')
        self.assertEqual(movie_name('framework_Half_Life_VR_8e89e1bced0df58f.webm'), 'Half Life VR')
        self.assertEqual(movie_name('iPhone_clip.webm'), 'iPhone clip')
        # An older import (named in lower case) takes its original's name when that is known.
        self.assertEqual(movie_name('framework_half_life_vr_8e89e1bced0df58f.webm', {'half_life_vr': 'Half_Life_VR'}),
                         'Half Life VR')

    def test_importable_movies_lists_configured_folder_only(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            for relative in ('Downloads/a.webm', 'Videos/trips/b.webm', 'c.webm', 'Downloads/x.mp4',
                             'Documents/hidden.webm', 'Downloads/deep/er/d.webm', 'Downloads/empty.webm'):
                path = home / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b'' if 'empty' in relative else b'clip')
            override = home / '.local/share/Steam/config/uioverrides/movies'
            override.mkdir(parents=True)
            (override / 'installed.webm').write_bytes(b'clip')
            (home / 'Downloads/link.webm').symlink_to(home / 'c.webm')
            found = {Path(item['path']).relative_to(home).as_posix(): item
                     for item in importable_movies(home, '~/Downloads')}
            self.assertEqual(set(found), {'Downloads/a.webm'})
            self.assertEqual(save_movie_folder('~/Videos/Boot Clips', home), '~/Videos/Boot Clips')
            self.assertTrue((home / 'Videos/Boot Clips').is_dir())
            with self.assertRaises(ValueError):
                movie_source_dir('../outside', home)
            self.assertEqual(found['Downloads/a.webm']['folder'], 'Downloads')

    def test_only_framework_imports_can_be_removed(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            source = home / 'Clip.webm'
            source.write_bytes(b'clip')
            with patch('framework.customization._probe'):
                filename = import_movie(str(source), home)
            override = home / '.local/share/Steam/config/uioverrides/movies'
            (override / 'mine.webm').write_bytes(b'hand placed')
            managed = {entry['filename']: entry['managed'] for entry in movie_catalog(home)}
            self.assertEqual(managed, {filename: True, 'mine.webm': False})
            for bad in ('mine.webm', '../Clip.webm', 'framework_x_zz.webm'):
                with self.assertRaises(ValueError):
                    remove_movie(bad, home)
            remove_movie(filename, home)
            self.assertFalse((override / filename).exists())
            self.assertTrue((override / 'mine.webm').exists())
            with self.assertRaises(ValueError):
                remove_movie(filename, home)


class RemoveMovieRPCTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)
        self.app = FrameWork(Store(self.home / 'config.json'))

        async def send(which, expr, require_truthy=False):
            return True
        self.app.send_js = send
        source = self.home / 'Clip.webm'
        source.write_bytes(b'clip')
        with patch('framework.customization._probe'):
            self.filename = import_movie(str(source), self.home)
        self.url = '/uioverrides/movies/' + self.filename
        self.selected = {'path': self.url, 'id': '0', 'shuffle': False}
        self.reachable = True
        self.owned = [{'item_id': '26962494458', 'title': 'Paddles', 'appid': 1675200, 'local': '',
                       'preview': 'https://shared.steamstatic.com/community_assets/images/items/1675200/a.webm',
                       'image': ''}]
        self.events = []
        test = self

        class Settings:
            async def __aenter__(self):
                if not test.reachable:
                    raise RuntimeError('Steam account settings are unavailable')
                return self

            async def __aexit__(self, *_):
                pass

            async def read(self):
                return dict(test.selected, local=[test.url])

            async def select(self, url, item_id='0'):
                test.events.append(('select', url, item_id))
                test.selected.update(path=url, id=item_id)

            async def owned(self):
                if test.owned is None:
                    raise RuntimeError('Steam owned movies unavailable')
                return [dict(item) for item in test.owned]

            async def download(self, item_id):
                test.events.append(('download', item_id))
                local = '/communityitemscache/startupmovies/%s_abc.webm' % item_id
                next(item for item in test.owned if item['item_id'] == item_id)['local'] = local
                return local

            async def remove_download(self, item_id):
                test.events.append(('remove_download', item_id))
                if test.selected['id'] == item_id:
                    test.selected.update(path='', id='0')
                next(item for item in test.owned if item['item_id'] == item_id)['local'] = ''
        home = patch('framework.customization.Path.home', return_value=self.home)
        home.start()
        self.addCleanup(home.stop)
        for where in ('framework.server', 'framework.rpc.appearance'):
            settings = patch(where + '.SteamMovieSettings', Settings)
            settings.start()
            self.addCleanup(settings.stop)

    async def remove(self):
        return await self.app.rpc('main', {'action': 'remove_startup_movie',
                                           'arg': {'id': 'custom:' + self.filename}})

    async def test_unreachable_steam_keeps_the_file(self):
        self.reachable = False
        with self.assertRaises(RuntimeError):
            await self.remove()
        self.assertTrue((self.home / '.local/share/Steam/config/uioverrides/movies' / self.filename).exists())

    async def test_movie_folder_setting_is_saved_and_scanned(self):
        result = await self.app.rpc('main', {'action': 'set_movie_folder',
                                              'arg': {'path': '~/Videos/Boot Clips'}})
        self.assertEqual(result['movie_folder'], '~/Videos/Boot Clips')
        folder = self.home / 'Videos/Boot Clips'
        (folder / 'sample.webm').write_bytes(b'clip')
        result = await self.app.rpc('main', {'action': 'customization_status', 'arg': {}})
        self.assertEqual([item['name'] for item in result['importable']], ['Sample'])
        loaded = Store(self.app.store.path).state['modules']['customization']
        self.assertEqual(loaded['movie_folder'], '~/Videos/Boot Clips')
        with patch('framework.server.importable_movies', side_effect=ValueError('folder moved')):
            status = await self.app.rpc('main', {'action': 'customization_status', 'arg': {}})
        self.assertTrue(status['folder_error'])
        self.assertEqual(status['importable'], [])

    async def test_removing_the_selected_clip_falls_back_to_steam_default_first(self):
        result = await self.remove()
        self.assertEqual(self.selected['path'], '')
        self.assertEqual([movie for movie in result['movies'] if movie['source'] == 'Custom'], [])
        with self.assertRaises(ValueError):
            await self.remove()

    async def test_owned_movies_are_listed_downloaded_on_use_and_removable(self):
        rpc = lambda action, **arg: self.app.rpc('main', {'action': action, 'arg': arg})
        status = await rpc('customization_status')
        owned = next(movie for movie in status['movies'] if movie['source'] == 'Owned')
        self.assertEqual((owned['id'], owned['name'], owned['downloaded']), ('owned:26962494458', 'Paddles', False))
        self.assertTrue(owned['steam_url'].startswith('https://'), 'previews stream from Steam until downloaded')
        with self.assertRaises(ValueError):
            await rpc('select_startup_movie', id='owned:26962494458')
        status = await rpc('download_startup_movie', id='owned:26962494458')
        self.assertEqual(self.events[-1], ('download', '26962494458'))
        self.assertEqual(self.selected['id'], '0', 'download does not change the selected startup video')
        owned = next(movie for movie in status['movies'] if movie['source'] == 'Owned')
        self.assertTrue(owned['downloaded'])
        self.assertTrue(owned['file_url'].endswith('/.local/share/Steam/config/communityitemscache/startupmovies/26962494458_abc.webm'))
        await rpc('select_startup_movie', id='owned:26962494458')
        self.assertEqual(self.events[-1], ('select', '/communityitemscache/startupmovies/26962494458_abc.webm', '26962494458'))
        self.events.clear()
        await rpc('select_startup_movie', id='owned:26962494458')
        self.assertNotIn('download', [event[0] for event in self.events], 'a downloaded movie is not fetched again')
        await rpc('remove_startup_movie', id='owned:26962494458')
        self.assertEqual(self.selected['id'], '0', 'removing the selected movie falls back to Steam default')
        with self.assertRaises(ValueError):
            await rpc('select_startup_movie', id='owned:12345')

    async def test_status_survives_an_unavailable_owned_list(self):
        self.owned = None
        status = await self.app.rpc('main', {'action': 'customization_status', 'arg': {}})
        self.assertTrue(status['selection_available'])
        self.assertTrue(status['owned_error'])
        self.assertFalse([movie for movie in status['movies'] if movie['source'] == 'Owned'])


if __name__ == '__main__':
    unittest.main()
