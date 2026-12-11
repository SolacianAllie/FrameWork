"""FrameWork PC's tray: a light process that stays running (framework-pc-gui.service).

The window, with its Qt WebEngine views, runs as a child process (framework_gui.py --window) that
ends when it is closed, which gives its memory back; the tray starts it again when asked. This
module loads no web engine. One socket per user (framework-pc-gui-<uid>) keeps FrameWork PC to one
copy: 'show' opens the window, 'quit' ends FrameWork PC. The window has a socket of its own (the
same name plus '-window') through which the tray brings it forward or asks it to quit.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from PySide6.QtCore import QFileSystemWatcher, QObject, QProcess, QTimer, QUrl
from PySide6.QtGui import QIcon
from PySide6.QtNetwork import (QLocalServer, QLocalSocket, QNetworkAccessManager, QNetworkReply,
                               QNetworkRequest)
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon
import hostos
from . import common
from .common import ICON, PORT, take_reopen
from .saved_theme import install_icon, saved_theme

GUI = Path(__file__).resolve().parent.parent / 'framework_gui.py'
APP_ID = 'FrameWork.PCCompanion'  # the Start menu shortcut's, so the taskbar shows FrameWork's icon
# The window's exit status for "end FrameWork PC": Keep Running in the Tray is off, or there is no
# tray to keep running in. Any other exit leaves the tray running.
QUIT_ALL = 43
STATUS_MS = 10000


def socket_name():
    # FRAMEWORK_PC_SOCKET lets a copy run from the source tree beside the installed one.
    return os.environ.get('FRAMEWORK_PC_SOCKET') or f'framework-pc-gui-{hostos.user_tag()}'


def window_socket_name():
    return socket_name() + '-window'


def send(name, message, wait_ms=500):
    """Sends one message to a FrameWork PC socket; False if nothing answers."""
    socket = QLocalSocket()
    socket.connectToServer(name)
    if not socket.waitForConnected(wait_ms):
        return False
    socket.write(message)
    socket.flush()
    socket.waitForBytesWritten(500)
    return True


def take_over(name, seconds=10):
    """Asks the FrameWork PC that is running (an older version, after an update) to quit, and
    waits until its socket is free."""
    if not send(name, b'quit'):
        return
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        probe = QLocalSocket()
        probe.connectToServer(name)
        if not probe.waitForConnected(100):
            return
        probe.abort()
        time.sleep(0.1)


def show_running(name, wait_ms=500):
    """Asks the running FrameWork PC to show its window; False if none answers."""
    return send(name, b'show', wait_ms)


def start_tray_service(name, seconds=15):
    """Starts framework-pc-gui.service and shows its window; False if it is not installed or
    does not answer, and this process becomes the tray itself."""
    if not hostos.pc_gui_installed() or not shutil.which('systemctl'):
        return False
    try:
        if subprocess.run(['systemctl', '--user', 'start', hostos.PC_GUI_UNIT],
                          capture_output=True, timeout=20, check=False).returncode:
            return False
    except (OSError, subprocess.TimeoutExpired):
        return False
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if show_running(name, 250):
            return True
        time.sleep(0.25)
    return False


def status_label(data):
    """The tray's one line for a PC service /status reply."""
    state = ((data or {}).get('capture') or {}).get('state')
    if state == 'stuck':
        return 'Capture needs recovery'
    return 'Desktop streaming' if state == 'streaming' else 'Ready'


def window_command(in_tray, reopened=False, minimized=False):
    """The child process that shows the window."""
    arguments = ['-I'] if sys.flags.isolated else []
    arguments += [str(GUI), '--window']
    if in_tray:
        arguments.append('--in-tray')
    if reopened:
        arguments.append('--reopened')
    if minimized:
        arguments.append('--minimized')
    return sys.executable, arguments


