"""Validated, atomic, versioned persistent FrameWork configuration."""
import copy
import json
import os
import re
import tempfile
from pathlib import Path
from . import controls, playspaces
from .screen_docking import validate_dock
from .panel_edits import MAX_FOLDERS, MAX_MEMBERS  # noqa: F401 (also imported from here)
from .cooling import DEFAULT_CUSTOM, upgrade_legacy_curve, validate_cooling
from .keyboard_theme import validate_keyboard
from .recorder import RETIRED as RETIRED_RECORDING, validate_capture
from .visor import validate_visor
from .customization import THEMES, MAX_USER_THEMES, validate_theme_profile, validate_overrides, DEFAULT_MOVIE_FOLDER
from .splash import DEFAULT_SPLASH_FOLDER
from .desktop_utilities import (DEFAULT_CONTENT_ROOT, DEFAULT_TRANSFER_FOLDER, DEFAULT_PC_TRANSFER_FOLDER,
                                transfer_folder, validate_pc_folder)

ROOT = Path(os.environ.get('XDG_CONFIG_HOME', str(Path.home() / '.config'))) / 'framework'
CONFIG = ROOT / 'layout.json'
ID = re.compile(r'^[a-zA-Z0-9_-]{1,48}$')
# Command Bar items that can be switched off one by one; a missing entry means shown.
# The Command Bar clock's size in Settings.
CLOCK_SIZES = ('small', 'medium', 'large')
STRIP_ITEMS = ('clock', 'dock', 'wifi', 'bluetooth', 'airplane', 'audio', 'room_view', 'playspace', 'streaming',
               'notifications', 'battery', 'record')
# The Command Bar's items in two arrangeable lists (Settings → Bar → Buttons): the cards on its top
# edge (the clock's and battery's tabs, first at the left) and its buttons, left to right.
STRIP_CARDS = ('clock', 'battery')
STRIP_BUTTONS = ('wifi', 'bluetooth', 'airplane', 'audio', 'room_view', 'playspace', 'streaming', 'record', 'notifications')
STRIP_ORDERS = {'card_order': STRIP_CARDS, 'button_order': STRIP_BUTTONS}


def validate_strip_order(order, known):
    """A saved card or button order: each known item at most once (ones added later are placed in
    their default places, as the pages do)."""
    if not isinstance(order, list) or any(not isinstance(i, str) for i in order) or len(set(order)) != len(order) or \
            not set(order) <= set(known):
        raise ValueError('Choose each Command Bar item once')
    return order
# The Panel's module pages, in their default rail order: the one list the service checks pages against
# (rpc/common.PANEL_PAGES, overlay.WRIST_PAGES). The shared UI's is PANEL_MODULE_INFO (ui/04-requests.js).
MODULE_PAGES = ('home', 'cooling', 'diagnostics', 'devices', 'controls', 'screens', 'customization', 'capture',
                'playspaces', 'tweaks')
# Pages added since a saved module order was made: a saved order may leave them out, and gets them
# placed (before the page named) when the settings load.
LATER_PAGES = {'capture': 'tweaks', 'playspaces': 'tweaks'}
# Pages a saved order may still hold but that no longer show (Tweaks moved into Settings and Controls).
RETIRED_PAGES = {'tweaks'}


def validate_module_order(order):
    if (not isinstance(order,list) or any(not isinstance(p,str) for p in order) or len(set(order))!=len(order) or
            not set(MODULE_PAGES)-set(LATER_PAGES)-RETIRED_PAGES<=set(order)<=set(MODULE_PAGES)):
        raise ValueError('Choose each Panel module once')
    return order


def complete_module_order(order):
    """A saved module order with the pages added since it was made, each before the page it precedes."""
    order=list(order)
    for page,before in LATER_PAGES.items():
        if page not in order:order.insert(order.index(before) if before in order else len(order),page)
    return order


