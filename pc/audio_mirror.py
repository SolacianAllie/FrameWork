"""Mirror Audio (Linux): while the Frame streams from this PC, the sound plays in the headset and on
the PC's speakers together.

A PipeWire loopback (pactl's module-loopback) copies the default output to the other one. Usually
VR Link's output (`vrlink-sink`, which SteamVR makes the default while streaming) is copied to the
speakers: the output that was the default before VR Link took it, remembered whenever another output
is the default. If the speakers are the default instead, they are copied to the headset. The choice
is kept in `path`; the loopback is made whenever VR Link's output is there and removed when it is not
wanted. One left from an earlier run is found again by its tag. (On Windows, SteamVR mirrors audio
itself: framework_pc.py sets audio/enablePlaybackMirror instead.)

Standard library only."""
import json
import os
import subprocess
import threading
from pathlib import Path

VR_SINKS = ('vrlink-sink',)
TAG = 'framework-audio-mirror'
LATENCY_MS = 60
FAILED = (OSError, RuntimeError, ValueError, subprocess.SubprocessError)


class AudioMirror:
    def __init__(self, path, run=subprocess.run):
        self.path, self.run = Path(path), run
        self.lock = threading.Lock()
        try:
            saved = json.loads(self.path.read_text('utf-8'))
        except (OSError, ValueError):
            saved = {}
        saved = saved if isinstance(saved, dict) else {}
        self.on = saved.get('on') is True
        self.speakers = saved.get('speakers') if isinstance(saved.get('speakers'), str) else None
        self.state = {'active': False, 'speakers': None, 'reason': ''}

    def public(self):
        return {'on': self.on, **self.state}

    def set(self, on):
        if type(on) is not bool:
            raise ValueError('Mirror Audio must be on or off')
        with self.lock:
            self.on = on
            self._save()
        return self.sync()

    def sync(self):
        """Makes the loopback match the choice; returns public()."""
        with self.lock:
            try:
                self._sync()
            except FAILED:
                self.state = {'active': False, 'speakers': None, 'reason': 'PipeWire is not answering'}
            return self.public()

    def _sync(self):
        sinks = json.loads(self._pactl('--format=json', 'list', 'sinks'))
        names = {sink['name']: sink.get('description') or sink['name'] for sink in sinks
                 if isinstance(sink, dict) and isinstance(sink.get('name'), str)}
        default = self._pactl('get-default-sink').strip()
        if default in names and default not in VR_SINKS and default != self.speakers:
            self.speakers = default
            self._save()
        speakers = self.speakers if self.speakers in names else next((n for n in names if n not in VR_SINKS), None)
        headset = next((name for name in VR_SINKS if name in names), None)
        # From the default (what apps play to) to the other, so both play whichever is the default.
        source, target = (speakers, headset) if default == speakers else (headset, speakers)
        ours = self._ours()
        want = f'source={source}.monitor sink={target} ' if self.on and headset and speakers else None
        for index, argument in ours:
            if want is None or not argument.startswith(want):
                self._pactl('unload-module', index)
        if want and not any(argument.startswith(want) for _, argument in ours):
            self._pactl('load-module', 'module-loopback', f'source={source}.monitor', f'sink={target}',
                        f'latency_msec={LATENCY_MS}', 'source_dont_move=true', 'sink_dont_move=true',
                        f'sink_input_properties=media.name={TAG}')
        reason = '' if want else 'Plays while the Frame streams from this PC' if speakers else 'No speakers found'
        self.state = {'active': bool(want), 'speakers': names.get(speakers), 'reason': reason}

    def _ours(self):
        """[(index, argument)] of the loopbacks this made."""
        found = []
        for line in self._pactl('list', 'short', 'modules').splitlines():
            parts = line.split('\t')
            if len(parts) >= 3 and parts[1] == 'module-loopback' and TAG in parts[2]:
                found.append((parts[0], parts[2]))
        return found

    def _pactl(self, *args):
        result = self.run(['pactl', *args], capture_output=True, text=True, timeout=3)
        if result.returncode:
            raise RuntimeError((result.stderr or '').strip()[:200] or 'pactl failed')
        return result.stdout

    def _save(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            part = self.path.with_suffix('.part')
            part.write_text(json.dumps({'on': self.on, 'speakers': self.speakers}), 'utf-8')
            os.replace(part, self.path)
        except OSError:
            pass
