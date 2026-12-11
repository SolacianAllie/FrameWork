"""Custom icons: search, path confinement, content checks, and layout integration."""

import asyncio
import os
import tempfile
import unittest
from pathlib import Path

from framework.config import Store, validate, default
from framework.icons import Icons, MAX_ICON
from framework.server import FrameWork

PNG = b'\x89PNG\r\n\x1a\n' + b'\0' * 32
SVG = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1"/>'


class IconTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.system = self.root / 'icons'
        self.files = self.root / 'Pictures'
        (self.system / 'hicolor/48x48/apps').mkdir(parents=True)
        (self.system / 'hicolor/scalable/apps').mkdir(parents=True)
        self.files.mkdir()
        (self.system / 'hicolor/48x48/apps/gauge.png').write_bytes(PNG)
        (self.system / 'hicolor/scalable/apps/gauge.svg').write_bytes(SVG)
        (self.system / 'hicolor/48x48/apps/other.png').write_bytes(PNG)
        (self.files / 'mine.png').write_bytes(PNG)
        self.icons = Icons(self.root / 'saved', [self.system], [self.files])

    def test_system_search_prefers_scalable_and_matches_names(self):
        results = self.icons.search('system', 'gau')
        self.assertEqual([r['name'] for r in results], ['gauge'])
        self.assertTrue(results[0]['path'].endswith('gauge.svg'))
        self.assertTrue(results[0]['preview'].startswith('data:image/svg+xml;base64,'))

    def test_file_search_and_typed_path(self):
        self.assertEqual([r['name'] for r in self.icons.search('files', '')], ['mine'])
        self.assertEqual(len(self.icons.search('files', str(self.files / 'mine.png'))), 1)
        self.assertEqual(self.icons.search('files', '/etc/passwd'), [])

    def test_save_copies_by_content_hash(self):
        icon = self.icons.save(str(self.files / 'mine.png'))
        self.assertRegex(icon, r'^[0-9a-f]{20}\.png$')
        (self.files / 'mine.png').unlink()
        self.assertTrue(self.icons.url(icon).startswith('data:image/png;base64,'))
        self.assertEqual(oct((self.root / 'saved' / icon).stat().st_mode & 0o777), '0o600')

    def test_save_rejects_outside_roots_links_fakes_and_large(self):
        outside = self.root / 'outside.png'
        outside.write_bytes(PNG)
        with self.assertRaises(ValueError):
            self.icons.save(str(outside))
        os.symlink(outside, self.files / 'link.png')
        with self.assertRaises(ValueError):
            self.icons.save(str(self.files / 'link.png'))
        (self.files / 'fake.png').write_bytes(b'not an image')
        with self.assertRaises(ValueError):
            self.icons.save(str(self.files / 'fake.png'))
        (self.files / 'bad.svg').write_bytes(b'<svg><script>alert(1)</script></svg>')
        with self.assertRaises(ValueError):
            self.icons.save(str(self.files / 'bad.svg'))
        (self.files / 'big.png').write_bytes(PNG + b'\0' * MAX_ICON)
        with self.assertRaises(ValueError):
            self.icons.save(str(self.files / 'big.png'))
        self.assertTrue([r for r in self.icons.search('files', 'big')][0]['too_large'])

    def test_url_rejects_unsafe_ids(self):
        self.assertEqual(self.icons.url('../layout.json'), '')

    def test_config_accepts_only_saved_icon_ids(self):
        conf = default()
        conf['modules']['dock_folders']['root_members'] = [{'key': 'a', 'label': 'A', 'icon': 'a' * 20 + '.png'}]
        validate(conf)
        conf['modules']['dock_folders']['root_members'][0]['icon'] = '../x.png'
        with self.assertRaises(ValueError):
            validate(conf)


class IconRpcTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / 'Pictures').mkdir()
        (self.root / 'Pictures/mine.png').write_bytes(PNG)
        self.app = FrameWork(Store(self.root / 'cfg/layout.json'))
        self.app.icons._system, self.app.icons._files = [], [self.root / 'Pictures']
        self.app.publish = lambda: asyncio.sleep(0)
        await self.app.rpc(
            'bar', {'action': 'report', 'arg': {'candidates': [{'key': 'overlay:aux', 'label': 'Aux', 'icon': ''}]}}
        )

    async def test_add_with_icon_then_reset_prunes_copy(self):
        await self.app.rpc(
            'main',
            {
                'action': 'add_member',
                'arg': {'folder_id': '@panel', 'key': 'overlay:aux', 'icon_path': str(self.root / 'Pictures/mine.png')},
            },
        )
        member = self.app.store.state['modules']['dock_folders']['root_members'][0]
        self.assertIn(member['icon'], self.app.state()['custom_icons'])
        saved = self.root / 'cfg/icons' / member['icon']
        self.assertTrue(saved.exists())
        # Moving keeps the icon.
        await self.app.rpc('main', {'action': 'add_member', 'arg': {'folder_id': 'utilities', 'key': 'overlay:aux'}})
        moved = self.app.store.state['modules']['dock_folders']['folders'][0]['members'][0]
        self.assertEqual(moved['icon'], member['icon'])
        await self.app.rpc(
            'main', {'action': 'set_member_icon', 'arg': {'folder_id': 'utilities', 'key': 'overlay:aux', 'path': ''}}
        )
        self.assertNotIn('icon', self.app.store.state['modules']['dock_folders']['folders'][0]['members'][0])
        self.assertFalse(saved.exists())

    async def test_search_and_rejected_path(self):
        found = await self.app.rpc('main', {'action': 'search_icons', 'arg': {'source': 'files', 'query': 'mine'}})
        self.assertEqual([r['name'] for r in found['results']], ['mine'])
        await self.app.rpc('main', {'action': 'add_member', 'arg': {'folder_id': '@panel', 'key': 'overlay:aux'}})
        with self.assertRaises(ValueError):
            await self.app.rpc(
                'main',
                {
                    'action': 'set_member_icon',
                    'arg': {'folder_id': '@panel', 'key': 'overlay:aux', 'path': '/etc/hostname'},
                },
            )
        with self.assertRaises(PermissionError):
            await self.app.rpc(
                'bar', {'action': 'set_member_icon', 'arg': {'folder_id': '@panel', 'key': 'overlay:aux', 'path': ''}}
            )


if __name__ == '__main__':
    unittest.main()
