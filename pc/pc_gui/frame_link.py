"""FrameLink: one long-lived connection to the Frame's control service, for every request the app makes.

A single `ssh` runs `frameworkctl.py rpc --stream` on the Frame and carries the requests as lines of
JSON, many at a time (framework/desktop_rpc.py `stream`). A request then costs no SSH process here and
no Python process on the Frame. It also needs nothing from SSH but a connection: sharing one through
ControlMaster, which the one-shot requests relied on, does not exist on Windows.

The link opens with the first request, closes after a while without any, and opens again when needed.
A Frame whose FrameWork is too old to know `--stream` is asked one request at a time, as before.
"""
import itertools
import json
import time
from PySide6.QtCore import QObject, QProcess, QTimer
from .common import FRAME_RPC_COMMAND, SSH_KEY, SSH_SHARED

SSH_FAILED = 255      # ssh's own exit code: the Frame could not be reached
FAILED = -1           # no answer in time, or no longer wanted
OLD_FRAME = 2         # argparse's exit code: that frameworkctl.py does not know --stream
# A connection of its own, so that one the Frame left (asleep, out of range) is noticed within seconds.
STREAM_OPTIONS = ('-o', 'ControlPath=none', '-o', 'ServerAliveInterval=5', '-o', 'ServerAliveCountMax=2')
MAX_REPLY = 8 * 1024 * 1024


class Request:
    def __init__(self, number, body, done):
        self.number, self.body, self.done = number, body, done
        self.sent = False     # whether it went down the stream
        self.single = None    # its own ssh, on an old Frame
        self.timer = None


