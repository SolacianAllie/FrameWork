"""FrameWork Controls: what the Frame's aux button, knocks and headset taps do.

This module holds the settings (validated like the rest of the configuration), the catalogue
of actions, the import of an existing Frame Aux Shortcuts or KnockThru setup, and the actions
that run in the service itself. The native helper (native/framework_input.cpp) reads the
button and the poses; framework/input_worker.py connects the two.
"""
import asyncio
import base64
import copy
import json
import os
import re
import signal
import socket
import struct
import subprocess
import time
from pathlib import Path

HOME = Path.home()
CONFIG_HOME = Path(os.environ.get('XDG_CONFIG_HOME', str(HOME / '.config')))
COMMAND_FOLDER = CONFIG_HOME / 'framework' / 'commands'
# Screenshots go to the Screenshots folder in FrameWork's root folder (`folder` ''), unless one is chosen.
# The old default, ~/Pictures/FrameWork, now means that too.
DEFAULT_SCREENSHOT_FOLDER = ''
OLD_SCREENSHOT_FOLDER = '~/Pictures/FrameWork'
SOUNDS = Path('/opt/steamvr/resources/webinterface/dashboard/sounds')
SOUND_OK, SOUND_FAIL = SOUNDS / 'deck_ui_misc_10.wav', SOUNDS / 'activation_change_fail.wav'

AUX_SLOTS = ('press_1', 'press_2', 'press_3', 'press_4', 'press_5', 'long_press')
GESTURE_SLOTS = ('double', 'triple')
KINDS = ('together', 'surface', 'headset')

# id -> (label, group). Order is the order the panel lists them in.
ACTIONS = {
    'none': ('Nothing', 'General'),
    'passthrough_toggle': ('Passthrough on/off', 'Passthrough'),
    'passthrough_style': ('Passthrough style (see-through / room only)', 'Passthrough'),
    'passthrough_peek': ('Passthrough while held', 'Passthrough'),
    'mic_mute_toggle': ('Mute or unmute the microphone', 'Audio'),
    'audio_mirror_toggle': ("Mirror Audio: headset and PC speakers together (on or off)", 'Audio'),
    'vrchat_mute': ('VRChat mute (OSC to the PC)', 'Audio'),
    'media_play_pause': ('Play or pause media', 'Audio'),
    'media_next': ('Next track', 'Audio'),
    'media_previous': ('Previous track', 'Audio'),
    'screenshot': ('Screenshot', 'SteamVR'),
    'record_toggle': ('Start or stop recording', 'Capture'),
    'recenter': ('Recenter the view', 'SteamVR'),
    'playspace_next': ('Next playspace', 'Playspaces'),
    'travel_toggle': ('Travel Mode on/off', 'Playspaces'),
    'dashboard_open': ('Open the SteamVR dashboard', 'SteamVR'),
    'pc_keyboard': ('Type on the PC (open or close the desktop keyboard)', 'Keyboards'),
    'frame_keyboard': ("The PC's keyboard types on the Frame (on or off)", 'Keyboards'),
    'perf_graph_toggle': ("SteamVR's performance graph", 'SteamVR'),
    'brightness_cycle': ('Brightness steps', 'Display'),
    'framework_panel': ('Open or close the FrameWork panel', 'FrameWork'),
    'visor_access': ('Visor Access (interaction on or off)', 'Visor'),
    'visor_unlock': ('Move Visor modules (unlock or lock)', 'Visor'),
    'visor_diagnostics': ('Visor Diagnostics card (show or hide)', 'Visor'),
    'visor_toggle': ('Visor on or off', 'Visor'),
    'visor_quick_check': ('Eye tracking Quick Check', 'Visor'),
    'original_aux': ("SteamVR's own aux action", 'FrameWork'),
}
# Actions that drove other people's apps (Frame Perf Overlay, frameeyeosc), retired: FrameWork
# builds what they did in itself. Saved settings that used them get the nearest of its own.
RETIRED = {'perf_overlay_toggle': 'perf_graph_toggle', 'eye_recenter': 'none', 'eye_fit': 'none', 'eye_relearn': 'none'}
HOLD_ONLY = {'passthrough_peek'}  # needs the button held: the long press only
SHOWN_ON_BAR = {'mic_mute_toggle', 'audio_mirror_toggle'}  # the Command Bar rereads its readings after these
AUX_ONLY = {'original_aux'}
COMMAND_ID = re.compile(r'^[a-z0-9_-]{1,32}$')