# The Bracer layout's rails, top to bottom as the settings list them (rail orders: 0 Top, 1 Top Outer,
# 2 Outer, 3 Bottom Outer, 4 Bottom, 5 Bottom Inner, 6 Inner, 7 Top Inner): Top, then round by the inside.
BRACER_RAIL_ORDER = [0, 7, 6, 5, 4, 3, 2, 1]


def validate_bracer_rail_order(order):
    if (not isinstance(order, list) or len(order) != 8 or any(type(rail) is not int for rail in order) or
            sorted(order) != list(range(8))):
        raise ValueError('List each Bracer rail once')
    return order


def default():
    return {'schema': 1, 'modules': {'diagnostics': {'enabled': True}, 'tweaks': {'enabled': True},
        'devices': {'enabled': True}, 'screens':{'enabled':True}, 'capture': {'enabled': True}, 'playspaces': playspaces.default(), 'customization': {'enabled': True, 'theme': 'classic', 'profiles': [],
        'movie_folder': DEFAULT_MOVIE_FOLDER, 'splash_folder': DEFAULT_SPLASH_FOLDER,
        'transfer_folder': DEFAULT_TRANSFER_FOLDER, 'logs_folder': DEFAULT_CONTENT_ROOT + '/Logs',
        'pc_transfer_folder': DEFAULT_PC_TRANSFER_FOLDER},
        'control_strip': {'enabled': True, 'collapsed': False, 'hide_tray': True},
        'controls': controls.default(), 'cooling': {'enabled': True, 'profile': 'stock',
        'custom_curve': copy.deepcopy(DEFAULT_CUSTOM)}, 'dock_folders': {
        'enabled': True, 'hide_grouped_icons': False, 'sound_enabled': True, 'icon_size': 'medium',
        'module_order':list(MODULE_PAGES), 'primary_bracer': 'left',
        'ignored_apps': [],
        'root_members': [],
        'folders': [{'id': 'utilities', 'name': 'Utilities', 'members': []}]
    }}}


ICON_ID = re.compile(r'^[0-9a-f]{20}\.(png|svg|jpg|webp|gif)$')


def valid_member(x):
    return (isinstance(x, dict) and isinstance(x.get('key'), str)
            and 1 <= len(x['key']) <= 512 and isinstance(x.get('label'), str)
            and 1 <= len(x['label']) <= 100
            and ('icon' not in x or (isinstance(x['icon'], str) and ICON_ID.fullmatch(x['icon']))))


