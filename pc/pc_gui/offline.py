"""Frame Controls without the Frame: its last known state, and settings changes kept on this PC until
it answers again.

While the Frame answers, every state it sends is remembered here (one file, this user only), and its
own SteamVR settings (eye tracking and sharpening). When it does not, Frame Controls shows them, and
changes to the settings below are applied to them and queued. When the Frame answers again they are sent in order, each through the
same RPC as before (the Frame validates them as usual), and its state is fetched afresh.
"""
import copy
import json
import os
import uuid
from pathlib import Path
from PySide6.QtCore import QObject
import controls
import cooling
import panel_edits
import playspaces
from release_files import version_tuple
from customization import delete_theme, reset_theme, save_theme, theme_catalog
from vrsettings import FRAME_SETTINGS
from .common import STATE_DIR
from .frame_link import frame_link

OFFLINE_FILE = STATE_DIR / 'frame_offline.json'
STATE_LIMIT = 8 * 1024 * 1024
QUEUE_LIMIT = 200
# The settings that can be changed without the Frame. action: (module, its setting, the argument).
THEME_ACTIONS = {'set_theme', 'save_theme', 'delete_theme', 'reset_theme', 'set_system_theme', 'set_theme_tint'}
SIMPLE = {'set_icon_size': ('dock_folders', 'icon_size', 'size'),
          'set_hide_over_pc_tabs': ('dock_folders', 'hide_over_pc_tabs', 'enabled'),
          'set_consolidation': ('dock_folders', 'hide_grouped_icons', 'enabled'),
          'set_sounds': ('dock_folders', 'sound_enabled', 'enabled'),
          'set_module_order': ('dock_folders', 'module_order', 'order'),
          'set_bracer_rail_order': ('dock_folders', 'bracer_rail_order', 'order'),
          'set_primary_bracer': ('dock_folders', 'primary_bracer', 'hand'),
          'set_strip_hide_tray': ('control_strip', 'hide_tray', 'enabled'),
          'set_clock_size': ('control_strip', 'clock_size', 'size'),
          'set_battery_size': ('control_strip', 'battery_size', 'size')}
# Several settings in one change, and settings of which there are several (by this argument).
MERGED = {'set_panel_gaps': ('dock_gap', 'bar_gap'), 'set_panel_sides': ('dock_side', 'nav_side')}
NAMED = {'set_module_enabled': 'module_id', 'set_strip_item': 'item', 'set_vr_setting': 'name', 'set_strip_order': 'kind'}
STRIP_ORDER_KEYS = {'cards': 'card_order', 'buttons': 'button_order'}
PANEL_ACTIONS = ('wrist', 'zoomTo', 'stripPlace', 'strip')
# The modules' own changes (Apps' folders, Cooling): the Frame's rules (panel_edits, cooling), made here
# in the same order as they will be there. They never merge: each may depend on the one before.
FOLDER_ACTIONS = {'create_folder': ('name', 'create_id'), 'rename_folder': ('folder_id', 'name'),
                  'reorder_folder': ('folder_id', 'before_folder_id'), 'delete_folder': ('folder_id',),
                  'set_folder_open': ('folder_id', 'open'), 'remove_member': ('folder_id', 'key'),
                  'rename_member': ('folder_id', 'key', 'name'), 'reorder_member': ('folder_id', 'key', 'direction'),
                  'place_member': ('folder_id', 'key', 'before_key')}
COOLING_ACTIONS = {'set_cooling_profile': ('set_profile', 'profile'), 'set_performance_profile': ('set_performance', 'profile'),
                   'set_cooling_curve': ('set_curve', 'points'), 'save_cooling_profile': ('save_profile', 'id', 'name', 'points', 'create_id'),
                   'use_cooling_profile': ('use_profile', 'id'), 'delete_cooling_profile': ('delete_profile', 'id')}
