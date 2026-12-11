"""Visor: FrameWork modules that stay in view, following the headset.

The Visor has slots round the edge of the view (native/overlay/visor.hpp): the Command Bar
mounts at the top or bottom, and grows away from that edge (down from the top, up from the
bottom) as its cards open; the Panel mounts at the left or right as its FrameWork button, and
opens from there toward the middle. Where those edges are is the wearer's own (`edges`: degrees
from the middle of the view to the sides, the top and the bottom), as far out as they see. The clock and battery are in the Command Bar when it is
mounted, else cards of their own at any of eight places; so are the other cards (CARDS), off until
turned on: the Diagnostics card (SteamVR's frame timing, read by the headset), the Frame's load
and temperatures, the controllers' batteries, the Wi-Fi link and Steam's latest notification
(shown for a while when it arrives, or on a look). The service sends what the headset cannot read
itself (`visor_info`). Interaction is off until the wearer turns
it on with a button chord, so a game keeps its controllers: the Visor takes SteamVR's laser only
while interaction is on. Each module shows always, only while interaction is on, or when the
wearer looks into its zone (eye tracking, read by native/framework_gaze.cpp): the module's own
area grown by `zone` degrees on each side, within the edges. The gaze ring (`look.ring`, degrees)
is the look: a module shows when any of the ring is in its zone; it shows always, only while the
Visor is unlocked, or never (`look.ring_show`). `look.calibration` is the wearer's gaze correction,
found by the headset's calibration (visor_calibrate): the readings at its 25 targets (`points`:
yaw and pitch as read, and where the target was) and the fit made from them (`fit`: 'shift', a move
alone; 'straight', an affine correction; or 'spline', a thin-plate spline with `smooth`), worked out
again by the headset when it loads them, from the targets within 30 degrees (wider ones read short). Older calibrations are {'yaw': [...], 'pitch': [...]}: yaw and pitch, as read,
go to `yaw[0] * yaw + yaw[1] * pitch + yaw[2]` and the same with `pitch`, plus, for a curved fit
(six terms), `yaw[3] * yaw² + yaw[4] * yaw * pitch + yaw[5] * pitch²`. Either may carry the quick check's
`drift` ({x, y, roll}, degrees): how the headset sits now, a turn about straight ahead and a shift
of the readings, applied before the fit (or alone, with no calibration). `look` also sets how long a
look takes and how long the module stays after looking away. The Panel's `expand` says which way
the Visor's Panel opens from its button ({x: auto|left|right, y: auto|down|up}; auto: toward the
middle, and up when the button is below the middle of the view). Its `open_at` is where the open
Panel was moved on its own (its corner nearest the button, degrees like `at`), or None: beside its
button. The same chord turns it off again, as does a spell without using the
Visor; the Panel then folds back into its button.

Any module may instead be placed freely (`place` 'free', `at`: degrees from the middle of the
view, right and up positive): dragged with the laser while the Visor is unlocked in the headset,
or on the map in the PC app. `at` is the module's centre; for the Command Bar, the middle of the
edge it is held by (its top edge above the middle of the view, so it grows downward; its bottom
edge below). Unlocking (a runtime state, not saved) shows every module and the edges, and lasts
until it is locked again or interaction turns off.

Settings live in modules.visor (see DEFAULTS). Buttons are read from SteamVR's controller feed
(framework/monitor_input.py), which reports the physical buttons whatever a game has bound; the
chord is worked out here (ChordDetector) and the native overlay is told when it completes.
"""
import copy
import math

# The buttons a chord may use, by hand, as SteamVR's controller feed names them
# (/input/<name>/click). The System buttons are Steam's own and are left out.
BUTTONS = {
    'left': ('grip', 'trigger', 'thumbstick', 'bumper', 'dpad_up', 'dpad_down', 'dpad_left', 'dpad_right', 'view'),
    'right': ('grip', 'trigger', 'thumbstick', 'bumper', 'a', 'b', 'x', 'y', 'menu'),
}
BUTTON_IDS = tuple(f'{hand}.{name}' for hand, names in BUTTONS.items() for name in names)
PLACES = ('top-left', 'top', 'top-right', 'left', 'right', 'bottom-left', 'bottom', 'bottom-right')
# Each module and where it may go: the Command Bar's and the Panel's slots, the cards' places.
# Cards: the clock and battery (in the Command Bar while it shows), and cards of their own: the
# Diagnostics card (SteamVR's frame timing, as its performance graph shows it), the Frame's load
# and temperatures, the controllers' batteries, the Wi-Fi link, Steam's latest notification, and
# Capture's Recording card (only while it records).
CARDS = ('clock', 'battery', 'diagnostics', 'system', 'controllers', 'network', 'notifications', 'recording')
ITEM_PLACES = {'bar': ('top', 'bottom', 'free'), 'panel': ('left', 'right', 'free'),
               **{card: PLACES + ('free',) for card in CARDS}}
