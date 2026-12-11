"""Optional incident capture for Connection Health (Diagnostics → Incident Capture; off by default).

While it is on, the readings Connection Health already takes (stream links, Wi-Fi, the PC
companion's status) are kept for the last minute in memory. When a serious event happens (a
"bad" event, or a stream warning), that minute, the next 30 seconds, the events around it, the
PC's status and a short tail of FrameWork's own log are written as one incident file. Nothing
is sampled that would not be sampled anyway, and nothing leaves the Frame unless the user
exports it or pulls logs from the PC (over SSH).

Bounded: one incident per MIN_GAP, PER_DAY a day, MAX_FILES files and MAX_TOTAL bytes in all,
each kept RETENTION. Text that could identify a network or a person (IP and hardware
addresses, e-mail addresses, long tokens, home folder names) is redacted before it is written.
"""
import hashlib
import io
import json
import os
import re
import subprocess
import threading
import time
import uuid
import zipfile
from collections import deque
from pathlib import Path
from . import storage

SCHEMA = 1
RING_SECONDS = 60
AFTER_SECONDS = 30
MIN_GAP = 300
PER_DAY = 20
RETENTION = 7 * 24 * 3600
MAX_FILES = 50
MAX_TOTAL = 5 * 1024 * 1024
MAX_FILE = 256 * 1024
LOG_LINES = 120
NAME = re.compile(r'incident-\d{8}-\d{6}-[0-9a-f]{8}\.json')

_REDACTIONS = (
    (re.compile(r'\b(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}\b'), '<hw-address>'),
    (re.compile(r'\b(?:\d{1,3}\.){3}\d{1,3}\b'), '<ip>'),
    (re.compile(r'\b(?:[0-9A-Fa-f]{1,4}:){3,7}[0-9A-Fa-f]{1,4}\b'), '<ip>'),
    (re.compile(r'[\w.+-]+@[\w-]+(?:\.[\w-]+)+'), '<email>'),
    (re.compile(r'(?<![\w/])/home/[^/\s]+'), '~'),
    (re.compile(r'\b[A-Za-z0-9_\-]{32,}\b'), '<token>'),
)


def redact(value):
    """`value` (text, or JSON-like data) with addresses, e-mails, home folders and tokens replaced."""
    if isinstance(value, str):
        for pattern, replacement in _REDACTIONS:
            value = pattern.sub(replacement, value)
        return value
    if isinstance(value, dict):
        return {key: redact(item) for key, item in value.items()}
    if isinstance(value, list):
        return [redact(item) for item in value]
    return value


def journal_tail(lines=LOG_LINES):
    try:
        result = subprocess.run(['journalctl', '--user', '-u', 'framework.service', '-n', str(lines), '--no-pager',
                                 '--output=short-iso'], capture_output=True, timeout=8, check=False)
        return result.stdout.decode('utf-8', errors='replace').splitlines()[-lines:]
    except (OSError, subprocess.TimeoutExpired):
        return []


def session_id():
    try:
        boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    except OSError:
        boot = ''
    return hashlib.sha256(f'{boot}:{os.getpid()}:{time.time()}'.encode()).hexdigest()[:12]


def triggers(event):
    return event.get('level') == 'bad' or (event.get('level') == 'warn' and event.get('source') == 'stream')