# Playspaces: renaming, Room-scale/Seated, Travel Mode, removing and reordering (saving one, or using
# one, needs SteamVR and so the Frame).
PLAYSPACE_ACTIONS = {'playspace_edit': ('edit', 'id', 'changes'), 'playspace_remove': ('remove', 'id'),
                     'playspace_reorder': ('reorder', 'ids'), 'playspace_options': ('set_options', 'changes')}
ORDERED = {*FOLDER_ACTIONS, *COOLING_ACTIONS, *PLAYSPACE_ACTIONS} - {'set_performance_profile', 'set_cooling_profile'}
CAPTURE_PARTS = ('record', 'screenshots')
KEYBOARD_KEYS = {'enabled', 'style', 'roundness', 'key_opacity', 'background_opacity', 'colors', 'takeover', 'layout', 'size'}
# Status replies kept for the modules' pages while the Frame is away (Cooling's live readings are not).
STATUSES = ('cooling_status', 'customization_status')
COOLING_LIVE = ('rpm_estimate', 'hottest', 'pwm', 'fan_alarm', 'temperatures_c')


def queueable(action, arg):
    if not isinstance(arg, dict):
        return False
    if action in THEME_ACTIONS:
        if action == 'save_theme':
            return isinstance(arg.get('colors'), dict) and isinstance(arg.get('name'), str) and (
                arg.get('id') is None or isinstance(arg['id'], str))
        if action in ('set_system_theme', 'set_theme_tint'):
            return isinstance(arg.get('enabled'), bool)
        return isinstance(arg.get('theme' if action == 'set_theme' else 'id'), str)
    if action == 'set_controls':
        # Any of Controls' settings (controls.apply_changes checks them when queued).
        changes = arg.get('changes')
        return (isinstance(changes, list) and 0 < len(changes) <= 64 and
                all(isinstance(pair, list) and len(pair) == 2 and isinstance(pair[0], list) and
                    0 < len(pair[0]) <= 6 and all(isinstance(part, (str, int)) for part in pair[0]) for pair in changes))
    if action in FOLDER_ACTIONS or action in COOLING_ACTIONS or action in PLAYSPACE_ACTIONS:
        return True
    if action == 'set_capture_parts':
        parts = arg.get('parts')
        return (isinstance(parts, dict) and bool(parts) and set(parts) <= set(CAPTURE_PARTS) and
                all(type(value) is bool for value in parts.values()))
    if action == 'set_keyboard_theme':
        changes = arg.get('changes')
        return isinstance(changes, dict) and bool(changes) and set(changes) <= KEYBOARD_KEYS
    if action == 'set_primary_bracer':
        return arg.get('hand') in ('left', 'right')
    if action in SIMPLE or action in MERGED:
        return True
    if action in NAMED:
        name = arg.get(NAMED[action])
        # (The PC's own SteamVR settings are set on this PC, not sent to the Frame.)
        if action == 'set_strip_order':
            return name in STRIP_ORDER_KEYS and isinstance(arg.get('order'), list)
        return isinstance(name, str) and (action != 'set_vr_setting' or name in FRAME_SETTINGS)
    if action in ('set_visor', 'set_recording'):
        return isinstance(arg.get('changes'), dict) and bool(arg['changes'])
    if action != 'panel_action':
        return False
    if arg.get('action') == 'strip':
        return isinstance(arg.get('on'), bool)
    if arg.get('action') == 'stripPlace':
        return type(arg.get('place')) is int and -1 <= arg['place'] <= 3
    return arg.get('action') in PANEL_ACTIONS


def _key(action, arg):
    """Changes with the same key replace (or merge into: _combined) one another."""
    if action == 'panel_action':
        return 'wrist:' + (arg.get('bracer') or 'primary') if arg.get('action') == 'wrist' else arg['action']
    return f'{action}:{arg[NAMED[action]]}' if action in NAMED else action