def default():
    return {
        'enabled': False,
        'aux': {'enabled': True, 'long_press_ms': 600, 'gap_ms': 350, 'head_pointer_original': False,
                'actions': {'press_1': 'mic_mute_toggle', 'press_2': 'none', 'press_3': 'screenshot',
                            'press_4': 'perf_graph_toggle', 'press_5': 'none', 'long_press': 'recenter'}},
        'knocks': {'enabled': True, 'kinds': {kind: True for kind in KINDS},
                   'actions': {'double': 'passthrough_toggle', 'triple': 'passthrough_style'},
                   'blocked_apps': [], 'calibration': {}},
        'taps': {'enabled': False, 'actions': {'double': 'none', 'triple': 'none'}},
        'feedback': {'haptics': True, 'sounds': True},
        'brightness_levels': [100, 60, 40],
        # to_pc: copied to the paired PC's Screenshots folder (in its FrameWork root) when it can be reached.
        'screenshots': {'folder': DEFAULT_SCREENSHOT_FOLDER, 'to_steam': True, 'to_pc': True},
        'osc': {'host': 'auto', 'port': 9000, 'address': '/input/Voice'},
        'commands': [],
    }


def merged(conf):
    """`conf` over the defaults, so older layouts gain new keys."""
    out = default()
    for key, value in (conf or {}).items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            inner = copy.deepcopy(out[key])
            for k, v in value.items():
                inner[k] = {**inner[k], **v} if isinstance(v, dict) and isinstance(inner.get(k), dict) else v
            out[key] = inner
        else:
            out[key] = value
    for section in ('aux', 'knocks', 'taps'):
        actions = out.get(section, {}).get('actions') if isinstance(out.get(section), dict) else None
        if isinstance(actions, dict):
            for slot, action in list(actions.items()):
                if isinstance(action, str) and action in RETIRED:
                    actions[slot] = RETIRED[action]
    shots = out.get('screenshots')
    if isinstance(shots, dict) and shots.get('folder') == OLD_SCREENSHOT_FOLDER:
        shots['folder'] = DEFAULT_SCREENSHOT_FOLDER
    return out


def _bool(value, what):
    if not isinstance(value, bool):
        raise ValueError(f'{what} must be on or off')


def _action(value, commands, slot, aux):
    if not isinstance(value, str):
        raise ValueError('Invalid action')
    if value.startswith('command:'):
        if value[8:] not in commands:
            raise ValueError('That command does not exist')
        return
    if value not in ACTIONS:
        raise ValueError('Unknown action')
    if value in HOLD_ONLY and slot != 'long_press':
        raise ValueError('Passthrough while held needs the long press')
    if value in AUX_ONLY and not aux:
        raise ValueError("SteamVR's aux action belongs to the aux button")


def valid_folder(folder):
    if (not isinstance(folder, str) or len(folder) > 512 or not folder.startswith('~/') or
            any(part in ('', '.', '..') for part in folder[2:].rstrip('/').split('/'))):
        raise ValueError('Choose a folder in your home folder')
    return folder


