"""Keyboard to Frame: this PC's keyboard typing on the Frame while it streams from here.

Switched from the headset: a Controls action (an aux press, a button combination) or a Bracer button
asks for it (`switch`). Only then are the keyboards opened (`board`: on Linux EvdevKeyboards below,
/dev/input/event* with the user in the `input` group; on Windows windows_keys.HookKeyboards, a
low-level keyboard hook), and once every key is up (so the desktop is never left holding one)
taken: their keys reach only this, and are queued for the Frame, which collects them (`events`, a
long poll) and types them on a keyboard of its own (framework/pc_keys.py). Keys are evdev key codes
on both systems. The same action, or the
give-back hotkey on this keyboard (Ctrl+Alt+K unless changed), gives the keyboards back and closes
them. They are never taken while the Frame is not collecting (not streaming from this PC). If it
stops collecting for a few seconds (the headset asleep, the stream paused), they are given back,
unless Keep on Frame is set: then they stay the Frame's until the action or the hotkey, and what is
typed while the Frame is away is dropped, not sent later. Nothing read is kept beyond the queue the
Frame empties. Off (the PC App's setting), the Frame's request is refused.

While the keyboards are the Frame's, a text field focused on this PC (text_fields.py) counts up
`field`, which the long poll answers at once: the Frame opens its keyboard typing here (Type on PC).
The Frame asks with `field` once it has seen one in an answer (companions before it refuse the key).

A board has `bind(on_key, lock)`, `count` (keyboards open), `taken`, `scan()` (opens what is not
open yet; returns the keys down on what it opened), `take()`, `give_back()`, `close()`, `read(timeout)`
(keys to `on_key`; False when a keyboard went away) and `missing` (why none could be opened).

Standard library only."""
import os
import re
import struct
import threading
import time
from collections import deque
from pathlib import Path
import storage
if os.name != 'nt':  # evdev
    import fcntl
    import select

EVENT = struct.Struct('llHHi')        # struct input_event (64-bit)
EV_KEY = 1
EVIOCGRAB = 0x40044590                # _IOW('E', 0x90, int)
KEY_BYTES = 96                        # KEY_MAX 0x2ff, as bits
EVIOCGKEY = 0x80000000 | KEY_BYTES << 16 | 0x4518   # _IOR('E', 0x18, len): the keys down now
DEVICES = Path('/proc/bus/input/devices')
INPUT = Path('/dev/input')
RESCAN = 5.0                          # seconds between looks for keyboards plugged in
LISTENING = 4.0                       # the Frame counts as collecting this long after its last poll
MAX_WAIT = 2.0                        # longest long poll (below the Frame's 2.5 s request timeout)
QUEUE = 512
DEFAULT_HOTKEY = 'Ctrl+Alt+K'   # gives the keyboard back to the PC
MODIFIERS = {'Ctrl': (29, 97), 'Alt': (56, 100), 'Shift': (42, 54), 'Meta': (125, 126)}
# Keys a hotkey can end with: letters, digits, F1-F12 (evdev codes).
KEYS = {**dict(zip('QWERTYUIOP', range(16, 26))), **dict(zip('ASDFGHJKL', range(30, 39))),
        **dict(zip('ZXCVBNM', range(44, 51))), **dict(zip('1234567890', range(2, 12))),
        **{f'F{n}': 58 + n for n in range(1, 11)}, 'F11': 87, 'F12': 88}


def parse_hotkey(text):
    """'Ctrl+Alt+K' -> (frozenset of modifier names, key code); ValueError when it is not one."""
    if not isinstance(text, str) or len(text) > 40:
        raise ValueError('Choose a hotkey such as Ctrl+Alt+K')
    parts = [part.strip() for part in text.split('+')]
    names = {'Control': 'Ctrl', 'Meta': 'Meta', 'Super': 'Meta', 'Win': 'Meta'}
    mods = frozenset(names.get(part, part) for part in parts[:-1])
    key = parts[-1].upper()
    if not mods <= set(MODIFIERS) or not mods & {'Ctrl', 'Alt', 'Meta'} or key not in KEYS:
        raise ValueError('A hotkey needs Ctrl, Alt or Meta and a letter, digit or F-key')
    return mods, KEYS[key]


