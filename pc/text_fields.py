"""Text fields on this PC (Linux): while this PC's keyboard is the Frame's (Keyboard to Frame), a text
field focused here, say clicked with a controller on the streamed desktop, opens the Frame's keyboard
typing on the PC (Type on PC). The Frame hears of it through its keyboard long poll
(key_passthrough.py: `field` counts the text fields focused).

Focus is read from the accessibility bus (AT-SPI), as a screen reader reads it. Apps report to it only
while it is switched on (org.a11y.Status IsEnabled), so it is switched on while this watches and back
off afterwards when it was off before (a marker in the state folder remembers that, so a companion
stopped mid-watch switches it back off when it starts again). KDE (Qt) apps, GTK apps and Firefox-based
browsers report; Chromium, Electron and Steam's own windows only when started with accessibility on.

The listener is its own process under the system Python (`python3 -I text_fields.py --listen`), which
has GObject's AT-SPI bindings when the companion's runtime may not: one line `field <role>` per text
field focused, or `missing` without the bindings (its warnings go nowhere: the bus logs plenty). It quits
when its standard input closes (the companion gone).

Standard library only (the listener: GObject's Atspi)."""
import subprocess
import sys
import threading
from pathlib import Path

SYSTEM_PYTHON = '/usr/bin/python3'
STATUS = ('org.a11y.Bus', '/org/a11y/bus', 'org.a11y.Status', 'IsEnabled')
MARKER = 'accessibility_switched_on'   # in the state folder while this has the bus switched on
STOP_SECONDS = 2


class TextFields:
    def __init__(self, state, on_field, run=subprocess.run, popen=subprocess.Popen, python=SYSTEM_PYTHON):
        self.marker = Path(state) / MARKER
        self.on_field, self.run, self.popen, self.python = on_field, run, popen, python
        self.lock = threading.Lock()
        self.proc = None
        self.reason = ''
        if self.marker.exists():  # left switched on by a companion that stopped mid-watch
            self._restore()

    def public(self):
        return {'watching': self.proc is not None, 'reason': self.reason}

    def want(self, on):
        """Watches while `on` (the keyboard is the Frame's and the Frame listens)."""
        with self.lock:
            if on and self.proc is None and not self.reason:
                self._start()
            elif not on:
                self.reason = ''  # tried again next time
                if self.proc is not None:
                    self._stop()

    def close(self):
        self.want(False)

    def _start(self):
        try:
            if self._enabled() is False:
                self._set_enabled(True)
                self.marker.write_text('1')
            self.proc = self.popen([self.python, '-I', str(Path(__file__).resolve()), '--listen'],
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        except (OSError, subprocess.SubprocessError, RuntimeError) as exc:
            self.reason = f'Text fields are not watched: {exc}'[:200]
            self._restore()
            return
        threading.Thread(target=self._read, args=(self.proc,), daemon=True).start()

    def _read(self, proc):
        missing = False
        for line in proc.stdout:
            if line.startswith('field'):
                self.on_field()
            missing = missing or line.startswith('missing')
        with self.lock:
            if self.proc is proc:  # it ended by itself: not started again until the keyboard comes back
                self.proc = None
                self.reason = ('Opening the keyboard from a text field needs python-gobject and at-spi2-core'
                               if missing else 'The text field watcher stopped')
                self._restore()

    def _stop(self):
        proc, self.proc = self.proc, None
        try:
            proc.stdin.close()   # the listener quits when its input closes
            proc.wait(STOP_SECONDS)
        except (OSError, subprocess.TimeoutExpired):
            proc.kill()
        self._restore()

    def _restore(self):
        if self.marker.exists():
            try:
                self._set_enabled(False)
            except (OSError, subprocess.SubprocessError, RuntimeError):
                return  # tried again when the companion next starts
            self.marker.unlink(missing_ok=True)

    def _enabled(self):
        out = self._busctl('get-property', *STATUS).strip()
        return {'b true': True, 'b false': False}.get(out)

    def _set_enabled(self, on):
        self._busctl('set-property', *STATUS, 'b', 'true' if on else 'false')

    def _busctl(self, *args):
        result = self.run(['busctl', '--user', *args], capture_output=True, text=True, timeout=3)
        if result.returncode:
            raise RuntimeError((result.stderr or '').strip()[:200] or 'the accessibility bus did not answer')
        return result.stdout


def is_text_field(states, state_type):
    """Focused, editable and not read-only: a field typed into (an entry, a password, a document)."""
    return states.contains(state_type.EDITABLE) and not states.contains(state_type.READ_ONLY)


def listen():
    try:
        import gi
        gi.require_version('Atspi', '2.0')
        from gi.repository import Atspi, GLib
    except (ImportError, ValueError):
        print('missing', flush=True)
        return

    def focused(event):
        if not event.detail1:
            return
        try:
            if is_text_field(event.source.get_state_set(), Atspi.StateType):
                print('field', event.source.get_role_name(), flush=True)
        except (GLib.Error, AttributeError):
            pass  # the field went away meanwhile

    listener = Atspi.EventListener.new(focused)
    listener.register('object:state-changed:focused')
    loop = GLib.MainLoop()
    GLib.io_add_watch(GLib.IOChannel.unix_new(sys.stdin.fileno()), GLib.PRIORITY_DEFAULT,
                      GLib.IOCondition.IN | GLib.IOCondition.HUP | GLib.IOCondition.ERR, lambda *_: loop.quit())
    loop.run()


if __name__ == '__main__' and sys.argv[1:] == ['--listen']:
    listen()
