"""Keyboard to Frame, text fields and the Mirror Device on a Windows PC (pc/windows_keys.py,
pc/windows_audio.py). One low-level hook stands for every keyboard: keys are reported as evdev codes,
swallowed only while the keyboard is the Frame's, never taken when another program injected them,
and the hook never waits long. A focused editable text field counts. The Mirror Device is SteamVR's
own setting, chosen from Windows' playback devices.

The logic runs everywhere with fakes; WindowsApiTests drive the real hooks, MSAA and the device list
on Windows (the Windows CI job)."""
import ctypes
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pc'))
sys.path.insert(1, str(ROOT / 'framework'))  # the shared modules (pc/app-files.txt)
import key_passthrough  # noqa: E402
import windows_audio  # noqa: E402
import windows_keys  # noqa: E402

A, SHIFT, CTRL, ALT, K = 30, 42, 29, 56, 37
# (virtual key, scancode, flags) as a hook sees them
KEY_A, KEY_SHIFT = (0x41, 0x1E, 0), (0xA0, 0x2A, 0)
KEY_CTRL, KEY_ALT, KEY_K = (0xA2, 0x1D, 0), (0xA4, 0x38, 0), (0x4B, 0x25, 0)


class FakeLoop:
    made = []

    def __init__(self, install, name, starts=True):
        self.install, self.name, self.starts, self.stopped = install, name, starts, False
        FakeLoop.made.append(self)

    def start(self):
        return self.starts

    def stop(self):
        self.stopped = True


class Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


class KeyCodeTests(unittest.TestCase):
    def test_keys_as_a_hook_sees_them_are_evdev_codes(self):
        for vk, scan, extended, code in (
                (0x41, 0x1E, False, 30),   # A
                (0x7B, 0x58, False, 88),   # F12
                (0xA3, 0x1D, True, 97),    # Right Ctrl
                (0xA5, 0x38, True, 100),   # Right Alt
                (0x26, 0x48, True, 103),   # Up (the gray arrow)
                (0x68, 0x48, False, 72),   # Keypad 8
                (0x0D, 0x1C, True, 96),    # Keypad Enter
                (0x5B, 0x5B, True, 125),   # Windows key
                (0x13, 0x45, False, 119),  # Pause
                (0x90, 0x45, True, 69),    # Num Lock (the same scancode)
                (0x2C, 0x54, False, 99),   # Print Screen with Alt
                (0xA1, 0x36, True, 54),    # Right Shift, flagged extended
                (0xAD, 0x20, True, 113),   # Mute
                (0xE2, 0x56, False, 86)):  # the key left of Z on ISO keyboards
            self.assertEqual(windows_keys.key_code(vk, scan, extended), code, hex(vk))
        self.assertIsNone(windows_keys.key_code(0xA0, 0x2A, True), "a keyboard's fake Shift")
        self.assertIsNone(windows_keys.key_code(0xFF, 0, False))


class HookKeyboardTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        FakeLoop.made.clear()
        self.down_now, self.clock = set(), Clock()
        self.board = windows_keys.HookKeyboards(loop=FakeLoop, down_now=lambda: set(self.down_now))
        self.keys = key_passthrough.KeyPassthrough(Path(tmp.name) / 'keyboard.json', board=self.board, clock=self.clock)

    def key(self, key, down, flags=0):
        vk, scan, own = key
        return self.board.event(vk, scan, own | flags, down)

    def test_the_hook_takes_the_keyboard_and_the_hotkey_gives_it_back(self):
        keys = self.keys
        self.assertEqual(FakeLoop.made, [], 'no hook until the Frame asks')
        keys.events(0, False, 0)
        self.assertTrue(keys.switch(True)['on'])
        self.assertEqual(keys.public()['keyboards'], 1)
        # Taken: each key reaches only the Frame; a held key's repeats are not sent again.
        self.assertEqual([self.key(KEY_A, True), self.key(KEY_A, True), self.key(KEY_A, False)], [True] * 3)
        self.assertEqual(keys.events(0, True, 0)['events'], [[1, A, 1], [2, A, 0]])
        # Typed by another program (Type on PC through the Monitors helper): passed on, never sent.
        self.assertFalse(self.key(KEY_A, True, windows_keys.LLKHF_INJECTED))
        self.assertFalse(self.key(KEY_A, False, windows_keys.LLKHF_INJECTED))
        self.assertEqual(keys.events(2, True, 0)['events'], [])
        # The give-back hotkey: its keys stay the Frame's until all are up, then the hook goes.
        self.assertEqual([self.key(KEY_CTRL, True), self.key(KEY_ALT, True), self.key(KEY_K, True)], [True] * 3)
        self.assertFalse(keys.on)
        self.assertEqual([self.key(KEY_K, False), self.key(KEY_ALT, False), self.key(KEY_CTRL, False)], [True] * 3)
        self.assertTrue(FakeLoop.made[0].stopped)
        self.assertEqual(keys.public()['keyboards'], 0)
        self.assertFalse(self.key(KEY_A, True), 'the PC types again')
        self.assertEqual([e[1:] for e in keys.events(2, False, 0)['events']], [[CTRL, 1], [ALT, 1], [CTRL, 0], [ALT, 0]])

    def test_a_key_held_as_the_hook_comes_is_waited_for(self):
        self.keys.events(0, False, 0)
        self.down_now = {SHIFT}
        self.assertFalse(self.keys.switch(True)['on'])
        self.assertFalse(self.key(KEY_SHIFT, False), 'its release reaches the PC, which saw it go down')
        self.assertTrue(self.keys.on)
        self.assertEqual(self.keys.events(0, True, 0)['events'], [])

    def test_a_busy_passthrough_never_holds_a_key_up(self):
        self.keys.events(0, False, 0)
        self.keys.switch(True)
        held, done = threading.Event(), threading.Event()

        def hold():
            with self.keys.cond:
                held.set()
                done.wait(2)
        threading.Thread(target=hold).start()
        held.wait(2)
        with mock.patch.object(windows_keys, 'HOOK_WAIT', 0.01):
            started = time.monotonic()
            self.assertFalse(self.key(KEY_A, True), 'let through rather than wait')
            self.assertLess(time.monotonic() - started, 0.5)
        done.set()

    def test_a_hook_windows_refuses_is_said(self):
        board = windows_keys.HookKeyboards(loop=lambda install, name: FakeLoop(install, name, starts=False))
        with tempfile.TemporaryDirectory() as tmp:
            keys = key_passthrough.KeyPassthrough(Path(tmp) / 'keyboard.json', board=board)
            keys.events(0, False, 0)
            with self.assertRaisesRegex(ValueError, 'did not let FrameWork watch the keyboard'):
                keys.switch(True)
            self.assertTrue(FakeLoop.made[-1].stopped)


class TextFieldTests(unittest.TestCase):
    def setUp(self):
        FakeLoop.made.clear()
        self.fields, self.answers = [], {}
        self.watch = windows_keys.TextFields(lambda: self.fields.append(1), loop=FakeLoop,
                                             ask=lambda hwnd, obj, child: self.answers.get(hwnd, (None, None)))

    def test_an_editable_text_field_counts(self):
        watch = self.watch
        watch.want(False)
        self.assertEqual(FakeLoop.made, [])
        watch.want(True)
        watch.want(True)
        self.assertEqual(len(FakeLoop.made), 1, 'one hook')
        self.assertEqual(watch.public(), {'watching': True, 'reason': ''})
        self.answers = {1: (42, 0x100000), 2: (42, 0x40), 3: (42, 0x1), 4: (10, 0), 5: (None, None)}
        for hwnd in (1, 2, 3, 4, 5):
            watch.focused(hwnd, -4, 0)
        self.assertEqual(self.fields, [1], 'focusable text only: not read-only, unavailable, a window or gone')
        watch.want(False)
        self.assertTrue(FakeLoop.made[0].stopped)
        self.assertEqual(watch.public(), {'watching': False, 'reason': ''})
        watch.chromium_apps(True)  # nothing to set up on Windows

    def test_a_focus_while_an_app_is_asked_is_looked_at_next(self):
        asked = []

        def ask(hwnd, obj, child):
            asked.append(hwnd)
            if hwnd == 1:  # COM pumps messages while it waits: two more focus changes come meanwhile
                self.watch.focused(2, -4, 0)
                self.watch.focused(3, -4, 0)
            return (42, 0) if hwnd == 3 else (10, 0)
        self.watch.ask = ask
        self.watch.focused(1, -4, 0)
        self.assertEqual((asked, self.fields), ([1, 3], [1]))

    def test_a_refused_hook_says_why_once(self):
        watch = windows_keys.TextFields(lambda: None, loop=lambda install, name: FakeLoop(install, name, starts=False))
        watch.want(True)
        self.assertIn('Windows refused', watch.public()['reason'])
        watch.want(True)
        self.assertEqual(len(FakeLoop.made), 1, 'not tried over and over')
        watch.want(False)
        watch.want(True)
        self.assertEqual(len(FakeLoop.made), 2)


