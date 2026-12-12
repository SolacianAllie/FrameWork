"""FrameBridge: the shared Frame UI's channel to the Frame through the PC app."""
import hashlib
import itertools
import json
import time
from PySide6.QtCore import QObject, QTimer, QUrl, Slot
from PySide6.QtGui import QPixmap
from pathlib import Path
from urllib.parse import unquote, urlparse
import app_icon
import hostos
from .common import ICON_TEMPLATE, LEGAL_FILES, SPLASH_NAME, STREAM_RATE, legal_text, streaming_from_this_pc
from .files import FilesMixin
from .frame_link import frame_link
from .offline import STATUSES, THEME_ACTIONS, frame_away, offline_frame, offline_sync, queueable
from .transfer import Transfer, TransferTask
from vrsettings import FRAME_SETTINGS, PC_SETTING_NAMES

# What this PC's own companion service answers: asked here rather than through the Frame, which can
# only reach this PC while it streams.
TWEAKS = ('settings_status', 'tweaks_status')
COMPANION = {'set_desktop_fix': '/prevention', 'repair_pc_desktop': '/repair', 'stop_pc_game': '/stop-game',
             'set_pc_audio_mirror': '/audio-mirror'}
REFRESH_ID, TWEAKS_ID = 2147483647, 2147483646
# Modules' readings that only the Frame has, right now: nothing to show while it is away.
LIVE_ONLY = ('diagnostics_status', 'devices_status', 'incidents_status', 'appearance_status', 'splash_status')


