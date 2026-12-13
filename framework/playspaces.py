"""Playspaces: named rooms and seated setups, switched from the Panel, the Bracer or the Command Bar.

The Frame keeps one playspace per room it has mapped, under a room id (SteamVR's "universe"): its
home and boundary. It recognises the room on its own when the headset wakes or walks into it. A
playspace here never changes those (the tracking driver does not take a playspace written by
another program: native/overlay/playspace.hpp). It is:
- `kind` 'room' (Room-scale): a name for one room id, so the Frame's room shows by name as soon
  as it is recognised. One per room.
- `kind` 'seated': usable anywhere; choosing it recenters where the wearer sits.
- `travel`: Valve's Travel Mode on while it is in use (steam_playspace.py).
- `universe`: the room it was saved in (for a Seated one, only a note).
While a Seated playspace is in use, the room's boundary is off (`hide_seated_bounds`): SteamVR's
Chaperone System is switched off (its developer setting), so a desk past the room's boundary brings no
walls and no "outside your playspace" Room View, and the boundary's opacity, also over Room View, goes
to 0 with its floor outline off. The wearer's own settings come back with a Room-scale playspace, the
switch off, or FrameWork stopping, and after a restart (Playspaces.sync_bounds). (SteamVR's own
permission to play outside the boundary, VRChaperone.SetOutOfBoundsPlayAllowed, is not used: it lasts
the whole SteamVR session and cannot be taken back, so Room-scale would lose the warning too.)

The editing rules are pure functions of the module's settings, so the PC App applies them offline
too: it ships this file alone (pc/install-pc.sh, tools/build_windows.py), which is why the service's
side imports steam_playspace and room_backup only where it uses them. Home is SteamVR's own
Recenter. The room data itself (maps, homes, boundaries) is backed up by framework/room_backup.py."""
import asyncio
import logging
import math
import re
import time
import uuid
from pathlib import Path
try:
    from . import storage
except ImportError:  # installed on its own beside the PC app (pc/app-files.txt)
    import storage

LOG = logging.getLogger('framework.playspaces')

MAX_PLAYSPACES = 24
MAX_NAME = 30
KINDS = ('room', 'seated')
ITEM_ID = re.compile(r'^[a-z0-9]{8,32}$')
UNIVERSE = re.compile(r'^[0-9]{1,20}$')
# SteamVR's device activity: 0 idle, 1 in use, 2 in use but timing out; 3 standby, 4 idle timing out.
AWAKE = (0, 1, 2)
WORN = (1, 2)
# In standby the runtime reports a stand-in room (and a 1 x 1 m boundary): never a room to name.
STAND_IN = ('0', '424242')
MAX_ACTIVE = 64
BOUNDS_FILE = Path.home() / '.local/share/framework/seated-bounds.json'  # the wearer's boundary opacity
# The boundary while seated: invisible, but SteamVR's Chaperone System stays as the wearer has it.
# Switched off (1.2.2 before beta.1), the Frame drew its own walls in its place, opacity or not.
HIDDEN = {'alpha': 0, 'perimeter': False, 'room_view': 0}
BOUNDS_CHECK = 30.0  # seconds between looks for the wearer's own boundary opacity
TRAVEL_GAP = 10.0  # seconds between Travel Mode switches (see Playspaces.set_travel)
STEADY = 2.0  # seconds an unsaved room id must hold to count (Playspaces._steady)
CALM = 1.5  # seconds tracking settles after a Travel Mode switch before a Recenter (Playspaces._take)


def is_hidden(look):
    """Whether a boundary look (steam_playspace.bounds_look) is the seated one, HIDDEN."""
    return all(look.get(name) == value for name, value in HIDDEN.items())


def default():
    return {'enabled': True, 'hide_seated_bounds': True, 'items': [], 'active': {}}


def merged(conf):
    """The module's settings with defaults filled in (older layouts have none)."""
    base = default()
    if isinstance(conf, dict):
        base.update({key: conf[key] for key in base if key in conf})
    return base


