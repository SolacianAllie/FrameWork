"""FrameWork service. Connects ONLY to Steam's loopback CDP debugger.

No root, no device settings changes, no dependency on Framey.
"""
import asyncio
import json
import os
import re
import signal
import subprocess
import time
from pathlib import Path

from . import __version__ as VERSION
from .cdp import WebSocket, overlay_pages, pages
from .config import Store, ID, STRIP_ITEMS
from .fan_probe import sample as fan_sample
from .icons import Icons
from . import windows as window_owners
from .pc_companion import Companion
from .cooling import MAX_PWM, PROFILES, controller_current, controller_state
from . import audio
from .conflicts import scan as scan_conflicts
from .incidents import Recorder as IncidentRecorder
from .diagnostics import _route as wifi_route, _wifi as wifi_link, _battery as frame_battery, visor_system
from .connection import Health
from . import notifications
from .stream_indicator import read_indicator, read_hosts
from .steam_frame import read_active_frame
from .monitor_dock import MonitorDockMixin
from .modules import ModuleRegistry
from .overlay import OverlayWorker
from . import controls as controls_settings
from .input_worker import InputWorker
from . import room_backup
from . import storage
from .programs import PREFIX as PROGRAM, Programs
from .devices import Devices
from .radios import Radios
from .steam_audio import SteamAudio
from .steam_room_view import RoomView
from . import vrsettings
from .customization import (theme_catalog, theme_colors, passthrough_hue, movie_catalog, importable_movies,
                            DEFAULT_MOVIE_FOLDER)
from .steam_movies import SteamMovieSettings
from .system_theme import SystemTheme, theme_config
from .keyboard_theme import KeyboardTheme, keyboard_config
from .framework_keyboard import FrameworkKeyboard, KeyboardHandle, layout_catalog
from .visor import BUTTONS as VISOR_BUTTONS, ChordDetector, pressed_buttons, visor_settings
from .screen_docking import (RuntimeAlignment)
from . import desktop_rpc
from .rpc import MIXINS, ROUTES
from .rpc.common import LAUNCH_SECONDS, LOG, PANEL, TRAY_NAMES
from .desktop_utilities import transfer_folder
from .pc_copy import RecordingCopier, ScreenshotCopier
from .playspaces import Playspaces
from .pc_keys import FrameTyping, PcKeys
from .recorder import Recorder
from .frame_updates import FrameUpdates

STRIP_CACHE = 4  # seconds; the Control Strip polls every 5 s while the panel is open
CHORD_GRACE_SECONDS = 2.5  # the Visor's chord is kept through the controller feed resubscribing
ROOT = Path(__file__).resolve().parents[1]
STEAM_CONFIG = Path.home() / '.local/share/Steam/config'


def owned_movie(item):
    """An owned Points Shop movie in the startup catalog's shape. Until it is downloaded it
    previews from Steam's CDN; choosing it downloads it through Steam first."""
    local = item['local']
    return {'id': 'owned:' + item['item_id'], 'item_id': item['item_id'], 'name': item['title'],
            'filename': '', 'source': 'Owned', 'downloaded': bool(local), 'selectable': True,
            'managed': False, 'bytes': 0, 'image': item['image'],
            'steam_url': local or item['preview'],
            'file_url': (STEAM_CONFIG / local.lstrip('/')).as_uri() if local else item['preview']}


def pc_mirror_view(mirror):
    """The PC's Mirror Audio status as the Audio card shows it: the switch, whether it plays, why not,
    and the Mirror Device with the outputs to choose from."""
    text = lambda key, most=200: mirror[key][:most] if isinstance(mirror.get(key), str) else None
    view = {'on': mirror.get('on') is True, 'active': mirror.get('active') is True,
            'speakers': text('speakers'), 'reason': text('reason') or ''}
    if isinstance(mirror.get('devices'), list):
        view['device'] = text('device', 255) or ''
        view['devices'] = [{'name': d['name'][:255], 'label': d['label'][:200]} for d in mirror['devices'][:32]
                           if isinstance(d, dict) and isinstance(d.get('name'), str) and isinstance(d.get('label'), str)]
    return view


TARGETS = {
    'main': 'valve.steam.gamepadui.main',
    'bar': 'valve.steam.gamepadui.bar'
}
PROBES = {'main': "(window.FrameWorkUI && document.getElementById('framework-main')) ? 'object' : 'undefined'", 'bar': 'typeof window.FrameWorkBar'}
CLEAN = {
    'main': 'window.FrameWorkUI&&window.FrameWorkUI.dispose&&window.FrameWorkUI.dispose()',
    'bar': 'window.FrameWorkBar&&window.FrameWorkBar.dispose&&window.FrameWorkBar.dispose()'
}