def validate(conf):
    """Raises ValueError unless `conf` is a complete, valid Controls setting."""
    if not isinstance(conf, dict) or set(conf) - set(default()):
        raise ValueError('Invalid Controls settings')
    _bool(conf.get('enabled'), 'Controls')
    commands = conf.get('commands', [])
    if not isinstance(commands, list) or len(commands) > 16:
        raise ValueError('Up to 16 commands')
    names = set()
    for command in commands:
        argv = command.get('argv') if isinstance(command, dict) else None
        if (not isinstance(command, dict) or set(command) != {'id', 'name', 'argv'} or
                not COMMAND_ID.fullmatch(str(command.get('id'))) or command['id'] in names or
                not isinstance(command.get('name'), str) or not 1 <= len(command['name'].strip()) <= 40 or
                not isinstance(argv, list) or not 1 <= len(argv) <= 16 or
                any(not isinstance(a, str) or not 0 < len(a) <= 512 or '\0' in a for a in argv)):
            raise ValueError('Invalid command')
        names.add(command['id'])
    names |= {path.name for path in command_folder_entries()}
    aux = conf.get('aux')
    if not isinstance(aux, dict) or set(aux) != {'enabled', 'long_press_ms', 'gap_ms', 'head_pointer_original', 'actions'}:
        raise ValueError('Invalid aux button settings')
    _bool(aux['enabled'], 'The aux button')
    _bool(aux['head_pointer_original'], 'Normal aux with the head pointer')
    if type(aux['long_press_ms']) is not int or not 300 <= aux['long_press_ms'] <= 3000:
        raise ValueError('The long press is 300 to 3000 ms')
    if type(aux['gap_ms']) is not int or not 150 <= aux['gap_ms'] <= 1000:
        raise ValueError('The press gap is 150 to 1000 ms')
    if not isinstance(aux['actions'], dict) or set(aux['actions']) != set(AUX_SLOTS):
        raise ValueError('Invalid aux button actions')
    for slot, value in aux['actions'].items():
        _action(value, names, slot, True)
    for name in ('knocks', 'taps'):
        part = conf.get(name)
        keys = {'enabled', 'actions'} | ({'kinds', 'blocked_apps', 'calibration'} if name == 'knocks' else set())
        if not isinstance(part, dict) or set(part) != keys:
            raise ValueError(f'Invalid {name} settings')
        _bool(part['enabled'], name.capitalize())
        if not isinstance(part['actions'], dict) or set(part['actions']) != set(GESTURE_SLOTS):
            raise ValueError(f'Invalid {name} actions')
        for slot, value in part['actions'].items():
            _action(value, names, slot, False)
    knocks = conf['knocks']
    if not isinstance(knocks['kinds'], dict) or set(knocks['kinds']) != set(KINDS):
        raise ValueError('Invalid knock kinds')
    for value in knocks['kinds'].values():
        _bool(value, 'A knock kind')
    blocked = knocks['blocked_apps']
    if (not isinstance(blocked, list) or len(blocked) > 64 or
            any(not isinstance(a, str) or not 0 < len(a) <= 128 for a in blocked)):
        raise ValueError('Invalid list of games without knocks')
    calibration = knocks['calibration']
    if not isinstance(calibration, dict) or set(calibration) - set(KINDS):
        raise ValueError('Invalid knock calibration')
    for entry in calibration.values():
        if (not isinstance(entry, dict) or set(entry) != {'peak', 'approach'} or
                type(entry['peak']) not in (int, float) or not 10 <= entry['peak'] <= 150 or
                type(entry['approach']) not in (int, float) or not 0 <= entry['approach'] <= 3):
            raise ValueError('Invalid knock calibration')
    feedback = conf.get('feedback')
    if not isinstance(feedback, dict) or set(feedback) != {'haptics', 'sounds'}:
        raise ValueError('Invalid feedback settings')
    for value in feedback.values():
        _bool(value, 'Feedback')
    levels = conf.get('brightness_levels')
    if (not isinstance(levels, list) or not 2 <= len(levels) <= 4 or
            any(type(v) is not int or not 40 <= v <= 125 or v % 5 for v in levels)):
        raise ValueError('Brightness steps are 2 to 4 values from 40 to 125%, in steps of 5')
    shots = conf.get('screenshots')
    if not isinstance(shots, dict) or set(shots) != {'folder', 'to_steam', 'to_pc'}:
        raise ValueError('Invalid screenshot settings')
    if shots['folder'] != DEFAULT_SCREENSHOT_FOLDER:
        valid_folder(shots['folder'])
    _bool(shots['to_steam'], 'Adding screenshots to Steam')
    _bool(shots['to_pc'], 'Copying screenshots to the PC')
    osc = conf.get('osc')
    if (not isinstance(osc, dict) or set(osc) != {'host', 'port', 'address'} or
            not isinstance(osc['host'], str) or not (osc['host'] == 'auto' or _ip(osc['host'])) or
            type(osc['port']) is not int or not 1 <= osc['port'] <= 65535 or
            not isinstance(osc['address'], str) or not re.fullmatch(r'/[A-Za-z0-9_/\-]{1,120}', osc['address'])):
        raise ValueError('Invalid OSC settings')
    return conf


def _ip(text):
    try:
        socket.inet_pton(socket.AF_INET6 if ':' in text else socket.AF_INET, text)
        return True
    except OSError:
        return False


def command_folder_entries(folder=None):
    """Executable files in ~/.config/framework/commands, each offered as an action by its name."""
    folder = Path(folder or COMMAND_FOLDER)
    try:
        return sorted(p for p in folder.iterdir() if p.is_file() and os.access(p, os.X_OK)
                      and COMMAND_ID.fullmatch(p.name))[:32]
    except OSError:
        return []