def clean_name(name):
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= MAX_NAME:
        raise ValueError(f'Give the playspace a name of up to {MAX_NAME} characters')
    return ' '.join(name.split())


def validate_item(item):
    if (not isinstance(item, dict) or set(item) != {'id', 'name', 'kind', 'travel', 'universe'} or
            not isinstance(item['id'], str) or not ITEM_ID.fullmatch(item['id']) or
            item['kind'] not in KINDS or type(item['travel']) is not bool or
            not isinstance(item['universe'], str) or (item['universe'] and not UNIVERSE.fullmatch(item['universe'])) or
            (item['kind'] == 'room' and not item['universe'])):
        raise ValueError('Invalid playspace')
    clean_name(item['name'])
    return item


def validate(conf):
    if (not isinstance(conf, dict) or set(conf) - set(default()) or type(conf.get('enabled')) is not bool or
            type(conf.get('hide_seated_bounds', True)) is not bool):
        raise ValueError('Invalid Playspaces settings')
    items = conf.get('items', [])
    if not isinstance(items, list) or len(items) > MAX_PLAYSPACES:
        raise ValueError('Invalid playspaces')
    for item in items:
        validate_item(item)
    ids = [item['id'] for item in items]
    if len(set(ids)) != len(ids) or len({item['name'].casefold() for item in items}) != len(items):
        raise ValueError('Each playspace needs its own name')
    rooms = [item['universe'] for item in items if item['kind'] == 'room']
    if len(set(rooms)) != len(rooms):
        raise ValueError('Each room has one Room-scale playspace')
    active = conf.get('active', {})
    if (not isinstance(active, dict) or len(active) > MAX_ACTIVE or
            any(not UNIVERSE.fullmatch(str(k)) or v not in ids for k, v in active.items())):
        raise ValueError('Invalid active playspaces')
    return conf


# ---- the editing rules (shared with the PC App's offline queue) -------------------------------
def set_options(conf, changes):
    """The module's own switches: `hide_seated_bounds`."""
    if not isinstance(changes, dict) or not changes or set(changes) - {'hide_seated_bounds'} or \
            any(type(value) is not bool for value in changes.values()):
        raise ValueError('Invalid Playspaces option')
    conf.update(changes)


def _find(conf, ident):
    item = next((entry for entry in conf.get('items', []) if entry['id'] == ident), None)
    if item is None:
        raise ValueError('That playspace no longer exists')
    return item


def _unique(conf, name, skip=None):
    if any(item is not skip and item['name'].casefold() == name.casefold() for item in conf.get('items', [])):
        raise ValueError('Another playspace already has that name')


def room_of(conf, universe, skip=None):
    """The Room-scale playspace naming this room, or None."""
    return next((item for item in conf.get('items', []) if item is not skip and item['kind'] == 'room'
                 and universe and item['universe'] == universe), None)


def _free_room(conf, universe, skip=None):
    taken = room_of(conf, universe, skip)
    if taken:
        raise ValueError(f"This room is saved as {taken['name']}")


def next_name(conf, kind):
    base = 'Seated' if kind == 'seated' else 'Room'
    names = {item['name'].casefold() for item in conf.get('items', [])}
    return next(f'{base} {n}' for n in range(1, MAX_PLAYSPACES + 2) if f'{base} {n}'.casefold() not in names)


def add(conf, universe, name=None, kind='room', travel=None, create_id=None):
    """A new playspace for the room the Frame is in (`universe`); its id."""
    if kind not in KINDS:
        raise ValueError('Choose Room-scale or Seated')
    if not isinstance(universe, str) or not UNIVERSE.fullmatch(universe):
        raise ValueError('The Frame has not recognised a room yet')
    if len(conf.setdefault('items', [])) >= MAX_PLAYSPACES:
        raise ValueError('Remove a playspace before saving another')
    if create_id is not None and (not isinstance(create_id, str) or not ITEM_ID.fullmatch(create_id)):
        raise ValueError('Invalid playspace')
    if kind == 'room':
        _free_room(conf, universe)
    name = clean_name(name) if name else next_name(conf, kind)
    _unique(conf, name)
    item = {'id': create_id or uuid.uuid4().hex[:12], 'name': name, 'kind': kind,
            'travel': travel if type(travel) is bool else False, 'universe': universe}
    validate_item(item)
    conf['items'].append(item)
    return item['id']