def _combined(action, before, arg):
    if action == 'set_controls':
        changes = {tuple(path): value for path, value in before['changes'] + arg['changes']}
        return {'changes': [[list(path), value] for path, value in changes.items()]}
    if action in MERGED or (action == 'panel_action' and arg.get('action') == 'wrist'):
        return {**before, **arg}
    if action == 'set_visor':
        return {'changes': _merged(before['changes'], arg['changes'])}
    if action == 'set_recording':
        return {'changes': {**before['changes'], **arg['changes']}}
    if action == 'set_capture_parts':
        return {'parts': {**before['parts'], **arg['parts']}}
    if action == 'set_keyboard_theme':
        colors = {**(before['changes'].get('colors') or {}), **(arg['changes'].get('colors') or {})}
        return {'changes': {**before['changes'], **arg['changes'], **({'colors': colors} if colors else {})}}
    return dict(arg)


def _merged(before, change):
    """Visor settings with `change` made (framework/visor.py change_visor), one setting at a time
    however deep; a gaze calibration and a place are whole."""
    out = dict(before) if isinstance(before, dict) else {}
    for key, value in change.items():
        whole = not isinstance(value, dict) or key in ('calibration', 'at', 'open_at')
        out[key] = value if whole else _merged(out.get(key), value)
    return out


def apply(state, action, arg):
    """`state` (a get_state value) as it will be once the Frame takes this change."""
    modules = state.setdefault('config', {}).setdefault('modules', {})
    if action in THEME_ACTIONS:
        custom = modules.setdefault('customization', {'theme': 'classic', 'profiles': []})
        if custom.get('enabled') is False:
            raise ValueError('Customization is disabled')
        if action == 'save_theme':
            save_theme(custom, arg['name'], arg['colors'], arg.get('id'), arg.get('create_id'))
        elif action == 'reset_theme':
            reset_theme(custom, arg['id'])
        elif action == 'delete_theme':
            delete_theme(custom, arg['id'])
        elif action == 'set_theme':
            if not any(theme['id'] == arg['theme'] for theme in theme_catalog(custom)):
                raise ValueError('Unknown theme')
            custom['theme'] = arg['theme']
        else:
            field = 'system_wide' if action == 'set_system_theme' else 'passthrough_theme'
            custom[field] = arg['enabled']
        state['themes'] = theme_catalog(custom)
    elif action in SIMPLE:
        module, key, name = SIMPLE[action]
        modules.setdefault(module, {})[key] = arg.get(name)
    elif action in MERGED:
        modules.setdefault('dock_folders', {}).update({key: arg[key] for key in MERGED[action] if key in arg})
    elif action == 'set_module_enabled':
        module = modules.setdefault(arg['module_id'], {})
        module['enabled'] = arg.get('enabled')
        if arg['module_id'] == 'cooling' and arg.get('enabled') is False:
            module.update(profile='stock', performance='stock')
        if arg['module_id'] == 'capture' and arg.get('enabled') is True and \
                not any(module.get(part, True) is not False for part in CAPTURE_PARTS):
            module.update(record=True, screenshots=True)  # on again with both parts off: both on
    elif action in FOLDER_ACTIONS:
        dock = modules.setdefault('dock_folders', {})
        dock.setdefault('folders', []), dock.setdefault('root_members', [])
        getattr(panel_edits, action)(modules, *(arg.get(name) for name in FOLDER_ACTIONS[action]))
    elif action in COOLING_ACTIONS:
        rule, *names = COOLING_ACTIONS[action]
        getattr(cooling, rule)(modules.setdefault('cooling', {'enabled': True, 'profile': 'stock'}),
                               *(arg.get(name) for name in names))
    elif action in PLAYSPACE_ACTIONS:
        rule, *names = PLAYSPACE_ACTIONS[action]
        conf = playspaces.merged(modules.get('playspaces'))
        getattr(playspaces, rule)(conf, *(arg.get(name) for name in names))
        modules['playspaces'] = conf
    elif action == 'set_capture_parts':
        capture = modules.setdefault('capture', {'enabled': True})
        on = capture.get('enabled', True) is not False
        parts = {part: on and capture.get(part, True) is not False for part in CAPTURE_PARTS}
        parts.update(arg['parts'])
        capture.update(parts, enabled=any(parts.values()))
    elif action == 'set_keyboard_theme':
        custom = modules.setdefault('customization', {'theme': 'classic', 'profiles': []})
        keyboard = dict(custom.get('keyboard') or {})
        for name, value in arg['changes'].items():
            if name == 'colors' and isinstance(value, dict):
                colors = dict(keyboard.get('colors') or {})
                for role, color in value.items():
                    if color is None:
                        colors.pop(role, None)
                    else:
                        colors[role] = color.lower() if isinstance(color, str) else color
                keyboard['colors'] = colors
            else:
                keyboard[name] = value
        custom['keyboard'] = keyboard
    elif action == 'set_strip_item':
        modules.setdefault('control_strip', {}).setdefault('items', {})[arg['item']] = arg.get('enabled')
    elif action == 'set_strip_order':
        modules.setdefault('control_strip', {})[STRIP_ORDER_KEYS[arg['kind']]] = list(arg['order'])
    elif action == 'set_controls':
        modules['controls'] = controls.apply_changes(controls.merged(modules.get('controls')), arg['changes'])
    elif action == 'set_visor':
        state['visor'] = _merged(state.get('visor'), arg['changes'])
    elif action == 'set_recording':
        capture = modules.setdefault('capture', {'enabled': True})
        capture['recording'] = {**(capture.get('recording') or {}), **arg['changes']}
    elif action == 'panel_action':
        panel = state.setdefault('panel_state', {})
        if arg.get('action') == 'zoomTo':
            panel['zoom'] = arg.get('value')
        elif arg.get('action') == 'stripPlace':
            panel.update(stripDetached=True, stripDock=arg.get('place'), stripSized=False)
        elif arg.get('action') == 'strip':
            panel['stripDetached'] = arg['on']
            if not arg['on']:
                panel['stripDock'] = -1
        else:
            change = {key: value for key, value in arg.items() if key not in ('action', 'bracer')}
            name, other = (('wristSecondary', 'wrist') if arg.get('bracer') == 'secondary'
                           else ('wrist', 'wristSecondary'))
            panel[name] = {**(panel.get(name) or {}), **change}
            # The two Bracers are always on different arms.
            if change.get('hand') in ('left', 'right') and isinstance(panel.get(other), dict):
                panel[other] = {**panel[other], 'hand': 'right' if change['hand'] == 'left' else 'left'}
    return state


