"""Validated monitor geometry for Panel/Command Bar attachment.

PC and Frame OpenVR standing spaces are different. These functions deliberately
return PC-space anchors; a Frame consumer must establish a session-bound mapping
before applying them to its own surfaces. No OpenVR connection is opened here.
"""

import math
import re

PANEL_SIDES = ('left', 'right', 'top-left', 'top-center', 'top-right')
BAR_PLACES = ('panel', 'free', 'left', 'center', 'right', 'across',
              'steam-left', 'steam-center', 'steam-right', 'steam-across')
# What the Panel's Monitors page can ask of the PC's monitor helper (the companion's /screens/control).
SCREEN_ACTIONS = ('show', 'hide', 'lock', 'scale', 'set', 'select', 'virtual_add', 'link', 'unlink', 'pause',
                  'resume', 'resolution', 'vertical_curve', 'remove', 'primary', 'budget', 'center_view', 'restore',
                  'virtual_cancel')

SPACE = 'steamvr.pc.standing'
DEFAULT_DOCK = {'screen': None, 'side': 'right', 'bar': 'across', 'bar_screen': None}


def validate_dock(value):
    if not isinstance(value, dict) or set(value) - set(DEFAULT_DOCK):
        raise ValueError('Invalid Monitors docking settings')
    value = {**DEFAULT_DOCK, **value}
    for key in ('screen', 'bar_screen'):
        if value[key] is not None and (
            not isinstance(value[key], str) or not re.fullmatch(r'monitor-([0-9]|[12][0-9]|3[01])', value[key])
        ):
            raise ValueError('Invalid monitor docking target')
    if value['side'] not in PANEL_SIDES or value['bar'] not in BAR_PLACES:
        raise ValueError('Invalid monitor docking position')
    return value


def compose(a, b):
    return [[sum(a[r][k] * b[k][c] for k in range(3)) + (a[r][3] if c == 3 else 0) for c in range(4)] for r in range(3)]


def inverse(a):
    return [[a[c][r] if c < 3 else -sum(a[k][r] * a[k][3] for k in range(3)) for c in range(4)] for r in range(3)]


def pose_error(a, b):
    distance = math.sqrt(sum((a[r][3] - b[r][3]) ** 2 for r in range(3)))
    turn = math.acos(max(-1, min(1, (sum(a[r][c] * b[r][c] for r in range(3) for c in range(3)) - 1) / 2)))
    return distance, turn


class RuntimeAlignment:
    """Measured rigid PC-to-Frame mapping, never saved across origins/sessions."""

    def __init__(self):
        self.identity = None
        self.transform = None
        self.samples = []
        self.reason = 'Hold your head and controllers still briefly to align the monitors.'

    def update(self, local, remote):
        def tracking(value):
            if not isinstance(value, dict) or not isinstance(value.get('session'), str) or not value['session']:
                raise ValueError('Waiting for tracking from both headsets.')
            if type(value.get('revision')) is not int or not 0 <= value['revision'] <= 2**53:
                raise ValueError('Waiting for the tracking origin.')
            return {**value, **{key: matrix(value[key]) for key in ('head', 'left', 'right') if key in value}}

        local, remote = tracking(local), tracking(remote)
        identity = (local['session'], local['revision'], remote['session'], remote['revision'])
        if identity != self.identity:
            self.identity = identity
            self.transform = None
            self.samples = []
        if 'head' not in local or 'head' not in remote:
            self.transform = None
            self.samples = []
            self.reason = 'Put on your headset and keep a controller visible to align monitors.'
            return None
        candidate = compose(local['head'], inverse(remote['head']))
        if self.transform is not None:
            distance, turn = pose_error(self.transform, candidate)
            if distance < 0.15 and turn < 0.15:
                self.reason = ''
                return self.transform
            self.transform = None
            self.samples = []
        hands = [key for key in ('left', 'right') if key in local and key in remote]
        if not hands or any(pose_error(local[key], compose(candidate, remote[key]))[0] > 0.06 for key in hands):
            self.transform = None
            self.samples = []
            self.reason = 'Keep a controller visible and hold still briefly to align the monitors.'
            return None
        self.reason = 'Hold your head and controllers still briefly to align the monitors.'
        if local.get('still') is not True or remote.get('still') is not True:
            self.samples = []
            return None
        if self.samples and any(a > b for a, b in zip(pose_error(self.samples[-1], candidate), (0.025, 0.035))):
            self.samples = []
        self.samples.append(candidate)
        if len(self.samples) >= 3:
            self.transform = matrix(candidate)
            self.reason = ''
        return self.transform


def number(value, low, high):
    return type(value) in (int, float) and math.isfinite(value) and low <= value <= high


