"""Optional incident capture: bounded, redacted, built from Connection Health's own readings."""
import io
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from framework import incidents  # noqa: E402
from framework.connection import Health  # noqa: E402


class Clock:
    def __init__(self, now=1_800_000_000.0):
        self.now = now

    def __call__(self):
        return self.now


class IncidentTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / 'incidents'
        self.clock = Clock()
        self.recorder = incidents.Recorder(self.folder, clock=self.clock, mono=lambda: 5.0,
                                           logs=lambda: ['ssh from 10.0.0.12 user@example.com /home/steamos/x'],
                                           pc_status=lambda: {'capture': {'state': 'idle'}})
        self.health = Health(clock=self.clock)
        self.health.listener = lambda kind, *args: (self.recorder.sample(*args) if kind == 'sample'
                                                    else self.recorder.event(*args))

    def stream(self, quality='Good', connected=True):
        self.health.observe_links([{'name': 'Wi-Fi', 'connected': connected, 'quality': quality,
                                    'packet_loss_percent': 0, 'ping_ms': 5}], self.clock.now)

    def run_seconds(self, seconds, quality='Good'):
        for _ in range(seconds):
            self.clock.now += 1
            self.stream(quality)

    def test_off_records_nothing(self):
        self.run_seconds(5)
        self.stream('Poor')
        self.clock.now += 60
        self.assertIsNone(self.recorder.tick())
        self.assertEqual(self.recorder.public()['incidents'], [])

    def test_captures_the_minute_before_and_the_half_minute_after(self):
        self.recorder.set_enabled(True)
        self.run_seconds(90)
        self.clock.now += 1
        self.stream('Poor')  # a stream warning triggers
        self.assertTrue(self.recorder.public()['collecting'])
        self.run_seconds(10, 'Poor')
        self.assertIsNone(self.recorder.tick(), 'still in the follow-up window')
        self.run_seconds(25, 'Poor')
        path = self.recorder.tick()
        record = json.loads(path.read_text())
        self.assertEqual((record['schema'], record['kind'], record['severity'], record['source']),
                         (1, 'framework-incident', 'warn', 'stream'))
        self.assertIn('quality dropped to Poor', record['trigger'])
        before = record['samples']['before']
        self.assertLessEqual(before[-1]['at'] - before[0]['at'], incidents.RING_SECONDS)
        self.assertGreaterEqual(len(record['samples']['after']), 30)
        self.assertEqual(record['pc'], {'capture': {'state': 'idle'}})
        self.assertEqual(oct(path.stat().st_mode & 0o777), '0o600')

    def test_log_and_text_are_redacted(self):
        self.recorder.set_enabled(True)
        self.health.add('pc', 'bad', 'PC 192.168.1.20 aa:bb:cc:dd:ee:ff gone', self.clock.now)
        self.clock.now += incidents.AFTER_SECONDS
        record = json.loads(self.recorder.tick().read_text())
        text = json.dumps(record)
        for secret in ('10.0.0.12', 'user@example.com', '/home/steamos', '192.168.1.20', 'aa:bb:cc:dd:ee:ff'):
            self.assertNotIn(secret, text)
        self.assertIn('<ip>', record['log'][0])
        self.assertIn('~/x', record['log'][0])

    def test_rate_limits_and_daily_cap(self):
        self.recorder.set_enabled(True)
        made = 0
        for _ in range(incidents.PER_DAY + 3):
            self.health.add('pc', 'bad', f'bad {made}', self.clock.now)
            self.clock.now += incidents.AFTER_SECONDS
            if self.recorder.tick():
                made += 1
            self.health.add('pc', 'bad', 'too soon', self.clock.now)  # within MIN_GAP: not captured
            self.clock.now += incidents.AFTER_SECONDS
            self.assertIsNone(self.recorder.tick())
            self.clock.now += incidents.MIN_GAP
        self.assertLessEqual(made, incidents.PER_DAY)
        self.assertGreater(made, 1)

    def test_review_export_and_delete(self):
        self.recorder.set_enabled(True)
        self.health.add('wifi', 'bad', 'Wi-Fi disconnected', self.clock.now)
        self.clock.now += incidents.AFTER_SECONDS
        self.recorder.tick()
        listed = self.recorder.public()['incidents']
        self.assertEqual(len(listed), 1)
        record = self.recorder.get(listed[0]['id'])
        self.assertEqual(record['trigger'], 'Wi-Fi disconnected')
        with zipfile.ZipFile(io.BytesIO(self.recorder.archive())) as archive:
            names = archive.namelist()
            self.assertIn('incidents/timeline.txt', names)
            self.assertIn('INCIDENT  bad: Wi-Fi disconnected', archive.read('incidents/timeline.txt').decode())
        exported = self.recorder.export(self.folder.parent / 'Logs')
        self.assertTrue(exported.is_file())
        with self.assertRaises(ValueError):
            self.recorder.get('../etc')
        self.assertEqual(self.recorder.delete(listed[0]['id']), 1)
        self.assertEqual(self.recorder.public()['incidents'], [])

    def test_turning_off_drops_the_buffer_and_open_incident(self):
        self.recorder.set_enabled(True)
        self.run_seconds(5)
        self.health.add('pc', 'bad', 'x', self.clock.now)
        self.recorder.set_enabled(False)
        self.clock.now += 60
        self.assertIsNone(self.recorder.tick())
        self.assertEqual(len(self.recorder.ring), 0)

    def test_storage_is_bounded(self):
        self.recorder.set_enabled(True)
        for index in range(incidents.MAX_FILES + 5):
            self.recorder._write({'at': self.clock.now + index, 'mono': 0, 'trigger': {'level': 'bad', 'text': 'x'},
                                  'before': [], 'after': [], 'events': []}, {})
        self.assertLessEqual(len(self.recorder._files()), incidents.MAX_FILES)

    def test_a_broken_listener_never_breaks_health(self):
        self.health.listener = lambda *args: 1 / 0
        self.health.add('pc', 'bad', 'still recorded', self.clock.now)
        self.assertEqual(self.health.events[-1]['text'], 'still recorded')


if __name__ == '__main__':
    unittest.main()
