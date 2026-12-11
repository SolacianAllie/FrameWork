"""Low-frequency, read-only system and local connection readings for Diagnostics."""
import ipaddress
import re
import shutil
import struct
import subprocess
import time
from pathlib import Path


def _read(path):
    try:
        return path.read_text('utf-8').strip()
    except (OSError, UnicodeError):
        return None


def _number(path):
    value = _read(path)
    try:
        return int(value) if value is not None else None
    except ValueError:
        return None


def _cpu(proc_root, previous):
    line = next((line for line in (_read(proc_root / 'stat') or '').splitlines()
                 if line.startswith('cpu ')), None)
    if not line:
        return None, previous
    try:
        ticks = [int(value) for value in line.split()[1:]]
    except ValueError:
        return None, previous
    if len(ticks) < 4:
        return None, previous
    current = (sum(ticks), ticks[3] + (ticks[4] if len(ticks) > 4 else 0))
    if previous is None:
        return None, current
    elapsed = current[0] - previous[0]
    idle = current[1] - previous[1]
    if elapsed <= 0 or idle < 0:
        return None, current
    return round(max(0, min(100, 100 * (1 - idle / elapsed))), 1), current


def power_state(percent, status, plugged):
    """What the battery is really doing. The gauge's own status says "Discharging" or "Not
    charging" while the charger pauses near full to spare the battery, even though the
    headset is plugged in, so the external supply decides between plugged in and on battery."""
    if status == 'Charging':
        return 'Charging', True
    if not plugged:
        return 'On battery', False
    if status == 'Full' or (percent is not None and percent >= 95):
        return 'Plugged in · not charging (full)', False
    return 'Plugged in · not charging', False


def _battery(sys_root):
    """The fuel gauge's measured charge, the real figure. Steam (and SteamVR, which shows it
    for the headset) reports 100% whenever charging has paused near full."""
    try:
        supplies = sorted((sys_root / 'class/power_supply').iterdir())
    except OSError:
        supplies = []
    battery, plugged = None, False
    for supply in supplies:
        if _read(supply / 'type') == 'Battery':
            battery = battery or supply
        elif _read(supply / 'online') == '1':
            plugged = True
    if battery is None:
        return {'percent': None, 'state': 'Unavailable', 'charging': False, 'plugged': plugged,
                'source': 'power_supply sysfs'}
    capacity = _number(battery / 'capacity')
    percent = capacity if capacity is not None and 0 <= capacity <= 100 else None
    state, charging = power_state(percent, _read(battery / 'status'), plugged)
    return {'percent': percent, 'state': state, 'charging': charging, 'plugged': plugged,
            'source': 'power_supply sysfs'}


def _memory(proc_root):
    data = {}
    for line in (_read(proc_root / 'meminfo') or '').splitlines():
        match = re.match(r'^(MemTotal|MemAvailable):\s+(\d+) kB$', line)
        if match:
            data[match.group(1)] = int(match.group(2))
    total = data.get('MemTotal')
    available = data.get('MemAvailable')
    if not total or available is None or available > total:
        return {'used_mib': None, 'total_mib': None, 'source': '/proc/meminfo'}
    return {'used_mib': round((total - available) / 1024),
            'total_mib': round(total / 1024), 'source': '/proc/meminfo'}


def _route(proc_root):
    rows = []
    for line in (_read(proc_root / 'net/route') or '').splitlines()[1:]:
        fields = line.split()
        if len(fields) < 8 or fields[1] != '00000000':
            continue
        try:
            flags, metric = int(fields[3], 16), int(fields[6])
            if not flags & 1:
                continue
            gateway = str(ipaddress.IPv4Address(struct.pack('<I', int(fields[2], 16))))
        except (ValueError, OverflowError, struct.error):
            continue
        rows.append((metric, fields[0], gateway))
    if not rows:
        return None, None
    _, interface, gateway = min(rows)
    return interface, gateway


