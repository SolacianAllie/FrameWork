import json
import shutil
import subprocess
import unittest
from unittest.mock import AsyncMock

from framework.steam_room_view import RoomView


class RoomViewTests(unittest.IsolatedAsyncioTestCase):
    async def test_visible_state_is_separate_from_manual_toggle(self):
        ui = RoomView()
        ui.evaluate = AsyncMock(return_value={'showing': True, 'enabled': False})
        self.assertEqual(await ui.state(), {'showing': True, 'enabled': False})
        for invalid in (None, {}, True, {'showing': 1, 'enabled': False}):
            ui.evaluate.return_value = invalid
            self.assertIsNone(await ui.state())

    @unittest.skipUnless(shutil.which('node'), 'requires Node for the SteamVR UI fixture')
    async def test_explicit_off_handles_forced_room_view_without_changing_boundary_configuration(self):
        for showing, manual, want, expected in [
            (True, False, False, [['outside', True], ['camera', False]]),
            (True, True, False, [['camera', False]]),
            (False, False, True, [['camera', True]]),
        ]:
            ui = RoomView()
            ui.evaluate = AsyncMock(return_value=True)
            self.assertTrue(await ui.set(want))
            expression = ui.evaluate.call_args.args[0]
            script = '''const fs=require('fs'),vm=require('vm'),data=JSON.parse(fs.readFileSync(0,'utf8')),calls=[];
 const VRHTML={VRChaperone:{SetOutOfBoundsPlayAllowed:value=>calls.push(['outside',value])},
 VROverlayInternal:{SetCameraRoomViewEnabled:value=>calls.push(['camera',value])}};
 const window={VRHTML,RoomViewStore:{roomViewShowing:data.showing,roomViewEnabled:data.manual}};
 vm.runInNewContext(data.expression,{window,VRHTML});process.stdout.write(JSON.stringify(calls));'''
            result = subprocess.run(
                ['node', '-e', script],
                input=json.dumps({'showing': showing, 'manual': manual, 'expression': expression}),
                text=True,
                capture_output=True,
                check=True,
            )
            self.assertEqual(json.loads(result.stdout), expected)
            self.assertNotIn('VRSettings', expression, 'persistent boundary settings are untouched')

    async def test_missing_modern_api_retains_legacy_path(self):
        ui = RoomView()
        ui.evaluate = AsyncMock(return_value=False)
        self.assertFalse(await ui.set(False))
        with self.assertRaises(ValueError):
            await ui.set(0)


if __name__ == '__main__':
    unittest.main()
