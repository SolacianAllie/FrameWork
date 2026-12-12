"""Mirror Audio on a Windows PC: SteamVR's own playback mirror (audio/enablePlaybackMirror), which plays
the headset's sound on a device of the PC's as well, with the device (the Mirror Device) chosen here
as SteamVR's Audio settings choose it: its endpoint id in audio/playbackMirrorDevice and its name in
audio/playbackMirrorDeviceName ('' is SteamVR's Default, shown here as Automatic). The companion
writes them through its VR settings (held until SteamVR runs, like its other settings).

The devices to choose from are the PC's active playback endpoints as Windows lists them
(IMMDeviceEnumerator), the same ids SteamVR keeps. A chosen device that is not connected is said so
and kept, as on Linux (audio_mirror.py). The list is read on the companion's loop (`sync`), not for
each request.

Standard library only (ctypes over COM); `outputs` runs on Windows only."""
import ctypes
import threading
import time
import uuid

DEVICES_EVERY = 10.0   # seconds between reads of the device list
MAX_DEVICES = 32
MAX_TEXT = 255
# COM: the enumerator, Windows' friendly device name (PKEY_Device_FriendlyName), the flags used.
CLSID_ENUMERATOR = '{BCDE0395-E52F-467C-8E3D-C4579291692E}'
IID_ENUMERATOR = '{A95664D2-9614-4F35-A746-DE8DB63617E6}'
FRIENDLY_NAME = ('{A45C254E-DF1C-4EFD-8020-67D146A850E0}', 14)
RENDER, ACTIVE, STGM_READ, CLSCTX_ALL, COINIT_MULTITHREADED, VT_LPWSTR = 0, 1, 0, 23, 0, 31
RPC_E_CHANGED_MODE = -2147417850   # COM already set up differently on this thread: used as it is
# Function table slots (IUnknown's Release is 2).
RELEASE = 2
ENUM_ENDPOINTS = 3                 # IMMDeviceEnumerator
COUNT, ITEM = 3, 4                 # IMMDeviceCollection
OPEN_PROPERTIES, GET_ID = 4, 5     # IMMDevice
GET_VALUE = 5                      # IPropertyStore


class GUID(ctypes.Structure):
    _fields_ = [('bytes', ctypes.c_ubyte * 16)]


def guid(text):
    value = GUID()
    ctypes.memmove(value.bytes, uuid.UUID(text).bytes_le, 16)
    return value


class PROPERTYKEY(ctypes.Structure):
    _fields_ = [('fmtid', GUID), ('pid', ctypes.c_ulong)]


class PROPVARIANT(ctypes.Structure):
    _fields_ = [('vt', ctypes.c_ushort), ('reserved', ctypes.c_ushort * 3),
                ('value', ctypes.c_void_p), ('more', ctypes.c_void_p)]


def _check(hr, what):
    if hr < 0:
        raise OSError(f'{what} failed (0x{hr & 0xFFFFFFFF:08X})')


def _method(obj, slot, *argtypes):
    table = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
    return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *argtypes)(table[slot])


def _ole32():
    ole32 = ctypes.WinDLL('ole32')
    ole32.CoInitializeEx.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
    ole32.CoInitializeEx.restype = ctypes.c_long
    ole32.CoCreateInstance.argtypes = [ctypes.POINTER(GUID), ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(GUID),
                                       ctypes.POINTER(ctypes.c_void_p)]
    ole32.CoCreateInstance.restype = ctypes.c_long
    ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]
    ole32.CoTaskMemFree.restype = None
    ole32.PropVariantClear.argtypes = [ctypes.POINTER(PROPVARIANT)]
    ole32.PropVariantClear.restype = ctypes.c_long
    ole32.CoUninitialize.restype = None
    return ole32


def clean_label(text):
    return ''.join(ch for ch in str(text) if ch.isprintable())[:120].strip()


