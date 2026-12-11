"""Talking to the PC companion service and the Frame: requests, status and pairing."""
import json
import os
import secrets
import subprocess
import sys
import uuid
import zipfile
from PySide6.QtCore import QProcess, QSignalBlocker, QTimer, QUrl
from PySide6.QtNetwork import QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import QMessageBox
import hostos
from frame_install import SOURCE_VERSION, version_tuple
from . import common
from .common import HERE, HOST, PORT, SSH_SHARED, TAB_FRAME, auto_repair_summary, pairing_summary
from .connect import ConnectDialog
from .offline import offline_frame
from .frame_link import frame_link
from .widgets import set_color, set_pill


class ServiceMixin:
    """Part of the PC app's Window (framework_gui.py)."""

    def _ssh(self, command, callback, data=b'', timeout=30000, on_error=None):
        args = [*SSH_SHARED, '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
                '-o', 'ConnectTimeout=3', '-o', 'ConnectionAttempts=1', self.frame_host, command]
        self._run_utility('ssh', args, callback, data=data, timeout=timeout, on_error=on_error,
                          failure='Frame connection failed')

    def _run_utility(self, program, args, callback, *, data=b'', timeout=30000, on_error=None,
                     failure='Could not apply the setting'):
        process = QProcess(self)
        self.utility_processes.add(process)
        process.setProgram(program)
        process.setArguments(args)
        if data:
            process.started.connect(lambda: (process.write(data), process.closeWriteChannel()))
        else:
            process.started.connect(process.closeWriteChannel)
        process.finished.connect(lambda code, _status: self._utility_finished(process, code, callback, on_error, failure))
        process.errorOccurred.connect(lambda _error: self._utility_finished(process, -1, callback, on_error, failure)
                                      if process.state() == QProcess.ProcessState.NotRunning else None)
        process.start()
        watchdog = QTimer(process)
        watchdog.setSingleShot(True)
        watchdog.timeout.connect(process.kill)
        watchdog.start(timeout)

    def _utility_finished(self, process, code, callback, on_error, failure):
        if process not in self.utility_processes:
            return
        self.utility_processes.discard(process)
        output = bytes(process.readAllStandardOutput())
        error = bytes(process.readAllStandardError()).decode('utf-8', errors='replace')[-500:]
        process.deleteLater()
        def answer():
            if code != 0:
                raise RuntimeError(error.strip() or failure)
            if len(output) > 10 * 1024 * 1024:
                raise ValueError('Frame response is too large')
            callback(output)
        self._answer(answer, on_error)

    def _answer(self, answer, on_error):
        try:
            answer()
        except (OSError, ValueError, RuntimeError, KeyError, IndexError,
                zipfile.BadZipFile, subprocess.TimeoutExpired) as exc:
            before = self.message.text()
            self.message.setText(str(exc)[:250])
            # An on_error that returns True has dealt with it: the status line stays as it was.
            if on_error and on_error(exc) is True:
                self.message.setText(before)

    def _frame_rpc(self, action, arg, callback=None, on_error=None):
        def done(code, reply):
            def answer():
                if code != 0:
                    raise RuntimeError('Frame connection unavailable or control service is not installed')
                if not reply.get('ok'):
                    raise RuntimeError(str(reply.get('error', 'Frame rejected the change')))
                if callback:
                    callback(reply.get('value'))
            self._answer(answer, on_error)
        frame_link(self).call(self.frame_host, {'id': 1, 'action': action, 'arg': arg}, done, 30000)

    def companion(self, method, path, payload, done):
        """One request to this PC's companion service: `done(data, error)`, one of them None."""
        try:
            token = common.TOKEN_FILE.read_text('utf-8').strip()
            if len(token) < 20:
                raise ValueError('Invalid pairing token')
        except (OSError, ValueError):
            done(None, 'The PC companion service is not installed on this PC')
            return
        request = QNetworkRequest(QUrl(f'http://127.0.0.1:{PORT}{path}'))
        request.setRawHeader(b'Authorization', ('Bearer ' + token).encode())
        request.setHeader(QNetworkRequest.KnownHeaders.ContentTypeHeader, 'application/json')
        request.setTransferTimeout(5000 if method == 'GET' else 19000)  # SteamVR may take a while to take a setting
        reply = self.network.get(request) if method == 'GET' else self.network.post(request, json.dumps(payload).encode())
        def finished():
            try:
                data = json.loads(bytes(reply.readAll()))
            except ValueError:
                data = None
            reply.deleteLater()
            error = data.get('error') if isinstance(data, dict) else None
            if reply.error() == QNetworkReply.NetworkError.ConnectionRefusedError:
                error = 'The PC companion service is not running on this PC'
            elif not error and (reply.error() != QNetworkReply.NetworkError.NoError or not isinstance(data, dict)):
                error = reply.errorString() or 'Invalid companion response'
            done(*((None, str(error)[:200]) if error else (data, None)))
        reply.finished.connect(finished)

    def _request(self, method, path, payload=None, callback=None):
        try:
            token = common.TOKEN_FILE.read_text('utf-8').strip()
            if len(token) < 20:
                raise ValueError('Invalid pairing token')
        except (OSError, ValueError):
            self._service_error('PC companion is not installed or paired')
            self.request_busy = False
            return
        request = QNetworkRequest(QUrl(f'http://127.0.0.1:{PORT}{path}'))
        request.setRawHeader(b'Authorization', ('Bearer ' + token).encode())
        request.setHeader(QNetworkRequest.KnownHeaders.ContentTypeHeader, 'application/json')
        request.setTransferTimeout(5000)
        if method == 'GET':
            reply = self.network.get(request)
        else:
            reply = self.network.post(request, json.dumps(payload).encode())
        reply.finished.connect(lambda: self._reply(reply, callback))

    def _reply(self, reply, callback):
        try:
            if reply.error() != QNetworkReply.NetworkError.NoError:
                raise RuntimeError(reply.errorString())
            data = json.loads(bytes(reply.readAll()))
            if not isinstance(data, dict) or data.get('error'):
                raise RuntimeError(data.get('error', 'Invalid companion response'))
            if callback:
                callback(data)
        except (ValueError, RuntimeError) as exc:
            self._service_error(str(exc))
            self.request_busy = False
        finally:
            reply.deleteLater()

    def _service_error(self, reason):
        set_pill(self.service_label, 'bad', 'Unavailable')
        self.message.setText('PC service: ' + reason[:150])
        self.repair_button.setEnabled(False)

    def refresh_status(self):
        if self.request_busy:
            return
        self._request('GET', '/status', callback=self.show_status)

    def show_status(self, data):
        self.status = data
        service_version = data.get('version')
        if version_tuple(service_version):
            self.pc_version = min((SOURCE_VERSION, service_version), key=version_tuple)
            self._refresh_update_offer()
        set_pill(self.service_label, 'good', 'Connected · v' + str(data.get('version', '?')))
        steam, steamvr = data.get('steam', {}).get('running'), data.get('steamvr', {}).get('running')
        set_pill(self.steam_label, 'good' if steam else 'off', 'Running' if steam else 'Not running')
        set_pill(self.steamvr_label, 'good' if steamvr else 'off', 'Running' if steamvr else 'Not running')
        capture = data.get('capture', {})
        state = capture.get('state', 'unknown')
        # The words the Frame's Tweaks page uses for the same states.
        names = {'idle': 'Ready', 'starting': 'Starting', 'streaming': 'Running', 'stuck': 'Stuck'}
        self.capture_label.setText(names.get(state, 'Unknown'))
        reason = str(capture.get('reason') or ('Desktop capture is stuck.' if state == 'stuck' else ''))
        self.capture_reason.setText(reason)
        self.capture_reason.setVisible(bool(reason))
        self.hangs_label.setText("Stuck captures in Steam's log: " + str(capture.get('hangs_detected', 0)))
        self.show_keyboard(data.get('keyboard'))
        repair = data.get('repair', {})
        repair_message = str(repair.get('message') or '')
        self.repair_label.setText(repair_message)
        self.repair_label.setVisible(bool(repair_message))
        self.repair_button.setEnabled(repair.get('state') != 'running')
        # The stuck capture, its protection and its automatic repair are Linux's.
        linux = data.get('platform') != 'windows'
        for widget in (self.capture_label, self.hangs_label, self.protection_switch, self.auto_repair_switch):
            widget.setVisible(linux)
        protection = (data.get('prevention') or {}).get('installed')
        if not self.protection_switch.change_pending:
            self.protection_switch.setEnabled(protection is not None)
            with QSignalBlocker(self.protection_switch):
                self.protection_switch.setChecked(protection is True)
        auto = data.get('auto_repair') or {}
        if not self.auto_repair_switch.change_pending:
            with QSignalBlocker(self.auto_repair_switch):
                self.auto_repair_switch.setChecked(auto.get('enabled') is True)
        last = auto_repair_summary(auto.get('history') or [])
        self.auto_repair_label.setText(last)
        self.auto_repair_label.setVisible(bool(last))
        self._update_dashboard_widgets()

    def _post(self, path, payload):
        if self.request_busy:
            return
        self.request_busy = True
        self._request('POST', path, payload, self._post_done)

    def _post_done(self, data):
        self.request_busy = False
        self.show_status(data)

    def _prevention_done(self, data):
        self._post_done(data)
        if self.frame_view and self._current_tab() == TAB_FRAME:
            self.frame_view.page().runJavaScript('window.FrameWorkUI?.refreshTweaks?.()')

    def confirm_repair(self):
        answer = QMessageBox.question(self, 'Restart Steam and SteamVR?',
                                      'FrameWork will close and restart Steam and SteamVR on this PC. '
                                      'Running Steam games and streams may be interrupted. Continue?',
                                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                      QMessageBox.StandardButton.No)
        if answer == QMessageBox.StandardButton.Yes:
            self._post('/repair', {'confirm': True})

    def set_prevention(self, enabled):
        self._post_switch(self.protection_switch, '/prevention', enabled, self._prevention_done)

    def set_auto_repair(self, enabled):
        self._post_switch(self.auto_repair_switch, '/auto-repair', enabled, self._post_done)

    def _post_switch(self, switch, path, enabled, callback):
        if self.request_busy:
            with QSignalBlocker(switch):
                switch.setChecked(not enabled)
            self.message.setText('Wait for the current PC action to finish.')
            return
        switch.begin_change(enabled)
        self.request_busy = True

        def done(data, error):
            switch.finish_change(not enabled if error else enabled)
            if error:
                self.request_busy = False
                self._service_error(error)
                self.refresh_status()
            else:
                callback(data)

        self.companion('POST', path, {'enabled': enabled}, done)

    def _set_frame_status(self, connected, battery=None):
        self._battery = battery if connected else None
        if not connected:
            self.frame_listing = None
            self.frame_file_tree.clear()
            self.frame_file_location.setText('Frame unavailable')
        self.connection_label.setText('Connected' if connected else 'Disconnected')
        self.connection_label.setToolTip(('FrameWork is responding on ' if connected else
                                          'FrameWork is not responding on ') + self.frame_host)
        set_color(self.connection_dot, self.colors['accent'] if connected else self.colors['inactive'])
        percent = battery.get('percent') if isinstance(battery, dict) else None
        self.battery_bar.set_reading(percent if isinstance(percent, int) and not isinstance(percent, bool) else None,
                                     self.colors)
        charging = isinstance(battery, dict) and battery.get('charging') is True
        plugged = isinstance(battery, dict) and (battery.get('plugged') is True or charging)
        self.power_mark.set_state(charging, plugged, self.colors)
        battery_color = self.colors['blue'] if percent is not None and percent <= 20 and not charging else self.colors['accent']
        set_color(self.battery_label, battery_color)
        if percent is None:
            self.battery_label.setText('—')
            self.battery_label.setToolTip('Frame battery reading unavailable' if connected else 'Connect to see Frame battery')
        else:
            self.battery_label.setText(f'{percent}%')
            self.battery_label.setToolTip('Frame battery: ' + str(battery.get('state', '')) +
                                          (' · plugged in' if plugged and not charging else ''))
        self.battery_bar.setToolTip(self.battery_label.toolTip())
        set_pill(self.frame_label, 'good' if connected else 'bad', 'Connected' if connected else 'Unavailable')
        self.address_label.setText(self.frame_host)
        self._update_dashboard_widgets()

    def renew_pairing(self):
        """A new token and certificate: the PC companion restarts with them and the Frame receives the new
        pairing over SSH. Anything holding the old token (a copied pairing file) stops working."""
        if not self._ask('Pair Again', 'Make a new pairing token and certificate for ' + self.frame_host + '?\n\n'
                         'The Frame must be reachable now. The old pairing stops working everywhere.'):
            return
        self.message.setText('Checking that the Frame is reachable…')

        def reachable(_raw):
            try:
                common.STATE_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
                temp = common.STATE_DIR / ('token.' + uuid.uuid4().hex + '.tmp')
                temp.write_text(secrets.token_urlsafe(32) + '\n')
                os.chmod(temp, 0o600)
                os.replace(temp, common.TOKEN_FILE)
                for name in ('tls.crt', 'tls.key'):
                    (common.STATE_DIR / name).unlink(missing_ok=True)
                subprocess.run([sys.executable, str(HERE / 'framework_pc.py'), '--pairing'],
                               check=True, capture_output=True, timeout=60, **hostos.NO_WINDOW)
                try:
                    hostos.restart_companion()
                except subprocess.SubprocessError:
                    pass  # (not running as a service: it takes the new token when it next starts)
            except (OSError, subprocess.SubprocessError) as exc:
                self.message.setText('Could not make a new pairing: ' + str(exc)[:160])
                return
            self.pairing_label.setText(pairing_summary())
            self.send_pairing(
                lambda: self.message.setText('Paired again: the Frame has the new token and certificate.'),
                lambda exc: self.message.setText('This PC has a new pairing, but the Frame could not receive it (' +
                                                 str(exc)[:80] + '). Use Pair Again once the Frame is reachable.'))
        self._ssh('true', reachable, on_error=lambda exc: self.message.setText(
            'Nothing changed: the Frame is not reachable (' + str(exc)[:100] + ').'))

    def send_pairing(self, done, failed):
        """Gives the Frame this PC's pairing (its token and certificate fingerprint)."""
        try:
            data = (common.STATE_DIR / 'pairing.json').read_bytes()
        except OSError as exc:
            failed(exc)
            return
        self._ssh('umask 077 && install -d -m 700 ~/.config/framework && '
                  'cat > ~/.config/framework/pc_companion.json.new && '
                  'mv ~/.config/framework/pc_companion.json.new ~/.config/framework/pc_companion.json',
                  lambda _raw: (setattr(self, '_pairing_checked', self.frame_host), done()), data, on_error=failed)

    def _refresh_pairing(self):
        """Brings the Frame's copy of this PC's pairing up to date (v1.0.22 added the certificate
        fingerprint that encrypts the Frame's requests). Only a pairing that already holds this PC's
        token is updated, so a Frame paired with another PC is left alone."""
        self._pairing_checked = self.frame_host
        try:
            local = json.loads((common.STATE_DIR / 'pairing.json').read_text('utf-8'))
        except (OSError, ValueError):
            return
        if not isinstance(local, dict) or not local.get('fingerprint') or not local.get('token'):
            return

        def check(raw):
            try:
                remote = json.loads(raw or b'{}')
            except ValueError:
                return
            if not isinstance(remote, dict) or remote.get('token') != local['token'] or \
                    remote.get('fingerprint') == local['fingerprint']:
                return
            data = (json.dumps({**remote, **local}) + '\n').encode()
            self._ssh('umask 077 && cat > ~/.config/framework/pc_companion.json.new && '
                      'mv ~/.config/framework/pc_companion.json.new ~/.config/framework/pc_companion.json',
                      lambda _raw: self.message.setText('Frame pairing updated: its connection to this PC is now '
                                                        'encrypted.'), data)
        self._ssh('cat ~/.config/framework/pc_companion.json 2>/dev/null || true', check,
                  on_error=lambda _exc: setattr(self, '_pairing_checked', None))

    def save_host(self):
        host = self.host_edit.text().strip()
        if not HOST.fullmatch(host):
            self.message.setText('Enter an SSH address such as steamos@frame.')
            return
        self.use_frame(host)

    def show_connect(self):
        if self.connect_dialog and self.connect_dialog.isVisible():
            self.connect_dialog.raise_()
            self.connect_dialog.activateWindow()
            return
        self.connect_dialog = ConnectDialog(self)
        self.connect_dialog.finished.connect(lambda _result: setattr(self, 'connect_dialog', None))
        self.connect_dialog.show()

    def use_frame(self, host):
        self.host_edit.setText(host)
        self.frame_host = host
        self.frame_version = offline_frame(self).known_version(host)
        self._refresh_update_offer()
        self._set_frame_status(False)
        self._save_settings()
        self.frame_config = None
        self.message.setText('Frame address saved.')
        self.refresh_theme()
        if self.frame_bridge:
            self.frame_bridge.refresh()

    def refresh_all(self):
        self.refresh_status()
        self.refresh_theme()
