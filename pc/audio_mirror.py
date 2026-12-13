"""Mirror Audio (Linux): while the Frame streams from this PC, the sound plays in the headset and on
a device of the PC's (the Mirror Device) together.

The copy is a set of direct PipeWire links (pw-link), one per channel, from one output's monitor
ports to another output's playback ports. Links, not a playback stream: nothing that moves streams
(an effects app processing every output, as EasyEffects can; WirePlumber restoring an app's last
output) can take the copy somewhere else, where it could reach its own source and repeat.

The copy is always from the default output (what apps play to) to whichever of the headset (VR
Link's output, `vrlink-sink`, which SteamVR makes the default while streaming) and the Mirror Device
is not the default: usually the headset to the device; the device to the headset when the device is
the default; both when another device is. One source only, so the copy never reaches itself. A
virtual default (an effects app's sink) is not copied: its sound already goes to a device of its own.

The Mirror Device is a real device (an output with a `device.api`: ALSA, Bluetooth), never a
virtual one. Chosen (`set_device`), it is that device or nothing: one not connected is said so,
never swapped for another. Automatic (''), it is the device that was the default before VR Link
took it, remembered whenever a device is the default, else the one WirePlumber ranks highest.
The choices are kept in `path`. The links are made whenever VR Link's output is there and removed
when they are not wanted. Links persist on their own; links from an earlier run are found again by
their ports. A loopback module left by an older version (tagged TAG) is removed. (On Windows,
SteamVR mirrors audio itself: framework_pc.py sets audio/enablePlaybackMirror instead.)

Standard library only."""
import json
import re
import subprocess
import sys
import threading
import time
from pathlib import Path
import storage

VR_SINKS = ('vrlink-sink',)
TAG = 'framework-audio-mirror'  # the loopback module versions before 1.2.2 made
MONITOR, PLAYBACK = 'monitor_', 'playback_'
OFF_CHECK_SECONDS = 30  # while off: how often the outputs are looked at (the device list, the speakers)
SINK_NAME = re.compile(r'^[A-Za-z0-9_.:@+-]{1,255}$')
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
        text = lambda key: saved.get(key) if isinstance(saved.get(key), str) else ''
        self.speakers = text('speakers') or None   # the device last seen as the default (Automatic)
        self.device = text('device') if SINK_NAME.match(text('device')) else ''  # the chosen device; '' Automatic
        self.labels = {self.device: text('device_label')} if self.device and text('device_label') else {}
        self.state = {'active': False, 'speakers': None, 'devices': [], 'reason': ''}
        self.checked_at = float('-inf')  # the first check also removes what an earlier run left

    def public(self):
        return {'on': self.on, 'device': self.device, **self.state}

    def set(self, on):
        if type(on) is not bool:
            raise ValueError('Mirror Audio must be on or off')
        with self.lock:
            self.on = on
            self.checked_at = float('-inf')
            self._save()
        return self.sync()

    def set_device(self, name):
        """The Mirror Device by its output name, or '' for Automatic."""
        if not isinstance(name, str) or (name and not SINK_NAME.match(name)):
            raise ValueError('Invalid mirror device')
        with self.lock:
            self.device = name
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
                self._failed(f'Needs PipeWire ({missing} was not found)')
            except FAILED:
                self._failed('PipeWire is not answering')
            return self.public()

    def _failed(self, reason):
        self.state = {**self.state, 'active': False, 'reason': reason}

    def _sync(self, first=False):
        sinks = [sink for sink in json.loads(self._run('pactl', '--format=json', 'list', 'sinks'))
                 if isinstance(sink, dict) and isinstance(sink.get('name'), str)]
        names = {sink['name']: sink.get('description') or sink['name'] for sink in sinks}
        # Real devices, the one WirePlumber ranks highest first (the speakers when none is remembered).
        devices = [sink['name'] for sink in sorted(sinks, key=priority, reverse=True)
                   if is_device(sink) and sink['name'] not in VR_SINKS]
        self.labels.update({name: names[name] for name in devices})
        default = self._run('pactl', 'get-default-sink').strip()
        if default in devices and default != self.speakers:
            self.speakers = default
            self._save()
        if self.device:
            device = self.device if self.device in devices else None
        else:
            device = self.speakers if self.speakers in devices else next(iter(devices), None)
        headset = next((name for name in VR_SINKS if name in names), None)
        source = default if default == headset or default in devices else None  # never a virtual output
        targets = [name for name in (headset, device) if name and name != source]
        if first:
            self._remove_old_loopbacks()
        links = parse_links(self._run('pw-link', '-l'))
        ours = {link for link in links if self._mirror_link(link, devices)}
        want = set()
        if self.on and headset and device and source:
            outputs = set(self._run('pw-link', '-o').split())
            inputs = set(self._run('pw-link', '-i').split())
            for target in targets:
                want |= set(channel_links(source, target, outputs, inputs))
        for output, port in sorted(ours - want):
            self._run('pw-link', '-d', output, port)
        for output, port in sorted(want - links):
            self._run('pw-link', output, port)
        listed = [{'name': name, 'label': self.labels[name]} for name in devices]
        if self.device and self.device not in devices:
            listed.append({'name': self.device, 'label': self._label(self.device) + ' (not connected)'})
        self.state = {'active': bool(want), 'speakers': self._label(device) if device else None, 'devices': listed,
                      'reason': self._reason(want, headset, device, source, names.get(default, default))}
        if want != ours:
            self._log_change(want, source, names, device)

    def _reason(self, want, headset, device, source, default):
        if want:
            return ''
        if self.device and not device:
            return f'{self._label(self.device)} is not connected'
        if not device:
            return 'No speakers found'
        if not headset or not self.on:
            return 'Plays while the Frame streams from this PC'
        if not source:
            return f'The PC plays to {default}, a virtual output: choose the headset or a device as the default'
        return 'The headset and the Mirror Device have no channel in common'

    def _log_change(self, want, source, names, device):
        """One journal line whenever the copy changes: where it goes, or why there is none."""
        label = lambda name: names.get(name, name)
        if want:
            targets = sorted({port.rpartition(':')[0] for _, port in want})
            text = f'copying {label(source)} to {", ".join(label(name) for name in targets)}'
        else:
            text = 'no copy' + (f' ({self.state["reason"]})' if self.state.get('reason') else '')
        chosen = label(self.device) if self.device else f'Automatic: {label(device) if device else "none"}'
        print(f'FrameWork PC: Mirror Audio {text}; Mirror Device {chosen}', file=sys.stderr, flush=True)

    def _label(self, name):
        return self.labels.get(name) or name

    @staticmethod
    def _mirror_link(link, devices):
        """A link this makes: between VR Link's output and a device, or two devices (the default's copy)."""
        output, port = link
        node, _, channel = output.rpartition(':')
        target, _, other = port.rpartition(':')
        if not (channel.startswith(MONITOR) and other.startswith(PLAYBACK)) or node == target:
            return False
        ends = (*VR_SINKS, *devices)
        return node in ends and target in ends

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
            storage.write_json(self.path, {'on': self.on, 'speakers': self.speakers, 'device': self.device,
                                           'device_label': self.labels.get(self.device, '')})
        except OSError:
            pass
