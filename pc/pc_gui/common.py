"""Paths, settings and pure helpers shared by the PC app."""
import json
import os
import re
import shutil
import time
import uuid
import zipfile
from datetime import datetime
from pathlib import Path
import hostos
from customization import CLASSIC_COLORS, THEMES, theme_colors
from desktop_utilities import DEFAULT_CONTENT_ROOT, content_folders
from frame_install import SOURCE_VERSION, version_tuple


HERE = Path(__file__).resolve().parent.parent  # the folder holding framework_gui.py


STATE_DIR = hostos.config_home() / 'framework-pc'


TOKEN_FILE = STATE_DIR / 'token'


GUI_FILE = STATE_DIR / 'gui.json'


ICON = HERE / 'framework.svg' if (HERE / 'framework.svg').exists() else HERE.parent / 'native/framework.svg'


ICON_TEMPLATE = HERE / 'framework-template.svg' if (HERE / 'framework-template.svg').exists() else HERE.parent / 'native/framework.svg'


# The modules' rail icons (modules/dock_folders/icons), installed beside the app as module-icons/.
MODULE_ICON_DIR = (HERE / 'module-icons' if (HERE / 'module-icons').is_dir() else
                   HERE.parent / 'modules/dock_folders/icons')


HOST = re.compile(r'^[A-Za-z_][A-Za-z0-9_.-]*@[A-Za-z0-9][A-Za-z0-9_.-]{0,126}$')


DEFAULT_HOST = 'steamos@frame'


FRAME_RPC_COMMAND = '/usr/bin/python3 /home/steamos/.local/share/framework/current/frameworkctl.py rpc'


FRAME_UTILITY_COMMAND = '/usr/bin/python3 /home/steamos/.local/share/framework/current/frameworkctl.py utility --kind '


MAX_TRANSFER_FILE = 2 * 1024 * 1024 * 1024


PORT = 47621


INSTALL_BUNDLE = HERE / 'frame-install.tar.gz'


def ssh_shared_options():
    """Reuse one SSH connection to the Frame for every request.

    The app asks the Frame for its state every few seconds. A new connection each time meant
    a multicast name lookup (LLMNR/mDNS) on every network link, including the Steam Frame
    Wireless Adapter's, and a full key exchange on the headset. A shared connection sends
    neither: requests travel as channels of one idle TCP connection.
    """
    if hostos.WINDOWS:
        return []  # (its OpenSSH cannot share a connection; the requests use FrameLink's own)
    cache = hostos.cache_dir()
    try:
        cache.mkdir(mode=0o700, parents=True, exist_ok=True)
        os.chmod(cache, 0o700)
    except OSError:
        return []
    return ['-o', 'ControlMaster=auto', '-o', 'ControlPath=' + str(cache / 'ssh-%C'),
            '-o', 'ControlPersist=900', '-o', 'ServerAliveInterval=30']


SSH_SHARED = ssh_shared_options()


# The key the guided connection made (first_contact.py); a user's own keys and ssh_config work as before.
SSH_KEY_FILE = STATE_DIR / 'ssh/framework_rsa'
SSH_KEY = []


def use_ssh_key():
    """Every ssh and scp from now on offers the app's own key (the lists are shared, so extended)."""
    if SSH_KEY_FILE.is_file() and not SSH_KEY:
        SSH_KEY.extend(['-i', str(SSH_KEY_FILE)])
        SSH_SHARED.extend(SSH_KEY)


use_ssh_key()


# Seconds between Frame state checks while the window is hidden in the tray.
BACKGROUND_POLL_SECONDS = 30


# This app's settings files that a backup holds (never the pairing token).
PC_BACKUP_FILES = ('gui.json', 'steam_args.json')


SPLASH_NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,120}\.[Pp][Nn][Gg]')


