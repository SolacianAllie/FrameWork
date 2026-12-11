"""Devices: Steam Bluetooth manager lookup, sanitising, actions, and the RPC gate."""
import asyncio
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from framework import devices
from framework.config import Store
from framework.server import FrameWork

# A fake Steam UI: the Bluetooth service, its discovery store, Steam Input's controller list and
# the client-settings writer, as steam_modules leaves them once found.
FAKE_STEAM = r"""
const calls = [];
const service = {
  GetState: async () => reply({is_service_available: true, is_enabled: true, is_discovering: true, devices: [
    {id: 1, etype: 11, is_paired: true, is_connected: true, should_hide_hint: false},
    {id: 2, etype: 10, is_paired: false, is_connected: false, should_hide_hint: false, strength_raw: -60},
    {id: 3, etype: 1, is_paired: false, is_connected: false, should_hide_hint: true}]}),
  GetDeviceDetails: async ({id}) => reply({device: {id, name: 'Device ' + id, mac: 'AA:BB:CC:DD:EE:0' + id,
    battery_percent: id === 1 ? 64 : undefined, is_paired: id === 1, is_connected: id === 1}}),
  Pair: async arg => (calls.push(['Pair', arg]), reply({})),
  Forget: async arg => (calls.push(['Forget', arg]), reply({}, false)),
};
let released = 0;
const store = {RequestDiscovery: () => (calls.push(['RequestDiscovery']), () => { released++; })};
function setSetting(name, value) { calls.push(['SetSetting', name, value]); return 'SteamClient.Settings.SetSetting(' }
function reply(body, ok = true) { return {BSuccess: () => ok, GetEResult: () => 2, Body: () => ({toObject: () => body})}; }
const input = {
    RegisterForNotifyControllerListChanged() {},
    GetControllerList: async () => reply({controllers: [{controller_index: 0, name: 'Steam Frame Controllers',
      serial_number: 'SteamFrameVirtual', battery_level: 90, is_charging: false, is_bluetooth: false, mac_addr: []}]})};
const timers = [];
const window = {__fwSteam: {bluetooth: service, btStore: store, input, setSetting}};
"""


def run_js(*expressions):
    """Evaluate expressions in order against one fake Steam; returns results plus the call log."""
    script = FAKE_STEAM + """
const setTimeout = (fn, ms) => { timers.push(ms); return 1; };
const clearTimeout = () => {};
(async () => {
  const out = [];
  for (const expr of %s) out.push(await eval(expr));
  console.log(JSON.stringify({out, calls, released, timers}));
})();
""" % json.dumps(list(expressions))
    result = subprocess.run(['node', '-e', script], capture_output=True, text=True, timeout=20)
    if result.returncode:
        raise AssertionError(result.stderr)
    return json.loads(result.stdout)


@unittest.skipUnless(shutil.which('node'), 'node is required to run the Steam-side script')
class SteamScriptTests(unittest.TestCase):
    def test_state_lists_paired_and_visible_nearby_devices_with_details(self):
        result = run_js(devices.STATE)
        state = devices.clean_state(json.loads(result['out'][0]))
        self.assertEqual([d['name'] for d in state['paired']], ['Device 1'])
        self.assertEqual(state['paired'][0]['battery'], 64)
        self.assertEqual(state['paired'][0]['kind'], 'keyboard')
        self.assertEqual([d['id'] for d in state['nearby']], [2], 'Steam-hidden devices stay hidden')
        self.assertEqual([(d['name'], d['battery']) for d in state['vr']], [('Steam Frame Controllers', 90)],
                         'Steam Input controllers are listed')

    def test_actions_scan_and_power(self):
        result = run_js(devices.ACT % ('"Pair"', 2), devices.ACT % ('"Forget"', 1),
                        devices.SCAN % 'true', devices.SCAN % 'false', devices.ENABLE % 'false')
        self.assertEqual(result['out'], ['ok', 'failed:2', 'ok', 'ok', 'ok'])
        self.assertIn(['Pair', {'device': 2}], result['calls'])
        self.assertEqual(result['calls'].count(['RequestDiscovery']), 1)
        self.assertEqual(result['released'], 1, 'stopping releases our discovery request only')
        self.assertEqual(result['timers'], [devices.SCAN_SECONDS * 1000], 'a scan always times out')
        self.assertIn(['SetSetting', 'system_bluetooth_enabled', False], result['calls'])


