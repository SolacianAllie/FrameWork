"""Keyboard to Frame: a headset action (a controller's aux press or combination, a Bracer button) hands
the PC's keyboards to the Frame (pc/key_passthrough.py), which types their keys on a uinput keyboard
of its own (framework/pc_keys.py). The PC's keyboards are read only once asked for, taken only while
the Frame collects and once every key is up, and given back on the action, the PC's hotkey or as soon
as the Frame stops collecting; no key is ever left down on either side."""
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pc'))
sys.path.insert(1, str(ROOT / 'framework'))  # the shared modules (pc/app-files.txt)
sys.path.insert(0, str(ROOT))
import key_passthrough  # noqa: E402
from framework import pc_keys  # noqa: E402

CTRL, ALT, SHIFT, K, A = 29, 56, 42, 37, 30
DEVICES = '''I: Bus=0003 Vendor=046d Product=c33f Version=0111
N: Name="Logitech Keyboard"
H: Handlers=sysrq kbd leds event4
B: EV=120013
B: KEY=1000000000007 ff9f207ac14057ff febeffdfffefffff fffffffffffffffe

I: Bus=0019 Vendor=0000 Product=0001 Version=0000
N: Name="Power Button"
H: Handlers=kbd event2
B: EV=3
B: KEY=10000000000000 0

I: Bus=0003 Vendor=1532 Product=0084 Version=0111
N: Name="Mouse"
H: Handlers=mouse0 event7
B: EV=17
B: KEY=1f0000 0 0 0 0
'''


class Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


class HotkeyTests(unittest.TestCase):
    def test_hotkeys_and_keyboards(self):
        self.assertEqual(key_passthrough.parse_hotkey('Ctrl+Alt+K'), (frozenset({'Ctrl', 'Alt'}), K))
        self.assertEqual(key_passthrough.parse_hotkey('Meta+F5')[1], 63)
        self.assertEqual(key_passthrough.hotkey_text(frozenset({'Alt', 'Ctrl'}), K), 'Ctrl+Alt+K')
        for bad in ('K', 'Shift+K', 'Ctrl+Alt+Space', 'Ctrl+Hyper+K', 7):
            with self.assertRaises(ValueError):
                key_passthrough.parse_hotkey(bad)
        with tempfile.TemporaryDirectory() as tmp:
            devices = Path(tmp) / 'devices'
            devices.write_text(DEVICES)
            self.assertEqual(key_passthrough.keyboards(devices), ['/dev/input/event4'])


class PassthroughTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        fifo = Path(self.tmp.name) / 'event0'
        os.mkfifo(fifo)
        self.reader_path = str(fifo)
        self.writer = os.open(fifo, os.O_RDWR | os.O_NONBLOCK)
        self.clock = Clock()
        self.grabs, self.down_now = [], set()

        def ioctl(fd, op, arg, *mutate):
            if op == key_passthrough.EVIOCGKEY:
                for code in self.down_now:
                    arg[code // 8] |= 1 << code % 8
            else:
                self.grabs.append(arg)
        patcher = mock.patch.object(key_passthrough.fcntl, 'ioctl', side_effect=ioctl)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.keys = key_passthrough.KeyPassthrough(Path(self.tmp.name) / 'keyboard.json', find=lambda: [self.reader_path],
                                                   clock=self.clock)

    def tearDown(self):
        self.keys.close()
        os.close(self.writer)
        self.tmp.cleanup()

    def press(self, *steps):
        for code, value in steps:
            os.write(self.writer, key_passthrough.EVENT.pack(0, 0, 1, code, value))
        self.keys.step(timeout=0.05)

    def test_the_headset_hands_the_keyboard_over_and_the_hotkey_gives_it_back(self):
        keys = self.keys
        # Nothing is read until the Frame asks; the hotkey alone does nothing.
        self.assertEqual(keys.board.devices, {})
        # Not collecting (not streaming): refused, nothing taken.
        with self.assertRaises(ValueError):
            keys.switch(True)
        self.assertEqual((keys.board.devices, self.grabs), ({}, []))
        # The Frame collects, and a controller asks: taken at once (no key down).
        keys.events(0, False, 0)
        self.assertTrue(keys.switch(True)['on'])
        self.assertEqual(self.grabs, [1])
        self.assertEqual(keys.events(0, False, 0), {'on': True, 'next': 0, 'reset': False, 'events': [], 'field': 0})
        # Typing: each key down and up, in order; repeats are left to the Frame.
        self.press((A, 1), (A, 2), (A, 0))
        self.assertEqual(keys.events(0, True, 0)['events'], [[1, A, 1], [2, A, 0]])
        # The give-back hotkey: whatever the Frame was told is down is let go; the hotkey's key is not sent.
        self.press((CTRL, 1), (ALT, 1), (K, 1))
        reply = keys.events(2, True, 0)
        self.assertFalse(reply['on'])
        self.assertEqual(reply['events'], [[3, CTRL, 1], [4, ALT, 1], [5, CTRL, 0], [6, ALT, 0]])
        self.assertEqual(self.grabs, [1], 'given back once the keys are up')
        self.press((K, 0), (ALT, 0), (CTRL, 0))
        self.assertEqual(self.grabs, [1, 0])
        self.assertEqual(keys.board.devices, {}, 'and no longer read')
        # The same headset action gives it back too.
        keys.switch(True)
        self.assertTrue(keys.on)
        self.assertFalse(keys.switch(False)['on'])
        self.assertEqual(self.grabs, [1, 0, 1, 0])

    def test_a_key_held_on_the_pc_is_waited_for(self):
        keys = self.keys
        keys.events(0, False, 0)
        self.down_now = {SHIFT}
        self.assertFalse(keys.switch(True)['on'], 'not while a key is down: the desktop would keep it down')
        self.assertEqual(self.grabs, [])
        self.press((SHIFT, 0))
        self.assertTrue(keys.on)
        self.assertEqual(self.grabs, [1])
        self.assertEqual(keys.events(0, True, 0)['events'], [], 'its release is not sent')

    def test_the_keyboard_comes_back_when_the_frame_stops_collecting(self):
        keys = self.keys
        keys.events(0, False, 0)
        keys.switch(True)
        self.press((SHIFT, 1))
        self.clock.now += key_passthrough.LISTENING + 1
        self.press((SHIFT, 0))
        self.assertFalse(keys.on)
        self.assertEqual(self.grabs, [1, 0])
        self.assertIn('stopped listening', keys.public()['reason'])
        self.assertEqual([e[1:] for e in keys.events(0, True, 0)['events']], [[SHIFT, 1], [SHIFT, 0]])

    def test_keep_on_frame_holds_the_keyboard_while_the_frame_is_away(self):
        keys = self.keys
        self.assertFalse(keys.public()['keep'], 'given back by default')
        self.assertTrue(keys.configure({'keep': True})['keep'])
        keys.events(0, False, 0)
        keys.switch(True)
        self.press((SHIFT, 1))
        self.assertEqual(keys.events(0, True, 0)['events'], [[1, SHIFT, 1]])
        self.press((A, 1))  # not collected before the Frame goes
        # The headset sleeps (a coffee break): still the Frame's, and what is typed meanwhile is dropped.
        self.clock.now += key_passthrough.LISTENING + 60
        self.press((SHIFT, 0), (A, 1), (A, 0))
        self.assertTrue(keys.on)
        self.assertEqual(self.grabs, [1])
        self.assertEqual(keys.public()['reason'], 'Kept for the Frame while it is away')
        # Back (the Frame let go of its keys and removed its keyboard meanwhile): typing goes on.
        reply = keys.events(1, False, 0)
        self.assertEqual((reply['on'], reply['reset'], reply['events']), (True, True, []))
        self.press((A, 1), (A, 0))
        self.assertEqual([e[1:] for e in keys.events(reply['next'], True, 0)['events']], [[A, 1], [A, 0]])
        # Away again: the give-back hotkey still works.
        self.clock.now += key_passthrough.LISTENING + 60
        self.press((CTRL, 1), (ALT, 1), (K, 1), (K, 0), (ALT, 0), (CTRL, 0))
        self.assertFalse(keys.on)
        self.assertEqual(self.grabs, [1, 0])
        again = key_passthrough.KeyPassthrough(Path(self.tmp.name) / 'keyboard.json', find=lambda: [self.reader_path])
        self.assertTrue(again.keep)

    def test_a_text_field_focused_on_the_pc_is_told_to_the_frame_while_it_has_the_keyboard(self):
        keys = self.keys
        keys.events(0, False, 0)
        keys.text_field()  # the keyboard is the PC's: not the Frame's business
        self.assertFalse(keys.watching_fields())
        self.assertEqual(keys.events(0, False, 0)['field'], 0)
        keys.switch(True)
        self.assertTrue(keys.watching_fields())
        keys.text_field()
        # The Frame's poll that knew of none is answered at once (a long wait would come back by the clock).
        self.assertEqual(keys.events(0, True, 2, field=0)['field'], 1)
        self.assertEqual(keys.events(0, True, 0, field=1)['field'], 1)
        for bad in ('1', True, 1.5):
            with self.assertRaises(ValueError):
                keys.events(0, True, 0, field=bad)
        # The Frame gone quiet: no longer watched.
        self.clock.now += key_passthrough.LISTENING + 1
        self.assertFalse(keys.watching_fields())

    def test_settings_are_kept_and_off_refuses(self):
        self.assertEqual(self.keys.configure({'hotkey': 'Meta+F5'})['hotkey'], 'Meta+F5')
        self.assertFalse(self.keys.configure({'enabled': False})['enabled'])
        self.keys.events(0, False, 0)
        with self.assertRaises(ValueError):
            self.keys.switch(True)
        self.assertEqual(self.keys.board.devices, {})
        again = key_passthrough.KeyPassthrough(Path(self.tmp.name) / 'keyboard.json', find=lambda: [self.reader_path])
        self.assertEqual((again.enabled, again.public()['hotkey']), (False, 'Meta+F5'))
        for bad in ({}, {'hotkey': 'K'}, {'enabled': 1}, {'keep': 'yes'}, {'other': True}):
            with self.assertRaises(ValueError):
                self.keys.configure(bad)
        with self.assertRaises(ValueError):
            self.keys.events('0', False, 0)
        with self.assertRaises(ValueError):
            self.keys.switch('on')


class FrameKeyboardTests(unittest.TestCase):
    def test_a_uinput_keyboard_types_and_lets_go(self):
        calls, writes = [], []
        board = pc_keys.VirtualKeyboard(opener=lambda *a: 9, ioctl=lambda fd, op, *arg: calls.append(op),
                                        write=lambda fd, data: writes.append(data))
        with mock.patch.object(pc_keys.os, 'close'):
            keys = pc_keys.PcKeys(call=None, streaming=lambda: True, keyboard=board)
            keys.apply({'on': True, 'next': 2, 'events': [[1, A, 1], [2, CTRL, 1]]})
            self.assertEqual(calls[0], pc_keys.UI_SET_EVBIT)
            self.assertEqual(calls[-2:], [pc_keys.UI_DEV_SETUP, pc_keys.UI_DEV_CREATE])
            self.assertEqual([struct.unpack('llHHi', w[:24])[3:] for w in writes], [(A, 1), (CTRL, 1)])
            self.assertTrue(all(len(w) == 48 for w in writes), 'each key with its report')
            # Keys missed: every key down is let go before going on.
            keys.apply({'on': True, 'next': 9, 'reset': True, 'events': [[9, A, 0]]})
            self.assertEqual(board.down, set())
            # Handed back: the keyboard is removed.
            keys.apply({'on': False, 'next': 9, 'events': []})
            self.assertEqual(calls[-1], pc_keys.UI_DEV_DESTROY)
            self.assertIsNone(board.fd)
            with self.assertRaises(ValueError):
                keys.apply({'on': 'yes', 'next': 1})

    def test_a_text_field_focused_on_the_pc_opens_the_keyboard_typing_there(self):
        import asyncio
        board = mock.Mock()
        replies = [{'on': True, 'next': 0, 'events': [], 'field': 4},   # the first count: only learnt
                   {'on': True, 'next': 0, 'events': [], 'field': 5},   # a field focused
                   {'on': True, 'next': 0, 'events': [], 'field': 5},
                   {'on': False, 'next': 0, 'events': [], 'field': 6}]  # handed back meanwhile: nothing
        bodies, opened = [], []
        stop = asyncio.Event()

        def call(method, path, body):
            bodies.append(dict(body))
            if len(bodies) == len(replies):
                stop.set()
            return replies[len(bodies) - 1]

        async def text_field():
            opened.append(len(bodies))
        keys = pc_keys.PcKeys(call=call, streaming=lambda: True, keyboard=board, text_field=text_field)
        asyncio.run(keys.run(stop))
        self.assertEqual(opened, [2])
        self.assertNotIn('field', bodies[0], 'a companion before text fields refuses the key')
        self.assertEqual([b.get('field') for b in bodies[1:]], [4, 5, 5])
        # An older companion's answer (no count): nothing opens, and it is never asked with one.
        keys = pc_keys.PcKeys(call=None, streaming=lambda: True, keyboard=board)
        self.assertFalse(keys.apply({'on': True, 'next': 0}))
        self.assertIsNone(keys.field)


if __name__ == '__main__':
    unittest.main()