def catalog(conf):
    """The actions the panel can offer, with the user's commands."""
    items = [{'id': key, 'label': label, 'group': group, 'hold': key in HOLD_ONLY, 'aux': key in AUX_ONLY}
             for key, (label, group) in ACTIONS.items()]
    for command in conf.get('commands', []):
        items.append({'id': 'command:' + command['id'], 'label': command['name'], 'group': 'Commands',
                      'hold': False, 'aux': False})
    for path in command_folder_entries():
        if not any(c['id'] == path.name for c in conf.get('commands', [])):
            items.append({'id': 'command:' + path.name, 'label': path.name, 'group': 'Commands',
                          'hold': False, 'aux': False})
    return items


def apply_changes(conf, changes):
    """`conf` with [[path, value], ...] applied (paths of keys only), validated."""
    if not isinstance(changes, list) or not 1 <= len(changes) <= 32:
        raise ValueError('Invalid Controls change')
    out = copy.deepcopy(conf)
    for change in changes:
        if not isinstance(change, list) or len(change) != 2 or not isinstance(change[0], list) or not change[0]:
            raise ValueError('Invalid Controls change')
        path, value = change
        if any(not isinstance(key, str) or len(key) > 40 for key in path):
            raise ValueError('Invalid Controls change')
        target = out
        for key in path[:-1]:
            if not isinstance(target.get(key), dict):
                raise ValueError('Invalid Controls change')
            target = target[key]
        if path[-1] not in target and not (len(path) == 3 and path[:2] == ['knocks', 'calibration']):
            raise ValueError('Invalid Controls change')
        if value is None and len(path) == 3 and path[:2] == ['knocks', 'calibration']:
            target.pop(path[-1], None)
        else:
            target[path[-1]] = value
    return validate(out)


def helper_config(conf):
    """The native helper's `config` line for these settings."""
    aux, knocks, taps = conf['aux'], conf['knocks'], conf['taps']
    words = ['config', f"aux={int(aux['enabled'])}", f"long_ms={aux['long_press_ms']}", f"gap_ms={aux['gap_ms']}",
             f"head_pointer_original={int(aux['head_pointer_original'])}",
             f"knocks={int(knocks['enabled'] and any(a != 'none' for a in knocks['actions'].values()))}",
             f"taps={int(taps['enabled'] and any(a != 'none' for a in taps['actions'].values()))}",
             f"tap_triple={int(taps['actions']['triple'] != 'none')}",
             'kinds=' + (','.join(k for k in KINDS if knocks['kinds'][k]) or '-')]
    for kind in KINDS:
        entry = knocks['calibration'].get(kind)
        words.append(f"cal.{kind}=" + (f"{entry['peak']:.3f}:{entry['approach']:.3f}" if entry else '-'))
    return ' '.join(words)


# ---- importing Frame Aux Shortcuts and KnockThru -------------------------------------------------

AUX_APP_CONFIG = CONFIG_HOME / 'frame-aux-shortcuts' / 'config.json'
KNOCK_CONFIG = CONFIG_HOME / 'knockthru'
AUX_TYPES = {'none': 'none', 'mic_mute_toggle': 'mic_mute_toggle', 'brightness_cycle': 'brightness_cycle',
             'room_view_toggle': 'passthrough_toggle', 'screenshot': 'screenshot',
             'perf_overlay_toggle': 'perf_graph_toggle', 'dashboard_open': 'dashboard_open',
             'recenter': 'recenter', 'original_aux': 'original_aux', 'media_play_pause': 'media_play_pause',
             'media_next': 'media_next', 'media_previous': 'media_previous', 'eye_recenter': 'none',
             'eye_fit': 'none', 'eye_relearn': 'none'}
KNOCK_ACTIONS = {'passthrough': 'passthrough_toggle', 'style': 'passthrough_style', 'perf_graph': 'perf_graph_toggle',
                 'none': 'none'}


def _read_json(path):
    try:
        value = json.loads(Path(path).read_text('utf-8'))
        return value if isinstance(value, dict) else None
    except (OSError, ValueError, UnicodeError):
        return None