def set_room(conf, ident, universe):
    """This is the room: the playspace now names the room the Frame is in (after a new scan gave
    the room a new id, say)."""
    item = _find(conf, ident)
    if not isinstance(universe, str) or not UNIVERSE.fullmatch(universe):
        raise ValueError('The Frame has not recognised a room yet')
    if item['kind'] == 'room':
        _free_room(conf, universe, skip=item)
        # The old room's choice of playspace goes with it.
        conf['active'] = {room: chosen for room, chosen in conf.get('active', {}).items()
                          if not (chosen == ident and room == item['universe'])}
    item['universe'] = universe


def edit(conf, ident, changes):
    """Rename, or change Room-scale/Seated and Travel Mode."""
    item = _find(conf, ident)
    if not isinstance(changes, dict) or not changes or set(changes) - {'name', 'kind', 'travel'}:
        raise ValueError('Invalid playspace change')
    if 'name' in changes:
        name = clean_name(changes['name'])
        _unique(conf, name, skip=item)
        item['name'] = name
    if 'kind' in changes:
        if changes['kind'] not in KINDS:
            raise ValueError('Choose Room-scale or Seated')
        if changes['kind'] == 'room' and item['kind'] != 'room':
            if not item['universe']:
                raise ValueError('Choose This Room in the room first')
            _free_room(conf, item['universe'], skip=item)
        item['kind'] = changes['kind']
    if 'travel' in changes:
        if type(changes['travel']) is not bool:
            raise ValueError('Invalid Travel Mode choice')
        item['travel'] = changes['travel']


def remove(conf, ident):
    _find(conf, ident)
    conf['items'] = [item for item in conf['items'] if item['id'] != ident]
    conf['active'] = {room: chosen for room, chosen in conf.get('active', {}).items() if chosen != ident}


def reorder(conf, ids):
    current = [item['id'] for item in conf.get('items', [])]
    if not isinstance(ids, list) or sorted(map(str, ids)) != sorted(current):
        raise ValueError('List each playspace once')
    by_id = {item['id']: item for item in conf['items']}
    conf['items'] = [by_id[ident] for ident in ids]


def choose(conf, universe, ident):
    """Remembers the playspace in use in this room (the newest rooms kept)."""
    active = {room: chosen for room, chosen in conf.get('active', {}).items() if room != universe}
    active[universe] = ident
    conf['active'] = dict(list(active.items())[-MAX_ACTIVE:])


def usable(conf, universe):
    """The playspaces usable in this room: its Room-scale one, then every Seated one."""
    return [item for item in conf.get('items', []) if item['kind'] == 'seated' or
            (universe and item['universe'] == universe)]


def in_use(conf, universe):
    """The playspace in use in this room: the one last chosen here, else the room's own."""
    if not universe:
        return None
    chosen = next((item for item in conf.get('items', []) if item['id'] == conf.get('active', {}).get(universe)), None)
    if chosen and chosen in usable(conf, universe):
        return chosen
    return room_of(conf, universe)