class CleanTests(unittest.TestCase):
    def test_sanitises_and_sorts(self):
        state = devices.clean_state({'available': True, 'enabled': True, 'discovering': True, 'scanning': True,
            'devices': [
                {'id': 5, 'name': '  Far   away ', 'is_paired': False, 'strength_raw': -90, 'etype': 8},
                {'id': 6, 'name': '', 'mac': '00:11:22:33:44:55', 'is_paired': False, 'strength_raw': -40},
                {'id': 7, 'name': 'Near', 'is_paired': False, 'strength_raw': -40, 'battery_percent': 400},
                {'id': -1, 'name': 'bad id'}, 'junk']})
        self.assertEqual([d['name'] for d in state['nearby']], ['Near', 'Far away', '00:11:22:33:44:55'])
        self.assertIsNone(state['nearby'][0]['battery'], 'out-of-range battery is dropped')
        self.assertEqual(state['nearby'][1]['kind'], 'mouse')
        self.assertTrue(state['scanning'])
        self.assertEqual(devices.clean_state({'available': False}), {'available': False, 'vr': []})

    def test_nearby_devices_appear_once_and_only_while_heard(self):
        state = devices.clean_state({'available': True, 'enabled': True, 'devices': [
            {'id': 1, 'name': 'net', 'mac': '00:00:00:00:00:01', 'strength_raw': -80},
            {'id': 2, 'name': 'net', 'mac': '00:00:00:00:00:02', 'strength_raw': -58},
            {'id': 3, 'name': 'NET', 'mac': '00:00:00:00:00:03', 'strength_raw': -70},
            {'id': 4, 'name': 'Gone', 'mac': '00:00:00:00:00:04', 'strength_raw': 0},
            {'id': 5, 'name': '', 'mac': '00:00:00:00:00:05', 'strength_raw': -60},
            {'id': 6, 'name': '', 'mac': '00:00:00:00:00:06', 'strength_raw': -61}]})
        self.assertEqual([(d['name'], d['id']) for d in state['nearby']],
                         [('net', 2), ('00:00:00:00:00:05', 5), ('00:00:00:00:00:06', 6)],
                         'one entry per name with the strongest signal; unnamed devices by address; '
                         'devices no longer heard are dropped')

    def test_bhaptics_wearables_are_recognised(self):
        kinds = {name: (devices.clean_device({'id': 1, 'name': name})['kind'], devices.clean_device({'id': 1, 'name': name})['side'])
                 for name in ('TactSuit X40', 'Tactot', 'Tactosy2_L', 'Tactosy_H_R', 'Tactosy_F_L', 'Tactal',
                              'TactVisor', 'TactGlove_R', 'Keyboard')}
        self.assertEqual(kinds, {'TactSuit X40': ('haptic_vest', None), 'Tactot': ('haptic_vest', None),
                                 'Tactosy2_L': ('haptic_arms', 'left'), 'Tactosy_H_R': ('haptic_hands', 'right'),
                                 'Tactosy_F_L': ('haptic_feet', 'left'), 'Tactal': ('haptic_face', None),
                                 'TactVisor': ('haptic_face', None), 'TactGlove_R': ('haptic_glove', 'right'),
                                 'Keyboard': ('other', None)})


