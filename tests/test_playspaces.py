import asyncio
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock
from types import SimpleNamespace

from framework import playspaces, steam_playspace
from framework.playspaces import (Playspaces, add, choose, edit, in_use, merged, remove, reorder, set_room,
                                  usable, validate)

ROOM = '2470626086659900244'
BEDROOM = '6276263372940212235'
TRAVEL = '1336022779708881428'


def live(universe=ROOM, activity=1):
    return {'universe': universe, 'activity': activity, 'tracking': True, 'calibration': 1,
            'play_area': [2.0, 2.0], 'walls': 4}


class RulesTest(unittest.TestCase):
    def conf(self):
        conf = merged(None)
        self.room = add(conf, ROOM, 'Living Room', 'room')
        self.seat = add(conf, ROOM, None, 'seated')
        validate(conf)
        return conf

    def test_new_playspaces_get_names_and_defaults(self):
        conf = self.conf()
        room, seat = conf['items']
        self.assertEqual(room, {'id': self.room, 'name': 'Living Room', 'kind': 'room', 'travel': False, 'universe': ROOM})
        self.assertEqual((seat['name'], seat['travel']), ('Seated 1', False), 'Travel Mode only when asked: it rebuilds tracking')

    def test_one_room_scale_playspace_per_room(self):
        conf = self.conf()
        with self.assertRaisesRegex(ValueError, 'saved as Living Room'):
            add(conf, ROOM, 'Den', 'room')
        bedroom = add(conf, BEDROOM, 'Bedroom', 'room')
        with self.assertRaisesRegex(ValueError, 'saved as Bedroom'):
            set_room(conf, self.room, BEDROOM)
        with self.assertRaisesRegex(ValueError, 'saved as Living Room'):
            edit(conf, self.seat, {'kind': 'room'})
        remove(conf, self.room)
        edit(conf, self.seat, {'kind': 'room'})  # its room is free now
        self.assertEqual([item['id'] for item in usable(conf, BEDROOM)], [bedroom])
        validate(conf)

    def test_a_room_needs_a_recognised_room(self):
        conf = merged(None)
        for universe in ('', None, 'abc'):
            with self.assertRaisesRegex(ValueError, 'not recognised a room'):
                add(conf, universe, 'Den')

    def test_this_is_the_room_rebinds_after_a_new_scan(self):
        conf = self.conf()
        choose(conf, ROOM, self.room)
        set_room(conf, self.room, BEDROOM)
        self.assertEqual(conf['items'][0]['universe'], BEDROOM)
        self.assertEqual(conf['active'], {}, "the old room's choice goes with it")
        self.assertEqual(in_use(conf, BEDROOM)['id'], self.room, 'the room is named as soon as it is recognised')

    def test_names_are_unique_and_tidied(self):
        conf = self.conf()
        with self.assertRaisesRegex(ValueError, 'already has that name'):
            edit(conf, self.seat, {'name': '  living   room '})
        edit(conf, self.seat, {'name': '  Car   seat '})
        self.assertEqual(conf['items'][1]['name'], 'Car seat')
        with self.assertRaises(ValueError):
            edit(conf, self.seat, {'name': ''})
        with self.assertRaises(ValueError):
            edit(conf, self.seat, {'name': 'x' * 31})
        with self.assertRaises(ValueError):
            edit(conf, self.room, {'travel': 'yes'})
        with self.assertRaises(ValueError):
            edit(conf, self.room, {'colour': 'red'})

    def test_in_use_follows_the_room(self):
        conf = self.conf()
        self.assertEqual(in_use(conf, ROOM)['id'], self.room, "a room's own playspace by default")
        choose(conf, ROOM, self.seat)
        self.assertEqual(in_use(conf, ROOM)['id'], self.seat)
        self.assertIsNone(in_use(conf, BEDROOM), 'a new room has none')
        self.assertIsNone(in_use(conf, ''))
        self.assertEqual([item['id'] for item in usable(conf, BEDROOM)], [self.seat], 'Seated works anywhere')

    def test_remove_and_reorder(self):
        conf = self.conf()
        choose(conf, ROOM, self.room)
        reorder(conf, [self.seat, self.room])
        self.assertEqual([item['id'] for item in conf['items']], [self.seat, self.room])
        with self.assertRaises(ValueError):
            reorder(conf, [self.seat])
        remove(conf, self.room)
        self.assertEqual(conf['active'], {}, 'no room keeps a removed playspace as its own')
        with self.assertRaisesRegex(ValueError, 'no longer exists'):
            remove(conf, self.room)

    def test_validation_rejects_bad_saved_data(self):
        conf = self.conf()
        for broken in ({'kind': 'standing'}, {'universe': 'abc'}, {'universe': ''}, {'home': [1] * 12},
                       {'travel': 1}):
            bad = merged(conf)
            bad['items'] = [{**conf['items'][0], **broken}]
            with self.assertRaises(ValueError, msg=broken):
                validate(bad)
        conf['active'] = {ROOM: 'missing00'}
        with self.assertRaises(ValueError):
            validate(conf)

    def test_a_limit_on_how_many(self):
        conf = merged(None)
        for _ in range(playspaces.MAX_PLAYSPACES):
            add(conf, ROOM, None, 'seated')
        with self.assertRaisesRegex(ValueError, 'Remove a playspace'):
            add(conf, ROOM, None, 'seated')

    def test_rooms_remembered_are_bounded(self):
        conf = self.conf()
        for n in range(playspaces.MAX_ACTIVE + 5):
            choose(conf, str(1000 + n), self.seat)
        self.assertEqual(len(conf['active']), playspaces.MAX_ACTIVE)
        self.assertIn(str(1000 + playspaces.MAX_ACTIVE + 4), conf['active'])
        validate(conf)