def import_existing(conf, aux_config=AUX_APP_CONFIG, knock_folder=KNOCK_CONFIG):
    """`conf` with what Frame Aux Shortcuts and KnockThru are set to do; and what was found."""
    out, found = copy.deepcopy(conf), []
    aux = _read_json(aux_config)
    if aux:
        found.append('Frame Aux Shortcuts')
        commands = []
        for item in aux.get('commands', []) if isinstance(aux.get('commands'), list) else []:
            ident = str(item.get('id', '')) if isinstance(item, dict) else ''
            argv = item.get('argv') if isinstance(item, dict) else None
            if COMMAND_ID.fullmatch(ident) and isinstance(argv, list) and argv and all(isinstance(a, str) for a in argv):
                commands.append({'id': ident, 'name': str(item.get('name') or ident)[:40], 'argv': argv[:16]})
        osc = None
        for command in list(commands):  # its VRChat preset is FrameWork's VRChat mute
            if command['argv'][:2] == ['frame-aux-shortcuts', '--send-osc'] and len(command['argv']) >= 4:
                target, address = command['argv'][2], command['argv'][3]
                host, _, port = target.rpartition(':')
                osc = {'host': host if host != 'auto' and _ip(host) else 'auto',
                       'port': int(port) if port.isdigit() else 9000, 'address': address}
                commands.remove(command)
        out['commands'] = commands[:16]
        if osc and re.fullmatch(r'/[A-Za-z0-9_/\-]{1,120}', osc['address']):
            out['osc'] = osc
        for slot in AUX_SLOTS:
            entry = (aux.get('actions') or {}).get(slot)
            kind = entry.get('type') if isinstance(entry, dict) else None
            if kind == 'command':
                ident = str(entry.get('command', ''))
                if any(c['id'] == ident for c in out['commands']):
                    out['aux']['actions'][slot] = 'command:' + ident
                elif osc:
                    out['aux']['actions'][slot] = 'vrchat_mute'
            elif kind in AUX_TYPES:
                out['aux']['actions'][slot] = AUX_TYPES[kind]
        taps = aux.get('actions') or {}
        for slot, key in (('double', 'tap_2'), ('triple', 'tap_3')):
            entry = taps.get(key)
            kind = entry.get('type') if isinstance(entry, dict) else None
            if kind in AUX_TYPES and AUX_TYPES[kind] not in AUX_ONLY:
                out['taps']['actions'][slot] = AUX_TYPES[kind]
        out['taps']['enabled'] = any(v != 'none' for v in out['taps']['actions'].values())
        for key, low, high in (('long_press_ms', 300, 3000), ('multi_press_gap_ms', 150, 1000)):
            if type(aux.get(key)) is int and low <= aux[key] <= high:
                out['aux']['long_press_ms' if key == 'long_press_ms' else 'gap_ms'] = aux[key]
        if isinstance(aux.get('original_aux_on_head_pointer'), bool):
            out['aux']['head_pointer_original'] = aux['original_aux_on_head_pointer']
        levels = aux.get('brightness_levels')
        if isinstance(levels, list) and 2 <= len(levels) <= 4 and all(type(v) is int and 40 <= v <= 125 and not v % 5 for v in levels):
            out['brightness_levels'] = levels
        if isinstance(aux.get('screenshot_to_steam'), bool):
            out['screenshots']['to_steam'] = aux['screenshot_to_steam']
        if isinstance((aux.get('sound') or {}).get('enabled'), bool):
            out['feedback']['sounds'] = aux['sound']['enabled']
    knock_config = _read_json(Path(knock_folder) / 'config.json')
    calibration = _read_json(Path(knock_folder) / 'calibration.json')
    if knock_config is not None or calibration is not None:
        found.append('KnockThru')
        knock_config = knock_config or {}
        kinds = knock_config.get('knock_types')
        if isinstance(kinds, list):
            out['knocks']['kinds'] = {kind: kind in kinds for kind in KINDS}
        blocked = knock_config.get('blocked_apps')
        if isinstance(blocked, list):
            out['knocks']['blocked_apps'] = [a for a in blocked if isinstance(a, str) and 0 < len(a) <= 128][:64]
        actions = knock_config.get('knock_actions')  # {kind: {"2": action, "3": action}}
        if isinstance(actions, dict):
            for slot, count in (('double', '2'), ('triple', '3')):
                for kind in KINDS:
                    value = actions.get(kind, {}).get(count) if isinstance(actions.get(kind), dict) else None
                    if isinstance(value, str) and value in KNOCK_ACTIONS:
                        out['knocks']['actions'][slot] = KNOCK_ACTIONS[value]
                        break
        if isinstance(knock_config.get('sounds'), bool) and not aux:
            out['feedback']['sounds'] = knock_config['sounds']
        for kind in KINDS:
            entry = (calibration or {}).get(kind)
            if (isinstance(entry, dict) and type(entry.get('peak')) in (int, float) and
                    type(entry.get('approach')) in (int, float)):
                out['knocks']['calibration'][kind] = {'peak': round(max(10.0, min(150.0, entry['peak'])), 3),
                                                      'approach': round(max(0.0, min(3.0, entry['approach'])), 3)}
        out['knocks']['enabled'] = not (_read_json(Path(knock_folder) / 'state.json') or {}).get('paused', False)
    validate(out)
    return out, found


