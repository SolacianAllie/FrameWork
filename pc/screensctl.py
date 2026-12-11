#!/usr/bin/env python3
"""Configure Screens and query its local socket. Never loads OpenVR or launches a helper."""

import argparse
import copy
import json
import math
import os
from pathlib import Path
import socket
import stat
import sys
import threading

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hostos  # noqa: E402

hostos.use_shared_modules(Path(__file__).resolve().parent)
import storage  # noqa: E402

APP_KEY = 'com.framework.screens'
STARTUP_LOCK = threading.RLock()
DEFAULTS = {
    'schema_version': 1,
    'enabled': False,
    'visible': True,
    'pinned': True,
    'arrange': False,
    'width': 2.0,
    'x': 0.0,
    'y': 1.4,
    'z': -1.5,
    'yaw': 0.0,
    'pitch': 0.0,
    'roll': 0.0,
    'opacity': 1.0,
    'curvature': 0.0,
    'fps': 30,
    'screens': [],
    'selection_revision': 0,
    'virtual_count': 0,
    'primary_screen': '',
    'secondary_fps': 30,
    'pixel_budget_mpps': 1600,
}
LIMITS = {
    'width': (0.15, 8),
    'x': (-10, 10),
    'y': (0, 5),
    'z': (-10, 10),
    'yaw': (-180, 180),
    'pitch': (-90, 90),
    'roll': (-180, 180),
    'opacity': (0.1, 1),
    'curvature': (0, 0.35),
    'fps': (1, 144),
}
# A monitor carried with the wearer (screens_config.hpp ScreenConfig::mount): on the Visor (the
# headset) or a Bracer's hand, and its place there (m and degrees in that device's own space).
MOUNTS = ('', 'visor', 'left', 'right')
# Where a monitor's lock goes (screens_config.hpp kLockPlaces): in its button row, or a corner.
LOCK_PLACES = ('row', 'top-left', 'top-right', 'bottom-left', 'bottom-right')
MOUNT_LIMITS = {'x': (-3, 3), 'y': (-3, 3), 'z': (-3, 3), 'yaw': (-180, 180), 'pitch': (-90, 90), 'roll': (-180, 180)}
# Everything a saved monitor may hold.
SCREEN_KEYS = {'id', 'source_id', 'visible', 'locked', 'pinned', 'fps', 'mount', 'mount_at', 'free_at',
               'mount_places', 'view_angle', 'lock_place', *LIMITS}


def valid_mount_at(value):
    if not isinstance(value, dict) or set(value) != set(MOUNT_LIMITS):
        raise ValueError('Invalid monitor mount place')
    for key, (low, high) in MOUNT_LIMITS.items():
        n = value[key]
        if type(n) not in (int, float) or not math.isfinite(n) or not low <= n <= high:
            raise ValueError('Invalid monitor mount place')
    return {key: float(value[key]) for key in MOUNT_LIMITS}


# Remembered for going back (screens_config.hpp remount): the room place a docked monitor had, and
# where (and how wide) it last was on each carrier.
FREE_KEYS = ('x', 'y', 'z', 'yaw', 'width')
VIEW_ANGLE = (10, 90)


def valid_free_at(value):
    if (
        not isinstance(value, dict)
        or set(value) - {*FREE_KEYS, 'pitch', 'roll', 'curvature'}
        or set(FREE_KEYS) - set(value)
    ):
        raise ValueError('Invalid monitor room place')
    for key, n in value.items():
        low, high = LIMITS[key]
        if type(n) not in (int, float) or not math.isfinite(n) or not low <= n <= high:
            raise ValueError('Invalid monitor room place')
    return {key: float(n) for key, n in value.items()}


def valid_mount_places(value):
    if not isinstance(value, dict) or set(value) - {'visor', 'left', 'right'}:
        raise ValueError('Invalid monitor dock places')
    clean = {}
    for name, place in value.items():
        if not isinstance(place, dict) or 'width' not in place:
            raise ValueError('Invalid monitor dock places')
        width = place['width']
        if (
            type(width) not in (int, float)
            or not math.isfinite(width)
            or not LIMITS['width'][0] <= width <= LIMITS['width'][1]
        ):
            raise ValueError('Invalid monitor dock places')
        clean[name] = {**valid_mount_at({k: v for k, v in place.items() if k != 'width'}), 'width': float(width)}
    return clean


def remount(monitor, mount):
    """`monitor` docked on `mount` ('' for the room), as the helper's remount: where it was is
    remembered, and it goes back to where it last was there (else docked it is placed afresh, and
    undocked it stays where it is)."""
    was = monitor.get('mount', '')
    if mount == was:
        return
    if not was:
        monitor['free_at'] = {key: monitor[key] for key in (*FREE_KEYS, 'pitch', 'roll', 'curvature') if key in monitor}
    elif isinstance(monitor.get('mount_at'), dict):
        monitor.setdefault('mount_places', {})[was] = {**monitor['mount_at'], 'width': monitor['width']}
    monitor['mount'] = mount
    monitor.pop('mount_at', None)
    if not mount:
        monitor.update(monitor.get('free_at') or {})
    elif mount in monitor.get('mount_places', {}):
        place = monitor['mount_places'][mount]
        monitor['mount_at'] = {key: place[key] for key in MOUNT_LIMITS}
        monitor['width'] = place['width']


state_dir = hostos.state_dir


def socket_path():
    return Path(os.environ.get('XDG_RUNTIME_DIR', f'/run/user/{hostos.user_tag()}')) / 'framework-pc/screens.sock'


def pipe_name():
    """The Windows helper's control pipe (screens_platform.hpp controlServerName), open to this user only."""
    return r'\\.\pipe\framework-pc-screens-' + hostos.user_tag()


def helper_binary(install_dir):
    return Path(install_dir) / ('native/framework_screens.exe' if hostos.WINDOWS else 'native/framework_screens')


def manifest_path(install_dir):
    """Where SteamVR finds the helper's manifest. A Windows install keeps it at its root, which
    stays put while each update gets its own version folder (windows_setup.py re-points it)."""
    install = hostos.windows_install(install_dir) if hostos.WINDOWS else None
    return (install['root'] if install else Path(install_dir).resolve()) / 'framework_screens.vrmanifest'


