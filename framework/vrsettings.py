"""SteamVR settings and tracked devices through OpenVR, over one connection held per SteamVR session.

Used for the Frame's own SteamVR settings (eye tracking, foveated sharpening, Customization) and
tracked devices, and by pc/framework_pc.py for the PC's VR Link settings and tracked devices. Only
settings in an explicit allowlist are ever read or written, and the running vrserver applies and
saves them exactly as SteamVR's own settings pages do.

Never connect per request. Whenever an OpenVR client disconnects, the PC's VR Link driver tears
down its swap texture sets (`vrlink: [HMDVulkan] DestroyAllSwapTextureSets()` in vrserver.txt).
On 2026-11-13 that teardown faulted the GPU mid-game (Xid 69/32 in vrserver 1.5 ms after a
settings read disconnected) and SteamVR went down. So one helper child (`--session`) connects
once, answers every request over a pipe, and disconnects only when SteamVR quits, vrserver is
gone, or its parent exits. A helper that ends while the same SteamVR keeps running is not
replaced for RETRY_AFTER_FAULT, so a fault can never turn into a connect/disconnect loop.
read_saved() answers routine reads from SteamVR's own settings files with no connection at all.

Standalone: standard library only, no package imports, so it can run as `python3 -I file`.
A fault inside SteamVR's library ends the helper process, never the caller.
"""
import ctypes
import glob
import json
import os
import platform
import queue
import struct
import subprocess
import sys
import threading
import time
try:
    from . import storage
except ImportError:  # installed on its own beside the PC app (pc/app-files.txt)
    import storage

WINDOWS = os.name == 'nt'
if WINDOWS:  # the PC companion's copy, beside winproc.py (pc/winproc.py in the source tree)
    _here = os.path.dirname(os.path.abspath(__file__))
    sys.path[:0] = [_here, os.path.join(os.path.dirname(_here), 'pc')]
    import winproc

VR_BACKGROUND = 3          # EVRApplicationType: never starts SteamVR; fails when it is not running
SETTINGS_TABLE = b'FnTable:IVRSettings_003'
# IVRSettings_003 function table: SetBool, SetInt32, SetFloat, SetString at 1-4; GetBool, GetInt32,
# GetFloat, GetString at 5-8.
SETTERS = {'bool': (1, ctypes.c_bool), 'int': (2, ctypes.c_int32), 'float': (3, ctypes.c_float),
           'string': (4, ctypes.c_char_p)}
GETTERS = {'bool': (5, ctypes.c_bool), 'int': (6, ctypes.c_int32), 'float': (7, ctypes.c_float)}
GET_STRING, STRING_BYTES = 8, 4096
NOT_SET = 5                # EVRSettingsError_UnsetSettingHasNoDefault
SYSTEM_TABLE = b'FnTable:IVRSystem_022'
# IVRSystem_022 function table entries (openvr_capi.h, VR_IVRSystem_FnTable order).
ROLE_FN, CLASS_FN, CONNECTED_FN, BOOL_FN, FLOAT_FN, STRING_FN = 18, 19, 20, 21, 22, 27
POLL_EVENT_FN, ACK_QUIT_FN = 29, 43
EVENT_SIZE = 64 if WINDOWS else 60   # sizeof(VREvent_t) for IVRSystem_022 (pack 4 on Linux, 8 on Windows)
QUIT_EVENT, DRIVER_QUIT_EVENT = 700, 704   # VREvent_Quit, VREvent_DriverRequestedQuit
MAX_TRACKED = 64
# ETrackedDeviceClass -> kind; display redirects (5) are not devices a person handles.
DEVICE_CLASSES = {1: 'headset', 2: 'controller', 3: 'tracker', 4: 'base_station'}
# ETrackedDeviceProperty
PROP_MODEL, PROP_SERIAL, PROP_MAKER, PROP_CONTROLLER_TYPE = 1001, 1002, 1005, 7000
PROP_CHARGING, PROP_BATTERY, PROP_HAS_BATTERY = 1011, 1012, 1026

START_TIMEOUT = 15.0       # seconds for the helper to connect
REQUEST_TIMEOUT = 10.0     # seconds for one answer; a helper that hangs longer is stopped
RETRY_SOON = 5.0           # SteamVR was not running: trying again costs nothing
RETRY_AFTER_FAULT = 120.0  # the helper ended while the same SteamVR kept running
WATCH_INTERVAL = 0.5       # helper: how often it drains events and checks on vrserver