# ---- the apps FrameWork replaces ------------------------------------------------------------------

AUX_SERVICES = ('frame-aux-shortcuts.service', 'frame-aux-shortcuts-panel.service')


def _systemctl(*args):
    try:
        result = subprocess.run(['systemctl', '--user', *args], capture_output=True, text=True, timeout=15, check=False)
        return result.returncode, result.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return 1, ''


def knockthru_binary(folder=None):
    manifest = _read_json(Path(folder or KNOCK_CONFIG) / 'app.vrmanifest') or {}
    for app in manifest.get('applications', []) if isinstance(manifest.get('applications'), list) else []:
        path = app.get('binary_path_linux_arm') or app.get('binary_path_linux') if isinstance(app, dict) else None
        if isinstance(path, str) and Path(path).is_file():
            return Path(path)
    return None


def process_running(name):
    """A process whose kernel name (/proc/<pid>/comm, 15 characters at most) is `name`."""
    return bool(pids(name))


def pids(name):
    out = []
    for entry in Path('/proc').iterdir():
        if entry.name.isdigit():
            try:
                if (entry / 'comm').read_text().strip() == name[:15]:
                    out.append(int(entry.name))
            except OSError:
                continue
    return out


def replaced_apps():
    """What is left of the apps Controls replaces: running, enabled, installed."""
    aux_state = {service: _systemctl('is-enabled', service)[1] or 'not-found' for service in AUX_SERVICES}
    return {
        'aux_shortcuts': {'running': process_running('frame-aux-shortcuts'),
                          'enabled': any(v == 'enabled' for v in aux_state.values()),
                          'installed': any(v != 'not-found' for v in aux_state.values()),
                          'config': AUX_APP_CONFIG.is_file()},
        'knockthru': {'running': process_running('knockthru'), 'registered': (KNOCK_CONFIG / 'app.vrmanifest').is_file(),
                      'config': (KNOCK_CONFIG / 'calibration.json').is_file() or (KNOCK_CONFIG / 'config.json').is_file()},
    }


def stop_replaced_apps():
    """Stops Frame Aux Shortcuts and KnockThru and keeps them from starting again; nothing is deleted.

    Frame Aux Shortcuts gives the aux button back to SteamVR when it stops; KnockThru's own
    `--uninstall` removes its SteamVR registration and autostart and keeps its files and settings."""
    done = []
    if _systemctl('disable', '--now', *AUX_SERVICES)[0] == 0:
        done.append('Frame Aux Shortcuts stopped and disabled')
    knock = knockthru_binary()
    control = knock.with_name('knockthru-ctl') if knock else None
    if control and control.is_file():
        try:
            subprocess.run([str(control), '--uninstall'], capture_output=True, timeout=30, check=False)
            done.append('KnockThru stopped and unregistered from SteamVR')
        except (OSError, subprocess.TimeoutExpired):
            pass
    for pid in pids('knockthru'):
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
    return done


# ---- actions that run in the service ---------------------------------------------------------------

def brightness_gain(percent):
    ratio = percent / 100
    return ratio ** 2.2 if percent < 100 else ratio


def next_brightness(levels, gain):
    """The step after the one nearest `gain`."""
    nearest = min(range(len(levels)), key=lambda i: (abs(brightness_gain(levels[i]) - gain), i))
    return levels[(nearest + 1) % len(levels)]


def _busctl(*args, timeout=3):
    result = subprocess.run(['busctl', '--user', *args], capture_output=True, text=True, timeout=timeout, check=False)
    if result.returncode:
        raise ValueError((result.stderr.strip() or 'The media player did not answer')[:120])
    return result.stdout


_last_player = {'name': ''}