def validate(value):
    if not isinstance(value, dict) or set(value) - DEFAULTS.keys():
        raise ValueError('Invalid Screens settings or unknown setting')
    if type(value.get('schema_version')) is not int or value['schema_version'] != 1:
        raise ValueError('Unsupported Screens schema')
    result = {**copy.deepcopy(DEFAULTS), **value}
    for name in ('enabled', 'visible', 'pinned', 'arrange'):
        if type(result[name]) is not bool:
            raise ValueError(f'{name} must be a boolean')
    for name, (low, high) in LIMITS.items():
        number = result[name]
        if type(number) not in (int, float) or not math.isfinite(number) or not low <= number <= high:
            raise ValueError(f'{name} must be between {low} and {high}')
    if type(result['fps']) is not int:
        raise ValueError('fps must be an integer')
    if type(result['selection_revision']) is not int or not 0 <= result['selection_revision'] <= 1000000:
        raise ValueError('Invalid monitor selection revision')
    if not isinstance(result['primary_screen'], str) or (
        result['primary_screen']
        and not __import__('re').fullmatch(r'monitor-([0-9]|[12][0-9]|3[01])', result['primary_screen'])
    ):
        raise ValueError('Invalid primary monitor')
    if type(result['secondary_fps']) is not int or not 1 <= result['secondary_fps'] <= 144:
        raise ValueError('Secondary monitor cap must be 1–60 FPS')
    if (
        type(result['pixel_budget_mpps']) not in (int, float)
        or not math.isfinite(result['pixel_budget_mpps'])
        or not 100 <= result['pixel_budget_mpps'] <= 4000
    ):
        raise ValueError('Invalid capture pixel budget')
    if type(result['virtual_count']) is not int or not 0 <= result['virtual_count'] <= 8:
        raise ValueError('Virtual monitor count must be between zero and eight')
    if not isinstance(result['screens'], list) or len(result['screens']) > 32:
        raise ValueError('Invalid saved monitor list')
    clean, identities, sources = [], set(), set()
    for item in result['screens']:
        if not isinstance(item, dict) or set(item) - SCREEN_KEYS:
            raise ValueError('Invalid per-monitor settings')
        identity, source = item.get('id'), item.get('source_id', '')
        import re

        if (
            not isinstance(identity, str)
            or not re.fullmatch(r'monitor-([0-9]|[12][0-9]|3[01])', identity)
            or identity in identities
        ):
            raise ValueError('Invalid or duplicate monitor identity')
        if not isinstance(source, str) or len(source) > 256 or '\0' in source or (source and source in sources):
            raise ValueError('Invalid or duplicate capture source identity')
        identities.add(identity)
        if source:
            sources.add(source)
        monitor = {**{k: DEFAULTS[k] for k in LIMITS if k != 'fps'}, 'visible': True, 'locked': False, **item}
        if 'fps' in item and (type(item['fps']) is not int or not 0 <= item['fps'] <= 144):
            raise ValueError('Monitor FPS must be an integer from 0 (default) to 144')
        for key in ('visible', 'locked', 'pinned'):
            if key in monitor and type(monitor[key]) is not bool:
                raise ValueError('Monitor ' + key + ' must be boolean')
        if monitor.get('mount', '') not in MOUNTS:
            raise ValueError('Invalid monitor mount')
        if 'mount_at' in monitor:
            monitor['mount_at'] = valid_mount_at(monitor['mount_at'])
        if 'free_at' in monitor:
            monitor['free_at'] = valid_free_at(monitor['free_at'])
        if 'mount_places' in monitor:
            monitor['mount_places'] = valid_mount_places(monitor['mount_places'])
        if 'view_angle' in monitor:
            angle = monitor['view_angle']
            if (
                type(angle) not in (int, float)
                or not math.isfinite(angle)
                or not VIEW_ANGLE[0] <= angle <= VIEW_ANGLE[1]
            ):
                raise ValueError('A monitor is seen from 10 to 90 degrees off straight ahead')
        if 'lock_place' in monitor and monitor['lock_place'] not in LOCK_PLACES:
            raise ValueError('Invalid monitor lock place')
        for key, (low, high) in LIMITS.items():
            if key == 'fps':
                continue
            n = monitor[key]
            if type(n) not in (int, float) or not math.isfinite(n) or not low <= n <= high:
                raise ValueError('Invalid monitor ' + key)
        clean.append(monitor)
    result['screens'] = clean
    return result


def read_config(path=None):
    path = path or state_dir() / 'screens.json'
    if not path.exists():
        return copy.deepcopy(DEFAULTS)
    if path.is_symlink() or path.stat().st_size > 65536:
        raise ValueError('Invalid Screens settings file')
    return validate(json.loads(path.read_text()))


def atomic_json(path, value):
    """Monitors' files, which the native helper reads too: never through a link, and never NaN
    (which its JSON reader refuses)."""
    path = Path(path)
    if path.is_symlink() or path.parent.is_symlink():
        raise ValueError('Refusing to replace a symlink')
    storage.write_text(path, json.dumps(value, indent=2, allow_nan=False) + '\n', sync=True)


def steamvr_running(proc=Path('/proc')):
    """Check processes before writing settings that SteamVR can also write."""
    if hostos.WINDOWS:
        import winproc

        return any(
            name.lower() in ('vrserver.exe', 'vrcompositor.exe', 'vrmonitor.exe', 'framework_screens.exe')
            for _pid, name in winproc.processes()
        )
    for entry in proc.iterdir():
        if not entry.name.isdigit():
            continue
        try:
            # Any user's running compositor makes offline configuration unsafe.
            if (entry / 'comm').read_text().strip() in ('vrserver', 'vrcompositor', 'vrmonitor', 'framework_scree'):
                return True
        except FileNotFoundError:
            continue
        except PermissionError:
            # If the process cannot be identified, require an offline session.
            raise ValueError('Cannot verify SteamVR is stopped from this session')
    return False


def steam_config():
    candidates = hostos.openvr_paths().get('config')
    return Path(candidates[0]) if candidates else hostos.steam_root() / 'config'


def read_object(path):
    if not path.exists():
        return {}
    if path.is_symlink() or path.stat().st_size > 1024 * 1024:
        raise ValueError('Invalid SteamVR configuration file')
    value = json.loads(path.read_text())
    if not isinstance(value, dict):
        raise ValueError('Invalid SteamVR configuration object')
    return value


def register(install_dir, config_dir):
    """Offline user-file registration, without a throwaway OpenVR connection.

    SteamVR's appconfig/vrappconfig format is an internal file interface. Keep it
    confined to this opt-in command and preserve all unrelated entries and fields.
    """
    if steamvr_running():
        raise ValueError('Stop SteamVR before changing Monitors autostart.')
    install_dir, config_dir = Path(install_dir).resolve(), Path(config_dir).resolve()
    home = Path.home().resolve()
    # Windows keeps Steam's configuration beside Steam, usually in Program Files.
    if not hostos.WINDOWS and (not install_dir.is_relative_to(home) or not config_dir.is_relative_to(home)):
        raise ValueError('Screens installation and SteamVR configuration must be under your home directory')
    binary = helper_binary(install_dir)
    if not binary.is_file() or not (hostos.WINDOWS or os.access(binary, os.X_OK)):
        raise ValueError('Build and install the native Screens helper first')
    manifest_file = manifest_path(install_dir)
    app_path = config_dir / 'appconfig.json'
    auto_path = config_dir / 'vrappconfig' / (APP_KEY + '.vrappconfig')
    appconfig, autoconfig = read_object(app_path), read_object(auto_path)
    manifests = appconfig.get('manifest_paths', [])
    if not isinstance(manifests, list) or any(not isinstance(item, str) for item in manifests):
        raise ValueError('Invalid SteamVR manifest_paths; registration not changed')
    appconfig['manifest_paths'] = list(dict.fromkeys([*manifests, str(manifest_file)]))
    autoconfig['autolaunch'] = True
    # Read and validate all inputs before changing any file. Preserve pre-change files
    # beside their originals for manual recovery from the internal file interface.
    for path in (app_path, auto_path):
        if path.exists():
            backup = path.with_name(path.name + '.framework-before-screens')
            if not backup.exists():
                atomic_json(backup, read_object(path))
    atomic_json(manifest_file, helper_manifest(binary))
    atomic_json(auto_path, autoconfig)
    # Register last, once the executable, manifest and autolaunch file are ready.
    atomic_json(app_path, appconfig)