# Labelled readings per widget: (key, caption, has a meter).
# Each widget's readings; its switches, pickers and buttons are built with it (dashboard.py).
DASHBOARD_READINGS = {
    'diagnostics': (('battery', 'Battery', True), ('cpu', 'CPU', True), ('gpu', 'GPU', True),
                    ('memory', 'RAM', True), ('system_disk', 'System Disk', True),
                    ('user_disk', 'User Disk', True), ('cpu_temp', 'CPU °C', True),
                    ('gpu_temp', 'GPU °C', True), ('fan', 'Fan', True)),
    'controls': (('calibrated', 'Calibrated', False), ('last', 'Last action', False)),
    'capture': (('last', 'Last recording', False),),
}


# A divider goes above these readings: Diagnostics' load, storage and temperature groups.
DASHBOARD_BREAKS = {'diagnostics': ('system_disk', 'cpu_temp')}


# Connections and Desktop Capture were fixed cards before dashboard layout version 2; they are
# widgets like the rest now, on the Dashboard by default and removable.
DASHBOARD_DEFAULTS = ('connections', 'desktop_capture')


DASHBOARD_VERSION = 2
DASHBOARD_GRID_PITCH = 8
DASHBOARD_LEGACY_GRID_PITCH = 56


DASHBOARD_MODULES = {'connections': ('Connections', 'settings'), 'desktop_capture': ('Desktop Capture', 'settings'),
                     'cooling': ('Cooling', 'cooling'),
                     'diagnostics': ('Diagnostics', 'diagnostics'), 'devices': ('Devices', 'devices'),
                     'controls': ('Controls', 'controls'),
                     'customization': ('Customization', 'customization'), 'capture': ('Capture', 'capture'),
                     'playspaces': ('Playspaces', 'playspaces'),
                     'clipboard': ('Clipboard', 'utilities'), 'files': ('Files', 'utilities'),
                     'compatibility': ('Compatibility', 'settings')}
# Each widget's icon left of its title: a module icon file (MODULE_ICON_DIR), or '@kind' for an
# octagon glyph (widgets.OCTAGON_GLYPHS).
DASHBOARD_ICONS = {'connections': 'settings.svg', 'desktop_capture': 'monitors.svg', 'cooling': 'cooling.svg',
                   'diagnostics': 'diagnostics.svg', 'devices': 'devices.svg', 'controls': 'controls.svg',
                   'customization': 'customization.svg', 'capture': 'capture.svg', 'playspaces': 'playspaces.svg',
                   'compatibility': 'tweaks.svg',
                   'clipboard': '@clipboard', 'files': '@transfer'}
# Widgets folded into another (v1.0.24): Frame Connection's address is a row of Connections, and
# Tweaks' Capture Protection switch is on Desktop Capture. A saved Dashboard keeps its place.
DASHBOARD_MERGED = {'frame_connection': 'connections', 'tweaks': 'desktop_capture'}


# The window's tabs, by name: the user can drag them into any order, which is kept
# (`tab_order`); TAB_ORDER is the order they start in. Settings has two tabs of its own.
# Modules: every Frame module's page, as the Panel shows it (Tweaks was one tab; its settings are now
# in Settings → General and Controls; a saved order's 'tweaks' becomes Modules, in its place).
TAB_DASHBOARD, TAB_UTILITIES, TAB_FRAME, TAB_MODULES, TAB_SETTINGS, TAB_UPDATES = (
    'dashboard', 'utilities', 'systems', 'modules', 'settings', 'updates')
TAB_ABOUT = 'about'
TAB_ORDER = (TAB_DASHBOARD, TAB_UTILITIES, TAB_FRAME, TAB_MODULES, TAB_SETTINGS, TAB_UPDATES, TAB_ABOUT)
TAB_NAMES = {TAB_DASHBOARD: 'Dashboard', TAB_UTILITIES: 'Utilities', TAB_FRAME: 'Systems', TAB_MODULES: 'Modules',
             TAB_SETTINGS: 'Settings', TAB_UPDATES: 'Updates', TAB_ABOUT: 'About'}
SETTINGS_FRAMEWORK, SETTINGS_PC = range(2)