class Tray(QObject):
    def __init__(self, server):
        super().__init__()
        self.server = server
        self.window = None
        self.network = QNetworkAccessManager(self)
        self.busy = False
        self.icon = None
        self.status_action = None
        if QSystemTrayIcon.isSystemTrayAvailable():
            self._build()
        server.newConnection.connect(self._connections)
        # The window saves the icon in the Frame's theme colours; follow it. os.replace swaps the
        # file, so watch its folder.
        self.watcher = QFileSystemWatcher([str(ICON.parent)], self)
        self.watcher.directoryChanged.connect(self._icon_changed)
        self._icon_stamp = self._stamp()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh_status)
        if self.icon:
            self.timer.start(STATUS_MS)
            self.refresh_status()

    def _build(self):
        self.icon = QSystemTrayIcon(QIcon(str(ICON)), self)
        self.menu = QMenu()
        self.status_action = self.menu.addAction('FrameWork PC: connecting')
        self.status_action.setEnabled(False)
        self.menu.addSeparator()
        self.menu.addAction('Open FrameWork', self.open_window)
        self.menu.addAction('Restart Steam + SteamVR', self.confirm_repair)
        self.menu.addSeparator()
        self.menu.addAction('Quit FrameWork PC', self.quit_all)
        self.icon.setContextMenu(self.menu)
        self.icon.activated.connect(lambda reason: self.open_window() if reason in
                                    (QSystemTrayIcon.ActivationReason.Trigger,
                                     QSystemTrayIcon.ActivationReason.DoubleClick) else None)
        self.icon.setToolTip('FrameWork PC App')
        self.icon.show()

    # The window process.
    def window_running(self):
        return self.window is not None and self.window.state() != QProcess.ProcessState.NotRunning

    def open_window(self, reopened=False, minimized=False):
        if self.window_running():
            # While it is starting its socket may not answer yet; it shows itself when ready.
            send(window_socket_name(), b'show')
            return
        process = QProcess(self)
        process.setProcessChannelMode(QProcess.ProcessChannelMode.ForwardedChannels)
        program, arguments = window_command(bool(self.icon and self.icon.isVisible()), reopened, minimized)
        process.setProgram(program)
        process.setArguments(arguments)
        process.finished.connect(lambda code, _status: self._window_finished(process, code))
        process.errorOccurred.connect(lambda error: self._window_failed(process, error))
        self.window = process
        process.start()

    def _window_finished(self, process, code):
        if process is not self.window:
            return
        self.window = None
        process.deleteLater()
        # Without a tray icon nothing could bring the window back: end with it.
        if code == QUIT_ALL or not self.icon:
            QApplication.instance().quit()

    def _window_failed(self, process, error):
        if error == QProcess.ProcessError.FailedToStart and process is self.window:
            self.window = None
            process.deleteLater()
            self._set_status('the window could not start')
            if not self.icon:
                QApplication.instance().quit()

    def quit_all(self):
        window = self.window
        if self.window_running():
            send(window_socket_name(), b'quit')
            if not window.waitForFinished(3000):
                window.kill()
                window.waitForFinished(1000)
        QApplication.instance().quit()

    def _connections(self):
        while self.server.hasPendingConnections():
            client = self.server.nextPendingConnection()

            def received(socket=client):
                message = bytes(socket.readAll())
                socket.disconnectFromServer()
                if message == b'quit':
                    self.quit_all()
                else:
                    self.open_window()
            if client.bytesAvailable():
                received()
            else:
                client.readyRead.connect(received)

    # The icon.
    def _stamp(self):
        try:
            stat = ICON.stat()
            return stat.st_mtime_ns, stat.st_size
        except OSError:
            return None

    def _icon_changed(self, _path=None):
        stamp = self._stamp()
        if stamp and stamp != self._icon_stamp:
            self._icon_stamp = stamp
            icon = QIcon(str(ICON))
            QApplication.instance().setWindowIcon(icon)
            if self.icon:
                self.icon.setIcon(icon)

    # The PC companion service.
    def _set_status(self, label):
        if self.status_action:
            self.status_action.setText('FrameWork PC: ' + label)
            self.icon.setToolTip('FrameWork PC App · ' + label)

    def _request(self, method, path, payload=None, callback=None):
        try:
            token = common.TOKEN_FILE.read_text('utf-8').strip()
            if len(token) < 20:
                raise ValueError
        except (OSError, ValueError):
            self._set_status('service unavailable')
            return False
        request = QNetworkRequest(QUrl(f'http://127.0.0.1:{PORT}{path}'))
        request.setRawHeader(b'Authorization', ('Bearer ' + token).encode())
        request.setHeader(QNetworkRequest.KnownHeaders.ContentTypeHeader, 'application/json')
        request.setTransferTimeout(5000)
        reply = (self.network.get(request) if method == 'GET'
                 else self.network.post(request, json.dumps(payload).encode()))
        reply.finished.connect(lambda: self._reply(reply, callback))
        return True

    def _reply(self, reply, callback):
        try:
            if reply.error() != QNetworkReply.NetworkError.NoError:
                raise ValueError
            data = json.loads(bytes(reply.readAll()))
            if not isinstance(data, dict) or data.get('error'):
                raise ValueError
            self._set_status(status_label(data))
            if callback:
                callback(data)
        except ValueError:
            self._set_status('service unavailable')
        finally:
            self.busy = False
            reply.deleteLater()

    def refresh_status(self):
        if not self.busy:
            self.busy = self._request('GET', '/status')

    def confirm_repair(self):
        answer = QMessageBox.question(None, 'Restart Steam and SteamVR?',
                                      'FrameWork will close and restart Steam and SteamVR on this PC. '
                                      'Running Steam games and streams may be interrupted. Continue?',
                                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                      QMessageBox.StandardButton.No)
        if answer == QMessageBox.StandardButton.Yes:
            self._request('POST', '/repair', {'confirm': True},
                          lambda data: self.icon and self.icon.showMessage(
                              'FrameWork PC', str((data.get('repair') or {}).get('message') or 'Restarting Steam…')))


