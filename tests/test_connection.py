"""Connection Health: event detection with hysteresis, correlation, storage and the RPCs."""
import asyncio
import json
import os
import stat
import tempfile
import unittest
from pathlib import Path

from framework import connection
from framework.config import Store
from framework.connection import Health
from framework.server import FrameWork


class Clock:
    def __init__(self, now=1000.0):
        self.now = now

    def __call__(self):
        return self.now


def link(name='Wi-Fi', connected=True, quality='Good', loss=0, ping=8):
    return {'name': name, 'connected': connected, 'quality': quality, 'packet_loss_percent': loss, 'ping_ms': ping}


def texts(health):
    return [e['text'] for e in health.events]


class StreamTests(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.health = Health(clock=self.clock)

    def test_first_sample_is_a_baseline(self):
        self.health.observe_links([link(loss=5, quality='Poor')])
        self.assertEqual(texts(self.health), ['Wi-Fi packet loss 5%'], 'only threshold crossings, no connect noise')
        self.assertTrue(self.health.streaming)

    def test_loss_and_ping_use_hysteresis(self):
        h = self.health
        h.observe_links([link()])
        for loss in (1.5, 0.8, 2.0, 0.4, 0.9):
            self.clock.now += 20
            h.observe_links([link(loss=loss)])
        self.assertEqual(texts(h), ['Wi-Fi packet loss 1.5%', 'Wi-Fi packet loss cleared'],
                         'values between the on and off thresholds do not flap')
        for ping in (31, 25, 19):
            self.clock.now += 20
            h.observe_links([link(ping=ping)])
        self.assertEqual(texts(h)[-2:], ['Wi-Fi ping rose to 31 ms', 'Wi-Fi ping back to 19 ms'])

    def test_quality_link_drop_and_stream_stop(self):
        h = self.health
        h.observe_links([link(), link('Adapter')])
        h.observe_links([link(quality='Poor'), link('Adapter')])
        h.observe_links([link(quality='Good'), link('Adapter', connected=False)])
        h.observe_links([link(connected=False), link('Adapter', connected=False)])
        self.assertEqual(texts(h), ['Wi-Fi quality dropped to Poor', 'Wi-Fi quality recovered to Good',
                                    'Adapter disconnected', 'Wi-Fi disconnected', 'PC streaming stopped'])
        self.assertEqual([e['level'] for e in h.events], ['warn', 'info', 'warn', 'warn', 'bad'])
        h.observe_links([link()])
        self.assertEqual(texts(h)[-2:], ['Wi-Fi connected', 'PC streaming started over Wi-Fi'])

    def test_repeats_are_counted_not_listed(self):
        h = self.health
        h.observe_links([link()])
        for _ in range(3):
            h.observe_links([link(quality='Poor')])
            self.clock.now += 2
            h.observe_links([link(quality='Good')])
            self.clock.now += 2
        poor = [e for e in h.events if 'Poor' in e['text']]
        self.assertEqual(len(poor), 3, 'alternating events are not the same event twice in a row')
        h.add('stream', 'warn', 'x')
        h.add('stream', 'warn', 'x')
        self.assertEqual(h.events[-1]['count'], 2)
        self.clock.now += connection.REPEAT + 1
        h.add('stream', 'warn', 'x')
        self.assertEqual(h.events[-1]['count'], 1)

    def test_bad_input_is_ignored(self):
        self.health.observe_links(None)
        self.health.observe_links([None, {'name': 3}, 'junk'])
        self.assertEqual(self.health.events, [])


class WifiAndPcTests(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.health = Health(clock=self.clock)

    def test_roam_band_and_signal(self):
        h = self.health
        base = {'connected': True, 'access_point': 'aa:bb:cc:00:00:01', 'frequency_mhz': 5500, 'signal_dbm': -50}
        h.observe_wifi(base)
        h.observe_wifi({**base, 'access_point': 'aa:bb:cc:00:00:02'})
        h.observe_wifi({**base, 'access_point': 'aa:bb:cc:00:00:02', 'frequency_mhz': 2437})
        h.observe_wifi({**base, 'access_point': 'aa:bb:cc:00:00:02', 'frequency_mhz': 2437, 'signal_dbm': -75})
        h.observe_wifi({**base, 'access_point': 'aa:bb:cc:00:00:02', 'frequency_mhz': 2437, 'signal_dbm': -70})
        h.observe_wifi({**base, 'access_point': 'aa:bb:cc:00:00:02', 'frequency_mhz': 2437, 'signal_dbm': -60})
        h.observe_wifi({'connected': False})
        self.assertEqual(texts(h), ['Wi-Fi roamed to another access point (5 GHz)', 'Wi-Fi moved from 5 GHz to 2.4 GHz',
                                    'Wi-Fi signal weak (-75 dBm)', 'Wi-Fi signal recovered (-60 dBm)',
                                    'Wi-Fi disconnected'])
        self.assertNotIn('aa:bb', json.dumps(h.events) + json.dumps(h.wifi), 'access points are never stored')

    def test_wifi_drop_is_bad_while_streaming(self):
        h = self.health
        h.observe_links([link()])
        h.observe_wifi({'connected': True})
        h.observe_wifi({'connected': False})
        self.assertEqual(h.events[-1]['level'], 'bad')

    def test_pc_companion_events(self):
        h = self.health
        h.observe_pc({'capture': {'state': 'idle'}, 'steam': {'running': True}, 'repair': {'state': 'idle'}})
        h.observe_pc({'capture': {'state': 'stuck'}, 'steam': {'running': True}, 'repair': {'state': 'idle'}})
        h.observe_pc({'capture': {'state': 'stuck'}, 'steam': {'running': False}, 'repair': {'state': 'restarting'}})
        h.observe_pc({'capture': {'state': 'idle'}, 'steam': {'running': True}, 'repair': {'state': 'done'}})
        self.assertEqual(texts(h), ['PC Desktop capture got stuck', 'Steam stopped on the PC',
                                    'FrameWork is restarting Steam on the PC', 'PC Desktop capture recovered',
                                    'Steam started on the PC'])


class ReportTests(unittest.TestCase):
    def test_summary_and_nearby_events(self):
        clock = Clock()
        h = Health(clock=clock)
        self.assertEqual(h.summary()['state'], 'idle')
        h.observe_links([link()])
        h.observe_wifi({'connected': True, 'access_point': 'aa:bb:cc:00:00:01'})
        self.assertEqual(h.summary()['state'], 'good')
        clock.now += 5
        h.observe_wifi({'connected': True, 'access_point': 'aa:bb:cc:00:00:02'})
        clock.now += 4
        h.observe_links([link(loss=3)])
        clock.now += 100
        h.observe_pc({'capture': {}})
        h.add('pc', 'info', 'far away')
        report = h.public()
        loss = next(e for e in report['events'] if 'packet loss' in e['text'])
        self.assertEqual(loss['nearby'], [{'text': 'Wi-Fi roamed to another access point', 'source': 'wifi', 'offset': -4}])
        self.assertNotIn('nearby', report['events'][0], 'info events carry no correlation')
        summary = report['summary']
        self.assertEqual(summary['state'], 'degraded')
        self.assertEqual(summary['issues'], ['Wi-Fi packet loss'])
        self.assertEqual(summary['recent_warnings'], 2)
        self.assertEqual(report['events'][0]['text'], 'far away', 'newest first')


class StorageTests(unittest.TestCase):
    def test_round_trip_retention_and_private_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'connection_log.json'
            clock = Clock()
            h = Health(path, clock=clock)
            h.add('wifi', 'warn', 'old')
            clock.now += 3600
            h.add('stream', 'bad', 'new')
            h.save()
            self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600)
            path.write_text(json.dumps({'events': json.loads(path.read_text())['events'] + [
                {'at': clock.now, 'source': 'evil', 'level': 'warn', 'text': 'x'}, 'junk']}))
            clock.now += connection.RETENTION - 1000
            again = Health(path, clock=clock)
            self.assertEqual(texts(again), ['new'], 'expired and malformed events are dropped on load')
            again.clear()
            again.save()
            self.assertEqual(Health(path, clock=clock).events, [])

    def test_bounded(self):
        clock = Clock()
        h = Health(clock=clock)
        for i in range(connection.MAX_EVENTS + 20):
            h.add('pc', 'info', f'e{i}')
        self.assertEqual(len(h.events), connection.MAX_EVENTS)
        self.assertEqual(h.events[-1]['text'], f'e{connection.MAX_EVENTS + 19}')


class RpcTests(unittest.IsolatedAsyncioTestCase):
    async def test_clear_rpc(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = FrameWork(Store(Path(tmp) / 'layout.json'))
            app.publish = lambda: asyncio.sleep(0)
            app.health.add('stream', 'warn', 'stutter')
            reply = await app.rpc('main', {'action': 'connection_clear'})
            self.assertEqual(reply['events'], [])
            self.assertTrue((Path(tmp) / 'connection_log.json').exists(), 'clearing is saved right away')
            with self.assertRaises(Exception):
                await app.rpc('bar', {'action': 'connection_clear'})


if __name__ == '__main__':
    unittest.main()
