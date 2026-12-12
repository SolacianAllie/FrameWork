"""Mirror Audio (Linux): while the Frame streams from this PC, the sound plays in the headset and on
the PC's speakers together.

The copy is a set of direct PipeWire links (pw-link), one per channel, from one output's monitor
ports to the other output's playback ports. Links, not a playback stream: nothing that moves
streams (an effects app processing every output, as EasyEffects can; WirePlumber restoring an app's
last output) can take the copy somewhere else, where it could reach its own source and repeat.

Usually VR Link's output (`vrlink-sink`, which SteamVR makes the default while streaming) is copied
to the speakers. If the speakers are the default instead, they are copied to the headset. Only one
direction at a time, so the copy never feeds itself.

The speakers are a real device (an output with a `device.api`: ALSA, Bluetooth), never a virtual
one such as an effects app's sink: the device that was the default before VR Link took it,
remembered whenever a device is the default. The choice is kept in `path`. The links are made
whenever VR Link's output is there and removed when they are not wanted. Links persist on their
own; links from an earlier run are found again by their ports. A loopback module left by an older
version (tagged TAG) is removed. (On Windows, SteamVR mirrors audio itself: framework_pc.py sets
audio/enablePlaybackMirror instead.)

Standard library only."""
import json
import subprocess
import threading
import time
from pathlib import Path
import storage

VR_SINKS = ('vrlink-sink',)
TAG = 'framework-audio-mirror'  # the loopback module versions before 1.2.2 made
MONITOR, PLAYBACK = 'monitor_', 'playback_'
OFF_CHECK_SECONDS = 30  # while off: how often the default output is looked at (to know the speakers)
FAILED = (OSError, RuntimeError, ValueError, subprocess.SubprocessError)


def is_device(sink):
    """A real output device (ALSA, Bluetooth), not a virtual sink (an effects app's, a null sink)."""
    properties = sink.get('properties')
    return isinstance(properties, dict) and bool(properties.get('device.api'))


def priority(sink):
    """WirePlumber's own ranking of an output (priority.session: what it picks when nothing is chosen)."""
    try:
        return int(sink['properties'].get('priority.session', 0))
    except (KeyError, TypeError, ValueError, AttributeError):
        return 0


def parse_links(listing):
    """`pw-link -l` as {(output port, input port)}."""
    links, port = set(), None
    for line in listing.splitlines():
        text = line.strip()
        if not line[:1].isspace():
            port = text
        elif port and text.startswith('|->'):
            links.add((port, text[3:].strip()))
    return links


def channel_links(source, target, outputs, inputs):
    """The links copying `source` to `target`: each monitor channel to the same playback channel
    (to a mono output's only channel)."""
    monitors = sorted(port for port in outputs if port.startswith(f'{source}:{MONITOR}'))
    found = []
    for port in monitors:
        channel = port[len(f'{source}:{MONITOR}'):]
        for name in (f'{target}:{PLAYBACK}{channel}', f'{target}:{PLAYBACK}MONO'):
            if name in inputs:
                found.append((port, name))
                break
    return found


class AudioMirror:
    def __init__(self, path, run=subprocess.run):
        self.path, self.run = Path(path), run
        self.lock = threading.Lock()
        saved = storage.read_json(self.path, {}, dict)
        self.on = saved.get('on') is True
        self.speakers = saved.get('speakers') if isinstance(saved.get('speakers'), str) else None
        self.state = {'active': False, 'speakers': None, 'reason': ''}
        self.checked_at = float('-inf')  # the first check also removes what an earlier run left

    def public(self):
        return {'on': self.on, **self.state}

    def set(self, on):
        if type(on) is not bool:
            raise ValueError('Mirror Audio must be on or off')
        with self.lock:
            self.on = on
            self.checked_at = float('-inf')
            self._save()
        return self.sync()

    def sync(self, now=None):
        """Makes the links match the choice; returns public(). While off, only every OFF_CHECK_SECONDS."""
        with self.lock:
            now = time.monotonic() if now is None else now
            if not self.on and now - self.checked_at < OFF_CHECK_SECONDS:
                return self.public()
            first = self.checked_at == float('-inf')
            self.checked_at = now
            try:
                self._sync(first)
            except FileNotFoundError as exc:
                missing = 'pw-link' if 'pw-link' in str(exc) else 'pactl'
                self.state = {'active': False, 'speakers': None, 'reason': f'Needs PipeWire ({missing} was not found)'}
            except FAILED:
                self.state = {'active': False, 'speakers': None, 'reason': 'PipeWire is not answering'}
            return self.public()

    def _sync(self, first=False):
        sinks = [sink for sink in json.loads(self._run('pactl', '--format=json', 'list', 'sinks'))
                 if isinstance(sink, dict) and isinstance(sink.get('name'), str)]
        names = {sink['name']: sink.get('description') or sink['name'] for sink in sinks}
        # Real devices, the one WirePlumber ranks highest first (the speakers when none is remembered).
        devices = [sink['name'] for sink in sorted(sinks, key=priority, reverse=True)
                   if is_device(sink) and sink['name'] not in VR_SINKS]
        default = self._run('pactl', 'get-default-sink').strip()
        if default in devices and default != self.speakers:
            self.speakers = default
            self._save()
        speakers = self.speakers if self.speakers in devices else next(iter(devices), None)
        headset = next((name for name in VR_SINKS if name in names), None)
        # From the default (what apps play to) to the other, so both play whichever is the default.
        source, target = (speakers, headset) if default == speakers else (headset, speakers)
        if first:
            self._remove_old_loopbacks()
        links = parse_links(self._run('pw-link', '-l'))
        ours = {link for link in links if self._mirror_link(link, devices)}
        want = set()
        if self.on and headset and speakers:
            outputs = set(self._run('pw-link', '-o').split())
            inputs = set(self._run('pw-link', '-i').split())
            want = set(channel_links(source, target, outputs, inputs))
        for output, port in sorted(ours - want):
            self._run('pw-link', '-d', output, port)
        for output, port in sorted(want - links):
            self._run('pw-link', output, port)
        if want:
            reason = ''
        elif self.on and headset and speakers:
            reason = 'The headset and the speakers have no channel in common'
        else:
            reason = 'Plays while the Frame streams from this PC' if speakers else 'No speakers found'
        self.state = {'active': bool(want), 'speakers': names.get(speakers), 'reason': reason}

    @staticmethod
    def _mirror_link(link, devices):
        """A link this makes: VR Link's output to a device, or a device to VR Link's output."""
        output, port = link
        node, _, channel = output.rpartition(':')
        target, _, other = port.rpartition(':')
        if not (channel.startswith(MONITOR) and other.startswith(PLAYBACK)):
            return False
        return (node in VR_SINKS and target in devices) or (node in devices and target in VR_SINKS)

    def _remove_old_loopbacks(self):
        for line in self._run('pactl', 'list', 'short', 'modules').splitlines():
            parts = line.split('\t')
            if len(parts) >= 3 and parts[1] == 'module-loopback' and TAG in parts[2]:
                self._run('pactl', 'unload-module', parts[0])

    def _run(self, *args):
        result = self.run(list(args), capture_output=True, text=True, timeout=3)
        if result.returncode:
            raise RuntimeError((result.stderr or '').strip()[:200] or f'{args[0]} failed')
        return result.stdout

    def _save(self):
        try:
            storage.write_json(self.path, {'on': self.on, 'speakers': self.speakers})
        except OSError:
            pass
