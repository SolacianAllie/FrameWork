"""Docking to the PC's monitors: the service's watcher (FrameWork.watch_monitors).

While Monitors is on and the Frame is paired (or something is docked to a monitor), this asks the
PC's monitor helper where its monitors are (the companion's /screens/docking), lines the PC's
tracking space up with the Frame's (screen_docking.RuntimeAlignment) and tells the native overlay
where the Panel and the Command Bar dock (a `monitor_dock` message). Each request also carries what
the PC needs from the Frame: the controllers' grip and pointer for moving monitors
(monitor_input.MonitorGripInput), and the Panel's and the Bracers' places. A press on a monitor's
header button opens or closes the Panel there.

Requests are paced: never more than one in flight (a request running in a thread cannot be
stopped, and starting others would use up the thread pool), once a second while the PC has no
monitors to offer, every frame while a monitor is being dragged, and none while the headset rests.
"""
import asyncio
import time
from .customization import theme_colors
from .monitor_input import MonitorGripInput
from .screen_docking import validate_snapshot as validate_screen_docking
from .screen_docking import (validate_dock, RuntimeAlignment, compose as compose_monitor_pose, panel_target,
                             validate_attachments, detach_removed)

BAR_DOCKS = ('left', 'center', 'right', 'across')
LINKS = ('linked_left', 'linked_right', 'linked_above', 'linked_below')
TRACKING_FRESH = 0.3     # seconds: the Frame's own monitor tracking is recent enough to use
ANSWER_WAIT = 0.5        # the longest one pass waits for the PC (the request is kept, not sent again)
ANSWER_FRESH = 0.25      # an answer that took longer than this places nothing
REMOTE_FRESH_MS = 250    # the PC's tracking sample in an answer is recent enough to use
HEADER_FRESH_MS = 1500   # a header button press older than this was made before this session


def bar_requested(dock):
    return dock['bar'] in BAR_DOCKS and bool(dock['bar_screen'] or dock['screen'])


def linked_group(targets, screen):
    """`screen` and every monitor linked to it, directly or through others."""
    group = {screen}
    for _ in range(32):
        for target in targets:
            if target['id'] in group:
                group.update(target[key] for key in LINKS if target.get(key))
    return group


class MonitorPoll:
    """The watcher's state between passes."""

    def __init__(self):
        self.pending = None       # the one request in flight (a task running it in a thread)
        self.started = 0.0        # when it was sent
        self.controls = None      # what the next request sends the PC, or None
        self.sent_theme = None    # (helper session, palette) whose colours the PC was given
        self.idle = False         # the PC has no monitors to offer (or did not answer)
        self.moving = False       # a monitor is being dragged
        self.sharing = True       # the PC is capturing its monitors

    def interval(self, active):
        """Seconds until the next pass."""
        if not active or self.idle:
            return 1
        return 1 / 30 if self.moving else 0.1 if self.sharing else 0.25


