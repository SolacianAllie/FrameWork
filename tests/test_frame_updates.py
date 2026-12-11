"""FrameWork updating itself on the Frame (framework/frame_updates.py), and screenshots copied to the
paired PC (framework/pc_copy.py, pc/framework_pc.py)."""
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pc'))
import framework_pc  # noqa: E402
from framework import frame_updates, release_files  # noqa: E402
from framework.frame_updates import FrameUpdates  # noqa: E402
from framework.pc_copy import ScreenshotCopier  # noqa: E402

TAGS = (b'1\trefs/tags/v1.0.29\n2\trefs/tags/v1.0.30-beta.11\n3\trefs/tags/v1.0.30-beta.13\n'
        b'4\trefs/tags/v1.0.30-test.1\n5\trefs/tags/v1.0.28\n')


class PrivateReleases:
    """GitHub's answer while the repository is private: no files for anyone."""
    def latest(self, _channel):
        raise release_files.NotPublic('none')

    def download(self, *_args):
        raise release_files.NotPublic('none')


class FakeGit:
    """Answers the git, tar, preflight and systemd-run calls the updater makes."""
    def __init__(self, public=False, key_ok=True, preflight=0, frame_version='1.0.30-beta.13'):
        self.public, self.key_ok, self.preflight, self.frame_version = public, key_ok, preflight, frame_version
        self.calls = []
        self.tag = None  # the tag last fetched

    def manifest(self):
        frame = self.frame_version if self.tag == 'v1.0.30-beta.13' else self.tag.lstrip('v')
        return json.dumps({'tag': self.tag, 'frame_version': frame, 'pc_version': self.tag.lstrip('v')}).encode()

    def __call__(self, args, **kwargs):
        self.calls.append((args, kwargs))
        ssh = 'GIT_SSH_COMMAND' in (kwargs.get('env') or {})
        out = lambda stdout=b'', code=0, stderr=b'': SimpleNamespace(returncode=code, stdout=stdout, stderr=stderr)
        if args[0] == 'git':
            if 'ls-remote' in args or 'fetch' in args:
                remote = next(a for a in args if 'github.com' in a)
                if (remote.startswith('https') and not self.public) or (remote.startswith('git@') and not self.key_ok):
                    return out(code=128, stderr=b"fatal: could not read Username for 'https://github.com': terminal prompts disabled")
                if 'fetch' in args:
                    self.tag = args[-1].removeprefix('refs/tags/')
                return out(TAGS if '--tags' in args else b'')
            if 'init' in args:
                Path(args[-1]).mkdir(parents=True, exist_ok=True); (Path(args[-1]) / 'HEAD').write_text('ref')
                return out()
            if 'show' in args:
                if args[-1].endswith('release.json'):
                    return out(self.manifest())
                return out(b'# FrameWork v1.0.30-beta.13: the newest\n\nNew things.\n')
            if 'archive' in args:
                return out(b'TAR')
        if args[0] == 'tar':
            stage = Path(args[args.index('-C') + 1])
            (stage / 'install.sh').write_text('#!/bin/bash\n')
            (stage / 'release.json').write_bytes(self.manifest())
            return out()
        if args[0] == 'python3':
            return out(b'Ready', self.preflight, b'Steam bar page lacks the expected DOM landmark')
        if args[0] == 'systemd-run':
            return out()
        raise AssertionError(args)


class FrameUpdatesTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.work = tempfile.TemporaryDirectory()
        root = Path(self.work.name)
        self.root, self.cache = root / 'config', root / 'cache'
        self.old_version = frame_updates.VERSION
        frame_updates.VERSION = '1.0.30-beta.12'

    def tearDown(self):
        frame_updates.VERSION = self.old_version
        self.work.cleanup()

    def updates(self, git):
        return FrameUpdates(self.root, self.cache, run=git, releases=PrivateReleases())

    async def settle(self, updates):
        await updates.task

    async def test_private_updates_can_use_a_preexisting_identity_without_exposing_it(self):
        git = FakeGit(public=False)
        updates = self.updates(git)
        updates.set_channel('beta')
        updates.start_check()
        await self.settle(updates)
        self.assertEqual(updates.check, {'state': 'failed'})
        self.assertIn('Use Updates in the PC app', updates.error)
        self.assertFalse(updates.key.exists())
        updates.key.write_text('existing identity')
        updates.start_check()
        await self.settle(updates)
        status = updates.status()
        self.assertEqual(status['check']['latest'], 'v1.0.30-beta.13')
        self.assertTrue(status['check']['available'])
        self.assertEqual(status['check']['access'], 'key')
        self.assertNotIn('key', status)
        self.assertNotIn('deploy_keys_page', status)
        self.assertIn('New things.', status['check']['notes'])
        # Through ssh, with GitHub's host key pinned and nothing asked.
        ssh = [kwargs['env']['GIT_SSH_COMMAND'] for args, kwargs in git.calls if 'GIT_SSH_COMMAND' in (kwargs.get('env') or {})]
        self.assertTrue(ssh and all('StrictHostKeyChecking=yes' in c and 'BatchMode=yes' in c for c in ssh))
        self.assertIn('ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOMqqnkVzrm0SdG6UOoqKLsabgH5C9okWi0dh2l9GKJl',
                      updates.known_hosts.read_text())

    async def test_check_download_and_install_in_a_unit_of_its_own(self):
        git = FakeGit(public=True)
        updates = self.updates(git)
        updates.set_channel('beta')
        self.assertEqual(json.loads((self.root / 'updates.json').read_text()), {'channel': 'beta'})
        with self.assertRaises(ValueError):
            updates.start_download()                                    # nothing checked yet
        updates.start_check()
        await self.settle(updates)
        self.assertEqual(updates.check['access'], 'public')
        with self.assertRaises(ValueError):
            updates.start_install()                                     # not downloaded yet
        updates.start_download()
        await self.settle(updates)
        self.assertEqual(updates.status()['prepared'], 'v1.0.30-beta.13')
        stage = Path(updates.prepared['stage'])
        self.assertTrue((stage / 'install.sh').is_file())
        updates.start_install()
        await self.settle(updates)
        run = [args for args, _kwargs in git.calls if args[0] == 'systemd-run'][-1]
        self.assertEqual(run[:4], ['systemd-run', '--user', '--collect', '--quiet'])
        self.assertIn(str(stage), run)
        # Until install.sh says how it went (FrameWork restarts at its end), it is running.
        self.assertEqual(updates.last_install()['state'], 'running')
        (self.cache / 'update-install.status').write_text('0\n')
        self.assertEqual(updates.last_install()['state'], 'installed_pending')
        frame_updates.VERSION = '1.0.30-beta.13'                        # the restarted service
        self.assertEqual(updates.last_install(), {'tag': 'v1.0.30-beta.13', 'from': '1.0.30-beta.12',
                                                  'state': 'installed', 'log': ''})
        (self.cache / 'update-install.status').write_text('1\n')
        Path(updates.last_install and json.loads(updates.result_path.read_text())['log']).write_text('build failed here')
        self.assertEqual(updates.last_install()['state'], 'failed')
        self.assertIn('build failed here', updates.last_install()['log'])

    async def test_up_to_date_and_failed_preflight(self):
        git = FakeGit(public=True, frame_version='1.0.30-beta.12')
        updates = self.updates(git)
        updates.set_channel('beta')
        updates.start_check()
        await self.settle(updates)
        self.assertFalse(updates.check['available'])
        git.frame_version, git.preflight = '1.0.30-beta.13', 1
        updates.start_check()
        await self.settle(updates)
        updates.start_download()
        await self.settle(updates)
        self.assertIsNone(updates.prepared)
        self.assertIn('preflight check failed', updates.error)
        # The Stable channel ignores betas.
        updates.set_channel('stable')
        updates.start_check()
        await self.settle(updates)
        self.assertEqual(updates.check['latest'], 'v1.0.29')
        self.assertFalse(updates.check['available'])
        with self.assertRaises(ValueError):
            updates.set_channel('nightly')

    async def test_one_step_at_a_time(self):
        updates = self.updates(FakeGit(public=True))
        updates.start_check()
        with self.assertRaises(ValueError):
            updates.start_check()
        await self.settle(updates)