class FrameWork(MonitorDockMixin, *MIXINS):
    def __init__(self, store=None):
        self.store = store or Store()
        # The saved consolidation choice is the user's and survives restarts and updates.
        # Icons are only actually hidden while the FrameWork menu is reachable (hiding_allowed).
        self.sessions = {}
        self.lock = asyncio.Lock()
        self.candidates = []
        # Successful native clicks make an item eligible for optional hiding.
        # The user can restore originals immediately through consolidation settings.
        self.activation_attempts = set()
        self.verified_keys = set()
        self._library_sessions = {}
        self.started = time.monotonic()
        self._diagnostic_cpu = None
        self._stream_last = None
        self._hosts = None  # (monotonic time, PCs that can stream VR to this Frame)
        self._notes = None  # (monotonic time, Steam's notifications)
        self._conflicts = None
        self._conflicts_at = 0
        self._conflict_lock = asyncio.Lock()
        self.active_window_keys = []
        self.panel_covered = False  # hidden while one of the streaming PC's tabs is selected
        self.stop = asyncio.Event()
        self.registry = ModuleRegistry(ROOT / 'modules')
        self.source = {ctx: self.registry.context('dock_folders', ctx) for ctx in TARGETS}
        self.overlay = OverlayWorker(self)
        self.monitor_alignment = RuntimeAlignment()
        self.monitor_header_request = None
        self.monitor_dock_status = {'ready': False, 'reason': ''}
        self.controls = InputWorker(self)  # the aux button, knocks and headset taps (Controls)
        self.programs = Programs()
        self.steam_audio = SteamAudio(lambda expression: self.programs._evaluate(expression))
        self.room_view_ui = RoomView()
        self.devices = Devices(self.programs._evaluate, sources=[
            ('frame', self.frame_tracked),
            ('pc', self.pc_tracked)])
        self.frame_vr = vrsettings.Catalog(vrsettings.FRAME_SETTINGS)
        self.frame_vr_held = vrsettings.Held(self.frame_vr, self.store.path.parent / 'frame_vr_held.json')
        self.appearance = vrsettings.Catalog(vrsettings.APPEARANCE_SETTINGS)
        self.health = Health(self.store.path.parent / 'connection_log.json')
        # Optional incident capture (Diagnostics): fed by Connection Health's own readings.
        self.pc_status_last = None
        self.pc_mirror_set_at = float('-inf')  # a PC status read that began earlier holds an older Mirror Audio
        self.incidents = IncidentRecorder(self.store.path.parent / 'incidents', pc_status=lambda: self.pc_status_last)
        self.incidents.set_enabled(self.incident_capture_on())
        self.health.listener = lambda kind, *args: (self.incidents.sample(*args) if kind == 'sample'
                                                    else self.incidents.event(*args))
        self.icons = Icons(directory=self.store.path.parent / "icons")
        self.pc = Companion(self.store.path.parent / 'pc_companion.json')
        self.updates = FrameUpdates()  # Settings → Updates: FrameWork updating itself
        self.screenshots = ScreenshotCopier(self.pc, self.store.path.parent / 'screenshots_sent.json',
                                            self.screenshot_copy_settings)
        # Capture's recording, and its copy to the PC (Copy to PC).
        self.recorder = Recorder(self)
        self.playspaces = Playspaces(self)  # named SteamVR playspaces and Travel Mode
        # Keyboard to Frame: the paired PC's keyboard typing here while streaming from it.
        self.pc_keys = PcKeys(lambda *args: self.pc.call(*args),
                              lambda: self.health.streaming is True and self.pc.paired(), text_field=self.pc_text_field)
        self.recordings = RecordingCopier(self.pc, self.store.path.parent / 'recordings_sent.json',
                                          self.recording_copy_settings)
        self.pc_stuck = False  # last PC Desktop capture verdict, for the Tweaks badge
        # The PC's streaming settings as last read, shown (read-only) while the PC is unreachable.
        self.pc_vr_path = self.store.path.parent / 'pc_vr_saved.json'
        self.pc_vr_saved = self.load_pc_vr_saved()
        self.frame_vr_path = self.store.path.parent / 'frame_vr_saved.json'
        self.frame_vr_saved = self.load_frame_vr_saved()
        self._strip = None     # (monotonic time, Control Strip readings)
        # Counts changes to the bar's readings made away from it (a controller or Bracer button), so the
        # panel rereads the bar at once instead of on its next poll.
        self.strip_serial = 0
        self.tray = {}         # SteamVR tray buttons the Control Strip carries, as the bar reports them
        self.clock_hour24 = None  # Steam's clock: 24-hour (True), 12-hour (False) or not seen yet
        # Counts state pushes, so the PC companion can tell its embedded page is out of date.
        self.state_serial = 0
        self.radios = Radios(self.programs._evaluate)
        self.system_theme = SystemTheme()
        self.keyboard_theme = KeyboardTheme()
        # FrameWork's own keyboard types on the PC (while streaming from it) or on the Frame (frame_typing).
        self.frame_typing = FrameTyping()
        self.framework_keyboard = FrameworkKeyboard(on_corner=self.overlay.send, pc_streaming=self.pc_keys.streaming,
                                                    on_target=self.frame_typing.target)
        self.keyboard_handle = KeyboardHandle()
        self.keyboard_handle.base_width = ((self.overlay.load_placement() or {}).get('keyboard') or {}).get('steamWidth')
        self.update_system_theme()
        self.visor_chord = ChordDetector()
        self.visor_wake = asyncio.Event()
        self.update_visor()
        # Running gamescope window key -> program key, e.g. a "New Tab - Chromium" window
        # belongs to the Chromium entry of Steam's launch menu whatever its window number.
        self.aliases = {}
        # Windows that appeared right after FrameWork launched a program, attributed to it even
        # when the title does not name the program; and programs launched but not yet shown.
        self.attributed = {}
        # Gamescope window -> program found from its process tree; misses retry later.
        self.window_owners = {}
        self.owner_misses = {}
        self.launching = {}

    def hiding_allowed(self):
        """Originals may be hidden only while a FrameWork menu can reach the grouped apps."""
        return 'bar' in self.sessions and ('main' in self.sessions or self.overlay.open)

    def running(self):
        """Open windows per panel key: a program counts its windows, an overlay counts itself."""
        counts = {}
        for item in self.candidates:
            key = self.aliases.get(item['key'], item['key'])
            counts[key] = counts.get(key, 0) + 1
        return counts

    def windows_for(self, key):
        if key.startswith(PROGRAM):
            return [item['key'] for item in self.candidates if self.aliases.get(item['key']) == key]
        return [key] if key.startswith('overlay:') and any(c['key'] == key for c in self.candidates) else []

    def state(self):
        placement = self.overlay.load_placement() or {}
        return {'version': VERSION, 'config': self.store.snapshot(),
                'panel_attachment': {'attached': bool(placement.get('attached')),
                                     'available': self.overlay.native_available()},
                'panel_state': self.overlay.panel_summary(placement),
                'themes': theme_catalog(self.store.state['modules'].get('customization', {})),
                'keyboard_layouts': layout_catalog(),
                'strip_serial': self.strip_serial,
                'capture': self.capture_status(),
                'active_window_keys': self.active_window_keys,
                'candidates': self.candidates, 'programs': self.programs.public(),
                'aliases': dict(self.aliases), 'running': self.running(),
                'custom_icons': self.custom_icons(),
                # `paired`: a PC App is paired with this Frame (Monitors needs it, so it is greyed out without).
                'pc_desktop': {'stuck': self.pc_stuck and self.tweaks_enabled(), 'paired': self.pc.paired()},
                'modules': self.registry.list(self.store.state['modules']),
                'activation_attempts': sorted(self.activation_attempts),
                'verified_keys': sorted(self.verified_keys),
                # The Visor's settings with defaults filled in, the buttons a chord may use,
                # whether interaction is on now, its eye tracking's state (for Look modules), and whether it
                # is unlocked (modules movable by hand in the headset), and the Command Bar's size there.
                'visor': {**visor_settings(self.store.state['modules'].get('visor')),
                          'buttons': {hand: list(names) for hand, names in VISOR_BUTTONS.items()},
                          'armed': getattr(self.overlay, 'visor_armed', False) is True,
                          'gaze': getattr(self.overlay, 'visor_gaze', 'off'),
                          'unlocked': getattr(self.overlay, 'visor_unlocked', False) is True,
                          'bar_size': getattr(self.overlay, 'visor_bar_size', None),
                          'calibration': getattr(self.overlay, 'visor_calibration', None)},
                'recovered': self.store.recovered}

    def update_visor(self):
        """The Visor's chord and its controller feed follow its settings. (The native overlay reads
        the settings themselves from the config in every state it is sent.)"""
        visor = visor_settings(self.store.state['modules'].get('visor'))
        self.visor_chord.configure(visor['chord']['buttons'], visor['chord']['hold_ms'])
        self.visor_on = visor['enabled']
        grip = getattr(self, 'monitor_grip', None)
        if grip is not None:
            grip.want('visor', self.visor_on)
        self.visor_wake.set()

    async def watch_room_restore(self):
        """Puts a staged room restore (room_backup.py) in place once SteamVR has stopped: SteamVR holds
        the room files while it runs and writes them again itself."""
        while not self.stop.is_set():
            waiting = await asyncio.to_thread(room_backup.pending) is not None
            if waiting:
                try:
                    applied = await asyncio.to_thread(room_backup.apply_pending)
                except (OSError, ValueError, KeyError, TypeError) as exc:
                    LOG.warning('Could not put the rooms back yet: %s', exc)
                    await self.pause(30)
                    continue
                if applied is not None:
                    LOG.info('Rooms restored from a backup: %s', ', '.join(applied.get('rooms', [])))
                    waiting = False
                    await self.publish()
            await self.pause(0.5 if waiting else 10)

    async def sync_seated_bounds(self, restore=False):
        """The room's boundary hidden while a Seated playspace is in use (playspaces.sync_bounds);
        `restore` puts the wearer's back (FrameWork stopping)."""
        if not self.playspaces.bounds_relevant():
            return
        if not restore and not getattr(self.overlay, 'playspaces', False):
            return
        try:
            await self.playspaces.sync_bounds(restore=restore)
        except (ValueError, OSError, ConnectionError, RuntimeError, TimeoutError) as exc:
            LOG.debug('Seated boundary not synced yet: %s', exc)

    async def watch_seated_bounds(self):
        """Walking into another room, the headset sleeping or waking, or the Frame recognising a room
        changes which playspace is in use, without any action here."""
        while not self.stop.is_set():
            await self.sync_seated_bounds()
            await self.pause(1.5, 30)  # resting: nothing changes until it is put on again

    async def watch_visor_cards(self):
        """The Visor's System, Network and Notifications cards: what the headset cannot read itself
        (its own Diagnostics and Controllers cards it reads from SteamVR), sent as `visor_info` while
        the Visor and the card are on and the headset is not resting: the System card every 2 s, the
        others every 5 s."""
        every = {'system': 2, 'network': 5, 'notifications': 5}
        due = dict.fromkeys(every, 0.0)
        cpu = None
        while not self.stop.is_set():
            visor = visor_settings(self.store.state['modules'].get('visor'))
            wanted = [card for card in every if visor['enabled'] and visor['items'][card]['on']]
            if not wanted or self.resting():
                cpu = None
                due = dict.fromkeys(every, 0.0)
                await self.pause(2, 30)
                continue
            now, info = time.monotonic(), {}
            try:
                if 'system' in wanted and now >= due['system']:
                    info['system'], cpu = await asyncio.to_thread(visor_system, cpu)
                if 'network' in wanted and now >= due['network']:
                    info['network'] = await asyncio.to_thread(self.visor_network)
                if 'notifications' in wanted and now >= due['notifications']:
                    info['notifications'] = await self.visor_notifications()
            except (OSError, RuntimeError, ValueError) as exc:
                LOG.debug('Visor card readings unavailable: %s', exc)
            for card in info:
                due[card] = now + every[card]
            if info:
                await self.overlay.send({'type': 'visor_info', **info})
            await self.pause(1)

    def visor_network(self):
        """The Visor's Network card: the Wi-Fi link (no names or addresses) and the PC stream."""
        interface, _gateway = wifi_route(Path('/proc'))
        link = wifi_link(interface, subprocess.run)
        return {'connected': link['connected'] is True, 'signal_dbm': link['signal_dbm'],
                'frequency_mhz': link['frequency_mhz'], 'rx_mbps': link['rx_mbps'], 'tx_mbps': link['tx_mbps'],
                'streaming': self.health.streaming is True,
                'links': sum(1 for item in self.health.links.values() if item['connected']) if self.health.streaming else 0}

    async def visor_notifications(self):
        """The Visor's Notifications card: Steam's latest notification (shared with the Control
        Strip's reading, at most every few seconds) and how many are unread."""
        if not self._notes or time.monotonic() - self._notes[0] > 4:
            try:
                self._notes = (time.monotonic(), await asyncio.wait_for(notifications.read(), 3))
            except (OSError, ConnectionError, RuntimeError, TimeoutError, ValueError):
                self._notes = (time.monotonic(), notifications.parse(None))
        notes = self._notes[1]
        latest = notes['items'][0] if notes['items'] else None
        return {'unread': notes['unread'],
                'latest': {key: latest[key] for key in ('id', 'kind', 'title', 'detail', 'timestamp')} if latest else None}

    async def watch_visor(self):
        """Watches the controllers for the Visor's chord, and tells the native overlay when it
        completes (interaction on or off) and how far through its hold the wearer is. Its cards'
        readings (the headset's battery, the clock's format) go every 30 seconds."""
        sent_progress = 0.0
        status_at = float('-inf')
        # SteamVR sends a controller's state when it changes, so a held button is held until an
        # update says otherwise; and the feed resubscribes now and then (monitor_input.py), which
        # must not cut a hold short: what was held is kept until both hands report again.
        kept, kept_at = set(), float('-inf')
        while not self.stop.is_set():
            grip = getattr(self, 'monitor_grip', None)
            if not self.visor_on or grip is None or self.resting():
                # Off, or the headset resting: no controllers to read.
                if grip is not None:
                    grip.want('visor', False)
                self.visor_wake.clear()
                if self.resting():
                    await self.pause(2, 30)
                    continue
                try:
                    await asyncio.wait_for(self.visor_wake.wait(), 2)
                except TimeoutError:
                    pass
                continue
            grip.want('visor', True)
            grip.changed.clear()
            if time.monotonic() - status_at >= 30:
                status_at = time.monotonic()
                try:
                    strip = await self.strip_status()
                    battery = strip.get('battery') or {}
                    await self.overlay.send({'type': 'visor_status', 'battery': battery.get('percent'),
                                             'charging': battery.get('charging') is True,
                                             'hour24': (strip.get('clock') or {}).get('hour24')})
                except (OSError, RuntimeError, ValueError) as exc:
                    LOG.debug('Visor status unavailable: %s', exc)
            now = time.monotonic()
            hands = {button.split('.', 1)[0] for button in self.visor_chord.buttons}
            if grip.connected and all(hand in grip.hands for hand in hands):
                kept, kept_at = pressed_buttons(grip.hands), now
                pressed = kept
            else:
                pressed = kept if now - kept_at <= CHORD_GRACE_SECONDS else set()
            fired = self.visor_chord.update(set() if grip.chord_listener else pressed, now)
            if fired:
                LOG.info('Visor chord completed')
                await self.overlay.send({'type': 'visor_chord'})
            progress = round(self.visor_chord.progress, 2)
            if progress != sent_progress:
                sent_progress = progress
                await self.overlay.send({'type': 'visor_progress', 'value': progress})
            # 30 times a second while buttons are held (the ring fills); otherwise when the
            # controllers say something changed (at most 30 times a second), or each second.
            if not pressed and not progress:
                try:
                    await asyncio.wait_for(grip.changed.wait(), 1)
                except TimeoutError:
                    pass
            await asyncio.sleep(1 / 30)

    def update_system_theme(self):
        """Steam's and SteamVR's UI follow the applied theme only while Apply System-Wide is on."""
        conf = self.store.state['modules'].get('customization', {})
        wanted = conf.get('system_wide') is True and self.module_enabled('customization')
        self.system_theme.want(theme_config(theme_colors(conf)) if wanted else None)
        # The keyboard theme has its own switch, and follows the theme's colours too.
        self.keyboard_theme.want(keyboard_config(conf, theme_colors(conf), self.module_enabled('customization')))
        # FrameWork's own keyboard in place of Steam's (its own switch, Systems → Keyboard: no module
        # needed), in the keyboard theme's look.
        self.framework_keyboard.configure(conf, theme_colors(conf), True)
        self.keyboard_handle.configure(bool(self.framework_keyboard.wanted), self.keyboard_handle.base_width)

    def theme_tint(self):
        """The passthrough hue the applied theme sets while Match Tint to Theme is on, else None."""
        conf = self.store.state['modules'].get('customization', {})
        if conf.get('passthrough_theme') is not True or not self.module_enabled('customization'):
            return None
        return passthrough_hue(theme_colors(conf))

    async def sync_theme_tint(self, values=None, strict=False):
        """Writes the theme's passthrough tint to SteamVR when it differs (and turns SteamVR's
        content-aware tint off, which would replace it). Returns the values SteamVR now has."""
        hue = self.theme_tint()
        if hue is None:
            return values
        try:
            if values is None:
                values = await asyncio.to_thread(self.appearance.read)
            if values.get('passthrough_auto_tint') is not False:
                await asyncio.to_thread(self.appearance.write, 'passthrough_auto_tint', False)
            if abs(float(values.get('passthrough_hue', -1)) - hue) > 0.0015:
                await asyncio.to_thread(self.appearance.write, 'passthrough_hue', hue)
            return {**values, 'passthrough_auto_tint': False, 'passthrough_hue': hue}
        except RuntimeError as exc:
            if strict:
                raise ValueError(str(exc)) from exc
            LOG.info('Theme passthrough tint not applied yet: %s', exc)
            return values

    async def customization_status(self):
        folder = self.store.state['modules']['customization'].get('movie_folder', DEFAULT_MOVIE_FOLDER)
        movies = movie_catalog(folder=folder)
        try:
            importable, folder_error = importable_movies(folder=folder), ''
        except (OSError, ValueError):
            importable, folder_error = [], 'This video folder is unavailable. Choose another folder.'
        try:
            async with SteamMovieSettings() as settings:
                selected = await settings.read()
                try:
                    owned, owned_error = [owned_movie(item) for item in await settings.owned()], ''
                except (ConnectionError, TimeoutError, RuntimeError, ValueError) as exc:
                    LOG.warning('Owned startup movies unavailable: %s', exc)
                    owned, owned_error = [], 'Your Steam startup movies could not be listed right now'
            return {'movies': movies + owned, 'importable': importable, 'movie_folder': folder,
                    'folder_error': folder_error, 'selection': selected,
                    'selection_available': True, 'owned_error': owned_error,
                    'system_theme': self.system_theme.status(),
                    'keyboard_theme': self.keyboard_theme.status(),
                    'framework_keyboard': self.framework_keyboard.status()}
        except (OSError, ConnectionError, TimeoutError, RuntimeError, ValueError) as exc:
            LOG.warning('Startup movie selection unavailable: %s', exc)
            return {'movies': movies, 'importable': importable, 'movie_folder': folder,
                    'folder_error': folder_error, 'selection_available': False,
                    'selection_error': 'Steam startup settings are unavailable right now',
                    'system_theme': self.system_theme.status(),
                    'keyboard_theme': self.keyboard_theme.status(),
                    'framework_keyboard': self.framework_keyboard.status()}

    @staticmethod
    async def cooling_status():
        """Read the stock controller and sensors; never write fan settings."""
        data = fan_sample()
        process = None
        try:
            process = await asyncio.create_subprocess_exec(
                'systemctl', 'show', 'deckard-fan-control.service',
                '-p', 'ActiveState', '-p', 'FragmentPath', '-p', 'DropInPaths', '-p', 'ExecStart',
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
            output, _ = await asyncio.wait_for(process.communicate(), 3)
            properties = dict(line.split('=', 1) for line in
                              output.decode('utf-8', 'replace').splitlines() if '=' in line)
        except (OSError, TimeoutError):
            properties = {}
            if process and process.returncode is None:
                process.kill()
                await process.wait()
        service = properties.get('ActiveState', 'unknown')
        overrides = properties.get('DropInPaths', '')
        override = bool(overrides) or Path(
            '/etc/systemd/system/deckard-fan-control.service.d/frame-fan.conf').exists()
        stock_unit = properties.get('FragmentPath') == \
            '/usr/lib/systemd/system/deckard-fan-control.service'
        stock_exec = '/usr/share/deckard-fan-control/fancontrol.py' in properties.get('ExecStart', '')
        available = [(name, temp) for name, temp in data['temperatures_c'].items()
                     if temp is not None]
        hottest = max(available, key=lambda entry: entry[1]) if available else None
        controller = controller_state()
        if not controller or time.time() - controller.get('updated_at', 0) > 5 or service != 'active':
            controller = None
        framework_controller = 'framework-cooling.conf' in overrides and controller is not None
        return {
            'stock_service': service,
            'stock_control': service == 'active' and not override and stock_unit and stock_exec,
            'framework_controller': framework_controller,
            'controller_mode': controller.get('mode') if framework_controller else None,
            'controller_detail': controller.get('detail') if framework_controller else '',
            # False: it runs an older release's code until FrameWork is installed with the Frame password.
            'controller_current': await asyncio.to_thread(controller_current) if framework_controller else None,
            # The standalone performance profile the root controller has applied (None: not installed).
            'performance': controller.get('performance') if framework_controller else None,
            'override_present': override,
            'rpm_estimate': data['rpm_estimate'],
            'pwm': data['pwm_raw'],
            'pwm_max': MAX_PWM,
            # The built-in profiles' curves, for Cooling's graph.
            'profile_curves': PROFILES,
            'fan_alarm': data['fan_alarm'],
            'hottest': {'sensor': hottest[0], 'celsius': hottest[1]} if hottest else None,
            'temperatures_c': data['temperatures_c'],
        }

    async def conflicts_status(self, fresh=False):
        async with self._conflict_lock:
            if fresh or self._conflicts is None or time.monotonic() - self._conflicts_at > 20:
                self._conflicts = await asyncio.to_thread(scan_conflicts)
                self._conflicts_at = time.monotonic()
            return self._conflicts

    async def send_js(self, which, expression, require_truthy=False):
        session = self.sessions.get(which)
        if session:
            try:
                value = await session.evaluate(expression)
                return bool(value) if require_truthy else True
            except (OSError, ConnectionError, RuntimeError, TimeoutError, ValueError) as err:
                LOG.warning('%s evaluate failed: %s', which, err)
        return False

    async def publish(self):
        self.state_serial += 1
        snap = self.state()
        await self.send_js('main', 'window.FrameWorkUI&&FrameWorkUI.receiveState(' +
                           json.dumps(snap, ensure_ascii=False) + ')')
        await self.send_js('bar', self.bar_state_js())
        await self.overlay.send_state(snap)

    def bar_state_js(self):
        dock = dict(self.store.state['modules']['dock_folders'])
        dock['hide_grouped_icons'] = bool(dock['hide_grouped_icons'] and self.hiding_allowed())
        return ('window.FrameWorkBar&&FrameWorkBar.setState(' +
                json.dumps(dock, ensure_ascii=False) + ',' +
                json.dumps(sorted(self.verified_keys)) + ',' + json.dumps(self.aliases) + ',' +
                json.dumps(self.alias_icons()) + ',' +
                json.dumps([{'key': p['key'], 'label': p['label']} for p in self.programs.items],
                           ensure_ascii=False) + ',' + json.dumps({'hide_tray': self.hide_tray(), 'items': self.strip_items(),
                           'theme': theme_colors(self.store.state['modules'].get('customization', {}))
                           if self.module_enabled('customization') else {}}) + ')')

    def hide_tray(self):
        """Hide the tray buttons the Control Strip carries: only while the strip is on."""
        strip = self.store.state['modules'].get('control_strip', {})
        return strip.get('enabled', True) and strip.get('hide_tray', True)

    def strip_items(self):
        """Which Command Bar items are switched on (all, unless switched off in Settings)."""
        chosen = self.store.state['modules'].get('control_strip', {}).get('items', {})
        return {name: chosen.get(name, True) for name in STRIP_ITEMS}

    def alias_icons(self):
        """Icons for programs with a running window, to fill Steam's blank placeholder."""
        # Any assigned or running program: the bar may meet a new window before the service.
        wanted = set(self.aliases.values()) | self.assigned_keys()
        return {p['key']: p['icon'] for p in self.programs.items if p['key'] in wanted and p['icon']}

    def content_root(self):
        """FrameWork's root folder on the Frame (~/ form): Transfer, Logs, Screenshots... are in it."""
        logs = self.store.state['modules'].get('customization', {}).get('logs_folder', '~/Documents/FrameWork/Logs')
        return logs[:-len('/Logs')] if isinstance(logs, str) and logs.endswith('/Logs') else '~/Documents/FrameWork'

    def screenshot_folder(self):
        """Where screenshots are saved (~/ form): the chosen folder, or Screenshots in the root."""
        folder = controls_settings.merged(self.store.state['modules'].get('controls'))['screenshots']['folder']
        return folder or self.content_root() + '/Screenshots'

    def recording_copy_settings(self):
        """(folder, Copy to PC on, the recording being made) for framework/pc_copy.py."""
        status = self.recorder.status()
        on = self.module_enabled('capture') and self.recorder.settings()['to_pc']
        return os.path.expanduser(self.recorder.folder()), on, status['file']

    def capture_status(self):
        """Capture's page: the recording, its copy to the PC, and where screenshots and recordings go."""
        return {**self.recorder.status(), 'copy': self.recordings.status(), 'screenshot_folder': self.screenshot_folder()}

    def recording_changed(self):
        """A recording started or stopped: the record buttons light or go out."""
        asyncio.get_running_loop().create_task(self.publish())

    def recording_saved(self, path):
        self.recordings.nudge()

    def screenshot_copy_settings(self):
        """(folder, Copy to PC on, '') for framework/pc_copy.py."""
        conf = controls_settings.merged(self.store.state['modules'].get('controls'))
        return os.path.expanduser(self.screenshot_folder()), conf['enabled'] and conf['screenshots']['to_pc'], ''

    def resting(self):
        """The headset is resting (taken off: SteamVR's standby). Nobody sees FrameWork then."""
        return getattr(self.overlay, 'resting', False) is True

    async def pause(self, seconds, resting_seconds=None):
        """Waits `seconds`, or `resting_seconds` while the headset rests (cut short when it is
        put on again), or until the service stops."""
        rested = getattr(self.overlay, 'rested', None)
        if resting_seconds is None or rested is None or not self.resting():
            try:
                await asyncio.wait_for(self.stop.wait(), timeout=seconds)
            except TimeoutError:
                pass
            return
        waiters = [asyncio.ensure_future(self.stop.wait()), asyncio.ensure_future(rested.wait())]
        try:
            await asyncio.wait(waiters, timeout=resting_seconds, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for waiter in waiters:
                waiter.cancel()

    def module_enabled(self, module_id):
        return self.store.state['modules'].get(module_id, {}).get('enabled', True)

    def controls_conf(self):
        return controls_settings.merged(self.store.state['modules'].get('controls'))

    async def controls_status(self, extra=None):
        return {'settings': self.controls_conf(), 'status': self.controls.public(),
                'framework_keyboard': self.framework_keyboard.status(),
                'replaced': await asyncio.to_thread(controls_settings.replaced_apps), **(extra or {})}

    async def controls_rpc(self, action, arg):
        """Controls (the aux button, knocks and headset taps): settings, onboarding, calibration."""
        def store(conf):
            self.store.mutate(lambda c: c['modules'].__setitem__('controls', conf))
        if action == 'controls_status':
            return await self.controls_status()
        if action == 'controls_takeover':
            # Onboarding: take what Frame Aux Shortcuts and KnockThru are set to do, turn
            # Controls on, and stop those apps (nothing is deleted; Restore puts them back).
            if arg.get('confirm') is not True:
                raise ValueError('Taking over from the other apps needs confirmation')
            conf, found = await asyncio.to_thread(controls_settings.import_existing, self.controls_conf())
            conf['enabled'] = True
            done = await asyncio.to_thread(controls_settings.stop_replaced_apps)
            store(conf)
            LOG.info('Controls took over (imported: %s; %s)', ', '.join(found) or 'nothing', '; '.join(done) or 'no apps stopped')
            self.controls.retry_at = 0
            return await self.controls_status({'imported': found, 'done': done})
        if action == 'set_controls':
            conf = controls_settings.apply_changes(self.controls_conf(), arg.get('changes'))
            store(conf)
            await self.controls.send_config()
            return await self.controls_status()
        if action == 'controls_block_game':
            blocked, key = arg.get('blocked'), self.controls.scene['key']
            if not isinstance(blocked, bool) or not key:
                raise ValueError('No game is running')
            conf = self.controls_conf()
            games = [g for g in conf['knocks']['blocked_apps'] if g != key] + ([key] if blocked else [])
            store(controls_settings.apply_changes(conf, [[['knocks', 'blocked_apps'], games]]))
            return await self.controls_status()
        if action == 'controls_bracer_run':
            # A Bracer button set to a Controls action (rail key `run:<action>`), pressed in the
            # headset or from the PC's preview: runs it as the aux button would, Controls on or off.
            name = arg.get('action')
            known = {item['id'] for item in controls_settings.catalog(self.controls_conf())}
            if name not in known or name in controls_settings.HOLD_ONLY | controls_settings.AUX_ONLY | {'none'}:
                raise ValueError('That Bracer action no longer exists')
            try:
                detail = await self.controls.run(name)
            except (RuntimeError, OSError, TimeoutError) as exc:
                raise ValueError(str(exc)) from exc
            return {'result': detail or 'done'}
        if not self.controls_conf()['enabled']:
            raise ValueError('Controls is turned off')
        if action == 'controls_run':
            name = arg.get('action')
            known = {item['id'] for item in controls_settings.catalog(self.controls_conf())}
            if name not in known or name in controls_settings.HOLD_ONLY:
                raise ValueError('Choose an action to try')
            try:
                detail = await self.controls.run(name)
                self.controls.note(f'Tried: {controls_settings.ACTIONS.get(name, (name,))[0]}', True, detail or '')
            except (RuntimeError, OSError, TimeoutError) as exc:
                raise ValueError(str(exc)) from exc
            return await self.controls_status({'result': detail or 'done'})
        if action == 'controls_calibrate':
            await self.controls.calibrate(arg.get('kind'))
        elif action == 'controls_trial':
            await self.controls.check_calibration()
        elif action == 'controls_calibration_cancel':
            await self.controls.cancel_calibration()
        elif action == 'controls_calibration_undo':
            await self.controls.undo_calibration()
        elif action == 'controls_calibration_reset':
            kind = arg.get('kind')
            if kind not in controls_settings.KINDS:
                raise ValueError('Choose together, surface or headset')
            store(controls_settings.apply_changes(self.controls_conf(), [[['knocks', 'calibration', kind], None]]))
            await self.controls.send_config()
        elif action == 'controls_record':
            logs = self.store.state['modules'].get('customization', {}).get('logs_folder', '~/Documents/FrameWork/Logs')
            await self.controls.record(transfer_folder(logs, create=True))
        else:
            raise ValueError('Invalid Controls request')
        return await self.controls_status()

    async def strip_status(self, fresh=False):
        """The Control Strip's few live readings, cheap enough to poll while the panel is open:
        only what the enabled modules would show anyway."""
        if not fresh and self._strip and time.monotonic() - self._strip[0] < STRIP_CACHE:
            return self._strip[1]
        battery = await asyncio.to_thread(frame_battery, Path('/sys'))
        out = {'battery': {key: battery[key] for key in ('percent', 'state', 'charging', 'plugged')}}
        if self.module_enabled('devices'):
            try:
                bt = await self.devices.state(tracked=False)
            except (OSError, ConnectionError, RuntimeError, TimeoutError, ValueError):
                bt = {'available': False}
            out['bluetooth'] = {'available': bt.get('available') is True, 'enabled': bt.get('enabled') is True,
                                'connected': sum(1 for d in bt.get('paired', []) if d['connected'])}
        try:
            out['radios'] = await self.radios.state()
        except (OSError, ConnectionError, RuntimeError, TimeoutError):
            out['radios'] = {}
        out['tray'] = {name: dict(self.tray[name]) for name in TRAY_NAMES if name in self.tray}
        out['clock'] = {'hour24': self.clock_hour24, 'zone': frame_time_zone()}
        # Connected stream links, so the strip can tell single-link from Multi-Link streaming.
        out['stream_links'] = sum(1 for link in self.health.links.values() if link['connected']) \
            if self.health.streaming else 0
        # The streaming card: each link's latest reading (sampled in the background) and the host.
        recent = self._stream_last if self._stream_last and \
            time.time() - self._stream_last['observed_at'] <= 30 and self.health.streaming else None
        label = out['tray'].get('streaming', {}).get('label', '')
        out['stream'] = {'links': [dict(link) for link in recent['links']] if recent else [],
                         'host': label[len('Streaming from '):] if label.startswith('Streaming from ') else '',
                         'active': self.health.streaming is True, 'hosts': []}

        def wifi_signal():
            interface, _gateway = wifi_route(Path('/proc'))
            link = wifi_link(interface, subprocess.run)
            return link['signal_dbm'] if link['connected'] else None
        items = self.strip_items()
        if items['streaming'] and not out['stream']['active']:
            # Paired PCs to start streaming from, read from Steam at most every few seconds.
            if not self._hosts or time.monotonic() - self._hosts[0] > 5:
                try:
                    self._hosts = (time.monotonic(), await asyncio.wait_for(read_hosts(), 2.5))
                except (OSError, ConnectionError, RuntimeError, TimeoutError, ValueError):
                    self._hosts = (time.monotonic(), [])
            out['stream']['hosts'] = [dict(host) for host in self._hosts[1]]
        if items['wifi'] and out['radios'].get('wifi'):
            out['wifi_signal'] = await asyncio.to_thread(wifi_signal)
        if items['audio']:
            current_audio = await self.steam_audio.status()
            if current_audio is not None:
                out['audio'] = {**current_audio['main'], 'backend': 'steam_vr'}
                out['microphone'] = current_audio['microphone']
                if current_audio['mirror']['available']:
                    out['audio_mirror'] = current_audio['mirror']
            else:
                out['audio'] = await asyncio.to_thread(audio.status)
                out['microphone'] = await asyncio.to_thread(audio.status, target=audio.SOURCE)
            # Mirror Audio: the PC's speakers too, while streaming from it (the paired PC's last status).
            pc_mirror = (self.pc_status_last or {}).get('audio_mirror') if self.pc.paired() else None
            if isinstance(pc_mirror, dict):
                out['pc_audio_mirror'] = pc_mirror_view(pc_mirror)
        if items['notifications']:
            # Steam's notifications, read from Steam at most every few seconds.
            if not self._notes or time.monotonic() - self._notes[0] > 4:
                try:
                    self._notes = (time.monotonic(), await asyncio.wait_for(notifications.read(), 3))
                except (OSError, ConnectionError, RuntimeError, TimeoutError, ValueError):
                    self._notes = (time.monotonic(), notifications.parse(None))
            out['notifications'] = self._notes[1]
        out['items'] = items
        out['pc_stuck'] = self.pc_stuck
        self._strip = (time.monotonic(), out)
        return out

    def devices_enabled(self):
        return self.store.state['modules'].get('devices', {}).get('enabled', True)

    # The streaming settings last read from the PC and the Frame, kept so Tweaks can show them
    # while the PC is away or SteamVR is not running: {'values', 'saved_at'}.
    @staticmethod
    def _kept_vr_values(values, names):
        return {k: v for k, v in values.items() if k in names and isinstance(v, (bool, int, float))}

    def _load_kept_vr(self, path, names):
        saved = storage.read_json(path, {}, dict)
        if not isinstance(saved.get('values'), dict) or not isinstance(saved.get('saved_at'), int):
            return None
        return {'values': self._kept_vr_values(saved['values'], names), 'saved_at': saved['saved_at']}

    def _keep_vr(self, path, kept, values, names):
        """The new record, or `kept` when nothing changed."""
        values = self._kept_vr_values(values, names)
        if not values or values == (kept or {}).get('values'):
            return kept
        kept = {'values': values, 'saved_at': int(time.time())}
        try:
            storage.write_json(path, kept)
        except OSError as exc:
            LOG.debug('Could not save %s: %s', path.name, exc)
        return kept

    def load_pc_vr_saved(self):
        return self._load_kept_vr(self.pc_vr_path, vrsettings.PC_SETTING_NAMES)

    def remember_pc_vr(self, values):
        self.pc_vr_saved = self._keep_vr(self.pc_vr_path, self.pc_vr_saved, values, vrsettings.PC_SETTING_NAMES)

    def load_frame_vr_saved(self):
        return self._load_kept_vr(self.frame_vr_path, vrsettings.FRAME_SETTINGS)

    def remember_frame_vr(self, values):
        self.frame_vr_saved = self._keep_vr(self.frame_vr_path, self.frame_vr_saved, values, vrsettings.FRAME_SETTINGS)

    async def streaming_active(self):
        """Whether a PC stream is running now, from Steam's own stream indicator."""
        links = await self.sample_stream_indicator()
        return {'active': any(link.get('connected') is True for link in links),
                'links': sum(1 for link in links if link.get('connected') is True)}

    async def frame_vr_settings(self):
        """The Frame's eye-tracking and foveation settings for the Tweaks page."""
        try:
            values = await asyncio.to_thread(self.frame_vr.read)
            self.remember_frame_vr(values)
            return {'values': {**values, **self.frame_vr_held.values}}
        except RuntimeError as exc:
            return {'values': None, 'reason': str(exc)}

    async def apply_held_vr(self):
        """SteamVR settings chosen in the PC app while SteamVR was not there to take them."""
        while not self.stop.is_set():
            if self.frame_vr_held.values:
                await asyncio.to_thread(self.frame_vr_held.apply)
            await self.pause(10, 60)

    def tweaks_enabled(self):
        # Tweaks' settings are in Settings → General and Controls now: always there. A saved
        # 'tweaks' switch is kept (older apps read it) but no longer turns anything off.
        return True

    def incident_capture_on(self):
        return self.store.state['modules'].get('diagnostics', {}).get('incident_capture', False) is True

    async def pc_status(self):
        """The PC companion's view of Steam's desktop capture, for Settings → General."""
        asked_at = time.monotonic()
        if not self.pc.paired():
            result = {'paired': False}
        else:
            try:
                result = {'paired': True, 'status': await asyncio.to_thread(self.pc.call, 'GET', '/status')}
            except (ConnectionError, ValueError, LookupError) as exc:
                result = {'paired': True, 'error': str(exc)[:200]}
        if 'status' in result and self.pc_mirror_set_at > asked_at and isinstance(self.pc_status_last, dict):
            # Mirror Audio was switched while this was asked: the PC's answer to the switch is newer.
            result['status'] = {**result['status'], 'audio_mirror': self.pc_status_last.get('audio_mirror')}
        if 'status' in result:
            self.pc_status_last = result['status']
            self.health.observe_pc(result['status'])
        stuck = result.get('status', {}).get('capture', {}).get('state') == 'stuck'
        if 'error' not in result and stuck != self.pc_stuck:
            self.pc_stuck = stuck
            await self.publish()
        return result

    async def set_pc_audio_mirror(self, on=None):
        """Mirror Audio: the streamed sound on the PC's speakers too. `on` None switches it."""
        if not self.pc.paired():
            raise ValueError('Pair your PC to mirror audio to it')
        if on is None:
            # Switched from the PC's own state, read now: the last poll may be seconds old.
            status = (await self.pc_status()).get('status')
            if status is None:
                raise ValueError('The PC is not reachable')
            on = not (status.get('audio_mirror') or {}).get('on', False)
        if type(on) is not bool:
            raise ValueError('Mirror Audio must be on or off')
        return await self._post_pc_audio_mirror({'enabled': on})

    async def set_pc_audio_mirror_device(self, device):
        """The PC's Mirror Device: one of its outputs by name, '' for Automatic."""
        if not self.pc.paired():
            raise ValueError('Pair your PC to mirror audio to it')
        if not isinstance(device, str) or len(device) > 255:
            raise ValueError('Invalid mirror device')
        return await self._post_pc_audio_mirror({'device': device})

    async def _post_pc_audio_mirror(self, body):
        try:
            result = await asyncio.to_thread(self.pc.call, 'POST', '/audio-mirror', body)
        except (ConnectionError, LookupError) as exc:
            raise ValueError('The PC is not reachable') from exc
        self.pc_mirror_set_at = time.monotonic()
        self.pc_status_last = {**(self.pc_status_last or {}), 'audio_mirror': result}
        return result

    async def strip_changed(self):
        """Something the bar shows was changed away from it: the panel rereads the bar now."""
        self._strip = None
        self.strip_serial += 1
        await self.publish()

    async def pc_keyboards_status(self):
        """The Keyboard page's Your PC group: Type on PC (the desktop keyboard open) and Keyboard to
        Frame (the PC's keyboard typing here), with the PC's own keyboard settings."""
        if not self.pc.paired():
            return {'paired': False}
        if self.pc_status_last is None:
            await self.pc_status()
        keyboard = (self.pc_status_last or {}).get('keyboard')
        keyboard = keyboard if isinstance(keyboard, dict) else {}
        return {'paired': True, 'type_on_pc': self.framework_keyboard.typing_on_pc,
                'streaming': self.pc_keys.streaming(), 'to_frame': keyboard.get('on') is True or self.pc_keys.on,
                'available': keyboard.get('available') is True and keyboard.get('enabled') is not False,
                'keep': keyboard.get('keep') is True, 'hotkey': str(keyboard.get('hotkey') or ''),
                # Why a text field focused on the PC cannot open the keyboard (the PC's text field watcher).
                'text_fields_reason': str((keyboard.get('text_fields') or {}).get('reason') or '')[:200]}

    async def pc_text_field(self):
        """A text field focused on the PC while its keyboard is here: the keyboard opens, typing there."""
        if self.framework_keyboard.typing_on_pc:
            return  # already open, typing on the PC
        if self.framework_keyboard.mode == 'desktop':
            self.framework_keyboard.want_target('pc')  # open, typing on the Frame: on the PC now
            LOG.info('PC text field focused: the keyboard types on the PC')
            return
        try:
            await self.rpc('main', {'action': 'desktop_keyboard', 'arg': {'on': True}})
            LOG.info('PC text field focused: the keyboard opened typing on the PC')
        except (ValueError, ConnectionError, LookupError) as exc:
            LOG.info('PC text field focused, keyboard not opened: %s', exc)

    async def keyboard_key(self, request):
        """A key from FrameWork's own keyboard (framework/desktop_keys.py decode): typed on the PC or
        on the Frame, or its Type on key, which switches between them."""
        if 'switch' in request:
            LOG.info('Keyboard types on the %s', 'PC' if self.framework_keyboard.switch_target() == 'pc' else 'Frame')
        elif self.framework_keyboard.target == 'frame':
            self.frame_typing.type(request)
        else:
            await self.rpc('main', {'action': 'desktop_key', 'arg': request})

    def keep_pc_keyboard(self, reply):
        """The PC's answer to a keyboard switch or setting: its keyboard status."""
        if isinstance(reply, dict) and 'on' in reply:
            self.pc_status_last = {**(self.pc_status_last or {}), 'keyboard': reply}

    async def set_pc_keyboard_passthrough(self, on=None):
        """Keyboard to Frame: the streaming PC's keyboard types here. `on` None switches it."""
        if not self.pc_keys.streaming():
            raise ValueError('Stream from your PC to use its keyboard here')
        if on is None:
            on = not self.pc_keys.on
        if type(on) is not bool:
            raise ValueError('Keyboard to Frame must be on or off')
        try:
            self.keep_pc_keyboard(await asyncio.to_thread(self.pc.call, 'POST', '/keyboard/switch', {'on': on}))
        except (ConnectionError, LookupError) as exc:
            raise ValueError('The PC is not reachable') from exc
        return on

    async def watch_pc(self):
        while not self.stop.is_set():
            if self.tweaks_enabled() and self.pc.paired():
                await self.pc_status()
            await self.pause(5, 30)

    def assigned_members(self):
        dock = self.store.state['modules']['dock_folders']
        return [*dock['root_members'], *(m for folder in dock['folders'] for m in folder['members'])]

    def custom_icons(self):
        """Saved icon ID -> data URL for every layout entry with a custom icon."""
        icons = {m['icon'] for m in self.assigned_members() if m.get('icon')}
        return {icon: url for icon in sorted(icons) if (url := self.icons.url(icon))}

    def assigned_keys(self):
        dock = self.store.state['modules']['dock_folders']
        return {m['key'] for m in dock['root_members']} | {
            m['key'] for folder in dock['folders'] for m in folder['members']}

    def update_aliases(self):
        aliases = {}
        present = {item['key'] for item in self.candidates}
        self.attributed = {w: p for w, p in self.attributed.items() if w in present}
        self.window_owners = {w: p for w, p in self.window_owners.items() if w in present}
        now = time.monotonic()
        self.launching = {p: v for p, v in self.launching.items() if now - v[0] < LAUNCH_SECONDS}
        for item in self.candidates:
            if item['key'].startswith('overlay:gamescope.'):
                program = (self.programs.match_window(item['label']) or self.window_owners.get(item['key'])
                           or self.attributed.get(item['key']))
                if not program and len(self.launching) == 1:
                    # A window that appeared after a single FrameWork launch is that program.
                    launched, (_, before) = next(iter(self.launching.items()))
                    if item['key'] not in before:
                        program = launched
                        self.attributed[item['key']] = program
                if program:
                    aliases[item['key']] = program
                    self.launching.pop(program, None)
        changed = aliases != self.aliases
        self.aliases = aliases
        return changed

    def migrate_windows(self):
        """Converts saved gamescope window tiles (whose IDs change per launch) to programs."""
        if not self.programs.items:
            return False
        assigned = self.assigned_keys()
        plan = {}
        for location in [self.store.state['modules']['dock_folders']['root_members'],
                         *(f['members'] for f in self.store.state['modules']['dock_folders']['folders'])]:
            for member in location:
                if not member['key'].startswith('overlay:gamescope.'):
                    continue
                target = self.aliases.get(member['key']) or self.programs.match_window(member['label'])
                if target and target not in assigned and target not in plan.values():
                    plan[member['key']] = target
        if not plan:
            return False

        def convert(conf):
            dock = conf['modules']['dock_folders']
            for group in [dock['root_members'], *(f['members'] for f in dock['folders'])]:
                for member in group:
                    if member['key'] in plan:
                        member['key'] = plan[member['key']]
        self.store.mutate(convert)
        LOG.info('Converted %d window tile(s) to launch-menu programs', len(plan))
        return True

    async def refresh_programs(self, force=False):
        if await self.programs.refresh(force):
            self.update_aliases()
            self.migrate_windows()
            await self.publish()
        await self.resolve_window_owners()

    async def resolve_window_owners(self, force=False):
        """Finds the program behind gamescope windows whose titles don't name it."""
        now = time.monotonic()
        pending = [item for item in self.candidates if item['key'].startswith('overlay:gamescope.')
                   and item['key'] not in self.window_owners
                   and (force or now - self.owner_misses.get(item['key'], -60) > 10)]
        if not pending or not self.programs.items:
            return False
        found = await asyncio.to_thread(window_owners.owners,
            [{'key': i['key'].removeprefix('overlay:'), 'label': i['label']} for i in pending], self.programs.items)
        for item in pending:
            owner = found.get(item['key'].removeprefix('overlay:'))
            if owner:
                self.window_owners[item['key']] = owner
                self.owner_misses.pop(item['key'], None)
            else:
                self.owner_misses[item['key']] = now
        if found and self.update_aliases():
            self.migrate_windows()
            await self.publish()
        return bool(found)

    async def watch_programs(self):
        while not self.stop.is_set():
            if 'bar' in self.sessions:
                await self.refresh_programs()
            try:
                await asyncio.wait_for(self.stop.wait(), timeout=15)
            except TimeoutError:
                pass

    async def rpc(self, which, req):
        if not isinstance(req, dict) or len(json.dumps(req)) > 65536:
            raise ValueError('Request too large or invalid')
        action = req.get('action')
        arg = req.get('arg') or {}
        if not isinstance(action, str) or not isinstance(arg, dict):
            raise ValueError('Invalid request')
        # Each action is a method marked @rpc_action in framework/rpc/, which says which page
        # may call it; those changing the Apps layout run under the lock and share the tail below.
        route = ROUTES.get(action)
        if route is None and action.startswith('controls_'):
            route = ROUTES['set_controls']
        if route and not route.locked and (route.which is None or which in route.which):
            return await route.method(self, action, arg, which)
        if which != 'main':
            raise PermissionError('Action requires main interface')
        async with self.lock:
            if route is None or not route.locked:
                raise ValueError('Unknown action')
            await route.method(self, action, arg, which)
        dock = self.store.state['modules']['dock_folders']
        assigned = {member['key'] for member in dock['root_members']}
        assigned.update(member['key'] for folder in dock['folders']
                        for member in folder['members'])
        self.activation_attempts.intersection_update(assigned)
        self.verified_keys.intersection_update(assigned)
        await self.publish()
        return self.state()

    def _folder(self, folder_id):
        if not isinstance(folder_id, str) or not ID.fullmatch(folder_id):
            raise ValueError('Invalid folder ID')
        match = next((f for f in self.store.state['modules']['dock_folders']['folders']
                      if f['id'] == folder_id), None)
        if match is None:
            raise ValueError('Folder not found')
        return match

    def _members(self, folder_id):
        if folder_id == PANEL:
            return self.store.state['modules']['dock_folders']['root_members']
        return self._folder(folder_id)['members']

    async def handle_binding(self, which, payload):
        try:
            req = json.loads(payload)
            if not isinstance(req, dict):
                return
            request_id = req.get('id')
            if not isinstance(request_id, int) or request_id < 1 or request_id > 2147483647:
                return
            result = await self.rpc(which, req)
            response = {'ok': True, 'value': result}
        except Exception as exc:
            LOG.warning('Denied/failed %s request: %s', which, exc)
            response = {'ok': False, 'error': str(exc)[:300]}
            if not isinstance(locals().get('request_id'), int):
                return
        receive = 'FrameWorkUI' if which == 'main' else 'FrameWorkBar'
        expr = 'window.' + receive + '&&window.' + receive + '.receive(' + str(request_id) + ',' + json.dumps(response) + ')'
        await self.send_js(which, expr)

    async def watch(self, which):
        overlay = TARGETS[which]
        last_error = None
        while not self.stop.is_set():
            try:
                listed = await pages()
                matches = overlay_pages(listed, overlay)
                if len(matches) > 1:
                    raise ValueError(f'Multiple exact Steam {which} overlay pages; refusing to attach')
                if matches:
                    session = Session(self, which, matches[0])
                    await session.run()
                    last_error = None
            except (OSError, TimeoutError, ValueError, ConnectionError, asyncio.IncompleteReadError) as exc:
                if str(exc) != last_error:
                    LOG.warning('%s attach: %s', which, exc)
                    last_error = str(exc)
            except Exception:
                LOG.exception('%s unexpected failure', which)
            try:
                await asyncio.wait_for(self.stop.wait(), timeout=5)
            except TimeoutError:
                pass

    async def sample_stream_indicator(self):
        try:
            links = await asyncio.wait_for(read_indicator(), 2.5)
        except (OSError, ConnectionError, RuntimeError, TimeoutError, ValueError) as exc:
            LOG.debug('Steam streaming indicator unavailable: %s', exc)
            return []
        self.health.observe_links(links)  # only readings that succeeded; [] means no PC stream
        if links:
            self._stream_last = {'links': links, 'observed_at': int(time.time())}
        if self.module_enabled('screens') and self.pc.paired():
            try:
                await asyncio.to_thread(self.pc.call, 'POST', '/screens/transport', {'links': links})
            except (OSError, ValueError, RuntimeError, ConnectionError):
                pass
        return links

    def frame_tracked(self):
        """SteamVR's devices on this Frame. The headset's own battery comes from its fuel gauge,
        as on Diagnostics: SteamVR reports 100% whenever charging has paused near full."""
        items = vrsettings.clean_tracked(vrsettings.tracked(), 'frame')
        battery = frame_battery(Path('/sys'))
        for item in items:
            if item['class'] == 'headset' and battery['percent'] is not None:
                item.update(battery=battery['percent'], charging=battery['charging'], power=battery['state'],
                            plugged=battery['plugged'])
        return items

    def pc_tracked(self):
        """SteamVR devices the PC sees (trackers plugged into it); none without a paired companion."""
        if not self.pc.paired():
            return []
        reply = self.pc.call('GET', '/vr-devices')
        return vrsettings.clean_tracked(reply.get('devices') if isinstance(reply, dict) else None, 'pc')

    async def watch_connection(self):
        """The Frame's Wi-Fi for Connection Health, every few seconds, saved now and then."""
        saved = time.monotonic()
        while not self.stop.is_set():
            if self.store.state['modules'].get('diagnostics', {}).get('enabled', True):
                def sample():
                    interface, _ = wifi_route(Path('/proc'))
                    return wifi_link(interface, subprocess.run) if interface else {'connected': False}
                try:
                    self.health.observe_wifi(await asyncio.to_thread(sample))
                except Exception as exc:  # a sampling fault must never end the watcher
                    LOG.debug('Wi-Fi sample unavailable: %s', exc)
            try:
                captured = await asyncio.to_thread(self.incidents.tick)
                if captured:
                    LOG.info('Incident captured: %s', captured.name)
            except OSError as exc:
                LOG.warning('Incident capture could not be written: %s', exc)
            if time.monotonic() - saved > 30:
                await asyncio.to_thread(self.health.save)
                saved = time.monotonic()
            await self.pause(5, 15)

    async def watch_stream_indicator(self):
        while not self.stop.is_set():
            if self.store.state['modules'].get('diagnostics', {}).get('enabled', True):
                await self.sample_stream_indicator()
            await self.pause(3, 15)

    async def refresh_active_frame(self):
        try:
            view = await asyncio.wait_for(read_active_frame(), 2.5)
        except (OSError, ConnectionError, RuntimeError, TimeoutError, ValueError) as exc:
            LOG.debug('Steam active frame unavailable: %s', exc)
            view = {'keys': [], 'pc_tab': False}
        session = view.get('stream_session')
        if session:
            deadline = self._library_sessions.setdefault(session, time.monotonic() + 12)
            if time.monotonic() < deadline and view.get('pc_tab') and view.get('visible') and view.get('headset_tab') is not None:
                selected = await self.send_js('bar', 'Boolean(window.FrameWorkBar&&FrameWorkBar.preferHeadsetLibrary(' +
                                            json.dumps(view['headset_tab']) + '))', True)
                if selected:
                    self._library_sessions[session] = 0
                    LOG.info('Selected the headset library for the new PC streaming session')
            if len(self._library_sessions) > 32:
                self._library_sessions = {session: self._library_sessions[session]}
        keys = view['keys']
        if keys != self.active_window_keys:
            self.active_window_keys = keys
            await self.overlay.send({'type': 'target', 'keys': keys})
        # The streaming PC's tabs (Desktop, Library, Settings): docking does not attach properly to
        # them, so the Panel and Command Bar step out of their way.
        covered = view['pc_tab'] and self.store.state['modules']['dock_folders'].get('hide_over_pc_tabs', True)
        if covered != self.panel_covered:
            self.panel_covered = covered
            LOG.info('Panel %s the PC tabs', 'hidden over' if covered else 'shown again after')
            await self.overlay.send({'type': 'covered', 'on': covered})

    async def watch_active_frame(self):
        while not self.stop.is_set():
            # Startup selection also runs when the Framework Panel is closed.
            if (self.overlay.open or self.pc.paired()) and not (self.resting() and not self.overlay.open):
                await self.refresh_active_frame()
            await self.pause(0.7 if self.overlay.open else 1.5, None if self.overlay.open else 30)

    async def run(self):
        if self.store.recovered:
            LOG.warning('Invalid config detected; using backup or defaults. Inspect before modifying settings.')
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGTERM, signal.SIGINT):
            try:
                loop.add_signal_handler(sig, self.stop.set)
            except NotImplementedError:
                pass
        tasks = [asyncio.create_task(self.watch(t)) for t in TARGETS]
        tasks.append(asyncio.create_task(self.watch_programs()))
        tasks.append(asyncio.create_task(self.watch_stream_indicator()))
        tasks.append(asyncio.create_task(self.watch_active_frame()))
        tasks.append(asyncio.create_task(self.watch_monitors()))
        tasks.append(asyncio.create_task(self.overlay.keep_warm(self.stop)))
        tasks.append(asyncio.create_task(self.controls.keep_running(self.stop)))
        tasks.append(asyncio.create_task(self.watch_pc()))
        tasks.append(asyncio.create_task(self.apply_held_vr()))
        tasks.append(asyncio.create_task(self.watch_connection()))
        tasks.append(asyncio.create_task(self.system_theme.watch(self.stop)))
        tasks.append(asyncio.create_task(self.keyboard_theme.watch(self.stop)))
        tasks.append(asyncio.create_task(self.framework_keyboard.watch(self.stop)))
        tasks.append(asyncio.create_task(self.keyboard_handle.watch(self.stop)))
        tasks.append(asyncio.create_task(self.watch_visor()))
        tasks.append(asyncio.create_task(self.watch_visor_cards()))
        tasks.append(asyncio.create_task(self.watch_room_restore()))
        tasks.append(asyncio.create_task(self.pc_keys.run(self.stop)))
        tasks.append(asyncio.create_task(self.watch_seated_bounds()))
        tasks.append(asyncio.create_task(self.screenshots.run(self.stop)))
        tasks.append(asyncio.create_task(self.recordings.run(self.stop)))
        tasks.append(asyncio.create_task(desktop_rpc.serve(self, self.stop)))
        try:
            await self.stop.wait()
        finally:
            await self.controls.stop_helper()
            await self.recorder.stop()  # finishes the file while the panel is still there
            self.pc_keys.end()  # no key left down
            await self.overlay.stop()
            for which in TARGETS:
                await self.send_js(which, CLEAN[which])
            await asyncio.sleep(.15)
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            await self.sync_seated_bounds(restore=True)  # and SteamVR with its boundary showing
            await self.system_theme.restore()  # leave Steam with its own colors
            await self.keyboard_theme.restore()  # and its own keyboard
            await self.framework_keyboard.restore()
            await self.keyboard_handle.restore()
            self.health.save()
            LOG.info('Stopped; browser watchdog also restores orphaned controls')


def frame_time_zone(localtime=Path('/etc/localtime')):
    """The Frame's IANA time zone (for the PC's copy of the Command Bar clock), or ''."""
    try:
        target = str(localtime.resolve())
    except (OSError, RuntimeError):
        return ''
    marker = '/zoneinfo/'
    zone = target.split(marker, 1)[1] if marker in target else ''
    return zone if re.fullmatch(r'[A-Za-z0-9_+\-]+(/[A-Za-z0-9_+\-]+){0,2}', zone) else ''


class Session:
    def __init__(self, app, which, target):
        self.app = app
        self.which = which
        self.target = target
        self.ws = None
        self.message_id = 0
        self.pending = {}
        self.binding_tasks = set()

    async def command(self, method, params=None):
        self.message_id += 1
        ident = self.message_id
        future = asyncio.get_running_loop().create_future()
        self.pending[ident] = future
        try:
            await self.ws.send({'id': ident, 'method': method, 'params': params or {}})
            reply = await asyncio.wait_for(future, 5)
            if reply.get('error'):
                raise RuntimeError(f"CDP {method}: {reply['error'].get('message', 'failed')}")
            result = reply.get('result') or {}
            if result.get('exceptionDetails'):
                details = result['exceptionDetails']
                raise RuntimeError(f"JavaScript evaluation failed: {details.get('text', 'exception')}")
            return result
        finally:
            self.pending.pop(ident, None)

    async def evaluate(self, expression):
        result = await self.command('Runtime.evaluate', {
            'expression': expression, 'returnByValue': True})
        return (result.get('result') or {}).get('value')

    async def read(self):
        try:
            while True:
                reply = await self.ws.recv()
                if reply is None:
                    raise ConnectionError('CDP connection closed')
                if not isinstance(reply, dict):
                    continue
                ident = reply.get('id')
                if ident in self.pending:
                    future = self.pending[ident]
                    if not future.done():
                        future.set_result(reply)
                elif reply.get('method') == 'Runtime.bindingCalled':
                    params = reply.get('params') or {}
                    if params.get('name') == 'frameworkCall':
                        task = asyncio.create_task(self.app.handle_binding(self.which, params.get('payload', '')))
                        self.binding_tasks.add(task)
                        task.add_done_callback(self.binding_tasks.discard)
        finally:
            for future in self.pending.values():
                if not future.done():
                    future.set_exception(ConnectionError('CDP reader stopped'))

    async def inject(self):
        await self.evaluate(CLEAN[self.which])
        await self.evaluate(self.app.source[self.which])
        if self.which == 'bar':
            await self.evaluate(self.app.bar_state_js())
        else:
            await self.evaluate('window.FrameWorkUI&&FrameWorkUI.receiveState(' +
                json.dumps(self.app.state(), ensure_ascii=False) + ')')
            # The menu is reachable again: resume the saved consolidation on the bar.
            await self.app.send_js('bar', self.app.bar_state_js())
        if await self.evaluate(PROBES[self.which]) != 'object':
            raise RuntimeError(f'{self.which} script did not initialize')
        LOG.info('%s runtime injection verified', self.which)

    async def periodic(self):
        while not self.app.stop.is_set():
            await asyncio.sleep(4)
            if self.app.stop.is_set():
                return
            if self.which == 'bar':
                await self.evaluate('window.FrameWorkBar&&FrameWorkBar.heartbeat()')
            else:
                await self.evaluate('window.FrameWorkUI&&FrameWorkUI.heartbeat()')
            if await self.evaluate(PROBES[self.which]) != 'object':
                await self.inject()

    async def run(self):
        self.ws = await WebSocket.connect_discovered(self.target['webSocketDebuggerUrl'])
        self.app.sessions[self.which] = self
        reader = asyncio.create_task(self.read())
        ticker = None
        try:
            await self.command('Runtime.addBinding', {'name': 'frameworkCall'})
            await self.inject()
            ticker = asyncio.create_task(self.periodic())
            done, _ = await asyncio.wait((reader, ticker), return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                await task
        finally:
            if ticker:
                ticker.cancel()
            reader.cancel()
            for task in self.binding_tasks:
                task.cancel()
            await asyncio.gather(reader, *((ticker,) if ticker else ()),
                                 *(self.binding_tasks), return_exceptions=True)
            if self.app.sessions.get(self.which) is self:
                self.app.sessions.pop(self.which, None)
                if self.which == 'main' and not self.app.overlay.open:
                    await self.app.send_js('bar', 'window.FrameWorkBar&&FrameWorkBar.setMenuOpen(false)')
                if self.which == 'main':
                    # The puzzle-piece panel is the replacement path for grouped apps. While
                    # it is unreachable, show the originals again; the saved choice is kept.
                    await self.app.send_js('bar', self.app.bar_state_js())
                if self.which == 'bar':
                    self.app.candidates = []
                    self.app.activation_attempts.clear()
                    self.app.verified_keys.clear()
                    # The main panel must immediately stop presenting stale entries.
                    await self.app.send_js('main', 'window.FrameWorkUI&&FrameWorkUI.receiveState(' +
                        json.dumps(self.app.state(), ensure_ascii=False) + ')')
            if self.ws:
                await self.ws.close()