FIIO, SPDIF = '{0.0.0.00000000}.{11111111-0000-4000-8000-000000000001}', '{0.0.0.00000000}.{22222222-0000-4000-8000-000000000002}'


class MirrorDeviceTests(unittest.TestCase):
    def setUp(self):
        self.values = {'audio_mirror': False, 'audio_mirror_device': '', 'audio_mirror_device_name': ''}
        self.devices = [{'name': FIIO, 'label': 'Speakers (FiiO K5 Pro)'}, {'name': SPDIF, 'label': 'Digital Audio (S/PDIF)'}]
        self.reads, self.up, self.clock = 0, True, Clock()

        def outputs():
            self.reads += 1
            if isinstance(self.devices, Exception):
                raise self.devices
            return list(self.devices)
        self.mirror = windows_audio.SteamVRMirror(lambda: dict(self.values), self.values.__setitem__, lambda: self.up,
                                                  outputs=outputs, clock=self.clock)

    def test_the_mirror_device_is_steamvrs_own_setting(self):
        mirror = self.mirror
        status = mirror.public()
        self.assertEqual(status, {'on': False, 'active': False, 'speakers': None, 'device': '', 'devices': self.devices,
                                  'reason': 'Plays while the Frame streams from this PC'})
        self.assertTrue(mirror.set(True)['active'])
        status = mirror.set_device(SPDIF)
        self.assertEqual((self.values['audio_mirror_device'], self.values['audio_mirror_device_name']),
                         (SPDIF, 'Digital Audio (S/PDIF)'), "as SteamVR's Audio settings keep it")
        self.assertEqual((status['device'], status['speakers'], status['active']), (SPDIF, 'Digital Audio (S/PDIF)', True))
        # Unplugged: said so, kept, listed with its saved name; choosing it again changes nothing.
        self.devices = self.devices[:1]
        self.clock.now += windows_audio.DEVICES_EVERY
        mirror.sync()
        status = mirror.public()
        self.assertEqual((status['active'], status['reason']), (False, 'Digital Audio (S/PDIF) is not connected'))
        self.assertEqual(status['devices'][-1], {'name': SPDIF, 'label': 'Digital Audio (S/PDIF) (not connected)'})
        self.assertEqual(mirror.set_device(SPDIF)['device'], SPDIF)
        # Automatic: SteamVR's Default.
        status = mirror.set_device('')
        self.assertEqual((self.values['audio_mirror_device'], self.values['audio_mirror_device_name'], status['speakers']),
                         ('', '', None))
        for bad in (7, 'two\nlines', 'x' * 300, '{0.0.0.00000000}.{not-there}'):
            with self.assertRaises(ValueError):
                mirror.set_device(bad)
        with self.assertRaises(ValueError):
            mirror.set('yes')

    def test_the_device_list_is_read_on_the_loop_and_kept_when_windows_does_not_answer(self):
        mirror = self.mirror
        mirror.public()
        mirror.public()
        self.assertEqual(self.reads, 1, 'not read for each request')
        mirror.sync()
        self.assertEqual(self.reads, 1)
        self.devices = OSError('no answer')
        self.clock.now += windows_audio.DEVICES_EVERY
        mirror.sync()
        self.assertEqual(len(mirror.public()['devices']), 2, 'the last list read')


