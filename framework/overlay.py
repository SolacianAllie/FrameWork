"""Optional independent OpenVR panel worker using Qt WebEngine on the Frame.

The worker is a child process with a private JSON-lines pipe. It never listens on a
network socket; native app actions still pass through FrameWork's validated RPCs.
"""

import asyncio
import json
import logging
import math
import os
import re
import time
from pathlib import Path
from . import storage
from .config import MODULE_PAGES
from .desktop_keys import decode as decode_desktop_keys, split_unfinished
from .screen_docking import validate_bracer_spots
from .visor import GAZE_STATES

LOG = logging.getLogger('framework.overlay')
KEYBOARD_TRACE = ('FrameWork keyboard', 'ShowKeyboardForOverlay')  # native stderr lines kept at INFO
ROOT = Path(__file__).resolve().parents[1]
BINARY = ROOT / 'native' / 'frame_overlay'
HTML = ROOT / 'native' / 'panel.html'
PIPE_LIMIT = 2 * 1024 * 1024
ICON_LIMIT = 100_000
# Aggregate thumbnail bytes per state message, well under PIPE_LIMIT so the layout
# itself (bounded by the server's request limits) always fits alongside the icons.
ICON_BUDGET = 1_200_000
WARM_CHECK_SECONDS = 8
# A new panel's placement, as Placement{} in frame_overlay.cpp (Reset Panel).
DEFAULT_PLACEMENT = {
    'width': 0.48,
    'height': 0.576,
    'zoom': 0.81,
    'right': 0.0,
    'up': -0.10,
    'ahead': 0.85,
    'ratio': 0.55,
}
DEFAULT_STRIP = {'detached': False, 'right': 0.0, 'up': 0.25, 'ahead': 0.85, 'dock': -1}


_compositor_pids = {}  # proc root -> the vrcompositor PID last found there


def _is_compositor(entry):
    try:
        return (entry / 'comm').read_text('utf-8').strip() == 'vrcompositor'
    except OSError:
        return False


def steamvr_running(proc_root=Path('/proc')):
    """True while SteamVR's compositor is up; the helper cannot start without it.

    Checked every few seconds by two watchers. The compositor's PID is remembered, so the usual
    check reads one file instead of every process's name (about 500 on the Frame, 8 ms of CPU)."""
    known = _compositor_pids.get(proc_root)
    if known is not None and _is_compositor(proc_root / known):
        return True
    _compositor_pids.pop(proc_root, None)
    try:
        entries = list(proc_root.iterdir())
    except OSError:
        return False
    for entry in entries:
        if entry.name.isdigit() and _is_compositor(entry):
            _compositor_pids[proc_root] = entry.name
            return True
    return False


# Panel size (metres), gaze-relative offsets, text zoom and Steam-window attachment;
# mirrors Placement::load in frame_overlay.cpp.
PLACEMENT_LIMITS = {'width': (0.22, 1.40), 'right': (-2.0, 2.0), 'up': (-2.0, 2.0), 'ahead': (0.3, 3.0)}
PLACEMENT_OPTIONAL = {'height': (0.20, 1.40), 'zoom': (0.6, 2.0), 'ratio': (0.25, 2.5)}
# Docked places that keep a panel size of their own (Placement::Size).
PLACE_NAMES = ('steam', 'monitor', 'above')
# A docked Command Bar saved with this width keeps the window's whole width (the helper's kBarFull).
BAR_FULL_WIDTH = 8.0
# The helper's Bracer button defaults (WristSettings).
# Placed on the inner wrist (the settings' "Inner Wrist" starting place).
DEFAULT_WRIST = {
    'on': True,
    'hand': 'left',
    'place': 'inner',
    'size': 0.045,
    'angle': 45.0,
    'side': -0.035,
    'lift': 0.055,
    'along': 0.19,
    'tilt': 0.0,
    'roll': 65.0,
    'spin': 60.0,
    'touch': 0.015,
    'rail': ['home', 'cooling', 'diagnostics', 'manage', 'accessibility'],
    'railSize': 0.045,
    'railStep': 0.04,
    'buttonSizingKnown': True,
    'rotationKnown': True,
    'railTurn': 0.0,
    'panelWidth': 0.22,
    'panelHeight': 0.16,
    'panelZoom': 1.0,
    'panelX': 0.0,
    'panelY': 0.01,
    'panelZ': 0.0,
    'panelTilt': 0.0,
    'panelTurn': 0.0,
    'panelRoll': 0.0,
    'panelInput': 'both',
    'buttonInput': 'touch',
    'locked': True,
    'anim': 220.0,
    'retractAway': False,
    'retractAfter': 0.0,
    'frameworkButton': True,
    'bracerRadius': 0.065,
    'bracerLength': 0.36,
    'bracerScale': 1.0,
    'bracerFlare': 0.0,
    'buttonRotation': 0.0,
    'buttonRotations': {},
    'handleFace': -1,
    'handleKnown': True,
    'handleAlong': 0.5,
    'handleOffset': 0.025,
    'handleRotation': 0.0,
    'handleGuide': True,
    'shellOpacity': 0.045,
    'placements': {},
    'keyboardKeep': False,
    'keyboardWidth': 0.40,
    'keyboardX': 0.0,
    'keyboardY': -0.06,
    'keyboardZ': 0.04,
    'keyboardTilt': 0.0,
    'keyboardTurn': 0.0,
    'keyboardRoll': 0.0,
}
DEFAULT_SECONDARY_WRIST = {
    **DEFAULT_WRIST,
    'on': False,
    'hand': 'right',
    'frameworkButton': False,
    'rail': ['home', 'manage'],
    'screensKnown': True,
}
# The Bracer button: on, hand, size (m), viewing angle (degrees from facing the head), its place
# on the controller (m: across it, up from it, back along it towards the wrist), its turn
# (degrees about each of those lines) and how near (m) the other controller's tip presses it.
# Pressed, it extends the `rail` modules' buttons down the arm (size, spacing, direction); a
# module (Settings too) opens in a panel rising from the arm (size, text size, place and turn),
# used by touch, SteamVR's laser or both (`panelInput`). `anim`: how long each motion takes (ms;
# 0 for none). The arm retracts when its button is pressed, and by itself if chosen: out of view
# (`retractAway`) or after `retractAfter` seconds with nothing open (0: never).
WRIST_LIMITS = {
    'size': (0.025, 0.08),
    'angle': (15.0, 80.0),
    'side': (-0.30, 0.30),
    'lift': (-0.20, 0.30),
    'along': (-0.15, 0.60),
    'tilt': (-90.0, 90.0),
    'roll': (-180.0, 180.0),
    'spin': (-180.0, 180.0),
    'touch': (0.005, 0.06),
    'railSize': (0.02, 0.06),
    'railStep': (0.025, 0.10),
    'railTurn': (-180.0, 180.0),
    'panelWidth': (0.10, 0.50),
    'panelHeight': (0.08, 0.40),
    'panelZoom': (0.5, 2.0),
    'panelX': (-0.30, 0.30),
    'panelY': (-0.20, 0.30),
    'panelZ': (-0.10, 0.20),
    'panelTilt': (-90.0, 90.0),
    'panelTurn': (-90.0, 90.0),
    'panelRoll': (-180.0, 180.0),
    'anim': (0.0, 800.0),
    'retractAfter': (0.0, 600.0),
    'buttonRotation': (-180.0, 180.0),
    'handleAlong': (0.0, 1.0),
    'handleOffset': (0.0, 0.15),
    'handleRotation': (-180.0, 180.0),
    'bracerRadius': (0.03, 0.12),
    'bracerLength': (0.12, 0.60),
    'bracerScale': (0.5, 2.0),
    'bracerFlare': (0.0, 0.10),
    'shellOpacity': (0.0, 0.35),
    # SteamVR's keyboard carried on this arm: its width and place from the FrameWork button.
    'keyboardWidth': (0.15, 0.80),
    'keyboardX': (-0.60, 0.60),
    'keyboardY': (-0.60, 0.60),
    'keyboardZ': (-0.40, 0.50),
    'keyboardTilt': (-180.0, 180.0),
    'keyboardTurn': (-90.0, 90.0),
    'keyboardRoll': (-180.0, 180.0),
}
# Modules the arm can hold (the helper's kRailPages), at most once each.
WRIST_QUICK_ACTIONS = ('bracer_lock', 'bracer_home', 'panel_toggle')
WRIST_RETIRED_ACTIONS = ('bracer_move',)
# Buttons for pages that moved: a saved one becomes the page's new home (unless that is on the arm already).
WRIST_RENAMED = {'tweaks': 'manage'}
WRIST_PAGES = (*MODULE_PAGES, 'manage', 'accessibility', *WRIST_QUICK_ACTIONS)
# A button that runs one of Controls' actions (the user's own commands too): `run:<action>`.
# The helper sends its press back as `controls_bracer_run` (WristMenu::runAction).
WRIST_RUN = re.compile(r'^run:(command:)?[a-z0-9_-]{1,32}$')
WRIST_RUN_LIMIT = 16