def tab_order(saved):
    """The tabs in the user's order: the names saved that still exist, then any new ones in
    their default places."""
    renamed = {'tweaks': TAB_MODULES}
    order = [renamed.get(name, name) for name in saved] if isinstance(saved, list) else []
    order = [name for name in order if name in TAB_ORDER]
    order = list(dict.fromkeys(order))
    for index, name in enumerate(TAB_ORDER):
        if name not in order:
            # Straight after the nearest tab that comes before it by default (or first).
            before = [other for other in TAB_ORDER[:index] if other in order]
            order.insert(order.index(before[-1]) + 1 if before else 0, name)
    return order
# Tabs that show the shared Frame page (and its Refresh button).
SHARED_PAGE_TABS = (TAB_FRAME, TAB_SETTINGS, TAB_MODULES)


# A restart after a PC companion update brings the window back: the tray service starts hidden
# (--tray), so the updater leaves this note and the next start opens the window (and removes it).
REOPEN_SECONDS = 120


def request_reopen():
    STATE_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    (STATE_DIR / 'reopen').write_text(SOURCE_VERSION + '\n', encoding='utf-8')


def take_reopen():
    """True once after request_reopen(), if it was within REOPEN_SECONDS."""
    note = STATE_DIR / 'reopen'
    try:
        fresh = time.time() - note.stat().st_mtime < REOPEN_SECONDS
        note.unlink()
    except OSError:
        return False
    return fresh


def pc_display(path, home=None):
    """Show an absolute path under the PC user's home as ~/… on either platform."""
    home = Path.home() if home is None else home
    path = type(home)(path)
    if path.parts[:1] == ('~',):
        return path.as_posix()
    if path.is_relative_to(home) and '..' not in path.parts:
        relative = path.relative_to(home)
        return '~/' + relative.as_posix() if relative.parts else '~'
    return str(path)


SETUP_STEPS = ('panel', 'bar', 'bracer', 'visor', 'screens')