def helper_manifest(binary):
    return {
        'source': 'FrameWork',
        'applications': [
            {
                'app_key': APP_KEY,
                'launch_type': 'binary',
                'binary_path_windows' if hostos.WINDOWS else 'binary_path_linux': str(binary),
                'arguments': '--steamvr',
                'is_dashboard_overlay': True,
                'strings': {'en_us': {'name': 'FrameWork Screens', 'description': 'PC monitors in VR'}},
            }
        ],
    }


def repoint_manifest(install_dir):
    """After a Windows update: the registered manifest names this version's helper. SteamVR reads
    it when it next starts the helper; nothing else in its configuration changes."""
    manifest_file, binary = manifest_path(install_dir), helper_binary(install_dir)
    if manifest_file.is_file() and not manifest_file.is_symlink() and binary.is_file():
        atomic_json(manifest_file, helper_manifest(binary))


def unregister(install_dir, config_dir):
    """Uninstall: SteamVR forgets the helper (its saved autolaunch choice is left, as SteamVR keeps
    those for removed apps too)."""
    manifest_file = manifest_path(install_dir)
    app_path = Path(config_dir) / 'appconfig.json'
    appconfig = read_object(app_path)
    paths = appconfig.get('manifest_paths')
    if isinstance(paths, list) and str(manifest_file) in paths:
        appconfig['manifest_paths'] = [item for item in paths if item != str(manifest_file)]
        atomic_json(app_path, appconfig)
    manifest_file.unlink(missing_ok=True)


def autostart_enabled(install_dir, config_dir):
    manifest = manifest_path(install_dir)
    config_dir = Path(config_dir)
    paths = read_object(config_dir / 'appconfig.json').get('manifest_paths', [])
    if not isinstance(paths, list) or any(not isinstance(item, str) for item in paths):
        raise ValueError('Invalid SteamVR manifest_paths')
    auto_path = config_dir / 'vrappconfig' / (APP_KEY + '.vrappconfig')
    return str(manifest) in paths and read_object(auto_path).get('autolaunch') is True


def set_autostart(enabled, install_dir, config_dir):
    """Change SteamVR startup without modifying saved capture settings."""
    if enabled:
        register(install_dir, config_dir)
        return
    if steamvr_running():
        raise ValueError('Stop SteamVR before changing Monitors autostart.')
    config_dir = Path(config_dir).resolve()
    if not hostos.WINDOWS and not config_dir.is_relative_to(Path.home().resolve()):
        raise ValueError('SteamVR configuration must be under your home directory.')
    if autostart_enabled(install_dir, config_dir):
        auto_path = config_dir / 'vrappconfig' / (APP_KEY + '.vrappconfig')
        config = read_object(auto_path)
        config['autolaunch'] = False
        atomic_json(auto_path, config)


def monitor_startup(install_dir, enabled=None):
    """Read or change the helper's autostart, deferring writes while SteamVR owns its files."""
    with STARTUP_LOCK:
        if not helper_binary(install_dir).is_file():
            return {'available': False, 'enabled': False, 'note': 'Install the Monitors helper first.'}
        pending_path = state_dir() / 'screens_startup.json'
        active = False
        try:
            config_dir = steam_config()
            active = autostart_enabled(install_dir, config_dir)
            pending = read_object(pending_path).get('enabled')
            if type(enabled) is bool and pending is not enabled and (pending is not None or enabled != active):
                atomic_json(pending_path, {'enabled': enabled})
                pending = enabled
            if type(pending) is bool:
                if pending != active:
                    if steamvr_running():
                        return {
                            'available': True,
                            'enabled': pending,
                            'pending': True,
                            'note': 'Quit SteamVR normally to apply this startup change, then start it again.',
                        }
                    set_autostart(pending, install_dir, config_dir)
                    active = pending
                pending_path.unlink(missing_ok=True)
            return {
                'available': True,
                'enabled': active,
                'note': 'Starts Monitors when SteamVR opens.' if active else 'Enable to launch Monitors with SteamVR.',
            }
        except (OSError, ValueError) as exc:
            return {'available': True, 'enabled': active, 'error': str(exc)[:250], 'note': str(exc)[:250]}


def follow_service(install_dir):
    """Monitors' start with SteamVR follows its switch: SteamVR is the only one that launches the
    helper, so Monitors on means it starts with SteamVR (an older setup, or a switch turned on
    before this, can leave the two apart). Queued while SteamVR runs; written once it is closed."""
    if not helper_binary(install_dir).is_file():
        return None
    try:
        wanted = read_config()['enabled']
    except (OSError, ValueError):
        return None
    return monitor_startup(install_dir, wanted)


REPLY_LIMIT = 262144


def exchange_socket(data):
    path = socket_path()
    info = path.lstat()
    if not stat.S_ISSOCK(info.st_mode) or info.st_uid != os.getuid():
        raise ValueError('Invalid Screens control socket')
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as stream:
        stream.settimeout(2)
        stream.connect(str(path))
        stream.sendall(data)
        reply = bytearray()
        while b'\n' not in reply and len(reply) < REPLY_LIMIT:
            chunk = stream.recv(4096)
            if not chunk:
                break
            reply.extend(chunk)
    return bytes(reply)


def exchange_pipe(data, name=None, timeout=2):
    """One request over the Windows helper's named pipe. A missing pipe raises FileNotFoundError,
    as a missing socket does; a helper that does not answer in time is an error."""
    import threading
    import time

    outcome = {}

    def talk():
        try:
            for attempt in range(40):
                try:
                    pipe = open(name or pipe_name(), 'r+b', buffering=0)
                    break
                except OSError as exc:
                    if getattr(exc, 'winerror', None) != 231 or attempt == 39:  # ERROR_PIPE_BUSY
                        raise
                    time.sleep(0.025)
            reply = bytearray()
            with pipe:
                pipe.write(data)
                while b'\n' not in reply and len(reply) < REPLY_LIMIT:
                    try:
                        chunk = pipe.read(65536)
                    except BrokenPipeError:
                        break
                    if not chunk:
                        break
                    reply.extend(chunk)
            outcome['reply'] = bytes(reply)
        except Exception as exc:  # handed to the caller's thread
            outcome['error'] = exc

    worker = threading.Thread(target=talk, name='screens-pipe', daemon=True)
    worker.start()
    worker.join(timeout)
    if worker.is_alive():
        raise ValueError('Monitors did not answer')
    if 'error' in outcome:
        raise outcome['error']
    return outcome['reply']


def request(payload):
    try:
        data = json.dumps(payload, allow_nan=False).encode() + b'\n'
        reply = exchange_pipe(data) if hostos.WINDOWS else exchange_socket(data)
        if b'\n' not in reply or len(reply) > REPLY_LIMIT:
            raise ValueError('Invalid Screens status response')
        result = json.loads(reply.split(b'\n', 1)[0])
        if not isinstance(result, dict):
            raise ValueError('Invalid Screens status object')
        if result.get('ok') is False:
            raise ValueError(result.get('error', 'Monitor request failed'))
        return result
    except (FileNotFoundError, ConnectionRefusedError):
        if payload.get('action') != 'status':
            raise ValueError('Start SteamVR to control the monitors')
        return {
            'ok': True,
            'connected': False,
            'enabled': read_config()['enabled'],
            'phase': 'not-running',
            'note': 'Screens is launched by SteamVR on its next session',
        }