def renamed_keys(values):
    """A button's saved rotation or spot follows it to its new page (WRIST_RENAMED)."""
    result = {key: value for key, value in values.items() if key not in WRIST_RENAMED}
    for old, new in WRIST_RENAMED.items():
        if old in values and new not in result:
            result[new] = values[old]
    return result


def wrist_page(key):
    return key in WRIST_PAGES or (isinstance(key, str) and bool(WRIST_RUN.fullmatch(key)))


WRIST_INPUTS = ('touch', 'laser', 'both')
# Which side of the wrist the button is on: the inner wrist, or the back like a watch. The other
# side's own placement (these keys) is kept as `otherSide` for switching back.
WRIST_PLACES = ('inner', 'watch')
WRIST_PLACE_KEYS = ('side', 'lift', 'along', 'tilt', 'roll', 'spin', 'railTurn',
                    'panelX', 'panelY', 'panelZ', 'panelTilt', 'panelTurn', 'panelRoll')
# Settings of the floating Settings window (November 13, replaced by the arm panel): accepted in
# saved placements and dropped.
WRIST_RETIRED = {'floatWidth', 'floatDistance', 'floatDrop', 'keyboardMount', 'keyboardRoom'}
# Changing these moves the Bracer's buttons: their slots are worked out again.
BRACER_FIT = {'bracerRadius', 'bracerLength', 'bracerFlare', 'size', 'railSize', 'railStep', 'frameworkButton', 'rail'}
# These need a native panel that reported the Bracer cuff when it started (bracer_features): one
# started by an older FrameWork cannot take them until SteamVR starts it again.
BRACER_RUNTIME = {'placements', 'frameworkButton', 'bracerRadius', 'bracerLength', 'bracerScale', 'bracerFlare',
                  'shellOpacity'}


# A Bracer's on/off settings, and every setting it saves.
WRIST_SWITCHES = ('on', 'locked', 'retractAway', 'screensKnown', 'frameworkButton', 'handleGuide', 'handleKnown',
                  'buttonSizingKnown', 'rotationKnown', 'keyboardKeep')
WRIST_KEYS = {*WRIST_SWITCHES, 'hand', 'rail', 'panelInput', 'buttonInput', 'place', 'otherSide', 'homes',
              'placements', 'buttonRotations', 'handleFace', *WRIST_LIMITS, *WRIST_RETIRED}


def valid_wrist(value):
    if not isinstance(value, dict) or set(value) - WRIST_KEYS:
        return None
    result = {}
    for key in WRIST_SWITCHES:
        if key in value:
            if not isinstance(value[key], bool):
                return None
            result[key] = value[key]
    if 'handleFace' in value:
        # A rail (0-7), or -1: the Bottom Inner rail of the Bracer's fit, worked out by the overlay.
        if type(value['handleFace']) is not int or not -1 <= value['handleFace'] < 8:
            return None
        result['handleFace'] = value['handleFace']
    if 'hand' in value:
        if value['hand'] not in ('left', 'right'):
            return None
        result['hand'] = value['hand']
    if 'place' in value:
        if value['place'] not in WRIST_PLACES:
            return None
        result['place'] = value['place']

    def place(other):
        if not isinstance(other, dict) or set(other) - set(WRIST_PLACE_KEYS):
            return None
        return valid_wrist(other)

    if 'otherSide' in value:
        result['otherSide'] = place(value['otherSide'])
        if result['otherSide'] is None:
            return None
    # Each side's Default Location, as the user set it.
    if 'homes' in value:
        homes = value['homes']
        if not isinstance(homes, dict) or set(homes) - set(WRIST_PLACES):
            return None
        result['homes'] = {side: place(spot) for side, spot in homes.items()}
        if None in result['homes'].values():
            return None
    for key in ('panelInput', 'buttonInput'):
        if key in value:
            if value[key] not in WRIST_INPUTS:
                return None
            result[key] = value[key]
    if 'rail' in value:
        rail = value['rail']
        if (
            not isinstance(rail, list)
            or not 0 <= len(rail) <= len(WRIST_PAGES) + len(WRIST_RETIRED_ACTIONS) + WRIST_RUN_LIMIT
            or any(not wrist_page(page) and page not in WRIST_RETIRED_ACTIONS for page in rail)
            or len(set(rail)) != len(rail)
            or sum(page.startswith('run:') for page in rail) > WRIST_RUN_LIMIT
        ):
            return None
        result['rail'] = list(
            dict.fromkeys(WRIST_RENAMED.get(page, page) for page in rail if page not in WRIST_RETIRED_ACTIONS)
        )
    if 'buttonRotations' in value:
        rotations = value['buttonRotations']
        if (
            not isinstance(rotations, dict)
            or any(key != 'framework' and not wrist_page(key) and key not in WRIST_RETIRED_ACTIONS for key in rotations)
            or any(
                type(angle) not in (int, float) or not math.isfinite(angle) or not -180 <= angle <= 180
                for angle in rotations.values()
            )
        ):
            return None
        result['buttonRotations'] = renamed_keys(
            {key: round(float(angle), 4) for key, angle in rotations.items() if key not in WRIST_RETIRED_ACTIONS}
        )
    if 'placements' in value:
        spots = value['placements']
        if not isinstance(spots, dict) or any(
            key != 'framework' and not wrist_page(key) and key not in WRIST_RETIRED_ACTIONS for key in spots
        ):
            return None
        clean = {}
        for key, spot in spots.items():
            if (
                not isinstance(spot, dict)
                or set(spot) != {'face', 'along', 'across'}
                or type(spot['face']) is not int
                or not 0 <= spot['face'] < 8
            ):
                return None
            if any(
                type(spot[k]) not in (int, float) or not math.isfinite(spot[k]) or not low <= spot[k] <= high
                for k, low, high in (('along', 0, 0.60), ('across', -0.12, 0.12))
            ):
                return None
            if key not in WRIST_RETIRED_ACTIONS:
                clean[key] = dict(spot)
        result['placements'] = renamed_keys(clean)
    for key, (low, high) in WRIST_LIMITS.items():
        if key not in value:
            continue
        number = value[key]
        if type(number) not in (int, float) or not math.isfinite(number) or not low <= number <= high:
            return None
        result[key] = round(float(number), 4)
    return result