def runtimes():
    """SteamVR's folders, from its own record (it may be in any Steam library)."""
    base = os.environ.get('LOCALAPPDATA', '') if WINDOWS else os.path.join(os.path.expanduser('~'), '.config')
    try:
        with open(os.path.join(base, 'openvr', 'openvrpaths.vrpath'), encoding='utf-8') as handle:
            value = json.load(handle).get('runtime')
    except (OSError, ValueError, AttributeError):
        return []
    return [path for path in value if isinstance(path, str)] if isinstance(value, list) else []


def library():
    if WINDOWS:
        return next((path for path in (os.path.join(root, 'bin', 'win64', 'openvr_api.dll') for root in runtimes())
                     if os.path.isfile(path)), None)
    arch = 'linuxarm64' if platform.machine() in ('aarch64', 'arm64') else 'linux64'
    home = os.path.expanduser('~')
    candidates = ['/opt/steamvr/bin/%s/libopenvr_api.so' % arch,
                  *(os.path.join(root, 'bin', arch, 'libopenvr_api.so') for root in runtimes()),
                  home + '/.local/share/Steam/steamapps/common/SteamVR/bin/%s/libopenvr_api.so' % arch,
                  *glob.glob(home + '/.local/share/Steam/ubuntu12_64/libopenvr_api.so')]
    return next((path for path in candidates if os.path.isfile(path)), None)


def vrserver_pid(proc='/proc'):
    """The running vrserver's pid, or None (also None when it cannot be identified)."""
    if WINDOWS:
        return next((pid for pid, name in winproc.processes() if name.lower() == 'vrserver.exe'), None)
    try:
        names = os.listdir(proc)
    except OSError:
        return None
    for name in names:
        if name.isdigit():
            try:
                if os.path.basename(os.readlink('%s/%s/exe' % (proc, name))) == 'vrserver':
                    return int(name)
            except OSError:
                continue
    return None


def alive(pid):
    return winproc.alive(pid) if WINDOWS else os.path.exists('/proc/%d' % pid)


def chunks(fd):
    """A queue of what is read from `fd`, ended by b'' (a thread: Windows cannot wait on a pipe)."""
    arrived = queue.SimpleQueue()
    fd = os.dup(fd)  # its own, so closing the caller's never leaves it reading a reused number

    def read():
        data = b'-'
        try:
            while data:
                try:
                    data = os.read(fd, 65536)
                except OSError:
                    data = b''
                arrived.put(data)
        finally:
            os.close(fd)
    threading.Thread(target=read, daemon=True).start()
    return arrived


# ---- the helper process: the only code that connects to SteamVR ---------------------------

def _init(path=None):
    path = path or library()
    if not path:
        raise RuntimeError('SteamVR is not installed')
    lib = ctypes.CDLL(path)
    err = ctypes.c_int(0)
    lib.VR_InitInternal2.restype = ctypes.c_uint32
    lib.VR_InitInternal2.argtypes = [ctypes.POINTER(ctypes.c_int), ctypes.c_int, ctypes.c_char_p]
    lib.VR_InitInternal2(ctypes.byref(err), VR_BACKGROUND, None)
    if err.value:
        raise RuntimeError('SteamVR is not running')
    lib.VR_GetGenericInterface.restype = ctypes.c_void_p
    lib.VR_GetGenericInterface.argtypes = [ctypes.c_char_p, ctypes.POINTER(ctypes.c_int)]
    return lib


def _table(lib, name):
    err = ctypes.c_int(0)
    table = lib.VR_GetGenericInterface(name, ctypes.byref(err))
    if not table or err.value:
        raise RuntimeError('SteamVR interface is unavailable')
    return ctypes.cast(table, ctypes.POINTER(ctypes.c_void_p))


