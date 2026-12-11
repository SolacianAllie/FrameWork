"""Connection Health: a short, correlated history of streaming, Wi-Fi and PC events.

FrameWork already samples Steam's per-link streaming status, the Frame's Wi-Fi association
and (with the PC companion) the PC's Steam desktop capture. This turns those readings into
events when something changes or crosses a threshold, so a stutter can be lined up with,
say, a Wi-Fi roam a few seconds earlier. Events sitting close together are shown as
nearby, never as a cause. Nothing leaves the Frame; history is local, bounded and kept
for a day. Access point hardware addresses are never stored, only a one-way token that
tells FrameWork the access point changed.
"""
import hashlib
import json
import time
from pathlib import Path
from . import storage

MAX_EVENTS = 300
RETENTION = 24 * 3600
NEARBY = 15              # seconds either side for "nearby" events from other sources
RECENT = 600             # the summary counts warnings over the last ten minutes
LOSS_ON, LOSS_OFF = 1.0, 0.5            # packet loss %, with hysteresis
PING_ON, PING_OFF = 30.0, 20.0          # ms
WEAK_ON, WEAK_OFF = -72.0, -67.0        # Wi-Fi signal dBm
REPEAT = 10              # the same event again within this many seconds is counted, not added
LEVELS = ('info', 'warn', 'bad')
BAD_QUALITY = ('Poor', 'Searching', 'Missing')


def band(mhz):
    if not isinstance(mhz, (int, float)):
        return None
    return '2.4 GHz' if mhz < 3000 else '5 GHz' if mhz < 5925 else '6 GHz'


def ap_token(bssid):
    return hashlib.sha256(('framework-ap:' + bssid.lower()).encode()).hexdigest()[:10] if bssid else None