def matrix(value):
    if (
        not isinstance(value, list)
        or len(value) != 3
        or any(not isinstance(row, list) or len(row) != 4 for row in value)
    ):
        raise ValueError('Invalid monitor pose matrix')
    if any(
        not number(value[r][c], -1.001 if c < 3 else -100, 1.001 if c < 3 else 100) for r in range(3) for c in range(4)
    ):
        raise ValueError('Invalid monitor pose value')
    axes = [[value[r][c] for r in range(3)] for c in range(3)]
    dot = lambda a, b: sum(x * y for x, y in zip(a, b))
    if any(abs(dot(a, b) - (1 if i == j else 0)) > 0.002 for i, a in enumerate(axes) for j, b in enumerate(axes)):
        raise ValueError('Monitor pose must be orthonormal')
    x, y, z = axes
    cross = [x[1] * y[2] - x[2] * y[1], x[2] * y[0] - x[0] * y[2], x[0] * y[1] - x[1] * y[0]]
    if dot(cross, z) < 0.998:
        raise ValueError('Monitor pose must be right handed')
    return [[float(item) for item in row] for row in value]


def validate_snapshot(value):
    if not isinstance(value, dict) or type(value.get('schema_version')) is not int or value['schema_version'] != 1:
        raise ValueError('Unsupported monitor docking schema')
    if value.get('coordinate_space') != SPACE:
        raise ValueError('Monitor docking snapshot is not in PC standing space')
    session = value.get('runtime_session_id')
    if not isinstance(session, str) or not re.fullmatch(r'[a-zA-Z0-9_-]{8,64}', session):
        raise ValueError('Missing monitor runtime session identity')
    sequence = value.get('sample_id')
    if type(sequence) is not int or not 1 <= sequence <= 2**53:
        raise ValueError('Invalid monitor sample sequence')
    revision = value.get('space_revision')
    if type(revision) is not int or not 0 <= revision <= 2**53:
        raise ValueError('Invalid monitor tracking-space revision')
    targets = value.get('targets')
    if not isinstance(targets, list) or len(targets) > 16:
        raise ValueError('Invalid monitor docking target list')
    clean, seen = [], set()
    for item in targets:
        if not isinstance(item, dict):
            raise ValueError('Invalid monitor docking target')
        identity = item.get('id')
        if not isinstance(identity, str) or not re.fullmatch(r'[a-z0-9_-]{1,48}', identity) or identity in seen:
            raise ValueError('Invalid or duplicate monitor identity')
        seen.add(identity)
        key = item.get('overlay_key')
        if not isinstance(key, str) or not re.fullmatch(r'com\.framework\.screen\.[a-z0-9_-]{1,48}', key):
            raise ValueError('Invalid monitor overlay key')
        if item.get('kind') not in ('physical', 'virtual') or type(item.get('visible')) is not bool:
            raise ValueError('Invalid monitor kind or visibility')
        curvature = item.get('curvature')
        support = item.get('attachment_support')
        if not number(curvature, 0, 0.35) or support != ('cylinder-v1' if curvature else 'flat-v1'):
            raise ValueError('Invalid monitor curvature or attachment model')
        width, height = item.get('width_m'), item.get('height_m')
        if not number(width, 0.15, 8) or not number(height, 0.01, 20):
            raise ValueError('Invalid monitor dimensions')
        pixels = item.get('pixels')
        if (
            not isinstance(pixels, list)
            or len(pixels) != 2
            or any(type(n) is not int or not 1 <= n <= 8192 for n in pixels)
        ):
            raise ValueError('Invalid monitor pixel dimensions')
        if abs(height / width - pixels[1] / pixels[0]) > 0.001:
            raise ValueError('Monitor aspect ratio does not match its pixels')
        if 'dragging' in item and type(item['dragging']) is not bool:
            raise ValueError('Invalid monitor grab state')
        neighbors = {}
        for side in ('linked_left', 'linked_right', 'linked_above', 'linked_below'):
            if side in item:
                linked = item[side]
                if (
                    not isinstance(linked, str)
                    or (linked and not re.fullmatch(r'monitor-([0-9]|[12][0-9]|3[01])', linked))
                    or linked == identity
                ):
                    raise ValueError('Invalid linked monitor identity')
                neighbors[side] = linked
        clean.append(
            {
                'id': identity,
                'overlay_key': key,
                'kind': item['kind'],
                'visible': item['visible'],
                **neighbors,
                **({'dragging': item['dragging']} if 'dragging' in item else {}),
                'attachment_support': support,
                'curvature': float(curvature),
                'width_m': float(width),
                'height_m': float(height),
                'pixels': list(pixels),
                'pose': matrix(item.get('pose')),
            }
        )
    return {
        'schema_version': 1,
        'coordinate_space': SPACE,
        'runtime_session_id': session,
        'space_revision': revision,
        'sample_id': sequence,
        'targets': clean,
    }


