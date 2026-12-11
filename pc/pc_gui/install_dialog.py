"""FrameInstallDialog: installing or updating FrameWork on the Frame from the PC."""
import json
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from PySide6.QtCore import QProcess, QProcessEnvironment, QTimer
from PySide6.QtWidgets import (QApplication, QCheckBox, QDialog, QHBoxLayout, QInputDialog, QLabel, QLineEdit,
                               QPlainTextEdit, QProgressBar, QPushButton, QVBoxLayout)
from pathlib import Path
import hostos
from frame_install import (DEBUG_FORWARDS_PASSWORD_NEEDED, PC_APPIMAGE, PC_WINDOWS_SETUP, REINSTALL_CHECK,
                           SOURCE_VERSION, install_archive_name, installation_script, newer_release, preflight_script,
                           version_tuple)
from . import common
from .common import HERE, INSTALL_BUNDLE, SSH_SHARED, request_reopen

# install.sh announces each stage on a line of its own; the dialog shows them as they arrive.
STAGE_PREFIX = 'FrameWork install: '


class FrameInstallDialog(QDialog):
    """Guided, nonblocking install from the desktop's packaged Frame source.

    A first install asks for Developer Mode and runs the readiness check before installing. An
    update (FrameWork is already on the Frame, or it is the PC companion, or both) is one button:
    every step runs in turn, showing what it is doing and for how long. Both: the Frame first,
    then the PC companion, whose restart comes last. A reinstall (FrameWork was on this Frame before)
    first reads what the Frame has now, and can be a clean install."""
    def __init__(self, window, update_tag=None, targets=None, reinstall=False):
        super().__init__(window)
        self.window = window
        self.update_tag = update_tag
        self.release_tag = update_tag
        self.targets = set(targets or ('frame',))
        if hostos.WINDOWS and 'pc' in self.targets and hostos.windows_install() is None:
            raise ValueError('This copy runs from source: install FrameWork-PC-Setup.exe to update it')
        if not self.targets or not self.targets <= {'frame', 'pc'} or (len(self.targets) == 2 and not update_tag):
            raise ValueError('Choose what to update')
        self.frame_target = 'frame' in self.targets
        self.pc_target = 'pc' in self.targets
        self.both = self.frame_target and self.pc_target
        self.reinstall = bool(reinstall) and not update_tag and self.targets == {'frame'}
        # The PC companion's steps follow the Frame's six when both are updated.
        self.pc_offset = 5 if self.both else 0
        self.frame_done = False
        self.one_step = bool(update_tag) or self.pc_target
        self.archive = install_archive_name(uuid.uuid4().hex)
        self.bundle = INSTALL_BUNDLE
        self.carried = False      # the bundle is the one this app brought along
        self.archive_uploaded = False
        self.workdir = None
        self.process = None
        self._last_process_output = b''
        self._live_lines = b''
        self.install_phase = 'readiness'
        self.frame_installed = False
        self.ready = False
        self.step_text = ''
        self.step_started = 0.0
        self.setWindowTitle('FrameWork update' if update_tag else 'Reinstall FrameWork on the Frame' if self.reinstall
                            else 'Install FrameWork on the Frame')
        self.setMinimumSize(620, 475)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        heading = QLabel('Update FrameWork' if update_tag else 'Reinstall FrameWork' if self.reinstall
                         else 'Frame installation', objectName='dialogHeading')
        layout.addWidget(heading)
        if self.both:
            guidance_text = ('Updates FrameWork on the Frame, then the PC app. It takes about a minute and a '
                             'half. FrameWork restarts on the Frame, so its panel closes and comes back (SteamVR keeps '
                             'running). When the PC app is installed, choose Restart FrameWork to start it.')
        elif self.pc_target:
            guidance_text = ('Updates the PC app: downloads this release and installs it. This version keeps '
                             'running until you choose Restart FrameWork; the window then opens again on its own.')
        elif update_tag:
            guidance_text = ('Updates FrameWork on the Frame: checks the Frame, copies this release over and installs '
                             'it. It takes about a minute. FrameWork restarts on the Frame, so its panel closes and comes '
                             'back; SteamVR keeps running and does not need restarting.')
        elif self.reinstall:
            guidance_text = ('Installs FrameWork again over the one on the Frame, to repair it or start from a known '
                             'state. The check reads what the Frame has now (its version, service, free space), then '
                             'runs the readiness check. Your settings, layouts and themes are kept. FrameWork restarts '
                             'on the Frame; SteamVR keeps running.')
        else:
            guidance_text = ('Keep Developer Mode on, and the Steam dashboard open on the Frame. The readiness check '
                             'looks at the connection, the user session, the build files and access to Steam’s UI.')
        guidance = QLabel(guidance_text)
        guidance.setWordWrap(True)
        layout.addWidget(guidance)
        self.developer_mode = QCheckBox('Developer Mode is enabled on the Frame')
        # An update needs no confirmation: FrameWork already runs on this Frame in Developer Mode.
        self.developer_mode.setChecked(bool(update_tag) or self.reinstall)
        self.developer_mode.toggled.connect(self._update_buttons)
        if self.frame_target and not update_tag and not self.reinstall:
            layout.addWidget(self.developer_mode)
        # Clean: every native helper built afresh, and the older installed versions removed once the
        # new one runs (install.sh FRAMEWORK_CLEAN_INSTALL). Settings stay.
        self.clean_install = QCheckBox('Clean install: rebuild everything and remove older installed versions')
        self.clean_install.setToolTip('Takes about 20 seconds longer. Your settings, layouts and themes are kept. If '
                                      'the Frame cannot rebuild the native panel, nothing is changed.')
        if self.reinstall:
            layout.addWidget(self.clean_install)
        # Optional: the Cooling controller runs as root, so installing it needs sudo once. Kept only
        # in this field until the install step sends it (inside the ssh script), then cleared.
        self.frame_password = QLineEdit(placeholderText='Frame password, for Cooling (optional)')
        self.frame_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.frame_password.setAccessibleName('Frame password, for the Cooling controller')
        self.frame_password.setToolTip('Installs the Cooling controller for fan and performance profiles. '
                                       'Leave it empty to keep stock fan control.')
        if self.frame_target and not update_tag:
            layout.addWidget(self.frame_password)
        self.state = QLabel('Starting update…' if self.one_step else 'Run the readiness check before installing.',
                            objectName='muted')
        self.state.setWordWrap(True)
        layout.addWidget(self.state)
        self.progress = QProgressBar()
        self.progress.setRange(0, 8 if self.both else 6 if self.frame_target else 3)
        self.progress.setValue(0)
        self.progress.setFormat('Step %v of %m')
        self.progress.setAccessibleName('Update progress')
        layout.addWidget(self.progress)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        layout.addWidget(self.log, 1)
        buttons = QHBoxLayout()
        self.check_button = QPushButton('Try Again' if self.one_step else 'Check readiness')
        self.check_button.clicked.connect(self.check)
        buttons.addWidget(self.check_button)
        self.check_button.setVisible(not self.one_step)
        self.install_button = QPushButton('Reinstall on Frame' if self.reinstall else 'Install on Frame')
        self.install_button.clicked.connect(self.install)
        self.install_button.setEnabled(False)
        if self.frame_target and not update_tag:
            buttons.addWidget(self.install_button)
        self.connect_button = QPushButton('Connect…')
        self.connect_button.clicked.connect(self.connect_frame)
        self.connect_button.hide()
        buttons.addWidget(self.connect_button)
        self.restart_button = QPushButton('Restart FrameWork')
        self.restart_button.setObjectName('primary')
        self.restart_button.clicked.connect(self.restart_application)
        self.restart_button.hide()
        buttons.addWidget(self.restart_button)
        buttons.addStretch()
        self.close_button = QPushButton('Close')
        self.close_button.clicked.connect(self.reject)
        buttons.addWidget(self.close_button)
        layout.addLayout(buttons)
        # While a step runs, its line counts the seconds, so a long one never looks stuck.
        self.ticker = QTimer(self)
        self.ticker.setInterval(1000)
        self.ticker.timeout.connect(self._show_step)

    def _update_buttons(self):
        self.install_button.setEnabled(self.frame_target and self.ready and
                                       self.developer_mode.isChecked() and not self.process)

    def _step(self, value, text):
        """Shows step `value` of the progress bar and what it is doing."""
        self.progress.setValue(value)
        self.step_text = text
        self.step_started = time.monotonic()
        self._show_step()

    def _show_step(self):
        seconds = int(time.monotonic() - self.step_started)
        running = self.process is not None
        self.state.setText(self.step_text + (f' · {seconds} s' if running and seconds >= 3 else ''))
        if running and not self.ticker.isActive():
            self.ticker.start()
        elif not running:
            self.ticker.stop()

    def _done(self, text):
        self.ticker.stop()
        self.step_text = text
        self.state.setText(text)

    def _run(self, program, args, callback, data=None, timeout=120000, env_vars=None, live=False, failed=None,
             quiet=False):
        """Runs one step. `live`: its output is shown as it arrives, and install.sh's stage lines
        replace the step's text. `quiet`: keep release lookup details out of the log when there is a
        bundled installer. `failed`: handles an exit code and returns True to replace default error handling."""
        if self.one_step:
            self.check_button.hide()
        self.check_button.setEnabled(False)
        self.install_button.setEnabled(False)
        process = QProcess(self)
        self.process = process
        process.setProgram(program)
        process.setArguments(args)
        if live:
            process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
            self._live_lines = b''
            process.readyReadStandardOutput.connect(lambda: self._read_live(process))
        if env_vars:
            environment = QProcessEnvironment.systemEnvironment()
            for key, value in env_vars.items():
                environment.insert(key, value)
            process.setProcessEnvironment(environment)
        if data is not None:
            process.started.connect(lambda: (process.write(data.encode('utf-8')), process.closeWriteChannel()))
        process.finished.connect(lambda code, _status: self._finished(process, code, callback, live, failed, quiet))
        process.errorOccurred.connect(lambda _error: self._finished(process, -1, callback, live, failed, quiet)
                                      if process.state() == QProcess.ProcessState.NotRunning else None)
        process.start()
        watchdog = QTimer(process)
        watchdog.setSingleShot(True)
        watchdog.timeout.connect(process.kill)
        watchdog.start(timeout)
        self._show_step()

    def _read_live(self, process, flush=False):
        self._live_lines += bytes(process.readAllStandardOutput())
        *lines, self._live_lines = self._live_lines.split(b'\n')
        if flush and self._live_lines:
            lines.append(self._live_lines)
            self._live_lines = b''
        for raw in lines:
            line = raw.decode('utf-8', 'replace').rstrip()
            if line.startswith(STAGE_PREFIX):
                stage = line[len(STAGE_PREFIX):].strip()
                if stage and stage != 'Done':
                    self.step_text = stage + '…'
                    self.step_started = time.monotonic()
                    self._show_step()
            if line:
                self.log.appendPlainText(line[-600:])

    def _finished(self, process, code, callback, live=False, failed=None, quiet=False):
        if process is not self.process:
            return
        self.process = None
        if live:
            self._read_live(process, flush=True)
            self._last_process_output = b''
        else:
            self._last_process_output = bytes(process.readAllStandardOutput())
            out = self._last_process_output.decode('utf-8', 'replace')
            err = bytes(process.readAllStandardError()).decode('utf-8', 'replace')
            message = out + '\n' + err
            if quiet:
                message = '' if INSTALL_BUNDLE.is_file() else err
            if message.strip():
                self.log.appendPlainText(message.strip()[-6000:])
        process.deleteLater()
        if code and failed and failed(code):
            return
        if code:
            self.ready = False
            if self.install_phase == 'pairing':
                self._done('FrameWork installed, but PC pairing failed. Check SSH and retry pairing.')
                self.check_button.setText('Retry pairing')
            elif self.install_phase == 'install':
                self._done('The install on the Frame stopped; the Frame keeps the FrameWork it had. The log above '
                           'says why.')
                self.check_button.setText('Try Again')
            elif self.install_phase == 'pc':
                self._done(('FrameWork is updated on the Frame, but the ' if self.frame_done else 'The ') +
                           'PC app update stopped; this PC keeps the version it had. The log above says why.')
                self.check_button.setText('Try Again')
            elif self.install_phase == 'download':
                self._done('The download failed; nothing was changed. The log above says why.')
            elif process.program() == 'ssh' and code == 255:
                # (ssh's own failure: it could not connect or log in.)
                self._done('This PC could not connect to the Frame. Check that it is on and on the network; if this '
                           'PC was never connected to it, choose Connect.')
                self.connect_button.show()
            else:
                self._done('Check failed: the log above says why. Fix that and check again.')
            self.check_button.show()
            self.check_button.setEnabled(True)
            self._update_buttons()
            return
        callback()

    def _ssh(self, script, callback, timeout=120000, live=False, failed=None):
        self._run('ssh', [*SSH_SHARED, '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
                          '-o', 'ConnectTimeout=5', self.window.frame_host, 'bash', '-s'],
                  callback, data=script, timeout=timeout, live=live, failed=failed)

    def check(self):
        if self.frame_installed:
            self._pair_companion()
            return
        if self.frame_done and self.pc_target:
            # Both: the Frame is done; trying again redoes only the PC companion.
            self.update_pc()
            return
        self.ready = False
        self.clean_install.setEnabled(True)
        self.progress.setValue(0)
        self.install_phase = 'readiness'
        self.log.clear()
        if not self.update_tag:
            self.release_tag = None
        if not self.frame_target:
            self._prepare_bundle()
            return
        self._step(1, 'Checking the Frame connection…')
        self._ssh("set -e; test \"$(id -un)\" = steamos; test -S \"/run/user/$(id -u)/bus\"; echo 'SSH and Frame user session ready.'\n",
                  self._check_installed if self.reinstall else self._prepare_bundle, timeout=15000)

    def _check_installed(self):
        """A reinstall: what the Frame has now (read-only), before anything is copied to it."""
        self._step(1, 'Checking the FrameWork installed on the Frame…')
        self._ssh(REINSTALL_CHECK, self._prepare_bundle, timeout=20000)

    def _prepare_bundle(self):
        if self.release_tag:
            self._download_release()
            return
        # A first install, or the same version again: the newest release, or the one this app brings
        # along when GitHub has no newer one (or cannot be reached).
        self._step(self.progress.value(), 'Finding the latest GitHub release…')
        self._run(sys.executable, [str(HERE / 'frame_install.py'), '--latest',
                                   getattr(self.window, 'update_channel', 'stable')],
                  self._latest_found, timeout=90000, failed=self._latest_failed, quiet=True)

    def _latest_failed(self, _code):
        self._latest_found()
        return True

    def _latest_found(self):
        tag = None
        try:
            tag = json.loads(self._last_process_output).get('tag')
        except (ValueError, AttributeError):
            pass
        carried = INSTALL_BUNDLE.is_file()
        if version_tuple(tag) and (newer_release(tag) or not carried):
            self.release_tag = tag
            self._download_release()
        elif carried:
            self.carried, self.bundle = True, INSTALL_BUNDLE
            self.release_tag = 'v' + SOURCE_VERSION
            self.log.appendPlainText(f'Using FrameWork {SOURCE_VERSION} included with this PC App.')
            self._copy_bundle()
        else:
            self._done('No FrameWork release could be found. Check the internet connection and try again.')
            self.check_button.show()
            self.check_button.setEnabled(True)

    def _download_release(self):
        common.STATE_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
        if self.workdir:
            shutil.rmtree(self.workdir, ignore_errors=True)
        self.workdir = Path(tempfile.mkdtemp(prefix='framework-update-', dir=common.STATE_DIR))
        self.bundle = self.workdir / 'frame-install.tar.gz'
        self.install_phase = 'download'
        self._step(2 if self.frame_target else 1, 'Downloading FrameWork ' + self.release_tag + '…')
        self._run(sys.executable, [str(HERE / 'frame_install.py'), '--download', self.release_tag, str(self.workdir),
                                   *sorted(self.targets)],
                  self._copy_bundle if self.frame_target else self._pc_ready, timeout=600000, live=True)

    def _copy_bundle(self):
        self.install_phase = 'readiness'
        self.archive_uploaded = True
        self._step(3, 'Copying FrameWork to the Frame…')
        self._run('scp', ['-q', *SSH_SHARED, '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
                          '-o', 'ConnectTimeout=5', str(self.bundle),
                          self.window.frame_host + ':' + self.archive], self._remote_preflight)

    def _remote_preflight(self):
        self._step(4, 'Checking Steam access and the Frame’s build tools…')
        self._ssh(preflight_script(self.archive), self._ready, failed=self._preflight_failed)

    def _preflight_failed(self, code):
        if code != DEBUG_FORWARDS_PASSWORD_NEEDED:
            return False
        password, accepted = QInputDialog.getText(
            self, 'Frame password', 'Enter your Frame user password to turn off SteamOS’s network debugger forwards.',
            QLineEdit.EchoMode.Password)
        if accepted and password:
            try:
                script = preflight_script(self.archive, password=password)
            except ValueError as exc:
                self._done(str(exc))
            else:
                self._step(4, 'Closing the SteamOS debugger forwards and checking readiness…')
                self._ssh(script, self._ready)
                return True
        else:
            self._done('Readiness paused. Check again when you are ready to enter the Frame password.')
        self.check_button.show()
        self.check_button.setEnabled(True)
        return True

    def _ready(self):
        self.ready = True
        if self.one_step:
            self.install()
            return
        self._done('The Frame is ready. Review the results above, then choose Reinstall on Frame.' if self.reinstall
                   else 'Frame readiness passed. Review the results, then install.')
        self.check_button.setEnabled(True)
        self._update_buttons()

    def _pc_ready(self):
        self.update_pc()

    def install(self):
        if not (self.ready and self.developer_mode.isChecked()):
            return
        self.install_phase = 'install'
        self.ready = False
        clean = self.reinstall and self.clean_install.isChecked()
        self.clean_install.setEnabled(False)
        self._step(5, ('Reinstalling FrameWork on the Frame (clean)…' if clean else 'Reinstalling FrameWork on the Frame…')
                   if self.reinstall else 'Installing FrameWork on the Frame…')
        password = self.frame_password.text()
        self.frame_password.clear()
        try:
            script = installation_script(self.archive, clean=clean, password=password)
        except ValueError as exc:
            self._done(str(exc))
            self.check_button.setEnabled(True)
            return
        self._ssh(script, self._installed, timeout=360000, live=True)

    def _installed(self):
        self.archive_uploaded = False
        self.frame_installed = True
        self.window.refresh_theme()
        self.window.refresh_status()
        if self.release_tag:
            if not self.carried:
                self.window.latest_release = self.release_tag
            self.window._update_installed_target('frame', self.release_tag)
        self._pair_companion()

    def _pair_companion(self):
        if not common.PAIRING_FILE.is_file():
            self._done('FrameWork installed, but PC pairing data is missing. Reinstall the PC app.')
            self.check_button.show()
            self.check_button.setEnabled(True)
            return
        self.install_phase = 'pairing'
        self._step(6, 'Pairing the Frame with this PC…')
        self._run('ssh', [*SSH_SHARED, '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
                          '-o', 'ConnectTimeout=5', self.window.frame_host,
                          'install -d -m 700 ~/.config/framework'], self._upload_pairing)

    def _upload_pairing(self):
        self._run('scp', ['-q', *SSH_SHARED, '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
                          '-o', 'ConnectTimeout=5', str(common.PAIRING_FILE),
                          self.window.frame_host + ':.config/framework/pc_companion.json'],
                  self._secure_pairing)

    def _secure_pairing(self):
        self._run('ssh', [*SSH_SHARED, '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
                          '-o', 'ConnectTimeout=5', self.window.frame_host,
                          'chmod 600 ~/.config/framework/pc_companion.json'], self._paired)

    def _paired(self):
        self.frame_installed = False
        self.frame_done = True
        if self.pc_target:
            self.update_pc()
            return
        self.install_phase = 'done'
        self.progress.setValue(self.progress.maximum())
        self.progress.setFormat('Done')
        self.check_button.hide()
        self.close_button.setText('Done')
        version = (' ' + self.release_tag.lstrip('v')) if self.release_tag else ''
        self._done(f'FrameWork{version} is running on the Frame. SteamVR did not need restarting; open the '
                   'panel with the FrameWork button.' if self.update_tag else
                   f'FrameWork{version} is reinstalled and running on the Frame, and paired with this PC.'
                   if self.reinstall else 'FrameWork installed and PC companion paired.')

    def update_pc(self):
        appimage = self.workdir / PC_APPIMAGE if self.workdir else None
        source = self.workdir / 'source/pc/install-pc.sh' if self.workdir else None
        setup = self.workdir / PC_WINDOWS_SETUP if self.workdir else None
        if hostos.WINDOWS and setup and setup.is_file():
            # Installs beside the running version, which keeps running until Restart FrameWork.
            command, args = str(setup), ['/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/UPDATE=1']
            env = {}
        elif appimage and appimage.is_file():
            command, args = str(appimage), ['--install', '--defer-restart']
            env = {'APPIMAGE_EXTRACT_AND_RUN': '1'}
        elif source and source.is_file():
            command, args = 'bash', [str(source)]
            env = {'FRAMEWORK_PC_DEFER_RESTART': '1'}
        else:
            self._done('The PC installer is unavailable in this GitHub release. Try again.')
            self.check_button.show()
            self.check_button.setEnabled(True)
            return
        self.install_phase = 'pc'
        self._step(2 + self.pc_offset, 'Installing the PC app…')
        self._run(command, args, self._pc_installed, timeout=300000, env_vars=env, live=True)

    def _pc_installed(self):
        if self.workdir:
            shutil.rmtree(self.workdir, ignore_errors=True)
            self.workdir = None
        self.install_phase = 'restart'
        self.check_button.hide()
        # The update is complete; the new version starts when the user restarts FrameWork PC (this
        # one keeps running until then). Restarting ends the companion's SteamVR connection, which
        # can take a running PC game with it (VR Link), so it is never done unasked.
        frame = self._frame_summary()
        self.progress.setValue(self.progress.maximum())
        steamvr = ((getattr(self.window, 'status', None) or {}).get('steamvr') or {}).get('running')
        self._done(frame + 'PC App ' + (self.release_tag.lstrip('v') + ' ' if self.release_tag else '') +
                   'installed. Choose Restart FrameWork to start it; its window opens again in a few seconds. '
                   'Until then this version keeps running.' +
                   (' SteamVR is running on this PC: restarting can interrupt a PC game streaming to the Frame.'
                    if steamvr else ''))
        self.close_button.setText('Later')
        self.restart_button.show()
        self.restart_button.setEnabled(True)
        if hasattr(self.window, 'pc_update_installed'):
            self.window.pc_update_installed(self.release_tag)

    def _frame_summary(self):
        if not self.frame_done:
            return ''
        version = (' ' + self.release_tag.lstrip('v')) if self.release_tag else ''
        return f'FrameWork{version} is running on the Frame. '

    def connect_frame(self):
        self.reject()
        self.window.show_connect()

    def restart_application(self):
        self.restart_button.setEnabled(False)
        problem = restart_framework_pc()
        if problem:
            self.restart_button.show()
            self.restart_button.setEnabled(True)
            self._done('Could not restart FrameWork PC: ' + problem)
            return
        self._done('Restarting FrameWork PC…')
        QApplication.instance().quit()

    def reject(self):
        self.ticker.stop()
        if self.process:
            self.process.kill()
            self.process = None
        if self.workdir:
            shutil.rmtree(self.workdir, ignore_errors=True)
            self.workdir = None
        if self.archive_uploaded:
            QProcess.startDetached('ssh', [*SSH_SHARED, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=5',
                                           self.window.frame_host, 'rm', '-f', self.archive])
            self.archive_uploaded = False
        super().reject()


def restart_framework_pc():
    """Restarts the PC companion service and its window (which opens again), two seconds from now
    so this process can end first. Returns why it could not, or ''."""
    if hostos.WINDOWS:
        # The updated version starts, asks this one to quit and restarts the companion.
        request_reopen()
        return hostos.start_installed_version()
    try:
        request_reopen()
        unit = 'framework-pc-update-restart-' + uuid.uuid4().hex[:12]
        result = subprocess.run(['systemd-run', '--user', '--collect', '--on-active=2s',
                                 '--unit=' + unit, '/usr/bin/systemctl', '--user', 'restart',
                                 'framework-pc.service', 'framework-pc-gui.service'],
                                capture_output=True, text=True, timeout=8, check=False)
        if result.returncode:
            raise RuntimeError(result.stderr.strip() or 'Could not schedule the restart')
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
        return str(exc)[:180]
    return ''