class OfflineFrame:
    """The remembered state and the queue, for one Frame address."""

    def __init__(self, path=OFFLINE_FILE):
        self.path = Path(path)
        try:
            saved = json.loads(self.path.read_text('utf-8'))
            if not isinstance(saved, dict) or not isinstance(saved.get('pending'), list):
                raise ValueError
        except (OSError, ValueError, UnicodeError):
            saved = {}
        self.host = saved.get('host') if isinstance(saved.get('host'), str) else ''
        self.state = saved.get('state') if isinstance(saved.get('state'), dict) else None
        self.version = saved.get('version') or (self.state or {}).get('version')
        self.frame_vr = saved.get('frame_vr') if isinstance(saved.get('frame_vr'), dict) else None
        statuses = saved.get('statuses')
        self.statuses = {name: value for name, value in (statuses.items() if isinstance(statuses, dict) else ())
                         if name in STATUSES and isinstance(value, dict)}
        self.revision = 0  # changes acknowledged since this window opened
        self.sending = None  # the change on its way to the Frame: later ones do not merge into it
        self.pending = [item for item in saved.get('pending', []) if isinstance(item, dict) and
                        isinstance(item.get('action'), str) and queueable(item['action'], item.get('arg'))]

    def _save(self):
        data = json.dumps({'schema_version': 1, 'version': self.version, 'host': self.host, 'state': self.state, 'frame_vr': self.frame_vr,
                           'statuses': self.statuses, 'pending': self.pending}, ensure_ascii=True, separators=(',', ':'))
        if len(data) > STATE_LIMIT + 1024 * 1024:
            return False
        part = self.path.with_suffix('.part')
        try:
            self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            fd = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, 'w', encoding='utf-8') as handle:
                handle.write(data)
            part.replace(self.path)
            return True
        except OSError:
            return False

    def _for(self, host):
        """Forget what belongs to another Frame address."""
        if host != self.host:
            self.version = None
            self.host, self.state, self.frame_vr, self.pending, self.sending = host, None, None, [], None
            self.statuses = {}

    def has_pending(self, host):
        return host == self.host and bool(self.pending)

    def remember(self, host, state, persist=True):
        """A state the Frame just sent."""
        if not isinstance(state, dict) or 'config' not in state:
            return
        if len(json.dumps(state, ensure_ascii=True)) > STATE_LIMIT:
            return
        self._for(host)
        if version_tuple(state.get('version')):
            self.version = state['version']
        self.state = copy.deepcopy(state)
        if persist:
            self._save()

    def known_version(self, host):
        return self.version if self.host == host and version_tuple(self.version) else None

    def remember_version(self, host, version):
        if version_tuple(version) and version != self.known_version(host):
            self._for(host)
            self.version = version
            self._save()

    def remember_status(self, host, action, value):
        """A module's status reply (STATUSES), for its page while the Frame is away."""
        if action not in STATUSES or not isinstance(value, dict) or host != self.host:
            return
        if action == 'cooling_status':
            value = {**value, **{name: None for name in COOLING_LIVE if name in value}}
        if value != self.statuses.get(action) and len(json.dumps(value, ensure_ascii=True)) <= 1024 * 1024:
            self.statuses[action] = copy.deepcopy(value)
            self._save()

    def status(self, host, action):
        """The remembered status reply for `action`, or None."""
        if host == self.host and action in self.statuses:
            return {**copy.deepcopy(self.statuses[action]), 'offline': True}
        return None

    def controls_status(self, host):
        state = self.shown(host)
        if state is not None:
            return {'settings': controls.merged(state['config']['modules'].get('controls')), 'status': {}, 'offline': True}

    def remember_config(self, host, config):
        """The settings the Frame just sent on their own (the status check): the remembered state
        takes them, so its pages show the same theme as the window while the Frame is away."""
        if host == self.host and self.state is not None and self.state.get('config') != config:
            self.state['config'] = copy.deepcopy(config)
            # The pages take the colours from the theme list that comes with the state.
            self.state['themes'] = theme_catalog(config.get('modules', {}).get('customization', {}))
            self._save()

    def remember_vr(self, host, values):
        """The Frame's own SteamVR settings, as it just sent them."""
        values = {name: values[name] for name in FRAME_SETTINGS if isinstance(values.get(name), (bool, int, float))}
        if values and (host != self.host or values != self.frame_vr):
            self._for(host)
            self.frame_vr = values
            self._save()

    def shown_vr(self, host):
        """The Frame's SteamVR settings with the queued changes on them, or None when not known."""
        if host != self.host or not self.frame_vr:
            return None
        return {**self.frame_vr, **{item['arg']['name']: item['arg'].get('value') for item in self.pending
                                    if item['action'] == 'set_vr_setting'}}

    def shown(self, host, state=None, offline=False):
        """What Frame Controls shows: `state` (or the remembered one) with the queued changes on it.
        Offline, nothing live: no Bracer tracking, no tests."""
        base = state if state is not None else (self.state if host == self.host else None)
        if base is None and offline:
            base = {'bar_defaults': True, 'config': {'modules': {'dock_folders': {}, 'control_strip': {},
                                                                 'customization': {'theme': 'classic'}}}}
        if not isinstance(base, dict):
            return None
        shown = copy.deepcopy(base)
        if host == self.host:
            for item in self.pending:
                try:
                    apply(shown, item['action'], item['arg'])
                except ValueError:
                    # A newer Frame snapshot can remove the target of a pending edit.
                    # The Frame will validate that edit and report the result on replay.
                    continue
        if 'themes' not in shown and 'customization' in shown['config'].get('modules', {}):
            shown['themes'] = theme_catalog(shown['config']['modules']['customization'])
        if offline and isinstance(shown.get('panel_state'), dict):
            shown['panel_state'].update(bracer=None, bracerSecondary=None)
        return shown

    def queue(self, host, action, arg):
        """Keeps a change for later; False when it cannot wait (nothing remembered to show it on)."""
        if not queueable(action, arg):
            return False
        self._for(host)
        bar_edit = (action in ('set_strip_item', 'set_strip_order', 'set_strip_hide_tray', 'set_clock_size', 'set_battery_size')
                    or action == 'set_module_enabled' and arg.get('module_id') == 'control_strip'
                    or action == 'panel_action' and arg.get('action') in ('strip', 'stripPlace')
                    or action == 'set_panel_gaps' and set(arg) == {'bar_gap'})
        if self.state is None and action not in THEME_ACTIONS and not bar_edit:
            return False
        if action == 'set_controls':
            controls.apply_changes(self.controls_status(host)['settings'], arg['changes'])
        if action in THEME_ACTIONS:
            arg = dict(arg)
            if action == 'save_theme' and arg.get('id') is None:
                arg['create_id'] = 'user_' + uuid.uuid4().hex
            apply(self.shown(host, offline=True), action, arg)
        if (action in FOLDER_ACTIONS or action in COOLING_ACTIONS or action in PLAYSPACE_ACTIONS or
                action in ('set_capture_parts', 'set_keyboard_theme')):
            arg = dict(arg)
            # Made here, a new folder or fan profile gets its ID now, so later changes can name it.
            if action == 'create_folder' and arg.get('create_id') is None:
                arg['create_id'] = 'folder_' + uuid.uuid4().hex[:12]
            if action == 'save_cooling_profile' and arg.get('id') is None and arg.get('create_id') is None:
                arg['create_id'] = uuid.uuid4().hex[:12]
            apply(self.shown(host), action, arg)  # its problems now, as the Frame would give them
        before = self.pending.copy()
        key = _key(action, arg)
        candidates = range(len(self.pending))
        if action in ('set_theme', 'set_cooling_profile'):
            # Only straight after another: a choice between saves stays between them.
            candidates = range(max(0, len(self.pending) - 1), len(self.pending))
        elif action in THEME_ACTIONS or action in ORDERED:
            # Saving, selecting, resetting and deleting profiles (and folders) depend on their original order.
            candidates = ()
        elif key in ('strip', 'stripPlace'):
            candidates = range(max(0, len(self.pending) - 1), len(self.pending))
        for index in candidates:
            item = self.pending[index]
            if item is not self.sending and _key(item['action'], item['arg']) == key:
                self.pending[index] = {'action': action, 'arg': _combined(action, item['arg'], arg)}
                break
        else:
            if len(self.pending) >= QUEUE_LIMIT:
                raise ValueError('The offline change queue is full. Connect the Frame to send it.')
            self.pending.append({'action': action, 'arg': dict(arg)})
        if not self._save():
            self.pending = before
            raise ValueError('Could not save the offline change on this PC')
        return True

    def adopt_ids(self, item, config):
        """An older Frame names a new folder or fan profile itself: the changes after it take its name."""
        created = item['arg'].get('create_id')
        modules = config.get('modules', {})
        if item['action'] == 'create_folder' and created:
            found = [f['id'] for f in modules.get('dock_folders', {}).get('folders', [])
                     if f.get('name') == str(item['arg'].get('name', '')).strip()]
            fields = ('folder_id', 'before_folder_id')
        elif item['action'] == 'save_cooling_profile' and created:
            found = [p['id'] for p in modules.get('cooling', {}).get('saved_profiles', [])
                     if p.get('name') == str(item['arg'].get('name', '')).strip()]
            fields = ('id',)
        else:
            return
        if not found or created in found:
            return
        for change in self.pending:
            for field in fields:
                if change is not item and change['arg'].get(field) == created:
                    change['arg'][field] = found[-1]

    def first(self, host):
        self.sending = self.pending[0] if self.has_pending(host) else None
        return self.sending

    def done(self, item):
        """`item` reached the Frame (taken or refused): it leaves the queue."""
        self.sending = None
        self.pending = [other for other in self.pending if other is not item]
        self._save()

    def release(self):
        """The change on its way did not get there: it stays first in the queue."""
        self.sending = None


