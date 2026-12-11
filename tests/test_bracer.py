import asyncio
import json
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from framework.config import Store
from framework.overlay import (
    DEFAULT_WRIST,
    DEFAULT_SECONDARY_WRIST,
    OverlayWorker,
    valid_wrist,
    bracer_spots,
    check_bracer_layout,
    bracer_slots,
    pack_bracer_slots,
    WRIST_QUICK_ACTIONS,
)

ROOT = Path(__file__).resolve().parents[1]


class BracerSettingsTests(unittest.TestCase):
    def test_old_module_size_presets_migrate_once_to_framework_dimensions(self):
        for before, after in ((0.025, 0.035), (0.03, 0.045), (0.04, 0.06)):
            with tempfile.TemporaryDirectory() as folder:
                worker = OverlayWorker(SimpleNamespace(store=Store(Path(folder) / 'layout.json'), sessions={}))
                wrist = {**DEFAULT_WRIST, 'railSize': before}
                wrist.pop('buttonSizingKnown')
                worker.placement_path().write_text(
                    json.dumps(
                        {'width': 0.48, 'right': 0, 'up': 0, 'ahead': 0.55, 'wrist': wrist, 'wristSecondary': wrist}
                    )
                )
                migrated = worker.load_placement()
                for arm in ('wrist', 'wristSecondary'):
                    self.assertEqual(migrated[arm]['railSize'], after)
                    self.assertTrue(migrated[arm]['buttonSizingKnown'])
                    check_bracer_layout(migrated[arm])
                worker.save_placement(migrated)
                self.assertEqual(worker.load_placement()['wrist']['railSize'], after)

    def test_handle_settings_and_retired_move_action_migrate_per_arm(self):
        legacy = {
            'rail': ['home', 'bracer_move', 'bracer_lock'],
            'placements': {
                'home': {'face': 4, 'along': 0.2, 'across': 0},
                'bracer_move': {'face': 2, 'along': 0.1, 'across': 0},
            },
            'buttonRotations': {'home': 90, 'bracer_move': 45},
        }
        clean = valid_wrist(legacy)
        self.assertEqual(clean['rail'], ['home', 'bracer_lock'])
        self.assertEqual(set(clean['placements']), {'home'})
        self.assertEqual(clean['buttonRotations'], {'home': 90})
        self.assertEqual(valid_wrist({'handleFace': -1, 'handleKnown': True}), {'handleFace': -1, 'handleKnown': True})
        for invalid in (
            {'handleFace': 8},
            {'handleFace': -2},
            {'handleFace': True},
            {'handleKnown': 1},
            {'handleAlong': 1.1},
            {'handleOffset': -0.01},
            {'handleRotation': 181},
            {'handleGuide': 1},
        ):
            self.assertIsNone(valid_wrist(invalid), invalid)

        async def exercise(folder):
            worker = OverlayWorker(SimpleNamespace(store=Store(Path(folder) / 'layout.json'), sessions={}))
            await worker.panel_action(
                {
                    'action': 'wrist',
                    'handleFace': 7,
                    'handleAlong': 0.75,
                    'handleOffset': 0.04,
                    'handleRotation': 90,
                    'handleGuide': False,
                }
            )
            await worker.panel_action({'action': 'wrist', 'bracer': 'secondary', 'handleFace': 3, 'handleAlong': 0.25})
            saved = worker.load_placement()
            self.assertEqual(saved['wrist']['handleFace'], 7)
            self.assertEqual(saved['wrist']['handleRotation'], 90)
            self.assertFalse(saved['wrist']['handleGuide'])
            self.assertEqual(saved['wristSecondary']['handleFace'], 3)
            self.assertEqual(saved['wristSecondary']['handleAlong'], 0.25)
            # -1: the Bottom Inner rail of the fit, which the overlay works out.
            await worker.panel_action({'action': 'wrist', 'handleFace': -1})
            self.assertEqual(worker.load_placement()['wrist']['handleFace'], -1)
            # A Bracer saved before handleKnown had its handle on rail 0 by default: it moves to the
            # Bottom Inner rail once. Saved since, rail 0 is the user's choice and stays.
            path = worker.placement_path()
            raw = json.loads(path.read_text())
            for name in ('wrist', 'wristSecondary'):
                raw[name].pop('handleKnown', None)
                raw[name]['handleFace'] = 0
            path.write_text(json.dumps(raw))
            saved = worker.load_placement()
            self.assertEqual((saved['wrist']['handleFace'], saved['wristSecondary']['handleFace']), (-1, -1))
            self.assertTrue(saved['wrist']['handleKnown'])
            await worker.panel_action({'action': 'wrist', 'handleFace': 0})
            self.assertEqual(worker.load_placement()['wrist']['handleFace'], 0)
            self.assertEqual(worker.load_placement()['wristSecondary']['handleFace'], -1)

        with tempfile.TemporaryDirectory() as folder:
            asyncio.run(exercise(folder))

    def test_keyboard_carry_settings_are_validated_per_arm(self):
        value = {
            'keyboardKeep': True,
            'keyboardWidth': 0.5,
            'keyboardX': 0.1,
            'keyboardY': -0.2,
            'keyboardZ': 0.1,
            'keyboardTilt': -45,
            'keyboardTurn': 30,
            'keyboardRoll': 170,
        }
        self.assertEqual(valid_wrist(value), value)
        # The old dock switch: each Bracer's button now opens the keyboard on its own arm.
        self.assertEqual(valid_wrist({**value, 'keyboardMount': True}), value)
        self.assertNotIn('keyboardMount', DEFAULT_WRIST)
        self.assertFalse(DEFAULT_WRIST['keyboardKeep'])
        for invalid in (
            {'keyboardKeep': 'yes'},
            {'keyboardWidth': 0.1},
            {'keyboardWidth': 0.9},
            {'keyboardX': 0.7},
            {'keyboardY': -0.7},
            {'keyboardZ': 0.6},
            {'keyboardTilt': 181},
            {'keyboardRoll': 181},
        ):
            self.assertIsNone(valid_wrist(invalid), invalid)

    def test_keyboard_room_place_is_validated(self):
        # Where a keyboard not opened from a Bracer goes: relative to the head (native KeyboardRoomPlace).
        from framework.overlay import valid_placement, DEFAULT_PLACEMENT

        room = {
            'ahead': 0.6,
            'right': -0.1,
            'up': -0.4,
            'tilt': -35,
            'turn': 10,
            'roll': 0,
            'openers': {'left': 'left', 'right': 'left', 'steam': 'right'},
            'rooms': {'left': {'ahead': 0.4, 'up': -0.3}},
        }
        self.assertEqual(valid_placement({**DEFAULT_PLACEMENT, 'keyboard': room})['keyboard'], room)
        for invalid in (
            {'ahead': 0.1},
            {'up': 0.7},
            {'tilt': 91},
            {'roll': '0'},
            {'height': 0.1},
            [],
            {'openers': {'left': 'wrist'}},
            {'openers': {'panel': 'room'}},
            {'openers': []},
            {'rooms': {'steam': {'ahead': 0.5}}},
            {'rooms': {'left': {'ahead': 2}}},
        ):
            self.assertIsNone(valid_placement({**DEFAULT_PLACEMENT, 'keyboard': invalid}), invalid)

    def test_button_rotation_is_upright_at_zero_after_one_migration(self):
        # Saved before rotationKnown, the buttons stood upright at -180: that becomes 0, and any other
        # angle chosen by hand keeps its look (half a turn less, as the helper now adds one).
        for before, after in ((-180, 0), (180, 0), (90, -90), (-90, 90), (0, 0)):
            with tempfile.TemporaryDirectory() as folder:
                worker = OverlayWorker(SimpleNamespace(store=Store(Path(folder) / 'layout.json'), sessions={}))
                wrist = {**DEFAULT_WRIST, 'buttonRotation': before}
                wrist.pop('rotationKnown')
                worker.placement_path().write_text(
                    json.dumps(
                        {'width': 0.48, 'right': 0, 'up': 0, 'ahead': 0.55, 'wrist': wrist, 'wristSecondary': wrist}
                    )
                )
                migrated = worker.load_placement()
                for arm in ('wrist', 'wristSecondary'):
                    self.assertEqual(migrated[arm]['buttonRotation'], after, before)
                    self.assertTrue(migrated[arm]['rotationKnown'])
                worker.save_placement(migrated)
                # Saved since: the angle is the user's and stays.
                self.assertEqual(worker.load_placement()['wrist']['buttonRotation'], after)
        self.assertTrue(DEFAULT_WRIST['rotationKnown'])

    def test_rail_takes_controls_actions_and_your_own_commands(self):
        value = {
            'rail': ['home', 'run:screenshot', 'run:command:open-steam'],
            'placements': {'run:screenshot': {'face': 2, 'along': 0.3, 'across': 0}},
            'buttonRotations': {'run:command:open-steam': 45},
        }
        self.assertEqual(valid_wrist(value)['rail'], value['rail'])
        for invalid in (
            'run:',
            'run:Screenshot',
            'run:../x',
            'run:command:',
            'run:' + 'a' * 33,
            'screenshot',
            'run:command:a b',
        ):
            self.assertIsNone(valid_wrist({'rail': ['home', invalid]}), invalid)
        many = ['run:a%d' % index for index in range(17)]
        self.assertIsNone(valid_wrist({'rail': many}), 'at most 16 action buttons')
        self.assertIsNotNone(valid_wrist({'rail': many[:16]}))

    def test_unplaced_buttons_fill_the_top_rail_first_then_round_by_the_inside(self):
        # As the overlay (WristSettings::defaultSpot) and the page (cuffSpot) place them.
        from framework.overlay import BRACER_RAIL_SEQUENCE, bracer_rail_face

        for wrist in (
            DEFAULT_WRIST,
            DEFAULT_SECONDARY_WRIST,
            {**DEFAULT_WRIST, 'roll': -20, 'spin': 140, 'railTurn': 30},
        ):
            faces = [bracer_rail_face(wrist, order) for order in range(8)]
            self.assertEqual(sorted(faces), list(range(8)), 'each rail its own face')
            wrist = {
                **wrist,
                'frameworkButton': True,
                'placements': {},
                'rail': ['home', 'cooling', 'diagnostics', 'manage', 'accessibility', 'files', 'media', 'tweaks'],
            }
            spots, count = bracer_spots(wrist), bracer_slots(wrist)
            keys = ['framework', *wrist['rail']]
            for index, key in enumerate(keys):
                self.assertEqual(spots[key]['face'], faces[BRACER_RAIL_SEQUENCE[index // count]], key)
        self.assertEqual(bracer_rail_face(DEFAULT_WRIST, 0), 7, 'Top, on the left arm at rest')
        self.assertEqual(bracer_rail_face(DEFAULT_SECONDARY_WRIST, 0), 1, 'and the mirror face on the right')

    def test_eight_faces_fit_ranges_and_independent_launcher(self):
        for face in range(8):
            value = {
                'placements': {'home': {'face': face, 'along': 0.2, 'across': 0.003}},
                'bracerScale': 1.5,
                'bracerRadius': 0.07,
                'bracerLength': 0.4,
                'frameworkButton': False,
            }
            self.assertIsNotNone(valid_wrist(value))
        for value in (
            {'placements': {'home': {'face': 8, 'along': 0.2, 'across': 0}}},
            {'placements': {'home': {'face': True, 'along': 0.2, 'across': 0}}},
            {'placements': {'home': {'face': 2, 'along': float('nan'), 'across': 0}}},
            {'bracerScale': 0},
            {'bracerLength': 0.8},
            {'bracerRadius': 0.2},
            {'frameworkButton': 1},
            {'bracerFlare': -0.01},
            {'bracerFlare': 0.11},
            {'bracerFlare': True},
        ):
            self.assertIsNone(valid_wrist(value), value)
        self.assertFalse(DEFAULT_SECONDARY_WRIST['on'])
        self.assertEqual(DEFAULT_SECONDARY_WRIST['hand'], 'right')
        self.assertIsNotNone(valid_wrist({'rail': []}))
        self.assertIsNotNone(valid_wrist({'bracerFlare': 0.075, 'rail': list(WRIST_QUICK_ACTIONS)}))

    def test_large_buttons_reslot_legacy_positions_and_keep_rails_centered(self):
        for size in (0.035, 0.045, 0.06):
            wrist = {
                **DEFAULT_WRIST,
                'size': size,
                'railSize': 0.04,
                'bracerFlare': 0.06,
                'placements': {
                    'home': {'face': 0, 'along': 0.04, 'across': 0.01},
                    'manage': {'face': 0, 'along': 0.06, 'across': -0.01},
                },
            }
            wrist['placements'] = pack_bracer_slots(wrist)
            check_bracer_layout(wrist)
            for spot in bracer_spots(wrist).values():
                self.assertEqual(spot['across'], 0)
                slot = spot['along'] / wrist['bracerLength'] * bracer_slots(wrist) - 0.5
                self.assertAlmostEqual(slot, round(slot))

    def test_button_artwork_rotation_is_validated_and_saved_per_arm(self):
        self.assertIsNotNone(valid_wrist({'buttonRotation': 180, 'buttonRotations': {'framework': -90, 'home': 45}}))
        for value in (
            {'buttonRotation': 181},
            {'buttonRotation': True},
            {'buttonRotations': {'home': float('nan')}},
            {'buttonRotations': {'unknown': 90}},
            {'buttonRotations': {'home': True}},
        ):
            self.assertIsNone(valid_wrist(value))

        async def exercise(folder):
            worker = OverlayWorker(SimpleNamespace(store=Store(Path(folder) / 'layout.json'), sessions={}))
            await worker.panel_action({'action': 'wrist', 'buttonRotation': 90, 'buttonRotations': {'home': 45}})
            await worker.panel_action(
                {'action': 'wrist', 'bracer': 'secondary', 'buttonRotation': -90, 'buttonRotations': {'manage': 180}}
            )
            saved = worker.load_placement()
            self.assertEqual(saved['wrist']['buttonRotation'], 90)
            self.assertEqual(saved['wristSecondary']['buttonRotations'], {'manage': 180})
            self.assertEqual(saved['wrist']['buttonRotations'], {'home': 45})

        with tempfile.TemporaryDirectory() as folder:
            asyncio.run(exercise(folder))

    @unittest.skipUnless(
        os.environ.get('FRAMEWORK_TEST_WEBENGINE') == '1',
        'set FRAMEWORK_TEST_WEBENGINE=1 for real offscreen module layout checks',
    )
    def test_native_pages_resize_every_module_on_each_arm(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / 'tests/bracer_page_layout_test.py')], capture_output=True, text=True, timeout=45
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_offline_size_change_accepts_large_and_preserves_body_fit(self):
        async def exercise(folder):
            worker = OverlayWorker(SimpleNamespace(store=Store(Path(folder) / 'layout.json'), sessions={}))
            await worker.panel_action({'action': 'wrist', 'bracerFlare': 0.055, 'rail': list(WRIST_QUICK_ACTIONS)})
            await worker.panel_action({'action': 'wrist', 'size': 0.06, 'railSize': 0.04})
            wrist = worker.load_placement()['wrist']
            self.assertEqual(wrist['size'], 0.06)
            self.assertEqual(wrist['railSize'], 0.04)
            self.assertEqual(wrist['bracerFlare'], 0.055)
            check_bracer_layout(wrist)

        with tempfile.TemporaryDirectory() as folder:
            asyncio.run(exercise(folder))

    def test_collision_rejection_and_empty_launcher_space(self):
        value = {
            **DEFAULT_WRIST,
            'rail': ['home'],
            'placements': {'home': {'face': 7, 'along': 0.0225, 'across': 0}},
        }  # on the FrameWork button (Top)
        with self.assertRaisesRegex(ValueError, 'overlap'):
            check_bracer_layout(value)
        check_bracer_layout({**value, 'frameworkButton': False})
        check_bracer_layout({**value, 'placements': {'home': {'face': 3, 'along': 0.0225, 'across': 0}}})

    def test_offline_secondary_placement_does_not_overwrite_primary(self):
        async def exercise(folder):
            worker = OverlayWorker(SimpleNamespace(store=Store(Path(folder) / 'layout.json'), sessions={}))
            await worker.panel_action(
                {'action': 'wrist', 'placements': {'home': {'face': 4, 'along': 0.2, 'across': 0}}}
            )
            await worker.panel_action(
                {'action': 'wrist', 'bracer': 'secondary', 'on': True, 'frameworkButton': False, 'bracerScale': 1.25}
            )
            value = worker.load_placement()
            self.assertEqual(value['wrist']['placements']['home']['face'], 4)
            self.assertEqual(value['wristSecondary']['bracerScale'], 1.25)
            self.assertFalse(value['wristSecondary']['frameworkButton'])
            await worker.panel_action({'action': 'wrist', 'bracer': 'secondary', 'hand': 'left'})
            self.assertEqual(worker.load_placement()['wrist']['hand'], 'right')

        with tempfile.TemporaryDirectory() as folder:
            asyncio.run(exercise(folder))

    @unittest.skipUnless(
        shutil.which('g++')
        and Path(os.environ.get('FRAMEWORK_OPENVR_HEADERS', '/tmp/framework-openvr-sdk'), 'openvr.h').is_file(),
        'requires OpenVR SDK and Qt build tools',
    )
    def test_native_instance_names_and_transformed_touch_geometry(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / 'tests/bracer_native_fixture.py')], capture_output=True, text=True, timeout=90
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('transformed touch geometry passed', result.stdout)


if __name__ == '__main__':
    unittest.main()