class MonitorDockMixin:
    """Part of FrameWork (framework/server.py): self.store, self.pc, self.overlay, self.rpc."""

    def current_dock(self):
        return validate_dock(self.store.state['modules'].get('screens', {}).get('dock', {}))

    async def watch_monitors(self):
        grip = self.monitor_grip = MonitorGripInput()
        poll = MonitorPoll()
        tasks = [asyncio.create_task(grip.run()), asyncio.create_task(self._relay_monitor_input(grip, poll))]
        was_active = False
        try:
            while not self.stop.is_set():
                module = self.store.state['modules'].get('screens', {})
                dock = validate_dock(module.get('dock', {}))
                active = module.get('enabled', True) and (bool(dock['screen'] or dock['bar_screen']) or self.pc.paired())
                if active and self.resting():
                    # Nobody sees the monitors: no tracking, no controllers, no requests to the PC.
                    # The dock stays as it is, for when the headset is put on again.
                    grip.want('monitors', False)
                    if was_active:
                        await self.overlay.send({'type': 'monitor_watch', 'on': False})
                    was_active = False
                    await self.pause(1, 30)
                    continue
                grip.want('monitors', active)
                if active:
                    message, dock = await self._monitor_pass(grip, poll, dock)
                    if dock == self.current_dock():  # unless the dock changed meanwhile
                        await self.overlay.send(message)
                elif was_active:
                    await self.overlay.send({'type': 'monitor_dock', 'requested': False, 'bar': 'free', 'targets': []})
                    await self.overlay.send({'type': 'monitor_watch', 'on': False})
                    self.monitor_alignment = RuntimeAlignment()
                    self.monitor_dock_status = {'ready': False, 'reason': ''}
                if not active:
                    await self._drop_monitor_request(poll)
                was_active = active
                try:
                    await asyncio.wait_for(self.stop.wait(), timeout=poll.interval(active))
                except TimeoutError:
                    pass
        finally:
            grip.want('monitors', False)
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            await self._drop_monitor_request(poll)

    async def _relay_monitor_input(self, grip, poll):
        """The controllers' grip and pointer to the native overlay, every frame while the Frame's
        monitor tracking is fresh."""
        while True:
            local = self.overlay.monitor_tracking or {}
            fresh = (grip.enabled and local.get('physical_pointer') is True and
                     time.monotonic() - self.overlay.monitor_tracking_at <= TRACKING_FRESH)
            if fresh:
                await self.overlay.send({'type': 'controller_input', 'frame_session': local['session'],
                                         'frame_clock_ms': local.get('clock_ms'), **grip.snapshot(local, pointer=True)})
            await asyncio.sleep(1 / 60 if fresh and not poll.idle else 0.5)

    @staticmethod
    async def _drop_monitor_request(poll):
        if poll.pending is not None:
            poll.pending.cancel()
            await asyncio.gather(poll.pending, return_exceptions=True)
            poll.pending = None

    # ---- one pass: ask the PC, then place the Panel and the Command Bar ---------------------
    async def _monitor_pass(self, grip, poll, dock):
        """(the monitor_dock message for the overlay, the dock it was made for)."""
        message = {'type': 'monitor_dock', 'requested': bool(dock['screen']), 'target': None, 'bar_target': None,
                   'targets': [], 'selection': dock, 'side': dock['side'], 'bar': dock['bar'],
                   'bar_requested': bar_requested(dock)}
        reply = None
        try:
            await self.overlay.send({'type': 'monitor_watch', 'on': True})
            reply = await self._monitor_answer(grip, poll)
            poll.idle = reply.get('snapshot') is None  # the PC's monitor helper is not running
            local = self.overlay.monitor_tracking
            if time.monotonic() - self.overlay.monitor_tracking_at > TRACKING_FRESH or \
                    time.monotonic() - poll.started > ANSWER_FRESH:
                raise ValueError('Waiting for fresh monitor tracking.')
            remote = reply.get('tracking')
            if not isinstance(remote, dict) or remote.get('age_ms', 1000) > REMOTE_FRESH_MS:
                raise ValueError('Waiting for fresh monitor tracking.')
            snapshot = validate_screen_docking(reply.get('snapshot'))
            if reply.get('features', {}).get('monitor_remove') is True:
                released = detach_removed(dock, reply.get('screen_ids'))
                if released != dock:
                    await self.rpc('main', {'action': 'screens_dock', 'arg': released})
                    dock = released
            if await self._monitor_header_pressed(reply, snapshot, dock):
                dock = self.current_dock()
                message.update(requested=bool(dock['screen']), selection=dock, side=dock['side'])
            poll.moving = any(target.get('dragging', False) for target in snapshot['targets'])
            poll.sharing = reply.get('streaming') is not False
            if (remote.get('session'), remote.get('revision')) != (snapshot['runtime_session_id'], snapshot['space_revision']):
                raise ValueError('Waiting for the monitor tracking origin.')
            transform = self.monitor_alignment.update(local, remote)
            poll.controls = self._monitor_controls(reply, snapshot, local, transform, grip, dock)
            self._place_on_monitors(message, reply, snapshot, local, transform, dock)
        except (OSError, RuntimeError, ValueError, LookupError, TimeoutError, TypeError) as exc:
            # No answer (unpaired, unreachable, refused); a slow answer is still awaited.
            if reply is None and not isinstance(exc, TimeoutError):
                poll.idle = True
            poll.controls = None
            self.monitor_alignment = RuntimeAlignment()
            self.monitor_dock_status = {'ready': False, 'reason': str(exc) or 'Monitors unavailable.'}
        return message, dock

    async def _monitor_answer(self, grip, poll):
        """The PC's answer to the request in flight (one is sent when none is); TimeoutError when
        it has not come yet."""
        if poll.pending is None:
            poll.started = time.monotonic()
            customization = self.store.state['modules'].get('customization', {})
            palette = theme_colors(customization if customization.get('enabled', True) else {})
            colours = {'inactive': palette.get('text', '#f4f8ff'), 'accent': palette.get('accent', '#a675ff'),
                       'blue': palette.get('blue', '#30b9ff')}
            outgoing = self._with_fresh_input(poll.controls, grip, poll.started)
            poll.pending = asyncio.create_task(asyncio.to_thread(self._ask_monitors, poll, colours, outgoing))
        # Waited for without cancelling it (a request in a thread cannot be stopped), and without
        # asyncio.shield: Python logs a shielded request's later failure (the PC unreachable) as an
        # unhandled traceback. Its result is read once it is done.
        done, _ = await asyncio.wait({poll.pending}, timeout=ANSWER_WAIT)
        if not done:
            raise TimeoutError('The PC did not answer in time.')
        try:
            return poll.pending.result()
        finally:
            poll.pending = None

    def _with_fresh_input(self, controls, grip, now):
        """`controls` with the controllers as they are now (not as when the last answer came)."""
        if controls is None or 'controller_input' not in controls:
            return controls
        latest = self.overlay.monitor_tracking or {}
        tracked = latest if now - self.overlay.monitor_tracking_at <= TRACKING_FRESH else {}
        left = controls['controller_input']['hands']['left']
        return {**controls, 'controller_input': {
            **controls['controller_input'],
            **grip.snapshot(tracked, pointer='trigger_known' in left,
                            distances=tracked.get('pointer_distances') if 'ui_distance' in left else None)}}

    def _ask_monitors(self, poll, colours, controls):
        """(In a thread.) The PC's monitors, sending `controls` when there are some; the theme's
        colours too, once for each helper session."""
        reply = (self.pc.call('POST', '/screens/docking', controls) if controls is not None
                 else self.pc.call('GET', '/screens/docking'))
        features = reply.get('features', {})
        identity = ((reply.get('snapshot', {}).get('runtime_session_id'), tuple(sorted(colours.items())))
                    if isinstance(reply.get('snapshot'), dict) else None)
        if features.get('chrome_theme') and identity != poll.sent_theme:
            try:
                self.pc.call('POST', '/screens/theme',
                             colours if features.get('chrome_palette') else {k: v for k, v in colours.items() if k != 'blue'})
                poll.sent_theme = identity
            except (OSError, RuntimeError, ValueError):
                pass
        return reply

    async def _monitor_header_pressed(self, reply, snapshot, dock):
        """A monitor's header button was pressed since the last answer: the Panel opens on that
        monitor, or closes when it is already on it (or one linked to it). True when it did."""
        header = reply.get('framework_request')
        if not isinstance(header, dict) or type(header.get('id')) is not int or header['id'] < 0:
            return False
        session = snapshot['runtime_session_id']
        identity = (session, header['id'])
        # A new helper session: a press it reports that is older than the session was already seen.
        at, clock = header.get('at_ms'), reply.get('input_clock_ms')
        fresh = type(at) is int and type(clock) is int and 0 <= clock - at <= HEADER_FRESH_MS
        if self.monitor_header_request is None or self.monitor_header_request[0] != session:
            self.monitor_header_request = (session, 0) if fresh else identity
        elif 'at_ms' in header and not fresh:
            self.monitor_header_request = identity
        if header['id'] == 0 or identity == self.monitor_header_request or \
                not any(target['id'] == header.get('screen') for target in snapshot['targets']):
            return False
        self.monitor_header_request = identity
        if dock['screen'] in linked_group(snapshot['targets'], header['screen']):
            panel = await self.overlay.scene(opened=not self.overlay.open)
        else:
            await self.rpc('main', {'action': 'screens_snap',
                                    'arg': {'component': 'panel', 'screen': header['screen'], 'side': 'right'}})
            panel = await self.overlay.scene(opened=True)
        await self.overlay.send({'type': 'cue', 'kind': 'tab' if panel['open'] else 'close'})
        return True

    def _monitor_controls(self, reply, snapshot, local, transform, grip, dock):
        """What the next request sends the PC (by what its helper can take), or None."""
        features = reply.get('features', {})
        external = features.get('external_controls') is True
        relay = features.get('headset_grip') is True
        controls = {'runtime_session_id': snapshot['runtime_session_id'], 'space_revision': snapshot['space_revision'],
                    'attachments': local.get('attachments', []) if transform is not None and external else []}
        if features.get('framework_feedback') is True:
            controls['panel'] = {'open': self.overlay.open, 'screen': dock['screen']}
        if features.get('bracer_mounts') is True:
            controls['bracers'] = getattr(self.overlay, 'bracer_mounts', {}) or {}
        if relay:
            controls['controller_input'] = {
                'frame_session': local['session'], 'pc_clock_ms': reply.get('input_clock_ms'),
                **grip.snapshot(local, pointer=features.get('headset_pointer') is True,
                                distances=local.get('pointer_distances', {}) if features.get('headset_occlusion') else None)}
        return validate_attachments(controls) if relay or (external and transform is not None) else None

    def _place_on_monitors(self, message, reply, snapshot, local, transform, dock):
        """Fills in `message`: the monitors in the Frame's space, and the ones the Panel and the
        Command Bar dock to."""
        external = reply.get('features', {}).get('external_controls') is True
        message.update(frame_session=local['session'], frame_revision=local['revision'], requested=bool(dock['screen']),
                       selection=dock, side=dock['side'], bar=dock['bar'], bar_requested=bar_requested(dock))
        placed = ([{**target, 'external_controls': external, 'pose': compose_monitor_pose(transform, target['pose'])}
                   for target in snapshot['targets']] if transform is not None else [])
        message['targets'] = [target for target in placed if target['visible']]
        # Stopping capture keeps its already-docked utilities usable, so Resume stays reachable from the Panel.
        attachments = [{**target, 'visible': True} for target in placed] if reply.get('streaming') is False \
            else message['targets']
        message['target'] = panel_target(attachments, dock['screen'], dock['side'])
        bar_id = (dock['bar_screen'] or dock['screen']) if message['bar_requested'] else None
        message['bar_target'] = next((target for target in attachments if target['id'] == bar_id), None)
        expected = [message['target']] if dock['screen'] else []
        if message['bar_requested']:
            expected.append(message['bar_target'])
        ready = transform is not None and all(target is not None for target in expected)
        reason = self.monitor_alignment.reason if transform is None else '' if ready else 'Show the selected monitor to dock to it.'
        self.monitor_dock_status = {'ready': ready, 'candidate_count': len(message['targets']), 'reason': reason}
