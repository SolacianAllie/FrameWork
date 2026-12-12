#!/usr/bin/env python3
"""FrameWork PC companion: watches Steam's desktop capture for the stuck-start bug.

On Linux, Steam captures the PC desktop for the VR Dashboard through PipeWire. When it
stops and restarts that capture within a second or two (a focus change or a quick tab
switch), it can assert "Tried to create a thread that has already been created!" and
leave the new session at "Start signal received." forever: the PC Desktop shows black
until Steam restarts. This service notices that state, reports it to FrameWork on the
Frame, can keep the SteamVR Status window from taking focus (the most common trigger),
keeps Steam's saved screen-share choice valid so KDE does not ask again on every start,
and restarts Steam only when FrameWork asks with an explicit confirmation.

Standard library only. Listens on TCP 47621; every request needs the paired token. From the
network the port speaks only TLS, with this PC's own certificate, which the Frame pins by the
fingerprint it received at pairing (over SSH). Plain HTTP is answered only on this PC itself
(the desktop GUI).
"""
import asyncio
import configparser
import hashlib
import hmac
import ipaddress
import json
import os
import re
import secrets
import signal
import socket
import ssl
import subprocess
import sys
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
# The service runs `python3 -I`, which leaves this file's own directory off sys.path:
# sibling helpers are only importable once it is added here.
sys.path.insert(0, str(HERE))
import hostos  # noqa: E402
hostos.use_shared_modules(HERE)
import audio_mirror  # noqa: E402
import screen_docking  # noqa: E402
import screensctl  # noqa: E402
import selfsigned  # noqa: E402
import storage  # noqa: E402
import stream_budget  # noqa: E402
import vrsettings  # noqa: E402
key_passthrough = None if hostos.WINDOWS else __import__('key_passthrough')  # evdev: Linux only
text_fields = None if hostos.WINDOWS else __import__('text_fields')  # AT-SPI: Linux only

VERSION = '1.2.1'
PORT = int(os.environ.get('FRAMEWORK_PC_PORT', '47621'))
HOME = Path.home()
CONFIG = hostos.config_home()
STATE_DIR = hostos.state_dir()
TOKEN_FILE = STATE_DIR / 'token'
TLS_CERT = STATE_DIR / 'tls.crt'
TLS_KEY = STATE_DIR / 'tls.key'
PAIRING_FILE = STATE_DIR / 'pairing.json'
GUI_FILE = STATE_DIR / 'gui.json'  # the window's settings: its FrameWork root (pc_content_root)
DEFAULT_CONTENT_ROOT = hostos.documents() / 'FrameWork'
SCREENSHOT_NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._ -]{0,118}\.(png|jpg|jpeg)$', re.IGNORECASE)
MAX_SCREENSHOT = 64 * 1024 * 1024
RECORDING_NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._ -]{0,118}\.(mp4|mkv)$', re.IGNORECASE)
MAX_RECORDING_CHUNK = 16 * 1024 * 1024
MAX_RECORDING = 256 * 1024 ** 3


def content_root(gui_file=None):
    """The PC's FrameWork root folder, as Settings → PC App → Folders sets it."""
    try:
        root = json.loads(Path(gui_file or GUI_FILE).read_text('utf-8')).get('pc_content_root')
    except (OSError, ValueError, AttributeError):
        root = None
    path = Path(root) if isinstance(root, str) and len(root) <= 480 else None
    return path if path is not None and path.is_absolute() and '..' not in path.parts else DEFAULT_CONTENT_ROOT


# Keys the desktop keyboard can press on the PC (pc/native/framework_screens.cpp keeps the same names).
DESKTOP_KEYS = frozenset(('Backspace', 'Tab', 'Enter', 'Escape', 'Left', 'Up', 'Right', 'Down', 'Home', 'End',
                          'PageUp', 'PageDown', 'Insert', 'Delete', 'PrintScreen', 'Pause', 'ScrollLock', 'CapsLock',
                          'NumLock', 'Menu', 'KP_Enter', 'KP_Decimal', 'KP_Add', 'KP_Subtract', 'KP_Multiply', 'KP_Divide',
                          *('F%d' % n for n in range(1, 13)), *('KP_%d' % n for n in range(10))))
DESKTOP_MODIFIERS = ('shift', 'ctrl', 'alt', 'super')


def valid_desktop_key(body):
    """A desktop keyboard request: {'text'} to type, or {'key', 'mods'} to press a named key or one
    character with modifiers held (or only modifiers, with an empty key)."""
    if not isinstance(body, dict) or not body or set(body) - {'text', 'key', 'mods'} or ('text' in body) == ('key' in body):
        raise ValueError('Invalid desktop key')
    if 'text' in body:
        if 'mods' in body or not isinstance(body['text'], str) or not 0 < len(body['text']) <= 32:
            raise ValueError('Invalid desktop text')
        return {'text': body['text']}
    key, mods = body['key'], body.get('mods', [])
    if (not isinstance(mods, list) or len(mods) > 4 or len(set(mods)) != len(mods)
            or any(mod not in DESKTOP_MODIFIERS for mod in mods)):
        raise ValueError('Invalid desktop modifiers')
    if not isinstance(key, str) or not (key in DESKTOP_KEYS or (len(key) == 1 and key.isprintable()) or (key == '' and mods)):
        raise ValueError('Invalid desktop key')
    return {'key': key, **({'mods': mods} if mods else {})}


def save_recording_chunk(name, offset, total, data, root=None):
    """Keeps a piece of a recording from the Frame (framework/recording_copy.py) in the root's
    Recordings folder. Pieces arrive in order and resume where the PC's copy ends: a piece that
    doesn't start there writes nothing, and the reply says where to carry on. The whole file takes
    its name once every byte is there."""
    if not isinstance(name, str) or not RECORDING_NAME.fullmatch(name):
        raise ValueError('Invalid recording name')
    if type(offset) is not int or type(total) is not int or not 0 < total <= MAX_RECORDING or not 0 <= offset <= total:
        raise ValueError('Invalid recording piece')
    folder = (root or content_root()) / 'Recordings'
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    if folder.is_symlink():
        raise ValueError('The Recordings folder is a symbolic link')
    target = folder / name
    try:
        if target.stat().st_size == total:
            return {'have': total, 'done': True, 'saved': str(target)}
    except FileNotFoundError:
        pass
    part = folder / ('.' + name + '.part')
    have = part.stat().st_size if part.exists() else 0
    if have > total:
        part.unlink()
        have = 0
    if data and offset == have:
        with open(part, 'ab') as out:
            out.write(data[:total - have])
        have = part.stat().st_size
    if have < total:
        return {'have': have, 'done': False}
    stem, dot, extension = name.rpartition('.')
    for number in range(2, 100):
        if not target.exists():
            break
        target = folder / f'{stem}_{number}{dot}{extension}'
    else:
        raise ValueError('Too many recordings of that name')
    os.replace(part, target)
    return {'have': total, 'done': True, 'saved': str(target)}