def bracer_slots(wrist):
    pitch = max(wrist.get('railStep', 0.04), max(wrist.get('size', 0.045), wrist.get('railSize', 0.03)) * 1.08)
    return max(1, math.floor(wrist.get('bracerLength', 0.36) / pitch + 1e-6))


def bracer_snap(wrist, spot):
    length, count = wrist.get('bracerLength', 0.36), bracer_slots(wrist)
    slot = max(0, min(count - 1, math.floor(spot['along'] / length * count)))
    return {'face': spot['face'], 'along': (slot + 0.5) * length / count, 'across': 0.0}


def bracer_point(wrist, spot):
    theta = spot['face'] * math.pi / 4
    radius = wrist.get('bracerRadius', 0.065) + wrist.get('bracerFlare', 0) * spot['along'] / wrist.get(
        'bracerLength', 0.36
    )
    return (math.sin(theta) * radius, spot['along'], math.cos(theta) * radius)


# Where unplaced buttons go: the FrameWork button first, then the rail list, filling the Top rail
# from the wrist, then Top Inner, Inner, Bottom Inner, Bottom, Bottom Outer, Outer and Top Outer.
BRACER_RAIL_SEQUENCE = (0, 7, 6, 5, 4, 3, 2, 1)


def _vec(op, *vs):
    return tuple(op(*parts) for parts in zip(*vs))


def _unit(v):
    n = math.sqrt(sum(c * c for c in v)) or 1.0
    return tuple(c / n for c in v)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _turn(a, b, degrees):
    r = math.radians(degrees)
    c, d = math.cos(r), math.sin(r)
    return _vec(lambda x, y: x * c + y * d, a, b), _vec(lambda x, y: y * c - x * d, a, b)


def bracer_rail_face(wrist, order):
    """The face of the rail named by `order` (0 Top, 2 Outer, 4 Bottom, 6 Inner) for this fit, as the
    overlay (WristSettings::railFace) and the page (cuffRails) work it out."""
    mirror = -1 if wrist.get('hand') == 'right' else 1
    x, y, face = (1.0, 0.0, 0.0), (0.0, 0.0, -1.0), (0.0, 1.0, 0.0)
    y, face = _turn(y, face, wrist.get('tilt', 0) or 0)
    face, x = _turn(face, x, wrist.get('roll', 65) * mirror)
    x, y = _turn(x, y, wrist.get('spin', 60) * mirror)
    down = _unit(_vec(lambda a, b: a * -math.sin(math.pi / 3) * mirror - b * math.cos(math.pi / 3), x, y))
    r = math.radians((wrist.get('railTurn', 0) or 0) * mirror)
    down = _unit(_vec(lambda a, b: a * math.cos(r) + b * math.sin(r), down, _cross(face, down)))
    if down[2] < -1e-6 or (abs(down[2]) <= 1e-6 and down[1] < 0):
        down = tuple(-c for c in down)
    circum = _unit(_cross(face, down))
    flat = lambda v: _vec(lambda a, b: a - b * _dot(v, down), v, down)
    up = flat((0.0, 1.0, 0.0))
    if math.sqrt(_dot(up, up)) < 0.2:
        up = flat((0.0, 0.0, -1.0))
    up = _unit(up)
    away = (1.0, 0.0, 0.0) if wrist.get('hand') == 'right' else (-1.0, 0.0, 0.0)
    side = _unit(_cross(up, down))
    outer = tuple(-c for c in side) if _dot(side, away) < -1e-4 else side

    def angle(f):
        t = f * math.pi / 4
        radial = _vec(lambda a, b: a * math.sin(t) + b * math.cos(t), circum, face)
        return math.atan2(_dot(radial, outer), _dot(radial, up))

    turn = -1 if math.sin(angle(1) - angle(0)) < 0 else 1
    first = math.floor(angle(0) / (math.pi / 4) + 0.5)
    return ((order - first) * turn) % 8