def status():
    return request({'action': 'status'})


def service_status():
    """Saved master switch plus runtime state; never starts an OpenVR client."""
    enabled = read_config()['enabled']
    try:
        live = status()
        running = live.get('connected') is True
        error = live.get('error', '')
    except (OSError, ValueError) as exc:
        running, error = None, str(exc)
    return {
        'enabled': enabled,
        'running': running,
        'restart_required': running is not None and enabled != running,
        'error': error,
        'note': (
            'Capture is disabled. Quit SteamVR normally to release remaining monitor resources.'
            if not enabled and running
            else 'Disabled; no monitor capture or OpenVR client starts.'
            if not enabled
            else 'Enabled for the next SteamVR session.'
            if not running
            else 'Enabled'
        ),
    }


def set_service_enabled(enabled):
    if type(enabled) is not bool:
        raise ValueError('Monitor service enabled must be boolean')
    # Preserve every monitor's layout and virtual-display selection. The helper observes
    # enabled within 500 ms. Retain its live OpenVR connection until SteamVR exits normally:
    # reconnecting overlays in this session has caused compositor failures on Linux.
    configure('enable' if enabled else 'disable')
    return service_status()


def set_theme(value):
    import re

    if (
        not isinstance(value, dict)
        or set(value) not in ({'inactive', 'accent'}, {'inactive', 'accent', 'blue'})
        or any(not isinstance(color, str) or not re.fullmatch(r'#[0-9a-fA-F]{6}', color) for color in value.values())
    ):
        raise ValueError('Invalid monitor theme')
    path = state_dir() / 'screens_theme.json'
    clean = {'schema_version': 1, **value}
    if not path.is_file() or path.is_symlink() or read_object(path) != clean:
        atomic_json(path, clean)
    return {'ok': True}


VIRTUAL_MODES = [(1280, 720), (1600, 900), (1920, 1080), (2560, 1440), (3440, 1440), (3840, 2160)]
# Turned on end: a virtual monitor stood up (Portrait), where its driver offers the size.
VIRTUAL_MODES += [(h, w) for w, h in VIRTUAL_MODES]


def desktop_outputs():
    import subprocess

    try:
        result = subprocess.run(['kscreen-doctor', '-j'], capture_output=True, text=True, timeout=3, check=True)
        outputs = json.loads(result.stdout).get('outputs', [])
        return [o for o in outputs if o.get('connected') and type(o.get('id')) is int]
    except (OSError, ValueError, subprocess.SubprocessError):
        return []


def mode_choice(size):
    w, h = size
    return {'id': f'{w}x{h}', 'label': f'{w} × {h}', 'size': [w, h]}


def reported_modes(screen):
    """The sizes the Windows helper read from the display ([[w, h], …]), valid ones only."""
    modes = screen.get('display_modes')
    return (
        [
            tuple(m)
            for m in modes
            if isinstance(m, list) and len(m) == 2 and all(type(v) is int and 0 < v <= 16384 for v in m)
        ]
        if isinstance(modes, list)
        else []
    )


def windows_modes(screen):
    """Virtual monitors offer FrameWork's sizes the driver has; PC displays their own."""
    found = reported_modes(screen)
    return [size for size in VIRTUAL_MODES if not found or size in found] if screen.get('kind') == 'virtual' else found


def resolution_status(report):
    if not report.get('features', {}).get('resolution'):
        return report
    if hostos.WINDOWS:
        for screen in report.get('screens', []):
            screen['resolution_modes'] = [mode_choice(size) for size in windows_modes(screen)]
            screen['resolution_current'] = f"{screen.get('width', 0)}x{screen.get('height', 0)}"
        return report
    outputs = desktop_outputs()
    for screen in report.get('screens', []):
        position = screen.get('desktop_position')
        matches = (
            [o for o in outputs if position == [o.get('pos', {}).get('x'), o.get('pos', {}).get('y')]]
            if position
            else []
        )
        screen['resolution_modes'] = []
        if screen.get('kind') == 'virtual':
            screen['resolution_modes'] = [mode_choice(size) for size in VIRTUAL_MODES]
            screen['resolution_current'] = f"{screen.get('width', 0)}x{screen.get('height', 0)}"
        elif len(matches) == 1:
            output = matches[0]
            screen['resolution_current'] = str(output.get('currentModeId', ''))
            screen['resolution_modes'] = [
                {
                    'id': str(m['id']),
                    'label': m.get('name', str(m['id'])),
                    'size': [m['size']['width'], m['size']['height']],
                }
                for m in output.get('modes', [])
                if isinstance(m.get('size'), dict)
            ]
    return report


def set_resolution(screen, mode):
    import re
    import subprocess

    if not isinstance(screen, str) or not re.fullmatch(r'monitor-([0-9]|[12][0-9]|3[01])', screen):
        raise ValueError('Invalid monitor')
    if not isinstance(mode, str):
        raise ValueError('Choose a monitor resolution')
    report = status()
    if report.get('connected') is False:
        return set_saved_resolution(screen, mode)
    if not report.get('features', {}).get('resolution'):
        raise ValueError('Restart SteamVR to load resolution controls')
    target = next((s for s in report.get('screens', []) if s.get('id') == screen), None)
    if target is None:
        raise ValueError('Monitor unavailable')
    if hostos.WINDOWS:
        # The helper changes the display itself (screens_windows_display.hpp setMode).
        supported = {f'{w}x{h}': [w, h] for w, h in windows_modes(target)}
        if mode not in supported:
            raise ValueError('Monitor or resolution changed; refresh the list')
        request({'action': 'resolution', 'screen': screen, 'size': supported[mode]})
    elif target.get('kind') == 'virtual':
        supported = {f'{w}x{h}': [w, h] for w, h in VIRTUAL_MODES}
        if mode not in supported:
            raise ValueError('Unsupported virtual monitor resolution')
        request({'action': 'resolution', 'screen': screen, 'size': supported[mode]})
    else:
        position = target.get('desktop_position')
        outputs = [
            o
            for o in desktop_outputs()
            if position and position == [o.get('pos', {}).get('x'), o.get('pos', {}).get('y')]
        ]
        if len(outputs) != 1 or not any(str(m.get('id')) == mode for m in outputs[0].get('modes', [])):
            raise ValueError('Monitor or resolution changed; refresh the list')
        subprocess.run(
            ['kscreen-doctor', f"output.{outputs[0]['id']}.mode.{mode}"],
            check=True,
            capture_output=True,
            text=True,
            timeout=8,
        )
    return read_config()