def media(action):
    """Play/pause, next or previous on the MPRIS player that is playing (else the last one used)."""
    names = re.findall(r'^(org\.mpris\.MediaPlayer2\.\S+)', _busctl('list', '--no-legend'), re.M)
    if not names:
        raise ValueError('No media player is open')
    status = {}
    for name in names:
        try:
            out = _busctl('get-property', name, '/org/mpris/MediaPlayer2', 'org.mpris.MediaPlayer2.Player',
                          'PlaybackStatus', timeout=1)
            status[name] = out.split('"')[1] if '"' in out else ''
        except (ValueError, subprocess.TimeoutExpired):
            status[name] = ''
    order = sorted(names, key=lambda n: (status[n] != 'Playing', n != _last_player['name'], status[n] != 'Paused'))
    player = order[0]
    method = {'media_next': 'Next', 'media_previous': 'Previous'}.get(action, 'PlayPause')
    _busctl('call', player, '/org/mpris/MediaPlayer2', 'org.mpris.MediaPlayer2.Player', method)
    _last_player['name'] = player
    return player.rsplit('.', 1)[-1]


def osc_message(address, value):
    def pad(data):
        return data + b'\0' * (4 - len(data) % 4)
    return pad(address.encode('ascii')) + pad(b',i') + struct.pack('>i', value)


def send_osc(host, port, address, hold=0.1):
    """A press on an OSC button: 1, then 0 (VRChat's mute toggles on the press)."""
    family = socket.AF_INET6 if ':' in host else socket.AF_INET
    with socket.socket(family, socket.SOCK_DGRAM) as sock:
        sock.sendto(osc_message(address, 1), (host, port))
        time.sleep(hold)
        sock.sendto(osc_message(address, 0), (host, port))
    return host


def run_command(argv):
    """Starts `argv` without a shell and without waiting for it."""
    subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     start_new_session=True, close_fds=True, cwd=str(HOME))
    return Path(argv[0]).name


def play_sound(ok):
    path = SOUND_OK if ok else SOUND_FAIL
    if path.is_file():
        try:
            subprocess.Popen(['pw-play', str(path)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError:
            pass


# ---- SteamVR's mailbox (Room View) ----------------------------------------------------------------

MAILBOX_PORT = 27062


async def mailbox_send(target, message, timeout=1.5):
    """Sends one JSON message to a SteamVR mailbox through vrwebhelper's local WebSocket.

    Room View has no public OpenVR call; SteamVR's own dashboard switches it with this mailbox
    message (as Frame Aux Shortcuts does). An unannounced interface, so a SteamVR update can
    break it: the caller confirms the switch and falls back to pressing Steam's button."""
    reader, writer = await asyncio.wait_for(asyncio.open_connection('127.0.0.1', MAILBOX_PORT), timeout)
    try:
        key = base64.b64encode(os.urandom(16)).decode('ascii')
        writer.write((f'GET / HTTP/1.1\r\nHost: 127.0.0.1:{MAILBOX_PORT}\r\nUpgrade: websocket\r\n'
                      f'Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n'
                      f'Origin: http://127.0.0.1:{MAILBOX_PORT}\r\n\r\n').encode('ascii'))
        await writer.drain()
        header = await asyncio.wait_for(reader.readuntil(b'\r\n\r\n'), timeout)
        if b' 101 ' not in header.split(b'\r\n', 1)[0]:
            raise ConnectionError('SteamVR refused the mailbox connection')
        for text in (f'mailbox_open framework_controls/{os.getpid()}',
                     f'mailbox_send {target} ' + json.dumps(message, separators=(',', ':')),
                     'websocket_close'):
            data, mask = text.encode('utf-8'), os.urandom(4)
            head = bytes([0x81]) + (bytes([0x80 | len(data)]) if len(data) < 126 else bytes([0x80 | 126]) + struct.pack('!H', len(data)))
            writer.write(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))
        await writer.drain()
        if writer.can_write_eof():
            writer.write_eof()
        try:  # read until SteamVR closes, so nothing sent is dropped by an early reset
            await asyncio.wait_for(reader.read(4096), 0.5)
        except (TimeoutError, OSError):
            pass
    finally:
        writer.close()
        try:
            await writer.wait_closed()
        except OSError:
            pass


async def set_room_view(enabled):
    await mailbox_send('vrcompositor_systemlayer', {'type': 'set_camera_roomview_enabled', 'enabled': bool(enabled)})