def outputs():
    """[{'name': endpoint id, 'label': its name}] for the active playback devices, by name.
    Raises OSError when Windows does not answer."""
    ole32 = _ole32()
    hr = ole32.CoInitializeEx(None, COINIT_MULTITHREADED)
    if hr < 0 and hr != RPC_E_CHANGED_MODE:
        _check(hr, 'CoInitializeEx')
    held = []

    def new():
        held.append(ctypes.c_void_p())
        return held[-1]
    try:
        enumerator = new()
        _check(ole32.CoCreateInstance(ctypes.byref(guid(CLSID_ENUMERATOR)), None, CLSCTX_ALL,
                                      ctypes.byref(guid(IID_ENUMERATOR)), ctypes.byref(enumerator)), 'The device list')
        collection = new()
        _check(_method(enumerator, ENUM_ENDPOINTS, ctypes.c_int, ctypes.c_ulong, ctypes.POINTER(ctypes.c_void_p))(
            enumerator, RENDER, ACTIVE, ctypes.byref(collection)), 'EnumAudioEndpoints')
        count = ctypes.c_uint()
        _check(_method(collection, COUNT, ctypes.POINTER(ctypes.c_uint))(collection, ctypes.byref(count)), 'GetCount')
        key = PROPERTYKEY(guid(FRIENDLY_NAME[0]), FRIENDLY_NAME[1])
        found = []
        for index in range(min(count.value, MAX_DEVICES)):
            device = new()
            if _method(collection, ITEM, ctypes.c_uint, ctypes.POINTER(ctypes.c_void_p))(
                    collection, index, ctypes.byref(device)) < 0:
                continue
            ident = ctypes.c_void_p()
            if _method(device, GET_ID, ctypes.POINTER(ctypes.c_void_p))(device, ctypes.byref(ident)) < 0 or not ident:
                continue
            try:
                name = ctypes.wstring_at(ident.value)
            finally:
                ole32.CoTaskMemFree(ident)
            label = ''
            store = new()
            if _method(device, OPEN_PROPERTIES, ctypes.c_ulong, ctypes.POINTER(ctypes.c_void_p))(
                    device, STGM_READ, ctypes.byref(store)) >= 0:
                value = PROPVARIANT()
                if _method(store, GET_VALUE, ctypes.POINTER(PROPERTYKEY), ctypes.POINTER(PROPVARIANT))(
                        store, ctypes.byref(key), ctypes.byref(value)) >= 0:
                    if value.vt == VT_LPWSTR and value.value:
                        label = clean_label(ctypes.wstring_at(value.value))
                    ole32.PropVariantClear(ctypes.byref(value))
            if name.isprintable() and len(name) <= MAX_TEXT:
                found.append({'name': name, 'label': label or name})
        return sorted(found, key=lambda device: device['label'].casefold())
    finally:
        for obj in reversed(held):
            if obj.value:
                _method(obj, RELEASE)(obj)
        if hr >= 0:
            ole32.CoUninitialize()


class SteamVRMirror:
    """The companion's Mirror Audio on Windows; the same calls and status as audio_mirror.AudioMirror.

    `values()` gives the companion's VR settings ({'audio_mirror', 'audio_mirror_device',
    'audio_mirror_device_name'}), `write(name, value)` sets one, `up()` says whether SteamVR runs."""

    def __init__(self, values, write, up, outputs=outputs, clock=time.monotonic):
        self.values, self.write, self.up, self.outputs, self.clock = values, write, up, outputs, clock
        self.lock = threading.Lock()
        self.devices, self.read_at = None, float('-inf')

    def sync(self, now=None):
        """Reads the device list again when it is DEVICES_EVERY old (the companion's loop)."""
        now = self.clock() if now is None else now
        if now - self.read_at >= DEVICES_EVERY:
            self._read(now)

    def _read(self, now):
        try:
            devices = self.outputs()
        except OSError:
            devices = self.devices or []  # the last list read, if any
        with self.lock:
            self.devices, self.read_at = devices, now

    def _listed(self):
        if self.devices is None:
            self._read(self.clock())
        with self.lock:
            return list(self.devices)

    def public(self):
        values = self.values()
        on = values.get('audio_mirror') is True
        device = values.get('audio_mirror_device') or ''
        devices = self._listed()
        labels = {item['name']: item['label'] for item in devices}
        label = labels.get(device) or values.get('audio_mirror_device_name') or device
        connected = not device or device in labels
        if not connected:
            devices.append({'name': device, 'label': f'{label} (not connected)'})
        active = on and connected and self.up()
        if active:
            reason = ''
        elif not connected:
            reason = f'{label} is not connected'
        else:
            reason = 'Plays while the Frame streams from this PC'
        return {'on': on, 'active': active, 'speakers': label or None, 'device': device, 'devices': devices,
                'reason': reason}

    def set(self, on):
        if type(on) is not bool:
            raise ValueError('Mirror Audio must be on or off')
        self.write('audio_mirror', on)
        return self.public()

    def set_device(self, name):
        """The Mirror Device by its endpoint id, or '' for Automatic (SteamVR's Default)."""
        if not isinstance(name, str) or len(name) > MAX_TEXT or not name.isprintable():
            raise ValueError('Invalid mirror device')
        self._read(self.clock())
        labels = {item['name']: item['label'] for item in self._listed()}
        if name and name not in labels:
            if name == self.values().get('audio_mirror_device'):
                return self.public()  # already the choice, and still not connected
            raise ValueError('That device is not connected')
        self.write('audio_mirror_device', name)
        self.write('audio_mirror_device_name', labels.get(name, '') if name else '')
        return self.public()