class FrameBridge(QObject):
    """Carry the existing headset UI's validated actions through SSH to the live daemon."""
    def __init__(self, window, view):
        super().__init__(view)
        self.window, self.view = window, view
        self.transfers = {}
        self.asked = set()     # requests on the Frame link
        self._state_loaded = False
        self._refresh_pending = False

    @Slot()
    def previewReady(self):
        # The WebChannel and panel script load asynchronously. Use the tab and visibility
        # at the point the preview can receive them, including after a renderer restart.
        if self.view is self.window.preview_view:
            self.window._sync_preview_page()

    @Slot(bool)
    def previewMirror(self, enabled):
        view = self.window.preview_view
        if view:
            view.page().runJavaScript('window.FrameWorkUI?.setPreviewMirror?.(' + json.dumps(enabled) + ')')

    @Slot(str)
    def selectBracer(self, which):
        if which not in ('primary', 'secondary'):
            return
        for view in (self.window.frame_view, self.window.preview_view):
            if view:
                view.page().runJavaScript('window.FrameWorkUI?.selectBracer?.(' + json.dumps(which) + ')')

    @Slot(str)
    def editLock(self, message):
        """The preview's lock for its view: {view, unlocked, label}, or {view: null} for none."""
        if self.view is not self.window.preview_view or len(message) > 512:
            return
        try:
            value = json.loads(message)
        except ValueError:
            return
        view = value.get('view') if isinstance(value, dict) else None
        if view not in ('panel', 'bracer', 'visor', 'screens'):
            self.window._edit_lock(None, False, '')
            return
        label = value.get('label') if isinstance(value.get('label'), str) else ''
        self.window._edit_lock(view, value.get('unlocked') is True, label[:60])

    @Slot(str)
    def shareMonitors(self, message):
        """Monitors' names and chosen monitor, between the settings pane and the arrangement beside it."""
        if len(message) > 16384:
            return
        for view in (self.window.frame_view, self.window.preview_view):
            if view is not None and view is not self.view:
                view.page().runJavaScript('window.FrameWorkUI?.shareMonitors?.(' + json.dumps(message) + ')')

    @Slot(str)
    def request(self, raw):
        try:
            request = json.loads(raw)
            ident = request['id']
            if not isinstance(ident, int) or ident < 1 or len(raw) > 65536:
                raise ValueError('Invalid Frame request')
            if request.get('action') == 'menu_state':
                self._deliver(ident, {'ok': True, 'value': {'open': True}})
                return
            if request.get('action') == 'framework_icon':
                # FrameWork's icon from this PC's own copy (as the Frame's pages use the Frame's),
                # so it shows while the Frame is away too.
                try:
                    self._deliver(ident, {'ok': True, 'value': app_icon.cached(ICON_TEMPLATE)})
                except app_icon.IconError as exc:
                    self._deliver(ident, {'ok': False, 'error': str(exc)})
                return
            if self._on_this_pc(ident, request):
                return
            # Away (or with earlier changes still to send), settings changes wait on this PC.
            store = offline_frame(self.window)
            if (queueable(request.get('action'), request.get('arg')) and
                    (request.get('action') in THEME_ACTIONS or frame_away(self.window) or store.has_pending(self.window.frame_host)) and
                    self._queue(ident, request)):
                if not frame_away(self.window):
                    offline_sync(self.window).start()
                return
            if frame_away(self.window):
                if request.get('action') == 'controls_status':
                    value = store.controls_status(self.window.frame_host)
                    if value:
                        self._deliver(ident, {'ok': True, 'value': value})
                        return
                if request.get('action') == 'get_state':
                    self._deliver_remembered(ident, {})
                    return
                if request.get('action') in STATUSES:
                    self._deliver_status(ident, request['action'])
                    return
                if request.get('action') in LIVE_ONLY:
                    self._deliver(ident, {'ok': False, 'error': 'Connect the Frame to see this.'})
                    return
            self._run(request, ident)
        except (ValueError, KeyError, TypeError) as exc:
            self.window.message.setText('Frame request: ' + str(exc)[:150])

    def _deliver_status(self, ident, action):
        """A module's last status from the Frame (Cooling's without its live readings)."""
        value = offline_frame(self.window).status(self.window.frame_host, action)
        self._deliver(ident, {'ok': True, 'value': value} if value else
                      {'ok': False, 'error': 'Connect the Frame once to set this up from here.'})

    def _on_this_pc(self, ident, request):
        """Answers from this PC's companion service what it owns; True when it did."""
        action, arg = request.get('action'), request.get('arg')
        if action == 'license_text':
            # About's licence and notices: the same files ship with the PC app, so they show offline too.
            which = arg.get('which') if isinstance(arg, dict) else None
            text = legal_text(which) if which in LEGAL_FILES else None
            self._deliver(ident, {'ok': True, 'value': {'text': text}} if text else
                          {'ok': False, 'error': 'The licence files are missing from this install'})
            return True
        if action in ('pc_desktop_layout', 'pc_desktop_arrange'):
            self.window.desktop_arrangement(action, arg, lambda value, error: self._deliver(
                ident, {'ok': False, 'error': error} if error else {'ok': True, 'value': value}))
            return True
        if action in ('screens_status', 'screens_action'):
            # Monitors belong to this PC: the Frame only passes them on, and only while it streams
            # from it, so they are set here, with the Frame away or idle too. (Docking is the Frame's:
            # the page reads it from the Frame's settings.)
            method, path = ('GET', '/screens/controls') if action == 'screens_status' else ('POST', '/screens/control')
            self.window.companion(method, path, None if method == 'GET' else arg, lambda data, error: self._deliver(
                ident, {'ok': False, 'error': error} if error else {'ok': True, 'value': data}))
            return True
        if action in ('pc_monitors_status', 'pc_monitors_set'):
            self.window.monitor_setup(action, arg, lambda value, error: self._deliver(
                ident, {'ok': False, 'error': error} if error else {'ok': True, 'value': value}))
            return True
        if action in TWEAKS and frame_away(self.window):
            self._deliver_tweaks(ident)
            return True
        path, body = COMPANION.get(action), arg
        if action == 'set_vr_setting' and isinstance(arg, dict):
            if arg.get('name') in FRAME_SETTINGS:
                # At any time, streaming or not: the Frame keeps it until its SteamVR can take it.
                request['arg'] = {**arg, 'hold': True}
            elif arg.get('name') in PC_SETTING_NAMES:
                path, body = '/vr-setting', {'name': arg['name'], 'value': arg.get('value')}
        if path is None:
            return False

        def done(data, error):
            if error:
                self._deliver(ident, {'ok': False, 'error': error})
                return
            if action == 'set_pc_audio_mirror':  # answers with Mirror Audio alone: the settings are read again
                self._deliver_tweaks(ident)
                return
            self._deliver(ident, {'ok': True, 'value': self._tweaks({'paired': True, 'status': data})})
            if action == 'set_desktop_fix':
                self.window.refresh_status()
        self.window.companion('POST', path, body, done)
        return True

    def _deliver_tweaks(self, ident, frame=None):
        """The Streaming, Eye Tracking and Tweaks settings: this PC's from its companion service, the
        Frame's from its reply (`frame`), or as remembered while it is away."""
        if frame:
            for part in (frame.get('frame_vr'), frame.get('frame_vr_saved')):
                if isinstance(part, dict) and isinstance(part.get('values'), dict):
                    offline_frame(self.window).remember_vr(self.window.frame_host, part['values'])
                    break
        self.window.companion('GET', '/status', None, lambda data, error: self._deliver(ident, {
            'ok': True, 'value': self._tweaks({'paired': True, **({'error': error} if error else {'status': data})}, frame)}))

    def _tweaks(self, pc, frame=None):
        away = frame_away(self.window)
        if frame:
            self._streaming = frame.get('streaming')
        values = offline_frame(self.window).shown_vr(self.window.frame_host)
        reason = ((frame or {}).get('frame_vr') or {}).get('reason') or 'Connect the Frame once to set these here'
        return {**pc, 'desktop': True, 'frame_away': away,
                'frame_vr': {'values': values} if values else {'values': None, 'reason': reason},
                'streaming': (not away and getattr(self, '_streaming', None)) or {'active': False, 'links': 0}}

    def _run(self, request, ident):
        action = request.get('action')
        host = self.window.frame_host
        store = offline_frame(self.window)
        revision = store.revision

        def done(code, reply):
            self.asked.discard(number)
            if host != self.window.frame_host:
                if ident == REFRESH_ID:
                    self._refresh_pending = False
                self._deliver(ident, {'ok': False, 'error': 'Frame address changed'})
                return
            if code == 0 and revision != store.revision and action in ('get_state', 'controls_status', *TWEAKS, *STATUSES):
                # A write was confirmed after this read started. Fetch its new value.
                self._run(request, ident)
                return
            self._finished(ident, code, reply, action, request)
        number = frame_link(self.window).call(self.window.frame_host, request, done,
                                              190000 if action == 'download_startup_movie' else 20000)
        self.asked.add(number)

    def _queue(self, ident, request):
        """Keeps a change for when the Frame answers, and shows it applied."""
        host = self.window.frame_host
        store = offline_frame(self.window)
        try:
            if not store.queue(host, request['action'], request.get('arg')):
                return False
        except ValueError as exc:
            self._deliver(ident, {'ok': False, 'error': str(exc)})
            return True
        if request['action'] == 'set_vr_setting':
            self._deliver_tweaks(ident)
        elif request['action'] == 'set_controls':
            self._deliver(ident, {'ok': True, 'value': store.controls_status(host)})
        else:
            self._deliver_remembered(ident, {'ok': True})
        return True

    def _deliver_remembered(self, ident, fallback):
        """The remembered state, with the changes waiting to be sent, as the answer to `ident`."""
        away = frame_away(self.window)
        store = offline_frame(self.window)
        shown = store.shown(self.window.frame_host, offline=away or store.state is None)
        if shown is None:
            self._deliver(ident, fallback)
            return
        if not shown.get('bar_defaults') or any(item['action'] in THEME_ACTIONS for item in store.pending):
            self.window._apply_config_theme(shown['config'])
        reply = json.dumps({'ok': True, 'value': shown}, ensure_ascii=True)
        script = ('(()=>{if(!window.FrameWorkUI)return false;FrameWorkUI.receive(' + str(ident) + ',' + reply + ');' +
                  ('FrameWorkUI.receiveState(' + json.dumps(shown, ensure_ascii=True) + ');' if ident == REFRESH_ID else '') +
                  ('FrameWorkUI.connection?.(false);' if away else '') + 'return true;})()')
        self.view.page().runJavaScript(script, lambda delivered: setattr(self, '_state_loaded', True) if delivered else None)
        for other in (self.window.frame_view, self.window.preview_view):
            if other is not None and other is not self.view:
                other.page().runJavaScript('window.FrameWorkUI?.receiveState?.(' + json.dumps(shown, ensure_ascii=True) + ');' +
                                           ('window.FrameWorkUI?.connection?.(false);' if away else ''))

    def _finished(self, ident, code, reply, action=None, request=None):
        if ident == REFRESH_ID:
            self._refresh_pending = False
        if code != 0 and (action in ('get_state', 'controls_status', *TWEAKS, *STATUSES) or
                          request and queueable(action, request.get('arg'))):
            self.window._frame_state_changed(None, online=False)
            if action == 'get_state':
                self._deliver_remembered(ident, {})
                return
            if action == 'controls_status':
                value = offline_frame(self.window).controls_status(self.window.frame_host)
                if value:
                    self._deliver(ident, {'ok': True, 'value': value})
                    return
            if action in TWEAKS:
                self._deliver_tweaks(ident)
                return
            if action in STATUSES:
                self._deliver_status(ident, action)
                return
            if request and self._queue(ident, request):
                return
        if code == 0 and reply.get('ok') and request and queueable(action, request.get('arg')):
            offline_frame(self.window).revision += 1
        if code == 0 and reply.get('ok') and action in STATUSES:
            offline_frame(self.window).remember_status(self.window.frame_host, action, reply.get('value'))
        if code == 0 and action in ('controls_status', 'set_controls') and reply.get('ok'):
            settings = (reply.get('value') or {}).get('settings')
            store = offline_frame(self.window)
            if isinstance(settings, dict) and store.host == self.window.frame_host and store.state:
                config = store.state['config']
                store.remember_config(store.host, {**config, 'modules': {**config['modules'], 'controls': settings}})
                if store.has_pending(store.host):
                    reply['value']['settings'] = store.controls_status(store.host)['settings']
        if code != 0:
            reply = {'ok': False, 'error': 'Frame connection unavailable or control service is not installed'}
        elif not isinstance(reply.get('ok'), bool):
            reply = {'ok': False, 'error': 'Invalid Frame response'}
        if (action in TWEAKS or action == 'set_vr_setting') and reply['ok'] and isinstance(reply.get('value'), dict):
            self._deliver_tweaks(ident, reply['value'])
            return
        self._deliver(ident, reply)

    def _local_splash(self):
        """PNG files in this PC's Splash_Images folder that are safe to offer to the Frame."""
        folder = Path(self.window.pc_content_folders['splash_images'])
        found = {}
        try:
            for path in itertools.islice(folder.iterdir(), 300):
                if (SPLASH_NAME.fullmatch(path.name) and path.is_file() and not path.is_symlink() and
                        0 < path.stat().st_size <= 20 * 1024 * 1024):
                    found[path.name] = path
        except OSError:
            pass
        return dict(sorted(found.items())[:40])

    def _copy_content(self, host, to_frame, local, remote, done, limit, timeout):
        key = (host, to_frame, local, remote)
        if key in self.transfers:
            self.transfers[key][1].append(done)
            return
        rate = STREAM_RATE if streaming_from_this_pc() else 0
        task = TransferTask(Transfer(host, to_frame, local, remote, rate, max_size=limit), self)
        self.transfers[key] = (task, [done])
        watchdog = QTimer(task)
        watchdog.setSingleShot(True)
        watchdog.timeout.connect(lambda: task.stop('timed out'))

        def finished(problem):
            pending = self.transfers.get(key)
            watchdog.stop()
            task.deleteLater()
            if pending and pending[0] is task:
                del self.transfers[key]
                for callback in pending[1]:
                    callback(problem)

        task.ended.connect(finished)
        watchdog.start(timeout)
        task.start()

    @Slot(str, str)
    def importSplash(self, folder, present_json):
        """Copies this PC's splash PNGs that the Frame does not have yet, when the user asks."""
        def done(result):
            self.view.page().runJavaScript('window.FrameWorkDesktopSplashImported&&FrameWorkDesktopSplashImported(' +
                                           json.dumps(result) + ')')
        try:
            present = json.loads(present_json)
            if not isinstance(present, list) or not all(isinstance(name, str) for name in present):
                raise ValueError
        except (ValueError, TypeError):
            done({'error': 'Invalid splash image list'})
            return
        if not isinstance(folder, str) or not FilesMixin._valid_frame_folder(folder):
            done({'error': 'The Frame splash folder is not valid'})
            return
        local = self._local_splash()
        missing = [path for name, path in local.items() if name not in set(present)][:20]
        if not missing:
            done({'copied': 0, 'skipped': len(local)})
            return
        host = self.window.frame_host

        def next_image(index, problem=''):
            if problem:
                done({'error': 'Could not copy to the Frame: ' + problem[:160]})
            elif index == len(missing):
                done({'copied': len(missing), 'skipped': len(local) - len(missing)})
            else:
                path = missing[index]
                remote = '/home/steamos/' + folder[2:] + '/' + path.name
                self._copy_content(host, True, path, remote, lambda error: next_image(index + 1, error),
                                   20 * 1024 * 1024, 120000)

        next_image(0)

    @Slot(str, str, int, int)
    def splashPreview(self, key, path, size, modified):
        """A copy of one Frame splash image to show here, cached by path, size and time."""
        def ready(url, error=''):
            self.view.page().runJavaScript('window.FrameWorkDesktopSplashReady&&FrameWorkDesktopSplashReady(' +
                                           ','.join(json.dumps(item) for item in (key, url, error)) + ')')
        if (not isinstance(key, str) or len(key) > 40 or not isinstance(path, str) or not path.startswith('/home/') or
                not path.lower().endswith('.png') or '..' in Path(path).parts or len(path) > 600 or
                not 0 < size <= 20 * 1024 * 1024):
            ready('', 'This Frame image cannot be previewed here.')
            return
        cache = hostos.cache_dir() / 'splash'
        cache.mkdir(mode=0o700, parents=True, exist_ok=True)
        host = self.window.frame_host
        target = cache / (hashlib.sha256(f'{host}|{path}|{size}|{modified}'.encode()).hexdigest()[:24] + '.png')
        if target.is_file() and target.stat().st_size == size:
            ready(QUrl.fromLocalFile(str(target)).toString())
            return

        def copied(problem):
            try:
                if problem:
                    ready('', 'Could not copy the image from the Frame: ' + problem[:160])
                    return
                if target.stat().st_size != size or QPixmap(str(target)).isNull():
                    raise RuntimeError('The Frame image is not a readable PNG.')
                ready(QUrl.fromLocalFile(str(target)).toString())
            except (OSError, RuntimeError) as exc:
                target.unlink(missing_ok=True)
                ready('', str(exc))

        self._copy_content(host, False, target, path, copied, size, 60000)

    def _deliver(self, ident, reply):
        state_reply = reply.get('ok') and isinstance(reply.get('value'), dict) and 'config' in reply['value']
        frame_state = reply['value'] if state_reply else None
        if state_reply:
            # Remembered for when the Frame is away; shown with any changes still to be sent.
            store = offline_frame(self.window)
            store.remember(self.window.frame_host, frame_state)
            if store.has_pending(self.window.frame_host):
                reply = {**reply, 'value': store.shown(self.window.frame_host, frame_state)}
        script = ('(()=>{if(!window.FrameWorkUI)return false;FrameWorkUI.receive(' + str(ident) + ',' +
                  json.dumps(reply, ensure_ascii=True) + ');')
        if state_reply and ident == REFRESH_ID:
            script += 'FrameWorkUI.receiveState(' + json.dumps(reply['value'], ensure_ascii=True) + ');'
        script += 'return true;})()'
        if state_reply:
            # Refresh can answer before WebEngine has loaded the UI. Only count
            # a state as loaded after JavaScript actually accepted the delivery.
            self.view.page().runJavaScript(script, lambda delivered: setattr(self, '_state_loaded', True) if delivered else None)
        else:
            self.view.page().runJavaScript(script)
        if state_reply:
            self.window.frame_config = reply['value']['config']
            for other in (self.window.frame_view, self.window.preview_view):
                if other is not None and other is not self.view:
                    other.page().runJavaScript('window.FrameWorkUI?.receiveState?.(' +
                                               json.dumps(reply['value'], ensure_ascii=True) + ')')
            self.window._set_frame_status(True, self.window._battery)
            self.window._theme_from_state(reply['value'])
            # Its SteamVR settings too, once, so they can be set from here while it is away.
            if (ident == REFRESH_ID and store.shown_vr(self.window.frame_host) is None and
                    getattr(self.window, '_asked_vr', None) != self.window.frame_host):
                self.window._asked_vr = self.window.frame_host
                self._run({'id': TWEAKS_ID, 'action': 'settings_status', 'arg': {}}, TWEAKS_ID)

    def refresh(self):
        if self._refresh_pending:
            return
        self._refresh_pending = True
        self._run({'id': REFRESH_ID, 'action': 'get_state', 'arg': {}}, REFRESH_ID)

    def stop(self):
        for task, _callbacks in self.transfers.values():
            task.stop()
        self.transfers.clear()
        for number in self.asked:
            frame_link(self.window).cancel(number)
        self.asked.clear()
        self._refresh_pending = False

    @Slot(str, str, int)
    def preview(self, movie_id, file_url, size=0):
        if not isinstance(movie_id, str) or len(movie_id) > 200 or not isinstance(file_url, str):
            self._preview_ready(str(movie_id)[:200], '', 'Invalid preview source.')
            return
        if file_url.startswith('https://'):
            self._preview_ready(movie_id, file_url, '')
            return
        parsed = urlparse(file_url)
        path = unquote(parsed.path)
        allowed = (
            '/home/steamos/.local/share/Steam/config/uioverrides/movies/',
            '/home/steamos/.local/share/Steam/config/communityitemscache/startupmovies/',
            '/home/steamos/.local/share/Steam/steamui/movies/',
        )
        if (parsed.scheme != 'file' or parsed.netloc or not path.endswith('.webm') or
                not any(path.startswith(root) for root in allowed) or '..' in Path(path).parts):
            self._preview_ready(movie_id, '', 'This Frame video cannot be previewed here.')
            return
        cache = hostos.cache_dir() / 'previews'
        cache.mkdir(mode=0o700, parents=True, exist_ok=True)
        # A known size names the copy, so a changed file is copied again; without one, a copy is
        # trusted for an hour.
        size = size if isinstance(size, int) and 0 < size <= 80 * 1024 * 1024 else 0
        host = self.window.frame_host
        target = cache / (hashlib.sha256(f'{host}|{path}|{size}'.encode()).hexdigest()[:24] + '.webm')
        if target.is_file() and target.stat().st_size > 0 and (
                target.stat().st_size == size if size else time.time() - target.stat().st_mtime < 3600):
            self._preview_ready(movie_id, QUrl.fromLocalFile(str(target)).toString(), '')
            return

        def copied(problem):
            try:
                if problem:
                    self._preview_ready(movie_id, '', 'Could not copy the Frame video: ' + problem[:160])
                    return
                length = target.stat().st_size
                if not length or (size and length != size):
                    raise RuntimeError('The Frame video changed during the copy.')
                self._preview_ready(movie_id, QUrl.fromLocalFile(str(target)).toString(), '')
            except (OSError, RuntimeError) as exc:
                target.unlink(missing_ok=True)
                self._preview_ready(movie_id, '', str(exc))

        self._copy_content(host, False, target, path, copied, size or 80 * 1024 * 1024, 120000)

    def _preview_ready(self, movie_id, url, error):
        self.view.page().runJavaScript('window.FrameWorkDesktopPreviewReady&&FrameWorkDesktopPreviewReady(' +
                                       ','.join(json.dumps(item) for item in (movie_id, url, error)) + ')')
