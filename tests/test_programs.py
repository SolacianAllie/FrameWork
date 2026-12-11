"""Launch-menu programs: validation, window matching, migration, and launching."""
import json
import tempfile
import unittest
from pathlib import Path

from framework.config import Store
from framework.programs import Programs, clean_programs, title_matches
from framework.server import FrameWork

CHROMIUM = 'program:/home/steamos/.local/share/applications/org.chromium.Chromium.desktop'
RAW = [
    {'name': 'Chromium', 'cmdline': '/usr/bin/flatpak run org.chromium.Chromium',
     'shortcut': '/home/steamos/.local/share/applications/org.chromium.Chromium.desktop',
     'icon': 'iVBORw0KGgo=', 'format': 'png'},
    {'name': 'SteamOS Desktop', 'cmdline': 'steamos-desktop', 'shortcut': '', 'icon': '<svg>', 'format': 'svg'},
    {'name': 'Bad\nline', 'cmdline': 'evil\ncmd'},
    {'name': '', 'cmdline': 'x'},
    'junk',
]


class CleanTests(unittest.TestCase):
    def test_clean_programs(self):
        items = clean_programs(RAW)
        self.assertEqual([p['label'] for p in items], ['Chromium', 'SteamOS Desktop'])
        self.assertEqual(items[0]['key'], CHROMIUM)
        self.assertEqual(items[0]['icon'], 'data:image/png;base64,iVBORw0KGgo=')
        self.assertEqual(items[1]['key'], 'program:cmd:steamos-desktop')
        self.assertEqual(items[1]['icon'], '')  # only png/jpeg base64 icons are accepted
        self.assertEqual(clean_programs(None), [])

    def test_title_matches(self):
        self.assertTrue(title_matches('New Tab - Chromium', 'Chromium'))
        self.assertTrue(title_matches('chromium', 'Chromium'))
        self.assertTrue(title_matches('Files: Home', 'Files'))
        self.assertFalse(title_matches('Chromium Helper', 'Chromium'))
        self.assertFalse(title_matches('New Tab - Chromium', ''))

    def test_ambiguous_window_is_not_matched(self):
        programs = Programs()
        programs.items = clean_programs(RAW + [{'name': 'Tab', 'cmdline': 'tab'}])
        self.assertEqual(programs.match_window('New Tab - Chromium'), CHROMIUM)
        self.assertIsNone(programs.match_window('Tab - Chromium'))  # Chromium and Tab both match


class ServerProgramTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.app = FrameWork(Store(Path(self.tmp.name) / 'config.json'))
        self.sent, self.evaluated = [], []

        async def send(which, expr, require_truthy=False):
            self.sent.append((which, expr))
            return True

        async def evaluate(expr):
            self.evaluated.append(expr)
            if 'ScanForInstalledNonSteamApps' in expr:
                return json.dumps(RAW)
            return 'ok' if 'vrFrameStore' in expr else True
        self.app.send_js = send
        self.app.programs._evaluate = evaluate
        await self.app.refresh_programs(force=True)

    async def report(self, *items):
        await self.app.rpc('bar', {'action': 'report', 'arg': {'candidates': list(items)}})

    async def test_closed_program_launches_with_steams_command(self):
        await self.app.rpc('main', {'action': 'add_member', 'arg': {'folder_id': '@panel', 'key': CHROMIUM}})
        await self.app.rpc('main', {'action': 'activate_member', 'arg': {'folder_id': '@panel', 'key': CHROMIUM}})
        self.assertEqual(self.evaluated[-1],
                         'SteamClient.Apps.LaunchNonSteamApp("/usr/bin/flatpak run org.chromium.Chromium"),true')
        self.assertIn('programs', self.app.state())

    async def test_running_window_is_aliased_added_as_program_and_focused(self):
        window = 'overlay:gamescope.gamescope-0.window.168'
        await self.report({'key': window, 'label': 'New Tab - Chromium'})
        self.assertEqual(self.app.aliases, {window: CHROMIUM})
        await self.app.rpc('main', {'action': 'add_member', 'arg': {'folder_id': '@panel', 'key': window}})
        self.assertEqual(self.app.store.state['modules']['dock_folders']['root_members'][0]['key'], CHROMIUM)
        await self.app.rpc('main', {'action': 'activate_member', 'arg': {'folder_id': '@panel', 'key': CHROMIUM}})
        self.assertNotIn('LaunchNonSteamApp', ' '.join(self.evaluated), 'running app is focused, not relaunched')
        self.assertIn('"gamescope.gamescope-0.window.168", close = false', self.evaluated[-1])
        self.assertEqual(self.app.state()['running'][CHROMIUM], 1)
        self.assertIn(json.dumps({window: CHROMIUM}), self.app.bar_state_js())
        self.assertIn('data:image/png;base64,iVBORw0KGgo=', self.app.bar_state_js())  # fills Steam's blank slot
        self.assertIn('{"key": "%s", "label": "Chromium"}' % CHROMIUM, self.app.bar_state_js())  # bar matches new windows itself

    async def test_saved_window_tile_migrates_to_program(self):
        old = 'overlay:gamescope.gamescope-0.window.56'
        await self.report({'key': old, 'label': 'New Tab - Chromium'})
        # Simulate a layout saved by dev8, before programs existed.
        self.app.store.mutate(lambda c: c['modules']['dock_folders']['root_members'].append(
            {'key': old, 'label': 'Chromium'}))
        await self.report({'key': 'overlay:gamescope.gamescope-0.window.168', 'label': 'Google - Chromium'})
        self.assertEqual([m['key'] for m in self.app.store.state['modules']['dock_folders']['root_members']],
                         [CHROMIUM])

    async def test_repeated_taps_while_starting_launch_only_once(self):
        await self.app.rpc('main', {'action': 'add_member', 'arg': {'folder_id': '@panel', 'key': CHROMIUM}})
        for _ in range(3):
            await self.app.rpc('main', {'action': 'activate_member', 'arg': {'folder_id': '@panel', 'key': CHROMIUM}})
        self.assertEqual(sum('LaunchNonSteamApp' in e for e in self.evaluated), 1)

    async def test_new_window_after_launch_is_attributed_even_without_its_name(self):
        await self.report({'key': 'overlay:gamescope.gamescope-0.window.9', 'label': 'KDE Wayland Compositor'})
        await self.app.rpc('main', {'action': 'add_member', 'arg': {'folder_id': '@panel', 'key': CHROMIUM}})
        await self.app.rpc('main', {'action': 'activate_member', 'arg': {'folder_id': '@panel', 'key': CHROMIUM}})
        await self.report({'key': 'overlay:gamescope.gamescope-0.window.9', 'label': 'KDE Wayland Compositor'},
                          {'key': 'overlay:gamescope.gamescope-0.window.10', 'label': 'Untitled'})
        self.assertEqual(self.app.aliases, {'overlay:gamescope.gamescope-0.window.10': CHROMIUM},
                         'only the window that appeared after the launch is attributed')
        self.assertEqual(self.app.launching, {})

    async def test_close_uses_steams_close_for_every_window_of_the_app(self):
        await self.app.rpc('main', {'action': 'add_member', 'arg': {'folder_id': '@panel', 'key': CHROMIUM}})
        with self.assertRaises(ValueError):
            await self.app.rpc('main', {'action': 'close_member', 'arg': {'folder_id': '@panel', 'key': CHROMIUM}})
        await self.report({'key': 'overlay:gamescope.gamescope-0.window.1', 'label': 'New Tab - Chromium'},
                          {'key': 'overlay:gamescope.gamescope-0.window.2', 'label': 'Google - Chromium'})
        self.evaluated.clear()
        await self.app.rpc('main', {'action': 'close_member', 'arg': {'folder_id': '@panel', 'key': CHROMIUM}})
        self.assertEqual(len(self.evaluated), 2)
        self.assertTrue(all('close = true' in e for e in self.evaluated))

    async def test_bar_cannot_report_program_keys(self):
        await self.report({'key': CHROMIUM, 'label': 'Chromium'})
        self.assertEqual(self.app.candidates, [])


if __name__ == '__main__':
    unittest.main()