ITEMS = tuple(ITEM_PLACES)
SHOW = ('always', 'armed', 'look')
# The eye tracking's state, as the native panel reports it: no Look modules, the helper started
# but no gaze yet (headset off, eye tracking off in SteamVR), gaze arriving, or no eye tracking.
GAZE_STATES = ('off', 'waiting', 'tracking', 'unavailable')
LOOK_LIMITS = {'dwell_ms': 2000, 'linger_ms': 10000}
RING_LIMIT = 15
RING_SHOW = ('moving', 'always', 'never')
EXPAND = {'x': ('auto', 'left', 'right'), 'y': ('auto', 'down', 'up')}
# A Look module's zone: degrees round it, the same on every side (kept within the edges). Saved per
# side (older Visors could set each side); read and changed as one reach, the widest side's.
ZONE_SIDES = ('left', 'right', 'up', 'down')
ZONE_LIMIT = 30
# The Visor's edges, in degrees from the middle of the view: (smallest, largest) for each.
EDGE_LIMITS = {'side': (10, 60), 'top': (5, 50), 'bottom': (5, 50)}
# Once Soft or Hard. The Visor is fixed to the headset (Hard): a saved one is accepted and dropped.
RETIRED = 'follow'
MAX_CHORD = 4
HOLD_LIMIT_MS = 5000
IDLE_LIMIT_S = 300

DEFAULTS = {
    'enabled': False,
    'distance': 1.0,
    'edges': {'side': 30, 'top': 20, 'bottom': 20},
    'items': {
        'bar': {'on': True, 'place': 'top', 'show': 'always', 'opacity': 100,
                'zone': {'left': 6, 'right': 6, 'up': 6, 'down': 6}},
        'panel': {'on': True, 'place': 'right', 'show': 'always', 'opacity': 100,
                'zone': {'left': 6, 'right': 6, 'up': 6, 'down': 6}, 'expand': {'x': 'auto', 'y': 'auto'},
                'open_at': None},
        'clock': {'on': True, 'place': 'top-right', 'show': 'always', 'opacity': 90,
                'zone': {'left': 6, 'right': 6, 'up': 6, 'down': 6}},
        'battery': {'on': True, 'place': 'top-right', 'show': 'always', 'opacity': 90,
                'zone': {'left': 6, 'right': 6, 'up': 6, 'down': 6}},
        'diagnostics': {'on': False, 'place': 'top-left', 'show': 'always', 'opacity': 90,
                'zone': {'left': 6, 'right': 6, 'up': 6, 'down': 6}},
        'system': {'on': False, 'place': 'bottom-left', 'show': 'always', 'opacity': 90,
                'zone': {'left': 6, 'right': 6, 'up': 6, 'down': 6}},
        'controllers': {'on': False, 'place': 'bottom-right', 'show': 'always', 'opacity': 90,
                'zone': {'left': 6, 'right': 6, 'up': 6, 'down': 6}},
        'network': {'on': False, 'place': 'bottom-right', 'show': 'always', 'opacity': 90,
                'zone': {'left': 6, 'right': 6, 'up': 6, 'down': 6}},
        'notifications': {'on': False, 'place': 'top', 'show': 'always', 'opacity': 90,
                'zone': {'left': 6, 'right': 6, 'up': 6, 'down': 6}},
        'recording': {'on': True, 'place': 'top-left', 'show': 'always', 'opacity': 90,
                'zone': {'left': 6, 'right': 6, 'up': 6, 'down': 6}},
    },
    'chord': {'buttons': ['left.grip', 'right.grip', 'left.thumbstick', 'right.thumbstick'], 'hold_ms': 2000},
    'idle_seconds': 20,
    'look': {'dwell_ms': 300, 'linger_ms': 1500, 'ring': 3, 'ring_show': 'moving'},
}


def even_zone(zone):
    """The same reach on every side: the widest side's."""
    reach = max((v for v in zone.values() if type(v) is int), default=6)
    return {side: reach for side in ZONE_SIDES}