def hotkey_text(mods, key):
    name = next(name for name, code in KEYS.items() if code == key)
    return '+'.join([*(m for m in MODIFIERS if m in mods), name])


def keyboards(devices=DEVICES):
    """Event device paths of keyboards: a key handler, autorepeat and letter keys."""
    try:
        text = devices.read_text('utf-8', 'replace')
    except OSError:
        return []
    found = []
    for block in text.split('\n\n'):
        handlers = re.search(r'^H: Handlers=(.*)$', block, re.M)
        ev = re.search(r'^B: EV=([0-9a-f]+)$', block, re.M)
        keys = re.search(r'^B: KEY=([0-9a-f ]+)$', block, re.M)
        if not (handlers and ev and keys) or 'kbd' not in handlers.group(1).split():
            continue
        bits = int(ev.group(1), 16)
        words = keys.group(1).split()
        if not (bits & 1 << EV_KEY and bits & 1 << 20 and words and int(words[-1], 16) & 1 << 30):  # EV_REP, KEY_A
            continue
        event = next((h for h in handlers.group(1).split() if re.fullmatch(r'event\d+', h)), None)
        if event:
            found.append(str(INPUT / event))
    return found


class EvdevKeyboards:
    """The keyboards on Linux: read through evdev, taken with EVIOCGRAB."""
    missing = 'No keyboard found on this PC'

    def __init__(self, find=keyboards):
        self.find = find
        self.on_key = self.lock = None
        self.devices = {}        # path -> fd
        self.grabbed = set()
        self.holding = False     # taken: a keyboard plugged in meanwhile is grabbed too

    def bind(self, on_key, lock):
        self.on_key, self.lock = on_key, lock

    @property
    def count(self):
        return len(self.devices)

    @property
    def taken(self):
        return bool(self.grabbed)

    def scan(self):
        present, down = set(self.find()), set()
        for path in set(self.devices) - present:
            self._close(path)
        for path in present - set(self.devices):
            try:
                fd = self.devices[path] = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
            except OSError:
                continue
            keys = bytearray(KEY_BYTES)
            try:
                fcntl.ioctl(fd, EVIOCGKEY, keys, True)
            except OSError:
                pass
            down |= {byte * 8 + bit for byte, value in enumerate(keys) for bit in range(8) if value >> bit & 1}
            if self.holding:  # plugged in while the keyboards are taken
                self._grab(path)
        return down

    def take(self):
        self.holding = True
        for path in self.devices:
            self._grab(path)
        return self.taken

    def give_back(self):
        self.holding = False
        for path in list(self.grabbed):
            fd = self.devices.get(path)
            if fd is not None:
                try:
                    fcntl.ioctl(fd, EVIOCGRAB, 0)
                except OSError:
                    pass
        self.grabbed.clear()

    def close(self):
        for path in list(self.devices):
            self._close(path)

    def read(self, timeout):
        if not self.devices:
            time.sleep(timeout)
            return True
        try:
            ready, _, _ = select.select(list(self.devices.values()), [], [], timeout)
        except (OSError, ValueError):
            return False
        for fd in ready:
            try:
                data = os.read(fd, EVENT.size * 64)
            except OSError:
                with self.lock:
                    self._close(next((p for p, f in self.devices.items() if f == fd), None))
                continue
            for offset in range(0, len(data) - EVENT.size + 1, EVENT.size):
                _, _, kind, code, value = EVENT.unpack_from(data, offset)
                if kind == EV_KEY and value in (0, 1):
                    self.on_key(code, value == 1)
        return True

    def _grab(self, path):
        try:
            fcntl.ioctl(self.devices[path], EVIOCGRAB, 1)
            self.grabbed.add(path)
        except OSError:
            pass

    def _close(self, path):
        fd = self.devices.pop(path, None)
        self.grabbed.discard(path)
        if fd is not None:
            try:
                os.close(fd)  # (closing ends a grab too)
            except OSError:
                pass