def save_screenshot(name, data, root=None):
    """Keeps a screenshot from the Frame in the root's Screenshots folder. A file of that name and
    size already there is the same one sent again: nothing is written. Another of that name is kept
    beside it under a numbered name."""
    if not isinstance(name, str) or not SCREENSHOT_NAME.fullmatch(name):
        raise ValueError('Invalid screenshot name')
    folder = (root or content_root()) / 'Screenshots'
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    if folder.is_symlink():
        raise ValueError('The Screenshots folder is a symbolic link')
    stem, dot, extension = name.rpartition('.')
    target = folder / name
    for number in range(2, 100):
        try:
            if target.stat().st_size == len(data):
                return {'saved': str(target), 'new': False}
        except FileNotFoundError:
            break
        target = folder / f'{stem}_{number}{dot}{extension}'
    else:
        raise ValueError('Too many screenshots of that name')
    storage.write_bytes(target, data, mode=0o644)  # the user's own pictures
    return {'saved': str(target), 'new': True}


STEAM_ROOT = hostos.steam_root()
LOG = STEAM_ROOT / 'logs/console-linux.txt'
RULES = CONFIG / 'kwinrulesrc'
RULE = 'framework-vrmonitor-nofocus'
RULE_KEYS = {
    'Description': 'FrameWork: SteamVR Status never takes focus (avoids Steam desktop-capture restart race)',
    'wmclass': 'vrmonitor', 'wmclassmatch': '1',
    'acceptfocus': 'false', 'acceptfocusrule': '2', 'fsplevel': '4', 'fsplevelrule': '2',
}
STUCK_AFTER = 10.0       # a start that never connects for this long is stuck
ASSERT_WINDOW = 3.0      # the thread assertion right before a start marks it stuck at once
REPAIR_COOLDOWN = 60.0
STAMP = re.compile(r'^\[(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)\] (.*)$')
LOCK = threading.Lock()

# The companion's API: 'METHOD /path' -> the Service method that answers it (see Service.handle).
ROUTES = {}


def route(*keys):
    def register(answer):
        for key in keys:
            ROUTES[key] = answer
        return answer
    return register


def switch_value(body, exact=False):
    """The `enabled` of a switch's request ({'enabled': true|false}, and nothing else when `exact`)."""
    if type(body.get('enabled')) is not bool or (exact and set(body) != {'enabled'}):
        raise ValueError('enabled must be true or false')
    return body['enabled']


def stamp(text):
    try:
        return datetime.strptime(text, '%Y-%m-%d %H:%M:%S').timestamp()
    except ValueError:
        return None


class CaptureMonitor:
    """State machine over Steam's console log lines (timestamps from the log itself)."""

    def __init__(self):
        self.reset()
        self.hangs = 0
        self.last_hang = None

    def reset(self):
        self.state = 'idle'          # idle | starting | streaming | stuck
        self.since = None
        self.assert_at = None
        self.reason = ''

    def feed(self, line):
        match = STAMP.match(line)
        if not match:
            return
        at, msg = stamp(match.group(1)), match.group(2)
        if at is None:
            return
        if 'Starting SteamRT3 Steam' in msg or 'Startup - updater' in msg:  # Steam (re)started
            self.reset()
            return
        if 'Tried to create a thread that has already been created' in msg:
            self.assert_at = at
            return
        if self.state == 'stuck':
            return                               # only a Steam restart clears it
        if 'CDesktopCapturePipeWire: Start signal received.' in msg:
            self.state, self.since = 'starting', at
            if self.assert_at is not None and at - self.assert_at <= ASSERT_WINDOW:
                self._stuck(at, 'Steam could not start a new capture thread')
        elif 'CDesktopCapturePipeWire:' in msg and (
                'state changed to connecting' in msg or 'state changed to streaming' in msg):
            self.state, self.since = 'streaming', at
        elif ('Finished obtaining persistent permissions' in msg or 'Stopping capture session' in msg
              or '>>> Stopped desktop stream' in msg):
            self.state, self.since = 'idle', at

    def check(self, now):
        if self.state == 'starting' and self.since is not None and now - self.since > STUCK_AFTER:
            self._stuck(self.since, 'Desktop capture started but never connected')

    def _stuck(self, at, reason):
        self.state, self.since, self.reason = 'stuck', at, reason
        self.hangs += 1
        self.last_hang = at

    def public(self):
        return {'state': self.state, 'since': self.since, 'reason': self.reason,
                'hangs_detected': self.hangs, 'last_hang': self.last_hang}


class LogFollower:
    """Follows console-linux.txt, which Steam appends to and occasionally rotates."""

    def __init__(self, path, monitor):
        self.path, self.monitor = Path(path), monitor
        self.inode = None
        self.offset = 0
        self.partial = ''

    def poll(self):
        try:
            info = self.path.stat()
        except OSError:
            return
        if info.st_ino != self.inode or info.st_size < self.offset:
            self.inode, self.offset, self.partial = info.st_ino, 0, ''
            with LOCK:
                self.monitor.reset()
        if info.st_size == self.offset:
            return
        with self.path.open('r', encoding='utf-8', errors='replace') as stream:
            stream.seek(self.offset)
            data = stream.read(4 * 1024 * 1024)
            self.offset = stream.tell()
        lines = (self.partial + data).split('\n')
        self.partial = lines.pop()
        with LOCK:
            for line in lines:
                self.monitor.feed(line)


# ---- KDE window rule ---------------------------------------------------------------------

def read_rules(path=RULES):
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    parser.optionxform = str
    try:
        parser.read(path, encoding='utf-8')
    except (OSError, configparser.Error):
        pass
    return parser


def rule_installed(path=RULES):
    parser = read_rules(path)
    if not parser.has_section(RULE):
        return False
    order = parser.get('General', 'Order', fallback='') or parser.get('General', 'rules', fallback='')
    return RULE in order.split(',') and parser.get(RULE, 'wmclass', fallback='') == 'vrmonitor'


def set_rule(enabled, path=RULES, run=subprocess.run):
    parser = read_rules(path)
    order = [x for x in parser.get('General', 'Order', fallback='').split(',') if x and x != RULE]
    name = Path(path).name

    def kwrite(group, key, value=None):
        cmd = ['kwriteconfig6', '--file', name, '--group', group, '--key', key]
        cmd += ['--delete'] if value is None else [value]
        run(cmd, check=True, timeout=10)
    if enabled:
        for key, value in RULE_KEYS.items():
            kwrite(RULE, key, value)
        order.append(RULE)
    else:
        for key in RULE_KEYS:
            kwrite(RULE, key)
    kwrite('General', 'Order', ','.join(order))
    run(['qdbus6', 'org.kde.KWin', '/KWin', 'reconfigure'], check=False, timeout=10)
    return rule_installed(path)


# ---- Steam restart -----------------------------------------------------------------------

ARGS_FILE = STATE_DIR / 'steam_args.json'
# Units that hold only the Steam client or SteamVR: KDE's app-steam@….service, SteamVR's
# scope (app 250820), and our own relaunches. Other games' scopes are left alone. Steam
# started from a terminal shares that terminal's unit, which is never killed as a whole;
# its processes are found by executable path instead.
STEAM_UNIT = re.compile(r'^(app-steam(@[A-Za-z0-9_-]*)?\.service|app-steam-app250820-\d+\.scope|'
                        r'framework-pc-steam-\d+\.service)$')
