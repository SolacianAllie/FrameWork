"""Text fields on a Linux PC (pc/text_fields.py): while the PC's keyboard is the Frame's, a text field
focused on the PC opens the Frame's keyboard typing there. The accessibility bus is switched on only
while watching and back off afterwards when it was off (even after a companion stopped mid-watch);
a listener that cannot run says why and is not started over and over. Chromium-based apps (Steam, VS
Code, Electron apps) are started with accessibility by a login environment file kept while Keyboard to
Frame is allowed."""
import queue
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pc'))
import text_fields  # noqa: E402


class Lines:
    """A listener's output: lines given by the test, ended by close()."""

    def __init__(self):
        self.lines = queue.Queue()

    def __iter__(self):
        while (line := self.lines.get()) is not None:
            yield line

    def put(self, line):
        self.lines.put(line)

    def close(self):
        self.lines.put(None)


class FakeListener:
    def __init__(self, args, **kwargs):
        assert kwargs['stderr'] is subprocess.DEVNULL, 'its warnings must not fill a pipe'
        self.args, self.stdout, self.stdin = args, Lines(), self
        self.closed = False

    def close(self):  # its stdin: the listener quits
        self.closed = True
        self.stdout.close()

    def wait(self, timeout):
        return 0


class FakeBus:
    def __init__(self, enabled=False):
        self.enabled, self.calls, self.manager = enabled, [], None

    def __call__(self, args, **kwargs):
        assert args[1] == '--user' and kwargs.get('timeout')
        if args[0] == 'systemctl':  # the user manager's environment
            self.manager = args[2:]
            return subprocess.CompletedProcess(args, 0, '', '')
        assert args[0] == 'busctl'
        self.calls.append(args[2])
        if args[2] == 'set-property':
            self.enabled = args[-1] == 'true'
            return subprocess.CompletedProcess(args, 0, '', '')
        return subprocess.CompletedProcess(args, 0, f'b {str(self.enabled).lower()}\n', '')


class TextFieldsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.state = Path(tmp.name)
        self.bus, self.listeners = FakeBus(), []
        self.fields = threading.Semaphore(0)

    def popen(self, args, **kwargs):
        self.listeners.append(FakeListener(args, **kwargs))
        return self.listeners[-1]

    def watcher(self, login=None):
        return text_fields.TextFields(self.state, self.fields.release, run=self.bus, popen=self.popen,
                                      environment=self.state / 'environment.d/60-framework-accessibility.conf',
                                      login=lambda: {} if login is None else login)

    def settle(self, watch):
        for _ in range(200):  # the reader thread
            with watch.lock:
                if watch.proc is None:
                    return
            threading.Event().wait(0.005)

    def test_the_bus_is_on_only_while_watching(self):
        watch = self.watcher()
        watch.want(False)
        self.assertEqual((self.bus.calls, self.listeners), ([], []), 'nothing while the keyboard is the PC\'s')
        watch.want(True)
        self.assertTrue(self.bus.enabled)
        self.assertTrue((self.state / text_fields.MARKER).exists())
        listener = self.listeners[0]
        self.assertEqual(listener.args[-1], '--listen')
        self.assertEqual(listener.args[:2], [text_fields.SYSTEM_PYTHON, '-I'])
        watch.want(True)
        self.assertEqual(len(self.listeners), 1, 'one listener')
        listener.stdout.put('field text\n')
        listener.stdout.put('field entry\n')
        self.assertTrue(self.fields.acquire(timeout=2) and self.fields.acquire(timeout=2))
        watch.want(False)
        self.assertTrue(listener.closed)
        self.assertFalse(self.bus.enabled, 'back off as it was')
        self.assertFalse((self.state / text_fields.MARKER).exists())
        self.assertEqual(watch.public(), {'watching': False, 'reason': ''})

    def test_a_bus_the_user_switched_on_is_left_on(self):
        self.bus.enabled = True
        watch = self.watcher()
        watch.want(True)
        watch.want(False)
        self.assertTrue(self.bus.enabled)
        self.assertNotIn('set-property', self.bus.calls)

    def test_a_companion_stopped_mid_watch_switches_it_back_off_when_it_starts(self):
        self.watcher().want(True)  # never stopped
        self.assertTrue(self.bus.enabled)
        self.watcher()
        self.assertFalse(self.bus.enabled)
        self.assertFalse((self.state / text_fields.MARKER).exists())
        self.listeners[0].stdout.close()

    def test_a_listener_that_cannot_run_says_why_once(self):
        watch = self.watcher()
        watch.want(True)
        self.listeners[0].stdout.put('missing\n')
        self.listeners[0].stdout.close()
        self.settle(watch)
        self.assertIn('python-gobject', watch.public()['reason'])
        self.assertFalse(self.bus.enabled)
        watch.want(True)
        self.assertEqual(len(self.listeners), 1, 'not started over and over')
        watch.want(False)  # the keyboard back on the PC: tried again next time
        watch.want(True)
        self.assertEqual(len(self.listeners), 2)
        watch.close()

    def test_chromium_apps_start_with_accessibility_while_keyboard_to_frame_is_allowed(self):
        watch = self.watcher()
        conf = self.state / 'environment.d/60-framework-accessibility.conf'
        watch.chromium_apps(True)
        self.assertIn('ACCESSIBILITY_ENABLED=1\n', conf.read_text())
        self.assertEqual(self.bus.manager, ['set-environment', 'ACCESSIBILITY_ENABLED=1'], 'a lingering manager too')
        # Written this session: Steam and VS Code started before it, so they wait for the next login.
        self.assertEqual(watch.public()['reason'], text_fields.LOGIN_NOTE)
        self.assertEqual(self.watcher(login={'ACCESSIBILITY_ENABLED': '1'}).public()['reason'], '')
        watch.chromium_apps(True)  # kept as it is
        watch.chromium_apps(False)  # Keyboard to Frame switched off in the PC App: the file goes
        self.assertFalse(conf.exists())
        self.assertEqual(self.bus.manager, ['unset-environment', 'ACCESSIBILITY_ENABLED'])
        self.assertEqual(watch.public()['reason'], '')
        watch.chromium_apps(False)

    def test_the_desktop_shells_environment_is_what_apps_start_with(self):
        import os
        proc = self.state / 'proc'
        for pid, comm, environ in (('12', 'kwin_wayland', 'A=1\0'), ('40', 'plasmashell', 'ACCESSIBILITY_ENABLED=1\0B=x=y\0')):
            (proc / pid).mkdir(parents=True)
            (proc / pid / 'comm').write_text(comm + '\n')
            (proc / pid / 'environ').write_text(environ)
        (proc / 'self').mkdir()
        self.assertEqual(text_fields.desktop_environment(proc), {'ACCESSIBILITY_ENABLED': '1', 'B': 'x=y'})
        (proc / '40' / 'comm').write_text('other\n')
        self.assertEqual(text_fields.desktop_environment(proc), dict(os.environ), 'no shell: this process\'s own')

    def test_a_text_field_is_editable_and_not_read_only(self):
        class States:
            EDITABLE, READ_ONLY = 'editable', 'read-only'

        class Set:
            def __init__(self, *states):
                self.states = states

            def contains(self, state):
                return state in self.states
        self.assertTrue(text_fields.is_text_field(Set('editable'), States))
        self.assertFalse(text_fields.is_text_field(Set('editable', 'read-only'), States))
        self.assertFalse(text_fields.is_text_field(Set(), States))


if __name__ == '__main__':
    unittest.main()