def read_settings(path=GUI_FILE):
    path = Path(path)
    try:
        data = json.loads(path.read_text('utf-8'))
    except (OSError, ValueError):
        data = {}
    setup_step = data.get('setup_step') if isinstance(data, dict) else None
    setup_step = setup_step if setup_step in ('welcome', *SETUP_STEPS) else None
    if not path.exists():
        setup_step = 'welcome'
    host = data.get('frame_host', DEFAULT_HOST) if isinstance(data, dict) else DEFAULT_HOST
    default_root = str(hostos.documents() / 'FrameWork')
    pc_root = data.get('pc_content_root', default_root) if isinstance(data, dict) else default_root
    pc_root = pc_root if isinstance(pc_root, str) and Path(pc_root).is_absolute() and len(pc_root) <= 480 else default_root
    frame_root = data.get('frame_content_root', DEFAULT_CONTENT_ROOT) if isinstance(data, dict) else DEFAULT_CONTENT_ROOT
    frame_root = frame_root if (isinstance(frame_root, str) and frame_root.startswith('~/') and len(frame_root) <= 480 and
                                all(part not in ('', '.', '..') for part in frame_root[2:].split('/'))) else DEFAULT_CONTENT_ROOT
    folder = data.get('pc_folder', str(Path(pc_root) / 'Transfer')) if isinstance(data, dict) else ''
    folder = folder if isinstance(folder, str) and Path(folder).is_absolute() and len(folder) <= 512 else str(Path(pc_root) / 'Transfer')
    order = data.get('card_order', {}) if isinstance(data, dict) else {}
    order = order if isinstance(order, dict) else {}
    sizes = data.get('card_sizes', {}) if isinstance(data, dict) else {}
    sizes = sizes if isinstance(sizes, dict) else {}
    rows = data.get('card_rows', {}) if isinstance(data, dict) else {}
    rows = {section: value for section, value in rows.items()
            if section in ('overview', 'utilities', 'settings') and isinstance(value, list)} if isinstance(rows, dict) else {}
    grid = data.get('card_grid', {}) if isinstance(data, dict) else {}
    grid = {section: {name: rect for name, rect in cards.items() if isinstance(name, str)}
            for section, cards in grid.items()
            if section in ('overview', 'utilities', 'settings') and isinstance(cards, dict)} if isinstance(grid, dict) else {}
    if isinstance(data, dict) and data.get('card_grid_pitch', DASHBOARD_LEGACY_GRID_PITCH) == DASHBOARD_LEGACY_GRID_PITCH:
        scale = DASHBOARD_LEGACY_GRID_PITCH // DASHBOARD_GRID_PITCH
        for name, rect in grid.get('overview', {}).items():
            if isinstance(rect, list) and len(rect) == 4 and all(type(value) is int for value in rect):
                x, y, width, height = rect
                grid['overview'][name] = [x, y * scale, width, height * scale]
    collapsed = data.get('collapsed_cards', {}) if isinstance(data, dict) else {}
    collapsed = {section: values for section, values in collapsed.items()
                 if section in ('overview', 'utilities', 'settings') and isinstance(values, dict)} if isinstance(collapsed, dict) else {}
    dashboard_widgets = data.get('dashboard_widgets', []) if isinstance(data, dict) else []
    dashboard_widgets = [DASHBOARD_MERGED.get(name, name) for name in dashboard_widgets] if isinstance(dashboard_widgets, list) else []
    for cards in [*grid.values(), *collapsed.values()]:
        for old, new in DASHBOARD_MERGED.items():
            if old in cards and new not in cards:
                cards[new] = cards[old]
            cards.pop(old, None)
    dashboard_widgets = [name for name in dashboard_widgets if isinstance(name, str) and name in DASHBOARD_MODULES] if isinstance(dashboard_widgets, list) else []
    if not isinstance(data, dict) or data.get('dashboard_version', 1) < DASHBOARD_VERSION:
        dashboard_widgets = [*DASHBOARD_DEFAULTS, *dashboard_widgets]
    dashboard_widgets = list(dict.fromkeys(dashboard_widgets))
    pc_folders = content_folders(pc_root)
    frame_folders = content_folders(frame_root)
    folder = pc_folders['transfer']
    dismissed = data.get('dismissed_update', {}) if isinstance(data, dict) else {}
    if isinstance(dismissed, str):
        dismissed = {'frame': dismissed, 'pc': dismissed}
    if not isinstance(dismissed, dict):
        dismissed = {}
    dismissed = {name: dismissed.get(name, '') if isinstance(dismissed.get(name), str) else ''
                 for name in ('frame', 'pc')}
    return {'frame_host': host if isinstance(host, str) and HOST.fullmatch(host) else DEFAULT_HOST,
            'pc_folder': folder, 'pc_content_root': pc_root, 'frame_content_root': frame_root,
            'pc_content_folders': pc_folders, 'frame_content_folders': frame_folders,
            'card_order': order, 'card_sizes': sizes, 'card_rows': rows, 'card_grid': grid,
            'collapsed_cards': collapsed,
            'dashboard_widgets': dashboard_widgets,
            'close_to_tray': data.get('close_to_tray') is not False if isinstance(data, dict) else True,
            'start_minimized': data.get('start_minimized') is not False if isinstance(data, dict) else True,
            # 'test' was the Beta channel's first name.
            'update_channel': 'beta' if isinstance(data, dict) and data.get('update_channel') in ('beta', 'test') else 'stable',
            # Qt's saved window geometry (base64), restored when the window opens.
            'window_geometry': geometry if isinstance(geometry := (data.get('window_geometry') if isinstance(data, dict) else None), str)
                               and len(geometry) <= 4096 else '',
            'dismissed_update': dismissed, 'setup_step': setup_step,
            # Systems' VR Preview folded away into the settings pane (frame_view.py).
            'preview_collapsed': isinstance(data, dict) and data.get('preview_collapsed') is True,
            'tab_order': tab_order(data.get('tab_order') if isinstance(data, dict) else None)}