CONTAINER = '/usr/lib/pressure-vessel/from-host/'
STARTED_AFTER = 120.0    # a relaunched Steam must be up (owning steam.pipe) within this
STEAMVR_APP = 250820
GAME_SCOPE = re.compile(r'^app-steam-app([1-9][0-9]*)-[0-9]+\.scope$')
STEAMVR_SETTLE = 10.0    # let Steam finish signing in before asking it to launch SteamVR
STEAMVR_AFTER = 60.0     # SteamVR's vrserver must be running within this, per attempt


def _pids(proc='/proc'):
    for entry in Path(proc).iterdir():
        if entry.name.isdigit():
            yield int(entry.name)


def _exe(pid, proc='/proc'):
    try:
        return os.readlink(f'{proc}/{pid}/exe')
    except OSError:
        return ''


def _unit(pid, proc='/proc'):
    try:
        cgroup = Path(f'{proc}/{pid}/cgroup').read_text()
    except OSError:
        return ''
    return cgroup.strip().rsplit('/', 1)[-1]


def steam_pids(proc='/proc'):
    """The Steam client binary itself (steamrt64/steam or ubuntu12_32/steam)."""
    found = []
    for pid in _pids(proc):
        exe = _exe(pid, proc)
        if exe.startswith(str(STEAM_ROOT) + '/') and Path(exe).name == 'steam':
            found.append(pid)
    return found


def running_games(proc='/proc', steam=STEAM_ROOT):
    """Steam game scopes safe to stop without touching Steam or SteamVR."""
    scopes = {}
    for pid in _pids(proc):
        try:
            cgroup = Path(f'{proc}/{pid}/cgroup').read_text()
        except OSError:
            continue
        unit = next((part for part in cgroup.strip().split('/') if GAME_SCOPE.fullmatch(part)), '')
        match = GAME_SCOPE.fullmatch(unit)
        if not match or int(match.group(1)) == STEAMVR_APP:
            continue
        exe = _exe(pid, proc)
        if not exe:
            continue
        entry = scopes.setdefault(unit, {'app_id': int(match.group(1)), 'scope': unit,
                                          'pids': 0, 'protected': False})
        entry['pids'] += 1
        if (Path(exe).name in ('steam', 'steamwebhelper', 'vrserver', 'vrcompositor') or
                '/SteamVR/' in exe):
            entry['protected'] = True
    games = []
    for entry in scopes.values():
        if entry['protected'] or entry['pids'] < 1:
            continue
        app_id = entry['app_id']
        name = 'Steam app ' + str(app_id)
        manifest = Path(steam) / 'steamapps' / ('appmanifest_%d.acf' % app_id)
        try:
            match = re.search(r'"name"\s+"([^"\r\n]{1,100})"', manifest.read_text('utf-8'), re.I)
            if match:
                name = match.group(1)
        except OSError:
            pass
        games.append({'app_id': app_id, 'scope': entry['scope'], 'name': name})
    return sorted(games, key=lambda game: (game['name'].lower(), game['scope']))


def steam_related(proc='/proc'):
    """Every process belonging to Steam or SteamVR: client, runtime container, SteamVR."""
    pids, units = [], set()
    runtime = str(hostos.steamvr_runtime(STEAM_ROOT)) + '/'  # in any Steam library
    for pid in _pids(proc):
        exe = _exe(pid, proc)
        unit = _unit(pid, proc)
        apps = str(STEAM_ROOT / 'steamapps') + '/'
        ours = exe.startswith(str(STEAM_ROOT) + '/') and (
            not exe.startswith(apps)) or exe.startswith((apps + 'common/SteamVR/', runtime))
        game = unit.startswith('app-steam-app') and not STEAM_UNIT.match(unit)
        if not game and (ours or exe.startswith(CONTAINER) or STEAM_UNIT.match(unit)):
            pids.append(pid)
            if STEAM_UNIT.match(unit):
                units.add(unit)
    return pids, sorted(units)


def steam_up(proc='/proc', home=HOME):
    """Steam's main process is running and owns ~/.steam/steam.pipe, as steam.sh checks."""
    try:
        pid = int((home / '.steam/steam.pid').read_text().strip())
        fds = list(Path(f'{proc}/{pid}/fd').iterdir())
    except (OSError, ValueError):
        return False
    pipe = str(home / '.steam/steam.pipe')
    for fd in fds:
        try:
            if os.readlink(fd) == pipe:
                return True
        except OSError:
            continue
    return False


def steamvr_up(proc='/proc'):
    return any(_exe(pid, proc).endswith('/SteamVR/bin/linux64/vrserver') for pid in _pids(proc))


def steam_args(proc='/proc', remembered=None):
    """The flags Steam was started with (e.g. -pipewire -vrlinkforceenable)."""
    remembered = Path(remembered or ARGS_FILE)
    for pid in steam_pids(proc):
        try:
            argv = Path(f'{proc}/{pid}/cmdline').read_bytes().split(b'\0')
        except OSError:
            continue
        args = [a.decode(errors='replace') for a in argv[1:] if a]
        args = [a for a in args if a.startswith('-') and a != '-srt-logger-opened' and len(a) < 100][:20]
        try:
            remembered.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            remembered.write_text(json.dumps(args))
        except OSError:
            pass
        return args
    # Steam already gone (crashed or closed by hand): reuse the flags it last ran with.
    try:
        args = json.loads(remembered.read_text())
        if isinstance(args, list) and all(isinstance(a, str) and a.startswith('-') for a in args):
            return args[:20]
    except (OSError, ValueError):
        pass
    return ['-pipewire']


def steam_command():
    return ['steam']


def launch_steam(args, run=subprocess.run):
    # Its own transient unit, so Steam is not tied to this service. The app-steam@
    # name is how KDE launches it too: the screen-share portal identifies Steam as
    # app "steam" from it and accepts the restore token Steam saved, so no prompt.
    run(['systemd-run', '--user', '--collect', '--quiet', '--slice=app.slice',
         '--unit', 'app-steam@%x.service' % int(time.time()), '--', 'steam', *args],
        timeout=15, check=True)