def validate(data):
    if not isinstance(data, dict) or data.get('schema') != 1:
        raise ValueError('Unsupported configuration schema')
    mods = data.get('modules')
    if not isinstance(mods, dict):
        raise ValueError('Missing modules')
    dock = mods.get('dock_folders')
    if not isinstance(dock, dict):
        raise ValueError('Missing dock module')
    if (not isinstance(dock.get('enabled'), bool) or
        not isinstance(dock.get('hide_grouped_icons'), bool) or
        not isinstance(dock.get('sound_enabled', True), bool) or
        not isinstance(dock.get('hide_over_pc_tabs', True), bool) or
        dock.get('icon_size', 'medium') not in ('small', 'medium', 'large')):
        raise ValueError('Invalid module toggles')
    cooling = mods.get('cooling', {'enabled': True})  # Older layouts predate Cooling.
    validate_cooling(cooling)
    if 'visor' in mods:  # Older layouts predate the Visor; it is off until set up.
        validate_visor(mods['visor'])
    diagnostics = mods.get('diagnostics', {'enabled': True})
    if (not isinstance(diagnostics, dict) or not isinstance(diagnostics.get('enabled'), bool) or
            not isinstance(diagnostics.get('incident_capture', False), bool)):
        raise ValueError('Invalid Diagnostics module toggle')
    # Controls: older layouts predate it, and a saved setting gains keys added since.
    controls.validate(controls.merged(mods.get('controls', controls.default())))
    tweaks = mods.get('tweaks', {'enabled': True})  # Older layouts predate Tweaks.
    if not isinstance(tweaks, dict) or not isinstance(tweaks.get('enabled'), bool):
        raise ValueError('Invalid Tweaks module toggle')
    devices = mods.get('devices', {'enabled': True})  # Older layouts predate Devices.
    if not isinstance(devices, dict) or not isinstance(devices.get('enabled'), bool):
        raise ValueError('Invalid Devices module toggle')
    screens=mods.get('screens',{'enabled':True})
    if not isinstance(screens,dict) or set(screens)-{'enabled','dock'} or type(screens.get('enabled')) is not bool:
        raise ValueError('Invalid Screens module toggle')
    if 'dock' in screens:validate_dock(screens['dock'])
    validate_capture(mods.get('capture', {'enabled': True}))  # Older layouts predate Capture.
    playspaces.validate(playspaces.merged(mods.get('playspaces')))  # Older layouts predate Playspaces.
    customization = mods.get('customization', {'enabled': True, 'theme': 'classic'})
    if (not isinstance(customization, dict) or set(customization) - {'enabled', 'theme', 'profiles', 'overrides', 'passthrough_theme', 'system_wide', 'keyboard', 'movie_folder', 'splash_folder', 'transfer_folder', 'logs_folder', 'pc_transfer_folder'} or
            not isinstance(customization.get('enabled'), bool) or
            not isinstance(customization.get('system_wide', False), bool) or
            not isinstance(customization.get('passthrough_theme', False), bool) or
            not isinstance(customization.get('theme', 'classic'), str)):
        raise ValueError('Invalid Customization settings')
    if 'keyboard' in customization:
        validate_keyboard(customization['keyboard'])
    movie_folder = customization.get('movie_folder', DEFAULT_MOVIE_FOLDER)
    if (not isinstance(movie_folder, str) or len(movie_folder) > 512 or
            not movie_folder.startswith('~/') or
            any(part in ('', '.', '..') for part in movie_folder[2:].split('/'))):
        raise ValueError('Invalid custom video folder')
    splash_folder = customization.get('splash_folder', DEFAULT_SPLASH_FOLDER)
    if (not isinstance(splash_folder, str) or len(splash_folder) > 512 or
            not splash_folder.startswith('~/') or
            any(part in ('', '.', '..') for part in splash_folder[2:].split('/'))):
        raise ValueError('Invalid splash image folder')
    transfer_folder(customization.get('transfer_folder', DEFAULT_TRANSFER_FOLDER))
    transfer_folder(customization.get('logs_folder', DEFAULT_CONTENT_ROOT + '/Logs'))
    validate_pc_folder(customization.get('pc_transfer_folder', DEFAULT_PC_TRANSFER_FOLDER))
    profiles = customization.get('profiles', [])
    if not isinstance(profiles, list) or len(profiles) > MAX_USER_THEMES:
        raise ValueError('Invalid theme profiles')
    for profile in profiles:
        validate_theme_profile(profile)
    validate_overrides(customization.get('overrides', {}))
    if (len({profile['id'] for profile in profiles}) != len(profiles) or
            len({profile['name'].casefold() for profile in profiles}) != len(profiles) or
            {profile['name'].casefold() for profile in profiles} &
            {theme['name'].casefold() for theme in THEMES.values()} or
            customization.get('theme', 'classic') not in THEMES and
            customization['theme'] not in {profile['id'] for profile in profiles}):
        raise ValueError('Invalid or duplicate theme')
    strip = mods.get('control_strip', {'enabled': True, 'collapsed': False})  # Older layouts predate it.
    items = strip.get('items', {}) if isinstance(strip, dict) else None
    for key, known in STRIP_ORDERS.items():
        if isinstance(strip, dict) and key in strip:
            validate_strip_order(strip[key], known)
    if (not isinstance(strip, dict) or set(strip) - {'enabled', 'collapsed', 'hide_tray', 'items', 'clock_size', 'battery_size',
                                                     *STRIP_ORDERS} or
            strip.get('clock_size', 'small') not in CLOCK_SIZES or strip.get('battery_size', 'small') not in CLOCK_SIZES or
            not isinstance(strip.get('enabled'), bool) or not isinstance(strip.get('collapsed', False), bool) or
            not isinstance(strip.get('hide_tray', True), bool) or
            not isinstance(items, dict) or set(items) - set(STRIP_ITEMS) or
            any(not isinstance(shown, bool) for shown in items.values())):
        raise ValueError('Invalid Control Strip settings')
    if dock.get('dock_side', 'right') not in ('left', 'right') or dock.get('nav_side', 'right') not in ('left', 'right'):
        raise ValueError('Invalid panel side')
    if 'module_order' in dock:validate_module_order(dock['module_order'])
    if 'bracer_rail_order' in dock:validate_bracer_rail_order(dock['bracer_rail_order'])
    if dock.get('primary_bracer', 'left') not in ('left', 'right'):
        raise ValueError('Choose the Left or Right Bracer as primary')
    for key in ('dock_gap', 'bar_gap'):  # centimetres between the window and the panel / the bar above
        gap = dock.get(key, 3.0)
        if type(gap) not in (int, float) or not 0 <= gap <= 15:
            raise ValueError('Invalid panel gap')
    folders = dock.get('folders')
    if not isinstance(folders, list) or len(folders) > MAX_FOLDERS:
        raise ValueError('Invalid number of folders')
    open_folders = dock.get('open_folders', [])
    if (not isinstance(open_folders, list) or len(open_folders) > MAX_FOLDERS or
            any(not isinstance(item, str) or len(item) > 64 for item in open_folders)):
        raise ValueError('Invalid open folders')
    root_members = dock.get('root_members', [])
    if not isinstance(root_members, list) or len(root_members) > MAX_MEMBERS:
        raise ValueError('Invalid panel members')
    ignored = dock.get('ignored_apps', [])
    if (not isinstance(ignored, list) or len(ignored) > 128 or
            any(not valid_member(item) for item in ignored) or
            len({item['key'] for item in ignored}) != len(ignored)):
        raise ValueError('Invalid ignored apps')
    seen_ids, seen_keys = set(), set()
    for member in root_members:
        if not valid_member(member) or member['key'] in seen_keys:
            raise ValueError('Invalid or duplicate panel member')
        seen_keys.add(member['key'])
    for folder in folders:
        if not isinstance(folder, dict) or not ID.fullmatch(str(folder.get('id', ''))):
            raise ValueError('Invalid folder ID')
        if folder['id'] in seen_ids:
            raise ValueError('Duplicate folder ID')
        seen_ids.add(folder['id'])
        if not isinstance(folder.get('name'), str) or not (1 <= len(folder['name'].strip()) <= 42):
            raise ValueError('Invalid folder name')
        members = folder.get('members')
        if not isinstance(members, list) or len(members) > MAX_MEMBERS:
            raise ValueError('Invalid members')
        for member in members:
            if not valid_member(member) or member['key'] in seen_keys:
                raise ValueError('Invalid or duplicate member')
            seen_keys.add(member['key'])
    return data


