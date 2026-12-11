"""Copy to PC: the Frame's screenshots and recordings follow to the paired PC.

Each kind has its folder on the Frame and its route on the PC companion (pc/framework_pc.py, POST
/screenshots and /recordings), which keeps the files in that folder of its FrameWork root. A copier
sends every file the PC has not had yet, oldest first: when one is made (`nudge`) and otherwise
every few minutes while some are left, so files made while the PC was away follow once it is back.
A file still being written (changed in the last few seconds, or the recording being made) is left
for the next pass. The names sent are remembered in a small JSON list beside the settings.

Recordings are large, so each goes in pieces (CHUNK bytes): the PC says how much of a file it
already has, and a copy cut off (the PC away, Wi-Fi gone) carries on where it stopped."""
import asyncio
import os
import re
import time
from pathlib import Path
from . import storage

RETRY_SECONDS = 300    # the PC was unreachable: try again this much later (or at the next file)
IDLE_SECONDS = 1800    # between passes while nothing new is made


def pending(folder, sent, pattern, settled, busy='', max_size=None, now=None):
    """The files in `folder` matching `pattern` and not yet sent, oldest first: none changed in the
    last `settled` seconds, none named `busy`, and none empty or (given `max_size`) larger."""
    now = time.time() if now is None else now
    try:
        entries = list(os.scandir(folder))
    except OSError:
        return []
    files = []
    for entry in entries:
        try:
            if not pattern.match(entry.name) or entry.name in sent or entry.name == busy or \
                    not entry.is_file(follow_symlinks=False):
                continue
            info = entry.stat(follow_symlinks=False)
        except OSError:
            continue
        if 0 < info.st_size <= (max_size or info.st_size) and now - info.st_mtime >= settled:
            files.append((info.st_mtime, entry.name))
    return [name for _mtime, name in sorted(files)]


class Copier:
    """Sends one kind of file. `settings()` gives (folder or None, Copy to PC on, the name of a file
    still being made or ''); `companion` is the service's PC connection."""
    ROUTE = ''
    PATTERN = re.compile(r'(?!)')
    MAX_REMEMBERED = 2000
    SETTLED_SECONDS = 2
    MAX_FILE = None
    PER_PASS = None       # at most this many a pass (then another pass at once)

    def __init__(self, companion, state_path, settings):
        self.companion = companion
        self.state_path = Path(state_path)
        self.settings = settings
        self.wake = asyncio.Event()
        names = storage.read_json(self.state_path, [], list)
        self.sent = [name for name in names if isinstance(name, str)][-self.MAX_REMEMBERED:]
        self.last_error = ''
        self.sending, self.progress = '', 0.0

    def nudge(self):
        """A file was just made."""
        self.wake.set()

    def status(self):
        return {'sending': self.sending, 'progress': round(self.progress, 3), 'error': self.last_error}

    def pending(self, folder, busy=''):
        names = pending(folder, set(self.sent), self.PATTERN, self.SETTLED_SECONDS, busy, self.MAX_FILE)
        return names[:self.PER_PASS] if self.PER_PASS else names

    def send(self, folder, name):
        raise NotImplementedError

    def _save(self):
        try:
            storage.write_json(self.state_path, self.sent[-self.MAX_REMEMBERED:])
        except OSError:
            pass

    async def copy_pending(self):
        """Sends what is waiting; False when the PC could not be reached (try later)."""
        while True:
            folder, on, busy = self.settings()
            if not on or not folder or not self.companion.paired():
                return True
            names = await asyncio.to_thread(self.pending, folder, busy)
            for name in names:
                self.sending, self.progress = name, 0.0
                try:
                    await asyncio.to_thread(self.send, folder, name)
                except (ConnectionError, LookupError, OSError) as exc:
                    self.last_error = str(exc)[:160]
                    return False
                except ValueError as exc:
                    self.last_error = str(exc)[:160]  # the PC refused it: skipped rather than retried forever
                finally:
                    self.sending = ''
                self.sent.append(name)
                await asyncio.to_thread(self._save)
            self.last_error = ''
            if not self.PER_PASS or len(names) < self.PER_PASS:
                return True

    async def run(self, stop):
        while not stop.is_set():
            reachable = await self.copy_pending()
            self.wake.clear()
            waiters = [asyncio.create_task(self.wake.wait()), asyncio.create_task(stop.wait())]
            try:
                await asyncio.wait(waiters, timeout=IDLE_SECONDS if reachable else RETRY_SECONDS,
                                   return_when=asyncio.FIRST_COMPLETED)
            finally:
                for waiter in waiters:
                    waiter.cancel()
            await asyncio.sleep(self.SETTLED_SECONDS + 1)  # a file just made finishes being written


class ScreenshotCopier(Copier):
    """Screenshots (framework/input_worker.py saves them), each sent whole."""
    ROUTE = '/screenshots'
    PATTERN = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._ -]{0,118}\.(png|jpg|jpeg)$', re.IGNORECASE)
    MAX_REMEMBERED = 4000
    MAX_FILE = 64 * 1024 * 1024
    PER_PASS = 25

    def send(self, folder, name):
        self.companion.send_file(self.ROUTE, name, (Path(folder) / name).read_bytes())


class RecordingCopier(Copier):
    """Recordings (framework/recorder.py), sent in pieces from wherever the PC's copy ends."""
    ROUTE = '/recordings'
    PATTERN = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._ -]{0,118}\.(mp4|mkv)$', re.IGNORECASE)
    SETTLED_SECONDS = 5
    CHUNK = 8 * 1024 * 1024

    def send(self, folder, name):
        path = Path(folder) / name
        total = path.stat().st_size
        extra = lambda offset: {'X-FrameWork-Offset': str(offset), 'X-FrameWork-Total': str(total)}
        reply = self.companion.send_file(self.ROUTE, name, b'', extra(0))
        with open(path, 'rb') as source:
            while not reply.get('done'):
                have = int(reply.get('have', 0))
                if not 0 <= have <= total:
                    raise ValueError('The PC lost track of the recording')
                self.progress = have / total
                source.seek(have)
                reply = self.companion.send_file(self.ROUTE, name, source.read(self.CHUNK), extra(have))
                if int(reply.get('have', 0)) <= have and not reply.get('done'):
                    raise ValueError('The PC did not take the recording')
        self.progress = 1.0