class Recorder:
    def __init__(self, folder, clock=time.time, mono=time.monotonic, logs=journal_tail, pc_status=None):
        self.folder = Path(folder)
        self.clock, self.mono, self.logs = clock, mono, logs
        self.pc_status = pc_status or (lambda: None)
        self.session = session_id()
        self.enabled = False
        self.ring = deque()
        self.open = None   # the incident being collected
        self.counters = {}
        self.lock = threading.Lock()
        self.cache = None  # the index of incident files, read again after a change

    # ---- recording -----------------------------------------------------------------------
    def set_enabled(self, enabled):
        with self.lock:
            self.enabled = bool(enabled)
            if not self.enabled:
                self.ring.clear()
                self.open = None

    def sample(self, source, data, at=None):
        if not self.enabled:
            return
        at = self.clock() if at is None else at
        with self.lock:
            item = {'at': round(at, 1), 'mono': round(self.mono(), 2), 'source': source, 'data': data}
            self.ring.append(item)
            while self.ring and at - self.ring[0]['at'] > RING_SECONDS:
                self.ring.popleft()
            if self.open is not None:
                self.open['after'].append(item)

    def event(self, event):
        if not self.enabled or not isinstance(event, dict):
            return
        key = f"{event.get('source')}:{event.get('level')}"
        with self.lock:
            self.counters[key] = self.counters.get(key, 0) + 1
            if self.open is not None:
                self.open['events'].append(dict(event))
                return
            if not triggers(event) or not self._allowed(event.get('at') or self.clock()):
                return
            at = event.get('at') or self.clock()
            self.open = {'at': at, 'mono': round(self.mono(), 2), 'trigger': dict(event),
                         'before': list(self.ring), 'after': [], 'events': [dict(event)]}

    def _allowed(self, now):
        recent = [entry['at'] for entry in self._index() if now - entry['at'] < 86400]
        return len(recent) < PER_DAY and not any(now - at < MIN_GAP for at in recent)

    def tick(self, now=None):
        """Writes the incident being collected once its follow-up window has passed; its path or None."""
        now = self.clock() if now is None else now
        with self.lock:
            if self.open is None or now - self.open['at'] < AFTER_SECONDS:
                return None
            incident, self.open = self.open, None
            counters = dict(self.counters)
        return self._write(incident, counters)

    def _write(self, incident, counters):
        trigger = incident['trigger']
        record = {
            'schema': SCHEMA, 'kind': 'framework-incident',
            'id': uuid.uuid4().hex[:8], 'session': self.session,
            'wall': incident['at'], 'mono': incident['mono'],
            'severity': trigger.get('level'), 'source': trigger.get('source'), 'trigger': trigger.get('text'),
            'counters': counters,
            'samples': {'before': incident['before'], 'after': incident['after']},
            'events': incident['events'][:100],
            'pc': self.pc_status(),
            'log': self.logs(),
        }
        record = redact(record)
        data = json.dumps(record, separators=(',', ':')).encode()
        if len(data) > MAX_FILE:  # the log tail goes first, then the samples are thinned
            record['log'] = record['log'][-30:]
            for part in ('before', 'after'):
                record['samples'][part] = record['samples'][part][::2]
            data = json.dumps(record, separators=(',', ':')).encode()[:MAX_FILE]
        stamp = time.strftime('%Y%m%d-%H%M%S', time.localtime(incident['at']))
        path = self.folder / f'incident-{stamp}-{record["id"]}.json'
        storage.write_bytes(path, data)
        self.cache = None
        self.prune()
        return path

    # ---- review, export, deletion ----------------------------------------------------------
    def _files(self):
        try:
            return sorted((p for p in self.folder.iterdir() if NAME.fullmatch(p.name) and p.is_file()
                           and not p.is_symlink()), key=lambda p: p.name)
        except OSError:
            return []

    def _index(self):
        if self.cache is not None:
            return list(self.cache)
        out = []
        for path in self._files():
            try:
                record = json.loads(path.read_text('utf-8'))
            except (OSError, ValueError):
                continue
            if isinstance(record, dict) and record.get('kind') == 'framework-incident':
                out.append({'id': record.get('id'), 'at': record.get('wall') or 0, 'severity': record.get('severity'),
                            'source': record.get('source'), 'trigger': record.get('trigger'),
                            'size': path.stat().st_size, 'file': path.name})
        self.cache = out
        return list(out)

    def prune(self, now=None):
        now = self.clock() if now is None else now
        for entry in self._index():  # by when each incident happened, as recorded in it
            if now - entry['at'] > RETENTION:
                (self.folder / entry['file']).unlink(missing_ok=True)
                self.cache = None
        files = self._files()
        while files and (len(files) > MAX_FILES or sum(p.stat().st_size for p in files) > MAX_TOTAL):
            files.pop(0).unlink(missing_ok=True)
            self.cache = None

    def public(self):
        incidents = list(reversed(self._index()))
        return {'enabled': self.enabled, 'incidents': incidents, 'collecting': self.open is not None,
                'limits': {'per_day': PER_DAY, 'gap_minutes': MIN_GAP // 60, 'retention_days': RETENTION // 86400,
                           'max_mb': MAX_TOTAL // (1024 * 1024)}}

    def _path(self, incident_id):
        if not isinstance(incident_id, str) or not re.fullmatch(r'[0-9a-f]{8}', incident_id):
            raise ValueError('Unknown incident')
        for path in self._files():
            if path.name.endswith('-' + incident_id + '.json'):
                return path
        raise ValueError('Unknown incident')

    def get(self, incident_id):
        return json.loads(self._path(incident_id).read_text('utf-8'))

    def delete(self, incident_id=None):
        paths = self._files() if incident_id is None else [self._path(incident_id)]
        for path in paths:
            path.unlink(missing_ok=True)
        self.cache = None
        return len(paths)

    def archive(self, incident_id=None):
        """A ZIP of one incident (or all) with a plain-text timeline; already redacted."""
        paths = self._files() if incident_id is None else [self._path(incident_id)]
        out = io.BytesIO()
        with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as archive:
            lines = []
            for path in paths:
                archive.write(path, 'incidents/' + path.name)
                try:
                    lines += timeline(json.loads(path.read_text('utf-8')))
                except (OSError, ValueError):
                    continue
            archive.writestr('incidents/timeline.txt', '\n'.join(sorted(lines)) + '\n')
        return out.getvalue()

    def export(self, folder, incident_id=None):
        target = Path(folder).expanduser() / time.strftime('FrameWork_Incidents_%Y%m%d_%H%M%S.zip')
        storage.write_bytes(target, self.archive(incident_id))
        return target


def timeline(record):
    """One line per event and reading in an incident, '<ISO time>  Frame  <source>  <text>', to sort with PC logs."""
    def when(at):
        return time.strftime('%Y-%m-%dT%H:%M:%S', time.localtime(at)) + f'.{int(at * 10) % 10}'
    out = [f'{when(record["wall"])}  Frame  INCIDENT  {record.get("severity")}: {record.get("trigger")}']
    for event in record.get('events', []):
        if isinstance(event.get('at'), (int, float)):
            out.append(f'{when(event["at"])}  Frame  {event.get("source")}  {event.get("level")}: {event.get("text")}')
    for part in ('before', 'after'):
        for sample in record.get('samples', {}).get(part, []):
            if isinstance(sample.get('at'), (int, float)):
                out.append(f'{when(sample["at"])}  Frame  {sample.get("source")}  '
                           + json.dumps(sample.get('data'), separators=(',', ':'))[:200])
    return out
