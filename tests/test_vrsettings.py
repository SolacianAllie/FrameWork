"""SteamVR settings helper: allowlist, validation, defaults, the held connection, saved files, routing."""
import asyncio
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from framework import vrsettings
from framework.config import Store
from framework.server import FrameWork


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.store, self.calls = {('steamvr', 'dominantEye'): 1}, []

        def call(ops):
            self.calls.append(ops)
            out = []
            for section, key, kind, value in ops:
                if value is not None:
                    self.store[(section, key)] = value
                out.append({'value': self.store.get((section, key))})
            return out
        self.catalog = vrsettings.Catalog(vrsettings.FRAME_SETTINGS, call=call)

    def test_read_fills_defaults_in_one_call(self):
        values = self.catalog.read()
        self.assertEqual(values['dominant_eye'], 1)
        self.assertIs(values['dominant_eye_only'], False, 'unset setting reports its default')
        self.assertEqual(len(self.calls), 1, 'one request for every setting')

    def test_write_validates_before_touching_steamvr(self):
        for name, value, message in (('steamvr', True, 'Unknown'), ('dominant_eye', 2, 'out of range'),
                                     ('eye_tracking', 1, 'on or off'), ('highlight_foveated', True, 'number')):
            with self.assertRaisesRegex(ValueError, message):
                self.catalog.write(name, value)
        self.assertEqual(self.calls, [])
        self.assertEqual(self.catalog.write('dominant_eye', 0), 0)
        self.assertEqual(self.calls[-1], [['steamvr', 'dominantEye', 'int', 0]])

    def test_text_settings_go_through_set_string_and_get_string(self):
        """The Mirror Device on Windows: SteamVR keeps audio/playbackMirrorDevice as text."""
        import ctypes
        store, errp = {}, ctypes.POINTER(ctypes.c_int)

        def set_string(section, key, value, err):
            store[(section, key)] = value

        def get_string(section, key, out, size, err):
            if (section, key) not in store:
                err[0] = vrsettings.NOT_SET
                return
            ctypes.memmove(out, store[(section, key)] + b'\0', min(len(store[(section, key)]) + 1, size))
        functions = [ctypes.CFUNCTYPE(None, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p, errp)(set_string),
                     ctypes.CFUNCTYPE(None, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_void_p, ctypes.c_uint32, errp)(get_string)]
        table = (ctypes.c_void_p * 11)()
        table[4], table[vrsettings.GET_STRING] = (ctypes.cast(f, ctypes.c_void_p).value for f in functions)
        device = '{0.0.0.00000000}.{5e3b1c2a-0000-4000-8000-000000000001}'
        self.assertEqual(vrsettings.settings_ops(table, [['audio', 'playbackMirrorDevice', 'string', device],
                                                         ['audio', 'playbackMirrorDeviceName', 'string', None]]),
                         [{'value': device}, {'value': None}])
        catalog = vrsettings.Catalog({'device': ('audio', 'playbackMirrorDevice', 'string', '', None, 255)}, call=None)
        self.assertEqual(catalog.validate('device', 'FiiO'), 'FiiO')
        for bad in ('x' * 256, 'two\nlines', 7, None):
            with self.assertRaisesRegex(ValueError, 'text'):
                catalog.validate('device', bad)
        self.assertEqual(vrsettings._coerce('string', 'FiiO'), 'FiiO')
        self.assertIsNone(vrsettings._coerce('string', 3))

    def test_pc_names_are_not_frame_settings(self):
        self.assertFalse(set(vrsettings.PC_SETTING_NAMES) & set(vrsettings.FRAME_SETTINGS))


class HeldTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / 'held.json'
        self.written, self.up, self.reply, self.now = [], True, {}, 0.

        def call(ops):
            if isinstance(self.reply, Exception):
                raise self.reply
            self.written.append((ops[0][1], ops[0][3]))
            return [self.reply or {'value': ops[0][3]}]
        self.catalog = vrsettings.Catalog(vrsettings.FRAME_SETTINGS, call=call)
        self.held = self.make()

    def make(self):
        return vrsettings.Held(self.catalog, self.path, up=lambda: self.up, clock=lambda: self.now)

    def apply(self):
        done = self.held.apply()
        self.now += 21
        return {**done, **self.held.apply()}

    def test_written_at_once_while_steamvr_runs(self):
        self.assertEqual(self.held.write('dominant_eye', 0), (0, False))
        self.assertEqual((self.written, self.held.values, self.path.exists()), ([('dominantEye', 0)], {}, False))

    def test_kept_until_steamvr_takes_it(self):
        self.up = False
        self.assertEqual(self.held.write('dominant_eye', 0), (0, True))
        self.held.write('eye_tracking', False)
        self.held.write('dominant_eye', 1)
        with self.assertRaises(ValueError):
            self.held.write('dominant_eye', 7)
        self.assertEqual(self.make().values, {'dominant_eye': 1, 'eye_tracking': False})
        self.assertEqual(self.apply(), {})
        self.assertEqual(self.written, [])
        self.up, self.reply = True, RuntimeError('SteamVR stopped answering')
        self.assertEqual(self.apply(), {})
        self.assertEqual(len(self.held.values), 2, 'it did not answer: still kept')
        self.reply = {}
        self.assertEqual(self.apply(), {'dominant_eye': 1, 'eye_tracking': False})
        self.assertEqual((self.held.values, self.make().values), ({}, {}))

    def test_a_setting_steamvr_refuses_is_not_kept(self):
        self.reply = {'error': 'SteamVR did not accept the setting'}
        with self.assertRaises(vrsettings.Refused):
            self.held.write('dominant_eye', 0)
        self.assertEqual(self.held.values, {})
        self.up = False
        self.held.write('dominant_eye', 0)
        self.up = True
        self.assertEqual(self.apply(), {})
        self.assertEqual(self.held.values, {})

    def test_a_newer_direct_change_replaces_a_kept_one(self):
        self.up = False
        self.held.write('dominant_eye', 0)
        self.up = True
        self.held.write('dominant_eye', 1)
        self.assertEqual(self.held.values, {})
        self.up = False
        self.held.write('eye_tracking', False)
        self.held.forget('eye_tracking')
        self.assertEqual(self.make().values, {})

    def test_an_unreadable_or_invalid_file_keeps_only_what_is_valid(self):
        self.path.write_text('not json')
        self.assertEqual(self.make().values, {})
        self.path.write_text(json.dumps({'dominant_eye': 0, 'eye_tracking': 'yes', 'other': 1}))
        self.assertEqual(self.make().values, {'dominant_eye': 0})


# A stand-in for `vrsettings.py --session`: same pipe protocol, no SteamVR. Every start is
# counted, because each start is one OpenVR connection and each end one disconnect.
FAKE_HELPER = r"""
import json, os, sys
mode, starts, devices = sys.argv[1], sys.argv[2], sys.argv[3]
with open(starts, 'a') as f:
    f.write('x')
def send(obj):
    sys.stdout.write(json.dumps(obj) + '\n'); sys.stdout.flush()
if mode == 'down':
    send({'error': 'SteamVR is not running'}); sys.exit(0)
send({'ready': True})
answered = 0
for line in sys.stdin:
    request = json.loads(line)
    if mode == 'hang':
        continue
    if request['op'] == 'devices':
        send(json.load(open(devices)))
    elif any(op[1] == 'broken' for op in request['ops']):
        send({'error': 'SteamVR could not read the setting (2)'})
    else:
        send([{'value': op[3] if op[3] is not None else True} for op in request['ops']])
    answered += 1
    if mode in ('crash', 'quit') and answered == 1:
        sys.exit(1 if mode == 'crash' else 0)
"""

RAW_DEVICES = [{'index': 0, 'class': 'headset', 'connected': True, 'role': 0, 'model': 'Steam Frame', 'serial': 'S',
                'maker': 'Valve', 'type': 'frame_hmd', 'battery': 100, 'charging': True},
               {'index': 1, 'class': 'controller', 'connected': True, 'role': 1, 'model': 'Roy_Left', 'serial': 'L',
                'battery': 140, 'charging': 'yes'},
               {'index': 2, 'class': 'display_redirect'}, 'junk']