def visor_settings(visor):
    """The saved Visor settings with every default filled in."""
    saved = visor if isinstance(visor, dict) else {}
    out = copy.deepcopy(DEFAULTS)
    for key in ('enabled', 'distance', 'idle_seconds'):
        if key in saved:
            out[key] = saved[key]
    for item, values in (saved.get('items') or {}).items():
        if item in out['items'] and isinstance(values, dict):
            merged = {key: {**out['items'][item][key], **(values.get(key) if isinstance(values.get(key), dict) else {})}
                      for key in ('zone', 'expand') if key in out['items'][item]}
            out['items'][item].update(values)
            out['items'][item].update(merged)
    for values in out['items'].values():
        if isinstance(values.get('zone'), dict):
            values['zone'] = even_zone(values['zone'])
    for key in ('chord', 'edges', 'look'):
        if isinstance(saved.get(key), dict):
            out[key].update(saved[key])
    return out


def validate_visor(visor):
    """Raises ValueError unless `visor` is a valid modules.visor value (defaults may be left out)."""
    if not isinstance(visor, dict) or set(visor) - set(DEFAULTS) - {RETIRED}:
        raise ValueError('Invalid Visor settings')
    if not isinstance(visor.get('enabled', False), bool):
        raise ValueError('Invalid Visor switch')
    distance = visor.get('distance', 1.0)
    if type(distance) not in (int, float) or not 0.5 <= distance <= 2.0:
        raise ValueError('Visor distance must be 0.5 to 2 m')
    idle = visor.get('idle_seconds', 20)
    if type(idle) is not int or not 0 <= idle <= IDLE_LIMIT_S:
        raise ValueError(f'Turning interaction off must be after 0 (never) to {IDLE_LIMIT_S} seconds')
    edges = visor.get('edges', {})
    if not isinstance(edges, dict) or set(edges) - set(EDGE_LIMITS):
        raise ValueError('Invalid Visor edges')
    for name, value in edges.items():
        low, high = EDGE_LIMITS[name]
        if type(value) is not int or not low <= value <= high:
            raise ValueError(f'The Visor\'s {name} edge must be {low} to {high} degrees out')
    look = visor.get('look', {})
    if not isinstance(look, dict) or set(look) - set(LOOK_LIMITS) - {'calibration', 'ring', 'ring_show'}:
        raise ValueError('Invalid Visor look settings')
    validate_calibration(look.get('calibration'))
    ring = look.get('ring', 3)
    if type(ring) is not int or not 0 <= ring <= RING_LIMIT:
        raise ValueError(f'The gaze ring is 0 to {RING_LIMIT} degrees')
    if look.get('ring_show', 'moving') not in RING_SHOW:
        raise ValueError('Show the gaze ring while moving modules, always or never')
    for name, value in look.items():
        if name in ('calibration', 'ring', 'ring_show'):
            continue
        if type(value) is not int or not 0 <= value <= LOOK_LIMITS[name] or value % 100:
            raise ValueError(f'Look times are 0 to {LOOK_LIMITS[name] // 1000} seconds, in tenths of a second')
    items = visor.get('items', {})
    if not isinstance(items, dict) or set(items) - set(ITEMS):
        raise ValueError('Unknown Visor module')
    for name, item in items.items():
        if not isinstance(item, dict) or set(item) - {'on', 'place', 'show', 'opacity', 'at', 'zone', 'expand', 'open_at'}:
            raise ValueError('Invalid Visor module settings')
        if 'open_at' in item and (name != 'panel' or (item['open_at'] is not None and not in_view(item['open_at']))):
            raise ValueError('The Visor\'s open Panel must be within the Visor\'s widest edges')
        if 'expand' in item:
            expand = item['expand']
            if (name != 'panel' or not isinstance(expand, dict) or set(expand) - set(EXPAND) or
                    any(expand[axis] not in EXPAND[axis] for axis in expand)):
                raise ValueError('The Visor\'s Panel opens left or right, and up or down, of its button (or Auto)')
        if 'zone' in item:
            zone = item['zone']
            if (not isinstance(zone, dict) or set(zone) - set(ZONE_SIDES) or
                    any(type(v) is not int or not 0 <= v <= ZONE_LIMIT for v in zone.values())):
                raise ValueError(f'A look zone reaches 0 to {ZONE_LIMIT} degrees round its module')
        if 'at' in item and not in_view(item['at']):
            raise ValueError('A freely placed Visor module must be within the Visor\'s widest edges')
        if not isinstance(item.get('on', True), bool) or item.get('show', 'always') not in SHOW:
            raise ValueError('Invalid Visor module settings')
        if item.get('place', DEFAULTS['items'][name]['place']) not in ITEM_PLACES[name]:
            raise ValueError({'bar': 'The Command Bar mounts at the top or bottom, or freely',
                              'panel': 'The Panel mounts at the left or right, or freely'}.get(name, 'Choose a place in view'))
        opacity = item.get('opacity', 100)
        if type(opacity) is not int or not 20 <= opacity <= 100:
            raise ValueError('Visor module opacity must be 20 to 100%')
    chord = visor.get('chord', {})
    if not isinstance(chord, dict) or set(chord) - {'buttons', 'hold_ms'}:
        raise ValueError('Invalid Visor chord')
    buttons = chord.get('buttons', DEFAULTS['chord']['buttons'])
    if (not isinstance(buttons, list) or not 1 <= len(buttons) <= MAX_CHORD or
            len(set(buttons)) != len(buttons) or any(button not in BUTTON_IDS for button in buttons)):
        raise ValueError(f'A Visor chord is 1 to {MAX_CHORD} different buttons')
    hold = chord.get('hold_ms', 2000)
    if type(hold) is not int or not 0 <= hold <= HOLD_LIMIT_MS or hold % 100:
        raise ValueError('Hold the chord for 0 to 5 seconds, in tenths of a second')


