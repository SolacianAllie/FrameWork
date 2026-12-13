"""Keyboard to Frame and text fields on a Windows PC: what key_passthrough.py and the companion use
there in place of evdev and AT-SPI (Linux, text_fields.py).

HookKeyboards: every keyboard of the PC through one low-level keyboard hook (WH_KEYBOARD_LL),
installed only once the Frame asks for the keyboard and removed once it is given back. Keys are
reported with the key codes evdev uses (Linux input codes: what the Frame types on its keyboard), and
while the keyboard is taken they reach only the Frame (the hook swallows them). Keys another program
injects are never reported or taken: Type on PC types through the Monitors helper's SendInput, and
remote desktop tools inject too. Windows wants a hook's answer at once (it passes the key on, and in
time removes a slow hook), so the hook waits at most HOOK_WAIT for the passthrough's lock and
otherwise lets the key through.

TextFields: while watching, a focus hook (SetWinEventHook, EVENT_OBJECT_FOCUS) asks each focused
object for its accessible role and state (MSAA: AccessibleObjectFromEvent); an editable text field
(ROLE_SYSTEM_TEXT, neither read-only nor unavailable) counts. Chromium-based apps (Steam's windows,
VS Code and other Electron apps, Chrome) switch their accessibility on when a client asks a window of
theirs like this, so unlike Linux nothing is set up at login.

Each hook has a thread of its own with a message loop (both are delivered through one); stopping
posts it WM_QUIT. Standard library only (ctypes); the hooks run on Windows only."""
import ctypes
import threading
import time

HOOK_WAIT = 0.25          # longest wait for the passthrough's lock inside the keyboard hook
START_WAIT = 2.0          # longest wait for a hook's thread to install it
WH_KEYBOARD_LL, HC_ACTION = 13, 0
WM_KEYDOWN, WM_SYSKEYDOWN, WM_QUIT = 0x100, 0x104, 0x12
LLKHF_EXTENDED, LLKHF_LOWER_IL_INJECTED, LLKHF_INJECTED = 0x01, 0x02, 0x10
PM_NOREMOVE, MAPVK_VK_TO_VSC_EX = 0, 4
EVENT_OBJECT_FOCUS = 0x8005
WINEVENT_OUTOFCONTEXT, WINEVENT_SKIPOWNPROCESS = 0x0, 0x2
COINIT_APARTMENTTHREADED = 0x2
ROLE_SYSTEM_TEXT = 42
STATE_SYSTEM_UNAVAILABLE, STATE_SYSTEM_READONLY = 0x1, 0x40
VT_I4 = 3
GET_ROLE, GET_STATE, RELEASE = 13, 14, 2   # IAccessible's function table: get_accRole, get_accState; Release

# Set 1 scancodes 0x01-0x58 are evdev's key codes as they are. The rest, by the scancode after 0xE0:
EXTENDED = {0x1C: 96, 0x1D: 97, 0x35: 98, 0x37: 99, 0x38: 100, 0x46: 119, 0x47: 102, 0x48: 103, 0x49: 104,
            0x4B: 105, 0x4D: 106, 0x4F: 107, 0x50: 108, 0x51: 109, 0x52: 110, 0x53: 111, 0x5B: 125, 0x5C: 126,
            0x5D: 127, 0x20: 113, 0x2E: 114, 0x30: 115, 0x22: 164, 0x24: 166, 0x10: 165, 0x19: 163, 0x5E: 116,
            0x5F: 142, 0x65: 217, 0x32: 172, 0x6A: 158, 0x69: 159, 0x67: 173, 0x6C: 155, 0x21: 140, 0x6B: 157}
# ... and the international keys past 0x58.
PLAIN = {0x70: 93, 0x73: 89, 0x79: 92, 0x7B: 94, 0x7D: 124, 0x7E: 121, 0xF1: 123, 0xF2: 122}
# By virtual key where a hook's scancode is not enough: Pause and Num Lock share 0x45, Print Screen
# is 0x54 with Alt, and Right Shift comes flagged extended.
BY_VK = {0x13: 119, 0x90: 69, 0x2C: 99, 0xA0: 42, 0xA1: 54}
FAKE_SHIFT = 0x2A   # extended: the Left Shift a keyboard adds around the gray arrows and the like (Num Lock on)
GENERIC_VKS = (0x10, 0x11, 0x12)  # Shift, Ctrl, Alt: their left and right keys are asked instead