def set_saved_resolution(screen, mode):
    """SteamVR is off: a virtual monitor's size is kept for when the helper makes it (it reads
    screens_resolutions.json); one of the PC's displays (KDE) changes now, as its display settings would."""
    import subprocess

    config = read_config()
    target = next((s for s in config['screens'] if s['id'] == screen), None)
    if target is None:
        raise ValueError('Monitor unavailable')
    if is_virtual(target):
        supported = {f'{w}x{h}': [w, h] for w, h in VIRTUAL_MODES}
        if mode not in supported:
            raise ValueError('Unsupported virtual monitor resolution')
        path = state_dir() / 'screens_resolutions.json'
        try:
            saved = (
                json.loads(path.read_text())
                if path.is_file() and not path.is_symlink() and path.stat().st_size <= 16384
                else {}
            )
        except (OSError, ValueError):
            saved = {}
        if not isinstance(saved, dict):
            saved = {}
        saved[target['source_id']] = supported[mode]
        atomic_json(path, saved)
        return config
    output = (
        next((o for o in kde_outputs() if target.get('source_id') and o.get('name') == target['source_id']), None)
        if not hostos.WINDOWS
        else None
    )
    if output is None or not any(str(m.get('id')) == mode for m in output.get('modes', [])):
        raise ValueError('Start SteamVR to change this monitor’s resolution here')
    subprocess.run(
        ['kscreen-doctor', f"output.{output['id']}.mode.{mode}"], check=True, capture_output=True, text=True, timeout=8
    )
    return config


def kde_outputs():
    """kscreen-doctor's connected outputs, run as the desktop's own program (never the offscreen
    Qt platform a caller may have: it then sees no outputs)."""
    import subprocess

    env = {
        k: v
        for k, v in os.environ.items()
        if k not in ('QT_QPA_PLATFORM', 'QT_PLUGIN_PATH', 'QT_QPA_PLATFORM_PLUGIN_PATH')
    }
    try:
        result = subprocess.run(
            ['kscreen-doctor', '-j'], capture_output=True, text=True, timeout=4, check=True, env=env
        )
        outputs = json.loads(result.stdout).get('outputs', [])
    except (OSError, ValueError, AttributeError, subprocess.SubprocessError):
        return []
    return [
        o
        for o in outputs
        if isinstance(o, dict) and o.get('connected') and o.get('enabled', True) and type(o.get('id')) is int
    ]


def pc_displays():
    """This PC's own displays, for Monitors' list while SteamVR is closed: [{'name', 'pixels', 'position',
    'primary', 'modes', 'mode', 'source'}]. On KDE an output's name is the capture source the helper
    saves (DP-3); Windows' sources are device paths, so there `source` is None. FrameWork's virtual
    displays are left out: they are listed as virtual monitors."""
    if hostos.WINDOWS:
        import desktop_layout

        layout = desktop_layout.read()
        return [
            {
                'name': d['name'],
                'pixels': d['pixels'],
                'position': [d['x'], d['y']],
                'primary': d['primary'],
                'modes': [],
                'mode': '',
                'source': None,
            }
            for d in layout['displays']
            if d['kind'] == 'physical'
        ]
    displays = []
    for output in kde_outputs():
        name = str(output.get('name') or '')
        if not name or len(name) > 256 or name.lower().startswith('virtual'):
            continue
        modes = [
            {
                'id': str(m['id']),
                'label': m.get('name', str(m['id'])),
                'size': [m['size']['width'], m['size']['height']],
            }
            for m in output.get('modes', [])
            if isinstance(m, dict) and isinstance(m.get('size'), dict)
        ]
        current = next((m for m in modes if m['id'] == str(output.get('currentModeId', ''))), None)
        pos = output.get('pos') or {}
        displays.append(
            {
                'name': name,
                'pixels': current['size'] if current else [0, 0],
                'position': [pos.get('x', 0), pos.get('y', 0)],
                'primary': output.get('priority') == 1,
                'modes': modes,
                'mode': current['id'] if current else '',
                'source': name,
            }
        )
    return displays


def virtual_size(item):
    """The size a saved virtual monitor is made at: the one chosen for it, or the helper's 1920 × 1080."""
    try:
        path = state_dir() / 'screens_resolutions.json'
        saved = (
            json.loads(path.read_text())
            if path.is_file() and not path.is_symlink() and path.stat().st_size <= 16384
            else {}
        )
        size = saved.get(item.get('source_id', '')) if isinstance(saved, dict) else None
        if isinstance(size, list) and len(size) == 2 and all(type(v) is int for v in size):
            return size
    except (OSError, ValueError):
        pass
    return [1920, 1080]


def selection_pending(config):
    """Linux: whether the PC's sharing dialog opens again when SteamVR next starts (Choose Monitors,
    or a removed display): the helper reuses the last approval only for the same selection."""
    if hostos.WINDOWS:
        return False
    try:
        meta = json.loads((state_dir() / 'screens_token_meta.json').read_text())
        return not isinstance(meta, dict) or meta.get('selection_revision') != config['selection_revision']
    except (OSError, ValueError):
        return True


def closed_workspace(config):
    """What Monitors' list shows while the helper is not running: this PC's displays, which of them
    are left out, each saved virtual monitor's size, and the virtual monitors still to be made."""
    try:
        removed = read_json_list(state_dir() / 'screens_removed.json')
    except (OSError, ValueError):
        removed = []
    saved_virtual = sum(is_virtual(item) for item in config['screens'])
    return {
        'displays': pc_displays(),
        'removed': removed,
        'selection_pending': selection_pending(config),
        'virtual_waiting': max(0, config['virtual_count'] - saved_virtual),
        'virtual_sizes': {item['id']: virtual_size(item) for item in config['screens'] if is_virtual(item)},
        'virtual_modes': [mode_choice(size) for size in VIRTUAL_MODES],
    }


def adopt_display(config, source):
    """A saved monitor for one of this PC's displays FrameWork has not shown yet, placed as the
    helper places a new one (screens_config.hpp bindScreen), so it can be chosen as the primary
    before SteamVR starts. The helper binds it by its source when it captures that display."""
    if hostos.WINDOWS:
        raise ValueError('Start SteamVR once to show this display, then choose it')
    if not any(d['source'] == source for d in pc_displays()):
        raise ValueError('That display is no longer connected')
    found = next((item for item in config['screens'] if item.get('source_id') == source), None)
    if found:
        return found
    if len(config['screens']) >= 32:
        raise ValueError('Too many saved monitors')
    slot = 0
    while any(item['id'] == f'monitor-{slot}' for item in config['screens']):
        slot += 1
    item = {
        'id': f'monitor-{slot}',
        'source_id': source,
        'visible': True,
        'locked': False,
        **{key: config[key] for key in ('width', 'x', 'y', 'z', 'yaw', 'pitch', 'roll', 'opacity', 'curvature')},
    }
    if slot:
        side = 1 if slot % 2 else -1
        rank = (slot + 1) // 2
        radians = math.radians(config['yaw'])
        offset = side * min(rank * 2.1, 8.0)
        item['x'] = max(-10.0, min(10.0, config['x'] + offset * math.cos(radians)))
        item['z'] = max(-10.0, min(10.0, config['z'] - offset * math.sin(radians) + 0.25 * rank))
        item['yaw'] = math.remainder(config['yaw'] - side * min(30.0 * rank, 75.0), 360.0)
    config['screens'].append(item)
    return item