def bracer_spots(wrist):
    """The same unscaled cuff coordinates used for drawing and touch/drop tests."""
    length, count = wrist.get('bracerLength', 0.36), bracer_slots(wrist)
    rail = wrist.get('rail', DEFAULT_WRIST['rail'])
    keys = (['framework'] if wrist.get('frameworkButton', True) else []) + rail
    faces = {}
    result = {}
    for key in keys:
        index = rail.index(key) + 1 if key in rail else 0
        spot = wrist.get('placements', {}).get(key)
        if spot is None:
            order = BRACER_RAIL_SEQUENCE[(index // count) % 8]
            if order not in faces:
                faces[order] = bracer_rail_face(wrist, order)
            spot = {'face': faces[order], 'along': (index % count + 0.5) * length / count, 'across': 0}
        result[key] = bracer_snap(wrist, spot)
    return result


def pack_bracer_slots(wrist):
    placed, result = [], {}
    count, length = bracer_slots(wrist), wrist.get('bracerLength', 0.36)
    for key, wanted in bracer_spots(wrist).items():
        size = wrist.get('size', 0.045) if key == 'framework' else wrist.get('railSize', 0.03)

        def free(spot):
            return all(
                math.dist(bracer_point(wrist, spot), bracer_point(wrist, other)) >= (size + other_size) * 0.51 - 1e-9
                for other, other_size in placed
            )

        best = wanted
        if not free(best):
            candidates = [
                {'face': face, 'along': (slot + 0.5) * length / count, 'across': 0.0}
                for face in range(8)
                for slot in range(count)
            ]
            candidates = [spot for spot in candidates if free(spot)]
            if not candidates:
                raise ValueError(
                    'The Bracer has no free slots for these button sizes. Increase its length/radius or remove a button.'
                )
            best = min(
                candidates, key=lambda spot: round(math.dist(bracer_point(wrist, spot), bracer_point(wrist, wanted)), 9)
            )
        result[key] = best
        placed.append((best, size))
    return result


def check_bracer_layout(wrist):
    points = []
    for key, spot in bracer_spots(wrist).items():
        point = bracer_point(wrist, spot)
        size = wrist.get('size', 0.045) if key == 'framework' else wrist.get('railSize', 0.03)
        for previous, other_size in points:
            if math.dist(point, previous) < (size + other_size) * 0.51 - 1e-8:
                raise ValueError('Bracer buttons overlap. Choose an open slot or increase the body length/radius.')
        points.append((point, size))


KEYBOARD_ROOM_LIMITS = {
    'ahead': (0.15, 1.5),
    'right': (-1, 1),
    'up': (-1.2, 0.6),
    'tilt': (-90, 90),
    'turn': (-90, 90),
    'roll': (-180, 180),
}


def valid_placement(value):
    """Validates a saved panel placement; files from older builds (width only) still load."""
    if (
        not isinstance(value, dict)
        or not set(PLACEMENT_LIMITS) <= set(value)
        or not set(value)
        <= set(PLACEMENT_LIMITS)
        | set(PLACEMENT_OPTIONAL)
        | {'attached', 'strip', 'side', 'top', 'places', 'wrist', 'wristSecondary', 'keyboard'}
    ):
        return None
    result = {}
    for key, (low, high) in {**PLACEMENT_LIMITS, **PLACEMENT_OPTIONAL}.items():
        if key not in value:
            continue
        number = value[key]
        if type(number) not in (int, float) or not math.isfinite(number) or not low <= number <= high:
            return None
        result[key] = round(float(number), 4)
    if 'attached' in value:
        if not isinstance(value['attached'], bool):
            return None
        result['attached'] = value['attached']
    if 'top' in value:
        if type(value['top']) is not int or not -1 <= value['top'] <= 2:
            return None
        result['top'] = value['top']
    if 'places' in value:
        # The size kept at each docked place (beside Steam's window, beside a monitor, above a window).
        places = value['places']
        if not isinstance(places, dict) or not set(places) <= set(PLACE_NAMES):
            return None
        result['places'] = {}
        for name, size in places.items():
            if not isinstance(size, dict) or set(size) != {'width', 'height'}:
                return None
            for key in ('width', 'height'):
                low, high = PLACEMENT_LIMITS['width'] if key == 'width' else PLACEMENT_OPTIONAL['height']
                if type(size[key]) not in (int, float) or not math.isfinite(size[key]) or not low <= size[key] <= high:
                    return None
            result['places'][name] = {key: round(float(size[key]), 4) for key in ('width', 'height')}
    if 'side' in value:  # docked on the window's right (1) or left (-1)
        if type(value['side']) is not int or value['side'] not in (-1, 1):
            return None
        result['side'] = value['side']
    if 'strip' in value:
        # A detached Command Bar: its own gaze-relative position.
        strip = value['strip']
        # `dock`: -1 free, or docked above the window's left end (0), middle (1), right end (2) or across it (3).
        # `width`: the bar's own width (0: the panel's); `lastDock` and `placed`: where it goes
        # when detached again after being returned to the panel.
        if (
            not isinstance(strip, dict)
            or not {'detached', 'right', 'up', 'ahead'} <= set(strip)
            or set(strip) - {'detached', 'right', 'up', 'ahead', 'dock', 'width', 'lastDock', 'placed'}
            or not isinstance(strip['detached'], bool)
            or not isinstance(strip.get('placed', False), bool)
            or any(
                type(strip.get(key, -1)) is not int or not -1 <= strip.get(key, -1) <= 3 for key in ('dock', 'lastDock')
            )
        ):
            return None
        width = strip.get('width', 0)
        if (
            type(width) not in (int, float)
            or not math.isfinite(width)
            or not (
                width == 0
                or width == BAR_FULL_WIDTH
                or PLACEMENT_LIMITS['width'][0] <= width <= PLACEMENT_LIMITS['width'][1]
            )
        ):
            return None
        saved = {'detached': strip['detached'], 'dock': strip.get('dock', -1)}
        if width:
            saved['width'] = round(float(width), 4)
        if 'lastDock' in strip:
            saved['lastDock'] = strip['lastDock']
        if 'placed' in strip:
            saved['placed'] = strip['placed']
        for key in ('right', 'up', 'ahead'):
            number, (low, high) = strip[key], PLACEMENT_LIMITS[key]
            if type(number) not in (int, float) or not math.isfinite(number) or not low <= number <= high:
                return None
            saved[key] = round(float(number), 4)
        result['strip'] = saved
    if 'keyboard' in value:
        # The keyboard (native KeyboardPlaces): Steam's own keyboard width (`steamWidth`, metres: what
        # Size is a percentage of). Older saves' room places and openers are still read.
        keyboard = value['keyboard']
        if not isinstance(keyboard, dict) or set(keyboard) - set(KEYBOARD_ROOM_LIMITS) - {
            'openers',
            'rooms',
            'steamWidth',
        }:
            return None
        saved = {}
        if 'steamWidth' in keyboard:
            width = keyboard['steamWidth']
            if type(width) not in (int, float) or not math.isfinite(width) or not 0.1 <= width <= 3:
                return None
            saved['steamWidth'] = round(float(width), 4)

        def room_place(place):
            if not isinstance(place, dict) or set(place) - set(KEYBOARD_ROOM_LIMITS):
                return None
            clean = {}
            for key, number in place.items():
                low, high = KEYBOARD_ROOM_LIMITS[key]
                if type(number) not in (int, float) or not math.isfinite(number) or not low <= number <= high:
                    return None
                clean[key] = round(float(number), 4)
            return clean

        if 'rooms' in keyboard:
            # A Bracer button's own room place, once its keyboard was moved into the room.
            rooms = keyboard['rooms']
            if not isinstance(rooms, dict) or set(rooms) - {'left', 'right'}:
                return None
            saved['rooms'] = {}
            for name, place in rooms.items():
                clean = room_place(place)
                if clean is None:
                    return None
                saved['rooms'][name] = clean
        if 'openers' in keyboard:
            openers = keyboard['openers']
            if (
                not isinstance(openers, dict)
                or set(openers) - {'left', 'right', 'steam'}
                or any(place not in ('left', 'right', 'room') for place in openers.values())
            ):
                return None
            saved['openers'] = dict(openers)
        steam = room_place(
            {key: number for key, number in keyboard.items() if key not in ('openers', 'rooms', 'steamWidth')}
        )
        if steam is None:
            return None
        result['keyboard'] = {**steam, **saved}
    for name in ('wrist', 'wristSecondary'):
        if name in value:
            wrist = valid_wrist(value[name])
            if wrist is None:
                return None
            result[name] = wrist
    return result


CALIBRATION_STATES = ('running', 'done', 'failed', 'cancelled')


def calibration_report(report):
    """The headset's eye tracking calibration report, checked: its state, the target it is on (of
    how many), and when done the targets used, the average error before and after (degrees) and
    whether the fit is curved; when failed, why. `check`: it is (or was) the quick check."""
    state = report.get('state')
    if state not in CALIBRATION_STATES:
        return None
    out = {'state': state}
    for key, high in (('step', 40), ('of', 40), ('points', 40)):
        if type(report.get(key)) is int and 0 <= report[key] <= high:
            out[key] = report[key]
    for key in ('before', 'after'):
        if type(report.get(key)) in (int, float) and 0 <= report[key] < 90:
            out[key] = round(float(report[key]), 1)
    for key in ('curved', 'check'):
        if isinstance(report.get(key), bool):
            out[key] = report[key]
    if isinstance(report.get('reason'), str):
        out['reason'] = report['reason'][:200]
    return out


class OverlayWorker:
    def __init__(self, app):
        self.app = app
        self.process = None
        self.reader_task = None
        self.stderr_task = None
        self.ready = None
        self.toggle_reply = None
        self.open = False
        self.visor_armed = False
        self.visor_gaze = 'off'  # the Visor's eye tracking (framework/visor.py GAZE_STATES)
        self.visor_unlocked = False  # its modules can be moved by hand in the headset
        self.visor_bar_size = None  # the Visor's Command Bar now: [width, height], metres at a metre
        # The eye tracking calibration's progress or last result (visor.hpp report()), or None.
        self.visor_calibration = None
        self.toggled_at = 0.0
        self.lock = asyncio.Lock()
        self.icons = {}
        self.placement_waiters = []
        self.bracer_features = False
        self.bracer_slots = False
        # Playspaces (native/overlay/playspace.hpp): whether this panel build reads SteamVR's room and
        # recenters, and the requests waiting for its answer.
        self.playspaces = False
        self.playspace_waiters = {}
        self.playspace_sequence = 0
        # The frame formats the native panel's recorder can write (capture.hpp); RGBA only before NV12.
        self.capture_formats = ('rgba',)
        self.bracer_secondary = None
        self.bracer = None  # what the Bracer is doing now (the helper says when it changes)
        # Where monitors can dock on each arm (hand space), passed to the PC's Monitors helper.
        self.bracer_mounts = {}
        self.monitor_tracking = None
        self.monitor_tracking_at = 0.0
        # The headset resting (in SteamVR's standby: taken off a few seconds ago). The service's
        # watchers slow down while it is; `rested` is set (and replaced) whenever that changes.
        self.resting = False
        self.rested = asyncio.Event()

    def set_resting(self, resting):
        self.resting = resting
        self.rested.set()
        self.rested = asyncio.Event()

    async def keep_warm(self, stop):
        """Keeps the helper running, closed, so every press of the FrameWork button opens the
        panel at once. Starting it takes about a second, which used to delay the first press
        and every press after 90 idle seconds. It is started again after SteamVR restarts."""
        while not stop.is_set():
            running = self.process and self.process.returncode is None
            if (
                not running
                and not self.lock.locked()
                and self.native_available()
                and await asyncio.to_thread(steamvr_running)
            ):
                await self.start()
            try:
                await asyncio.wait_for(stop.wait(), WARM_CHECK_SECONDS)
            except TimeoutError:
                pass

    def placement_path(self):
        store = getattr(self.app, 'store', None)
        return Path(store.path).parent / 'native_panel.json' if store else None

    def native_available(self):
        return BINARY.is_file() and HTML.is_file()

    def load_placement(self):
        path = self.placement_path()
        try:
            placement = valid_placement(json.loads(path.read_text('utf-8'))) if path else None
            if placement:
                for key, defaults in (('wrist', DEFAULT_WRIST), ('wristSecondary', DEFAULT_SECONDARY_WRIST)):
                    if isinstance(placement.get(key), dict):
                        saved = dict(placement[key])
                        if not saved.get('buttonSizingKnown'):
                            for before, after in ((0.025, 0.035), (0.03, 0.045), (0.04, 0.06)):
                                if abs(saved.get('railSize', 0.03) - before) < 1e-5:
                                    saved['railSize'] = after
                                    break
                        # Before handleKnown, every saved Bracer had the handle on its first rail;
                        # it now starts on the Bottom Inner rail, facing the wearer.
                        if not saved.get('handleKnown'):
                            saved['handleFace'] = -1
                        # Before rotationKnown, a button's artwork stood upright at -180 degrees; it
                        # now does at 0 (the helper turns every button half a turn more). A rotation
                        # chosen by hand keeps its look; the untouched 0 becomes upright.
                        if (
                            not saved.get('rotationKnown')
                            and isinstance(saved.get('buttonRotation'), (int, float))
                            and saved['buttonRotation']
                        ):
                            saved['buttonRotation'] = float(saved['buttonRotation'] % 360 - 180)
                        wrist = {
                            **defaults,
                            **saved,
                            'buttonSizingKnown': True,
                            'handleKnown': True,
                            'rotationKnown': True,
                        }
                        try:
                            placement[key] = {
                                **wrist,
                                'placements': {**wrist.get('placements', {}), **pack_bracer_slots(wrist)},
                            }
                        except ValueError:
                            pass  # Retain an overfull saved layout for correction.
            return placement
        except (OSError, ValueError, UnicodeError):
            return None

    def save_placement(self, value):
        placement, path = valid_placement(value), self.placement_path()
        if not placement or not path:
            return False
        # Saved by this FrameWork: its rotations are already upright at 0 (see load_placement).
        for key in ('wrist', 'wristSecondary'):
            if isinstance(placement.get(key), dict):
                placement[key]['rotationKnown'] = True
        try:
            storage.write_json(path, placement)
            return True
        except OSError as exc:
            LOG.warning('Could not save native panel placement: %s', exc)
            return False

    async def start(self):
        async with self.lock:
            if (
                self.process
                and self.process.returncode is None
                and self.ready
                and self.ready.done()
                and not self.ready.cancelled()
                and self.ready.exception() is None
            ):
                return True
            if not BINARY.is_file() or not HTML.is_file():
                return False
            # Software rendering, chosen outright: offscreen, Qt's GPU backends (OpenGL, then
            # Vulkan) can only fail, and each failed attempt logged warnings at every start.
            env = dict(os.environ, QT_QPA_PLATFORM='offscreen', QT_QUICK_BACKEND='software')
            # Software rendering. Composited scrolling keeps a scroll from repainting the whole
            # scroller, and instant wheel scrolling avoids animating frames the panel copies at
            # most 20 times a second anyway. The panel's page and a window-wide Command Bar's own
            # page share one renderer process.
            env['QTWEBENGINE_CHROMIUM_FLAGS'] = (
                '--disable-gpu --enable-prefer-compositing-to-lcd-text --disable-smooth-scrolling --process-per-site'
            )
            try:
                self.process = await asyncio.create_subprocess_exec(
                    str(BINARY),
                    str(HTML),
                    stdin=asyncio.subprocess.PIPE,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                    env=env,
                    limit=PIPE_LIMIT,
                )
            except OSError as exc:
                LOG.warning('Native overlay start failed: %s', exc)
                return False
            self.ready = asyncio.get_running_loop().create_future()
            self.reader_task = asyncio.create_task(self._read(self.process))
            self.stderr_task = asyncio.create_task(self._stderr(self.process))
            try:
                await asyncio.wait_for(asyncio.shield(self.ready), 10)
                placement = self.load_placement()
                if placement:
                    await self.send({'type': 'placement', 'placement': placement})
                keyboard = getattr(self.app, 'framework_keyboard', None)
                if keyboard and keyboard.corner:
                    await self.send({'type': 'keyboard_corner', 'corner': keyboard.corner})
                await self.send_state(self.app.state())
                # A helper started again (SteamVR restarted) learns the window and tab already known.
                keys = getattr(self.app, 'active_window_keys', None)
                if keys:
                    await self.send({'type': 'target', 'keys': keys})
                if getattr(self.app, 'panel_covered', False) is True:
                    await self.send({'type': 'covered', 'on': True})
                return True
            except (TimeoutError, OSError, RuntimeError) as exc:
                LOG.warning('Native overlay not ready: %s', exc)
                await self._stop_process()
                return False

    async def _stderr(self, process):
        while process.stderr:
            line = await process.stderr.readline()
            if not line:
                break
            text = line.decode('utf-8', 'replace').strip()[:300]
            # The keyboard trace (a few lines per keyboard) is the only record of what SteamVR sent it.
            (LOG.info if text.startswith(KEYBOARD_TRACE) else LOG.debug)('native: %s', text)

    async def _read(self, process):
        try:
            while process.stdout:
                line = await process.stdout.readline()
                if not line:
                    break
                try:
                    message = json.loads(line)
                except (ValueError, UnicodeDecodeError):
                    continue
                if not isinstance(message, dict):
                    continue
                kind = message.get('type')
                if kind == 'desktop_key':
                    queue = getattr(self, 'desktop_keys', None)
                    if queue is None:
                        self.desktop_keys = queue = asyncio.Queue(maxsize=128)
                        self.desktop_key_task = asyncio.create_task(self._desktop_keys())
                    text = message.get('text')
                    if isinstance(text, str) and 0 < len(text) <= 32:
                        try:
                            queue.put_nowait(text)
                        except asyncio.QueueFull:
                            LOG.warning('Desktop keyboard queue full')
                    continue
                if kind == 'capture_state':
                    recorder = getattr(self.app, 'recorder', None)
                    if recorder is not None:
                        recorder.native_state(message)
                    continue
                if kind == 'desktop_keyboard_state':
                    keyboard = getattr(self.app, 'framework_keyboard', None)
                    if keyboard is not None:
                        keyboard.set_mode('desktop' if message.get('on') is True else 'text')
                    continue
                if kind == 'keyboard_docked':
                    keyboard = getattr(self.app, 'framework_keyboard', None)
                    if keyboard is not None:
                        keyboard.set_docked(message.get('on') is True)
                    continue
                if kind == 'playspace':
                    waiter = self.playspace_waiters.pop(message.get('id'), None)
                    if waiter is not None and not waiter.done():
                        waiter.set_result(message)
                    continue
                if kind == 'monitor_snap':
                    asyncio.create_task(self._monitor_snap(message.get('arg')))
                    continue
                if kind == 'monitor_tracking':
                    self.monitor_tracking = message.get('tracking')
                    self.monitor_tracking_at = time.monotonic()
                    continue
                if kind == 'ready' and self.ready and not self.ready.done():
                    self.bracer_features = message.get('bracerCuff') is True
                    self.bracer_slots = message.get('bracerSlots') is True
                    self.playspaces = message.get('playspaces') is True
                    formats = message.get('captureFormats')
                    self.capture_formats = tuple(str(f) for f in formats) if isinstance(formats, list) else ('rgba',)
                    self.ready.set_result(True)
                elif kind == 'menu':
                    self.open = bool(message.get('open'))
                    if self.toggle_reply and not self.toggle_reply.done():
                        self.toggle_reply.set_result(self.open)
                elif kind == 'rpc':
                    asyncio.create_task(self._rpc(message.get('request')))
                elif kind == 'placement':
                    before = self.panel_summary(self.load_placement() or {})
                    placement = message.get('placement')
                    if self.save_placement(placement):
                        handle = getattr(self.app, 'keyboard_handle', None)
                        if handle:
                            handle.configure(handle.enabled, (placement.get('keyboard') or {}).get('steamWidth'))
                    for waiter in self.placement_waiters:
                        if not waiter.done():
                            waiter.set_result(True)
                    self.placement_waiters.clear()
                    # Docking, the Command Bar or the text size changed in the headset: other
                    # views (the PC companion) see it with the next state.
                    if self.panel_summary(self.load_placement() or {}) != before:
                        asyncio.create_task(self.app.publish())
                elif kind == 'bracer':
                    state = message.get('state')
                    if isinstance(state, dict):
                        module = state.get('module')
                        status = {
                            **{key: state.get(key) is True for key in ('on', 'tracked', 'shown', 'open', 'panel')},
                            'module': module if module in WRIST_PAGES else '',
                        }
                        if message.get('bracer') == 'secondary':
                            self.bracer_secondary = status
                        else:
                            self.bracer = status
                elif kind == 'bracer_mounts':
                    try:
                        self.bracer_mounts = validate_bracer_spots(message.get('spots'))
                    except ValueError as exc:
                        LOG.warning('Bracer dock points ignored: %s', exc)
                elif kind == 'visor':
                    if 'armed' in message:
                        self.visor_armed = message.get('armed') is True
                    if message.get('gaze') in GAZE_STATES:
                        self.visor_gaze = message['gaze']
                    if 'unlocked' in message:
                        self.visor_unlocked = message.get('unlocked') is True
                    size = message.get('bar_size')
                    if (
                        isinstance(size, list)
                        and len(size) == 2
                        and all(type(v) in (int, float) and 0 <= v < 10 for v in size)
                    ):
                        self.visor_bar_size = [round(float(v), 4) for v in size] if all(size) else None
                    if isinstance(message.get('calibration'), dict):
                        self.visor_calibration = calibration_report(message['calibration'])
                    asyncio.create_task(self.app.publish())
                elif kind == 'activity':
                    resting = message.get('resting') is True
                    if resting != self.resting:
                        self.set_resting(resting)
                        LOG.info('Headset %s', 'resting: FrameWork slows down' if resting else 'in use again')
                elif kind == 'log':
                    LOG.info('Native panel: %s', str(message.get('text', ''))[:900])
                elif kind == 'shown':
                    LOG.info(
                        'Native OpenVR panel shown at %sx%s (%s texture) %.0f ms after the press',
                        message.get('width'),
                        message.get('height'),
                        message.get('texture', 'raw'),
                        (time.monotonic() - self.toggled_at) * 1000,
                    )
        except (OSError, ConnectionError, ValueError) as exc:
            LOG.warning('Native overlay pipe failed: %s', exc)
        finally:
            if self.process is process:
                self.monitor_tracking = None
                if self.resting:
                    self.set_resting(False)
                self.open = False
                self.visor_armed = False
                self.visor_gaze = 'off'
                self.visor_unlocked = False
                if (self.visor_calibration or {}).get('state') == 'running':
                    self.visor_calibration = None
                if self.ready and not self.ready.done():
                    self.ready.set_exception(RuntimeError('Native overlay exited before ready'))
                if self.toggle_reply and not self.toggle_reply.done():
                    self.toggle_reply.set_result(None)
                await self.app.send_js('bar', 'window.FrameWorkBar&&FrameWorkBar.setMenuOpen(false)')

    async def _desktop_keys(self):
        pending = ''
        try:
            while True:
                if pending:
                    # The rest of a sequence comes at once; a lone Escape is just Escape.
                    try:
                        text = await asyncio.wait_for(self.desktop_keys.get(), 0.15)
                    except TimeoutError:
                        text = None
                else:
                    text = await self.desktop_keys.get()
                if text is None:
                    chunk, pending = pending, ''
                else:
                    self.desktop_keys.task_done()
                    chunk, pending = split_unfinished(pending + text)
                    if len(pending) > 16:
                        chunk, pending = chunk + pending, ''
                try:
                    # Escape sequences (arrows, F-keys, chords) become key presses (desktop_keys.py), typed
                    # on the PC or the Frame.
                    for request in decode_desktop_keys(chunk):
                        await self.app.keyboard_key(request)
                except (OSError, RuntimeError, ValueError) as exc:
                    LOG.warning('Desktop keyboard: %s', exc)
        except asyncio.CancelledError:
            pass

    async def _monitor_snap(self, arg):
        if not isinstance(arg, dict):
            return
        try:
            await self.app.rpc('main', {'action': 'screens_snap', 'arg': arg})
        except (ValueError, RuntimeError, OSError) as exc:
            LOG.warning('Monitor attachment failed: %s', exc)

    async def _rpc(self, request):
        if not isinstance(request, dict):
            return
        ident = request.get('id')
        if type(ident) is not int or not (1 <= ident <= 2147483647):
            return
        try:
            value = await self.app.rpc('main', request)
            if isinstance(value, dict) and 'config' in value:
                value = await self.native_state(value)
            reply = {'ok': True, 'value': value}
        except Exception as exc:
            LOG.warning('Native panel request failed: %s', exc)
            reply = {'ok': False, 'error': str(exc)[:300]}
        await self.send({'type': 'reply', 'id': ident, 'reply': reply})

    async def playspace(self, op, **fields):
        """SteamVR's room through the native panel: `read`, or `recenter` (SteamVR's own Recenter)."""
        if not (self.process and self.process.returncode is None and self.ready and self.ready.done()):
            raise ValueError('Playspaces work while SteamVR runs on the Frame')
        if not self.playspaces:
            raise ValueError('Restart SteamVR to load Playspaces')
        self.playspace_sequence = self.playspace_sequence % 1_000_000 + 1
        ident = self.playspace_sequence
        waiter = asyncio.get_running_loop().create_future()
        self.playspace_waiters[ident] = waiter
        try:
            if not await self.send({'type': 'playspace', 'id': ident, 'op': op, **fields}):
                raise ValueError('The Frame panel is not running')
            reply = await asyncio.wait_for(waiter, 4)
        except TimeoutError:
            raise ValueError('SteamVR did not answer') from None
        finally:
            self.playspace_waiters.pop(ident, None)
        if not reply.get('ok') or not isinstance(reply.get('value'), dict):
            raise ValueError(str(reply.get('error') or 'SteamVR did not answer')[:200])
        return reply['value']

    async def send(self, message):
        process = self.process
        if not process or process.returncode is not None or not process.stdin:
            return False
        data = (json.dumps(message, ensure_ascii=False, separators=(',', ':')) + '\n').encode('utf-8')
        if len(data) > PIPE_LIMIT:
            LOG.warning('Native overlay message exceeds pipe limit')
            return False
        try:
            process.stdin.write(data)
            await process.stdin.drain()
            return True
        except (BrokenPipeError, ConnectionError, OSError):
            return False

    async def native_state(self, state):
        result = json.loads(json.dumps(state, ensure_ascii=False))
        candidates = result.get('candidates', [])
        current = {c.get('key') for c in candidates}
        for key in [key for key in self.icons if key not in current]:
            del self.icons[key]
        missing = [
            c['key'] for c in candidates if c.get('key', '').startswith('overlay:') and c['key'] not in self.icons
        ][:32]
        if missing:
            session = self.app.sessions.get('bar')
            if session:
                keys = [key.removeprefix('overlay:') for key in missing]
                expression = """(() => {
                    const wanted = new Set(%s), found = {};
                    for (const image of document.images) {
                      try {
                        const url = new URL(image.src);
                        const key = url.searchParams.get('key');
                        if (url.pathname !== '/overlays/thumbnail' || !wanted.has(key) ||
                            !image.complete || !image.naturalWidth || image.naturalWidth > 256 ||
                            image.naturalHeight > 256) continue;
                        const canvas = document.createElement('canvas');
                        canvas.width = image.naturalWidth; canvas.height = image.naturalHeight;
                        canvas.getContext('2d').drawImage(image, 0, 0);
                        found['overlay:' + key] = canvas.toDataURL('image/png');
                      } catch (_) {}
                    }
                    return JSON.stringify(found);
                })()""" % json.dumps(keys)
                try:
                    raw = await session.evaluate(expression)
                    images = json.loads(raw) if isinstance(raw, str) else {}
                    for key, data in images.items():
                        if (
                            key in missing
                            and isinstance(data, str)
                            and data.startswith('data:image/png;base64,')
                            and len(data) < ICON_LIMIT
                        ):
                            self.icons[key] = data
                except (OSError, ValueError, RuntimeError, TimeoutError) as exc:
                    LOG.debug('Could not copy Steam thumbnails: %s', exc)
        budget = ICON_BUDGET
        # Launch-menu program icons come first: a closed program has no other picture.
        for item in result.get('programs', []):
            icon = item.get('icon', '') if isinstance(item.get('icon'), str) else ''
            if len(icon) > budget:
                icon = ''
            budget -= len(icon)
            item['icon'] = icon
        for item in candidates:
            icon = self.icons.get(item['key'], '')
            if len(icon) > budget:
                icon = ''  # The tile falls back to its initials rather than losing the state.
            budget -= len(icon)
            item['icon'] = icon
        return result

    def panel_summary(self, placement):
        """The panel facts other views show in Settings: docking, Command Bar and text size."""
        strip = placement.get('strip') or {}
        return {
            'available': self.native_available(),
            'bracerCuff': self.bracer_features or self.process is None,
            'bracerSlots': self.bracer_slots or self.process is None,
            'attached': bool(placement.get('attached')),
            'stripDetached': bool(strip.get('detached')),
            'stripDock': strip.get('dock', -1),
            'stripSized': bool(strip.get('width')),
            'zoom': placement.get('zoom', DEFAULT_PLACEMENT['zoom']),
            'wrist': {**DEFAULT_WRIST, **(placement.get('wrist') or {})},
            'wristSecondary': {**DEFAULT_SECONDARY_WRIST, **(placement.get('wristSecondary') or {})},
            'bracerSecondary': self.bracer_secondary if self.process and self.process.returncode is None else None,
            'bracer': self.bracer if self.process and self.process.returncode is None else None,
        }

    async def panel_action(self, arg):
        """Applies one validated panel Settings action from the PC companion."""
        action = arg.get('action')
        if action == 'zoomTo':
            value = arg.get('value')
            if (
                type(value) not in (int, float)
                or not math.isfinite(value)
                or not PLACEMENT_OPTIONAL['zoom'][0] <= value <= PLACEMENT_OPTIONAL['zoom'][1]
            ):
                raise ValueError('Choose a text size')
            request = {'action': 'zoomTo', 'value': round(float(value), 3)}
        elif action == 'strip':
            if not isinstance(arg.get('on'), bool):
                raise ValueError('Choose whether to detach the Command Bar')
            request = {'action': 'strip', 'on': arg['on']}
        elif action == 'stripPlace':
            place = arg.get('place')
            if type(place) is not int or not -1 <= place <= 3:
                raise ValueError('Choose where the Command Bar goes')
            request = {'action': 'stripPlace', 'place': place}
        elif action == 'reset':
            request = {'action': 'reset'}
        elif action == 'wrist':
            bracer = arg.get('bracer', 'primary')
            if bracer not in ('primary', 'secondary'):
                raise ValueError('Choose the primary or secondary Bracer')
            change = valid_wrist({key: value for key, value in arg.items() if key not in ('action', 'bracer')})
            if not change:
                raise ValueError('Choose a Bracer button setting')
            saved = self.load_placement() or {}
            name = 'wristSecondary' if bracer == 'secondary' else 'wrist'
            defaults = DEFAULT_SECONDARY_WRIST if name == 'wristSecondary' else DEFAULT_WRIST
            merged = {**defaults, **(saved.get(name) or {}), **change}
            if set(change) & BRACER_FIT:
                change['placements'] = pack_bracer_slots(merged)
                merged['placements'] = change['placements']
            if set(change) & {'placements'}:
                check_bracer_layout(merged)
                if 'placements' in change:
                    actual = bracer_spots(merged)
                    change['placements'] = {key: actual.get(key, value) for key, value in change['placements'].items()}
            request = {'action': 'wrist', **change, **({'bracer': bracer} if bracer == 'secondary' else {})}
        elif action == 'wristTest':
            # The PC's Bracer preview, mirrored in the headset: extends or retracts the arm (`open`),
            # shows a module on its panel (`page`, none: closes the module) and buzzes its hand (`buzz`).
            bracer = arg.get('bracer', 'primary')
            if bracer not in ('primary', 'secondary'):
                raise ValueError('Choose the primary or secondary Bracer')
            buzz = arg.get('buzz', False)
            if (
                ('page' in arg and arg['page'] != '' and not wrist_page(arg['page']))
                or not isinstance(buzz, bool)
                or ('open' in arg and not isinstance(arg['open'], bool))
                or not ('page' in arg or 'open' in arg or buzz)
            ):
                raise ValueError('Choose a module to show on the Bracer')
            if not (self.process and self.process.returncode is None and self.ready and self.ready.done()):
                raise ValueError('The Bracer can be tested while SteamVR runs on the Frame')
            request = {
                'action': 'wristTest',
                'buzz': buzz,
                **({'bracer': bracer} if bracer == 'secondary' else {}),
                **{key: arg[key] for key in ('open', 'page') if key in arg},
            }
        else:
            raise ValueError('Unknown panel action')
        if (
            self.process
            and self.process.returncode is None
            and not self.bracer_features
            and (
                request.get('bracer') == 'secondary'
                or set(request) & BRACER_RUNTIME
            )
        ):
            raise ValueError(
                'Quit SteamVR normally to load the new Bracer runtime before changing its body or second arm'
            )
        if (
            self.process
            and self.process.returncode is None
            and not self.bracer_slots
            and action == 'wrist'
            and ('bracerFlare' in request or set(request.get('rail', [])) & set(WRIST_QUICK_ACTIONS))
        ):
            raise ValueError('Quit SteamVR normally to load elbow flare, slots and Bracer quick-actions')
        if self.process and self.process.returncode is None and self.ready and self.ready.done():
            waiter = asyncio.get_running_loop().create_future()
            self.placement_waiters.append(waiter)
            if await self.send({'type': 'panel', 'panel': request}):
                try:
                    await asyncio.wait_for(waiter, 3)
                    return
                except TimeoutError:
                    raise ValueError('The Frame panel did not answer') from None
            if waiter in self.placement_waiters:
                self.placement_waiters.remove(waiter)
        # The helper is not running (SteamVR is closed): change what it loads next time.
        placement = self.load_placement() or dict(DEFAULT_PLACEMENT)
        if action == 'reset':
            placement = dict(DEFAULT_PLACEMENT)
        elif action == 'zoomTo':
            placement['zoom'] = request['value']
        elif action == 'wrist':
            name = 'wristSecondary' if request.get('bracer') == 'secondary' else 'wrist'
            defaults = DEFAULT_SECONDARY_WRIST if name == 'wristSecondary' else DEFAULT_WRIST
            placement[name] = {
                **defaults,
                **(placement.get(name) or {}),
                **{key: value for key, value in request.items() if key not in ('action', 'bracer')},
            }
            if 'hand' in request:
                other = 'wrist' if name == 'wristSecondary' else 'wristSecondary'
                placement[other] = {
                    **(placement.get(other) or {}),
                    'hand': 'left' if request['hand'] == 'right' else 'right',
                }
        else:
            strip = dict(placement.get('strip') or DEFAULT_STRIP)
            if action == 'strip':
                strip['detached'] = request['on']
                if not request['on']:
                    strip['dock'] = -1
            else:
                strip.update(detached=True, dock=request['place'])
                strip.pop('width', None)
            placement['strip'] = strip
        if not self.save_placement(placement):
            raise ValueError('Could not save the Frame panel placement')

    async def send_state(self, state):
        if self.process and self.process.returncode is None:
            return await self.send({'type': 'state', 'state': await self.native_state(state)})
        return False

    async def toggle(self, *, dashboard=False):
        """Returns the native panel's open state, or None only if it cannot run at all.

        A press while the helper is starting or answering a previous press is ignored
        instead of falling back, which used to open the dashboard panel alongside it.
        """
        if self.toggle_reply and not self.toggle_reply.done():
            return self.open
        if self.lock.locked():  # Another press is starting the helper.
            return self.open
        if not await self.start():
            return None
        if self.toggle_reply and not self.toggle_reply.done():
            return self.open
        self.toggle_reply = asyncio.get_running_loop().create_future()
        self.toggled_at = time.monotonic()
        try:
            if not await self.send({'type': 'toggle', **({'dashboard': True} if dashboard else {})}):
                return None
            result = await asyncio.wait_for(self.toggle_reply, 3)
            return self.open if result is None else result
        except TimeoutError:
            return self.open
        finally:
            self.toggle_reply = None

    async def scene(self, opened=None, page=None):
        """For the performance suite: show a page and open or close the panel, then report
        whether it is open. With neither, only reports (so the suite can restore it after)."""
        if opened is not None and opened != self.open:
            await self.toggle()  # the first open also starts the helper
        if page is not None and self.process and self.process.returncode is None:
            await self.send({'type': 'page', 'page': page})
        return {'open': self.open, 'running': bool(self.process and self.process.returncode is None)}

    async def _stop_process(self):
        process = self.process
        if not process or process.returncode is not None:
            return
        await self.send({'type': 'stop'})
        try:
            await asyncio.wait_for(process.wait(), 3)
        except TimeoutError:
            process.terminate()
            try:
                await asyncio.wait_for(process.wait(), 2)
            except TimeoutError:
                process.kill()
                await process.wait()
        if self.reader_task:
            await asyncio.gather(self.reader_task, return_exceptions=True)
        if self.stderr_task:
            await asyncio.gather(self.stderr_task, return_exceptions=True)

    async def stop(self):
        task = getattr(self, 'desktop_key_task', None)
        if task:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            self.desktop_key_task = None
            self.desktop_keys = None
        await self._stop_process()