def panel_target(targets, screen_id, side):
    """A Panel at a linked interior edge belongs at the group's outside edge."""
    by_id = {t['id']: t for t in targets}
    target = by_id.get(screen_id)
    if side not in ('left', 'right'):
        return target
    seen = set()
    while target and target['id'] not in seen:
        seen.add(target['id'])
        other = by_id.get(target.get('linked_' + side))
        if other is None:
            break
        target = other
    return target


BRACER_SPOTS = ('panel', 'outer', 'inner')


def validate_bracer_spots(value):
    """Where monitors can dock on each arm, from the Frame's Bracers: {'left'|'right': [{'spot',
    'base', 'pose'}]}, each pose a 3x4 matrix (row-major) in that hand's controller space."""
    if value is None:
        return {}
    if not isinstance(value, dict) or set(value) - {'left', 'right'}:
        raise ValueError('Invalid Bracer dock points')
    clean = {}
    for side, points in value.items():
        if not isinstance(points, list) or not 1 <= len(points) <= len(BRACER_SPOTS):
            raise ValueError('Invalid Bracer dock points')
        names = set()
        clean[side] = []
        for point in points:
            if (
                not isinstance(point, dict)
                or set(point) != {'spot', 'base', 'pose'}
                or point['spot'] not in BRACER_SPOTS
                or point['spot'] in names
                or type(point['base']) is not bool
                or not isinstance(point['pose'], list)
                or len(point['pose']) != 12
                or any(not number(v, -2, 2) for v in point['pose'])
            ):
                raise ValueError('Invalid Bracer dock point')
            names.add(point['spot'])
            clean[side].append(
                {'spot': point['spot'], 'base': point['base'], 'pose': [round(float(v), 4) for v in point['pose']]}
            )
    return clean


def validate_attachments(value):
    required = {'runtime_session_id', 'space_revision', 'attachments'}
    if (
        not isinstance(value, dict)
        or not required <= set(value)
        or set(value) - required - {'controller_input', 'panel', 'bracers'}
    ):
        raise ValueError('Invalid monitor attachments')
    if 'bracers' in value:
        value['bracers'] = validate_bracer_spots(value['bracers'])
    if not isinstance(value['runtime_session_id'], str) or not re.fullmatch(
        r'[a-zA-Z0-9_-]{8,64}', value['runtime_session_id']
    ):
        raise ValueError('Invalid monitor attachment session')
    if type(value['space_revision']) is not int or not 0 <= value['space_revision'] <= 2**53:
        raise ValueError('Invalid monitor attachment origin')
    if 'panel' in value:
        panel = value['panel']
        if (
            not isinstance(panel, dict)
            or set(panel) != {'open', 'screen'}
            or type(panel['open']) is not bool
            or (
                panel['screen'] is not None
                and (
                    not isinstance(panel['screen'], str)
                    or not re.fullmatch(r'monitor-([0-9]|[12][0-9]|3[01])', panel['screen'])
                )
            )
        ):
            raise ValueError('Invalid monitor panel state')
    entries = value['attachments']
    if not isinstance(entries, list) or len(entries) > 2:
        raise ValueError('Invalid monitor attachment list')
    kinds = set()
    for item in entries:
        if not isinstance(item, dict) or set(item) != {'screen', 'kind', 'side', 'extent'}:
            raise ValueError('Invalid monitor attachment')
        if not isinstance(item['screen'], str) or not re.fullmatch(r'monitor-([0-9]|[12][0-9]|3[01])', item['screen']):
            raise ValueError('Invalid attachment monitor')
        if (
            item['kind'] not in ('panel', 'bar')
            or item['kind'] in kinds
            or item['side'] not in ('left', 'right', 'top')
            or (item['kind'] == 'bar' and item['side'] != 'top')
        ):
            raise ValueError('Invalid attachment edge')
        kinds.add(item['kind'])
        if not number(item['extent'], 0, 4):
            raise ValueError('Invalid attachment extent')
    if 'controller_input' in value:
        source = value['controller_input']
        if not isinstance(source, dict) or set(source) != {'frame_session', 'sample_id', 'pc_clock_ms', 'hands'}:
            raise ValueError('Invalid headset Grip input')
        if not isinstance(source['frame_session'], str) or not re.fullmatch(
            r'[a-zA-Z0-9_-]{8,64}', source['frame_session']
        ):
            raise ValueError('Invalid headset Grip session')
        if type(source['sample_id']) is not int or not 0 <= source['sample_id'] <= 2**53:
            raise ValueError('Invalid headset Grip sample')
        if type(source['pc_clock_ms']) is not int or not 0 <= source['pc_clock_ms'] <= 2**53:
            raise ValueError('Invalid headset Grip clock')
        hands = source['hands']
        if not isinstance(hands, dict) or set(hands) != {'left', 'right'}:
            raise ValueError('Invalid headset Grip hands')
        for hand in hands.values():
            if (
                not isinstance(hand, dict)
                or set(hand)
                not in (
                    {'known', 'grip'},
                    {'known', 'grip', 'trigger_known', 'trigger', 'stick'},
                    {'known', 'grip', 'trigger_known', 'trigger', 'stick', 'ui_distance'},
                )
                or any(type(hand[k]) is not bool for k in ('known', 'grip'))
                or (hand['grip'] and not hand['known'])
            ):
                raise ValueError('Invalid headset Grip state')
            if 'ui_distance' in hand and hand['ui_distance'] is not None and not number(hand['ui_distance'], 0.001, 6):
                raise ValueError('Invalid headset UI distance')
            if 'trigger' in hand:
                if any(type(hand[k]) is not bool for k in ('trigger_known', 'trigger')) or (
                    hand['trigger'] and not hand['trigger_known']
                ):
                    raise ValueError('Invalid headset Trigger state')
                stick = hand['stick']
                if stick is not None and (
                    not isinstance(stick, list) or len(stick) != 2 or any(not number(v, -1, 1) for v in stick)
                ):
                    raise ValueError('Invalid headset joystick state')
    return value