def end_game(app_id, scope, run=subprocess.run):
    # A scope contains one Steam game and its runtime. Steam, SteamVR (250820), and the
    # VR Link session live in other scopes and are never signalled here.
    run(['systemctl', '--user', 'kill', '--signal=TERM', '--kill-whom=all', scope],
        check=True, timeout=10, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


if hostos.WINDOWS:
    import steam_windows
    from steam_windows import (running_games, steam_command, steam_pids, steam_related,  # noqa: F811
                               steam_up, steamvr_up)

    def steam_args(proc=None, remembered=None):  # noqa: F811
        return steam_windows.steam_args(proc, remembered or ARGS_FILE)

    def launch_steam(args, run=None):  # noqa: F811
        steam_windows.launch(args)

    def end_game(app_id, scope, run=None):  # noqa: F811
        steam_windows.stop_game(app_id)


class Repairer:
    def __init__(self, run=subprocess.run, proc='/proc', sleep=time.sleep, clock=time.monotonic,
                 kill=os.kill, home=HOME):
        self.state = 'idle'   # idle | restarting | failed
        self.message = ''
        self.last = -REPAIR_COOLDOWN
        self.run, self.proc, self.sleep, self.clock, self.kill, self.home = run, proc, sleep, clock, kill, home

    def start(self):
        with LOCK:
            if self.state == 'restarting':
                return False
            if self.clock() - self.last < REPAIR_COOLDOWN:
                raise ValueError('Steam was restarted less than a minute ago')
            self.state, self.message, self.last = 'restarting', 'Closing Steam', self.clock()
        threading.Thread(target=self._run, daemon=True).start()
        return True

    def _say(self, message):
        with LOCK:
            self.message = message

    def _wait(self, done, seconds):
        deadline = self.clock() + seconds
        while not done() and self.clock() < deadline:
            self.sleep(0.5)
        return done()

    def _signal(self, sig):
        pids, units = steam_related(self.proc)
        if units:
            self.run(['systemctl', '--user', 'kill', '--signal=' + sig.name, *units],
                     timeout=15, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for pid in pids:
            try:
                self.kill(pid, sig)
            except OSError:
                pass

    def close(self):
        """Close Steam and SteamVR completely; raises RuntimeError if anything survives."""
        gone = lambda: not steam_related(self.proc)[0]
        if steam_pids(self.proc):
            self.run([*steam_command(), '-shutdown'], timeout=15, check=False, **hostos.NO_WINDOW,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            # A healthy client exits within seconds; a stalled one ignores -shutdown.
            self._wait(lambda: not steam_pids(self.proc), 20)
        # Whatever is left (the runtime container, SteamVR, or a stalled client) would keep
        # the relaunched Steam from starting, so stop all of it.
        self._say('Closing SteamVR and Steam runtime')
        # (Windows has no SIGKILL: its SIGTERM ends a process at once.)
        for sig, wait in ((signal.SIGTERM, 10), (getattr(signal, 'SIGKILL', signal.SIGTERM), 5)):
            if gone():
                break
            self._signal(sig)
            self._wait(gone, wait)
        if not gone():
            raise RuntimeError('Some Steam processes did not exit: ' +
                               ', '.join(Path(_exe(p, self.proc)).name or str(p) for p in steam_related(self.proc)[0][:5]))

    def start_steamvr(self):
        """Launch SteamVR through Steam so the Frame can reconnect; retry once."""
        self._say('Waiting for Steam to sign in')
        self.sleep(STEAMVR_SETTLE)
        for attempt in (1, 2):
            if steamvr_up(self.proc):
                return
            self._say('Starting SteamVR' + (' (retry)' if attempt == 2 else ''))
            # The steam command hands the URL to the running client and exits.
            self.run([*steam_command(), 'steam://rungameid/%d' % STEAMVR_APP], timeout=30, check=False, **hostos.NO_WINDOW,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if self._wait(lambda: steamvr_up(self.proc), STEAMVR_AFTER):
                return
        raise RuntimeError('Steam restarted, but SteamVR did not start; launch SteamVR from the PC')

    def _run(self):
        try:
            args = steam_args(self.proc)
            self.close()
            self._say('Starting Steam')
            launch_steam(args, self.run)
            self._say('Waiting for Steam to start')
            if not self._wait(lambda: steam_up(self.proc, self.home), STARTED_AFTER):
                raise RuntimeError('Steam did not start again; start it from the PC')
            self.start_steamvr()
            with LOCK:
                self.state, self.message = 'idle', 'Steam and SteamVR restarted'
        except (OSError, subprocess.SubprocessError, RuntimeError) as exc:
            with LOCK:
                self.state, self.message = 'failed', str(exc)[:200]


# ---- Screen-share prompt -----------------------------------------------------------------
# Steam saves the desktop-capture portal's restore token in localconfig.vdf and presents it
# on the next start. The portal accepts it only from the app id that created it, and that id
# comes from how Steam was launched: "steam" from KDE's menu or autostart, "" from a
# terminal or a plain service. A launch the other way asks again which screen to share. The
# saved grant is therefore kept valid for both ids; tokens are single use, so each new one
# Steam saves is covered as it appears.

PORTAL = ['gdbus', 'call', '--session', '--dest', 'org.freedesktop.impl.portal.PermissionStore',
          '--object-path', '/org/freedesktop/impl/portal/PermissionStore', '--method']
SHARE_APPS = ('steam', '')
RESTORE_TOKEN = re.compile(r'"DesktopCaptureRestoreToken"\s+"([A-Za-z0-9_-]{8,64})"')
GRANTED = re.compile(r"'([^']*)': \[[^\]]*'yes'")


def saved_share_tokens(steam=None):
    tokens = []
    for config in sorted(Path(steam or STEAM_ROOT).glob('userdata/*/config/localconfig.vdf')):
        try:
            text = config.read_text(errors='replace')
        except OSError:
            continue
        tokens += [t for t in RESTORE_TOKEN.findall(text) if t not in tokens]
    return tokens


def granted_apps(token, run=subprocess.run):
    """Apps the portal will restore `token` for, or None if the portal has no such grant."""
    try:
        out = run([*PORTAL, 'org.freedesktop.impl.portal.PermissionStore.Lookup', 'screencast', token],
                  capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    if out.returncode != 0 or not out.stdout.startswith('({'):
        return None
    return set(GRANTED.findall(out.stdout.split('}', 1)[0]))


def keep_share_grants(steam=None, run=subprocess.run):
    """Grant Steam's saved screen-share token to both app ids; True if it is covered."""
    covered = False
    for token in saved_share_tokens(steam):
        apps = granted_apps(token, run)
        if apps is None:
            continue  # stale token: Steam asks once and saves a new one
        for app in SHARE_APPS:
            if app not in apps:
                run([*PORTAL, 'org.freedesktop.impl.portal.PermissionStore.SetPermission',
                     'screencast', 'false', token, app, "['yes']"],
                    capture_output=True, timeout=5, check=False)
        covered = covered or (granted_apps(token, run) or set()) >= set(SHARE_APPS)
    return covered


# ---- SteamVR settings ------------------------------------------------------------------
# VR Link's settings live in the PC's SteamVR: Multi-Link Streaming, the foveated area,
# sharpening before encoding, and sharing eye/face tracking with other PC apps. They are
# changed through OpenVR's settings interface (framework/vrsettings.py, installed next to
# this file) so the running vrserver applies and saves them, never by editing its files.
# Status polls read them from SteamVR's settings files instead of connecting: every OpenVR
# client that disconnects makes VR Link tear down its swap textures, which faulted the GPU
# mid-game on 2026-11-13. Writes and the device list share vrsettings' one held connection.

# name: (section, key, kind, default, low, high)
PC_SETTINGS = {
    'multilink': ('driver_vrlink', 'allowMultipleLinks', 'bool', True, None, None),
    'foveated_angle': ('steamvr', 'preferredFoveatedAngle', 'int', 0, -20, 20),
    'encode_sharpening': ('driver_vrlink', 'useSharpening', 'bool', True, None, None),
    'encode_sharpening_strength': ('driver_vrlink', 'sharpeningStrength', 'float', 0.45, 0.0, 1.0),
    'share_eye_tracking': ('driver_vrlink', 'shareEyeTrackingData', 'bool', False, None, None),
    'osc': ('driver_vrlink', 'useOSC', 'bool', False, None, None),
    'osc_face': ('driver_vrlink', 'useOSCFace', 'bool', False, None, None),
    # The PC compositor's floor reflections: their mesh rebuild asserts "Vulkan transfer ring buffer
    # overflow" and aborts vrcompositor on Linux (SteamVR-for-Linux #1006). Shown as "Disable".
    'floor_reflections': ('dashboard', 'enableLTCReflections', 'bool', True, None, None),
}
if hostos.WINDOWS:
    # Mirror Audio: SteamVR plays the headset's sound on the device chosen in its Audio settings as well
    # (the headset keeps playing it).
    # (On Linux the companion mirrors it itself: audio_mirror.py.)
    PC_SETTINGS['audio_mirror'] = ('audio', 'enablePlaybackMirror', 'bool', False, None, None)
AUDIO_MIRROR_EVERY = 3.0  # seconds between checks that the Linux loopback matches the choice
VR_CACHE = 15.0
VR_PENDING = 30.0  # a value just written wins over the settings file until vrserver has saved it
TRACKED_CACHE = 5.0


# ---- HTTP API ----------------------------------------------------------------------------

def load_token():
    STATE_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not TOKEN_FILE.exists():
        storage.write_text(TOKEN_FILE, secrets.token_urlsafe(32) + '\n')
    return TOKEN_FILE.read_text().strip()


def ensure_tls(cert=None, key=None):
    """This PC's own certificate (made once); False if there is none."""
    cert, key = Path(cert or TLS_CERT), Path(key or TLS_KEY)
    if cert.is_file() and key.is_file():
        return True
    try:
        cert_text, key_text = selfsigned.generate()
        storage.write_text(key, key_text)
        storage.write_text(cert, cert_text)
        return True
    except OSError:
        return False


def fingerprint(cert=None):
    """SHA-256 of the certificate (DER), as the Frame pins it; None without one."""
    try:
        return hashlib.sha256(ssl.PEM_cert_to_DER_cert(Path(cert or TLS_CERT).read_text())).hexdigest()
    except (OSError, ValueError):
        return None


def tls_context(cert=None, key=None):
    if not ensure_tls(cert, key):
        return None
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(str(cert or TLS_CERT), str(key or TLS_KEY))
    return context


def write_pairing(token, path=None, cert=None):
    """What the Frame needs (sent to it over SSH): the token, the port and the certificate's fingerprint."""
    path = Path(path or PAIRING_FILE)
    pairing = {'token': token, 'port': PORT}
    pin = fingerprint(cert)
    if pin:
        pairing['fingerprint'] = pin
    storage.write_json(path, pairing)
    return pairing


def is_loopback(address):
    try:
        return ipaddress.ip_address(address).is_loopback
    except ValueError:
        return False


AUTO_REPAIR_FILE = STATE_DIR / 'auto_repair.json'
AUTO_STUCK_FOR = 20.0       # seconds a capture stays stuck before an automatic restart
AUTO_COOLDOWN = 30 * 60.0   # between automatic restarts
AUTO_PER_DAY = 3
AUTO_CHECK_AFTER = 180.0    # when a restart is judged: did it clear the stuck capture?
AUTO_HISTORY = 20


class AutoRepair:
    """Opt-in: restarts Steam when desktop capture is stuck, but never while a game runs, at most
    AUTO_PER_DAY times a day and AUTO_COOLDOWN apart, then checks that it helped. Every decision
    is kept in a short history the user can read."""

    def __init__(self, path=None, games=None):
        self.path = Path(path or AUTO_REPAIR_FILE)
        self.games = games or running_games
        saved = storage.read_json(self.path, {}, dict)
        self.enabled = saved.get('enabled') is True
        history = saved.get('history')
        self.history = [h for h in history if isinstance(h, dict)][-AUTO_HISTORY:] if isinstance(history, list) else []
        self.noted = None  # the stuck episode (its time) already skipped or acted on

    def save(self):
        try:
            storage.write_json(self.path, {'enabled': self.enabled, 'history': self.history[-AUTO_HISTORY:]})
        except OSError:
            pass

    def public(self):
        return {'enabled': self.enabled, 'history': self.history[-AUTO_HISTORY:]}

    def set_enabled(self, enabled):
        if not isinstance(enabled, bool):
            raise ValueError('enabled must be true or false')
        self.enabled = enabled
        self.save()

    def _record(self, now, action, detail, result=None):
        self.history.append({'at': now, 'action': action, 'detail': detail, 'result': result})
        self.history = self.history[-AUTO_HISTORY:]
        self.save()

    def step(self, monitor, repairer, steam_running, now):
        for entry in self.history:  # judge a restart once Steam has had time to come back
            if entry.get('result') == 'pending' and now - entry['at'] >= AUTO_CHECK_AFTER:
                fixed = monitor.state != 'stuck' and repairer.state != 'failed' and steam_running()
                entry['result'] = 'fixed' if fixed else 'not fixed'
                self.save()
        if not self.enabled or monitor.state != 'stuck' or repairer.state == 'restarting':
            return None
        episode = monitor.last_hang
        if episode == self.noted or (monitor.since is not None and now - monitor.since < AUTO_STUCK_FOR):
            return None
        restarts = [h['at'] for h in self.history if h.get('action') == 'restart' and now - h['at'] < 86400]
        if restarts and now - max(restarts) < AUTO_COOLDOWN:
            return None  # checked again once the cooldown is over
        self.noted = episode
        games = self.games()
        if games:
            self._record(now, 'skipped', 'a game is running (' + str(games[0].get('name', 'game'))[:40] + ')')
            return 'skipped'
        if len(restarts) >= AUTO_PER_DAY:
            self._record(now, 'skipped', f'already restarted {AUTO_PER_DAY} times today')
            return 'skipped'
        try:
            repairer.start()
        except ValueError as exc:
            self._record(now, 'skipped', str(exc))
            return 'skipped'
        self._record(now, 'restart', monitor.reason or 'desktop capture stuck', 'pending')
        return 'restart'


class Service:
    def __init__(self, token, log=LOG, rules=RULES, state=STATE_DIR):
        self.token = token
        self.monitor = CaptureMonitor()
        self.follower = LogFollower(log, self.monitor)
        self.repairer = Repairer()
        self.auto = AutoRepair()
        self.rules = rules
        self.steam, self.run = STEAM_ROOT, subprocess.run
        self.share_stamps, self.share_remembered = None, False
        self.vr = vrsettings.Catalog(PC_SETTINGS, saved=self.saved_vr_settings)
        self.vr_up = steamvr_up
        self.held = vrsettings.Held(self.vr, Path(state) / 'vr_held.json', up=lambda: self.vr_up())
        self.vr_cache = (-VR_CACHE, None)
        self.vr_pending = {}  # name: (value, monotonic time written)
        self.monitor_budget_saved = None
        self.monitor_startup_at = 0.
        self.monitor_capacity = None
        self.monitor_capacity_at = 0.
        self.monitor_links = []
        self.monitor_links_at = 0.
        self.tracked_cache = (-TRACKED_CACHE, [])
        self.audio_mirror = None if hostos.WINDOWS else audio_mirror.AudioMirror(Path(state) / 'audio_mirror.json')
        self.audio_mirror_at = 0.
        self.keys = key_passthrough.KeyPassthrough(Path(state) / 'keyboard.json') if key_passthrough else None
        # A text field focused here while the keyboard is the Frame's opens its keyboard typing here.
        self.text_fields = text_fields.TextFields(state, self.keys.text_field) if self.keys else None

    def keyboard_status(self):
        """Keyboard to Frame: this PC's keyboard typing on the Frame while streaming, switched from the headset."""
        if self.keys is None:
            return {'available': False, 'enabled': False, 'on': False, 'hotkey': '', 'listening': False,
                    'keyboards': 0, 'reason': 'Keyboard to Frame is for Linux PCs for now'}
        return {**self.keys.public(), 'text_fields': self.text_fields.public()}

    def audio_mirror_status(self):
        """Mirror Audio: {'on', 'active', 'speakers', 'reason'}, and on Linux the Mirror Device: 'device'
        (its output name, '' Automatic) and 'devices' ([{'name', 'label'}])."""
        if self.audio_mirror is not None:
            return self.audio_mirror.public()
        on = (self.vr_settings().get('values') or {}).get('audio_mirror') is True
        return {'on': on, 'active': on and steamvr_up(), 'speakers': None,
                'reason': "Plays in the headset and on the mirror device chosen in SteamVR's Audio settings"}

    def set_audio_mirror(self, body):
        """{'enabled': bool} switches Mirror Audio; {'device': name or ''} chooses the Mirror Device (Linux)."""
        if isinstance(body, dict) and set(body) == {'device'}:
            if self.audio_mirror is None:
                raise ValueError("Choose the mirror device in SteamVR's Audio settings")
            return self.audio_mirror.set_device(body['device'])
        if not isinstance(body, dict) or set(body) != {'enabled'} or type(body['enabled']) is not bool:
            raise ValueError('Invalid Mirror Audio switch')
        if self.audio_mirror is not None:
            return self.audio_mirror.set(body['enabled'])
        self.set_vr_setting('audio_mirror', body['enabled'])
        return self.audio_mirror_status()

    def screens_report(self, budget=False):
        """Monitors' settings and live state; with the helper not running, also what its list shows
        then (screensctl.closed_workspace): this PC's displays and the virtual monitors to be made."""
        settings, live = screensctl.read_config(), screensctl.resolution_status(screensctl.status())
        live = {**live, 'platform': 'windows' if hostos.WINDOWS else 'linux',
                'steamvr_running': bool(live.get('connected') or self.vr_up())}
        report = {'settings': settings, 'status': live, 'links': screensctl.saved_links()}
        if budget:
            report['budget'] = self.monitor_budget()
        report['closed'] = None if live.get('connected') else screensctl.closed_workspace(settings)
        return report

    def monitor_budget(self):
        capacity = self.monitor_capacity if time.time() - self.monitor_capacity_at <= 15 else None
        return stream_budget.describe(capacity, self.monitor_links, self.monitor_links_at)

    def save_monitor_budget(self):
        report = self.monitor_budget()
        if report != self.monitor_budget_saved:
            screensctl.atomic_json(screensctl.state_dir() / 'screens_transport.json', report)
            self.monitor_budget_saved = report

    def update_monitor_budget(self):
        if not screensctl.read_config()['enabled']:
            return
        # Every 5 s at most: finding SteamVR scans every process (about 1 ms; this loop runs at 2 Hz).
        if time.time() - self.monitor_capacity_at >= 5:
            self.monitor_capacity_at = time.time()
            if self.vr_up():
                try:
                    self.monitor_capacity = asyncio.run(asyncio.wait_for(stream_budget.read_capacity(), 1.5))
                except (OSError, ValueError, RuntimeError, TimeoutError, ConnectionError):
                    self.monitor_capacity = None
                self.monitor_capacity_at = time.time()
        self.save_monitor_budget()

    def status(self):
        with LOCK:
            capture = self.monitor.public()
            repair = {'state': self.repairer.state, 'message': self.repairer.message}
            auto = self.auto.public()
        return {'version': VERSION, 'platform': 'windows' if hostos.WINDOWS else 'linux', 'capture': capture, 'repair': repair, 'auto_repair': auto,
                'prevention': {'installed': rule_installed(self.rules)},
                'share_prompt': {'remembered': self.share_remembered},
                'vr': self.vr_settings(),
                'steam': {'running': bool(steam_pids())},
                'steamvr': {'running': steamvr_up()},
                'games': running_games(),
                'audio_mirror': self.audio_mirror_status(),
                'keyboard': self.keyboard_status()}

    def saved_vr_settings(self, ops):
        """VR Link settings as SteamVR has saved them, running or not; no OpenVR client connects for this."""
        user, runtime = self.steam / 'config' / 'steamvr.vrsettings', hostos.steamvr_runtime(self.steam)
        if not user.is_file() and not runtime.is_dir():
            raise RuntimeError('SteamVR is not installed')
        return vrsettings.read_saved(ops, str(user), str(runtime))

    def vr_settings(self):
        """{'values': {name: value}} or {'values': None, 'reason': ...}; cached between Frame polls.
        Settings held until SteamVR runs read as they will be, and are named in `held`."""
        at, value = self.vr_cache
        if value is None or time.monotonic() - at > VR_CACHE:
            try:
                values = self.vr.read()
            except RuntimeError as exc:
                value = {'values': None, 'reason': str(exc)}
            else:
                now = time.monotonic()
                for name, (wrote, when) in list(self.vr_pending.items()):
                    if values.get(name) == wrote or now - when > VR_PENDING:
                        self.vr_pending.pop(name, None)
                    else:
                        values[name] = wrote
                held = self.held.values
                value = {'values': {**values, **held}, 'held': sorted(held)}
            self.vr_cache = (time.monotonic(), value)
        return value

    def vr_devices(self):
        """SteamVR's tracked devices on this PC (headset, controllers, trackers, base stations)."""
        at, devices = self.tracked_cache
        if time.monotonic() - at > TRACKED_CACHE:
            try:
                devices = vrsettings.tracked() if self.vr_up() else []
            except RuntimeError:
                devices = []
            self.tracked_cache = (time.monotonic(), devices)
        return {'devices': devices}

    def set_vr_setting(self, name, value):
        """Takes effect now, or once SteamVR runs (it is kept until then)."""
        try:
            written, held = self.held.write(name, value)
        except RuntimeError as exc:
            raise ValueError(str(exc))
        if written is not None and not held:
            self.vr_pending[name] = (written, time.monotonic())
        self.vr_cache = (-VR_CACHE, None)
        return self.status()

    def stop_game(self, app_id, scope):
        if (isinstance(app_id, bool) or not isinstance(app_id, int) or app_id == STEAMVR_APP or
                not isinstance(scope, str) or not GAME_SCOPE.fullmatch(scope)):
            raise ValueError('Invalid game identity')
        if not any(game['app_id'] == app_id and game['scope'] == scope for game in running_games()):
            raise ValueError('That game is no longer running in a verified Steam game scope')
        end_game(app_id, scope, self.run)
        return self.status()

    # ---- requests (from the Frame, and from the window on this PC) ---------------------------
    def handle(self, method, path, body):
        """The answer to one request: `body` is the JSON object sent ({} for GET). LookupError for
        an unknown route, ValueError (or OSError) for a request that cannot be carried out."""
        answer = ROUTES.get(f'{method} {path}')
        if answer is None:
            raise LookupError('Not found')
        return answer(self, body)

    @route('GET /status')
    def _status(self, _body):
        return self.status()

    @route('GET /vr-devices')
    def _vr_devices(self, _body):
        return self.vr_devices()

    @route('POST /vr-setting')
    def _vr_setting(self, body):
        return self.set_vr_setting(body.get('name'), body.get('value'))

    @route('POST /multilink')  # Frames before 1.0.15 (later ones use /vr-setting)
    def _multilink(self, body):
        return self.set_vr_setting('multilink', switch_value(body))

    @route('POST /prevention')
    def _prevention(self, body):
        enabled = switch_value(body)
        if hostos.WINDOWS:
            raise ValueError('Capture Protection is for KDE Plasma on Linux')
        set_rule(enabled, self.rules)
        return self.status()

    @route('POST /auto-repair')
    def _auto_repair(self, body):
        with LOCK:
            self.auto.set_enabled(body.get('enabled'))
        return self.status()

    @route('POST /repair')
    def _repair(self, body):
        if body.get('confirm') is not True:
            raise ValueError('Restarting Steam needs confirmation')
        self.repairer.start()
        return self.status()

    @route('POST /stop-game')
    def _stop_game(self, body):
        if body.get('confirm') is not True:
            raise ValueError('Stopping a PC game needs confirmation')
        return self.stop_game(body.get('app_id'), body.get('scope'))

    @route('POST /audio-mirror')
    def _audio_mirror(self, body):
        return self.set_audio_mirror(body)

    # Keyboard to Frame (pc/key_passthrough.py): the Frame's long poll, its switch, the window's settings.
    def _keys(self):
        if self.keys is None:
            raise ValueError(self.keyboard_status()['reason'])
        return self.keys

    @route('POST /keyboard/events')
    def _keyboard_events(self, body):
        if not {'after', 'on', 'wait'} <= set(body) <= {'after', 'on', 'wait', 'field'}:
            raise ValueError('Invalid keyboard request')
        return self._keys().events(body['after'], body['on'], body['wait'], body.get('field'))

    @route('POST /keyboard/switch')  # from the headset: a controller or a Bracer button
    def _keyboard_switch(self, body):
        if set(body) != {'on'}:
            raise ValueError('Invalid keyboard switch')
        return self._keys().switch(body['on'])

    @route('POST /keyboard/settings')
    def _keyboard_settings(self, body):
        status = self._keys().configure(body)
        self.text_fields.chromium_apps(status['enabled'])
        return self.keyboard_status()

    # Monitors (screensctl.py talks to the native helper; nothing here connects to OpenVR).
    @route('GET /screens')
    def _screens(self, _body):
        return screensctl.status()  # from the helper's private socket only, no process launched

    @route('GET /screens/controls')
    def _screens_controls(self, _body):
        return self.screens_report(budget=True)

    @route('POST /screens/control')
    def _screens_control(self, body):
        if set(body) - {'action', 'screen', 'value', 'settings'} or body.get('action') not in screen_docking.SCREEN_ACTIONS:
            raise ValueError('Invalid monitor control')
        screensctl.configure(body['action'], screen=body.get('screen'), value=body.get('value'),
                             settings=body.get('settings'))
        return self.screens_report()

    @route('POST /screens/keyboard')
    def _screens_keyboard(self, body):
        return screensctl.request({'action': 'keyboard', **valid_desktop_key(body)})

    @route('POST /screens/theme')
    def _screens_theme(self, body):
        return screensctl.set_theme(body)

    @route('GET /screens/transport')
    def _screens_transport(self, _body):
        return self.monitor_budget()

    @route('POST /screens/transport')
    def _set_screens_transport(self, body):
        self.monitor_links = stream_budget.clean_links(body)
        self.monitor_links_at = time.time()
        self.save_monitor_budget()
        return self.monitor_budget()

    @route('GET /screens/service')
    def _screens_service(self, _body):
        return {**screensctl.service_status(), 'autostart': screensctl.monitor_startup(HERE)}

    @route('POST /screens/service')
    def _set_screens_service(self, body):
        enabled = switch_value(body, exact=True)
        with screensctl.STARTUP_LOCK:
            service = screensctl.set_service_enabled(enabled)
            startup = screensctl.monitor_startup(HERE, enabled)
        return {**service, 'autostart': startup}

    @route('POST /screens/startup')
    def _screens_startup(self, body):
        return screensctl.monitor_startup(HERE, switch_value(body, exact=True))

    @route('GET /screens/docking')
    def _screens_docking(self, _body):
        return self._docking_report(screensctl.status())

    @route('POST /screens/docking')
    def _set_screens_docking(self, body):
        return self._docking_report(
            screensctl.request({'action': 'attachments', **screen_docking.validate_attachments(body)}))

    @staticmethod
    def _docking_report(report):
        if not report.get('connected') or not isinstance(report.get('docking'), dict):
            return {'available': False, 'snapshot': None, 'frame_attachment_ready': False,
                    'reason': 'Monitor geometry is unavailable; the updated helper starts on the next SteamVR session'}
        snapshot = screen_docking.validate_snapshot(report['docking'])
        return {'available': bool(snapshot['targets']), 'snapshot': snapshot, 'frame_attachment_ready': False,
                'framework_request': report.get('framework_request'), 'screen_ids': report.get('screen_ids'),
                'input_clock_ms': report.get('controller_input', {}).get('clock_ms'),
                'tracking': report.get('tracking'), 'features': report.get('features', {}),
                'streaming': report.get('streaming', True),
                'reason': 'PC-space geometry only; a session-bound PC-to-Frame mapping is required before Frame attachment'}

    def check_share_grants(self):
        """Re-check whenever Steam rewrites its config (a new token after each start)."""
        stamps = []
        for config in Path(self.steam).glob('userdata/*/config/localconfig.vdf'):
            try:
                stamps.append((str(config), config.stat().st_mtime_ns))
            except OSError:
                pass
        if stamps != self.share_stamps:
            self.share_stamps = stamps
            self.share_remembered = keep_share_grants(self.steam, self.run)

    def apply_held(self):
        """Settings chosen while SteamVR was closed, once it runs."""
        for name, value in self.held.apply().items():
            if value is not None:
                self.vr_pending[name] = (value, time.monotonic())
            self.vr_cache = (-VR_CACHE, None)

    def keys_loop(self, stop):
        # Its own thread: it waits on the keyboards. Stopping gives back any keyboard it holds.
        self.text_fields.chromium_apps(self.keys.enabled)  # the login environment follows the PC App's switch
        try:
            while not stop.is_set():
                self.keys.step()
                self.text_fields.want(self.keys.watching_fields())
        finally:
            self.text_fields.close()
            self.keys.close()

    def held_loop(self, stop):
        # Its own thread: the first write of a SteamVR session waits for the helper to connect.
        while not stop.wait(5):
            self.apply_held()

    def loop(self, stop):
        while not stop.is_set():
            if not hostos.WINDOWS:  # Steam's PipeWire capture and the screen-share portal
                self.check_share_grants()
                self.follower.poll()
            if self.audio_mirror is not None and time.monotonic() - self.audio_mirror_at >= AUDIO_MIRROR_EVERY:
                self.audio_mirror_at = time.monotonic()
                self.audio_mirror.sync()
            if time.monotonic() - self.monitor_startup_at >= 5:
                self.monitor_startup_at = time.monotonic()
                screensctl.follow_service(Path(__file__).resolve().parent)
            try:
                self.update_monitor_budget()
            except (OSError, ValueError):
                pass
            with LOCK:
                now = time.time()
                self.monitor.check(now)
            # Outside the lock: a restart takes it itself (Repairer.start).
            self.auto.step(self.monitor, self.repairer, lambda: bool(steam_pids()), now)
            stop.wait(0.5)


def make_handler(service, tls=None):
    """With `tls`, the network gets TLS only; plain HTTP is answered only from this PC."""
    class Handler(BaseHTTPRequestHandler):
        server_version = 'FrameWorkPC/' + VERSION
        # HTTP/1.1 keeps a connection open between requests: the Frame asks every few seconds, and
        # a new TLS connection each time was most of the link's idle cost. An idle connection
        # closes after `timeout` seconds (the Frame stops reusing its own sooner).
        protocol_version = 'HTTP/1.1'
        timeout = 15
        refused = None

        def log_message(self, *args):
            pass

        def setup(self):
            if tls is not None:
                self.request.settimeout(self.timeout)
                try:
                    first = self.request.recv(1, socket.MSG_PEEK)
                except OSError:
                    first = b''
                if first == b'\x16':  # a TLS handshake
                    try:
                        self.request = tls.wrap_socket(self.request, server_side=True)
                    except (OSError, ssl.SSLError):
                        self.refused = 'handshake'
                elif not is_loopback(self.client_address[0]):
                    self.refused = 'plain'
            super().setup()

        def handle(self):
            if self.refused == 'handshake':
                self.close_connection = True
                return
            try:
                super().handle()
            except OSError:  # the client went away (a Frame that rejected the certificate closes at once)
                self.close_connection = True

        def finish(self):
            try:
                super().finish()
            except OSError:
                pass
            # The server closes the socket it accepted; a TLS wrapper around it is closed here.
            if isinstance(self.request, ssl.SSLSocket):
                self.request.close()

        def _reply(self, code, payload):
            data = json.dumps(payload).encode()
            self.send_response(code)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(data)))
            if code >= 400:
                # An unread request body may still be on the connection: end it.
                self.send_header('Connection', 'close')
            self.end_headers()
            self.wfile.write(data)

        def _serve(self, method):
            if self.refused == 'plain':
                # An older pairing without the certificate: the Frame must be paired again.
                return self._reply(426, {'error': 'The PC companion needs an encrypted connection: pair the '
                                                  'Frame again from FrameWork PC'})
            supplied = self.headers.get('Authorization', '').removeprefix('Bearer ').strip()
            if not hmac.compare_digest(supplied.encode(), service.token.encode()):
                return self._reply(401, {'error': 'Not paired'})
            body = {}
            if method == 'POST' and self.path == '/recordings':
                # A piece of a recording from the Frame (framework/recording_copy.py), as raw bytes.
                length = int(self.headers.get('Content-Length') or 0)
                if not 0 <= length <= MAX_RECORDING_CHUNK:
                    return self._reply(413, {'error': 'Recording piece too large'})
                data = self.rfile.read(length) if length else b''
                if len(data) != length:
                    return self._reply(400, {'error': 'Incomplete recording piece'})
                try:
                    offset = int(self.headers.get('X-FrameWork-Offset', ''))
                    total = int(self.headers.get('X-FrameWork-Total', ''))
                    return self._reply(200, save_recording_chunk(self.headers.get('X-FrameWork-Name', ''), offset,
                                                                 total, data))
                except (ValueError, OSError) as exc:
                    return self._reply(400, {'error': str(exc)[:200]})
            if method == 'POST' and self.path == '/screenshots':
                # A screenshot from the Frame (framework/screenshot_copy.py), as raw bytes.
                length = int(self.headers.get('Content-Length') or 0)
                if not 0 < length <= MAX_SCREENSHOT:
                    return self._reply(413, {'error': 'Screenshot too large'})
                data = self.rfile.read(length)
                if len(data) != length:
                    return self._reply(400, {'error': 'Incomplete screenshot'})
                try:
                    return self._reply(200, save_screenshot(self.headers.get('X-FrameWork-Name', ''), data))
                except (ValueError, OSError) as exc:
                    return self._reply(400, {'error': str(exc)[:200]})
            if method == 'POST':
                length = int(self.headers.get('Content-Length') or 0)
                if length > 4096:
                    return self._reply(413, {'error': 'Request too large'})
                try:
                    body = json.loads(self.rfile.read(length) or b'{}')
                except ValueError:
                    return self._reply(400, {'error': 'Invalid JSON'})
                if not isinstance(body, dict):
                    return self._reply(400, {'error': 'Invalid request'})
            try:
                return self._reply(200, service.handle(method, self.path, body))
            except LookupError:
                return self._reply(404, {'error': 'Not found'})
            except (ValueError, OSError, subprocess.SubprocessError) as exc:
                return self._reply(400, {'error': str(exc)[:200]})

        def do_GET(self):
            self._serve('GET')

        def do_POST(self):
            self._serve('POST')
    return Handler


class Server(ThreadingHTTPServer):
    # On Windows reusing an address lets a second program take the same port.
    allow_reuse_address = not hostos.WINDOWS


def main():
    token = load_token()
    tls = tls_context()
    write_pairing(token)
    if '--pairing' in sys.argv[1:]:
        return
    if tls is None:
        print('FrameWork PC: no certificate could be written, so only this PC is answered', file=sys.stderr)
    service = Service(token)
    stop = threading.Event()
    threading.Thread(target=service.loop, args=(stop,), daemon=True).start()
    threading.Thread(target=service.held_loop, args=(stop,), daemon=True).start()
    if service.keys is not None:
        threading.Thread(target=service.keys_loop, args=(stop,), daemon=True).start()
    server = Server(('0.0.0.0', PORT), make_handler(service, tls))
    signal.signal(signal.SIGTERM, lambda *_: threading.Thread(target=server.shutdown).start())
    try:
        server.serve_forever()
    finally:
        stop.set()


if __name__ == '__main__':
    main()