def configure(action, *, screen=None, value=None, settings=None):
    """Validated user actions shared by the CLI and workstation controls."""
    config = read_config()
    previous = copy.deepcopy(config)
    if action == 'restore':
        # One of the PC's displays left out by Remove: shown again from the next session.
        if not isinstance(value, str) or screen is not None or settings not in (None, {}):
            raise ValueError('Choose a removed display')
        removed_path = state_dir() / 'screens_removed.json'
        removed = read_json_list(removed_path)
        if value not in removed:
            raise ValueError('That display is not removed')
        atomic_json(removed_path, [source for source in removed if source != value])
        return config
    if action == 'virtual_cancel':
        # SteamVR is off: one fewer of the new virtual monitors still to be made.
        if screen is not None or value is not None or settings not in (None, {}):
            raise ValueError('Invalid virtual monitor request')
        if status().get('connected'):
            raise ValueError('Remove the monitor itself while SteamVR runs')
        if config['virtual_count'] <= sum(is_virtual(item) for item in config['screens']):
            raise ValueError('No new virtual monitor is waiting')
        config['virtual_count'] -= 1
        clean = validate(config)
        save_config(clean)
        return clean
    if action == 'remove':
        import re

        if (
            not isinstance(screen, str)
            or not re.fullmatch(r'monitor-([0-9]|[12][0-9]|3[01])', screen)
            or value is not True
            or settings not in (None, {})
        ):
            raise ValueError('Confirm monitor removal first')
        live = status()
        if not live.get('connected'):
            return remove_saved(screen)  # SteamVR is off: for the next session
        if not live.get('features', {}).get('monitor_remove'):
            raise ValueError('Restart SteamVR normally to load monitor removal')
        request({'action': 'remove', 'screen': screen, 'confirm': True})
        return read_config()
    if action == 'vertical_curve':
        if (
            screen is None
            or type(value) not in (int, float)
            or not math.isfinite(value)
            or not 0 <= value <= 60
            or settings not in (None, {})
        ):
            raise ValueError('Invalid vertical bend')
        request({'action': action, 'screen': screen, 'value': value})
        return read_config()
    if action == 'resolution':
        if settings not in (None, {}):
            raise ValueError('Invalid resolution request')
        return set_resolution(screen, value)
    if action == 'center_view':
        if screen is not None or value is not None or settings not in (None, {}):
            raise ValueError('Bringing monitors into view is a workspace action')
        live = status()
        if not live.get('features', {}).get('center_view'):
            raise ValueError('Restart SteamVR normally to load monitor recentering')
        request({'action': action})
        return read_config()
    if action in ('pause', 'resume'):
        if screen is not None or value is not None or settings not in (None, {}):
            raise ValueError('Desktop sharing is a workspace action')
        live = status()
        if not live.get('features', {}).get('stream_pause'):
            raise ValueError('Restart SteamVR normally to load desktop sharing controls')
        request({'action': action})
        return config
    if action in ('link', 'unlink'):
        if value is not None or settings not in (None, {}):
            raise ValueError('Invalid monitor link action')
        live = status()
        if not live.get('connected'):
            # SteamVR is off: unlinking only forgets the saved links; linking needs the monitors in view.
            if action == 'link':
                raise ValueError('Start SteamVR to link monitors: their edges must meet')
            return unlink_saved(screen)
        if not live.get('features', {}).get('monitor_linking'):
            raise ValueError('Restart SteamVR normally to load monitor linking')
        request({'action': action, 'screen': screen})
        return read_config()
    target = None
    if screen is not None:
        target = next((item for item in config['screens'] if item['id'] == screen), None)
        if target is None:
            raise ValueError('Unknown monitor; use screensctl list to see saved monitor IDs')
        live = status()
        if live.get('connected') and live.get('features', {}).get('per_monitor_controls') is not True:
            raise ValueError(
                'Restart SteamVR normally to load the multi-monitor update before changing individual monitors'
            )
    if action in ('show', 'hide'):
        (target if target is not None else config)['visible'] = action == 'show'
        if target is None and action == 'show':
            for item in config['screens']:
                item['visible'] = True
    elif action in ('arrange', 'lock'):
        if type(value) is not bool:
            raise ValueError('Choose on or off')
        unlock = value if action == 'arrange' else not value
        if unlock:
            live = status()
            if not live.get('connected'):
                raise ValueError(
                    'Screens is not running. Start SteamVR normally, wait for the floating monitor, then run arrange on again'
                )
            if not isinstance(live.get('input'), dict) or live['input'].get('controller_arrangement') is not True:
                raise ValueError('Update the Screens helper and restart SteamVR normally before enabling Arrange')
            if live.get('error'):
                raise ValueError('The monitors must capture successfully before enabling Arrange')
            if not config['enabled'] or not config['visible']:
                raise ValueError('Enable and show Screens before enabling Arrange')
        if target is None:
            config['arrange'] = unlock
            if unlock:
                for item in config['screens']:
                    item['locked'] = False
        else:
            if unlock and not config['arrange']:
                for item in config['screens']:
                    item['locked'] = True
            group = {screen}
            live = status()
            if live.get('features', {}).get('monitor_linking'):
                for _ in range(32):
                    for item in live.get('screens', []):
                        if item.get('id') in group:
                            group.update(
                                n
                                for n in (
                                    item.get('linked_left'),
                                    item.get('linked_right'),
                                    item.get('linked_above'),
                                    item.get('linked_below'),
                                )
                                if n
                            )
            for item in config['screens']:
                if item['id'] in group:
                    item['locked'] = not unlock
            if unlock:
                config['arrange'] = True
    elif action in ('primary', 'budget'):
        live = status()
        if live.get('connected') and not live.get('features', {}).get('monitor_budget'):
            raise ValueError('Restart SteamVR normally to load monitor bandwidth protection')
        if action == 'budget':
            if not isinstance(settings, dict) or not settings or set(settings) - {'secondary_fps', 'pixel_budget_mpps'}:
                raise ValueError('Invalid monitor budget setting')
            fast = (type(settings.get('secondary_fps')) is int and settings['secondary_fps'] > 60) or (
                type(settings.get('pixel_budget_mpps')) in (int, float) and settings['pixel_budget_mpps'] > 2000
            )
            if fast and live.get('connected') and live.get('features', {}).get('secondary_fps_max', 60) < 144:
                raise ValueError('Restart SteamVR normally to load faster secondary monitors')
            config.update(settings)
        elif target is None and isinstance(value, str) and not live.get('connected'):
            # SteamVR is off: one of the PC's displays not shown yet becomes a saved monitor.
            config['primary_screen'] = adopt_display(config, value)['id']
        elif target is None:
            raise ValueError('Choose the primary monitor')
        else:
            config['primary_screen'] = target['id']
    elif action in ('set', 'scale'):
        if target is None:
            target = next((item for item in config['screens'] if item['id'] == 'monitor-0'), config)
        if action == 'scale':
            if type(value) not in (int, float) or not math.isfinite(value) or not 0.1 <= value <= 10:
                raise ValueError('Scale factor must be between 0.1 and 10')
            target['width'] *= value
            if target.get('id') == 'monitor-0':
                config['width'] = target['width']
        else:
            if not isinstance(settings, dict) or set(settings) - {
                *LIMITS,
                'pinned',
                'mount',
                'mount_at',
                'view_angle',
                'lock_place',
            }:
                raise ValueError('Invalid monitor setting')
            if {'mount', 'mount_at'} & set(settings):
                if screen is None:
                    raise ValueError('Choose the monitor to carry')
                live = status()
                if live.get('connected') and not live.get('features', {}).get('mounting'):
                    raise ValueError('Restart SteamVR normally to load monitors on the Visor and Bracers')
                if 'mount' in settings and settings['mount'] not in MOUNTS:
                    raise ValueError('Invalid monitor mount')
                # Carried somewhere new: back where it last was there, unless a place comes with it.
                if 'mount' in settings and settings['mount'] != target.get('mount', ''):
                    remount(target, settings['mount'])
                    if target.get('id') == 'monitor-0':
                        config.update({key: target[key] for key in LIMITS if key != 'fps' and key in target})
            if 'curvature' in settings:
                live = status()
                if live.get('connected') and not live.get('features', {}).get('curvature'):
                    raise ValueError('Restart SteamVR normally to load monitor curvature support')
            if {'pitch', 'roll'} & set(settings):
                live = status()
                if live.get('connected') and not live.get('features', {}).get('orientation'):
                    raise ValueError('Restart SteamVR normally to load monitor tilt support')
            if 'view_angle' in settings:
                if screen is None:
                    raise ValueError('Choose the monitor to set its viewing angle for')
                angle = settings['view_angle']
                if (
                    type(angle) not in (int, float)
                    or not math.isfinite(angle)
                    or not VIEW_ANGLE[0] <= angle <= VIEW_ANGLE[1]
                ):
                    raise ValueError('A monitor is seen from 10 to 90 degrees off straight ahead')
                live = status()
                if live.get('connected') and not live.get('features', {}).get('view_angle'):
                    raise ValueError('Restart SteamVR normally to load monitor viewing angles')
            if 'lock_place' in settings:
                if screen is None:
                    raise ValueError('Choose the monitor to place its lock on')
                if settings['lock_place'] not in LOCK_PLACES:
                    raise ValueError('Invalid monitor lock place')
                live = status()
                if live.get('connected') and not live.get('features', {}).get('lock_place'):
                    raise ValueError('Restart SteamVR normally to load monitor lock places')
            if 'fps' in settings and (screen is not None or type(settings['fps']) is int and settings['fps'] > 60):
                live = status()
                if live.get('connected') and not live.get('features', {}).get('per_monitor_fps'):
                    raise ValueError('Restart SteamVR normally to load per-monitor frame rates')
            for key, number in settings.items():
                if key == 'fps':
                    (config if screen is None else target)[key] = number
                elif key == 'lock_place':
                    # Linked monitors show one lock between them: it goes to each of them.
                    group = linked_group(target['id'])
                    for item in config['screens']:
                        if item['id'] in group:
                            item[key] = number
                elif key == 'pinned' and screen is None:
                    config[key] = number
                    for item in config['screens']:
                        item.pop('pinned', None)
                else:
                    target[key] = number
                    if target.get('id') == 'monitor-0' and key not in (
                        'pinned',
                        'mount',
                        'mount_at',
                        'view_angle',
                        'lock_place',
                    ):
                        config[key] = number
    elif action == 'virtual_add' and not status().get('connected'):
        # SteamVR is off: one more virtual monitor for the helper to create when it next starts.
        saved_virtual = sum(is_virtual(item) for item in config['screens'])
        desired = max(config['virtual_count'], saved_virtual) + 1
        if desired > 8 or desired + sum(not is_virtual(item) for item in config['screens']) > 8:
            raise ValueError('Monitors supports eight displays in total')
        config['virtual_count'] = desired
    elif action == 'virtual_add':
        live = status()
        if not live.get('features', {}).get('multiple_virtual'):
            raise ValueError('Start the updated Screens helper in SteamVR before adding a virtual monitor')
        if live.get('error') or not config['enabled']:
            raise ValueError('Enable Screens and resolve the capture error before adding a virtual monitor')
        current = sum(item.get('kind') == 'virtual' for item in live.get('screens', []))
        desired = max(config['virtual_count'], current) + 1
        if desired > 8 or desired + sum(s.get('kind') != 'virtual' for s in live.get('screens', [])) > 8:
            raise ValueError('Monitors supports eight displays in total')
        config['virtual_count'] = desired
    elif action == 'select':
        live = status()
        if live.get('connected') and live.get('features', {}).get('multi_monitor') is not True:
            raise ValueError('Restart SteamVR normally to load the multi-monitor update before selecting monitors')
        # With SteamVR off too, and with no monitors saved: the selection opens when it next starts.
        config['selection_revision'] = min(1000000, config['selection_revision'] + 1)
    elif action in ('enable', 'disable'):
        config['enabled'] = action == 'enable'
        if action == 'enable':
            config['visible'] = True
    else:
        raise ValueError('Unknown Screens control action')
    clean = validate(config)
    if action in ('set', 'scale') and target is not None and target.get('id'):
        identity = target['id']
        before = {s['id']: s for s in previous['screens']}
        if identity in before and target['width'] != before[identity]['width']:
            live = status()
            if live.get('features', {}).get('monitor_linking'):
                group = {identity}
                for _ in range(32):
                    for item in live.get('screens', []):
                        if item.get('id') in group:
                            group.update(
                                n
                                for n in (
                                    item.get('linked_left'),
                                    item.get('linked_right'),
                                    item.get('linked_above'),
                                    item.get('linked_below'),
                                )
                                if n
                            )
                scale = target['width'] / before[identity]['width']
                if any(not LIMITS['width'][0] <= before[n]['width'] * scale <= 8 for n in group if n in before):
                    raise ValueError(
                        'The linked group has reached its size limit; unlink a monitor to resize it separately'
                    )
    save_config(clean)
    if action == 'select':
        atomic_json(state_dir() / 'screens_removed.json', [])
    return clean