def settings_ops(fns, ops):
    """[[section, key, type, value|None], ...] -> [{'value': v} | {'error': msg}] on IVRSettings."""
    errp = ctypes.POINTER(ctypes.c_int)
    results = []
    for section, key, kind, value in ops:
        status = ctypes.c_int(0)
        sec, name = section.encode(), key.encode()
        if value is not None:
            index, ctype = SETTERS[kind]
            ctypes.CFUNCTYPE(None, ctypes.c_char_p, ctypes.c_char_p, ctype, errp)(fns[index])(
                sec, name, value.encode() if kind == 'string' else value, ctypes.byref(status))
            if status.value:
                results.append({'error': 'SteamVR refused the setting (%d)' % status.value})
                continue
        if kind == 'string':
            text = ctypes.create_string_buffer(STRING_BYTES)
            ctypes.CFUNCTYPE(None, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint32, errp)(
                fns[GET_STRING])(sec, name, text, STRING_BYTES, ctypes.byref(status))
            got = text.value.decode('utf-8', 'replace')
        else:
            index, ctype = GETTERS[kind]
            got = ctypes.CFUNCTYPE(ctype, ctypes.c_char_p, ctypes.c_char_p, errp)(fns[index])(
                sec, name, ctypes.byref(status))
        if status.value == NOT_SET:
            results.append({'value': None})
        elif status.value:
            results.append({'error': 'SteamVR could not read the setting (%d)' % status.value})
        else:
            results.append({'value': round(got, 3) if kind == 'float' else got})
    return results


def tracked_devices(fns):
    """SteamVR's tracked devices on IVRSystem: headset, controllers, trackers and base stations."""
    errp = ctypes.POINTER(ctypes.c_int)
    u32 = ctypes.c_uint32
    role = ctypes.CFUNCTYPE(ctypes.c_int, u32)(fns[ROLE_FN])
    klass = ctypes.CFUNCTYPE(ctypes.c_int, u32)(fns[CLASS_FN])
    connected = ctypes.CFUNCTYPE(ctypes.c_bool, u32)(fns[CONNECTED_FN])
    get_bool = ctypes.CFUNCTYPE(ctypes.c_bool, u32, ctypes.c_int, errp)(fns[BOOL_FN])
    get_float = ctypes.CFUNCTYPE(ctypes.c_float, u32, ctypes.c_int, errp)(fns[FLOAT_FN])
    get_string = ctypes.CFUNCTYPE(u32, u32, ctypes.c_int, ctypes.c_char_p, u32, errp)(fns[STRING_FN])

    def text(index, prop):
        buf, status = ctypes.create_string_buffer(128), ctypes.c_int(0)
        get_string(index, prop, buf, 128, ctypes.byref(status))
        return '' if status.value else buf.value.decode('utf-8', 'replace')

    def flag(index, prop):
        status = ctypes.c_int(0)
        value = get_bool(index, prop, ctypes.byref(status))
        return None if status.value else bool(value)

    # The table layout is fixed per interface version; the headset is always device 0,
    # so anything else means this is not the layout we expect and nothing is trusted.
    if klass(0) != 1 or not text(0, PROP_MODEL):
        raise RuntimeError('SteamVR device list is unavailable')
    devices = []
    for index in range(MAX_TRACKED):
        kind = DEVICE_CLASSES.get(klass(index))
        if not kind:
            continue
        battery = None
        if flag(index, PROP_HAS_BATTERY):
            status = ctypes.c_int(0)
            level = get_float(index, PROP_BATTERY, ctypes.byref(status))
            battery = None if status.value else round(level * 100)
        devices.append({'index': index, 'class': kind, 'connected': bool(connected(index)),
                        'role': role(index), 'model': text(index, PROP_MODEL),
                        'serial': text(index, PROP_SERIAL), 'maker': text(index, PROP_MAKER),
                        'type': text(index, PROP_CONTROLLER_TYPE),
                        'battery': battery, 'charging': flag(index, PROP_CHARGING) is True})
    return devices


def answer(settings, system, line):
    """One request line -> its JSON-able reply."""
    try:
        request = json.loads(line)
        if request.get('op') == 'settings':
            return settings_ops(settings, request['ops'])
        if request.get('op') == 'devices':
            return tracked_devices(system)
        return {'error': 'Unknown request'}
    except (RuntimeError, ValueError, KeyError, TypeError, IndexError, AttributeError) as exc:
        return {'error': str(exc)[:120]}