# An interrupted transfer (transfer.py) waits in this hidden folder beside its destination.
PARTIAL_DIR = '.framework-partial'


# While the Frame streams from this PC, transfers are held to this rate so the stream keeps its bandwidth.
STREAM_RATE = 20 * 1024 * 1024


TRANSFER_STALL_MS = 120 * 1000


def streaming_from_this_pc(tables=('/proc/net/tcp', '/proc/net/tcp6')):
    """Whether Steam is streaming from this PC (an established connection on its streaming ports)."""
    if hostos.WINDOWS:
        import winproc
        return any({27036, 27037} & winproc.established_ports(family) for family in (2, 23))
    for table in tables:
        try:
            rows = Path(table).read_text().splitlines()[1:]
        except OSError:
            continue
        for row in rows:
            fields = row.split()
            if len(fields) > 3 and fields[3] == '01' and int(fields[1].rsplit(':', 1)[1], 16) in (27036, 27037):
                return True
    return False


def free_name(name, taken):
    """`name`, or "stem (2).ext" and so on when it is taken."""
    if name not in taken:
        return name
    stem, suffix = Path(name).stem, Path(name).suffix
    for number in range(2, 1000):
        candidate = f'{stem} ({number}){suffix}'
        if candidate not in taken:
            return candidate
    return stem + '_' + uuid.uuid4().hex[:8] + suffix


def auto_repair_summary(history):
    """The latest automatic-repair decision, in words."""
    entry = history[-1] if history and isinstance(history[-1], dict) else None
    if not entry or not isinstance(entry.get('at'), (int, float)):
        return ''
    when = datetime.fromtimestamp(entry['at']).strftime('%b %d %H:%M')
    if entry.get('action') == 'restart':
        result = {'pending': 'checking whether it helped', 'fixed': 'it fixed the capture',
                  'not fixed': 'the capture was still stuck'}.get(entry.get('result'), '')
        return f'Last automatic restart {when}: {result}.'
    return f'Automatic restart skipped {when}: {entry.get("detail", "")}.'


INCIDENT_FILE = re.compile(r'incidents/(incident-\d{8}-\d{6}-[0-9a-f]{8}\.json|timeline\.txt)')


PC_LOG_LINE = re.compile(r'^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})\S*\s+\S+\s+(.*)$')


def pc_timeline(text):
    """journalctl --output=short-iso lines as '<time>  PC  <message>', to sort beside Frame incidents."""
    out = []
    for line in text.splitlines():
        match = PC_LOG_LINE.match(line)
        if match:
            out.append(f'{match.group(1)}.0  PC  {match.group(2)[:300]}')
    return out


def pairing_summary(path=None):
    """One line on how the Frame reaches this PC's companion."""
    try:
        pairing = json.loads(Path(path or STATE_DIR / 'pairing.json').read_text('utf-8'))
    except (OSError, ValueError):
        return 'Not paired yet: install FrameWork on the Frame from here to pair it.'
    pin = pairing.get('fingerprint') if isinstance(pairing, dict) else None
    if not pin:
        return 'Paired without encryption (an older pairing). Pair Again to encrypt the connection.'
    return (f'Encrypted (TLS); the Frame trusts only this PC\'s certificate {pin[:8]}…{pin[-8:]}. '
            'Pair Again replaces the token and certificate, so any old copy stops working.')


# The Frame's rooms (tracking map, homes, boundaries: framework/room_backup.py) ride in the zip as
# one tar, copied from the Frame over SSH; everything else in a backup is small.
ROOMS_MEMBER = 'frame-rooms.tar'
MAX_ROOMS_BYTES = 1024 * 1024 * 1024 + (1 << 20)