class ScreenshotCopyTest(unittest.IsolatedAsyncioTestCase):
    async def test_new_screenshots_go_to_the_pc_once(self):
        with tempfile.TemporaryDirectory() as work:
            folder, state = Path(work) / 'Screenshots', Path(work) / 'sent.json'
            folder.mkdir()
            old = time.time() - 60
            for name in ('FrameWork_1.png', 'FrameWork_2.png', '.FrameWork_2_vr.png', 'notes.txt'):
                (folder / name).write_bytes(b'png' + name.encode())
                os.utime(folder / name, (old, old))
            (folder / 'FrameWork_3.png').write_bytes(b'still being written')   # too new
            sent, reachable = [], [True]

            class PC:
                def paired(self):
                    return True

                def send_file(self, route, name, data):
                    if not reachable[0]:
                        raise ConnectionError('PC companion unreachable')
                    sent.append((route, name, data))
                    return {'new': True}
            on = [True]
            copier = ScreenshotCopier(PC(), state, lambda: (str(folder), on[0], ''))
            self.assertEqual(copier.pending(folder), ['FrameWork_1.png', 'FrameWork_2.png'])
            self.assertTrue(await copier.copy_pending())
            self.assertEqual([(r, n) for r, n, _d in sent], [('/screenshots', 'FrameWork_1.png'), ('/screenshots', 'FrameWork_2.png')])
            self.assertTrue(await copier.copy_pending())
            self.assertEqual(len(sent), 2, 'each is sent once')
            # Remembered across restarts.
            self.assertEqual(ScreenshotCopier(PC(), state, lambda: (str(folder), True, '')).sent,
                             ['FrameWork_1.png', 'FrameWork_2.png'])
            # The PC away: kept for later.
            os.utime(folder / 'FrameWork_3.png', (old, old))
            reachable[0] = False
            self.assertFalse(await copier.copy_pending())
            reachable[0] = True
            on[0] = False
            self.assertTrue(await copier.copy_pending())
            self.assertEqual(len(sent), 2, 'Copy to PC off: nothing is sent')
            on[0] = True
            self.assertTrue(await copier.copy_pending())
            self.assertEqual(sent[-1][1], 'FrameWork_3.png')

    def test_the_pc_keeps_them_in_its_screenshots_folder(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work) / 'FrameWork'
            gui = Path(work) / 'gui.json'
            gui.write_text(json.dumps({'pc_content_root': str(root)}))
            self.assertEqual(framework_pc.content_root(gui), root)
            gui.write_text(json.dumps({'pc_content_root': '../x'}))
            self.assertEqual(framework_pc.content_root(gui), framework_pc.DEFAULT_CONTENT_ROOT)
            saved = framework_pc.save_screenshot('FrameWork_2026.png', b'one', root)
            self.assertEqual(Path(saved['saved']), root / 'Screenshots/FrameWork_2026.png')
            self.assertTrue(saved['new'])
            # The same one again: nothing written. Another of that name: kept beside it.
            self.assertFalse(framework_pc.save_screenshot('FrameWork_2026.png', b'one', root)['new'])
            other = framework_pc.save_screenshot('FrameWork_2026.png', b'other!', root)
            self.assertEqual(Path(other['saved']).name, 'FrameWork_2026_2.png')
            for bad in ('../escape.png', '.hidden.png', 'shot.exe', '', 'a/b.png'):
                with self.subTest(bad=bad), self.assertRaises(ValueError):
                    framework_pc.save_screenshot(bad, b'x', root)
            self.assertEqual(sorted(p.name for p in (root / 'Screenshots').iterdir()),
                             ['FrameWork_2026.png', 'FrameWork_2026_2.png'])


class PcTabOrderTest(unittest.TestCase):
    def test_saved_order_with_new_tabs_in_their_places(self):
        from pc_gui.common import TAB_ORDER, tab_order
        self.assertEqual(TAB_ORDER, ('dashboard', 'utilities', 'systems', 'modules', 'settings', 'updates', 'about'))
        self.assertEqual(tab_order(None), list(TAB_ORDER))
        self.assertEqual(tab_order(['settings', 'dashboard', 'gone', 'settings']),
                         ['settings', 'updates', 'about', 'dashboard', 'utilities', 'systems', 'modules'])
        # Tabs missing from a saved order come in at their default places.
        self.assertEqual(tab_order(['updates', 'modules', 'systems', 'utilities', 'dashboard']),
                         ['updates', 'about', 'modules', 'settings', 'systems', 'utilities', 'dashboard'])
        # Tweaks became Modules (its settings moved to Settings and Controls): it keeps the saved place.
        self.assertEqual(tab_order(['tweaks', 'dashboard'])[:2], ['modules', 'settings'])


if __name__ == '__main__':
    unittest.main()