def session_main(path=None, stdin=0):
    """Helper process: connect once, then answer request lines until SteamVR or the parent goes.

    Exit 0: SteamVR said quit, vrserver is gone, the parent is gone, or SteamVR was not running.
    Exit 3: connected but SteamVR's interfaces were unusable."""
    proto = os.fdopen(os.dup(1), 'w', buffering=1)
    os.dup2(2, 1)  # anything SteamVR's library prints can never corrupt the replies

    def send(obj):
        proto.write(json.dumps(obj) + '\n')
        proto.flush()

    try:
        lib = _init(path)
    except (RuntimeError, OSError) as exc:
        send({'error': str(exc)})
        return 0
    try:
        try:
            settings, system = _table(lib, SETTINGS_TABLE), _table(lib, SYSTEM_TABLE)
        except RuntimeError as exc:
            send({'error': str(exc), 'connected': True})
            return 3
        poll = ctypes.CFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_uint32)(system[POLL_EVENT_FN])
        acknowledge_quit = ctypes.CFUNCTYPE(None)(system[ACK_QUIT_FN])
        event = ctypes.create_string_buffer(256)
        server = vrserver_pid()
        send({'ready': True})
        pending, requests = b'', chunks(stdin)
        while True:
            while poll(event, EVENT_SIZE):
                kind = struct.unpack_from('=I', event.raw)[0]
                if kind == QUIT_EVENT:
                    acknowledge_quit()
                    return 0
                if kind == DRIVER_QUIT_EVENT:
                    return 0
            if server and not alive(server):
                return 0
            try:
                chunk = requests.get(timeout=WATCH_INTERVAL)
            except queue.Empty:
                continue
            if not chunk:
                return 0  # the parent is gone
            pending += chunk
            while b'\n' in pending:
                line, pending = pending.split(b'\n', 1)
                send(answer(settings, system, line))
    finally:
        lib.VR_ShutdownInternal()


# ---- the caller's side ---------------------------------------------------------------------

class Session:
    """The single OpenVR connection: a helper child that stays connected while SteamVR runs."""

    def __init__(self, script=None, spawn=None, server=vrserver_pid, clock=time.monotonic,
                 timeout=REQUEST_TIMEOUT, start_timeout=START_TIMEOUT):
        self.script = script or os.path.abspath(__file__)
        self.spawn = spawn or self._spawn
        self.server, self.clock = server, clock
        self.timeout, self.start_timeout = timeout, start_timeout
        self.lock = threading.Lock()
        self.proc, self.buffer, self.server_pid, self.output = None, b'', None, None
        self.retry_at, self.reason = None, 'SteamVR is not running'

    def _spawn(self):
        return subprocess.Popen([sys.executable, '-I', self.script, '--session'], stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                **({'creationflags': 0x08000000} if WINDOWS else {}))  # no console window

    def request(self, message):
        """The helper's reply to one request; RuntimeError when SteamVR cannot answer."""
        with self.lock:
            proc = self._connected()
            try:
                os.write(proc.stdin.fileno(), (json.dumps(message) + '\n').encode())
                reply = self._read(proc, self.timeout)
            except (OSError, ValueError, TimeoutError):
                self._stop(proc)
                self._back_off(False)
                raise RuntimeError('SteamVR did not answer') from None
        if isinstance(reply, dict) and 'error' in reply:
            raise RuntimeError(str(reply['error'])[:120])
        return reply

    def _connected(self):
        proc = self.proc
        if proc is not None and proc.poll() is None:
            return proc
        if proc is not None:  # it ended by itself: SteamVR quit, or something went wrong
            self._stop(proc)
            self._back_off(proc.returncode == 0)
        if self.retry_at is not None and self.clock() < self.retry_at:
            raise RuntimeError(self.reason)
        self.retry_at = None
        proc, self.buffer = self.spawn(), b''
        self.output = chunks(proc.stdout.fileno())
        try:
            hello = self._read(proc, self.start_timeout)
        except (OSError, ValueError, TimeoutError):
            hello = None
        if isinstance(hello, dict) and hello.get('ready') is True:
            self.proc, self.server_pid = proc, self.server()
            return proc
        self._stop(proc)
        if isinstance(hello, dict) and 'error' in hello and not hello.get('connected'):
            self.retry_at, self.reason = self.clock() + RETRY_SOON, str(hello['error'])[:120]
        else:  # it connected and failed, or never answered
            self.retry_at, self.reason = self.clock() + RETRY_AFTER_FAULT, 'SteamVR did not answer'
        raise RuntimeError(self.reason)

    def _back_off(self, clean):
        """After a connected helper ended: reconnect freely in a new SteamVR session, slowly in the same one."""
        known, pid = self.server_pid is not None, self.server_pid
        if (known and alive(pid)) or (not known and not clean):
            self.retry_at, self.reason = self.clock() + RETRY_AFTER_FAULT, 'SteamVR did not answer'
        elif not known:  # left cleanly, but whether SteamVR is still the same one is unknown
            self.retry_at, self.reason = self.clock() + RETRY_SOON, 'SteamVR is not running'
        else:  # that vrserver is gone: a new SteamVR session may already be up
            self.retry_at = None
        self.server_pid = None

    def _read(self, proc, timeout):
        deadline = time.monotonic() + timeout
        while b'\n' not in self.buffer:
            left = deadline - time.monotonic()
            if left <= 0:
                raise TimeoutError
            try:
                chunk = self.output.get(timeout=left)
            except queue.Empty:
                continue
            if not chunk:
                raise OSError('the SteamVR helper ended')
            self.buffer += chunk
        line, self.buffer = self.buffer.split(b'\n', 1)
        return json.loads(line)

    def _stop(self, proc):
        if proc.poll() is None:
            proc.kill()
        try:
            proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            pass
        for pipe in (proc.stdin, proc.stdout):
            try:
                pipe.close()
            except (OSError, AttributeError):
                pass
        if proc is self.proc:
            self.proc = None


