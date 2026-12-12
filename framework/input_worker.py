"""Runs the Controls helper (native/framework_input) while SteamVR runs and acts on what it hears.

The helper reports aux presses, knock and tap sets, Room View changes and the game in front;
this worker looks up the action the user chose, runs it (here, or back in the helper for the
SteamVR calls), and confirms with a buzz and a sound. See framework/controls.py.
"""
import asyncio
import gzip
import json
import logging
import os
import shutil
import time
import urllib.parse
from collections import deque
from pathlib import Path

from . import audio, controls, vrsettings
from .overlay import steamvr_running
from .recorder import capture_parts
from .visor import visor_settings

LOG = logging.getLogger('framework.controls')
ACTED_ON = {'aux', 'aux_state', 'knock', 'tap', 'trial'}
BASE = Path(__file__).resolve().parent.parent
BINARY = BASE / 'native' / 'framework_input'
CHECK_SECONDS = 3.0
QUICK_EXIT = 10.0      # a helper that ends this soon after starting...
RETRY_AFTER = 30.0     # ...is started again only after this long
ROOM_VIEW_CONFIRM = 1.2
BLOCKED_WHILE_RECORDING = 'Passthrough stays off while recording (Block Passthrough)'
# The helper's calibration (native/gestures.hpp Calibrator) and check (its trial).
CALIBRATION_KNOCKS, CALIBRATION_GET_READY, CALIBRATION_SECONDS, CALIBRATION_CHECK_SECONDS = 10, 3.0, 90, 30