def key_code(vk, scan, extended):
    """The evdev key code of a key as a hook sees it, or None for a key the Frame does not type."""
    if extended and scan == FAKE_SHIFT:
        return None
    if vk in BY_VK:
        return BY_VK[vk]
    if extended:
        return EXTENDED.get(scan)
    return scan if 0 < scan <= 0x58 else PLAIN.get(scan)


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [('vkCode', ctypes.c_ulong), ('scanCode', ctypes.c_ulong), ('flags', ctypes.c_ulong),
                ('time', ctypes.c_ulong), ('dwExtraInfo', ctypes.c_size_t)]


class MSG(ctypes.Structure):
    _fields_ = [('hwnd', ctypes.c_void_p), ('message', ctypes.c_uint), ('wParam', ctypes.c_size_t),
                ('lParam', ctypes.c_ssize_t), ('time', ctypes.c_ulong), ('x', ctypes.c_long), ('y', ctypes.c_long),
                ('private', ctypes.c_ulong)]


class VARIANT(ctypes.Structure):
    class _Value(ctypes.Union):
        _fields_ = [('lVal', ctypes.c_long), ('pointers', ctypes.c_void_p * 2)]
    _fields_ = [('vt', ctypes.c_ushort), ('reserved', ctypes.c_ushort * 3), ('value', _Value)]


_API = None


def api():
    """user32, kernel32, ole32, oleaut32, oleacc and the callback types, set up once."""
    global _API
    if _API is None:
        user32 = ctypes.WinDLL('user32', use_last_error=True)
        kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
        ole32, oleaut32, oleacc = ctypes.WinDLL('ole32'), ctypes.WinDLL('oleaut32'), ctypes.WinDLL('oleacc')
        hook_proc = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, ctypes.c_size_t, ctypes.c_ssize_t)
        event_proc = ctypes.WINFUNCTYPE(None, ctypes.c_void_p, ctypes.c_ulong, ctypes.c_void_p, ctypes.c_long,
                                        ctypes.c_long, ctypes.c_ulong, ctypes.c_ulong)
        for dll, name, restype, argtypes in (
                (user32, 'SetWindowsHookExW', ctypes.c_void_p, [ctypes.c_int, hook_proc, ctypes.c_void_p, ctypes.c_ulong]),
                (user32, 'CallNextHookEx', ctypes.c_ssize_t, [ctypes.c_void_p, ctypes.c_int, ctypes.c_size_t, ctypes.c_ssize_t]),
                (user32, 'UnhookWindowsHookEx', ctypes.c_int, [ctypes.c_void_p]),
                (user32, 'SetWinEventHook', ctypes.c_void_p, [ctypes.c_ulong, ctypes.c_ulong, ctypes.c_void_p, event_proc,
                                                              ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong]),
                (user32, 'UnhookWinEvent', ctypes.c_int, [ctypes.c_void_p]),
                (user32, 'GetMessageW', ctypes.c_int, [ctypes.POINTER(MSG), ctypes.c_void_p, ctypes.c_uint, ctypes.c_uint]),
                (user32, 'PeekMessageW', ctypes.c_int, [ctypes.POINTER(MSG), ctypes.c_void_p, ctypes.c_uint, ctypes.c_uint,
                                                        ctypes.c_uint]),
                (user32, 'TranslateMessage', ctypes.c_int, [ctypes.POINTER(MSG)]),
                (user32, 'DispatchMessageW', ctypes.c_ssize_t, [ctypes.POINTER(MSG)]),
                (user32, 'PostThreadMessageW', ctypes.c_int, [ctypes.c_ulong, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t]),
                (user32, 'GetAsyncKeyState', ctypes.c_short, [ctypes.c_int]),
                (user32, 'MapVirtualKeyW', ctypes.c_uint, [ctypes.c_uint, ctypes.c_uint]),
                (kernel32, 'GetCurrentThreadId', ctypes.c_ulong, []),
                (kernel32, 'GetModuleHandleW', ctypes.c_void_p, [ctypes.c_wchar_p]),
                (ole32, 'CoInitializeEx', ctypes.c_long, [ctypes.c_void_p, ctypes.c_ulong]),
                (ole32, 'CoUninitialize', None, []),
                (oleaut32, 'VariantClear', ctypes.c_long, [ctypes.POINTER(VARIANT)]),  # OLE Automation's, not ole32's
                (oleacc, 'AccessibleObjectFromEvent', ctypes.c_long, [ctypes.c_void_p, ctypes.c_long, ctypes.c_long,
                                                                     ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(VARIANT)])):
            function = getattr(dll, name)
            function.restype, function.argtypes = restype, argtypes
        _API = {'user32': user32, 'kernel32': kernel32, 'ole32': ole32, 'oleaut32': oleaut32, 'oleacc': oleacc,
                'hook_proc': hook_proc, 'event_proc': event_proc}
    return _API