SESSION = Session()


def call(ops, session=None):
    """[[section, key, type, value|None], ...] -> [{'value': v} | {'error': msg}] over the held connection."""
    reply = (session or SESSION).request({'op': 'settings', 'ops': ops})
    if not isinstance(reply, list) or len(reply) != len(ops):
        raise RuntimeError('SteamVR did not answer')
    return reply


def tracked(session=None):
    """SteamVR's tracked devices over the held connection; RuntimeError when SteamVR cannot answer."""
    reply = (session or SESSION).request({'op': 'devices'})
    if not isinstance(reply, list):
        raise RuntimeError('SteamVR did not answer')
    return reply


# ---- reading SteamVR's settings files (no connection) --------------------------------------

def _settings_file(path, required=False):
    """A .vrsettings file as a dict; {} when missing. The user's file is retried once and must parse."""
    for attempt in range(2 if required else 1):
        try:
            with open(path, encoding='utf-8') as handle:
                data = json.load(handle)
            return data if isinstance(data, dict) else {}
        except FileNotFoundError:
            return {}
        except (OSError, ValueError):
            if attempt == 0 and required:
                time.sleep(0.05)  # vrserver may be rewriting it right now
    if required:
        raise RuntimeError('SteamVR settings are unreadable')
    return {}


def _coerce(kind, value):
    if kind == 'bool':
        return value if isinstance(value, bool) else None
    if kind == 'string':
        return value if isinstance(value, str) else None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return int(value) if kind == 'int' else round(float(value), 3)


def read_saved(ops, user_file, runtime):
    """[[section, key, type, ...], ...] -> [value | None] from SteamVR's own files, without connecting.

    Same order SteamVR answers a read in: the user's saved value (config/steamvr.vrsettings), then
    the owning driver's default.vrsettings for driver_<name> sections, then SteamVR's own defaults.
    None when no file has it. RuntimeError when the user's file exists but cannot be read."""
    user = _settings_file(user_file, required=True)
    common = _settings_file(os.path.join(runtime, 'resources', 'settings', 'default.vrsettings'))
    drivers = {}
    out = []
    for op in ops:
        section, key, kind = op[:3]
        layers = [user]
        if section.startswith('driver_'):
            if section not in drivers:
                drivers[section] = _settings_file(os.path.join(
                    runtime, 'drivers', section[len('driver_'):], 'resources', 'settings', 'default.vrsettings'))
            layers.append(drivers[section])
        layers.append(common)
        value = None
        for layer in layers:
            values = layer.get(section)
            if isinstance(values, dict) and key in values:
                value = _coerce(kind, values[key])
                if value is not None:
                    break
        out.append(value)
    return out