class InputWorker:
    def __init__(self, app, binary=BINARY):
        self.app, self.binary = app, binary
        self.process = None
        self.reader = None
        self.ready = {}
        self.started_at = 0.0
        self.retry_at = 0.0
        self.next_id = 0
        self.pending = {}           # request id -> future for the helper's result
        self.events = deque(maxlen=20)
        self.room_view = None       # from SteamVR's events, once one arrived
        self.room_view_changed = asyncio.Event()
        self.passthrough_lock = asyncio.Lock()  # one Room View change at a time
        self.scene = {'key': '', 'name': ''}
        self.head_pointer = False
        self.knock_sense = ''  # the helper's check: 'ok', 'no_poses', 'no_right'... (checkKnockSense)
        self.conflict = False
        self.peeking = False        # passthrough turned on by a held aux press
        self.calibration = None     # the walkthrough's state, for the panel
        self.recording = None
        self.sent_config = None
        self.queue = None           # presses and gestures, acted on in order away from the reader
        self.consumer = None

    # ---- settings ---------------------------------------------------------------------------
    def conf(self):
        return controls.merged(self.app.store.state['modules'].get('controls'))

    def wanted(self):
        return self.conf()['enabled'] and self.binary.is_file()

    # ---- lifecycle --------------------------------------------------------------------------
    async def keep_running(self, stop):
        while not stop.is_set():
            try:
                running = self.process is not None and self.process.returncode is None
                want = self.wanted() and await asyncio.to_thread(steamvr_running)
                if want and not running and time.monotonic() >= self.retry_at:
                    await self.start()
                elif not want and running:
                    await self.stop_helper()
                elif running:
                    await self.send_config()
            except Exception as exc:  # never let the watcher die
                LOG.warning('Controls watcher: %s', exc)
            try:
                await asyncio.wait_for(stop.wait(), CHECK_SECONDS)
            except TimeoutError:
                pass
        await self.stop_helper()

    async def start(self):
        try:
            self.process = await asyncio.create_subprocess_exec(
                str(self.binary), stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL)
        except OSError as exc:
            LOG.warning('Controls helper start failed: %s', exc)
            self.retry_at = time.monotonic() + RETRY_AFTER
            return False
        self.started_at = time.monotonic()
        self.ready, self.sent_config = {}, None
        self.room_view = None
        self.room_view_changed.clear()
        self.scene = {'key': '', 'name': ''}
        self.knock_sense = ''
        self.peeking = False
        self.queue = asyncio.Queue(maxsize=64)
        self.reader = asyncio.create_task(self._read(self.process))
        self.consumer = asyncio.create_task(self._act(self.queue))
        LOG.info('Controls helper started')
        return True

    async def stop_helper(self):
        process = self.process
        if process is None:
            return
        if process.returncode is None:
            await self._write('quit')
            try:
                await asyncio.wait_for(process.wait(), 3)
            except TimeoutError:
                process.terminate()
                try:
                    await asyncio.wait_for(process.wait(), 2)
                except TimeoutError:
                    process.kill()
        self.process = None
        # The helper maps the button back itself; this covers a helper that could not.
        await asyncio.to_thread(restore_aux, self.binary)

    async def _write(self, line):
        process = self.process
        if not process or process.returncode is not None or not process.stdin:
            return False
        try:
            process.stdin.write((line + '\n').encode('utf-8'))
            await process.stdin.drain()
            return True
        except (BrokenPipeError, ConnectionError, OSError):
            return False

    async def send_config(self, force=False):
        line = controls.helper_config(self.conf())
        if force or line != self.sent_config:
            if await self._write(line):
                self.sent_config = line

    async def _read(self, process):
        try:
            while process.stdout:
                raw = await process.stdout.readline()
                if not raw:
                    break
                try:
                    message = json.loads(raw)
                except (ValueError, UnicodeDecodeError):
                    continue
                if not isinstance(message, dict):
                    continue
                if message.get('type') in ACTED_ON:
                    # Acting can wait on the helper's own replies, which this loop delivers.
                    try:
                        self.queue.put_nowait(message)
                    except asyncio.QueueFull:
                        LOG.warning('Controls: too many presses at once; one dropped')
                    continue
                try:
                    await self.handle(message)
                except Exception as exc:
                    LOG.warning('Controls event failed: %s', exc)
        except (OSError, ValueError) as exc:
            LOG.warning('Controls helper pipe failed: %s', exc)
        finally:
            await process.wait()
            if self.process is process:
                self.process = None
                if time.monotonic() - self.started_at < QUICK_EXIT:
                    self.retry_at = time.monotonic() + RETRY_AFTER
                LOG.info('Controls helper ended (%s)', process.returncode)
            for future in self.pending.values():
                if not future.done():
                    future.set_exception(RuntimeError('The Controls helper stopped'))
            self.pending.clear()
            if self.consumer:
                self.consumer.cancel()

    async def _act(self, queue):
        while True:
            message = await queue.get()
            try:
                await self.handle(message)
            except Exception as exc:
                LOG.warning('Controls action failed: %s', exc)

    # ---- events from the helper -------------------------------------------------------------
    async def handle(self, message):
        kind = message.get('type')
        if kind == 'ready':
            self.ready = message
            self.conflict = bool(message.get('aux_conflict'))
            await self.send_config(force=True)
            if message.get('aux') is False:
                LOG.info('Controls: %s', message.get('aux_problem'))
        elif kind == 'result':
            future = self.pending.pop(message.get('id'), None)
            if future and not future.done():
                future.set_result(message)
        elif kind == 'aux':
            press = message.get('press')
            slot = 'long_press' if press == 'long' else f'press_{press}' if press in (1, 2, 3, 4, 5) else None
            if slot:
                await self.trigger('aux', slot, f'Aux {"long press" if slot == "long_press" else slot[-1] + "x"}')
        elif kind == 'aux_state':
            if message.get('down') is False and self.peeking:
                self.peeking = False
                await self.passthrough(False)
        elif kind in ('knock', 'tap'):
            count = message.get('count')
            slot = {2: 'double', 3: 'triple'}.get(count)
            if not slot:
                return
            section = 'knocks' if kind == 'knock' else 'taps'
            conf = self.conf()
            if self.scene['key'] and self.scene['key'] in conf['knocks']['blocked_apps']:
                self.note(f'{kind.capitalize()} ignored in {self.scene["name"] or self.scene["key"]}', True)
                return
            label = (f'{message.get("kind", "").capitalize()} knock ' if kind == 'knock' else 'Headset tap ') + \
                    ('twice' if slot == 'double' else 'three times')
            await self.trigger(section, slot, label, hand=message.get('hand', 'both'), count=count)
        elif kind == 'trial':
            await self.trial_event(message)
        elif kind == 'calibration':
            await self.calibration_event(message)
        elif kind == 'room_view':
            self.room_view = bool(message.get('shown'))
            self.room_view_changed.set()
        elif kind == 'status':
            if 'aux_conflict' in message:
                self.conflict = bool(message['aux_conflict'])
            if 'head_pointer' in message:
                self.head_pointer = bool(message['head_pointer'])
            if 'knock_sense' in message:
                self.knock_sense = str(message['knock_sense'])[:20]
            if 'scene_app' in message:
                self.scene = {'key': str(message['scene_app'])[:128], 'name': str(message.get('scene_name', ''))[:100]}
        elif kind == 'recording':
            if self.recording:
                await self.finish_recording(bool(message.get('ok')), int(message.get('samples') or 0))
        elif kind == 'log':
            LOG.info('Controls: %s', str(message.get('text', ''))[:300])

    def note(self, text, ok, detail=''):
        self.events.appendleft({'at': time.time(), 'text': text[:120], 'ok': ok, 'detail': detail[:200]})
        LOG.info('Controls: %s%s%s', text, ' -> ' if detail else '', detail)

    async def trigger(self, section, slot, label, hand='both', count=0):
        conf = self.conf()
        if not conf[section]['enabled'] and section != 'aux':
            return
        action = conf[section]['actions'][slot]
        if action == 'none':
            return
        try:
            detail = await self.run(action, conf, held=(section == 'aux' and slot == 'long_press'))
            ok = True
        except (ValueError, RuntimeError, OSError, TimeoutError) as exc:
            detail, ok = str(exc), False
        name = controls.ACTIONS.get(action, (action.removeprefix('command:'),))[0]
        self.note(f'{label}: {name}', ok, detail or '')
        await self.feedback(ok, section, hand, count)

    async def feedback(self, ok, section, hand, count):
        conf = self.conf()['feedback']
        if conf['haptics'] and section != 'aux':
            await self.buzz(hand if hand in ('left', 'right') else 'both', (count - 1 if ok else 3) or 1)
        elif conf['haptics'] and not ok:
            await self.buzz('both', 3)
        if conf['sounds']:
            await asyncio.to_thread(controls.play_sound, ok)

    async def buzz(self, hand, count):
        await self.helper('haptic', hand, str(count), wait=False)

    async def helper(self, *words, wait=True, timeout=6.0):
        """Asks the helper for one of its SteamVR actions; its value, or ValueError."""
        if not self.process or self.process.returncode is not None:
            raise ValueError('Controls is not running (SteamVR is off, or Controls is turned off)')
        self.next_id = self.next_id % 1_000_000 + 1
        ident = self.next_id
        future = asyncio.get_running_loop().create_future()
        if wait:
            self.pending[ident] = future
        await self._write(' '.join(['do', str(ident), *words]))
        if not wait:
            return ''
        try:
            reply = await asyncio.wait_for(future, timeout)
        except TimeoutError:
            self.pending.pop(ident, None)
            raise ValueError('SteamVR did not answer') from None
        if not reply.get('ok'):
            raise ValueError(reply.get('error') or 'It did not work')
        return reply.get('value', '')

    async def playspace(self, action):
        """Recentering (SteamVR's own, through the native panel or else the Controls helper) and
        Playspaces' actions."""
        spaces = getattr(self.app, 'playspaces', None)
        if action == 'recenter':
            if spaces is None or not getattr(self.app.overlay, 'playspaces', False):
                return await self.helper('recenter')
            await spaces.recenter()
            return 'recentered'
        if spaces is None or (action == 'playspace_next' and not spaces.enabled()):
            raise ValueError('Playspaces is turned off')
        if action == 'travel_toggle':
            on = not await spaces.travel_mode(fresh=True)
            await spaces.set_travel(on)
            return 'Travel Mode ' + ('on' if on else 'off')
        return await spaces.cycle()

    async def visor(self, action):
        """The Visor's actions: through the service's own requests, as the panel makes them."""
        app = self.app
        visor = visor_settings(app.store.state['modules'].get('visor'))

        def call(name, arg):
            return app.rpc('main', {'action': name, 'arg': arg})
        if action == 'visor_toggle':
            await call('set_visor', {'changes': {'enabled': not visor['enabled']}})
            return 'off' if visor['enabled'] else 'on'
        if action == 'visor_diagnostics':
            # Shown turns the Visor on too (the card is on the Visor); hidden leaves it as it is.
            on = not (visor['enabled'] and visor['items']['diagnostics']['on'])
            changes = {'items': {'diagnostics': {'on': on}}, **({'enabled': True} if on else {})}
            await call('set_visor', {'changes': changes})
            return 'shown' if on else 'hidden'
        if not visor['enabled']:
            raise ValueError('The Visor is off: turn it on first')
        if action == 'visor_access':
            if not await app.overlay.send({'type': 'visor_chord'}):
                raise ValueError('The headset overlay is not running')
            return 'off' if getattr(app.overlay, 'visor_armed', False) else 'on'
        if action == 'visor_unlock':
            on = not getattr(app.overlay, 'visor_unlocked', False)
            await call('visor_unlock', {'on': on})
            return 'unlocked' if on else 'locked'
        if action == 'visor_quick_check':
            await call('visor_calibrate', {'on': True, 'quick': True})
            return 'started'
        raise ValueError('Unknown Visor action')

    # ---- actions ----------------------------------------------------------------------------
    async def run(self, action, conf=None, held=False):
        """Runs one action (a controller press, a gesture, a Bracer button, Try); its result text."""
        detail = await self.perform(action, conf or self.conf(), held)
        if action in controls.SHOWN_ON_BAR:
            await self.app.strip_changed()
        return detail

    async def perform(self, action, conf, held):
        if action == 'passthrough_toggle':
            return await self.passthrough(None)
        if action == 'passthrough_peek':
            if await self.room_view_now():
                return 'already on'
            self.peeking = held
            return await self.passthrough(True)
        if action == 'passthrough_style':
            value = (await asyncio.to_thread(vrsettings.call, [['camera', 'roomViewStyle', 'int', None]]))[0]
            style = 4 if value.get('value') == 3 else 3
            await self._set('camera', 'roomViewStyle', 'int', style)
            return 'room only' if style == 4 else 'see-through'
        if action == 'perf_graph_toggle':
            value = (await asyncio.to_thread(vrsettings.call, [['perfcheck', 'perfGraphInHMD', 'bool', None]]))[0]
            shown = not bool(value.get('value'))
            await self._set('perfcheck', 'perfGraphInHMD', 'bool', shown)
            return 'shown' if shown else 'hidden'
        if action == 'brightness_cycle':
            value = (await asyncio.to_thread(vrsettings.call, [['steamvr', 'analogGain', 'float', None]]))[0]
            if 'error' in value:
                raise ValueError('SteamVR did not say the brightness')
            percent = controls.next_brightness(conf['brightness_levels'], float(value['value']))
            await self._set('steamvr', 'analogGain', 'float', controls.brightness_gain(percent))
            return f'{percent}%'
        if action == 'mic_mute_toggle':
            status = await asyncio.to_thread(audio.status, target=audio.SOURCE)
            if not status['available']:
                raise ValueError('The microphone is not available')
            await asyncio.to_thread(audio.set_muted, not status['muted'], target=audio.SOURCE)
            return 'unmuted' if status['muted'] else 'muted'
        if action == 'audio_mirror_toggle':
            result = await self.app.set_pc_audio_mirror()
            return 'on' if result.get('on') else 'off'
        if action == 'screenshot':
            if not capture_parts(self.app.store.state['modules'].get('capture'))['screenshots']:
                raise ValueError('Screenshots are switched off in Capture')
            folder = os.path.expanduser(self.app.screenshot_folder())
            await asyncio.to_thread(os.makedirs, folder, 0o755, True)
            path = await self.helper('screenshot', urllib.parse.quote(folder, safe=''),
                                     '1' if conf['screenshots']['to_steam'] else '0', timeout=8)
            self.app.screenshots.nudge()  # copied to the PC (Copy to PC), when it is on
            return Path(path).name
        if action == 'record_toggle':
            name = await self.app.recorder.toggle()
            return ('saving ' if self.app.recorder.stopping else 'recording ') + name
        if action in ('recenter', 'playspace_next', 'travel_toggle'):
            return await self.playspace(action)
        if action == 'pc_keyboard':
            # The FrameWork keyboard typing on the PC desktop (Monitors' desktop keyboard). Open but
            # typing on the Frame, it types on the PC instead.
            keyboard = getattr(self.app, 'framework_keyboard', None)
            on = not getattr(keyboard, 'typing_on_pc', False)
            await self.app.rpc('main', {'action': 'desktop_keyboard', 'arg': {'on': on}})
            return 'open' if on else 'closed'
        if action == 'frame_keyboard':
            return 'on' if await self.app.set_pc_keyboard_passthrough() else 'off'
        if action == 'dashboard_open':
            return await self.helper('dashboard')
        if action == 'original_aux':
            return await self.helper('original_aux')
        if action in ('media_play_pause', 'media_next', 'media_previous'):
            return await asyncio.to_thread(controls.media, action)
        if action == 'vrchat_mute':
            osc = conf['osc']
            host = osc['host'] if osc['host'] != 'auto' else self.pc_host()
            if not host:
                raise ValueError('No PC found: pair the PC, or enter its address under Controls')
            return await asyncio.to_thread(controls.send_osc, host, osc['port'], osc['address'])
        if action == 'framework_panel':
            await self.app.overlay.toggle()
            return 'switched'
        if action.startswith('visor_'):
            return await self.visor(action)
        if action.startswith('command:'):
            ident = action[8:]
            for command in conf['commands']:
                if command['id'] == ident:
                    return await asyncio.to_thread(controls.run_command, command['argv'])
            for path in controls.command_folder_entries():
                if path.name == ident:
                    return await asyncio.to_thread(controls.run_command, [str(path)])
            raise ValueError('That command no longer exists')
        if action == 'none':
            return ''
        raise ValueError('Unknown action')

    async def _set(self, section, key, kind, value):
        reply = (await asyncio.to_thread(vrsettings.call, [[section, key, kind, value]]))[0]
        if 'error' in reply:
            raise ValueError(f'SteamVR refused the setting: {reply["error"]}')

    def pc_host(self):
        pc = getattr(self.app, 'pc', None)
        if pc is None:
            return None
        if pc.host:
            return pc.host
        try:
            from .pc_companion import load_pairing, streaming_peers
            peers = streaming_peers()
            if peers:
                return peers[0]
            pairing = load_pairing(pc.pairing_path)
            return pairing['hosts'][0] if pairing and pairing['hosts'] else None
        except (OSError, ValueError, KeyError):
            return None

    async def room_view_now(self):
        """Whether passthrough (Room View) is on. In a game SteamVR reports each change as an
        event; in SteamVR Home it sends none, and its setting follows a change within 50 ms
        (measured on the Frame). The Command Bar's copy of Steam's button can lag, so it is not used."""
        visible = await self.visible_room_view()
        if visible is not None:
            return visible
        if self.scene['key'] and self.room_view is not None:
            return self.room_view
        reply = (await asyncio.to_thread(vrsettings.call, [['camera', 'enableConstructRoomView', 'bool', None]]))[0]
        if 'error' in reply or 'value' not in reply:
            if self.room_view is not None:
                return self.room_view
            raise ValueError('SteamVR did not say whether passthrough is on')
        return bool(reply['value'])

    async def visible_room_view(self):
        ui = getattr(self.app, 'room_view_ui', None)
        if ui is not None:
            try:
                state = await asyncio.wait_for(ui.state(), 1)
                if isinstance(state, dict) and type(state.get('showing')) is bool:
                    return state['showing']
            except (OSError, ConnectionError, RuntimeError, TimeoutError, ValueError):
                pass
        return None

    async def set_room_view(self, want):
        ui = getattr(self.app, 'room_view_ui', None)
        if ui is not None:
            try:
                if await asyncio.wait_for(ui.set(want), 1):
                    return
            except (OSError, ConnectionError, RuntimeError, TimeoutError, ValueError):
                pass
        await controls.set_room_view(want)

    async def _room_view_is(self, want):
        visible = await self.visible_room_view()
        if visible is not None:
            return visible is want
        if self.room_view_changed.is_set() and self.room_view == want:
            return True
        try:
            reply = (await asyncio.to_thread(vrsettings.call, [['camera', 'enableConstructRoomView', 'bool', None]]))[0]
        except (OSError, RuntimeError, ValueError):
            return False
        return reply.get('value') is want

    async def passthrough(self, want):
        """Sets Room View (None: the opposite of now), one change at a time, and confirms it.

        Steam's Room View button toggles, so it is pressed only when SteamVR's message could not
        be sent at all, and only while passthrough is still as it was. A message that was sent but
        not yet confirmed is never followed by a press: a late switch plus a press undid each
        other (on, then straight off again)."""
        async with self.passthrough_lock:
            before = await self.room_view_now()
            want = (not before) if want is None else want
            word = 'on' if want else 'off'
            if want == before:
                return word
            recorder = getattr(self.app, 'recorder', None)
            if want and recorder is not None and recorder.blocks_room():
                raise ValueError(BLOCKED_WHILE_RECORDING)
            self.room_view_changed.clear()
            try:
                await self.set_room_view(want)
            except (OSError, ConnectionError, TimeoutError, ValueError) as exc:
                LOG.info('Room View message could not be sent: %s', exc)
                if await self.room_view_now() != before:
                    return word
                if not await self.app.send_js('bar', 'window.FrameWorkBar&&FrameWorkBar.pressTray("room_view")',
                                              require_truthy=True):
                    raise ValueError('SteamVR did not switch passthrough') from None
                word += " (Steam's button)"
            started = time.monotonic()
            deadline = started + ROOM_VIEW_CONFIRM
            retried = False
            while True:
                if await self._room_view_is(want):
                    self.room_view = want
                    return word
                if time.monotonic() >= deadline:
                    break
                # The system-layer mailbox may not have a receiver during VR startup.
                # Repeating a desired state is safe even if the first message is late.
                # Never follow an unconfirmed message with Steam's toggle button.
                if not retried and time.monotonic() - started >= ROOM_VIEW_CONFIRM / 2:
                    retried = True
                    try:
                        await self.set_room_view(want)
                    except (OSError, ConnectionError, TimeoutError, ValueError):
                        pass
                self.room_view_changed.clear()
                try:
                    await asyncio.wait_for(self.room_view_changed.wait(), 0.1)
                except TimeoutError:
                    pass
            LOG.warning('Passthrough %s was sent but SteamVR did not confirm it', word)
            return word + ' (not confirmed)'

    # ---- calibration ----------------------------------------------------------------------------
    # One walkthrough per knock kind: a get-ready countdown, ten knocks (each one buzzes once if it
    # counted, twice if not, and the panel says why), then an automatic check: knocking twice with
    # the new thresholds saves them. Undo puts back what was there before.
    async def calibrate(self, kind):
        if kind not in controls.KINDS:
            raise ValueError('Choose together, surface or headset')
        if not self.process:
            raise ValueError('Controls is not running (SteamVR is off, or Controls is turned off)')
        if self.calibration and self.calibration['state'] in ('recording', 'checking'):
            await self.cancel_calibration()
        previous = self.conf()['knocks']['calibration'].get(kind)
        self.calibration = {'kind': kind, 'state': 'recording', 'count': 0, 'wanted': CALIBRATION_KNOCKS,
                            'last': None, 'history': [], 'result': None, 'previous': previous, 'check': None,
                            '_started': time.monotonic(), '_check_started': 0.0}
        await self._write(f'calibrate {kind}')
        return self.public_calibration()

    async def calibration_event(self, message):
        cal, state = self.calibration, message.get('state')
        if not cal or cal['state'] != 'recording':
            return
        if state == 'heard':
            heard = str(message.get('heard', ''))[:20]
            last = {'heard': heard, 'kind': str(message.get('kind', ''))[:12],
                    'peak': round(float(message.get('peak') or 0), 1), 'need': round(float(message.get('need') or 0), 1)}
            cal.update(count=int(message.get('count') or 0), last=last, history=(cal['history'] + [last])[-12:])
            if heard != 'countdown' and self.conf()['feedback']['sounds']:
                await asyncio.to_thread(controls.play_sound, heard == 'counted')
        elif state == 'done':
            peak, approach = float(message.get('peak') or 0), float(message.get('approach') or 0)
            cal.update(state='checking', count=cal['wanted'],
                       result={'peak': round(max(10.0, min(150.0, peak)), 3),
                               'approach': round(max(0.0, min(3.0, approach)), 3)})
            await self.check_calibration()
        elif state == 'expired':
            cal.update(state='expired', count=int(message.get('count') or 0))

    async def check_calibration(self):
        """Listens for a double knock with the new thresholds (the helper's trial)."""
        cal = self.calibration
        if not cal or not cal.get('result'):
            raise ValueError('Record the knocks first')
        cal.update(state='checking', check={'state': 'listening', 'heard_count': 0, 'heard_kind': ''},
                   _check_started=time.monotonic())
        await self._write(f'trial {cal["kind"]} {cal["result"]["peak"]} {cal["result"]["approach"]}')
        return self.public_calibration()

    async def trial_event(self, message):
        cal = self.calibration
        if not cal or cal['state'] != 'checking':
            return
        if message.get('ended'):
            cal['check'] = {'state': 'nothing', 'heard_count': 0, 'heard_kind': ''}
            return
        heard_kind, count = str(message.get('kind', ''))[:12], int(message.get('count') or 0)
        if heard_kind != cal['kind']:
            cal['check'] = {'state': 'other_kind', 'heard_count': count, 'heard_kind': heard_kind}
        elif count != 2:
            cal['check'] = {'state': 'wrong_count', 'heard_count': count, 'heard_kind': heard_kind}
        else:
            await self._write('trial cancel')
            self._store_calibration(cal['kind'], cal['result'])
            cal.update(state='saved', check={'state': 'passed', 'heard_count': 2, 'heard_kind': heard_kind})
            await self.send_config(force=True)
            await self.buzz('both', 1)
            if self.conf()['feedback']['sounds']:
                await asyncio.to_thread(controls.play_sound, True)
            LOG.info('Knock calibration saved for %s: %s', cal['kind'], cal['result'])

    def _store_calibration(self, kind, value):
        conf = controls.apply_changes(self.conf(), [[['knocks', 'calibration', kind], value]])
        self.app.store.mutate(lambda c: c['modules'].__setitem__('controls', conf))

    async def undo_calibration(self):
        cal = self.calibration
        if not cal or cal['state'] != 'saved':
            raise ValueError('Nothing to undo')
        self._store_calibration(cal['kind'], cal['previous'])
        await self.send_config(force=True)
        LOG.info('Knock calibration for %s put back', cal['kind'])
        self.calibration = None

    async def cancel_calibration(self):
        await self._write('calibrate cancel')
        await self._write('trial cancel')
        await self.send_config(force=True)
        self.calibration = None

    def public_calibration(self):
        cal = self.calibration
        if not cal:
            return None
        out = {k: v for k, v in cal.items() if not k.startswith('_')}
        now = time.monotonic()
        out['ready_in'] = round(max(0.0, cal['_started'] + CALIBRATION_GET_READY - now), 1)
        out['time_left'] = round(max(0.0, cal['_started'] + CALIBRATION_SECONDS - now))
        if cal['state'] == 'checking':
            out['time_left'] = round(max(0.0, cal['_check_started'] + CALIBRATION_CHECK_SECONDS - now))
        return out

    async def record(self, folder):
        if not self.process:
            raise ValueError('Controls is not running (SteamVR is off, or Controls is turned off)')
        if self.recording:
            raise ValueError('Already recording')
        stamp = time.strftime('%Y%m%d_%H%M%S')
        path = Path(folder) / f'FrameWork_Motion_{stamp}.csv'
        self.recording = {'path': str(path), 'state': 'recording', 'until': time.time() + 20}
        await self._write(f'record 20 {urllib.parse.quote(str(path), safe="")}')
        return self.recording

    async def finish_recording(self, ok, samples):
        path = Path(self.recording['path'])
        if ok and path.is_file():
            def compress():
                with path.open('rb') as source, gzip.open(str(path) + '.gz', 'wb') as target:
                    shutil.copyfileobj(source, target)
                path.unlink()
            await asyncio.to_thread(compress)
            self.recording = {'path': str(path) + '.gz', 'state': 'saved', 'samples': samples}
        else:
            self.recording = {'path': '', 'state': 'failed', 'samples': samples}

    # ---- status -------------------------------------------------------------------------------
    def public(self):
        conf = self.conf()
        running = self.process is not None and self.process.returncode is None
        return {
            'available': self.binary.is_file(),
            'running': running,
            'steamvr': bool(self.ready.get('vr')) if running else False,
            'aux': {'available': bool(self.ready.get('aux')) if running else None,
                    'problem': self.ready.get('aux_problem', '') if running else '',
                    'conflict': self.conflict, 'head_pointer': self.head_pointer},
            'room_view': self.room_view,
            'knock_sense': self.knock_sense if running else '',
            'scene': self.scene,
            'scene_blocked': bool(self.scene['key'] and self.scene['key'] in conf['knocks']['blocked_apps']),
            'events': list(self.events),
            'calibration': self.public_calibration(),
            'recording': self.recording,
            'catalog': controls.catalog(conf),
        }


def restore_aux(binary=BINARY):
    """Gives the aux button back to SteamVR (the helper does this itself on every exit it sees)."""
    if not Path(binary).is_file() or controls.process_running('frame-aux-shortcuts'):
        return  # while Frame Aux Shortcuts runs, the mapping is its own
    try:
        import subprocess
        subprocess.run([str(binary), '--restore-aux'], capture_output=True, timeout=5, check=False)
    except (OSError, Exception):
        pass
