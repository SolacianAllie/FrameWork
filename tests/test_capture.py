"""Capture: recording settings, the encoder's command, saved layouts gaining Capture, the PC's
resumable copy of a recording, and a whole recording with a stand-in encoder and native panel."""
import asyncio
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock
from pathlib import Path
from types import SimpleNamespace

from framework.config import MODULE_PAGES, Store, complete_module_order, default, validate, validate_module_order
from framework.recorder import (Recorder, change_recording, drop_written, encoder_command, recording_settings,
                                validate_capture)
from framework.recording_copy import RecordingCopier, pending

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pc'))
import framework_pc  # noqa: E402


class SettingsTest(unittest.TestCase):
    def test_defaults_and_changes(self):
        settings = recording_settings(None)
        self.assertEqual((settings['fps'], settings['codec'], settings['block_passthrough'], settings['to_pc']),
                         (30, 'hevc', True, False), 'the room stays out by default')
        capture = change_recording({'enabled': True}, {'fps': 60, 'folder': '~/Videos/VR/'})
        self.assertEqual(capture['recording'], {'fps': 60, 'folder': '~/Videos/VR'})
        # Hide while Recording is gone (beta.7): saved settings with its switches still load and
        # lose them on the next change; it cannot be switched on again.
        old = {'enabled': True, 'recording': {'fps': 60, 'hide_panel': True, 'hide_bracers': False, 'hide_visor': True}}
        validate_capture(old)
        self.assertEqual(change_recording(old, {'audio': False})['recording'], {'fps': 60, 'audio': False})
        for bad in ({'fps': 45}, {'quality': 'ultra'}, {'codec': 'av1'}, {'audio': 'yes'}, {'folder': 'Videos'},
                    {'folder': '~/../etc'}, {'colour': 'red'}, {'hide_visor': True}):
            with self.assertRaises(ValueError, msg=bad):
                change_recording({'enabled': True}, bad)
        with self.assertRaises(ValueError):
            validate_capture({'enabled': 'yes'})

    def test_encoder_command(self):
        settings = recording_settings({})
        command = encoder_command(settings, '/run/fifo', '/v/out.mp4')
        self.assertEqual(command[command.index('-video_size') + 1], '1920x1056', 'height a multiple of 32')
        self.assertIn('hevc_v4l2m2m', command)
        self.assertIn('@DEFAULT_MONITOR@', command, "the Frame's sound")
        self.assertNotIn('@DEFAULT_SOURCE@', command)
        self.assertEqual(command[command.index('-b:v') + 1], '30M')
        self.assertIn('+frag_keyframe+default_base_moof+write_colr', command, 'playable if cut off')
        self.assertNotIn('empty_moov', ' '.join(command), "the header waits for the encoder's parameter sets")
        self.assertIn('-shortest', command, 'the sound ends with the video')
        both = encoder_command({**settings, 'microphone': True, 'codec': 'h264', 'fps': 60, 'quality': 'low'}, 'f', 't')
        self.assertIn('h264_v4l2m2m', both)
        self.assertIn('[1:a][2:a]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[a]', both)
        self.assertEqual(both[both.index('-b:v') + 1], '15M')
        silent = encoder_command({**settings, 'audio': False}, 'f', 't')
        self.assertNotIn('-c:a', silent)
        self.assertNotIn('pulse', silent)

    def test_encoder_takes_nv12_as_it_comes(self):
        """The native panel converts on the GPU: ffmpeg converts nothing, and its buffers are bounded."""
        settings = recording_settings({})
        command = encoder_command(settings, '/run/fifo', '/v/out.mp4')
        self.assertEqual(command[command.index('-pix_fmt') + 1], 'nv12')
        self.assertNotIn('-vf', command, 'no CPU conversion')
        self.assertEqual(command[command.index('-thread_queue_size') + 1], '8', 'at most 8 raw frames wait in ffmpeg')
        self.assertEqual(command[command.index('-num_output_buffers') + 1], '6')
        self.assertEqual(command[command.index('-colorspace') + 1], 'bt709', 'tagged as the shader converts')
        self.assertIn('+frag_keyframe+default_base_moof+write_colr', command)
        old = encoder_command(settings, '/run/fifo', '/v/out.mp4', source='rgba')
        self.assertEqual(old[old.index('-pix_fmt') + 1], 'rgba', 'an older native panel still records')
        self.assertIn('scale=out_color_matrix=bt709:out_range=tv,format=nv12', old)

    @unittest.skipUnless(shutil.which('glslangValidator'), 'glslangValidator not installed')
    def test_shader_header_matches_its_source(self):
        with tempfile.TemporaryDirectory() as folder:
            built = Path(folder) / 'spv.hpp'
            subprocess.run(['glslangValidator', '-V', '--target-env', 'vulkan1.1', '--vn', 'kCaptureNv12Spirv', '-o',
                            str(built), str(ROOT / 'native/overlay/capture_nv12.comp')], check=True, capture_output=True)

            def words(text):
                return text[text.index('{'):]
            self.assertEqual(words(built.read_text()), words((ROOT / 'native/overlay/capture_nv12.spv.hpp').read_text()),
                             'run tools/build_capture_shader.sh after changing capture_nv12.comp')

    def test_written_pages_are_dropped(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'r.mp4'
            path.write_bytes(b'x' * 4096)
            with mock.patch('os.posix_fadvise') as advise:
                drop_written(path)
            self.assertEqual(advise.call_args[0][1:], (0, 0, os.POSIX_FADV_DONTNEED))
            drop_written(Path(folder) / 'missing.mp4')  # gone already: nothing happens


class LayoutTest(unittest.TestCase):
    def test_saved_layouts_gain_capture(self):
        old_order = ['home', 'cooling', 'diagnostics', 'devices', 'controls', 'screens', 'customization', 'tweaks']
        validate_module_order(old_order)
        self.assertEqual(complete_module_order(old_order), list(MODULE_PAGES), 'placed before Tweaks')
        # Capture, then Playspaces (added since), both before Tweaks wherever it is.
        self.assertEqual(complete_module_order(['tweaks', *old_order[:-1]])[:3], ['capture', 'playspaces', 'tweaks'])
        # Tweaks (now in Settings and Controls) may be left out; any other page may not.
        validate_module_order(old_order[:-1])
        with self.assertRaises(ValueError):
            validate_module_order(old_order[1:])
        with self.assertRaises(ValueError):
            validate_module_order(old_order + ['home'])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'config.json'
            saved = default()
            del saved['modules']['capture']
            saved['modules']['dock_folders']['module_order'] = old_order
            path.write_text(json.dumps(saved))
            store = Store(path)
            self.assertFalse(store.recovered)
            self.assertEqual(store.state['modules']['capture'], {'enabled': True})
            self.assertEqual(store.state['modules']['dock_folders']['module_order'], list(MODULE_PAGES))
            validate(store.state)


class PcCopyTest(unittest.TestCase):
    def test_pieces_resume_and_finish(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            data = os.urandom(3000)
            save = lambda offset, piece: framework_pc.save_recording_chunk('FrameWork_1.mp4', offset, len(data), piece, root)
            self.assertEqual(save(0, b''), {'have': 0, 'done': False}, 'an empty piece asks how much is there')
            self.assertEqual(save(0, data[:1000]), {'have': 1000, 'done': False})
            self.assertEqual(save(0, data[:1000]), {'have': 1000, 'done': False}, 'a repeat writes nothing')
            self.assertEqual(save(2000, data[2000:]), {'have': 1000, 'done': False}, 'out of order: says where to go on')
            done = save(1000, data[1000:])
            self.assertTrue(done['done'])
            self.assertEqual((root / 'Recordings' / 'FrameWork_1.mp4').read_bytes(), data)
            self.assertTrue(save(0, b'')['done'], 'already there')
            self.assertEqual(list((root / 'Recordings').glob('.*.part')), [])
            for name, offset, total in (('../x.mp4', 0, 10), ('a.exe', 0, 10), ('a.mp4', 11, 10), ('a.mp4', 0, 0)):
                with self.assertRaises(ValueError):
                    framework_pc.save_recording_chunk(name, offset, total, b'', root)

    def test_copier_sends_in_pieces_and_carries_on(self):
        with tempfile.TemporaryDirectory() as folder:
            frame, pc = Path(folder) / 'frame', Path(folder) / 'pc'
            frame.mkdir()
            data = os.urandom(50_000)
            (frame / 'FrameWork_2.mp4').write_bytes(data)
            os.utime(frame / 'FrameWork_2.mp4', (1, 1))
            (frame / 'FrameWork_3.mp4').write_bytes(b'busy')
            os.utime(frame / 'FrameWork_3.mp4', (1, 1))
            calls = []

            class Companion:
                fail_after = 2

                def paired(self):
                    return True

                def send_file(self, route, name, piece, extra):
                    calls.append(len(piece))
                    if len(calls) == self.fail_after:
                        raise ConnectionError('Wi-Fi gone')
                    return framework_pc.save_recording_chunk(name, int(extra['X-FrameWork-Offset']),
                                                             int(extra['X-FrameWork-Total']), piece, pc)
            import framework.recording_copy as recording_copy
            original = recording_copy.CHUNK
            recording_copy.CHUNK = 20_000
            try:
                copier = RecordingCopier(Companion(), Path(folder) / 'sent.json', lambda: (str(frame), True, 'FrameWork_3.mp4'))
                self.assertFalse(asyncio.run(copier.copy_pending()), 'cut off')
                self.assertIn('Wi-Fi gone', copier.status()['error'])
                self.assertTrue(asyncio.run(copier.copy_pending()), 'carries on')
            finally:
                recording_copy.CHUNK = original
            self.assertEqual((pc / 'Recordings' / 'FrameWork_2.mp4').read_bytes(), data)
            self.assertEqual(copier.sent, ['FrameWork_2.mp4'], 'the recording being made is left alone')
            self.assertEqual(pending(str(frame), set(copier.sent), 'FrameWork_3.mp4'), [])


# An ffmpeg that does not end with the FIFO (with the Frame's sound, the real one does, through
# -shortest): it only finishes when interrupted, which the recorder does after a moment.
FAKE_FFMPEG = r'''#!/usr/bin/env python3
import sys, time
args = sys.argv[1:]
fifo = args[args.index('-i') + 1]
with open(fifo, 'rb') as source:
    data = source.read()
try:
    while 'pulse' in args:
        time.sleep(0.05)
except KeyboardInterrupt:
    pass
with open(args[-1], 'wb') as out:
    out.write(b'MP4' + data)
'''


class FakeGuard:
    """framework.steam_room_view.RoomGuard: SteamVR's UI answers from `room` (None: unreachable)."""
    room = None
    looks = released = 0

    async def look(self):
        FakeGuard.looks += 1
        on = FakeGuard.room['on'] if FakeGuard.room is not None else None
        return None if on is None or FakeGuard.room.get('ui') is False else {'showing': on, 'enabled': on, 'refused': 0}

    async def release(self):
        FakeGuard.released += 1


class RecorderTest(unittest.TestCase):
    def setUp(self):
        patch = mock.patch('framework.recorder.RoomGuard', FakeGuard)
        patch.start()
        self.addCleanup(patch.stop)
        FakeGuard.room, FakeGuard.looks, FakeGuard.released = None, 0, 0

    def test_start_and_stop(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            (folder / 'bin').mkdir()
            ffmpeg = folder / 'bin' / 'ffmpeg'
            ffmpeg.write_text(FAKE_FFMPEG)
            ffmpeg.chmod(0o755)
            sent, saved, room = [], [], {'on': True}
            FakeGuard.room = room

            class Overlay:
                writer = None
                capture_formats = ('rgba', 'nv12')

                async def send(self, message):
                    sent.append(message)
                    if message['type'] == 'capture_start':
                        self.writer = await asyncio.to_thread(open, message['fifo'], 'wb')
                        self.writer.write(b'frames')
                        self.writer.flush()
                    elif message['type'] == 'capture_stop' and self.writer:
                        self.writer.close()

            class Controls:
                async def room_view_now(self):
                    return room['on']

                async def passthrough(self, on):
                    room['on'] = on

            capture = {'enabled': True, 'recording': {'folder': str(folder / 'Recordings')}}
            app = SimpleNamespace(store=SimpleNamespace(state={'modules': {'capture': capture}}), overlay=Overlay(),
                                  controls=Controls(), module_enabled=lambda name: True, content_root=lambda: str(folder),
                                  recording_changed=lambda: None, recording_saved=saved.append)

            async def scenario():
                recorder = Recorder(app)
                name = await recorder.start()
                self.assertTrue(recorder.recording())
                self.assertFalse(room['on'], 'Block Passthrough: the room went off')
                self.assertEqual(recorder.status()['file'], name)
                await asyncio.sleep(0.1)
                began = time.monotonic()
                self.assertEqual(await recorder.toggle(), name, 'Stop answers at once')
                self.assertLess(time.monotonic() - began, 0.5)
                self.assertEqual((recorder.status()['recording'], recorder.status()['stopping']), (False, True),
                                 'the buttons show stopped while the file is finished')
                self.assertEqual(await recorder.toggle(), name, 'a second press does not start another')
                await recorder.stopper
                self.assertLess(time.monotonic() - began, 4, 'the sound does not hold it up')
                self.assertFalse(recorder.recording())
                self.assertEqual(recorder.last, name)
                return name

            path = os.environ['PATH']
            os.environ['PATH'] = str(folder / 'bin') + os.pathsep + path
            try:
                name = asyncio.run(scenario())
            finally:
                os.environ['PATH'] = path
            self.assertEqual((folder / 'Recordings' / name).read_bytes(), b'MP4frames')
            self.assertTrue(room['on'], 'the room comes back after')
            self.assertEqual(saved, [folder / 'Recordings' / name])
            kinds = [message['type'] for message in sent]
            self.assertEqual(kinds, ['capture_start', 'capture_stop'], 'nothing of FrameWork is hidden while recording')
            self.assertEqual(sent[0]['width'], 1920)
            self.assertEqual(sent[0]['format'], 'nv12', 'the panel converts on the GPU')
            self.assertTrue(sent[0]['blank'], 'black while the room fades out')
            self.assertEqual(sent[0]['delay'], 12, 'frames wait 0.4 s, so a blank covers them too')
            self.assertEqual(FakeGuard.released, 1, "SteamVR's own switch given back")


    def test_room_that_will_not_go_off_is_blacked_out(self):
        """Block Passthrough when SteamVR keeps the room on: black frames until it is really gone."""
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            (folder / 'bin').mkdir()
            ffmpeg = folder / 'bin' / 'ffmpeg'
            ffmpeg.write_text(FAKE_FFMPEG)
            ffmpeg.chmod(0o755)
            sent, room, asked = [], {'on': True}, []
            FakeGuard.room = room

            class Overlay:
                writer = None

                async def send(self, message):
                    sent.append(message)
                    if message['type'] == 'capture_start':
                        self.writer = await asyncio.to_thread(open, message['fifo'], 'wb')
                    elif message['type'] == 'capture_stop' and self.writer:
                        self.writer.close()

            class Controls:
                async def room_view_now(self):
                    if room['on'] is None:
                        raise ValueError('SteamVR did not say')
                    return room['on']

                async def passthrough(self, on):
                    asked.append(on)   # sent, but SteamVR does not do it

            capture = {'enabled': True, 'recording': {'folder': str(folder / 'Recordings')}}
            app = SimpleNamespace(store=SimpleNamespace(state={'modules': {'capture': capture}}), overlay=Overlay(),
                                  controls=Controls(), module_enabled=lambda name: True, content_root=lambda: str(folder),
                                  recording_changed=lambda: None, recording_saved=lambda path: None)

            def blanks():
                return [m['on'] for m in sent if m['type'] == 'capture_blank']

            async def scenario():
                recorder = Recorder(app)
                await recorder.start()
                start = next(m for m in sent if m['type'] == 'capture_start')
                self.assertTrue(start['blank'], 'starts black while the room shows')
                room['on'] = False
                await asyncio.sleep(0.3)
                self.assertEqual(blanks(), [], 'still black while the room fades out')
                await asyncio.sleep(0.6)
                self.assertEqual(blanks(), [False], 'the view goes in once the room is gone')
                room['on'] = True
                await asyncio.sleep(0.25)
                self.assertEqual(blanks(), [False, True], 'black again as soon as the room is back')
                room['on'] = None
                await asyncio.sleep(0.8)
                self.assertEqual(blanks(), [False, True], 'still black while SteamVR cannot say')
                room['on'], room['ui'] = False, False
                await asyncio.sleep(0.9)
                self.assertEqual(blanks(), [False, True, False], "Controls' answer when SteamVR's UI is away")
                self.assertTrue(recorder.blocks_room())
                capture['recording']['block_passthrough'] = False
                room['ui'] = True
                room['on'] = True
                await asyncio.sleep(0.3)
                self.assertFalse(recorder.blocks_room(), 'Block Passthrough switched off while recording')
                self.assertEqual(blanks(), [False, True, False], 'and the room is allowed in')
                capture['recording']['block_passthrough'] = True
                await asyncio.sleep(0.3)
                self.assertTrue(recorder.blocks_room())
                self.assertEqual(blanks(), [False, True, False, True], 'switched back on: black at once')
                await recorder.stop()
                self.assertFalse(recorder.blanked)

            path = os.environ['PATH']
            os.environ['PATH'] = str(folder / 'bin') + os.pathsep + path
            try:
                asyncio.run(scenario())
            finally:
                os.environ['PATH'] = path
            self.assertGreaterEqual(len(asked), 2)
            self.assertEqual(set(asked[:-1]), {False}, 'asked off while recording')
            self.assertIs(asked[-1], True, 'and the room put back after')


if __name__ == '__main__':
    unittest.main()