class Store:
    def __init__(self, path=CONFIG):
        self.path = Path(path)
        self.recovered = False
        self.state = self._load()

    def _load(self):
        if not self.path.exists():
            return default()
        for candidate in (self.path, self.path.with_suffix('.json.bak')):
            try:
                value = json.loads(candidate.read_text('utf-8'))
                validate(value)
                value['modules']['dock_folders'].setdefault('root_members', [])
                value['modules']['dock_folders'].setdefault('sound_enabled', True)
                value['modules']['dock_folders'].setdefault('icon_size', 'medium')
                value['modules']['dock_folders'].setdefault('ignored_apps', [])
                # Remote Steam and Library are one stable PC Library identity.
                dock=value['modules']['dock_folders']
                groups=[dock['root_members'],*[f['members'] for f in dock['folders']],dock['ignored_apps']]
                already=any(m['key']=='stream:library' for group in groups for m in group)
                for group in groups:
                    for member in list(group):
                        if member['key']!='stream:steam':continue
                        if already:group.remove(member)
                        else:
                            member.update(key='stream:library',label='PC Library');already=True
                value['modules'].setdefault('cooling', {'enabled': True})
                value['modules'].setdefault('diagnostics', {'enabled': True})
                value['modules'].setdefault('tweaks', {'enabled': True})
                value['modules'].setdefault('devices', {'enabled': True})
                value['modules'].setdefault('screens', {'enabled':True})
                value['modules'].setdefault('capture', {'enabled': True})
                value['modules']['playspaces'] = playspaces.merged(value['modules'].get('playspaces'))
                recording = value['modules']['capture'].get('recording')
                if isinstance(recording, dict):
                    for key in RETIRED_RECORDING:
                        recording.pop(key, None)
                if 'module_order' in value['modules']['dock_folders']:
                    dock['module_order']=complete_module_order(dock['module_order'])
                value['modules'].setdefault('customization', {'enabled': True, 'theme': 'classic'})
                value['modules']['customization'].setdefault('theme', 'classic')
                value['modules']['customization'].setdefault('profiles', [])
                value['modules']['customization'].setdefault('movie_folder', DEFAULT_MOVIE_FOLDER)
                value['modules']['customization'].setdefault('splash_folder', DEFAULT_SPLASH_FOLDER)
                # v1.0.18–1.0.20 kept splash PNGs in the content root itself.
                custom = value['modules']['customization']
                if custom['splash_folder'] + '/Logs' == custom.get('logs_folder', DEFAULT_CONTENT_ROOT + '/Logs'):
                    custom['splash_folder'] += '/Splash_Images'
                value['modules']['customization'].setdefault('transfer_folder', DEFAULT_TRANSFER_FOLDER)
                value['modules']['customization'].setdefault('logs_folder', DEFAULT_CONTENT_ROOT + '/Logs')
                value['modules']['customization'].setdefault('pc_transfer_folder', DEFAULT_PC_TRANSFER_FOLDER)
                value['modules']['controls'] = controls.merged(value['modules'].get('controls'))
                value['modules'].setdefault('control_strip', {'enabled': True, 'collapsed': False})
                value['modules']['control_strip'].setdefault('collapsed', False)
                value['modules']['control_strip'].setdefault('hide_tray', True)
                value['modules']['cooling'].setdefault('profile', 'stock')
                value['modules']['cooling'].setdefault('custom_curve', copy.deepcopy(DEFAULT_CUSTOM))
                value['modules']['cooling']['custom_curve'] = upgrade_legacy_curve(
                    value['modules']['cooling']['custom_curve'])
                if candidate != self.path:
                    self.recovered = True
                return value
            except (OSError, UnicodeError, ValueError, TypeError):
                continue
        self.recovered = True
        # Don't overwrite an invalid configuration. Preserve evidence for diagnosis.
        return default()

    def snapshot(self):
        return copy.deepcopy(self.state)

    def mutate(self, func):
        value = self.snapshot()
        func(value)
        validate(value)
        self.write(value)
        return self.snapshot()

    def write(self, value):
        validate(value)
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.chmod(self.path.parent, 0o700)
        # Backup only a known-valid previous file; never replace a good backup with corrupted data.
        if self.path.exists():
            try:
                validate(json.loads(self.path.read_text('utf-8')))
            except (OSError, ValueError, UnicodeError, TypeError):
                pass
            else:
                backup = self.path.with_suffix('.json.bak')
                tmp_bak = backup.with_suffix(backup.suffix + '.tmp')
                tmp_bak.write_bytes(self.path.read_bytes())
                os.chmod(tmp_bak, 0o600)
                os.replace(tmp_bak, backup)
        fd, name = tempfile.mkstemp(prefix='.layout-', suffix='.json', dir=self.path.parent)
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as stream:
                json.dump(value, stream, indent=2, ensure_ascii=False)
                stream.write('\n')
                stream.flush()
                os.fsync(stream.fileno())
            os.chmod(name, 0o600)
            os.replace(name, self.path)
            directory_fd = os.open(self.path.parent, os.O_RDONLY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
            self.state = copy.deepcopy(value)
            self.recovered = False
        finally:
            if os.path.exists(name):
                os.unlink(name)