@unittest.skipUnless(os.name == 'nt', 'the Windows APIs')
class WindowsApiTests(unittest.TestCase):
    def test_the_companion_runs_its_windows_parts(self):
        import framework_pc
        with tempfile.TemporaryDirectory() as tmp:
            service = framework_pc.Service('t' * 32, Path(tmp) / 'log.txt', Path(tmp) / 'rules', Path(tmp))
            status = service.status()
            self.assertTrue(status['keyboard']['available'])
            self.assertEqual(status['keyboard']['text_fields'], {'watching': False, 'reason': ''})
            self.assertIsInstance(status['audio_mirror']['devices'], list)
            self.assertIn('audio_mirror_device', framework_pc.PC_SETTINGS)

    def test_the_playback_devices_are_listed(self):
        try:
            devices = windows_audio.outputs()
        except OSError as exc:  # a runner without the audio service
            self.skipTest(str(exc))
        for device in devices:
            self.assertEqual(set(device), {'name', 'label'})
            self.assertTrue(device['name'].startswith('{'), device)

    def test_the_hook_reads_and_takes_the_keyboard(self):
        class KEYBDINPUT(ctypes.Structure):
            _fields_ = [('wVk', ctypes.c_ushort), ('wScan', ctypes.c_ushort), ('dwFlags', ctypes.c_ulong),
                        ('time', ctypes.c_ulong), ('dwExtraInfo', ctypes.c_size_t)]

        class INPUT(ctypes.Structure):
            class _Input(ctypes.Union):
                _fields_ = [('ki', KEYBDINPUT), ('pad', ctypes.c_byte * 32)]
            _fields_ = [('type', ctypes.c_ulong), ('input', _Input)]
        user32 = ctypes.WinDLL('user32', use_last_error=True)
        user32.SendInput.argtypes = [ctypes.c_uint, ctypes.POINTER(INPUT), ctypes.c_int]

        def send(scan, up):
            item = INPUT(type=1)  # INPUT_KEYBOARD; KEYEVENTF_SCANCODE (8), KEYEVENTF_KEYUP (2)
            item.input.ki = KEYBDINPUT(wScan=scan, dwFlags=8 | (2 if up else 0))
            self.assertEqual(user32.SendInput(1, ctypes.byref(item), ctypes.sizeof(INPUT)), 1, ctypes.get_last_error())
        with tempfile.TemporaryDirectory() as tmp:
            # injected=True: this test types by SendInput, which the companion never takes.
            keys = key_passthrough.KeyPassthrough(Path(tmp) / 'keyboard.json',
                                                  board=windows_keys.HookKeyboards(injected=True))
            try:
                keys.events(0, False, 0)
                self.assertTrue(keys.switch(True)['on'])
                send(0x1E, False)
                send(0x1E, True)
                got, deadline = [], time.monotonic() + 5
                while len(got) < 2 and time.monotonic() < deadline:
                    got += keys.events(len(got), True, 0.5)['events']
                self.assertEqual([e[1:] for e in got], [[A, 1], [A, 0]])
            finally:
                keys.close()

    def test_a_text_field_is_known_by_its_role_and_state(self):
        windows = windows_keys.api()
        windows['ole32'].CoInitializeEx(None, windows_keys.COINIT_APARTMENTTHREADED)
        user32 = ctypes.WinDLL('user32', use_last_error=True)
        user32.CreateWindowExW.restype = ctypes.c_void_p
        user32.CreateWindowExW.argtypes = [ctypes.c_ulong, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_ulong, ctypes.c_int,
                                           ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p,
                                           ctypes.c_void_p, ctypes.c_void_p]
        user32.DestroyWindow.argtypes = [ctypes.c_void_p]
        for style, field in ((0, True), (0x800, False)):  # ES_READONLY
            hwnd = user32.CreateWindowExW(0, 'EDIT', 'text', 0x80000000 | style, 0, 0, 200, 40, None, None, None, None)
            self.assertTrue(hwnd, ctypes.get_last_error())
            try:
                role, state = windows_keys.accessible(hwnd, -4, 0)  # OBJID_CLIENT, CHILDID_SELF
                self.assertEqual(role, windows_keys.ROLE_SYSTEM_TEXT)
                self.assertEqual(windows_keys.is_text_field(role, state), field, hex(state))
            finally:
                user32.DestroyWindow(hwnd)
        watch = windows_keys.TextFields(lambda: None)
        watch.want(True)
        self.assertEqual(watch.public(), {'watching': True, 'reason': ''}, 'the focus hook is installed')
        watch.close()


if __name__ == '__main__':
    unittest.main()