def save_config(clean):
    """Writes validated settings to screens.json, leaving out what is at its default."""
    saved = copy.deepcopy(clean)
    for key in ('primary_screen', 'secondary_fps', 'pixel_budget_mpps'):
        if saved.get(key) == DEFAULTS[key]:
            saved.pop(key, None)
    if not saved['arrange']:
        saved.pop('arrange')
    if not saved['screens']:
        saved.pop('screens')
    if not saved['selection_revision']:
        saved.pop('selection_revision')
    if not saved['curvature']:
        saved.pop('curvature')
    for key in ('pitch', 'roll'):
        if not saved[key]:
            saved.pop(key)
    if not saved['virtual_count']:
        saved.pop('virtual_count')
    for item in saved.get('screens', []):
        if not item['curvature']:
            item.pop('curvature')
        for key in ('pitch', 'roll'):
            if not item[key]:
                item.pop(key)
        if not item.get('mount', 'x'):
            item.pop('mount')
    atomic_json(state_dir() / 'screens.json', saved)


def is_virtual(item):
    """A saved monitor FrameWork created (a managed virtual display), not one of the PC's own."""
    return str(item.get('source_id', '')).startswith('managed-virtual:')


def remove_saved(screen):
    """Removes a saved monitor while the helper is not running, as the helper's own Remove does: a
    virtual one is no longer created, one of the PC's displays is left out from the next session
    (until Choose Monitors), and its links go."""
    config = read_config()
    target = next((item for item in config['screens'] if item['id'] == screen), None)
    if target is None:
        raise ValueError('Unknown monitor; use screensctl list to see saved monitor IDs')
    removed_path, links_path = state_dir() / 'screens_removed.json', state_dir() / 'screens_links.json'
    if is_virtual(target):
        config['virtual_count'] = max(
            0, max(config['virtual_count'], sum(is_virtual(i) for i in config['screens'])) - 1
        )
        removed = None
    else:
        if not target.get('source_id'):
            raise ValueError('Start Monitors in SteamVR once before removing this monitor')
        removed = read_json_list(removed_path)
        if target['source_id'] not in removed:
            removed.append(target['source_id'])
        if len(removed) > 32:
            raise ValueError('Too many removed monitors; use Choose Monitors to start again')
        config['selection_revision'] = min(1000000, config['selection_revision'] + 1)
    config['screens'] = [item for item in config['screens'] if item['id'] != screen]
    if config['primary_screen'] == screen:
        config['primary_screen'] = ''
    clean = validate(config)
    links = read_links(links_path)
    if links is not None:
        links['edges'] = [edge for edge in links['edges'] if screen not in edge[:2]]
        atomic_json(links_path, links)
    if removed is not None:
        atomic_json(removed_path, removed)
    save_config(clean)
    return clean