class MessageLoop:
    """A thread with a message loop for a hook: `install()` runs on it and returns the hook's undo
    (None when it could not be installed). `stop` never waits for the thread."""

    def __init__(self, install, name):
        self.install, self.name = install, name
        self.thread_id, self.ok, self.stopped = None, False, False
        self.ready = threading.Event()

    def start(self):
        threading.Thread(target=self._run, name=self.name, daemon=True).start()
        self.ready.wait(START_WAIT)
        return self.ok

    def stop(self):
        self.stopped = True
        if self.thread_id:
            api()['user32'].PostThreadMessageW(self.thread_id, WM_QUIT, 0, 0)

    def _run(self):
        user32, msg = api()['user32'], MSG()
        user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, PM_NOREMOVE)  # its queue, for WM_QUIT
        self.thread_id = api()['kernel32'].GetCurrentThreadId()
        try:
            undo = self.install()
        except OSError:
            undo = None
        self.ok = undo is not None and not self.stopped
        self.ready.set()
        if undo is None:
            return
        try:
            while self.ok and user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
        finally:
            undo()


def keys_down_now():
    """The evdev codes of the keys down right now (a key held as the hook comes is waited for)."""
    user32, down = api()['user32'], set()
    for vk in range(0x08, 0xFF):
        if vk not in GENERIC_VKS and user32.GetAsyncKeyState(vk) & 0x8000:
            scan = user32.MapVirtualKeyW(vk, MAPVK_VK_TO_VSC_EX)
            code = key_code(vk, scan & 0xFF, bool(scan & 0xFF00))
            if code is not None:
                down.add(code)
    return down


class HookKeyboards:
    """key_passthrough's keyboards on Windows: one hook stands for every keyboard of the PC."""
    missing = 'Windows did not let FrameWork watch the keyboard'

    def __init__(self, loop=MessageLoop, down_now=keys_down_now, injected=False):
        self.loop_type, self.down_now, self.injected = loop, down_now, injected  # injected: tests only
        self.on_key = self.lock = None
        self.loop = None
        self.taken = False      # its keys reach only the Frame
        self.down = set()       # codes down as the hook saw them: a repeat is not reported again

    def bind(self, on_key, lock):
        self.on_key, self.lock = on_key, lock

    @property
    def count(self):
        return 1 if self.loop is not None else 0

    def scan(self):
        """Installs the hook once; returns the keys down as it starts."""
        if self.loop is not None:
            return set()
        loop = self.loop_type(self._install, 'FrameWork keyboard hook')
        if not loop.start():
            loop.stop()
            return set()
        self.loop = loop
        return self.down_now()

    def take(self):
        self.taken = self.loop is not None
        return self.taken

    def give_back(self):
        self.taken = False

    def close(self):
        self.taken = False
        self.down.clear()
        loop, self.loop = self.loop, None
        if loop is not None:
            loop.stop()

    def read(self, timeout):
        time.sleep(timeout)  # keys come through the hook

    def event(self, vk, scan, flags, down):
        """One key from the hook; True swallows it (the keyboard is taken)."""
        if flags & (LLKHF_INJECTED | LLKHF_LOWER_IL_INJECTED) and not self.injected:
            return False
        if not self.lock.acquire(timeout=HOOK_WAIT):
            return False
        try:
            swallow = self.taken  # as it was before this key: the key that gives it back is still the Frame's
            code = key_code(vk, scan, flags & LLKHF_EXTENDED)
            if code is not None:
                repeat = down and code in self.down
                (self.down.add if down else self.down.discard)(code)
                if not repeat:
                    self.on_key(code, down)
            return swallow
        finally:
            self.lock.release()

    def _install(self):
        windows = api()

        def hook(code, wparam, lparam):
            if code == HC_ACTION:
                info = ctypes.cast(lparam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
                try:
                    if self.event(info.vkCode, info.scanCode, info.flags, wparam in (WM_KEYDOWN, WM_SYSKEYDOWN)):
                        return 1
                except Exception:  # noqa: BLE001 - a key is never lost to a fault here
                    pass
            return windows['user32'].CallNextHookEx(None, code, wparam, lparam)
        proc = windows['hook_proc'](hook)
        handle = windows['user32'].SetWindowsHookExW(WH_KEYBOARD_LL, proc, windows['kernel32'].GetModuleHandleW(None), 0)
        if not handle:
            return None

        def undo(proc=proc):  # the callback lives until its own hook is gone, whatever hook comes next
            windows['user32'].UnhookWindowsHookEx(handle)
        return undo


def is_text_field(role, state):
    """An editable text field: a text role, neither read-only nor unavailable."""
    return role == ROLE_SYSTEM_TEXT and state is not None and not state & (STATE_SYSTEM_READONLY | STATE_SYSTEM_UNAVAILABLE)


def accessible(hwnd, id_object, id_child):
    """(role, state) of a focused object, None for either it does not give."""
    windows = api()
    obj, child = ctypes.c_void_p(), VARIANT()
    if windows['oleacc'].AccessibleObjectFromEvent(hwnd, id_object, id_child, ctypes.byref(obj),
                                                   ctypes.byref(child)) < 0 or not obj:
        return None, None
    table = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
    get = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, VARIANT, ctypes.POINTER(VARIANT))
    found = []
    try:
        for slot in (GET_ROLE, GET_STATE):
            value = VARIANT()
            ok = get(table[slot])(obj, child, ctypes.byref(value)) >= 0 and value.vt == VT_I4
            found.append(value.value.lVal & 0xFFFFFFFF if ok else None)
            windows['oleaut32'].VariantClear(ctypes.byref(value))
    finally:
        windows['oleaut32'].VariantClear(ctypes.byref(child))
        ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(table[RELEASE])(obj)
    return tuple(found)