def clean_tracked(raw, source):
    """Tracked devices from SteamVR (on the Frame or the PC), checked and labelled."""
    out = []
    for item in raw if isinstance(raw, list) else []:
        if not isinstance(item, dict) or item.get('class') not in DEVICE_CLASSES.values():
            continue
        string = lambda key: ' '.join(str(item.get(key) or '').split())[:64]
        battery = item.get('battery')
        battery = battery if isinstance(battery, int) and not isinstance(battery, bool) and 0 <= battery <= 100 else None
        role = item.get('role')
        out.append({'class': item['class'], 'connected': item.get('connected') is True,
                    'side': {1: 'left', 2: 'right'}.get(role) if isinstance(role, int) else None,
                    'model': string('model'), 'serial': string('serial'), 'maker': string('maker'),
                    'type': string('type'), 'battery': battery, 'charging': item.get('charging') is True,
                    'source': source})
    return out[:MAX_TRACKED]


# The Frame's own SteamVR settings: eye tracking happens on the headset, and foveated
# sharpening and its debug highlight run in the Frame's compositor.
# name: (section, key, kind, default, low, high)
FRAME_SETTINGS = {
    'foveated_sharpening': ('steamvr', 'sharpening', 'bool', True, None, None),
    'highlight_foveated': ('steamvr', 'highlightFoveatedArea', 'int', 0, 0, 2),
    'eye_tracking': ('steamvr', 'allowEyeTracking', 'bool', True, None, None),
    'dominant_eye': ('steamvr', 'dominantEye', 'int', 1, 0, 1),
    'dominant_eye_only': ('steamvr', 'eyeTrackingDominantEyeOnly', 'bool', False, None, None),
}
# Customization: Room View (passthrough) tint and the Chaperone boundary, as SteamVR's own
# settings pages write them. SteamVR picks the tint itself while the content-aware switch is on.
APPEARANCE_SETTINGS = {
    'passthrough_auto_tint': ('steamvr', 'contentAwareRoomviewMonochromeTint', 'bool', True, None, None),
    'passthrough_hue': ('camera', 'monochromeTintHue', 'float', 0.67, 0.0, 1.0),
    'passthrough_style': ('camera', 'roomViewStyle', 'int', 4, 0, 4),
    # SteamVR's "Show Camera at Room Edge": the camera drawn at the play area's edge, over anything
    # beyond it. In passthrough the room is already in view, and this hid monitors placed past it.
    'passthrough_room_edge': ('camera', 'enableCameraForCollisionBounds', 'bool', True, None, None),
    'chaperone_style': ('collisionBounds', 'CollisionBoundsStyle', 'int', 0, 0, 4),
    'chaperone_red': ('collisionBounds', 'CollisionBoundsColorGammaR', 'int', 0, 0, 255),
    'chaperone_green': ('collisionBounds', 'CollisionBoundsColorGammaG', 'int', 255, 0, 255),
    'chaperone_blue': ('collisionBounds', 'CollisionBoundsColorGammaB', 'int', 255, 0, 255),
    'chaperone_opacity': ('collisionBounds', 'CollisionBoundsColorGammaA', 'int', 153, 30, 255),
    'chaperone_floor': ('collisionBounds', 'CollisionBoundsGroundPerimeterOn', 'bool', False, None, None),
    'chaperone_distance': ('collisionBounds', 'CollisionBoundsFadeDistance', 'float', 0.7, 0.2, 2.0),
    'chaperone_height': ('collisionBounds', 'CollisionBoundsWallHeight', 'float', 2.4, 1.0, 4.0),
}
# Settings the PC companion owns (VR Link on the PC); the Frame only forwards these names.
PC_SETTING_NAMES = ('multilink', 'foveated_angle', 'encode_sharpening', 'encode_sharpening_strength',
                    'share_eye_tracking', 'osc', 'osc_face', 'floor_reflections')
# Settings that only act on a PC stream: shown as configured at all times, changeable only while
# streaming. The Frame's own eye-tracking settings (eye_tracking, dominant_eye...) are not here.
STREAMING_SETTINGS = frozenset(('multilink', 'foveated_angle', 'foveated_sharpening', 'encode_sharpening',
                                'encode_sharpening_strength', 'highlight_foveated', 'share_eye_tracking',
                                'osc', 'osc_face', 'floor_reflections'))


class Refused(RuntimeError):
    """SteamVR answered, and would not take the setting."""


