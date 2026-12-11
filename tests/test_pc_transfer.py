"""File copies to and from the Frame: whole, resumed, changed, refused and ended halfway."""
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
ROOT = Path(__file__).resolve().parents[1]
for folder in (ROOT, ROOT / 'framework', ROOT / 'pc'):
    sys.path.insert(0, str(folder))

from pc_gui.common import PARTIAL_DIR  # noqa: E402
from pc_gui.transfer import Transfer, TransferError, TransferTask  # noqa: E402

# ssh's part: runs the command here, as the Frame's login shell would.
FAKE = r'''
import os, sys
os.execv('/bin/sh', ['/bin/sh', '-c', 'exec ' + sys.argv[-1]])
'''


@unittest.skipIf(os.name == 'nt', 'its other end is the Frame, a Linux computer')
class TransferTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.pc, self.frame = Path(folder.name) / 'pc', Path(folder.name) / "the 'Frame'"
        self.pc.mkdir()
        self.frame.mkdir()
        self.fake = Path(folder.name) / 'ssh.py'
        self.fake.write_text(FAKE)
        self.data = os.urandom(3_000_000)

    def transfer(self, to_frame=True, name='a b.bin', target=None, **options):
        options.setdefault('progress', None)
        transfer = Transfer('steamos@frame', to_frame, self.pc / (name if to_frame else target or name),
                            str(self.frame / (target or name if to_frame else name)), **options)
        transfer.PROGRAM = (sys.executable, str(self.fake))
        transfer.REPORT = 0
        return transfer

    def partials(self, folder):
        hidden = folder / PARTIAL_DIR
        return list(hidden.iterdir()) if hidden.is_dir() else []

    def test_both_ways_with_progress(self):
        seen = []
        (self.pc / 'a b.bin').write_bytes(self.data)
        self.transfer(target="it's.bin", progress=lambda *now: seen.append(now)).run()
        self.assertEqual((self.frame / "it's.bin").read_bytes(), self.data)
        self.assertEqual(seen[-1][:2], (len(self.data), len(self.data)))
        self.assertTrue(all(a[0] < b[0] for a, b in zip(seen, seen[1:])))
        self.transfer(False, name="it's.bin", target='back.bin').run()
        self.assertEqual((self.pc / 'back.bin').read_bytes(), self.data)
        for folder in (self.pc, self.frame):
            self.assertFalse((folder / PARTIAL_DIR).exists(), 'nothing is left behind')

    def test_an_empty_file(self):
        (self.pc / 'empty').write_bytes(b'')
        self.transfer(name='empty').run()
        self.transfer(False, name='empty', target='again').run()
        self.assertEqual((self.pc / 'again').read_bytes(), b'')

    def test_size_limit_leaves_an_existing_destination_intact(self):
        for to_frame in (True, False):
            source, target = (self.pc, self.frame) if to_frame else (self.frame, self.pc)
            (source / 'x').write_bytes(self.data)
            (target / 'y').write_bytes(b'original')
            transfer = self.transfer(to_frame, name='x', target='y', max_size=len(self.data) - 1)
            with self.assertRaisesRegex(TransferError, 'size limit'):
                transfer.run()
            self.assertEqual((target / 'y').read_bytes(), b'original')
            self.assertEqual(self.partials(target), [])

    def test_a_stopped_copy_goes_on_where_it_was(self):
        for to_frame in (True, False):
            source, target = (self.pc, self.frame) if to_frame else (self.frame, self.pc)
            (source / 'x').write_bytes(self.data)
            (target / 'x').write_bytes(b'the old one')
            first = []

            def stop_soon(done, size, rate):
                first.append(done)
                transfer.stop()
            transfer = self.transfer(to_frame, name='x', progress=stop_soon, rate=2_000_000)
            with self.assertRaisesRegex(TransferError, 'cancelled'):
                transfer.run()
            self.assertEqual((target / 'x').read_bytes(), b'the old one', 'replaced only by a whole copy')
            until = time.monotonic() + 5
            while not (self.partials(target) and self.partials(target)[0].stat().st_size) and time.monotonic() < until:
                time.sleep(.01)
            kept = self.partials(target)[0].stat().st_size
            again = []
            self.transfer(to_frame, name='x', progress=lambda done, size, rate: again.append(done)).run()
            self.assertEqual((target / 'x').read_bytes(), self.data)
            self.assertGreater(again[0], kept - 1)
            self.assertEqual(self.partials(target), [])
            (self.pc / 'x').unlink()
            (self.frame / 'x').unlink()

    def test_a_changed_file_starts_over_and_a_damaged_part_is_found(self):
        source = self.pc / 'x'
        source.write_bytes(self.data)
        transfer = self.transfer(name='x', rate=2_000_000, progress=lambda *now: transfer.stop())
        self.assertRaises(TransferError, transfer.run)
        time.sleep(.2)
        part, = self.partials(self.frame)
        # The same file, but what arrived is damaged: found by the checksum, dropped, then sent whole.
        part.write_bytes(b'\0' * part.stat().st_size)
        with self.assertRaisesRegex(TransferError, 'copies differ'):
            self.transfer(name='x').run()
        self.assertFalse((self.frame / 'x').exists())
        self.transfer(name='x').run()
        self.assertEqual((self.frame / 'x').read_bytes(), self.data)
        # Another version of the file does not go on from the first one's part.
        transfer = self.transfer(name='x', rate=2_000_000, progress=lambda *now: transfer.stop())
        self.assertRaises(TransferError, transfer.run)
        newer = os.urandom(2_000_000)
        source.write_bytes(newer)
        self.transfer(name='x').run()
        self.assertEqual((self.frame / 'x').read_bytes(), newer)

    def test_disconnect_after_upload_keeps_the_copy_for_verification_on_resume(self):
        (self.pc / 'x').write_bytes(self.data)
        transfer = self.transfer(name='x')
        hear = transfer._hear

        def disconnect_after_checksum():
            reply = hear()
            if 'sha256' in reply:
                transfer.process.stdin.close()
                transfer.process.wait(5)
                raise TransferError('connection lost')
            return reply

        transfer._hear = disconnect_after_checksum
        with self.assertRaisesRegex(TransferError, 'connection lost'):
            transfer.run()
        part, = self.partials(self.frame)
        self.assertEqual(part.stat().st_size, len(self.data))
        self.assertFalse((self.frame / 'x').exists())
        self.transfer(name='x').run()
        self.assertEqual((self.frame / 'x').read_bytes(), self.data)

    def test_the_rate_is_kept_both_ways(self):
        for to_frame in (True, False):
            ((self.pc if to_frame else self.frame) / 'x').write_bytes(self.data[:1_500_000])
            began = time.monotonic()
            self.transfer(to_frame, name='x', target='y', rate=3_000_000).run()
            self.assertGreater(time.monotonic() - began, .3)

    def test_what_went_wrong_is_said(self):
        with self.assertRaisesRegex(TransferError, 'No such file'):
            self.transfer(False, name='missing').run()
        (self.pc / 'x').write_bytes(b'1')
        (self.frame / 'folder').write_text('not a folder')
        transfer = Transfer('steamos@frame', True, self.pc / 'x', str(self.frame / 'folder/x'))
        transfer.PROGRAM = (sys.executable, str(self.fake))
        with self.assertRaisesRegex(TransferError, 'the Frame: '):
            transfer.run()
        self.fake.write_text('import sys; print("ssh: connect to host frame: No route", file=sys.stderr); sys.exit(255)')
        with self.assertRaisesRegex(TransferError, 'No route'):
            self.transfer(name='x').run()
        with self.assertRaisesRegex(TransferError, 'No route'):
            self.transfer(False, name='x').run()

    def test_a_task_ends_in_the_windows_thread(self):
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication([])
        (self.pc / 'x').write_bytes(self.data)
        ended = []
        task = TransferTask(self.transfer(name='x'))
        task.ended.connect(lambda problem: ended.append((problem, threading.current_thread())))
        task.start()
        until = time.monotonic() + 10
        while not ended and time.monotonic() < until:
            app.processEvents()
        self.assertEqual(ended, [('', threading.main_thread())])

    def test_content_previews_share_one_verified_copy(self):
        from types import SimpleNamespace
        from PySide6.QtWidgets import QApplication, QWidget
        from pc_gui.bridge import FrameBridge
        app = QApplication.instance() or QApplication([])
        view = QWidget()
        bridge = FrameBridge(SimpleNamespace(), view)
        remote = self.frame / 'video.webm'
        local = self.pc / 'video.webm'
        remote.write_bytes(self.data)
        calls, ended = [], []

        def start(*args, **kwargs):
            transfer = Transfer(*args, **kwargs)
            transfer.PROGRAM = (sys.executable, str(self.fake))
            calls.append(transfer)
            return transfer

        with patch('pc_gui.bridge.Transfer', side_effect=start):
            for _ in range(2):
                bridge._copy_content('steamos@frame', False, local, str(remote), ended.append, len(self.data), 5000)
            until = time.monotonic() + 5
            while len(ended) < 2 and time.monotonic() < until:
                app.processEvents()
        self.assertEqual(len(calls), 1)
        self.assertEqual(ended, ['', ''])
        self.assertEqual(local.read_bytes(), self.data)


if __name__ == '__main__':
    unittest.main()