# A curved calibration's square terms (per degree): at most 0.02, about 18 degrees at 30 out.
CALIBRATION_CURVE = 0.02
# The targets a calibration shows (native/overlay/visor.hpp calibrate), the fewest it keeps, and the
# spline smoothing amounts it tries.
CALIBRATION_TARGETS = 25
# The quick check's targets, and how far its correction (`drift`) may move a gaze and turn it.
QUICK_CHECK_TARGETS = 5
DRIFT_LIMIT = 15
CALIBRATION_MIN_POINTS = 9
CALIBRATION_SMOOTH = (1, 4, 16, 64, 256)


def in_view(at):
    """A free place: {'x', 'y'} degrees from the middle of the view, within the widest edges."""
    return (isinstance(at, dict) and set(at) == {'x', 'y'} and
            all(type(at[k]) in (int, float) and math.isfinite(at[k]) for k in 'xy') and
            abs(at['x']) <= EDGE_LIMITS['side'][1] and abs(at['y']) <= max(EDGE_LIMITS['top'][1], EDGE_LIMITS['bottom'][1]))


def validate_calibration(fix):
    """None (the gaze as read); the readings and their fit, as the headset saves them
    ({'points': [[read yaw, read pitch, true yaw, true pitch], ...], 'fit': 'shift', 'straight' or 'spline',
    'smooth': one of CALIBRATION_SMOOTH for a spline}: each reading within 30 degrees of its target,
    in view); or the older {'yaw': [...], 'pitch': [...]}, each three terms (a straight fit) or six
    (curved): each axis scaled 0.5 to 2, a little of the other in it, offset at most 15 degrees, and
    a gentle curve."""
    if fix is None:
        return
    if isinstance(fix, dict) and 'drift' in fix:
        # The quick check's correction on top (how the headset sits now): a turn and a shift.
        drift = fix['drift']
        if (not isinstance(drift, dict) or set(drift) != {'x', 'y', 'roll'} or
                any(type(v) not in (int, float) or not math.isfinite(v) or abs(v) > DRIFT_LIMIT for v in drift.values())):
            raise ValueError('Invalid eye tracking quick check')
        fix = {key: value for key, value in fix.items() if key != 'drift'}
        if not fix:
            return
    if isinstance(fix, dict) and 'points' in fix:
        points, kind = fix.get('points'), fix.get('fit')
        if (set(fix) - {'points', 'fit', 'smooth'} or kind not in ('shift', 'straight', 'spline') or
                not isinstance(points, list) or not CALIBRATION_MIN_POINTS <= len(points) <= CALIBRATION_TARGETS or
                any(not isinstance(p, list) or len(p) != 4 or
                    any(type(v) not in (int, float) or not math.isfinite(v) or abs(v) > 80 for v in p) for p in points)):
            raise ValueError('Invalid eye tracking calibration')
        if (kind == 'spline') != ('smooth' in fix) or (kind == 'spline' and fix['smooth'] not in CALIBRATION_SMOOTH):
            raise ValueError('Invalid eye tracking calibration')
        if any(math.hypot(p[0] - p[2], p[1] - p[3]) > 30 for p in points):
            raise ValueError('That eye tracking calibration is out of range')
        return
    if not isinstance(fix, dict) or set(fix) != {'yaw', 'pitch'}:
        raise ValueError('Invalid eye tracking calibration')
    rows = (fix['yaw'], fix['pitch'])
    if not all(isinstance(row, list) for row in rows) or len(rows[0]) != len(rows[1]):
        raise ValueError('Invalid eye tracking calibration')
    for axis, own in (('yaw', 0), ('pitch', 1)):
        row = fix[axis]
        if (len(row) not in (3, 6) or
                any(type(v) not in (int, float) or not math.isfinite(v) for v in row)):
            raise ValueError('Invalid eye tracking calibration')
        if (not 0.5 <= row[own] <= 2 or abs(row[1 - own]) > 0.5 or abs(row[2]) > 15 or
                any(abs(v) > CALIBRATION_CURVE for v in row[3:])):
            raise ValueError('That eye tracking calibration is out of range')


