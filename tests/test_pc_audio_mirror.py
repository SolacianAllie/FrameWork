"""Mirror Audio on a Linux PC (pc/audio_mirror.py): the headset and the speakers play together. A
PipeWire loopback copies the default output (VR Link's, or the speakers that were the default before
it) to the other, made only while wanted and while VR Link's output is
there, found again after a restart, and never doubled."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pc'))
sys.path.insert(1, str(ROOT / 'framework'))  # the shared modules (pc/app-files.txt)
import audio_mirror  # noqa: E402


class FakePipeWire:
    def __init__(self):
        self.sinks = {'easyeffects_sink': 'Easy Effects Sink', 'alsa_output.fiio': 'FiiO K5 Pro'}
        self.default = 'alsa_output.fiio'
        self.modules = {}  # index: argument
        self.next = 500
        self.calls = []

    def __call__(self, args, **kwargs):
        assert args[0] == 'pactl' and kwargs.get('timeout')
        args = args[1:]
        self.calls.append(args)
        out = ''
        if args == ['--format=json', 'list', 'sinks']:
            out = json.dumps([{'name': n, 'description': d} for n, d in self.sinks.items()])
        elif args == ['get-default-sink']:
            out = self.default + '\n'
        elif args == ['list', 'short', 'modules']:
            out = ''.join(f'{i}\tmodule-loopback\t{a}\t\n' for i, a in self.modules.items()) + '7\tmodule-null-sink\tx\t\n'
        elif args[:2] == ['load-module', 'module-loopback']:
            self.modules[str(self.next)] = ' '.join(args[2:])
            out = f'{self.next}\n'
            self.next += 1
        elif args[0] == 'unload-module':
            self.modules.pop(args[1])
        else:
            raise AssertionError(args)
        return subprocess.CompletedProcess(args, 0, out, '')

    def stream(self, on):
        if on:
            self.sinks['vrlink-sink'] = 'Steam Frame (Steam Link)'
            self.default = 'vrlink-sink'
        else:
            self.sinks.pop('vrlink-sink', None)
            self.default = 'alsa_output.fiio'


class AudioMirrorTests(unittest.TestCase):
    def test_mirrors_vr_link_to_the_speakers_only_while_streaming(self):
        with tempfile.TemporaryDirectory() as tmp:
            pw = FakePipeWire()
            mirror = audio_mirror.AudioMirror(Path(tmp) / 'audio_mirror.json', run=pw)
            # Off, and not streaming: the speakers are remembered, nothing is made.
            self.assertEqual(mirror.sync(), {'on': False, 'active': False, 'speakers': 'FiiO K5 Pro',
                                             'reason': 'Plays while the Frame streams from this PC'})
            # On before streaming: waits for VR Link's output.
            self.assertFalse(mirror.set(True)['active'])
            self.assertEqual(pw.modules, {})
            # Streaming (VR Link's output is now the default): to the speakers that were the default.
            pw.stream(True)
            status = mirror.sync()
            self.assertEqual((status['active'], status['speakers']), (True, 'FiiO K5 Pro'))
            (argument,) = pw.modules.values()
            self.assertTrue(argument.startswith('source=vrlink-sink.monitor sink=alsa_output.fiio '))
            self.assertIn(audio_mirror.TAG, argument)
            # Checked again: kept, not doubled.
            mirror.sync()
            self.assertEqual(len(pw.modules), 1)
            # A restart finds it again by its tag.
            again = audio_mirror.AudioMirror(Path(tmp) / 'audio_mirror.json', run=pw)
            self.assertTrue(again.on)
            again.sync()
            self.assertEqual(len(pw.modules), 1)
            # Off: removed (another loopback is left alone).
            pw.modules['9'] = 'source=mic sink=x'
            self.assertFalse(again.set(False)['active'])
            self.assertEqual(pw.modules, {'9': 'source=mic sink=x'})

    def test_speakers_gone_or_stream_ended(self):
        with tempfile.TemporaryDirectory() as tmp:
            pw = FakePipeWire()
            pw.stream(True)  # first run while streaming: the first output that is not VR Link's
            mirror = audio_mirror.AudioMirror(Path(tmp) / 'm.json', run=pw)
            self.assertEqual(mirror.set(True)['speakers'], 'Easy Effects Sink')
            pw.stream(False)
            self.assertFalse(mirror.sync()['active'])
            self.assertEqual(pw.modules, {})
            # Streaming with the speakers left as the default: they are copied to the headset instead.
            pw.sinks['vrlink-sink'] = 'Steam Frame (Steam Link)'
            mirror.sync()
            self.assertTrue(next(iter(pw.modules.values())).startswith('source=alsa_output.fiio.monitor sink=vrlink-sink '))
            pw.stream(False)
            mirror.sync()
            # Now the real default is seen and remembered for the next stream.
            pw.stream(True)
            self.assertEqual(mirror.sync()['speakers'], 'FiiO K5 Pro')
            self.assertIn('sink=alsa_output.fiio ', next(iter(pw.modules.values())))

    def test_pipewire_not_answering_and_bad_switch(self):
        with tempfile.TemporaryDirectory() as tmp:
            def broken(args, **kwargs):
                raise FileNotFoundError('pactl')
            mirror = audio_mirror.AudioMirror(Path(tmp) / 'm.json', run=broken)
            self.assertEqual(mirror.sync()['reason'], 'PipeWire is not answering')
            with self.assertRaises(ValueError):
                mirror.set('yes')


if __name__ == '__main__':
    unittest.main()