def write_backup(folder, frame_bundle, label='', rooms=None):
    """A backup zip of the Frame's settings (when given), the Frame's rooms (`rooms`: a room backup
    tar, when given) and this app's settings; its path."""
    folder = Path(folder)
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    stamp = datetime.now().strftime('%Y%m%d-%H%M%S')
    target = folder / f'FrameWork-backup-{stamp}{label}.zip'
    for number in range(2, 100):
        if not target.exists():
            break
        target = folder / f'FrameWork-backup-{stamp}{label}-{number}.zip'
    temp = target.with_suffix('.zip.tmp')
    try:
        with zipfile.ZipFile(temp, 'w', zipfile.ZIP_DEFLATED) as archive:
            archive.writestr('manifest.json', json.dumps({
                'kind': 'framework-backup', 'schema': 1, 'created': datetime.now().isoformat(timespec='seconds'),
                'frame': frame_bundle is not None, 'rooms': rooms is not None}))
            if frame_bundle is not None:
                archive.writestr('frame.json', json.dumps(frame_bundle))
            if rooms is not None:
                archive.write(rooms, ROOMS_MEMBER, compresslevel=1)
            for name in PC_BACKUP_FILES:
                path = STATE_DIR / name
                if path.is_file() and not path.is_symlink() and path.stat().st_size <= 512 * 1024:
                    archive.write(path, 'pc/' + name)
        os.chmod(temp, 0o600)
        os.replace(temp, target)
    finally:
        temp.unlink(missing_ok=True)
    return target


def backup_has_rooms(path):
    try:
        with zipfile.ZipFile(path) as archive:
            return ROOMS_MEMBER in archive.namelist()
    except (OSError, zipfile.BadZipFile):
        return False


def backup_rooms(path, target):
    """Copies a backup zip's room tar to `target`; False when the backup has none."""
    with zipfile.ZipFile(path) as archive:
        try:
            info = archive.getinfo(ROOMS_MEMBER)
        except KeyError:
            return False
        if info.file_size > MAX_ROOMS_BYTES:
            raise ValueError('The backup holds too much room data')
        with archive.open(info) as source, open(target, 'wb') as out:
            shutil.copyfileobj(source, out, 1 << 20)
    return True


def read_backup(path):
    """(Frame bundle or None, {PC file name: value}) from a backup zip; ValueError if it is not one."""
    try:
        with zipfile.ZipFile(path) as archive:
            names = set(archive.namelist())
            if 'manifest.json' not in names or sum(item.file_size for item in archive.infolist()
                                                   if item.filename != ROOMS_MEMBER) > 8 * 1024 * 1024:
                raise ValueError('This is not a FrameWork backup')
            manifest = json.loads(archive.read('manifest.json'))
            if not isinstance(manifest, dict) or manifest.get('kind') != 'framework-backup':
                raise ValueError('This is not a FrameWork backup')
            frame_bundle = json.loads(archive.read('frame.json')) if 'frame.json' in names else None
            if frame_bundle is not None and not isinstance(frame_bundle, dict):
                raise ValueError('The backup holds invalid Frame settings')
            pc_files = {}
            for name in PC_BACKUP_FILES:
                if 'pc/' + name in names:
                    value = json.loads(archive.read('pc/' + name))
                    if not isinstance(value, (dict, list)):
                        raise ValueError('The backup holds an invalid ' + name)
                    pc_files[name] = value
    except (KeyError, zipfile.BadZipFile, UnicodeError) as exc:
        raise ValueError('This is not a FrameWork backup') from exc
    return frame_bundle, pc_files


def replace_pc_files(pc_files):
    """Writes the restored PC settings files, all or none: on a failure the earlier files go back."""
    STATE_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    earlier = {}
    for name in pc_files:
        path = STATE_DIR / name
        earlier[name] = path.read_bytes() if path.is_file() and not path.is_symlink() else None
    written = []
    temp = None
    try:
        for name, value in pc_files.items():
            temp = STATE_DIR / (name + '.' + uuid.uuid4().hex + '.tmp')
            temp.write_text(json.dumps(value) + '\n', encoding='utf-8')
            os.chmod(temp, 0o600)
            os.replace(temp, STATE_DIR / name)
            written.append(name)
    except OSError:
        if temp is not None:
            temp.unlink(missing_ok=True)
        for name in written:
            path = STATE_DIR / name
            try:
                if earlier[name] is None:
                    path.unlink(missing_ok=True)
                else:
                    path.write_bytes(earlier[name])
            except OSError:
                pass
        raise


