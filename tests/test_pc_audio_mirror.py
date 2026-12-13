"""Mirror Audio on a Linux PC (pc/audio_mirror.py): the headset and the speakers play together.
Direct PipeWire links copy the default output (VR Link's, or the speakers that were the default
before it) to the other, channel by channel: made only while wanted and while VR Link's output is
there, found again after a restart, never doubled, one direction only, and always to a real device
(an effects app's virtual sink is never taken for the speakers)."""
import contextlib
import io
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

FIIO, SPDIF, EFFECTS, HEADSET = 'alsa_output.fiio', 'alsa_output.spdif', 'easyeffects_sink', 'vrlink-sink'
PRIORITY = {FIIO: 1109, SPDIF: 736}  # WirePlumber's priority.session, as on the PC this was found on


class FakePipeWire:
    """pactl and pw-link over a few sinks: (name, description, a device or virtual, channels)."""

    def __init__(self):
        self.sinks = {EFFECTS: ('Easy Effects Sink', False, ('FL', 'FR')), SPDIF: ('Digital Stereo (IEC958)', True, ('FL', 'FR')),
                      FIIO: ('FiiO K5 Pro', True, ('FL', 'FR'))}
        self.default = FIIO
        self.links = {(f'{EFFECTS}:monitor_FL', 'ee_soe_spectrum:input_FL')}  # someone else's
        self.modules = {}  # index: argument
        self.calls = []
        self.missing = ''

    def __call__(self, args, **kwargs):
        assert kwargs.get('timeout') and kwargs.get('capture_output')
        if args[0] == self.missing:
            raise FileNotFoundError(2, 'No such file', args[0])
        self.calls.append(args)
        out = ''
        if args[0] == 'pactl':
            out = self.pactl(args[1:])
        elif args[1:] == ['-l']:
            for output in sorted({output for output, _ in self.links}):
                out += output + '\n' + ''.join(f'  |-> {port}\n' for o, port in sorted(self.links) if o == output)
            for port in sorted({port for _, port in self.links}):
                out += port + '\n' + ''.join(f'  |<- {o}\n' for o, p in sorted(self.links) if p == port)
        elif args[1:] in (['-o'], ['-i']):
            kind = 'monitor' if args[1] == '-o' else 'playback'
            out = ''.join(f'{name}:{kind}_{channel}\n' for name, (_, _, channels) in self.sinks.items() for channel in channels)
        elif args[1] == '-d':
            self.links.remove((args[2], args[3]))
        else:
            assert (args[1], args[2]) not in self.links, 'linked twice'
            self.links.add((args[1], args[2]))
        return subprocess.CompletedProcess(args, 0, out, '')

    def pactl(self, args):
        if args == ['--format=json', 'list', 'sinks']:
            return json.dumps([{'name': name, 'description': description,
                                'properties': {'device.api': 'alsa', 'priority.session': PRIORITY[name]} if device else
                                {'node.virtual': 'true', 'priority.session': 0}}
                               for name, (description, device, _) in self.sinks.items()])
        if args == ['get-default-sink']:
            return self.default + '\n'
        if args == ['list', 'short', 'modules']:
            return ''.join(f'{i}\tmodule-loopback\t{a}\t\n' for i, a in self.modules.items()) + '7\tmodule-null-sink\tx\t\n'
        if args[0] == 'unload-module':
            self.modules.pop(args[1])
            return ''
        raise AssertionError(args)

    def stream(self, on):
        if on:
            self.sinks[HEADSET] = ('Steam Frame (Steam Link)', False, ('FL', 'FR'))
            self.default = HEADSET
        else:
            self.sinks.pop(HEADSET, None)
            self.links = {link for link in self.links if HEADSET not in link[0] + link[1]}
            self.default = FIIO

    def mirror_links(self):
        return {link for link in self.links if HEADSET in link[0] + link[1]}


def links(source, target):
    return {(f'{source}:monitor_{c}', f'{target}:playback_{c}') for c in ('FL', 'FR')}


class AudioMirrorTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'audio_mirror.json'
        self.pw = FakePipeWire()

    def test_vr_link_is_copied_to_the_speakers_only_while_streaming(self):
        pw = self.pw
        mirror = audio_mirror.AudioMirror(self.path, run=pw)
        # Off, and not streaming: the speakers are remembered, nothing is made.
        self.assertEqual(mirror.sync(now=0), {
            'on': False, 'active': False, 'speakers': 'FiiO K5 Pro', 'device': '',
            'devices': [{'name': FIIO, 'label': 'FiiO K5 Pro'}, {'name': SPDIF, 'label': 'Digital Stereo (IEC958)'}],
            'reason': 'Plays while the Frame streams from this PC'})
        # On before streaming: waits for VR Link's output.
        self.assertFalse(mirror.set(True)['active'])
        self.assertEqual(pw.mirror_links(), set())
        # Streaming (VR Link's output is now the default): to the speakers, channel by channel.
        pw.stream(True)
        status = mirror.sync()
        self.assertEqual((status['active'], status['speakers'], status['reason']), (True, 'FiiO K5 Pro', ''))
        self.assertEqual(pw.mirror_links(), links(HEADSET, FIIO))
        # Checked again: kept, not doubled (FakePipeWire refuses a second identical link).
        mirror.sync()
        # A restart finds them again by their ports.
        again = audio_mirror.AudioMirror(self.path, run=pw)
        self.assertTrue(again.on)
        again.sync()
        self.assertEqual(pw.mirror_links(), links(HEADSET, FIIO))
        # Off: removed; other people's links are left alone.
        self.assertFalse(again.set(False)['active'])
        self.assertEqual(pw.links, {(f'{EFFECTS}:monitor_FL', 'ee_soe_spectrum:input_FL')})

    def test_each_change_of_the_copy_is_one_journal_line(self):
        # A device stayed silent in a headset test with nothing to say which links were made.
        pw, err = self.pw, io.StringIO()
        mirror = audio_mirror.AudioMirror(self.path, run=pw)
        pw.stream(True)
        with contextlib.redirect_stderr(err):
            mirror.set(True)
            mirror.sync()  # nothing changed: no line
            mirror.set_device(SPDIF)
            mirror.set(False)
        self.assertEqual(err.getvalue().splitlines(), [
            'FrameWork PC: Mirror Audio copying Steam Frame (Steam Link) to FiiO K5 Pro; Mirror Device Automatic: FiiO K5 Pro',
            'FrameWork PC: Mirror Audio copying Steam Frame (Steam Link) to Digital Stereo (IEC958); '
            'Mirror Device Digital Stereo (IEC958)',
            'FrameWork PC: Mirror Audio no copy (Plays while the Frame streams from this PC); '
            'Mirror Device Digital Stereo (IEC958)'])

    def test_an_effects_apps_sink_is_never_the_speakers(self):
        """EasyEffects' sink (listed first, the default at times) was taken for the speakers: the
        copy went into the effects app, which played it back into VR Link's output, over and over."""
        pw = self.pw
        pw.stream(True)  # first run while streaming: the real device WirePlumber ranks highest
        mirror = audio_mirror.AudioMirror(self.path, run=pw)
        self.assertEqual(mirror.set(True)['speakers'], 'FiiO K5 Pro')
        self.assertEqual(pw.mirror_links(), links(HEADSET, FIIO))
        pw.default = EFFECTS  # not remembered as the speakers, nor copied (it plays on a device of its own)
        status = mirror.sync()
        self.assertNotEqual(json.loads(self.path.read_text())['speakers'], EFFECTS)
        self.assertEqual((status['speakers'], pw.mirror_links()), ('FiiO K5 Pro', set()))

    def test_the_speakers_as_the_default_are_copied_to_the_headset_instead(self):
        pw = self.pw
        mirror = audio_mirror.AudioMirror(self.path, run=pw)
        mirror.set(True)
        pw.stream(True)
        mirror.sync()
        pw.default = FIIO  # the wearer picked the speakers on the PC
        mirror.sync()
        self.assertEqual(pw.mirror_links(), links(FIIO, HEADSET), 'one direction only: the old one is gone')
        pw.stream(False)
        self.assertFalse(mirror.sync()['active'])

    def test_an_old_loopback_is_removed_and_off_is_cheap(self):
        pw = self.pw
        pw.modules['536870916'] = f'source=vrlink-sink.monitor sink={FIIO} sink_input_properties=media.name={audio_mirror.TAG}'
        pw.modules['9'] = 'source=mic sink=x'
        mirror = audio_mirror.AudioMirror(self.path, run=pw)
        mirror.sync(now=100)
        self.assertEqual(pw.modules, {'9': 'source=mic sink=x'})
        # Off: looked at again only every OFF_CHECK_SECONDS (to keep knowing the speakers).
        pw.calls.clear()
        mirror.sync(now=110)
        self.assertEqual(pw.calls, [])
        mirror.sync(now=100 + audio_mirror.OFF_CHECK_SECONDS)
        self.assertTrue(pw.calls)

    def test_a_chosen_mirror_device_is_that_device_or_nothing(self):
        pw = self.pw
        mirror = audio_mirror.AudioMirror(self.path, run=pw)
        mirror.set(True)
        pw.stream(True)
        status = mirror.set_device(SPDIF)
        self.assertEqual((status['device'], status['speakers'], status['active']), (SPDIF, 'Digital Stereo (IEC958)', True))
        self.assertEqual(pw.mirror_links(), links(HEADSET, SPDIF))
        self.assertEqual([d['name'] for d in status['devices']], [FIIO, SPDIF], 'real devices only, best ranked first')
        # Its device gone (switched off): nothing plays there, and it says so; never another device.
        del pw.sinks[SPDIF]
        pw.links = {link for link in pw.links if SPDIF not in link[1]}
        status = mirror.sync()
        self.assertEqual((status['active'], status['reason']), (False, 'Digital Stereo (IEC958) is not connected'))
        self.assertEqual(pw.mirror_links(), set())
        self.assertEqual(status['devices'][-1], {'name': SPDIF, 'label': 'Digital Stereo (IEC958) (not connected)'})
        # Remembered, with its name, after a restart.
        again = audio_mirror.AudioMirror(self.path, run=pw)
        self.assertEqual(again.sync()['reason'], 'Digital Stereo (IEC958) is not connected')
        # Automatic again: the speakers.
        self.assertEqual(again.set_device('')['speakers'], 'FiiO K5 Pro')
        self.assertEqual(pw.mirror_links(), links(HEADSET, FIIO))
        for bad in (7, 'bad name;rm', 'x' * 300):
            with self.assertRaises(ValueError):
                again.set_device(bad)

    def test_another_default_device_is_copied_to_both_and_a_virtual_one_to_none(self):
        pw = self.pw
        mirror = audio_mirror.AudioMirror(self.path, run=pw)
        mirror.set_device(FIIO)
        mirror.set(True)
        pw.stream(True)
        pw.default = SPDIF  # apps play to the S/PDIF output: it plays, and so do the headset and the FiiO
        mirror.sync()
        self.assertEqual(pw.mirror_links(), links(SPDIF, HEADSET))
        self.assertEqual({link for link in pw.links if FIIO in link[1]}, links(SPDIF, FIIO))
        pw.default = EFFECTS  # an effects app's output already plays on a device of its own
        status = mirror.sync()
        self.assertFalse(status['active'])
        self.assertIn('Easy Effects Sink, a virtual output', status['reason'])
        self.assertEqual({link for link in pw.links if 'playback' in link[1] and 'ee_' not in link[1]}, set())

    def test_channels_mono_and_missing_tools(self):
        self.assertEqual(audio_mirror.channel_links('a', 'b', {'a:monitor_FL', 'a:monitor_FR'}, {'b:playback_MONO'}),
                         [('a:monitor_FL', 'b:playback_MONO'), ('a:monitor_FR', 'b:playback_MONO')])
        self.assertEqual(audio_mirror.channel_links('a', 'b', {'a:monitor_FL'}, {'b:playback_RL'}), [])
        for tool in ('pw-link', 'pactl'):
            self.pw.missing = tool
            mirror = audio_mirror.AudioMirror(self.path, run=self.pw)
            self.assertEqual(mirror.set(True)['reason'], f'Needs PipeWire ({tool} was not found)')

    def test_pipewire_not_answering_and_bad_switch(self):
        def broken(args, **kwargs):
            return subprocess.CompletedProcess(args, 1, '', 'Connection failure')
        mirror = audio_mirror.AudioMirror(self.path, run=broken)
        self.assertEqual(mirror.sync()['reason'], 'PipeWire is not answering')
        with self.assertRaises(ValueError):
            mirror.set('yes')


if __name__ == '__main__':
    unittest.main()
