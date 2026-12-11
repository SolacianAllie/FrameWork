import base64
import unittest

from framework.steam_movies import (SteamMovieSettings, SETTING_ID, SETTING_PATH,
                                    SETTING_SHUFFLE, owned_entries, setting_payload)


class MovieSettingTest(unittest.IsolatedAsyncioTestCase):
    def test_encoded_steam_setting_fields(self):
        self.assertEqual(base64.b64decode(setting_payload(SETTING_ID, '0')), b'\x80\xe8\x07\x00')
        self.assertEqual(base64.b64decode(setting_payload(SETTING_SHUFFLE, False)), b'\x90\xe8\x07\x00')
        path = '/uioverrides/movies/test.webm'
        encoded = base64.b64decode(setting_payload(SETTING_PATH, path))
        self.assertTrue(encoded.endswith(path.encode()))
        with self.assertRaises(ValueError):
            setting_payload(SETTING_PATH, 'x' * 1025)

    async def test_select_requires_discovery_and_rolls_back_on_failure(self):
        url = '/uioverrides/movies/test.webm'

        class Fake(SteamMovieSettings):
            def __init__(self):
                self.state = {'path': '', 'id': '0', 'shuffle': True, 'local': [url]}
                self.fail_path = False

            async def read(self):
                return dict(self.state)

            async def write(self, field, value):
                if field == SETTING_PATH and value == url and self.fail_path:
                    raise RuntimeError('failed')
                self.state[{SETTING_ID: 'id', SETTING_PATH: 'path', SETTING_SHUFFLE: 'shuffle'}[field]] = value
        settings = Fake()
        with self.assertRaises(ValueError):
            await settings.select('/uioverrides/movies/unknown.webm')
        settings.fail_path = True
        with self.assertRaises(RuntimeError):
            await settings.select(url)
        self.assertEqual(settings.state['path'], '')
        self.assertEqual(settings.state['shuffle'], True)
        settings.fail_path = False
        selected = await settings.select(url)
        self.assertEqual(selected['path'], url)
        self.assertFalse(selected['shuffle'])

    async def test_failed_restore_still_restores_other_fields_and_keeps_the_original_error(self):
        url = '/uioverrides/movies/test.webm'

        class Fake(SteamMovieSettings):
            def __init__(self):
                self.state = {'path': '/uioverrides/movies/old.webm', 'id': '0', 'shuffle': False, 'local': [url]}
                self.writes = []

            async def read(self):
                return dict(self.state, path='/uioverrides/movies/wrong.webm') if self.writes else dict(self.state)

            async def write(self, field, value):
                self.writes.append((field, value))
                if field == SETTING_ID and len(self.writes) > 3:
                    raise RuntimeError('restore id failed')
                self.state[{SETTING_ID: 'id', SETTING_PATH: 'path', SETTING_SHUFFLE: 'shuffle'}[field]] = value
        settings = Fake()
        with self.assertRaisesRegex(RuntimeError, 'did not retain'), self.assertLogs('framework', 'WARNING'):
            await settings.select(url)
        self.assertEqual(settings.writes[-2:], [(SETTING_PATH, '/uioverrides/movies/old.webm'),
                                               (SETTING_SHUFFLE, False)])

    def test_owned_entries_are_validated(self):
        raw = {'cdn': 'https://shared.steamstatic.com/community_assets/', 'movies': [
            {'id': '26962494458', 'title': ' Paddles ', 'appid': 1675200,
             'webm': 'items/1675200/a.webm', 'image': 'items/1675200/a.png', 'local': ''},
            {'id': '37504108841', 'title': 'Awakening', 'appid': 3558940,
             'webm': 'items/3558940/47/movie_large/b.webm', 'image': '',
             'local': '/communityitemscache/startupmovies/37504108841_b.webm'},
            {'id': '1', 'title': 'Bad path', 'webm': 'items/../../etc/passwd', 'local': '/etc/passwd'},
            {'id': 'x', 'title': 'Bad id', 'webm': 'items/1/a.webm'},
            {'id': '2', 'title': 'Bad url', 'webm': 'https://evil.example/a.webm'},
            'junk']}
        entries = owned_entries(raw)
        self.assertEqual([entry['item_id'] for entry in entries], ['26962494458', '37504108841'])
        self.assertEqual(entries[0]['title'], 'Paddles')
        self.assertEqual(entries[0]['preview'],
                         'https://shared.steamstatic.com/community_assets/images/items/1675200/a.webm')
        self.assertEqual(entries[1]['local'], '/communityitemscache/startupmovies/37504108841_b.webm')
        self.assertEqual(owned_entries({'cdn': 'https://evil.example/', 'movies': raw['movies'][:1]})[0]['preview'], '',
                         'previews only come from Steam\'s CDN')
        with self.assertRaises(RuntimeError):
            owned_entries({'movies': None})

    async def test_owned_selection_requires_steams_download_and_writes_the_item_id(self):
        url = '/communityitemscache/startupmovies/26962494458_abc.webm'

        class Fake(SteamMovieSettings):
            def __init__(self):
                self.state = {'path': '', 'id': '0', 'shuffle': True, 'local': [], 'downloaded': []}

            async def read(self):
                return dict(self.state)

            async def write(self, field, value):
                self.state[{SETTING_ID: 'id', SETTING_PATH: 'path', SETTING_SHUFFLE: 'shuffle'}[field]] = value
        settings = Fake()
        for bad in ((url, 'abc'), ('/uioverrides/movies/x.webm', '26962494458'), ('', '26962494458'),
                    (url, '0')):
            with self.assertRaises(ValueError):
                await settings.select(*bad)
        with self.assertRaisesRegex(ValueError, 'not downloaded'):
            await settings.select(url, '26962494458')
        settings.state['downloaded'] = [url]
        selected = await settings.select(url, '26962494458')
        self.assertEqual((selected['id'], selected['path'], selected['shuffle']), ('26962494458', url, False))
        await settings.select('')
        self.assertEqual((settings.state['id'], settings.state['path']), ('0', ''))
        self.assertEqual(base64.b64decode(setting_payload(SETTING_ID, '26962494458'))[:3], b'\x80\xe8\x07')


if __name__ == '__main__':
    unittest.main()
