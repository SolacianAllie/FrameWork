import asyncio
import tempfile
import unittest
from pathlib import Path

from framework.config import Store, default, validate
from framework.customization import THEMES
from framework.server import FrameWork
from framework.system_theme import REASSERT_SECONDS, SystemTheme, theme_config, ui_pages

MAIN = {'type': 'page', 'id': 'main', 'webSocketDebuggerUrl': 'ws://x/devtools/page/main',
        'url': 'about:blank?vrOverlayKey=valve.steam.gamepadui.main'}
MENU = {'type': 'page', 'id': 'menu', 'webSocketDebuggerUrl': 'ws://x/devtools/page/menu',
        'url': 'about:blank?vrOverlayKey=valve.steam.gamepadui.frame.menu.21810005'}
STORE = {'type': 'page', 'id': 'store', 'webSocketDebuggerUrl': 'ws://x/devtools/page/store',
         'url': 'https://store.steampowered.com/points/shop/'}
SHARED = {'type': 'page', 'id': 'shared', 'webSocketDebuggerUrl': 'ws://x/devtools/page/shared',
          'title': 'SharedJSContext', 'url': 'https://steamloopback.host/routes/'}
VR = {'type': 'page', 'id': 'systemui', 'webSocketDebuggerUrl': 'ws://x/devtools/page/systemui',
      'url': 'http://127.0.0.1:27062/dashboard/systemui.html#general_settings'}


class Recorder(SystemTheme):
    def __init__(self, tabs):
        self.tabs = tabs

        async def list_pages(port):
            if isinstance(self.tabs.get(port), Exception):
                raise self.tabs[port]
            return self.tabs.get(port, [])
        super().__init__(list_pages=list_pages)
        self.calls, self.fail = [], set()

    async def evaluate(self, tab, port, config):
        if tab['id'] in self.fail:
            raise ConnectionError('closed')
        self.calls.append((port, tab['id'], (config or {}).get('hash')))


class SystemThemeTest(unittest.IsolatedAsyncioTestCase):
    def test_theme_config(self):
        self.assertIsNone(theme_config({}), 'Classic keeps Steam\'s own colors')
        ember = theme_config(THEMES['ember']['colors'])
        self.assertEqual(ember, theme_config(dict(THEMES['ember']['colors'])))
        self.assertAlmostEqual(ember['accent'][0], 26.4, places=0)
        self.assertNotEqual(ember['hash'], theme_config(THEMES['mint']['colors'])['hash'])

    def test_only_steam_and_steamvr_ui_pages(self):
        self.assertEqual(ui_pages([MAIN, MENU, STORE, SHARED, VR, {'type': 'page'}], 8080), [MAIN, MENU])
        self.assertEqual(ui_pages([MAIN, STORE, VR], 8087), [VR])

    async def test_sync_visits_new_pages_skips_settled_ones_and_reasserts(self):
        theme = Recorder({8080: [MAIN, MENU], 8087: [VR]})
        await theme.sync(0)
        self.assertEqual(theme.calls, [(8080, 'main', None), (8080, 'menu', None), (8087, 'systemui', None)],
                         'unknown pages are restored once, even with the theme off')
        theme.calls.clear()
        await theme.sync(REASSERT_SECONDS + 1)
        self.assertEqual(theme.calls, [], 'with the theme off, known pages are not polled')
        ember = theme_config(THEMES['ember']['colors'])
        theme.want(ember)
        self.assertTrue(theme.changed.is_set())
        theme.calls.clear()
        await theme.sync(1)
        self.assertEqual([call[2] for call in theme.calls], [ember['hash']] * 3)
        self.assertEqual(theme.status(), {'active': True, 'surfaces': 3})
        theme.calls.clear()
        await theme.sync(2)
        self.assertEqual(theme.calls, [], 'settled pages are left alone')
        await theme.sync(REASSERT_SECONDS + 1)
        self.assertEqual(len(theme.calls), 3, 'every page is re-checked now and then')

    async def test_pages_that_fail_or_vanish_are_retried_or_forgotten(self):
        theme = Recorder({8080: [MAIN, MENU], 8087: ConnectionError('SteamVR not running')})
        theme.want(theme_config(THEMES['mint']['colors']))
        theme.fail = {'menu'}
        await theme.sync(0)
        self.assertEqual(theme.status()['surfaces'], 1)
        theme.fail = set()
        theme.calls.clear()
        await theme.sync(1)
        self.assertEqual(theme.calls[-1][1], 'menu', 'a failed page is retried next time')
        theme.tabs[8080] = [MAIN]
        await theme.sync(2)
        self.assertEqual(set(theme.applied), {(8080, 'main')})

    async def test_restore_on_exit(self):
        theme = Recorder({8080: [MAIN]})
        await theme.restore()
        self.assertEqual(theme.calls, [], 'nothing themed, nothing to restore')
        theme.want(theme_config(THEMES['ember']['colors']))
        await theme.sync(0)
        await theme.restore()
        self.assertEqual(theme.calls[-1], (8080, 'main', None))
        self.assertEqual(theme.status(), {'active': False, 'surfaces': 0})

    async def test_watch_reacts_to_a_change_without_waiting(self):
        theme = Recorder({8080: [MAIN]})
        stop = asyncio.Event()
        task = asyncio.create_task(theme.watch(stop))
        await asyncio.sleep(0.05)
        theme.want(theme_config(THEMES['ember']['colors']))
        await asyncio.sleep(0.05)
        self.assertEqual(theme.calls[-1][2], theme.wanted['hash'])
        stop.set()
        await asyncio.wait_for(task, 1)


class SystemWideConfigTest(unittest.IsolatedAsyncioTestCase):
    def test_config_accepts_only_a_boolean(self):
        config = default()
        config['modules']['customization']['system_wide'] = True
        validate(config)
        config['modules']['customization']['system_wide'] = 'yes'
        with self.assertRaises(ValueError):
            validate(config)

    async def test_rpc_follows_toggle_theme_and_module(self):
        with tempfile.TemporaryDirectory() as directory:
            app = FrameWork(Store(Path(directory) / 'layout.json'))

            async def send(which, expr, require_truthy=False):
                return True
            app.send_js = send
            rpc = lambda action, **arg: app.rpc('main', {'action': action, 'arg': arg})
            self.assertIsNone(app.system_theme.wanted, 'off by default')
            await rpc('set_theme', theme='ember')
            self.assertIsNone(app.system_theme.wanted)
            state = await rpc('set_system_theme', enabled=True)
            self.assertTrue(state['config']['modules']['customization']['system_wide'])
            self.assertEqual(app.system_theme.wanted, theme_config(THEMES['ember']['colors']))
            await rpc('set_theme', theme='mint')
            self.assertEqual(app.system_theme.wanted, theme_config(THEMES['mint']['colors']))
            await rpc('set_theme', theme='classic')
            self.assertIsNone(app.system_theme.wanted, 'Classic restores Steam')
            await rpc('set_theme', theme='mint')
            await rpc('set_module_enabled', module_id='customization', enabled=False)
            self.assertIsNone(app.system_theme.wanted, 'disabling Customization restores Steam')
            await rpc('set_module_enabled', module_id='customization', enabled=True)
            self.assertIsNotNone(app.system_theme.wanted)
            with self.assertRaises(ValueError):
                await rpc('set_system_theme', enabled='on')
            reloaded = FrameWork(Store(Path(directory) / 'layout.json'))
            self.assertEqual(reloaded.system_theme.wanted, theme_config(THEMES['mint']['colors']),
                             'the setting survives a restart')


if __name__ == '__main__':
    unittest.main()