def offline_frame(window):
    store = getattr(window, '_offline_frame', None)
    if store is None:
        store = window._offline_frame = OfflineFrame()
    return store


class OfflineSync(QObject):
    """Sends the queued changes once the Frame answers again, one at a time."""
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.sending = False
        self.sent = 0
        self.refused = []

    def start(self):
        store = offline_frame(self.window)
        host = self.window.frame_host
        if self.sending:
            return
        item = store.first(host)
        if item is None:
            if self.sent:
                self._finished_all()
            return
        self.sending = True
        frame_link(self.window).call(host, {'id': 1, 'action': item['action'], 'arg': item['arg']},
                                     lambda code, reply: self._answered(item, host, code, reply))

    def _answered(self, item, host, code, reply, checked_duplicate=False):
        self.sending = False
        if code != 0 or host != self.window.frame_host:
            offline_frame(self.window).release()
            return  # Still away: the queue waits for the next time it answers.
        ok = reply.get('ok') is True
        error = '' if ok else str(reply.get('error') or 'Invalid Frame response')
        created = item['arg'].get('create_id') if item['action'] == 'save_theme' else None
        if created and not checked_duplicate and not ok and error == 'A theme already has that name':
            # An older Frame may have created this profile before its connection dropped.
            # Confirm its saved contents before treating a duplicate-name refusal as success.
            self.sending = True
            def checked(status, state):
                value = (state or {}).get('value') or {}
                profiles = value.get('config', {}).get('modules', {}).get('customization', {}).get('profiles', [])
                matches = any(p.get('name') == item['arg']['name'].strip() and p.get('colors') == item['arg']['colors']
                              for p in profiles)
                self._answered(item, host, status, state if matches else reply, checked_duplicate=True)
            frame_link(self.window).call(host, {'id': 1, 'action': 'get_state'}, checked)
            return
        store = offline_frame(self.window)
        store.revision += 1
        value = reply.get('value')
        if ok and isinstance(value, dict) and isinstance(value.get('config'), dict):
            # Older Frames allocate their own ID on create. Subsequent edits must use that ID.
            if created:
                profiles = value['config']['modules']['customization'].get('profiles', [])
                actual = next((p['id'] for p in profiles if p['name'] == item['arg']['name'].strip()), created)
                for change in store.pending:
                    field = 'theme' if change['action'] == 'set_theme' else 'id'
                    if change['action'] in THEME_ACTIONS and change['arg'].get(field) == created:
                        change['arg'][field] = actual
            store.remember(host, value, persist=False)
            if ok:
                store.adopt_ids(item, value['config'])
        elif ok and store.state is not None:
            apply(store.state, item['action'], item['arg'])
            if item['action'] == 'set_vr_setting' and store.frame_vr is not None:
                store.frame_vr[item['arg']['name']] = item['arg'].get('value')
        store.done(item)
        self.sent += 1
        if not ok:
            self.refused.append(error[:150])
        self.start()

    def _finished_all(self):
        sent, refused = self.sent, self.refused
        self.sent, self.refused = 0, []
        message = getattr(self.window, 'message', None)
        if message is not None:
            if refused:
                message.setText(f'The Frame did not take {len(refused)} of {sent} changes made while it was away: ' +
                                refused[0])
            else:
                message.setText(f'Synced {sent} change{"s" if sent != 1 else ""} to the Frame.')
        for bridge in (getattr(self.window, 'frame_bridge', None), getattr(self.window, 'preview_bridge', None)):
            if bridge is not None:
                bridge.refresh()


def offline_sync(window):
    sync = getattr(window, '_offline_sync', None)
    if sync is None:
        sync = window._offline_sync = OfflineSync(window)
    return sync


def frame_away(window):
    """The PC app's last status check found the Frame not answering."""
    return getattr(window, '_frame_online', None) is False