class KeyPassthrough:
    def __init__(self, path, find=keyboards, clock=time.monotonic, board=None):
        self.path, self.clock = Path(path), clock
        self.board = board or EvdevKeyboards(find)
        self.cond = threading.Condition()
        self.board.bind(self._key, self.cond)
        self.enabled, self.keep, self.hotkey = True, False, parse_hotkey(DEFAULT_HOTKEY)
        saved = storage.read_json(self.path, {}, dict)
        self.enabled = saved.get('enabled', True) is not False
        self.keep = saved.get('keep') is True
        try:
            self.hotkey = parse_hotkey(saved.get('hotkey', DEFAULT_HOTKEY))
        except ValueError:
            pass
        self.on = False          # the keyboards go to the Frame
        self.want = None         # True/False: switch once every key is up
        self.queue, self.seq = deque(maxlen=QUEUE), 0
        self.field = 0           # text fields focused on the PC while the keyboards are the Frame's
        self.polled = None       # when the Frame last collected
        self.held = set()        # keys down on the PC's keyboards
        self.sent = set()        # keys the Frame has been told are down
        self.scanned = None
        self.reason = ''

    # ---- settings and the Frame's side ---------------------------------------------------
    def public(self):
        listening = self.listening()
        if self.reason or listening:
            reason = self.reason
        elif self.on:
            reason = 'Kept for the Frame while it is away'
        else:
            reason = 'Works while the Frame streams from this PC'
        return {'available': True, 'enabled': self.enabled, 'keep': self.keep, 'on': self.on,
                'hotkey': hotkey_text(*self.hotkey), 'listening': listening, 'keyboards': self.board.count,
                'reason': reason}

    def configure(self, body):
        if not isinstance(body, dict) or not body or set(body) - {'enabled', 'keep', 'hotkey'}:
            raise ValueError('Invalid keyboard settings')
        if any(name in body and type(body[name]) is not bool for name in ('enabled', 'keep')):
            raise ValueError('Keyboard to Frame must be on or off')
        hotkey = parse_hotkey(body['hotkey']) if 'hotkey' in body else self.hotkey
        with self.cond:
            self.hotkey = hotkey
            self.enabled = body.get('enabled', self.enabled)
            self.keep = body.get('keep', self.keep)
            if not self.enabled:
                self._stop()
            try:
                storage.write_json(self.path, {'enabled': self.enabled, 'keep': self.keep,
                                               'hotkey': hotkey_text(*self.hotkey)})
            except OSError:
                pass
            return self.public()

    def switch(self, on):
        """The Frame's request (from a controller or the Bracer): hand the keyboards over, or back."""
        if type(on) is not bool:
            raise ValueError('Keyboard to Frame must be on or off')
        with self.cond:
            if not on:
                self._switch(False)
                return self.public()
            if not self.enabled:
                raise ValueError('Keyboard to Frame is off in the PC App')
            if not self.listening():
                raise ValueError('Stream from this PC first')
            if not (self.on or self.want):
                self.reason, self.want = '', True
                self.scanned = self.clock()
                self.held |= self.board.scan()
                if not self.board.count:
                    self.want, self.reason = None, self.board.missing
                    raise ValueError(self.reason)
                if not self.held:
                    self._settle()
            return self.public()

    def listening(self):
        return self.polled is not None and self.clock() - self.polled < LISTENING

    def events(self, after, on, wait, field=None):
        """The Frame's long poll: key events after `after`, at once when there are some or when
        `on` or `field` (what the Frame knows) is out of date, else within `wait` seconds."""
        if isinstance(after, bool) or not isinstance(after, int) or type(on) is not bool or \
                isinstance(wait, bool) or not isinstance(wait, (int, float)) or \
                (field is not None and (isinstance(field, bool) or not isinstance(field, int))):
            raise ValueError('Invalid keyboard request')
        deadline = self.clock() + max(0.0, min(float(wait), MAX_WAIT))
        with self.cond:
            self.polled = self.clock()
            while self.seq <= after and self.on == on and field in (None, self.field) and \
                    (left := deadline - self.clock()) > 0:
                self.cond.wait(left)
                self.polled = self.clock()
            first = self.queue[0][0] if self.queue else self.seq + 1
            return {'on': self.on, 'next': self.seq, 'reset': after + 1 < first and after < self.seq,
                    'events': [[seq, code, value] for seq, code, value in self.queue if seq > after],
                    'field': self.field}

    def text_field(self):
        """A text field was focused on this PC (text_fields.py): told to the Frame while it has the keyboards."""
        with self.cond:
            if self.on:
                self.field += 1
                self.cond.notify_all()

    def watching_fields(self):
        """Whether text fields are watched now: the keyboards are the Frame's and it is listening."""
        with self.cond:
            return self.on and self.listening()

    # ---- the keyboards -------------------------------------------------------------------
    def step(self, timeout=0.5):
        """Reads what the keyboards sent (up to `timeout` seconds); the companion calls it in a loop."""
        now = self.clock()
        with self.cond:
            if self.on or self.want:
                if now - (self.scanned or 0) > RESCAN:
                    self.scanned = now
                    self.held |= self.board.scan()
                if not self.listening():
                    if self.keep and self.on:
                        self._away()
                    else:
                        self._switch(False, 'The Frame stopped listening: the keyboard is back on the PC')
            elif self.want is None and self.board.count:
                self._close_all()  # handed back: nothing is read
        if self.board.read(timeout) is False:
            self.scanned = None  # a keyboard went away: looked for again at once

    def close(self):
        with self.cond:
            self._stop()

    def _key(self, code, down):
        with self.cond:
            if down:
                self.held.add(code)
            else:
                self.held.discard(code)
            mods, key = self.hotkey
            if down and code == key and (self.on or self.want) and \
                    all(any(c in self.held for c in MODIFIERS[m]) for m in mods) and \
                    not any(c in self.held for m in set(MODIFIERS) - mods for c in MODIFIERS[m]):
                self._switch(False)  # the give-back hotkey: its own key is not sent
                return
            if self.on and self.want is None:
                if not self.listening():
                    self._away()  # kept for the Frame while it is away: dropped, not sent later
                    return
                if down:
                    self.sent.add(code)
                elif code not in self.sent:
                    return
                else:
                    self.sent.discard(code)
                self._push(code, 1 if down else 0)
            if self.want is not None and not self.held:
                self._settle()

    def _switch(self, on, reason=''):
        """Off: the Frame lets go of every key at once; the grab ends once the PC's keys are up."""
        self.reason = reason
        if not on:
            for code in sorted(self.sent):
                self._push(code, 0)
            self.sent.clear()
            self.on = False
            self.want = False if self.board.taken else None
            if not self.held:
                self._settle()
            self.cond.notify_all()

    def _away(self):
        """Kept while the Frame is away: it let go of every key itself (framework/pc_keys.py), and
        nothing typed meanwhile is sent when it is back (its next poll is told to reset)."""
        self.queue.clear()
        self.sent.clear()

    def _settle(self):
        if self.want:
            self.on = self.board.take()
            if not self.on:
                self.reason = 'Could not take the keyboard'
        else:
            self._ungrab()
            self._close_all()
        self.want = None
        self.cond.notify_all()

    def _push(self, code, value):
        self.seq += 1
        self.queue.append((self.seq, code, value))
        self.cond.notify_all()

    def _ungrab(self):
        self.board.give_back()

    def _stop(self):
        self._switch(False)
        self._ungrab()
        self.want = None
        self._close_all()

    def _close_all(self):
        self.board.close()
        self.held.clear()