class Catalog:
    """An allowlist {name: (section, key, kind, default, low, high)} of settings one side owns; kind is
    bool, int, float (low..high) or string (at most `high` characters).

    `saved`, when given, reads values without connecting (read_saved); writes always go to SteamVR."""

    def __init__(self, entries, call=call, saved=None):
        self.entries = entries
        self.call = call
        self.saved = saved

    def validate(self, name, value):
        if name not in self.entries:
            raise ValueError('Unknown setting')
        _, _, kind, _, low, high = self.entries[name]
        if kind == 'bool':
            if not isinstance(value, bool):
                raise ValueError('Setting must be on or off')
            return value
        if kind == 'string':  # `high`: its longest
            if not isinstance(value, str) or len(value) > high or not value.isprintable():
                raise ValueError('Setting must be a short line of text')
            return value
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError('Setting must be a number')
        if kind == 'int' and value != int(value):
            raise ValueError('Setting must be a whole number')
        if not low <= value <= high:
            raise ValueError('Setting is out of range')
        return int(value) if kind == 'int' else round(float(value), 3)

    def read(self):
        """{name: value}; raises RuntimeError when SteamVR is not running."""
        names = list(self.entries)
        if self.saved is not None:
            got = self.saved([list(self.entries[n][:3]) for n in names])
        else:
            replies = self.call([[*self.entries[n][:3], None] for n in names])
            got = [reply.get('value') if isinstance(reply, dict) else None for reply in replies]
        return {name: self.entries[name][3] if value is None else value for name, value in zip(names, got)}

    def write(self, name, value):
        value = self.validate(name, value)
        reply = self.call([[*self.entries[name][:3], value]])[0]
        if 'error' in reply:
            raise Refused(reply['error'])
        return reply.get('value')


class Held:
    """A catalog's settings chosen while SteamVR was not there to take them, kept in `path` until it is.

    SteamVR's files are never written: a held setting goes through the catalog like any other. `up`
    says whether SteamVR is running, so nothing here starts a helper for a SteamVR that is not there."""

    def __init__(self, catalog, path, up=vrserver_pid, settle=20.0, clock=time.monotonic):
        self.catalog, self.path, self.up, self.settle, self.clock = catalog, str(path), up, settle, clock
        self.lock = threading.Lock()  # one write at a time, so an older value never follows a newer one
        self.up_since = None
        self.values = {}              # replaced whole, so it is read without the lock
        saved = {}
        try:
            with open(self.path, encoding='utf-8') as handle:
                saved = json.load(handle)
        except (OSError, ValueError):
            pass
        for name, value in saved.items() if isinstance(saved, dict) else ():
            try:
                self.values[name] = catalog.validate(name, value)
            except ValueError:
                pass

    def _keep(self, values):
        self.values = values
        try:
            storage.write_json(self.path, values)
        except OSError:
            pass  # still held until this process ends

    def forget(self, name):
        """`name` was just set directly: an earlier value waiting for it is out of date."""
        with self.lock:
            self._without(name)

    def _without(self, name):
        if name in self.values:
            self._keep({key: value for key, value in self.values.items() if key != name})

    def write(self, name, value):
        """(value, held): written now, or kept for when SteamVR is there. Raises Refused when it
        would not take it, ValueError for a value outside the allowlist."""
        value = self.catalog.validate(name, value)
        with self.lock:
            if self.up():
                try:
                    written = self.catalog.write(name, value)
                    self._without(name)
                    return written, False
                except Refused:
                    raise
                except RuntimeError:
                    pass  # it did not answer: kept, like one set while it is closed
            self._keep({**self.values, name: value})
            return value, True

    def apply(self):
        """Writes what is held once SteamVR has been up for `settle` seconds: {name: value} written."""
        if not self.values:
            self.up_since = None
            return {}
        if not self.up():
            self.up_since = None
            return {}
        if self.up_since is None:
            self.up_since = self.clock()
        if self.clock() - self.up_since < self.settle:
            return {}
        done = {}
        for name in list(self.values):
            with self.lock:
                if name not in self.values:
                    continue
                try:
                    done[name] = self.catalog.write(name, self.values[name])
                except Refused:
                    pass
                except RuntimeError:
                    break
                self._without(name)
        return done


if __name__ == '__main__':
    if sys.argv[1:] == ['--session']:
        sys.exit(session_main())