class SessionTests(unittest.TestCase):
    """One held OpenVR connection: never one per request, and no reconnect loop after a fault."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        (self.tmp / 'helper.py').write_text(FAKE_HELPER)
        (self.tmp / 'devices.json').write_text(json.dumps(RAW_DEVICES))
        self.now = 1000.0

    def session(self, *modes, server=None):
        modes = list(modes)

        def spawn():
            mode = modes.pop(0) if len(modes) > 1 else modes[0]
            return subprocess.Popen([sys.executable, '-I', str(self.tmp / 'helper.py'), mode,
                                     str(self.tmp / 'starts'), str(self.tmp / 'devices.json')],
                                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        session = vrsettings.Session(spawn=spawn, server=lambda: server, clock=lambda: self.now,
                                     timeout=1.0, start_timeout=5.0)
        self.addCleanup(lambda: session.proc and session._stop(session.proc))
        return session

    def starts(self):
        path = self.tmp / 'starts'
        return len(path.read_text()) if path.exists() else 0

    def test_many_requests_share_one_connection(self):
        session = self.session('ok')
        ops = [['steamvr', 'sharpening', 'bool', None]]
        for _ in range(12):
            self.assertEqual(vrsettings.call(ops, session=session), [{'value': True}])
            cleaned = vrsettings.clean_tracked(vrsettings.tracked(session=session), 'frame')
        self.assertEqual([(d['class'], d['side'], d['battery'], d['charging']) for d in cleaned],
                         [('headset', None, 100, True), ('controller', 'left', None, False)])
        self.assertEqual(self.starts(), 1, 'one connection for every settings read and device poll')
        self.assertEqual(vrsettings.clean_tracked({'error': 1}, 'pc'), [])

    def test_errors_from_steamvr_keep_the_connection(self):
        session = self.session('ok')
        with self.assertRaisesRegex(RuntimeError, 'could not read'):
            vrsettings.call([['steamvr', 'broken', 'bool', None]], session=session)
        vrsettings.call([['steamvr', 'sharpening', 'bool', None]], session=session)
        self.assertEqual(self.starts(), 1)

    def test_steamvr_not_running_is_retried_after_a_pause(self):
        session = self.session('down', 'ok')
        with self.assertRaisesRegex(RuntimeError, 'not running'):
            vrsettings.tracked(session=session)
        with self.assertRaisesRegex(RuntimeError, 'not running'):
            vrsettings.tracked(session=session)
        self.assertEqual(self.starts(), 1, 'no new attempt inside the pause')
        self.now += vrsettings.RETRY_SOON + 1
        self.assertTrue(vrsettings.tracked(session=session))
        self.assertEqual(self.starts(), 2)

    def test_a_helper_that_dies_mid_session_is_not_restarted_in_a_loop(self):
        session = self.session('crash', 'ok')
        vrsettings.tracked(session=session)
        time.sleep(0.3)  # it has exited with an error
        for _ in range(5):
            with self.assertRaisesRegex(RuntimeError, 'did not answer'):
                vrsettings.tracked(session=session)
        self.assertEqual(self.starts(), 1, 'no reconnect while the same SteamVR keeps running')
        self.now += vrsettings.RETRY_AFTER_FAULT + 1
        vrsettings.tracked(session=session)
        self.assertEqual(self.starts(), 2)

    def test_a_hung_helper_is_stopped_and_not_replaced_at_once(self):
        session = self.session('hang', 'ok')
        with self.assertRaisesRegex(RuntimeError, 'did not answer'):
            vrsettings.tracked(session=session)
        self.assertIsNone(session.proc)
        with self.assertRaisesRegex(RuntimeError, 'did not answer'):
            vrsettings.tracked(session=session)
        self.assertEqual(self.starts(), 1)

    def test_after_steamvr_quits_reconnect_depends_on_whether_it_is_the_same_vrserver(self):
        ended = subprocess.Popen([sys.executable, '-c', 'pass'])
        ended.wait()
        cases = ((ended.pid, 0.0, 2, 'that vrserver is gone: reconnect at once'),
                 (None, vrsettings.RETRY_SOON + 1, 2, 'unknown vrserver: after a short pause'),
                 (os.getpid(), vrsettings.RETRY_SOON + 1, 1, 'same vrserver still up: wait out RETRY_AFTER_FAULT'))
        for server, wait, starts, why in cases:
            (self.tmp / 'starts').unlink(missing_ok=True)
            session = self.session('quit', 'ok', server=server)
            vrsettings.tracked(session=session)
            time.sleep(0.3)  # SteamVR said quit; the helper left cleanly
            try:
                vrsettings.tracked(session=session)
            except RuntimeError:
                self.now += wait
                try:
                    vrsettings.tracked(session=session)
                except RuntimeError:
                    pass
            self.assertEqual(self.starts(), starts, why)


class SavedSettingsTests(unittest.TestCase):
    """read_saved answers like SteamVR does, from its files, without connecting."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.user, self.runtime = root / 'steamvr.vrsettings', root / 'SteamVR'
        common = self.runtime / 'resources' / 'settings'
        driver = self.runtime / 'drivers' / 'vrlink' / 'resources' / 'settings'
        common.mkdir(parents=True)
        driver.mkdir(parents=True)
        (common / 'default.vrsettings').write_text(json.dumps({'steamvr': {'preferredFoveatedAngle': 0.0}}))
        (driver / 'default.vrsettings').write_text(json.dumps(
            {'driver_vrlink': {'useSharpening': False, 'sharpeningStrength': 0.2, 'allowMultipleLinks': True}}))
        self.ops = [['driver_vrlink', 'useSharpening', 'bool'], ['driver_vrlink', 'sharpeningStrength', 'float'],
                    ['driver_vrlink', 'allowMultipleLinks', 'bool'], ['steamvr', 'preferredFoveatedAngle', 'int'],
                    ['driver_vrlink', 'useOSCFace', 'bool']]

    def read(self):
        return vrsettings.read_saved(self.ops, str(self.user), str(self.runtime))

    def test_saved_value_then_driver_default_then_steamvr_default(self):
        self.user.write_text(json.dumps({'driver_vrlink': {'useSharpening': True, 'sharpeningStrength': 0.4567},
                                         'steamvr': {'preferredFoveatedAngle': -6}}))
        self.assertEqual(self.read(), [True, 0.457, True, -6, None])

    def test_missing_user_file_means_defaults_and_wrong_types_fall_through(self):
        self.assertEqual(self.read(), [False, 0.2, True, 0, None])
        self.user.write_text(json.dumps({'driver_vrlink': {'useSharpening': 'yes'}}))
        self.assertEqual(self.read()[0], False)

    def test_unreadable_user_file_is_an_error(self):
        self.user.write_text('{"driver_vrlink": ')
        with self.assertRaisesRegex(RuntimeError, 'unreadable'):
            self.read()

    def test_catalog_reads_through_saved_without_calling_steamvr(self):
        def no_connection(ops):
            raise AssertionError('connected to SteamVR for a read')
        catalog = vrsettings.Catalog({'osc_face': ('driver_vrlink', 'useOSCFace', 'bool', False, None, None),
                                      'strength': ('driver_vrlink', 'sharpeningStrength', 'float', 0.45, 0.0, 1.0)},
                                     call=no_connection, saved=lambda ops: vrsettings.read_saved(
                                         ops, str(self.user), str(self.runtime)))
        self.assertEqual(catalog.read(), {'osc_face': False, 'strength': 0.2})


