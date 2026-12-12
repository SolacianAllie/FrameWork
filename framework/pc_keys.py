"""Keyboard to Frame, the Frame's side: the paired PC's keyboard typing on the Frame while streaming.

The PC companion (pc/key_passthrough.py) holds its keyboards once the headset asks for them and
queues their keys. While the Frame streams from that PC, this collects them (a long poll on the kept connection)
and types them on a keyboard of its own: a uinput device ("FrameWork PC Keyboard"), made when the PC
hands its keyboard over and removed when it takes it back, so it is seen as a keyboard plugged into
the Frame (Steam's fields, the Frame's desktop). Every key still down is let go whenever the link
ends. /dev/uinput is the `input` group's, which the steamos user is in: nothing on the Frame changes.

While the PC's keyboard is here, a text field focused on the PC (clicked with a controller) opens the
Frame's keyboard typing on the PC: the PC's answers count them (`field`), and `text_field()` (from
the service) runs for each new one. The poll asks with `field` only once the PC has answered with
one (older companions refuse the key).
"""
import asyncio
import fcntl
import logging
import os
import struct
import time

from .desktop_keys import strokes

LOG = logging.getLogger('framework.pc_keys')
UINPUT = '/dev/uinput'
EV_SYN, EV_KEY, SYN_REPORT = 0, 1, 0
UI_SET_EVBIT, UI_SET_KEYBIT = 0x40045564, 0x40045565     # _IOW('U', 100/101, int)
UI_DEV_SETUP, UI_DEV_CREATE, UI_DEV_DESTROY = 0x405c5503, 0x5501, 0x5502
BUS_VIRTUAL = 0x06
EVENT = struct.Struct('llHHi')                            # struct input_event (64-bit)
NAME = b'FrameWork PC Keyboard'
WAIT = 2.0                                                # the PC answers within this (long poll)
IDLE = 3.0                                                # between looks while not streaming


class VirtualKeyboard:
    """A uinput keyboard with every standard key (1-255)."""

    def __init__(self, path=UINPUT, opener=os.open, ioctl=fcntl.ioctl, write=os.write, name=NAME):
        self.path, self.opener, self.ioctl, self.write, self.name = path, opener, ioctl, write, name
        self.fd = None
        self.down = set()

    def open(self):
        if self.fd is not None:
            return
        fd = self.opener(self.path, os.O_WRONLY | os.O_NONBLOCK | os.O_CLOEXEC)
        try:
            self.ioctl(fd, UI_SET_EVBIT, EV_KEY)
            for code in range(1, 256):
                self.ioctl(fd, UI_SET_KEYBIT, code)
            # struct uinput_setup: input_id (bustype, vendor, product, version), name[80], ff_effects_max
            self.ioctl(fd, UI_DEV_SETUP, struct.pack('HHHH80sI', BUS_VIRTUAL, 0x1209, 0xf4a1, 1, self.name, 0))
            self.ioctl(fd, UI_DEV_CREATE)
        except OSError:
            os.close(fd)
            raise
        self.fd = fd

    def key(self, code, down):
        if self.fd is None or not 0 < code < 256:
            return
        now = time.time()
        sec, usec = int(now), int(now % 1 * 1e6)
        self.write(self.fd, EVENT.pack(sec, usec, EV_KEY, code, 1 if down else 0) + EVENT.pack(sec, usec, EV_SYN, SYN_REPORT, 0))
        (self.down.add if down else self.down.discard)(code)

    def release(self):
        for code in sorted(self.down):
            self.key(code, False)

    def close(self):
        if self.fd is None:
            return
        try:
            self.release()
            self.ioctl(self.fd, UI_DEV_DESTROY)
        except OSError:
            pass
        finally:
            os.close(self.fd)
            self.fd = None
            self.down.clear()


class FrameTyping:
    """FrameWork's own keyboard typing on the Frame (its Type on key set to Frame): its keys pressed on a
    keyboard of its own ("FrameWork Keyboard"), made as soon as it types here (a new keyboard is missed
    for a moment while the system takes it in) and removed when it closes or goes back to the PC."""

    def __init__(self, keyboard=None):
        self.keyboard = keyboard or VirtualKeyboard(name=b'FrameWork Keyboard')

    def target(self, target):
        """The keyboard types on `target` now ('frame', 'pc', or None once it closed)."""
        if target != 'frame':
            self.close()
            return
        try:
            self.keyboard.open()
        except OSError as exc:
            LOG.warning('Typing on the Frame is unavailable: %s', exc)

    def type(self, request):
        presses = strokes(request)
        if not presses:
            return
        self.keyboard.open()
        for code, down in presses:
            self.keyboard.key(code, down)

    def close(self):
        self.keyboard.close()


class PcKeys:
    """Collects the PC's keys while streaming from it; `streaming()` and `call(method, path, body)`
    come from the service."""

    def __init__(self, call, streaming, keyboard=None, text_field=None):
        self.call, self.streaming, self.text_field = call, streaming, text_field
        self.keyboard = keyboard or VirtualKeyboard()
        self.after, self.on = 0, False
        self.field = None  # the PC's count of text fields focused, once it sends one
        self.error = ''

    def status(self):
        return {'on': self.on, 'error': self.error}

    def apply(self, reply):
        """One answer from the PC: its keys typed, the keyboard made or removed with its switch.
        True when a text field was focused on the PC since the last answer (while its keyboard is here)."""
        if not isinstance(reply, dict) or type(reply.get('on')) is not bool or \
                isinstance(reply.get('next'), bool) or not isinstance(reply.get('next'), int):
            raise ValueError('Invalid keyboard reply')
        if reply['on'] and not self.on:
            self.keyboard.open()
        if reply.get('reset'):
            self.keyboard.release()  # keys were missed: none is left down
        for item in reply.get('events') or []:
            if isinstance(item, list) and len(item) == 3 and all(type(v) is int for v in item) and item[0] > self.after:
                self.keyboard.key(item[1], item[2] == 1)
        self.after = reply['next']
        if self.on and not reply['on']:
            self.keyboard.close()
        self.on = reply['on']
        field = reply.get('field')
        if isinstance(field, bool) or not isinstance(field, int):
            return False
        focused = self.field is not None and field != self.field and self.on
        self.field = field
        return focused

    def end(self):
        self.keyboard.close()
        self.on = False
        self.field = None  # asked again without it: the PC may have been updated or replaced

    async def run(self, stop):
        while not stop.is_set():
            if not self.streaming():
                self.end()
                await asyncio.sleep(IDLE)
                continue
            try:
                body = {'after': self.after, 'on': self.on, 'wait': WAIT}
                if self.field is not None:
                    body['field'] = self.field
                reply = await asyncio.to_thread(self.call, 'POST', '/keyboard/events', body)
                focused = self.apply(reply)
                self.error = ''
                if focused and self.text_field:
                    await self.text_field()
            except (ConnectionError, LookupError, OSError, ValueError) as exc:
                # Not reached, an older companion, or a Windows PC: let go and look again later.
                if self.error != str(exc)[:200]:
                    LOG.info('PC keyboard: %s', exc)
                self.error = str(exc)[:200]
                self.end()
                await asyncio.sleep(IDLE * 5)