class FakeOverlay:
    def __init__(self, state):
        self.state, self.ops, self.fields = state, [], []

    async def playspace(self, op, **fields):
        self.ops.append(op)
        self.fields.append(fields)
        return dict(self.state)


class FakeStore:
    def __init__(self):
        self.state = {'modules': {}}

    def mutate(self, change):
        change(self.state)


class ServiceTest(unittest.TestCase):
    def setUp(self):
        self.overlay = FakeOverlay(live())
        self.app = SimpleNamespace(store=FakeStore(), overlay=self.overlay)
        self.spaces = Playspaces(self.app)
        self.spaces.steady_seconds = 0  # a new room id counts at once here (see test_passing_room_ids_are_ignored)
        self.spaces.calm_seconds = 0
        self.travel_calls = []

        async def travel(fresh=False):
            return self.spaces.travel

        async def set_travel(on):
            self.travel_calls.append(on)
            self.spaces.travel = on
            return on
        self.spaces.travel = False
        self.spaces.travel_mode = travel
        self.spaces.set_travel = set_travel

    def test_travel_mode_switches_are_spaced_out(self):
        switched = []

        async def switch(on):
            switched.append(on)
            return on

        spaces = Playspaces(self.app)

        async def travel(fresh=False):
            return spaces.travel
        spaces.travel, spaces.travel_mode, spaces._switch_travel = False, travel, switch
        self.run_(spaces.set_travel(True))
        self.run_(spaces.set_travel(True))  # already on: nothing to switch
        with self.assertRaisesRegex(ValueError, 'still restarting'):
            self.run_(spaces.set_travel(False))
        self.assertEqual((switched, spaces.travel), ([True], True))
        self.assertGreater(self.run_(spaces.status())['travel_wait'], 0)
        spaces.travel_ready = 0
        self.run_(spaces.set_travel(False))
        self.assertEqual(switched, [True, False])

    def tearDown(self):
        # FrameWork never writes SteamVR's playspace: the Frame's driver does not keep one written.
        self.assertTrue(set(self.overlay.ops) <= {'read', 'recenter'}, self.overlay.ops)

    def run_(self, coro):
        return asyncio.run(coro)

    def test_saving_names_this_room(self):
        status = self.run_(self.spaces.save_new('Living Room'))
        ident = status['settings']['items'][0]['id']
        self.assertEqual((status['active'], status['room']), (ident, ident))
        self.assertEqual(status['settings']['active'], {ROOM: ident})

    def test_the_room_is_recognised_without_a_restart(self):
        living = self.run_(self.spaces.save_new('Living Room'))['room']
        self.overlay.state['universe'] = BEDROOM
        status = self.run_(self.spaces.status())
        self.assertEqual((status['room'], status['active'], status['live']['universe']), ('', '', BEDROOM),
                         'a new room')
        bedroom = self.run_(self.spaces.save_new('Bedroom'))['room']
        self.overlay.state['universe'] = ROOM
        self.assertEqual(self.run_(self.spaces.status())['room'], living)
        self.overlay.state['universe'] = BEDROOM
        self.assertEqual(self.run_(self.spaces.status())['active'], bedroom)

    def test_standby_is_never_a_room(self):
        self.overlay.state.update(activity=3, universe='424242')
        with self.assertRaisesRegex(ValueError, 'Wake the headset'):
            self.run_(self.spaces.save_new())
        self.assertEqual(self.run_(self.spaces.status())['live']['universe'], '', 'no stand-in room shown')
        self.overlay.state.update(activity=1, universe='424242')
        with self.assertRaisesRegex(ValueError, 'not recognised a room'):
            self.run_(self.spaces.save_new())

    def test_a_room_playspace_is_used_only_in_its_room(self):
        ident = self.run_(self.spaces.save_new('Living Room'))['active']
        self.run_(self.spaces.use(ident))
        self.assertNotIn('recenter', self.overlay.ops, "a room keeps the Frame's own home")
        self.overlay.state['universe'] = BEDROOM
        with self.assertRaisesRegex(ValueError, 'not in Living Room'):
            self.run_(self.spaces.use(ident))

    def test_a_seated_playspace_recenters_and_turns_travel_on(self):
        ident = self.run_(self.spaces.save_new('Car', 'seated', True))['active']
        self.overlay.state['universe'] = BEDROOM
        status = self.run_(self.spaces.use(ident))
        self.assertEqual(self.travel_calls, [True])
        self.assertIn('recenter', self.overlay.ops)
        self.assertEqual(status['active'], ident, 'in use in the room it was chosen in')
        self.overlay.state['activity'] = 0
        with self.assertRaisesRegex(ValueError, 'Put the headset on'):
            self.run_(self.spaces.use(ident))

    def test_a_saved_room_keeps_its_home_when_a_seated_one_recenters(self):
        add_saved(self.spaces, ROOM, 'Living Room', 'room')
        desk = add_saved(self.spaces, ROOM, 'Desk', 'seated')
        self.run_(self.spaces.use(desk))
        self.assertEqual(self.overlay.fields[self.overlay.ops.index('recenter')], {'standing': False},
                         "the seated pose only: the Frame saves a standing Recenter into the room")
        self.overlay.ops.clear(), self.overlay.fields.clear()
        self.run_(self.spaces.recenter())
        self.assertEqual(self.overlay.fields[self.overlay.ops.index('recenter')], {'standing': True}, 'Recenter by hand: home here')
        car = add_saved(self.spaces, BEDROOM, 'Car', 'seated')
        self.overlay.state['universe'] = BEDROOM
        self.overlay.ops.clear(), self.overlay.fields.clear()
        self.run_(self.spaces.use(car))
        self.assertEqual(self.overlay.fields[self.overlay.ops.index('recenter')], {'standing': True}, 'no saved room here to keep')

    def test_the_boundary_changes_before_travel_mode_switches(self):
        seen = []

        async def sync():
            seen.append((in_use(self.spaces.conf(), ROOM)['name'], list(self.travel_calls)))
        self.app.sync_seated_bounds = sync
        desk = add_saved(self.spaces, ROOM, 'Desk', 'seated')
        self.spaces.save(lambda conf: edit(conf, desk, {'travel': True}))
        self.run_(self.spaces.use(desk))
        self.assertEqual((seen[0], self.travel_calls), (('Desk', []), [True]), 'hidden while Travel Mode had not switched yet')

    def test_saving_a_travel_playspace_turns_travel_mode_on(self):
        status = self.run_(self.spaces.save_new('Car', 'seated', True))
        self.assertEqual((self.travel_calls, status['travel']), ([True], True), 'the new one is in use, Travel Mode too')
        self.assertNotIn('recenter', self.overlay.ops, 'saving never recenters')

    def test_a_swap_holds_through_the_tracking_restart(self):
        """A Travel Mode switch restarts tracking: for a moment the Frame reports a passing room id,
        then this room again. The choice is this room's, and Recenter waits for the room."""
        order = []

        async def set_travel(on):
            self.travel_calls.append(on)
            self.spaces.travel = on
            self.overlay.state.update(universe=TRAVEL, tracking=True)  # passing id
            asyncio.get_running_loop().call_later(0.5, self.overlay.state.update, {'universe': ROOM})
            return on
        self.spaces.set_travel = set_travel
        recenter = self.overlay.playspace

        async def playspace(op, **fields):
            if op == 'recenter':
                order.append(self.overlay.state['universe'])
            return await recenter(op, **fields)
        self.overlay.playspace = playspace
        self.run_(self.spaces.save_new('Living Room'))
        self.spaces.steady_seconds = 2.0
        desk = self.run_(self.spaces.save_new('Desk', 'seated'))['active']  # Travel Mode off: no switch
        self.spaces.save(lambda conf: edit(conf, desk, {'travel': True}))
        room = self.run_(self.spaces.use(self.run_(self.spaces.status())['room']))['active']
        self.assertNotEqual(room, desk)
        status = self.run_(self.spaces.use(desk))
        self.assertEqual((status['active'], status['live']['universe']), (desk, ROOM), 'one tap is enough')
        self.assertEqual(self.spaces.conf()['active'], {ROOM: desk}, 'never saved under the passing id')
        self.assertEqual(order, [ROOM], 'recentered once back in the room')

    def test_passing_room_ids_are_ignored(self):
        self.run_(self.spaces.save_new('Living Room'))
        self.spaces.steady_seconds = 0.3
        self.overlay.state['universe'] = TRAVEL
        self.assertEqual(self.run_(self.spaces.live())['universe'], ROOM, 'still where it was')
        self.overlay.state['universe'] = BEDROOM  # a saved room counts at once
        self.spaces.save(lambda conf: add(conf, BEDROOM, 'Bedroom', 'room'))
        self.assertEqual(self.run_(self.spaces.live())['universe'], BEDROOM)
        self.overlay.state['universe'] = TRAVEL
        self.run_(self.spaces.live())
        self.run_(asyncio.sleep(0.35))
        self.assertEqual(self.run_(self.spaces.live())['universe'], TRAVEL, 'a new room, once it holds')

    def test_a_switch_too_soon_happens_on_its_own(self):
        async def scenario():
            car = (await self.spaces.save_new('Car', 'seated', True))['active']
            living = (await self.spaces.save_new('Living Room'))['active']
            self.travel_calls.clear()
            self.spaces.travel_ready = time.monotonic() + 0.4
            self.spaces.travel_wait = lambda: max(0, self.spaces.travel_ready - time.monotonic())
            status = await self.spaces.use(car)
            self.assertEqual((status['active'], status['travel_pending'], self.travel_calls), (car, True, []),
                             'in use at once; Travel Mode when it may')
            await asyncio.sleep(0.9)
            self.assertEqual(self.travel_calls, [True])
            self.spaces.travel_ready = time.monotonic() + 0.4
            await self.spaces.use(living)
            await self.spaces.use(car)  # changed again before the wait ran out: the latest wins
            await asyncio.sleep(0.6)
            self.assertEqual(self.travel_calls, [True], 'already on for Car')
        self.run_(scenario())

    def test_editing_the_one_in_use_applies_its_travel_mode(self):
        ident = self.run_(self.spaces.save_new('Living Room'))['active']
        self.run_(self.spaces.edit_live(ident, {'travel': True}))
        self.assertEqual(self.travel_calls, [True])
        self.spaces.travel = False
        self.run_(self.spaces.edit_live(ident, {'name': 'Lounge'}))
        self.assertEqual(self.travel_calls, [True], 'only a Travel Mode change applies')
        car = self.run_(self.spaces.save_new('Car', 'seated', True))['active']
        self.run_(self.spaces.use(ident))
        self.travel_calls.clear()
        self.run_(self.spaces.edit_live(car, {'travel': False}))
        self.assertEqual(self.travel_calls, [], 'not the one in use: saved only')

    def test_using_the_one_in_use_again_puts_its_travel_mode_back(self):
        ident = self.run_(self.spaces.save_new('Car', 'seated', True))['active']
        self.spaces.travel = False  # the Travel Mode button, by hand
        self.run_(self.spaces.use(ident))
        self.assertEqual(self.travel_calls, [True, True])
        self.assertIn('recenter', self.overlay.ops)

    def test_next_playspace_cycles_through_those_usable_here(self):
        room = self.run_(self.spaces.save_new('Living Room'))['active']
        self.run_(self.spaces.save_new('Car', 'seated', True))
        self.overlay.state['universe'] = BEDROOM
        self.run_(self.spaces.save_new('Bedroom'))
        self.overlay.state['universe'] = ROOM
        self.assertNotEqual(self.run_(self.spaces.status())['active'], room, 'Car, saved last here')
        self.assertEqual(self.run_(self.spaces.cycle()), 'Living Room')
        self.assertEqual(self.run_(self.spaces.cycle()), 'Car', 'never the bedroom from here')

    def test_this_is_the_room(self):
        ident = self.run_(self.spaces.save_new('Living Room'))['active']
        self.overlay.state['universe'] = BEDROOM  # the room was scanned again
        status = self.run_(self.spaces.set_room(ident))
        self.assertEqual((status['room'], status['active']), (ident, ident))

    def test_recenter_is_steamvrs_own(self):
        self.run_(self.spaces.recenter())
        self.assertIn('recenter', self.overlay.ops)