class RoutingTests(unittest.IsolatedAsyncioTestCase):
    async def test_frame_settings_stay_local_and_pc_settings_go_to_the_companion(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = FrameWork(Store(Path(tmp) / 'layout.json'))
            app.publish = lambda: asyncio.sleep(0)
            local, remote = [], []
            app.frame_vr.call = lambda ops: (local.append(ops), [{'value': op[3]} for op in ops])[1]
            app.pc.paired = lambda: True

            def pc_call(method, path, body=None):
                remote.append((method, path, body))
                return {'vr': {'values': {}}}
            app.pc.call = pc_call
            streaming = {'active': False, 'links': 0}

            async def streaming_active():
                return dict(streaming)
            app.streaming_active = streaming_active
            await app.rpc('main', {'action': 'set_vr_setting', 'arg': {'name': 'eye_tracking', 'value': False}})
            self.assertEqual(local[0], [['steamvr', 'allowEyeTracking', 'bool', False]])
            self.assertNotIn(('POST', '/vr-setting'), [r[:2] for r in remote])
            for name, value in (('foveated_angle', 4), ('multilink', False), ('foveated_sharpening', False)):
                with self.assertRaisesRegex(ValueError, 'Start streaming'):
                    await app.rpc('main', {'action': 'set_vr_setting', 'arg': {'name': name, 'value': value}})
            self.assertFalse([ops for ops in local if any(op[1] == 'sharpening' and op[3] is not None for op in ops)],
                             'streaming settings are not written while not streaming')
            streaming['active'] = True
            await app.rpc('main', {'action': 'set_vr_setting', 'arg': {'name': 'foveated_angle', 'value': 4}})
            self.assertIn(('POST', '/vr-setting', {'name': 'foveated_angle', 'value': 4}), remote)
            with self.assertRaisesRegex(ValueError, 'Unknown setting'):
                await app.rpc('main', {'action': 'set_vr_setting', 'arg': {'name': 'steamvr/x', 'value': 1}})
            self.assertEqual(await app.rpc('main', {'action': 'streaming_status', 'arg': {}}),
                             {'active': True, 'links': 0}, 'the desktop reads the same streaming state')

    async def test_pc_streaming_settings_are_remembered_for_when_the_pc_is_offline(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = FrameWork(Store(Path(tmp) / 'layout.json'))
            app.publish = lambda: asyncio.sleep(0)
            app.frame_vr.call = lambda ops: [{'value': op[3]} for op in ops]
            app.pc.paired = lambda: True

            async def streaming_active():
                return {'active': False, 'links': 0}
            app.streaming_active = streaming_active
            online = {'multilink': True, 'foveated_angle': 4, 'osc': True, 'bogus': 'x'}
            app.pc.call = lambda method, path, body=None: {'capture': {'state': 'idle'}, 'vr': {'values': dict(online)}}
            status = await app.rpc('main', {'action': 'tweaks_status', 'arg': {}})
            self.assertNotIn('pc_vr_saved', status, 'live values need no saved copy')

            def offline(method, path, body=None):
                raise ConnectionError('PC companion unreachable')
            app.pc.call = offline
            reloaded = FrameWork(Store(Path(tmp) / 'layout.json'))  # survives a FrameWork restart
            reloaded.pc.paired, reloaded.pc.call = (lambda: True), offline
            reloaded.frame_vr.call = app.frame_vr.call
            reloaded.streaming_active = streaming_active
            status = await reloaded.rpc('main', {'action': 'tweaks_status', 'arg': {}})
            self.assertEqual(status['pc_vr_saved']['values'], {'multilink': True, 'foveated_angle': 4, 'osc': True})
            self.assertFalse(status['streaming']['active'])

    async def test_the_pc_app_sets_the_frames_settings_at_any_time(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = FrameWork(Store(Path(tmp) / 'layout.json'))
            app.publish = lambda: asyncio.sleep(0)
            writes = []
            app.frame_vr.call = lambda ops: (writes.append(ops[0][1:]), [{'value': op[3]} for op in ops])[1]
            app.frame_vr.read = lambda: {'foveated_sharpening': True, 'eye_tracking': True}

            async def streaming_active():
                return {'active': False, 'links': 0}
            app.streaming_active = streaming_active
            up = [True]
            app.frame_vr_held.up = lambda: up[0]

            async def change(value, **more):
                return await app.rpc('main', {'action': 'set_vr_setting', 'arg': {
                    'name': 'foveated_sharpening', 'value': value, **more}})
            await change(False, hold=True)
            self.assertEqual(writes, [['sharpening', 'bool', False]], 'no stream needed')
            with self.assertRaisesRegex(ValueError, 'Start streaming'):
                await change(True)
            with self.assertRaisesRegex(ValueError, 'Start streaming'):
                await app.rpc('main', {'action': 'set_vr_setting', 'arg': {
                    'name': 'multilink', 'value': True, 'hold': True}})
            up[0] = False
            self.assertFalse((await change(False, hold=True))['frame_vr']['values']['foveated_sharpening'],
                             'shown as it will be')
            self.assertEqual(len(writes), 1)
            # One set on the headset since then wins.
            await app.rpc('main', {'action': 'set_vr_setting', 'arg': {'name': 'eye_tracking', 'value': False, 'hold': True}})
            await app.rpc('main', {'action': 'set_vr_setting', 'arg': {'name': 'eye_tracking', 'value': True}})
            self.assertEqual(app.frame_vr_held.values, {'foveated_sharpening': False})

    async def test_frame_settings_remain_available_when_steamvr_stops(self):
        async def inline(function, *args, **kwargs):
            return function(*args, **kwargs)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'layout.json'
            app = FrameWork(Store(path))
            values = {'eye_tracking': False, 'dominant_eye': 0, 'foveated_sharpening': True}
            app.frame_vr.read = lambda: dict(values)
            with patch('framework.server.asyncio.to_thread', inline):
                self.assertEqual((await app.frame_vr_settings())['values'], values)
            reloaded = FrameWork(Store(path))

            def unavailable():
                raise RuntimeError('SteamVR is not running')
            reloaded.frame_vr.read = unavailable
            with patch('framework.server.asyncio.to_thread', inline):
                self.assertIsNone((await reloaded.frame_vr_settings())['values'])
            self.assertEqual(reloaded.frame_vr_saved['values'], values)


if __name__ == '__main__':
    unittest.main()