def attachment_poses(
    snapshot,
    screen_id,
    *,
    panel_width,
    bar_width,
    bar_height,
    side='right',
    gap=0.02,
    bar_gap=0.02,
    coordinate_space=SPACE,
):
    """Panel beside the monitor; Command Bar above it, following its full tilt.

    The returned poses use the source PC space. Passing a Frame space is an error,
    rather than silently placing a headset surface using a different room origin.
    """
    snapshot = validate_snapshot(snapshot)
    if coordinate_space != SPACE:
        raise ValueError('A calibrated PC-to-Frame transform is required for Frame docking')
    if side not in ('left', 'right') or any(
        not number(n, low, high)
        for n, low, high in (
            (panel_width, 0.1, 5),
            (bar_width, 0.1, 8),
            (bar_height, 0.01, 2),
            (gap, 0, 0.5),
            (bar_gap, 0, 0.5),
        )
    ):
        raise ValueError('Invalid Panel or Command Bar docking dimensions')
    target = next((t for t in snapshot['targets'] if t['id'] == screen_id), None)
    if target is None or not target['visible']:
        raise ValueError('Selected monitor is hidden or unavailable')
    if target['curvature']:
        raise ValueError('Curved monitor attachment requires curved edge anchors; flat attachment is unavailable')
    pose = target['pose']

    def offset(x, y):
        result = [row[:] for row in pose]
        for row in range(3):
            result[row][3] += pose[row][0] * x + pose[row][1] * y
        return result

    direction = 1 if side == 'right' else -1
    return {
        'coordinate_space': SPACE,
        'runtime_session_id': snapshot['runtime_session_id'],
        'space_revision': snapshot['space_revision'],
        'screen_id': screen_id,
        'panel': {
            'pose': offset(direction * (target['width_m'] / 2 + gap + panel_width / 2), 0),
            'width_m': panel_width,
            'height_m': target['height_m'],
        },
        'command_bar': {
            'pose': offset(0, target['height_m'] / 2 + bar_gap + bar_height / 2),
            'width_m': bar_width,
            'height_m': bar_height,
        },
    }


def detach_removed(dock, screen_ids):
    """Retain utility poses by releasing attachments only for deleted identities."""
    dock = validate_dock(dock)
    if (
        not isinstance(screen_ids, list)
        or len(screen_ids) > 32
        or any(not isinstance(v, str) or not re.fullmatch(r'monitor-([0-9]|[12][0-9]|3[01])', v) for v in screen_ids)
    ):
        raise ValueError('Invalid saved monitor identities')
    present = set(screen_ids)
    panel_removed = dock['screen'] is not None and dock['screen'] not in present
    bar_id = dock['bar_screen'] or (dock['screen'] if dock['bar'] in ('left', 'center', 'right', 'across') else None)
    bar_removed = bar_id is not None and bar_id not in present
    if panel_removed:
        dock['screen'] = None
    if bar_removed:
        dock.update(bar_screen=None, bar='free')
    return dock