def change_visor(modules, changes):
    """`modules` with `changes` merged into modules.visor (items, chord, edges and look merge one level down).
    Raises ValueError, changing nothing, when the result is invalid."""
    if not isinstance(changes, dict) or not changes or set(changes) - set(DEFAULTS) - {RETIRED}:
        raise ValueError('Choose a Visor setting to change')
    current = copy.deepcopy(modules.get('visor')) if isinstance(modules.get('visor'), dict) else {}
    for key, value in changes.items():
        if key == 'items':
            if not isinstance(value, dict) or not value:
                raise ValueError('Choose a Visor module')
            items = current.setdefault('items', {})
            for name, item in value.items():
                if not isinstance(item, dict):
                    raise ValueError('Invalid Visor module settings')
                before = items.get(name) or {}
                items[name] = {**before, **item}
                if isinstance(item.get('expand'), dict) and isinstance(before.get('expand'), dict):
                    items[name]['expand'] = {**before['expand'], **item['expand']}   # one axis at a time
                if isinstance(item.get('zone'), dict) and item['zone']:
                    # A zone grows evenly: any side given sets them all (the widest one given).
                    sides = [v for v in item['zone'].values()]
                    if all(type(v) is int for v in sides) and set(item['zone']) <= set(ZONE_SIDES):
                        items[name]['zone'] = {side: max(sides) for side in ZONE_SIDES}
        elif key in ('chord', 'edges', 'look'):
            if not isinstance(value, dict) or not value:
                raise ValueError(f'Invalid Visor {key}')
            current[key] = {**(current.get(key) or {}), **value}
        else:
            current[key] = value
    current.pop(RETIRED, None)
    validate_visor(current)
    modules['visor'] = current
    return modules


def pressed_buttons(hands):
    """The chord buttons held now, from MonitorGripInput.hands ({'left': {'buttons': {...}}})."""
    out = set()
    for hand in ('left', 'right'):
        state = hands.get(hand) if isinstance(hands, dict) else None
        if isinstance(state, dict):
            out.update(f'{hand}.{name}' for name in state.get('buttons', ()) if name in BUTTONS[hand])
    return out


class ChordDetector:
    """Fires once each time every button of the chord has been held together for `hold_ms`.

    Another firing needs one of the buttons let go first. `progress` (0-1) is how far through the
    hold the wearer is, for the Visor to show; it falls back to 0 when a button is let go."""

    def __init__(self, buttons=(), hold_ms=2000):
        self.buttons, self.hold_ms = frozenset(buttons), hold_ms
        self.since = None
        self.spent = False
        self.progress = 0.0

    def configure(self, buttons, hold_ms):
        if frozenset(buttons) != self.buttons or hold_ms != self.hold_ms:
            self.buttons, self.hold_ms = frozenset(buttons), hold_ms
            self.since, self.spent, self.progress = None, False, 0.0

    def update(self, pressed, now):
        """`pressed`: the buttons held now; `now`: seconds (monotonic). True when the chord completes."""
        held = bool(self.buttons) and self.buttons <= set(pressed)
        if not held:
            self.since, self.spent, self.progress = None, False, 0.0
            return False
        if self.spent:
            return False
        if self.since is None:
            self.since = now
        elapsed = (now - self.since) * 1000
        self.progress = 1.0 if self.hold_ms <= 0 else min(1.0, elapsed / self.hold_ms)
        if elapsed >= self.hold_ms:
            self.spent = True
            self.progress = 0.0
            return True
        return False