if __name__ == '__main__':
    unittest.main()


SET = steam_playspace.set_bounds_look  # the real one, before the tests' stand-in


class SeatedBoundsTest(unittest.TestCase):
    """While a Seated playspace is in use the room's boundary and its floor outline are hidden; the
    wearer's own look comes back."""
    MINE = {'alpha': 153, 'perimeter': True, 'room_view': 153, 'chaperone_off': False}
    SEATED = {**playspaces.HIDDEN, 'chaperone_off': False}  # the Chaperone System stays on

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.overlay = FakeOverlay(live())
        self.spaces = Playspaces(SimpleNamespace(store=FakeStore(), overlay=self.overlay))
        self.spaces.bounds_file = Path(self.tmp.name) / 'seated-bounds.json'
        self.spaces.steady_seconds = 0
        self.look, self.writes = dict(self.MINE), []

        async def get():
            return dict(self.look)

        async def put(**look):
            self.writes.append(look)
            self.look.update(look)
            return dict(self.look)
        patches = [mock.patch.object(steam_playspace, 'bounds_look', get),
                   mock.patch.object(steam_playspace, 'set_bounds_look', put)]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        self.addCleanup(self.tmp.cleanup)
        self.room = add_saved(self.spaces, ROOM, 'Living Room', 'room')
        self.desk = add_saved(self.spaces, ROOM, 'Desk', 'seated')

    def sync(self, restore=False, **state):
        self.overlay.state.update(state)
        asyncio.run(self.spaces.sync_bounds(restore=restore))

    def use(self, ident):
        self.spaces.save(lambda conf: choose(conf, ROOM, ident))

    def test_hidden_while_seated_and_back_after(self):
        self.use(self.desk)
        self.sync()
        self.assertEqual((self.look, self.spaces._bounds_saved()), (self.SEATED, self.MINE))
        self.sync()
        self.assertEqual(self.writes, [playspaces.HIDDEN], 'once')
        self.use(self.room)
        self.sync()
        self.assertEqual((self.look, self.spaces.bounds_file.exists()), (self.MINE, False))

    def test_sleep_and_looking_for_the_room_never_flash_the_walls(self):
        self.use(self.desk)
        self.sync()
        for state in ({'activity': 3}, {'activity': 1, 'universe': '424242'}, {'universe': ROOM}):
            self.sync(**state)
            self.assertEqual(self.look, self.SEATED, state)
        self.assertEqual(self.writes, [playspaces.HIDDEN])

    def test_back_in_another_room_when_switched_off_or_stopping(self):
        self.use(self.desk)
        self.sync()
        self.sync(universe=BEDROOM)
        self.assertEqual(self.look, self.MINE, 'a room with no Seated playspace in use')
        self.sync(universe=ROOM)
        self.spaces.set_options({'hide_seated_bounds': False})
        self.sync()
        self.assertEqual(self.look, self.MINE)
        self.spaces.set_options({'hide_seated_bounds': True})
        self.sync()
        self.sync(restore=True, activity=3)
        self.assertEqual(self.look, self.MINE, 'FrameWork stopping, even asleep')

    def test_a_restart_still_puts_the_wearers_look_back(self):
        self.use(self.desk)
        self.sync()
        later = Playspaces(self.spaces.app)
        later.bounds_file = self.spaces.bounds_file
        self.use(self.room)
        asyncio.run(later.sync_bounds())
        self.assertEqual(self.look, self.MINE)

    def test_the_wearers_own_change_stays(self):
        self.use(self.desk)
        self.sync()
        self.look = {**self.SEATED, 'perimeter': True}  # the floor outline back on, in SteamVR's settings
        self.spaces.bounds_checked = 0
        self.sync()
        self.spaces.bounds_checked = 0
        self.sync()
        self.assertEqual(self.writes, [playspaces.HIDDEN], 'not hidden again for this playspace')
        self.use(self.room)
        self.sync()
        self.use(self.desk)
        self.sync()
        self.assertEqual(self.look, self.SEATED, 'next time it is chosen')

    def test_a_look_hidden_by_an_earlier_framework_gains_room_view(self):
        self.use(self.desk)
        self.spaces.bounds_file.write_text(json.dumps({'alpha': 153, 'perimeter': True}))
        self.look = {**playspaces.HIDDEN, 'room_view': 153, 'chaperone_off': False}
        self.sync()
        kept = {name: self.MINE[name] for name in playspaces.HIDDEN}  # the Chaperone System was never touched
        self.assertEqual((self.look, self.spaces._bounds_saved()), (self.SEATED, kept))
        self.use(self.room)
        self.sync()
        self.assertEqual(self.look, self.MINE)

    def test_the_chaperone_system_stays_on_and_one_switched_off_comes_back(self):
        # Switched off, the Frame drew its own walls instead (seen worn, 2026-12-13).
        self.use(self.desk)
        self.sync()
        self.assertNotIn('chaperone_off', self.writes[0])
        self.look['chaperone_off'] = True  # as the build that switched it off left it
        self.spaces.bounds_checked = 0
        self.sync()
        self.assertEqual((self.look, self.writes[-1]), (self.SEATED, {'chaperone_off': False}))
        self.assertTrue(self.spaces.bounds_file.exists(), 'still hidden, the look still kept')

    def test_an_unset_chaperone_setting_reads_as_on(self):
        read = steam_playspace._look({'alpha': 153, 'perimeter': True, 'room_view': 153, 'chaperone_off': None})
        self.assertEqual(read, self.MINE)
        with self.assertRaises(ValueError):
            asyncio.run(SET(chaperone_off=1))

    def test_options_are_validated(self):
        for bad in ({}, {'hide_seated_bounds': 1}, {'other': True}, None):
            with self.assertRaises(ValueError):
                self.spaces.set_options(bad)


def add_saved(spaces, universe, name, kind):
    return spaces.save(lambda conf: add(conf, universe, name, kind))