class Health:
    def __init__(self, path=None, clock=time.time):
        self.path = Path(path) if path else None
        self.clock = clock
        self.events = []
        self.dirty = False
        self.links = {}          # name -> {'connected', 'quality', 'loss', 'ping'}
        self.streaming = None
        self.wifi = None         # {'connected', 'ap', 'band', 'weak'}
        self.pc = None           # {'stuck', 'steam', 'repair'}
        # Incident capture (optional): told of each reading, listener('sample', source, data), and
        # each event, listener('event', event).
        self.listener = None
        self.load()

    # ---- storage -------------------------------------------------------------------------
    def load(self):
        if not self.path:
            return
        try:
            data = json.loads(self.path.read_text('utf-8'))
        except (OSError, ValueError):
            return
        cutoff = self.clock() - RETENTION
        for item in data.get('events', []) if isinstance(data, dict) else []:
            if (isinstance(item, dict) and isinstance(item.get('at'), (int, float)) and item['at'] >= cutoff
                    and item.get('level') in LEVELS and isinstance(item.get('text'), str)
                    and item.get('source') in ('stream', 'wifi', 'pc')):
                self.events.append({'at': item['at'], 'source': item['source'], 'level': item['level'],
                                    'text': item['text'][:120], 'count': int(item.get('count', 1)) or 1})
        self.events = self.events[-MAX_EVENTS:]

    def save(self):
        if not self.path or not self.dirty:
            return
        self.dirty = False
        try:
            storage.write_json(self.path, {'schema': 1, 'events': self.events})
        except OSError:
            self.dirty = True

    def clear(self):
        self.events = []
        self.dirty = True

    # ---- recording -----------------------------------------------------------------------
    def add(self, source, level, text, at=None):
        at = round(self.clock() if at is None else at, 1)
        last = self.events[-1] if self.events else None
        if last and last['text'] == text and last['source'] == source and at - last['at'] <= REPEAT:
            last['count'] += 1
            last['at'] = at
        else:
            self.events.append({'at': at, 'source': source, 'level': level, 'text': text, 'count': 1})
        cutoff = at - RETENTION
        self.events = [e for e in self.events if e['at'] >= cutoff][-MAX_EVENTS:]
        self.dirty = True
        self._tell('event', self.events[-1])

    def _tell(self, *args):
        if self.listener:
            try:
                self.listener(*args)
            except Exception:  # incident capture must never break Connection Health
                pass

    def observe_links(self, links, at=None):
        """Steam's per-link stream status: [{'name','connected','quality','packet_loss_percent','ping_ms'}]."""
        if not isinstance(links, list):
            return
        active = []
        for link in links:
            if not isinstance(link, dict) or not isinstance(link.get('name'), str):
                continue
            name, connected = link['name'][:40], link.get('connected') is True
            quality = link.get('quality') if connected else None
            loss, ping = link.get('packet_loss_percent'), link.get('ping_ms')
            before = self.links.get(name)
            state = {'connected': connected, 'quality': quality,
                     'loss': before['loss'] if before else False, 'ping': before['ping'] if before else False}
            if connected:
                active.append(name)
            if before is not None:
                if connected != before['connected']:
                    if connected:
                        self.add('stream', 'info', f'{name} connected', at)
                    else:
                        # Losing one link while another carries the stream is degraded, not down.
                        self.add('stream', 'warn' if self.streaming else 'info', f'{name} disconnected', at)
                elif connected and quality != before['quality'] and quality:
                    if quality in BAD_QUALITY:
                        self.add('stream', 'warn', f'{name} quality dropped to {quality}', at)
                    elif before['quality'] in BAD_QUALITY:
                        self.add('stream', 'info', f'{name} quality recovered to {quality}', at)
            if connected and isinstance(loss, (int, float)):
                if not state['loss'] and loss >= LOSS_ON:
                    state['loss'] = True
                    self.add('stream', 'warn', f'{name} packet loss {loss:g}%', at)
                elif state['loss'] and loss < LOSS_OFF:
                    state['loss'] = False
                    self.add('stream', 'info', f'{name} packet loss cleared', at)
            if connected and isinstance(ping, (int, float)):
                if not state['ping'] and ping >= PING_ON:
                    state['ping'] = True
                    self.add('stream', 'warn', f'{name} ping rose to {ping:g} ms', at)
                elif state['ping'] and ping < PING_OFF:
                    state['ping'] = False
                    self.add('stream', 'info', f'{name} ping back to {ping:g} ms', at)
            if not connected:
                state['loss'] = state['ping'] = False
            self.links[name] = state
        self._tell('sample', 'stream', [
            {'name': link.get('name', '')[:40], 'connected': link.get('connected') is True, 'quality': link.get('quality'),
             'loss': link.get('packet_loss_percent'), 'ping': link.get('ping_ms')}
            for link in links if isinstance(link, dict) and isinstance(link.get('name'), str)])
        streaming = bool(active)
        if self.streaming is not None and streaming != self.streaming:
            if streaming:
                self.add('stream', 'info', 'PC streaming started over ' + ' and '.join(active), at)
            else:
                self.add('stream', 'bad', 'PC streaming stopped', at)
        self.streaming = streaming

    def observe_wifi(self, wifi, at=None):
        """The Frame's Wi-Fi: {'connected', 'access_point' (BSSID, kept only as a token), 'frequency_mhz', 'signal_dbm'}."""
        if not isinstance(wifi, dict) or wifi.get('connected') is None:
            return
        connected = wifi['connected'] is True
        signal = wifi.get('signal_dbm')
        now = {'connected': connected, 'ap': ap_token(wifi.get('access_point')) if connected else None,
               'band': band(wifi.get('frequency_mhz')) if connected else None,
               'weak': self.wifi['weak'] if self.wifi else False}
        before = self.wifi
        if before is not None:
            if connected != before['connected']:
                self.add('wifi', 'info' if connected else ('bad' if self.streaming else 'warn'),
                         'Wi-Fi connected' if connected else 'Wi-Fi disconnected', at)
            elif connected:
                if now['ap'] and before['ap'] and now['ap'] != before['ap']:
                    self.add('wifi', 'warn' if self.streaming else 'info',
                             'Wi-Fi roamed to another access point' + (f' ({now["band"]})' if now['band'] else ''), at)
                elif now['band'] and before['band'] and now['band'] != before['band']:
                    self.add('wifi', 'warn' if self.streaming else 'info',
                             f'Wi-Fi moved from {before["band"]} to {now["band"]}', at)
        if connected and isinstance(signal, (int, float)):
            if not now['weak'] and signal <= WEAK_ON:
                now['weak'] = True
                self.add('wifi', 'warn', f'Wi-Fi signal weak ({signal:g} dBm)', at)
            elif now['weak'] and signal >= WEAK_OFF:
                now['weak'] = False
                self.add('wifi', 'info', f'Wi-Fi signal recovered ({signal:g} dBm)', at)
        if not connected:
            now['weak'] = False
        self.wifi = now
        self._tell('sample', 'wifi', {'connected': connected, 'ap': now['ap'], 'band': now['band'],
                                      'signal': signal if isinstance(signal, (int, float)) else None})

    def observe_pc(self, status, at=None):
        """The PC companion's /status."""
        if not isinstance(status, dict):
            return
        capture = status.get('capture') or {}
        now = {'stuck': capture.get('state') == 'stuck',
               'steam': (status.get('steam') or {}).get('running') is True,
               'repair': (status.get('repair') or {}).get('state')}
        before = self.pc
        if before is not None:
            if now['stuck'] and not before['stuck']:
                self.add('pc', 'bad', 'PC Desktop capture got stuck', at)
            elif before['stuck'] and not now['stuck']:
                self.add('pc', 'info', 'PC Desktop capture recovered', at)
            if now['steam'] != before['steam']:
                self.add('pc', 'info' if now['steam'] else 'warn',
                         'Steam started on the PC' if now['steam'] else 'Steam stopped on the PC', at)
            if now['repair'] != before['repair'] and now['repair'] in ('restarting', 'failed'):
                self.add('pc', 'info' if now['repair'] == 'restarting' else 'bad',
                         'FrameWork is restarting Steam on the PC' if now['repair'] == 'restarting'
                         else 'Restarting Steam on the PC failed', at)
        self.pc = now
        self._tell('sample', 'pc', dict(now))

    # ---- reporting -----------------------------------------------------------------------
    def summary(self, now=None):
        now = self.clock() if now is None else now
        recent = [e for e in self.events if now - e['at'] <= RECENT]
        warnings = sum(e['count'] for e in recent if e['level'] != 'info')
        active = [name for name, s in self.links.items() if s['connected']]
        issues = [f'{name} quality {s["quality"]}' for name, s in self.links.items()
                  if s['connected'] and s['quality'] in BAD_QUALITY]
        issues += [f'{name} packet loss' for name, s in self.links.items() if s['connected'] and s['loss']]
        issues += [f'{name} high ping' for name, s in self.links.items() if s['connected'] and s['ping']]
        if self.wifi and self.wifi.get('weak'):
            issues.append('weak Wi-Fi signal')
        if self.pc and self.pc['stuck']:
            issues.append('PC Desktop capture stuck')
        if not self.streaming:
            state = 'idle'
        elif issues or any(e['level'] == 'bad' for e in recent if now - e['at'] <= 60):
            state = 'degraded'
        else:
            state = 'good'
        return {'state': state, 'links': active, 'issues': issues, 'recent_warnings': warnings,
                'recent_minutes': RECENT // 60}

    def public(self, limit=50, now=None):
        """Newest first, each warning with other sources' events close to it in time."""
        newest = list(reversed(self.events[-limit:]))
        out = []
        for event in newest:
            item = dict(event)
            if event['level'] != 'info':
                item['nearby'] = [
                    {'text': other['text'], 'source': other['source'], 'offset': round(other['at'] - event['at'])}
                    for other in self.events
                    if other is not event and other['source'] != event['source']
                    and abs(other['at'] - event['at']) <= NEARBY][:3]
            out.append(item)
        return {'summary': self.summary(now), 'events': out, 'retention_hours': RETENTION // 3600}
