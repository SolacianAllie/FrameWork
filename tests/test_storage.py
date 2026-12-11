"""framework/storage.py: FrameWork's settings and state are replaced in one step and kept private, on
the Frame and on the PC (which ships the file beside its own, pc/app-files.txt)."""
import ast
import json
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from framework import storage  # noqa: E402


def mode(path):
    return stat.S_IMODE(Path(path).stat().st_mode)


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)

    def test_json_is_written_private_and_read_back(self):
        path = self.base / 'new folder' / 'settings.json'
        storage.write_json(path, {'on': True}, indent=1)
        self.assertEqual(json.loads(path.read_text()), {'on': True})
        self.assertTrue(path.read_text().endswith('\n'))
        self.assertEqual((mode(path), mode(path.parent)), (0o600, 0o700))
        self.assertEqual(storage.read_json(path), {'on': True})
        self.assertEqual(storage.read_json(path, [], list), [], 'not the kind asked for')
        self.assertEqual(os.listdir(path.parent), ['settings.json'], 'no temporary file left')

    def test_missing_or_broken_files_read_as_the_default(self):
        broken = self.base / 'broken.json'
        broken.write_text('{not json')
        undecodable = self.base / 'bytes.json'
        undecodable.write_bytes(b'\xff\xfe')
        for path in (self.base / 'missing.json', broken, undecodable):
            self.assertEqual(storage.read_json(path, {'default': 1}), {'default': 1})
        self.assertIsNone(storage.read_json(broken))

    def test_a_failed_write_keeps_the_old_file_and_leaves_nothing_behind(self):
        path = self.base / 'keep.json'
        storage.write_json(path, {'old': True})
        with self.assertRaises(TypeError):
            storage.write_json(path, {'bad': object()})
        with mock.patch.object(storage.os, 'replace', side_effect=OSError('disk full')), self.assertRaises(OSError):
            storage.write_json(path, {'new': True})
        self.assertEqual(storage.read_json(path), {'old': True})
        self.assertEqual(os.listdir(self.base), ['keep.json'])

    def test_other_modes_copies_and_sync(self):
        source = self.base / 'source.bin'
        source.write_bytes(b'x' * 3_000_000)
        target = self.base / 'copy.bin'
        storage.copy_file(source, target, mode=0o644, sync=True)
        self.assertEqual((target.read_bytes(), mode(target)), (source.read_bytes(), 0o644))
        storage.write_text(target, 'text', sync=True)
        self.assertEqual((target.read_text(), mode(target)), ('text', 0o600))

    def test_it_stays_importable_on_its_own(self):
        """The PC app imports it as a top-level module: only the standard library, no package imports."""
        tree = ast.parse((ROOT / 'framework/storage.py').read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                self.assertEqual(node.level, 0)
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                for alias in node.names:
                    name = (getattr(node, 'module', None) or alias.name).split('.')[0]
                    self.assertIn(name, sys.stdlib_module_names)


class PcAppFilesTests(unittest.TestCase):
    def test_every_shared_module_the_pc_imports_is_installed(self):
        """A module from framework/ that PC code imports must be in pc/app-files.txt, or the
        installed app cannot find it (it is only on the import path in this repository)."""
        listed = {line.split()[0] for line in (ROOT / 'pc/app-files.txt').read_text().splitlines()
                  if line.strip() and not line.startswith('#')}
        shared = {path.stem for path in (ROOT / 'framework').glob('*.py')}
        for source in [*(ROOT / 'pc').glob('*.py'), *(ROOT / 'pc/pc_gui').glob('*.py')]:
            for node in ast.walk(ast.parse(source.read_text())):
                names = [alias.name for alias in node.names] if isinstance(node, ast.Import) else \
                    [node.module] if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module else []
                for name in names:
                    if name.split('.')[0] in shared:
                        self.assertIn(f'framework/{name.split(".")[0]}.py', listed, f'{source.name} imports {name}')
        for line in listed:
            self.assertTrue((ROOT / line).is_file(), line)


if __name__ == '__main__':
    unittest.main()
