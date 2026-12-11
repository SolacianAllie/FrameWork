import io
import json
import tarfile
import tempfile
import unittest
from pathlib import Path

from framework import room_backup as rb

VRCHAP = {'jsonid': 'chaperone_info', 'version': 5, 'universes': [
    {'universeID': '2470626086659900244', 'standing': {'translation': [0, 1, 0], 'yaw': 0}},
    {'universeID': '6276263372940212235', 'standing': {'translation': [1, 1, 0], 'yaw': 1}}]}
REFERENCE = {'driverCVStationarySpace': '{"universeId":"2470626086659900244"}'}


class RoomBackupTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.openvr, self.exports, self.stage = root / 'openvr', root / 'exports', root / 'stage'
        self.write_frame(VRCHAP, b'world one' * 1000, 'persistent_world_111.pb')
        (self.openvr / rb.SETTINGS).write_text(json.dumps({'steamvr': {'a': 1}, rb.REFERENCE: REFERENCE}))

    def tearDown(self):
        self.tmp.cleanup()

    def write_frame(self, vrchap, world, name):
        maps = self.openvr / rb.MAPS
        maps.mkdir(parents=True, exist_ok=True)
        (self.openvr / rb.VRCHAP).write_text(json.dumps(vrchap))
        (maps / name).write_bytes(world)

    def export_and_upload(self):
        made = rb.export('1.2.2', self.openvr, self.exports)
        path = Path(made['path'])
        upload = rb.incoming(self.stage) / path.name
        upload.parent.mkdir(parents=True, exist_ok=True)
        upload.write_bytes(path.read_bytes())
        return made, path.name

    def test_a_backup_holds_the_rooms_maps_and_reference(self):
        made, _ = self.export_and_upload()
        self.assertEqual(made['rooms'], ['2470626086659900244', '6276263372940212235'])
        manifest, files = rb.read_backup(made['path'])
        self.assertEqual(sorted(files), [rb.VRCHAP, rb.MAPS + '/persistent_world_111.pb'])
        self.assertEqual(manifest['reference'], REFERENCE)
        self.assertEqual(rb.summary(self.openvr)['rooms'], made['rooms'])

    def test_restore_waits_for_steamvr_to_stop_then_puts_everything_back(self):
        _, name = self.export_and_upload()
        # The Frame is reset: a new world, one stand-in room, no reference.
        (self.openvr / rb.MAPS / 'persistent_world_111.pb').unlink()
        self.write_frame({'jsonid': 'chaperone_info', 'version': 5, 'universes': [{'universeID': '99'}]},
                         b'fresh', 'persistent_world_222.pb')
        (self.openvr / rb.SETTINGS).write_text(json.dumps({'steamvr': {'a': 2}}))
        rb.restore_from(name, self.stage)
        self.assertFalse((rb.incoming(self.stage) / name).exists(), 'the upload is used up')
        self.assertIsNotNone(rb.pending(self.stage))

        self.assertIsNone(rb.apply_pending(self.stage, self.openvr, running=lambda: True), 'not while SteamVR runs')
        self.assertEqual(json.loads((self.openvr / rb.VRCHAP).read_text())['universes'][0]['universeID'], '99')

        applied = rb.apply_pending(self.stage, self.openvr, running=lambda: False)
        self.assertEqual(applied['rooms'], ['2470626086659900244', '6276263372940212235'])
        self.assertEqual(json.loads((self.openvr / rb.VRCHAP).read_text()), VRCHAP)
        maps = sorted(p.name for p in (self.openvr / rb.MAPS).iterdir())
        self.assertEqual(maps, ['persistent_world_111.pb'], "the reset's own world is set aside")
        settings = json.loads((self.openvr / rb.SETTINGS).read_text())
        self.assertEqual(settings, {'steamvr': {'a': 2}, rb.REFERENCE: REFERENCE}, 'other settings kept')
        self.assertIsNone(rb.pending(self.stage))
        kept = self.stage / rb.last(self.stage)['kept']
        self.assertEqual((kept / rb.MAPS / 'persistent_world_222.pb').read_bytes(), b'fresh', 'what it replaced is kept')

    def test_steamvr_coming_back_mid_restore_leaves_it_for_next_time(self):
        _, name = self.export_and_upload()
        rb.restore_from(name, self.stage)
        answers = iter([False, True])
        self.assertIsNone(rb.apply_pending(self.stage, self.openvr, running=lambda: next(answers)))
        self.assertIsNotNone(rb.pending(self.stage))

    def test_cancel(self):
        _, name = self.export_and_upload()
        rb.restore_from(name, self.stage)
        rb.cancel(self.stage)
        self.assertIsNone(rb.pending(self.stage))

    def tar(self, members):
        upload = rb.incoming(self.stage) / 'FrameWork-rooms-20261209-120000.tar'
        upload.parent.mkdir(parents=True, exist_ok=True)
        with tarfile.open(upload, 'w') as tar:
            for name, data, kind in members:
                info = tarfile.TarInfo(name)
                info.type = kind
                info.size = len(data) if kind == tarfile.REGTYPE else 0
                if kind == tarfile.SYMTYPE:
                    info.linkname = '/etc/passwd'
                tar.addfile(info, io.BytesIO(data) if kind == tarfile.REGTYPE else None)
        return upload.name

    def test_only_a_checked_backup_is_staged(self):
        made, _ = self.export_and_upload()
        _, good = rb.read_backup(made['path'])
        manifest = json.dumps({'kind': rb.KIND, 'schema': 1, 'files': {}}).encode()
        for members, why in (
                ([('../evil', b'x', tarfile.REGTYPE)], 'unexpected'),
                ([(rb.VRCHAP, b'x', tarfile.SYMTYPE)], 'unexpected'),
                ([(rb.MAPS + '/other.bin', b'x', tarfile.REGTYPE)], 'unexpected'),
                ([(rb.VRCHAP, good[rb.VRCHAP], tarfile.REGTYPE)], 'not a FrameWork'),
                ([(rb.VRCHAP, good[rb.VRCHAP], tarfile.REGTYPE), ('manifest.json', json.dumps(
                    {'kind': rb.KIND, 'schema': 1, 'files': {rb.VRCHAP: {'sha256': '0'}}}).encode(), tarfile.REGTYPE)],
                 'damaged'),
                ([('manifest.json', manifest, tarfile.REGTYPE)], 'not a FrameWork')):
            name = self.tar(members)
            with self.assertRaisesRegex(ValueError, why):
                rb.restore_from(name, self.stage)
            self.assertIsNone(rb.pending(self.stage))
        with self.assertRaisesRegex(ValueError, 'Invalid room backup name'):
            rb.restore_from('../../x.tar', self.stage)

    def test_no_playspace_no_backup(self):
        (self.openvr / rb.VRCHAP).unlink()
        with self.assertRaisesRegex(ValueError, 'no playspace'):
            rb.export('', self.openvr, self.exports)

    def test_steamvr_running_reads_process_names(self):
        proc = Path(self.tmp.name) / 'proc'
        (proc / '12').mkdir(parents=True)
        (proc / '12' / 'cmdline').write_bytes(b'/usr/bin/python3\0x\0')
        self.assertFalse(rb.steamvr_running(proc))
        (proc / '13').mkdir()
        (proc / '13' / 'cmdline').write_bytes(b'/opt/steamvr/bin/linuxarm64/vrserver\0-waitformonitor\0')
        self.assertTrue(rb.steamvr_running(proc))


if __name__ == '__main__':
    unittest.main()