# ---- the service's side ------------------------------------------------------------------------
class Playspaces:
    """Reads SteamVR's room and applies playspaces for the service (framework/server.py)."""

    def __init__(self, app):
        self.app = app
        self.lock = asyncio.Lock()
        self.travel = None       # Travel Mode as last read (None: SteamVR's UI is not there)
        self.travel_read = 0.0
        self.travel_ready = 0.0  # no Travel Mode switch before this (time.monotonic())
        self.bounds_lock = asyncio.Lock()
        self.bounds_file = BOUNDS_FILE
        self.bounds_yield = None  # (room, playspace) whose boundary the wearer chose to see
        self.bounds_checked = 0.0
        self.steady, self.candidate, self.candidate_since = '', '', 0.0  # see _steady
        self.steady_seconds = STEADY
        self.calm_seconds = CALM
        self.travel_job = None  # a Travel Mode switch waiting for its turn (_switch_later)

    def conf(self):
        return merged(self.app.store.state['modules'].get('playspaces'))

    def enabled(self):
        return self.conf()['enabled']

    def save(self, change):
        """Applies `change(conf)` to the saved settings; its result."""
        out = {}

        def mutate(state):
            conf = merged(state['modules'].get('playspaces'))
            out['value'] = change(conf)
            validate(conf)
            state['modules']['playspaces'] = conf
        self.app.store.mutate(mutate)
        return out.get('value')

    async def live(self):
        """SteamVR's room now, from the native panel. `universe` is '' while the headset sleeps
        or the Frame has not recognised a room, and ignores the ids a tracking restart reports for a
        moment (_steady); `raw_universe` is the id as read."""
        live = dict(await self.app.overlay.playspace('read'))
        raw = str(live.get('universe') or '')
        if live.get('activity') not in AWAKE or raw in STAND_IN or not UNIVERSE.fullmatch(raw):
            raw = ''
        live['raw_universe'] = raw
        live['universe'] = self._steady(raw)
        return live

    def _steady(self, raw):
        """The room the Frame is in. After each Travel Mode switch the tracking restarts and reports a
        new id for a second or two before it recognises the room again (seven such ids on
        2026-12-09); a choice saved under one was lost. So a saved room counts at once, any other id
        once it has held for `steady_seconds`, and until then the Frame is still where it was."""
        if not raw:
            self.candidate = ''
            return ''
        now = time.monotonic()
        if raw == self.steady or room_of(self.conf(), raw):
            self.steady, self.candidate = raw, ''
            return raw
        if raw != self.candidate:
            self.candidate, self.candidate_since = raw, now
        if now - self.candidate_since >= self.steady_seconds:
            self.steady, self.candidate = raw, ''
            return raw
        return self.steady

    @staticmethod
    def _room(live):
        if live.get('activity') not in AWAKE:
            raise ValueError('Wake the headset first')
        if not live.get('universe'):
            raise ValueError('The Frame has not recognised a room yet')
        return live['universe']

    async def travel_mode(self, fresh=False):
        from . import steam_playspace
        if fresh or time.monotonic() - self.travel_read > 5:
            try:
                self.travel = await steam_playspace.travel_mode()
            except (OSError, ConnectionError, RuntimeError, TimeoutError):
                self.travel = None
            self.travel_read = time.monotonic()
        return self.travel

    def travel_wait(self):
        """Seconds until Travel Mode may switch again."""
        return max(0, math.ceil(self.travel_ready - time.monotonic()))

    async def set_travel(self, enabled):
        """Each switch rebuilds the Frame's whole tracker (its map too). Switches close together
        stalled its cameras and SteamVR killed the tracking service (2026-12-09: five in 85 s), so
        a switch waits TRAVEL_GAP after the last one."""
        if enabled == await self.travel_mode(fresh=True):
            return self.travel
        if wait := self.travel_wait():
            raise ValueError(f'Tracking is still restarting: Travel Mode can switch again in {wait} s')
        self.travel_ready = time.monotonic() + TRAVEL_GAP
        self.travel = await self._switch_travel(enabled)
        self.travel_read = time.monotonic()
        return self.travel

    async def _switch_travel(self, enabled):
        from . import steam_playspace
        try:
            return await steam_playspace.set_travel_mode(enabled)
        except (OSError, ConnectionError, RuntimeError, TimeoutError) as exc:
            raise ValueError("SteamVR's Travel Mode is not reachable") from exc

    async def status(self):
        conf = self.conf()
        from . import room_backup
        out = {'settings': conf, 'live': None, 'travel': None, 'room': '', 'active': '', 'error': '',
               'restore_pending': room_backup.pending() is not None}
        try:
            live = await self.live()
        except ValueError as exc:
            out['error'] = str(exc)
            return out
        universe = live['universe']
        out['live'] = {'universe': universe, 'awake': live.get('activity') in AWAKE,
                       'worn': live.get('activity') in WORN, 'tracking': bool(live.get('tracking')),
                       'play_area': live.get('play_area'), 'walls': live.get('walls', 0)}
        out['travel'] = await self.travel_mode()
        out['travel_wait'] = self.travel_wait()
        out['travel_pending'] = bool(self.travel_job and not self.travel_job.done())
        if conf['enabled'] and universe:
            room = room_of(conf, universe)
            active = in_use(conf, universe)
            out['room'] = room['id'] if room else ''
            out['active'] = active['id'] if active else ''
        return out

    # Each action answers with status(), so the page shows the result at once.
    async def save_new(self, name=None, kind='room', travel=None, create_id=None):
        async with self.lock:
            live = await self.live()
            universe = self._room(live)

            def change(conf):
                ident = add(conf, universe, name, kind, travel, create_id)
                choose(conf, universe, ident)
                return ident
            ident = self.save(change)
            # A new playspace is the one in use: its Travel Mode now, as choosing it would.
            later = await self._take(_find(self.conf(), ident), universe, recenter=False)
        if later:
            self._switch_later(ident, universe, recenter=False)
        return await self.status()

    async def set_room(self, ident):
        async with self.lock:
            universe = self._room(await self.live())
            self.save(lambda conf: set_room(conf, ident, universe))
        return await self.status()

    def edit(self, ident, changes):
        self.save(lambda conf: edit(conf, ident, changes))

    async def edit_live(self, ident, changes):
        """edit(), then the playspace's Travel Mode if it is the one in use here."""
        self.edit(ident, changes)
        if 'travel' not in (changes or {}):
            return
        async with self.lock:
            universe = (await self.live())['universe']
            item = in_use(self.conf(), universe)
            later = bool(item and item['id'] == ident) and await self._take(item, universe, recenter=False)
        if later:
            self._switch_later(ident, universe, recenter=False)

    def remove(self, ident):
        self.save(lambda conf: remove(conf, ident))

    def set_options(self, changes):
        self.save(lambda conf: set_options(conf, changes))

    def reorder(self, ids):
        self.save(lambda conf: reorder(conf, ids))

    async def use(self, ident):
        """Puts a playspace in use here, at once: Travel Mode as it says; a Seated one also recenters
        (once tracking is back in this room when Travel Mode switched). A switch too soon after the
        last one happens on its own when it may (_switch_later)."""
        async with self.lock:
            item = _find(self.conf(), ident)
            live = await self.live()
            universe = self._room(live)
            if item['kind'] == 'room' and item['universe'] != universe:
                raise ValueError(f"The Frame is not in {item['name']}")
            if item['kind'] == 'seated' and live.get('activity') not in WORN:
                raise ValueError('Put the headset on first')
            self.save(lambda conf: choose(conf, universe, ident))
            await self._bounds_now()  # the boundary first: Travel Mode and Recenter take a moment
            later = await self._take(item, universe, recenter=True)
        if later:
            self._switch_later(ident, universe, recenter=True)
        return await self.status()

    async def _take(self, item, universe, recenter):
        """Travel Mode as `item` says (then, for a Seated one, Recenter). True when the switch has
        to wait for the last one."""
        changing = await self.travel_mode(fresh=True) not in (None, item['travel'])
        if changing and self.travel_wait():
            return True
        if changing:
            await self.set_travel(item['travel'])
            if await self._settle(universe) and recenter:
                await asyncio.sleep(self.calm_seconds)  # tracking still steadies just after it is back
        if recenter and item['kind'] == 'seated' and (await self.live()).get('activity') in WORN:
            # Inside a saved room only the seated pose moves: the Frame saves a standing Recenter into
            # the room, which would carry its home (and floor) off to the chair.
            await self._recenter(standing=room_of(self.conf(), universe) is None)
        return False

    def _switch_later(self, ident, universe, recenter):
        """Travel Mode for the playspace in use, once it may switch (the latest choice wins)."""
        if self.travel_job and not self.travel_job.done():
            self.travel_job.cancel()

        async def job():
            try:
                await asyncio.sleep(self.travel_wait())
                async with self.lock:
                    item = in_use(self.conf(), universe)
                    if item is None or item['id'] != ident:
                        return  # another playspace chosen meanwhile
                    if await self._take(item, universe, recenter):
                        return
                await self._bounds_now()
            except asyncio.CancelledError:
                raise
            except (ValueError, OSError, ConnectionError, RuntimeError, TimeoutError) as exc:
                LOG.warning('Travel Mode not switched for the playspace in use: %s', exc)
        self.travel_job = asyncio.get_running_loop().create_task(job())

    async def _settle(self, universe, seconds=8.0):
        """After a Travel Mode switch: until the headset tracks in `universe` (or a saved room)
        again, or `seconds`. Recenter before then would set home in a room id about to go."""
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            await asyncio.sleep(0.3)
            live = await self.live()
            raw = live['raw_universe']
            if live.get('tracking') and raw and (raw == universe or room_of(self.conf(), raw)):
                return True
        LOG.info('Tracking not back in the room %.0f s after a Travel Mode switch', seconds)
        return False

    async def _recenter(self, standing=True):
        """SteamVR's own Recenter (`standing` False: the seated pose only)."""
        await self.app.overlay.playspace('recenter', standing=standing)

    async def _bounds_now(self):
        """The service's boundary sync now (server.py sync_seated_bounds; absent in tests)."""
        sync = getattr(self.app, 'sync_seated_bounds', None)
        if sync:
            await sync()

    async def recenter(self):
        """Home where the wearer is, facing where they face (SteamVR's Recenter)."""
        async with self.lock:
            await self._recenter()
        return await self.status()

    async def cycle(self):
        """The next playspace usable here (this room's Room-scale one and every Seated one); its name."""
        universe = self._room(await self.live())
        conf = self.conf()
        choices = usable(conf, universe)
        if not choices:
            raise ValueError('No playspace saved for this room')
        current = in_use(conf, universe)
        index = next((n for n, item in enumerate(choices) if current and item['id'] == current['id']), -1)
        chosen = choices[(index + 1) % len(choices)]
        await self.use(chosen['id'])
        return chosen['name']

    # ---- the room's boundary while a Seated playspace is in use ----------------------------------
    def bounds_wanted(self, universe):
        """Whether the boundary should be hidden in `universe` now."""
        conf = self.conf()
        item = in_use(conf, universe) if universe else None
        return bool(conf['enabled'] and conf['hide_seated_bounds'] and item and item['kind'] == 'seated')

    def _bounds_saved(self):
        """The wearer's own boundary look, kept while FrameWork hides it."""
        saved = storage.read_json(self.bounds_file, kind=dict)
        if saved is None or type(saved.get('alpha')) is not int or not 0 <= saved['alpha'] <= 255:
            return None
        look = {'alpha': saved['alpha'], 'perimeter': saved.get('perimeter', True)}
        if type(saved.get('room_view')) is int and 0 <= saved['room_view'] <= 255:
            look['room_view'] = saved['room_view']  # kept since 1.2.2-beta.1 (older files lack these)
        if type(saved.get('chaperone_off')) is bool:
            look['chaperone_off'] = saved['chaperone_off']
        return look if type(look['perimeter']) is bool and not is_hidden(look) else None

    def _keep_look(self, look):
        storage.write_json(self.bounds_file, look)

    def bounds_relevant(self):
        """Whether sync_bounds has anything to do: a boundary hidden, or one that may need hiding."""
        conf = self.conf()
        return self.bounds_file.exists() or (conf['enabled'] and conf['hide_seated_bounds'] and
                                             any(item['kind'] == 'seated' for item in conf['items']))

    async def sync_bounds(self, live=None, restore=False):
        """Hides the boundary (and its floor outline) while a Seated playspace is in use, and puts the
        wearer's own look back once a room is recognised with another playspace in use, the switch is
        off, or `restore` (FrameWork stopping). While the headset sleeps or looks for its room nothing
        changes, so waking up never flashes the walls. The wearer's look is kept in `bounds_file`
        first, so a restart of FrameWork or SteamVR still puts it back. If the wearer changes it while
        hidden, theirs stays for that playspace."""
        from . import steam_playspace
        async with self.bounds_lock:
            conf = self.conf()
            if restore or not (conf['enabled'] and conf['hide_seated_bounds']):
                universe, wanted, key = None, False, None
            else:
                if live is None:
                    try:
                        live = await self.live()
                    except ValueError:
                        return
                universe = live.get('universe') or ''
                if not universe:
                    return  # asleep, or the room not recognised yet: as it is
                item = in_use(conf, universe)
                wanted = self.bounds_wanted(universe)
                key = (universe, item['id']) if item else None
            if not wanted:
                self.bounds_yield = None
            saved = self._bounds_saved()
            missing = [name for name in HIDDEN if name not in saved] if wanted and saved is not None else []
            if missing:
                # Hidden by an earlier FrameWork, before the rest was part of the look.
                look = await steam_playspace.bounds_look()
                if look is not None and all(look[name] == HIDDEN[name] for name in saved if name in HIDDEN):
                    self._keep_look({**saved, **{name: look[name] for name in missing}})
                    await steam_playspace.set_bounds_look(**{name: HIDDEN[name] for name in missing})
                return
            if wanted and (saved is not None or key == self.bounds_yield):
                # The wearer's own change, looked for now and then (each look opens SteamVR's UI).
                if saved is None or time.monotonic() - self.bounds_checked < BOUNDS_CHECK:
                    return
                self.bounds_checked = time.monotonic()
                look = await steam_playspace.bounds_look()
                if look is not None and not is_hidden(look):
                    LOG.info('Boundary look changed while hidden: the wearer\'s stays')
                    self.bounds_file.unlink(missing_ok=True)
                    self.bounds_yield = key
                elif look is not None and saved.get('chaperone_off', look['chaperone_off']) != look['chaperone_off']:
                    # Switched off by the build that hid it that way: the wearer's own setting back.
                    await steam_playspace.set_bounds_look(chaperone_off=saved['chaperone_off'])
                    LOG.info('Seated boundary: the Chaperone System back as the wearer had it')
                return
            if wanted:
                look = await steam_playspace.bounds_look()
                if look is None:
                    return  # SteamVR's UI not there yet
                if is_hidden(look):
                    self.bounds_yield = key  # hidden already, by the wearer's own choice
                    return
                self._keep_look(look)
                await steam_playspace.set_bounds_look(**HIDDEN)
                self.bounds_checked = time.monotonic()
                LOG.info('Seated playspace in use: boundary hidden (kept: %s)', look)
            elif saved is not None:
                await steam_playspace.set_bounds_look(**saved)
                self.bounds_file.unlink(missing_ok=True)
                LOG.info('Boundary back as it was: %s', saved)
            elif self.bounds_file.exists():
                self.bounds_file.unlink(missing_ok=True)  # unreadable: nothing to put back

    async def room_setup(self, step):
        from . import steam_playspace
        try:
            started = await steam_playspace.room_setup(step)
        except (OSError, ConnectionError, RuntimeError, TimeoutError) as exc:
            raise ValueError("SteamVR's room setup is not reachable") from exc
        if not started:
            raise ValueError("SteamVR's room setup is not available right now")
        return await self.status()