def restore_icon():
    """The icon in the saved theme's colours: an update leaves it as drawn."""
    saved = saved_theme()
    try:
        if saved:
            install_icon(saved[1])
    except (OSError, ValueError) as exc:
        print('Could not update the FrameWork icon:', exc, file=sys.stderr)


def replaced_companion(replace):
    """Windows: the companion runs from this version. After an update (`replace`) the old one is
    restarted from here and the versions nothing runs any more are removed a little later."""
    try:
        if not replace:
            hostos.ensure_companion()
            return
        hostos.restart_companion()
    except (OSError, subprocess.SubprocessError, RuntimeError):
        return
    if hostos.windows_install() is not None:
        setup = GUI.with_name('windows_setup.py')
        QTimer.singleShot(8000, lambda: hostos.start_detached([sys.executable, '-I', str(setup), 'cleanup']))


def application():
    app = QApplication(sys.argv[:1])
    app.setApplicationName('FrameWork PC')
    app.setDesktopFileName('org.framework.PCCompanion')
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(QIcon(str(ICON)))
    if hostos.WINDOWS:
        import winproc
        winproc.set_app_id(APP_ID)
    return app


def run(argv):
    """The tray process (framework_gui.py without --window). Returns the exit status."""
    parser = argparse.ArgumentParser(description='FrameWork PC companion tray')
    parser.add_argument('--tray', action='store_true', help='start hidden in the system tray')
    parser.add_argument('--login', action='store_true', help='started at sign-in (Windows; systemd sets '
                        'FRAMEWORK_PC_TRAY_SERVICE): Start Minimized decides whether the window opens')
    parser.add_argument('--replace', action='store_true', help='take over from the running version (Windows, '
                        'after an update): it quits, and the companion restarts from this version')
    args = parser.parse_args(argv)
    return main(application(), args.tray, login=args.login, replace=args.replace)


def main(app, tray_start, login=False, replace=False):
    server = QLocalServer(app)
    name = socket_name()
    if replace:
        take_over(name)
    if hostos.WINDOWS:
        replaced_companion(replace)
    if not server.listen(name):
        if show_running(name):
            return 0
        QLocalServer.removeServer(name)
        if not server.listen(name):
            raise RuntimeError('Cannot start the FrameWork GUI socket')
    service_start = login or os.environ.get('FRAMEWORK_PC_TRAY_SERVICE') == '1'
    if not tray_start and not service_start:
        # Opened from the app menu with nothing running: start the tray service with its window
        # open, so the tray outlives this launch as usual.
        server.close()
        if start_tray_service(name):
            return 0
        QLocalServer.removeServer(name)
        if not server.listen(name):
            raise RuntimeError('Cannot start the FrameWork GUI socket')
    restore_icon()
    app.setWindowIcon(QIcon(str(ICON)))
    tray = Tray(server)
    # Manual launches and restarts requested by the updater bring the window forward.
    reopened = take_reopen()
    if reopened or not tray_start:
        tray.open_window(reopened)
    elif service_start:
        minimized = common.read_settings()['start_minimized']
        if not minimized or not tray.icon:
            tray.open_window(minimized=minimized)
    elif not tray.icon:
        tray.open_window()
    app.aboutToQuit.connect(lambda: tray.window.kill() if tray.window_running() else None)
    return app.exec()