class FrameLink(QObject):
    PROGRAM = 'ssh'
    IDLE_MS = 90000       # shorter than the Frame's own (desktop_rpc.STREAM_IDLE)
    OLD_SECONDS = 300     # how long a Frame stays known as old before --stream is tried again

    def __init__(self, parent=None):
        super().__init__(parent)
        self.host = ''
        self.process, self.ready, self.buffer = None, False, bytearray()
        self.requests, self.numbers = {}, itertools.count(1)
        self.old = {}
        self.idle = QTimer(self)
        self.idle.setSingleShot(True)
        self.idle.timeout.connect(self._close_idle)

    def call(self, host, body, done, timeout=20000):
        """Sends one request; `done(code, reply)` follows, later and once: code 0 with the Frame's
        reply, or SSH_FAILED (not reached), another exit code (reached, but its control service did
        not answer) or FAILED, with None. Returns a number `cancel` takes."""
        if host != self.host:
            self._drop(FAILED)
            self.host = host
        request = Request(next(self.numbers), body, done)
        self.requests[request.number] = request
        request.timer = QTimer(self)
        request.timer.setSingleShot(True)
        request.timer.timeout.connect(lambda: self._timed_out(request))
        request.timer.start(timeout)
        self.idle.stop()
        # (Not now: a program that cannot be started fails within start() on Windows.)
        QTimer.singleShot(0, lambda: self._start(request))
        return request.number

    def _start(self, request):
        if request.number not in self.requests or request.sent or request.single is not None:
            return
        if time.monotonic() - self.old.get(self.host, -1e9) < self.OLD_SECONDS:
            self._ask_alone(request)
        elif self.process is None:
            self._open()
        elif self.ready:
            self._send(request)

    def cancel(self, number):
        """The answer is not wanted any more (the request itself may still take effect)."""
        self._take(self.requests.get(number))

    def updated(self, host):
        """FrameWork on this Frame was just updated: it may know --stream now."""
        self.old.pop(host, None)

    def stop(self):
        """The app is closing."""
        for request in list(self.requests.values()):
            self._take(request)
        self._end_process()

    # ---- the stream -------------------------------------------------------------------------
    def _ssh(self, command, options):
        process = QProcess(self)
        process.setProgram(self.PROGRAM)
        process.setArguments([*options, '-T', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
                              '-o', 'ConnectTimeout=3', '-o', 'ConnectionAttempts=1', self.host, command])
        process.setStandardErrorFile(QProcess.nullDevice())
        return process

    def _open(self):
        process = self.process = self._ssh(FRAME_RPC_COMMAND + ' --stream', [*SSH_KEY, *STREAM_OPTIONS])
        self.ready, self.buffer = False, bytearray()
        process.readyReadStandardOutput.connect(lambda: self._read(process))
        process.finished.connect(lambda code, status: self._ended(
            process, code if status == QProcess.ExitStatus.NormalExit else SSH_FAILED))
        process.errorOccurred.connect(lambda error: self._ended(process, FAILED)
                                      if error == QProcess.ProcessError.FailedToStart else None)
        process.start()

    def _send(self, request):
        request.sent = True
        self.process.write(json.dumps({'seq': request.number, 'request': request.body}).encode() + b'\n')

    def _read(self, process):
        if process is not self.process:
            return
        self.buffer += bytes(process.readAllStandardOutput())
        *lines, rest = self.buffer.split(b'\n')
        self.buffer = bytearray(rest)
        if len(rest) > MAX_REPLY:
            self._drop(FAILED)
            return
        for line in lines:
            try:
                message = json.loads(line)
            except ValueError:
                continue  # (not ours: a login script that prints)
            if not isinstance(message, dict):
                continue
            if message.get('ready') == 1 and not self.ready:
                self.ready = True
                for request in list(self.requests.values()):
                    if request.single is None and not request.sent:
                        self._send(request)
            elif message.get('seq') in self.requests:
                reply = message.get('reply')
                self._finish(self.requests[message['seq']], 0 if isinstance(reply, dict) else 1, reply)
            if process is not self.process:
                return

    def _ended(self, process, code):
        if process is not self.process:
            return
        was_ready = self.ready
        self._end_process()
        waiting = [request for request in self.requests.values() if request.single is None]
        if code == OLD_FRAME and not was_ready:
            self.old[self.host] = time.monotonic()
            for request in waiting:
                self._ask_alone(request)
            return
        for request in waiting:
            self._finish(request, SSH_FAILED if was_ready else code or 1)

    def _timed_out(self, request):
        connecting = request.single is None and not request.sent
        if connecting and len(self.requests) == 1:
            self._end_process()  # stuck; the next request starts over
        self._finish(request, SSH_FAILED if connecting else FAILED)

    # ---- one request on its own ssh, for an older Frame ---------------------------------------
    def _ask_alone(self, request):
        process = request.single = self._ssh(FRAME_RPC_COMMAND, SSH_SHARED)
        body = json.dumps(request.body).encode() + b'\n'
        process.started.connect(lambda: (process.write(body), process.closeWriteChannel()))

        def finished(code, status):
            if request.single is not process:
                return
            reply = None
            if status != QProcess.ExitStatus.NormalExit:
                code = FAILED
            elif code == 0:
                try:
                    raw = bytes(process.readAllStandardOutput())
                    reply = json.loads(raw) if len(raw) <= MAX_REPLY else None
                except ValueError:
                    pass
                code = 0 if isinstance(reply, dict) else 1
            self._finish(request, code, reply)
        process.finished.connect(finished)
        process.errorOccurred.connect(lambda error: self._finish(request, FAILED)
                                      if error == QProcess.ProcessError.FailedToStart else None)
        process.start()

    # ---- ends ---------------------------------------------------------------------------------
    def _take(self, request):
        """Off the list, with nothing of it left running; False when it was not on it."""
        if request is None or self.requests.pop(request.number, None) is None:
            return False
        request.timer.stop()
        request.timer.deleteLater()
        process, request.single = request.single, None
        if process is not None:
            process.blockSignals(True)
            process.kill()
            process.deleteLater()
        if not self.requests and self.process is not None:
            self.idle.start(self.IDLE_MS)
        return True

    def _finish(self, request, code, reply=None):
        if self._take(request):
            request.done(code, reply if code == 0 else None)

    def _drop(self, code):
        """Ends the connection; everything that waits on it ends with `code`, after this returns."""
        self._end_process()
        for request in list(self.requests.values()):
            if self._take(request):
                QTimer.singleShot(0, lambda request=request: request.done(code, None))

    def _close_idle(self):
        if not self.requests:
            self._end_process()

    def _end_process(self):
        process, self.process, self.ready = self.process, None, False
        self.idle.stop()
        if process is not None:
            process.blockSignals(True)
            process.closeWriteChannel()
            process.kill()
            process.waitForFinished(500)
            process.deleteLater()


def frame_link(window):
    link = getattr(window, '_frame_link', None)
    if link is None:
        link = window._frame_link = FrameLink(window)
    return link