def read_json_list(path):
    if not path.exists():
        return []
    if path.is_symlink() or path.stat().st_size > 16384:
        raise ValueError('Invalid removed monitor sources')
    value = json.loads(path.read_text())
    if not isinstance(value, list) or not all(isinstance(item, str) and 0 < len(item) <= 256 for item in value):
        raise ValueError('Invalid removed monitor sources')
    return value


def saved_links():
    """The saved links between monitors, [[a, b], …]: the ones the helper restores next session."""
    try:
        links = read_links(state_dir() / 'screens_links.json')
    except (OSError, ValueError):
        return []
    return [
        edge[:2]
        for edge in (links or {}).get('edges', [])
        if isinstance(edge, list) and len(edge) >= 2 and all(isinstance(n, str) for n in edge[:2])
    ]


def linked_group(screen):
    """`screen` and every monitor linked to it, directly or through others (saved links)."""
    group, edges = {screen}, saved_links()
    grew = True
    while grew:
        grew = False
        for a, b in edges:
            if (a in group) != (b in group):
                group |= {a, b}
                grew = True
    return group


def unlink_saved(screen):
    """Unlinks a saved monitor from the others while the helper is not running."""
    config = read_config()
    if not any(item['id'] == screen for item in config['screens']):
        raise ValueError('Unknown monitor; use screensctl list to see saved monitor IDs')
    path = state_dir() / 'screens_links.json'
    links = read_links(path)
    if links is not None:
        links['edges'] = [edge for edge in links['edges'] if screen not in edge[:2]]
        atomic_json(path, links)
    return config


def read_links(path):
    if not path.exists():
        return None
    if path.is_symlink() or path.stat().st_size > 8192:
        raise ValueError('Invalid monitor links file')
    value = json.loads(path.read_text())
    if not isinstance(value, dict) or value.get('schema_version') != 1 or not isinstance(value.get('edges'), list):
        raise ValueError('Invalid monitor links')
    return value


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    enable = sub.add_parser('enable')
    enable.add_argument('--install-dir', type=Path, default=Path(__file__).resolve().parent)
    enable.add_argument('--steam-config', type=Path)
    autostart = sub.add_parser('autostart', help='change whether SteamVR launches Monitors')
    autostart.add_argument('mode', choices=('on', 'off'))
    sub.add_parser('disable')
    sub.add_parser('pause', help='stop desktop capture and uploads for this VR session')
    sub.add_parser('resume', help='resume desktop capture without reconnecting to SteamVR')
    sub.add_parser('center_view', help='bring every monitor in front of the headset, keeping their arrangement')
    for action in ('show', 'hide', 'arrange', 'lock', 'scale', 'set'):
        command = sub.add_parser(action)
        command.add_argument(
            '--screen', help='monitor ID; omitted means all for visibility/lock, monitor-0 for size/pose'
        )
        if action in ('arrange', 'lock'):
            command.add_argument('mode', choices=('on', 'off'))
        if action == 'scale':
            command.add_argument('factor', type=float)
        if action == 'set':
            for key in LIMITS:
                command.add_argument('--' + key, type=int if key == 'fps' else float)
            command.add_argument('--pinned', choices=('yes', 'no'))
    sub.add_parser('select', help='choose monitors on the next normal SteamVR session')
    sub.add_parser('virtual_add', help='request another portal-created virtual monitor in the current VR session')
    sub.add_parser('list', help='list saved monitors with live visibility and placement lock')
    status_parser = sub.add_parser('status')
    status_parser.add_argument('--summary', action='store_true')
    args = parser.parse_args(argv)
    try:
        if args.action == 'autostart':
            set_autostart(args.mode == 'on', Path(__file__).resolve().parent, steam_config())
            return 0
        if args.action in ('status', 'list'):
            result = status()
            if args.action == 'list':
                current = {item['id']: item for item in result.get('screens', [])}
                for saved in read_config()['screens']:
                    live = current.get(saved['id'], {})
                    print(
                        f"{saved['id']}: {'shown' if live.get('visible') else 'hidden/offline'}; "
                        f"{'locked' if live.get('locked', True) else 'unlocked'}; width={saved['width']:.2f}m; "
                        f"{live.get('width', 0)}x{live.get('height', 0)}; error={live.get('error') or 'none'}"
                    )
                return 0
        else:
            if args.action == 'enable' and not status().get('connected'):
                register(args.install_dir, args.steam_config or steam_config())
            fields = {}
            if args.action == 'set':
                fields = {key: getattr(args, key) for key in LIMITS if getattr(args, key) is not None}
                if args.pinned is not None:
                    fields['pinned'] = args.pinned == 'yes'
            config = configure(
                args.action,
                screen=getattr(args, 'screen', None),
                value=(args.mode == 'on') if hasattr(args, 'mode') else getattr(args, 'factor', None),
                settings=fields,
            )
            result = {
                'ok': True,
                'config': config,
                'note': 'Settings apply within one second; monitor selection changes apply on the next SteamVR session',
            }
        if args.action == 'status' and args.summary:
            errors = [result.get('error')] + [item.get('error') for item in result.get('screens', [])]
            error = '; '.join(dict.fromkeys(e for e in errors if e)) or 'none'
            print(
                f"Screens: {result.get('phase', 'unknown')}; connected={result.get('connected', False)}; "
                f"monitors={len(result.get('screens', []))}; submitted={result.get('frames_submitted', 0)}; "
                f"arrange={result.get('input', {}).get('arrange_enabled', False)}; error={error}"
            )
        else:
            print(json.dumps(result, indent=2))
        return 0
    except (OSError, ValueError) as exc:
        if args.action == 'autostart':
            print(
                str(exc) if isinstance(exc, ValueError) else 'Could not save the SteamVR startup setting.',
                file=sys.stderr,
            )
            return 1
        print(json.dumps({'ok': False, 'error': str(exc)}))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