def parse_frame_theme(raw):
    """Accept only a bounded, valid palette from FrameWork's saved Frame configuration."""
    if len(raw) > 128 * 1024:
        raise ValueError('Frame configuration is too large')
    config = json.loads(raw)
    conf = config['modules']['customization']
    theme_id = conf['theme']
    if theme_id in THEMES:
        name = THEMES[theme_id]['name']
    else:
        profile = next((item for item in conf.get('profiles', []) if item.get('id') == theme_id), None)
        if not profile or not isinstance(profile.get('name'), str):
            raise ValueError('Unknown Frame theme')
        name = profile['name'][:40]
    colors = {**CLASSIC_COLORS, **theme_colors(conf)}
    if not all(isinstance(v, str) and re.fullmatch(r'#[0-9a-fA-F]{6}', v) for v in colors.values()):
        raise ValueError('Invalid Frame theme colors')
    return name, colors


def parse_frame_status(reply):
    """Validate the live desktop status reply before showing theme and battery."""
    if not isinstance(reply, dict) or reply.get('ok') is not True:
        raise ValueError(str(reply.get('error', 'Invalid Frame response'))[:150]
                         if isinstance(reply, dict) else 'Invalid Frame response')
    value = reply.get('value')
    if not isinstance(value, dict) or not isinstance(value.get('config'), dict):
        raise ValueError('Frame status has no configuration')
    name, colors = parse_frame_theme(json.dumps(value['config']).encode())
    battery = value.get('battery')
    if not isinstance(battery, dict):
        raise ValueError('Frame status has no battery reading')
    percent = battery.get('percent')
    if percent is not None and (isinstance(percent, bool) or not isinstance(percent, int) or not 0 <= percent <= 100):
        raise ValueError('Invalid Frame battery reading')
    if not isinstance(battery.get('charging'), bool) or not isinstance(battery.get('plugged'), bool):
        raise ValueError('Invalid Frame power state')
    version = value.get('version')
    return value['config'], name, colors, battery, version if version_tuple(version) else None


def frame_state_serial(reply):
    """The Frame's state-change counter from a desktop status reply (newer services), or None."""
    value = reply.get('value') if isinstance(reply, dict) else None
    serial = value.get('state_serial') if isinstance(value, dict) else None
    return serial if isinstance(serial, int) and not isinstance(serial, bool) else None


# FrameWork's licence and the third-party notices, as shipped with the app (the repository is not
# always public, so About shows these copies): beside the app on Windows (LICENSE.txt), one folder
# up (or in docs/) in a source tree or the AppImage, and in the installed companion's folder on Linux.
COPYRIGHT = 'Copyright © 2026 ZoliSoft'
LICENSE_SUMMARY = 'GNU General Public License, version 3 or later.'
LEGAL_FILES = {'license': ('LICENSE', 'LICENSE.txt'), 'notices': ('THIRD_PARTY_NOTICES.md',)}


def reflow_legal(text):
    """A hard-wrapped plain-text licence as flowing paragraphs: each paragraph's lines joined, its
    indentation dropped, so a window of any width shows no gaps."""
    paragraphs = (re.sub(r'\s+', ' ', block).strip() for block in re.split(r'\n\s*\n', text.replace('\r', '')))
    return '\n\n'.join(p for p in paragraphs if p)


def legal_text(which):
    """The bundled licence ('license') or third-party notices ('notices'), or None when missing."""
    for folder in (HERE, HERE.parent, HERE.parent / 'docs'):
        for name in LEGAL_FILES.get(which, ()):
            try:
                return (folder / name).read_text('utf-8')
            except (OSError, UnicodeDecodeError):
                continue
    return None