class TextFields:
    """text_fields.TextFields on Windows: the same calls and status."""

    def __init__(self, on_field, loop=MessageLoop, ask=accessible, skip_own=True):
        self.on_field, self.loop_type, self.ask, self.skip_own = on_field, loop, ask, skip_own
        self.lock = threading.Lock()
        self.loop = None
        self.reason = ''
        self.busy, self.pending = False, None

    def public(self):
        return {'watching': self.loop is not None, 'reason': self.reason}

    def chromium_apps(self, allowed):
        """Nothing to set up on Windows: Chromium-based apps switch their accessibility on when asked."""

    def want(self, on):
        with self.lock:
            if on and self.loop is None and not self.reason:
                loop = self.loop_type(self._install, 'FrameWork text fields')
                if loop.start():
                    self.loop = loop
                else:
                    loop.stop()
                    self.reason = 'Text fields are not watched: Windows refused the focus hook'
            elif not on:
                self.reason = ''  # tried again next time
                loop, self.loop = self.loop, None
                if loop is not None:
                    loop.stop()

    def close(self):
        self.want(False)

    def focused(self, hwnd, id_object, id_child):
        """A focus change. Asking an app may run this again meanwhile (COM waits pumping messages):
        that newer focus is looked at next, once."""
        self.pending = (hwnd, id_object, id_child)
        if self.busy:
            return
        self.busy = True
        try:
            while self.pending is not None:
                item, self.pending = self.pending, None
                try:
                    if is_text_field(*self.ask(*item)):
                        self.on_field()
                except OSError:
                    pass  # the object went away meanwhile
        finally:
            self.busy = False

    def _install(self):
        windows = api()
        hr = windows['ole32'].CoInitializeEx(None, COINIT_APARTMENTTHREADED)
        proc = windows['event_proc'](lambda _hook, _event, hwnd, id_object, id_child, _thread, _time:
                                     self.focused(hwnd, id_object, id_child))
        flags = WINEVENT_OUTOFCONTEXT | (WINEVENT_SKIPOWNPROCESS if self.skip_own else 0)
        handle = windows['user32'].SetWinEventHook(EVENT_OBJECT_FOCUS, EVENT_OBJECT_FOCUS, None, proc, 0, 0, flags)

        def undo(proc=proc):  # the callback lives until its own hook is gone
            if handle:
                windows['user32'].UnhookWinEvent(handle)
            if hr >= 0:
                windows['ole32'].CoUninitialize()
        if not handle:
            undo()
            return None
        return undo