class VrListTests(unittest.TestCase):
    def tracked(self, source, cls, serial, kind_type='', side=None, battery=None, model='Model'):
        return {'class': cls, 'connected': True, 'side': side, 'model': model, 'serial': serial, 'maker': 'Valve',
                'type': kind_type, 'battery': battery, 'charging': False, 'source': source}

    def test_each_device_once_from_the_best_source(self):
        tracked = [self.tracked('frame', 'headset', 'H1', 'frame_hmd', battery=100),
                   self.tracked('frame', 'controller', 'R1', 'frame_controller', 'right', 63),
                   self.tracked('pc', 'headset', 'H1', 'frame_hmd'),
                   self.tracked('pc', 'controller', 'R1', 'frame_controller', 'right', 63),
                   self.tracked('pc', 'tracker', 'T1', 'vive_tracker', battery=40),
                   self.tracked('pc', 'tracker', 'T2', '', model='SlimeVR Tracker')]
        controllers = [devices.clean_controller(c) for c in (
            {'controller_index': 0, 'name': 'Steam Frame Controllers', 'serial_number': 'SteamFrameVirtual'},
            {'controller_index': 1, 'name': 'Pro Controller', 'is_bluetooth': True, 'battery_level': 55,
             'mac_addr': [0x11, 0x22, 0x33, 0x44, 0x55, 0x66]},
            {'controller_index': 2, 'name': 'Xbox Controller', 'battery_level': 80})]
        paired = [devices.clean_device({'id': 9, 'name': 'Pro Controller', 'mac': '11:22:33:44:55:66', 'is_paired': True})]
        out = devices.vr_list(tracked, controllers, paired)
        self.assertEqual([(d['name'], d['kind'], d['source']) for d in out], [
            ('Steam Frame', 'vr_headset', 'frame'), ('Steam Frame Controller', 'vr_controller', 'frame'),
            ('Xbox Controller', 'gamepad', 'input'), ('SlimeVR Tracker', 'vr_tracker', 'pc'),
            ('VIVE Tracker', 'vr_tracker', 'pc')])
        self.assertEqual(paired[0]['battery'], 55, 'a Bluetooth controller stays in the Bluetooth list with its battery')
        self.assertNotIn('serial', out[0], 'serial numbers are not sent to the panel')

    def test_combined_frame_controller_entry_stays_when_steamvr_is_off(self):
        controllers = [devices.clean_controller({'controller_index': 0, 'name': 'Steam Frame Controllers',
                                                 'serial_number': 'SteamFrameVirtual'})]
        self.assertEqual([d['name'] for d in devices.vr_list([], controllers, [])], ['Steam Frame Controllers'])

    def test_unreachable_sources_only_hide_their_devices(self):
        async def evaluate(expr):
            return json.dumps({'available': False})

        def broken():
            raise ConnectionError('PC asleep')
        frame = [self.tracked('frame', 'headset', 'H1', 'frame_hmd')]
        d = devices.Devices(evaluate, sources=[('frame', lambda: frame), ('pc', broken)])
        state = asyncio.run(d.state())
        self.assertEqual([x['name'] for x in state['vr']], ['Steam Frame'])


class ActionTests(unittest.IsolatedAsyncioTestCase):
    async def test_validation_and_results(self):
        sent = []

        async def evaluate(expr):
            sent.append(expr)
            return 'ok'
        d = devices.Devices(evaluate)
        with self.assertRaisesRegex(ValueError, 'Invalid Bluetooth action'):
            await d.act('rm -rf', 1)
        with self.assertRaisesRegex(ValueError, 'Invalid device'):
            await d.act('pair', '1; alert(1)')
        with self.assertRaisesRegex(ValueError, 'Invalid scan'):
            await d.scan('yes')
        self.assertEqual(sent, [], 'nothing reaches Steam before validation passes')
        await d.act('disconnect', 12)
        self.assertIn('bt.service["Disconnect"]({device: 12})', sent[-1])

        async def failing(expr):
            return 'failed:2'
        with self.assertRaisesRegex(ValueError, 'could not complete'):
            await devices.Devices(failing).act('pair', 1)


class RpcTests(unittest.IsolatedAsyncioTestCase):
    async def test_gate_and_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = FrameWork(Store(Path(tmp) / 'layout.json'))
            app.publish = lambda: asyncio.sleep(0)
            calls = []

            async def evaluate(expr):
                calls.append(expr)
                return json.dumps({'available': True, 'enabled': True, 'devices': []}) if 'should_hide_hint' in expr else 'ok'
            app.devices = devices.Devices(evaluate)
            state = await app.rpc('main', {'action': 'device_action', 'arg': {'action': 'connect', 'id': 3}})
            self.assertEqual(state, {'available': True, 'enabled': True, 'scanning': False, 'paired': [], 'nearby': [],
                                     'vr': []})
            with self.assertRaisesRegex(ValueError, 'Invalid Bluetooth action'):
                await app.rpc('main', {'action': 'device_action', 'arg': {'action': 'nope', 'id': 3}})
            with self.assertRaises(Exception):
                await app.rpc('bar', {'action': 'devices_status'})
            await app.rpc('main', {'action': 'set_module_enabled', 'arg': {'module_id': 'devices', 'enabled': False}})
            with self.assertRaisesRegex(ValueError, 'disabled'):
                await app.rpc('main', {'action': 'devices_status'})


if __name__ == '__main__':
    unittest.main()