def _wifi(interface, runner):
    result = {'connected': None, 'signal_dbm': None, 'frequency_mhz': None,
              'rx_mbps': None, 'tx_mbps': None, 'source': 'iw link'}
    if not interface:
        return result
    try:
        output = runner(['iw', 'dev', interface, 'link'], capture_output=True,
                        text=True, timeout=1.5, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return result
    if output.returncode != 0:
        return result
    text = output.stdout
    result['connected'] = 'Connected to ' in text
    # Only Connection Health sees this, as a one-way token; it is never shown or sent.
    access_point = re.search(r'^Connected to ([0-9a-fA-F]{2}(?::[0-9a-fA-F]{2}){5})', text, re.MULTILINE)
    result['access_point'] = access_point.group(1) if access_point else None
    for key, pattern, conversion in (
        ('signal_dbm', r'^\s*signal:\s*(-?\d+(?:\.\d+)?) dBm', float),
        ('frequency_mhz', r'^\s*freq:\s*(\d+(?:\.\d+)?)', float),
        ('rx_mbps', r'^\s*rx bitrate:\s*(\d+(?:\.\d+)?) MBit/s', float),
        ('tx_mbps', r'^\s*tx bitrate:\s*(\d+(?:\.\d+)?) MBit/s', float),
    ):
        match = re.search(pattern, text, re.MULTILINE)
        if match:
            result[key] = conversion(match.group(1))
    return result


def _gpu(sys_root, dev_root):
    """Read the Frame's MSM GPU load, when debugfs exposes it: the card node's (the render node's
    always reads 0 on the Frame, 2026-11-22). Each read is the load since the last one."""
    result = {'percent': None, 'source': 'MSM DRM debugfs load'}
    try:
        nodes = sorted(dev_root.glob('card*')) + sorted(dev_root.glob('renderD*'))
    except OSError:
        return result
    for node in nodes:
        minor = node.name.removeprefix('renderD').removeprefix('card')
        if not minor.isdigit():
            continue
        debug = sys_root / 'kernel/debug/dri' / minor
        name = _read(debug / 'name')
        if not name or not name.startswith('msm '):
            continue
        load = _number(debug / 'load')
        if load is not None and 0 <= load <= 100:
            result['percent'] = load
            break
    return result


def temperatures(sys_root=Path('/sys')):
    """The hottest CPU and GPU thermal zones, in degrees C (None when there are none)."""
    hottest = {'cpu_c': None, 'gpu_c': None}
    try:
        zones = sorted((sys_root / 'class/thermal').glob('thermal_zone*'))
    except OSError:
        return hottest
    for zone in zones:
        kind, milli = _read(zone / 'type') or '', _number(zone / 'temp')
        key = 'gpu_c' if kind.startswith('gpu') else 'cpu_c' if kind.startswith('cpu') else None
        if key is None or milli is None or not -40_000 < milli < 150_000:
            continue
        hottest[key] = max(hottest[key] if hottest[key] is not None else -1e9, round(milli / 1000, 1))
    return hottest


def visor_system(previous_cpu=None, *, sys_root=Path('/sys'), proc_root=Path('/proc'), dev_root=Path('/dev/dri')):
    """The Visor's System card: CPU and GPU load (percent), their temperatures and memory, and the
    CPU counter for the next reading."""
    cpu_percent, cpu_ticks = _cpu(proc_root, previous_cpu)
    memory = _memory(proc_root)
    return {'cpu': cpu_percent, 'gpu': _gpu(sys_root, dev_root)['percent'], **temperatures(sys_root),
            'memory_used_mib': memory['used_mib'], 'memory_total_mib': memory['total_mib']}, cpu_ticks


def collect(previous_cpu=None, *, sys_root=Path('/sys'), proc_root=Path('/proc'),
            runner=subprocess.run, disk_usage=shutil.disk_usage,
            storage_path=Path.home(), system_storage_path=Path('/'),
            dev_root=Path('/dev/dri')):
    """Return a bounded snapshot and the CPU counter needed for the next reading."""
    cpu_percent, cpu_ticks = _cpu(proc_root, previous_cpu)
    interface, gateway = _route(proc_root)
    link = _read(sys_root / 'class/net' / interface / 'operstate') if interface else None
    wifi = _wifi(interface, runner) if interface else _wifi(None, runner)

    def space(path):
        try:
            disk = disk_usage(path)
            return {'free_gib': round(disk.free / 1024**3, 1),
                    'total_gib': round(disk.total / 1024**3, 1),
                    'source': f'filesystem ({path})'}
        except OSError:
            return {'free_gib': None, 'total_gib': None,
                    'source': f'filesystem ({path})'}
    storage = space(storage_path)
    system_storage = space(system_storage_path)
    return {
        'sampled_at': int(time.time()),
        'system': {'battery': _battery(sys_root), 'cpu_percent': cpu_percent,
                   'cpu_source': '/proc/stat', 'gpu': _gpu(sys_root, dev_root),
                   'memory': _memory(proc_root), 'storage': storage,
                   'system_storage': system_storage},
        'connection': {'interface': interface, 'gateway': gateway, 'link_state': link,
                       'route_source': '/proc/net/route + sysfs', 'wifi': wifi,
                       'stream_telemetry': 'unavailable'},
    }, cpu_ticks
