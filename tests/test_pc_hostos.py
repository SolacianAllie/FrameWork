"""What differs between PCs: where Steam is, this PC's certificate, and Windows' processes and Steam."""
import json
import os
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pc'))
import hostos  # noqa: E402
import selfsigned  # noqa: E402


class Folder(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name).resolve()


class SteamPlaces(Folder):
    @unittest.skipIf(hostos.WINDOWS, 'the places on Linux')
    def test_steam_is_found_where_each_distribution_puts_it(self):
        with patch.dict(os.environ):
            os.environ.pop('FRAMEWORK_PC_STEAM', None)
            self.assertEqual(hostos.steam_root(self.home), self.home / '.local/share/Steam')
            flatpak = self.home / '.var/app/com.valvesoftware.Steam/.local/share/Steam'
            (flatpak / 'steamapps').mkdir(parents=True)
            self.assertEqual(hostos.steam_root(self.home), flatpak)
            debian = self.home / '.steam/debian-installation'
            (debian / 'steamapps').mkdir(parents=True)
            (self.home / '.steam/root').symlink_to(debian)
            self.assertEqual(hostos.steam_root(self.home), debian)
            (self.home / '.local/share/Steam/steamapps').mkdir(parents=True)
            self.assertEqual(hostos.steam_root(self.home), self.home / '.local/share/Steam')

    def test_steamvr_may_be_in_another_library(self):
        steam, other = self.home / 'Steam', self.home / 'Games' / 'Library'
        (steam / 'steamapps').mkdir(parents=True)
        self.assertEqual(hostos.steam_libraries(steam), [steam])
        (steam / 'steamapps/libraryfolders.vdf').write_text(
            '"libraryfolders"\n{\n"0" { "path" %s }\n"1" { "path" %s }\n}' %
            (json.dumps(str(steam)), json.dumps(str(other))))
        self.assertEqual(hostos.steam_libraries(steam), [steam, other])
        self.assertEqual(hostos.steamvr_runtime(steam), steam / 'steamapps/common/SteamVR')
        (other / 'steamapps/common/SteamVR').mkdir(parents=True)
        self.assertEqual(hostos.steamvr_runtime(steam), other / 'steamapps/common/SteamVR')

    def test_openvr_paths_takes_only_lists_of_text(self):
        (self.home / 'openvr').mkdir()
        file = self.home / 'openvr/openvrpaths.vrpath'
        with patch.dict(os.environ, {'XDG_CONFIG_HOME': str(self.home), 'LOCALAPPDATA': str(self.home)}):
            self.assertEqual(hostos.openvr_paths(), {})
            file.write_text(json.dumps({'runtime': ['/vr', 5], 'config': 'no', 'log': ['x']}))
            self.assertEqual(hostos.openvr_paths(), {'runtime': ['/vr']})
            file.write_text('[]')
            self.assertEqual(hostos.openvr_paths(), {})


class Certificate(Folder):
    def test_it_serves_tls_and_verifies_against_itself(self):
        cert, key = self.home / 'c.pem', self.home / 'k.pem'
        for path, text in zip((cert, key), selfsigned.generate()):
            path.write_text(text)
        server = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        server.load_cert_chain(str(cert), str(key))
        client = ssl.create_default_context(cafile=str(cert))
        client.check_hostname = False
        ours, theirs = socket.socketpair()
        done = []

        def accept():
            with server.wrap_socket(theirs, server_side=True) as stream:
                done.append(stream.recv(5))
        thread = threading.Thread(target=accept)
        thread.start()
        with client.wrap_socket(ours) as stream:
            self.assertEqual(dict(pair for (pair,) in stream.getpeercert()['subject']), {'commonName': 'FrameWork PC'})
            stream.sendall(b'hello')
            thread.join(5)
        self.assertEqual(done, [b'hello'])
        # Every one is different, and its numbers stay well-formed (a leading zero byte now and then).
        seen = {selfsigned.generate()[0] for _ in range(40)}
        self.assertEqual(len(seen), 40)
        for text in seen:
            cert.write_text(text)
            ssl.create_default_context(cafile=str(cert))


class FakeWindows:
    """winproc's answers for a PC with Steam on C: and a game library on D: (written the local way)."""

    def __init__(self, home):
        self.steam, self.library = home / 'Steam', home / 'Library'
        self.images = {}
        self.registered = {}
        self.closed = []
        self.arguments = {}

    def module(self):
        fake = types.ModuleType('winproc')
        fake.processes = lambda: [(pid, Path(path).name) for pid, path in self.images.items()]
        fake.image = lambda pid: str(self.images.get(pid, ''))
        fake.command = lambda pid: self.arguments.get(pid, [])
        fake.alive = lambda pid: pid in self.images
        fake.registry = lambda key, name: self.registered.get((key, name))
        fake.registry_keys = lambda key: [k.rsplit('\\', 1)[1] for k, name in self.registered
                                          if name == 'Running' and k.startswith(key + '\\')]
        fake.documents = lambda: None
        fake.close_windows = lambda pids: self.closed.extend(pids)
        return fake


class SteamOnWindows(Folder):
    def setUp(self):
        super().setUp()
        self.pc = FakeWindows(self.home)
        apps = self.pc.library / 'steamapps'
        (apps / 'common/Great Game').mkdir(parents=True)
        (apps / 'common/SteamVR').mkdir()
        (apps / 'appmanifest_440.acf').write_text('"AppState"\n{ "name" "Great Game"\n"installdir" "Great Game" }')
        (apps / 'appmanifest_666.acf').write_text('"AppState"\n{ "name" "Bad"\n"installdir" "..\\\\..\\\\Windows" }')
        (self.pc.steam / 'steamapps').mkdir(parents=True)
        (self.pc.steam / 'steamapps/libraryfolders.vdf').write_text('"path" ' + json.dumps(str(self.pc.library)))
        self.pc.images = {10: self.pc.steam / 'steam.exe', 11: self.pc.steam / 'bin/cef/steamwebhelper.exe',
                          12: apps / 'common/SteamVR/bin/win64/vrserver.exe', 20: apps / 'common/Great Game/game.exe',
                          21: apps / 'common/Great Game/bin/crash.exe', 30: self.home / 'Other/steam.exe',
                          31: self.home / 'SteamOther/x.exe'}
        saved = {name: sys.modules.pop(name, None) for name in ('winproc', 'steam_windows')}

        def restore():
            for name, module in saved.items():
                sys.modules.pop(name, None)
                if module is not None:
                    sys.modules[name] = module
        self.addCleanup(restore)
        sys.modules['winproc'] = self.pc.module()
        with patch.dict(os.environ, {'FRAMEWORK_PC_STEAM': str(self.pc.steam)}):
            import steam_windows
        self.steam = steam_windows

    def test_steam_and_steamvr_but_no_game_is_closed_for_a_restart(self):
        self.assertEqual(self.steam.steam_pids(), [10])
        self.assertTrue(self.steam.steamvr_up())
        self.assertEqual(sorted(self.steam.steam_related()[0]), [10, 11, 12])

    def test_steamvr_runtime_is_distinct_from_its_monitor_window_and_capture_helper(self):
        runtime = self.pc.images.pop(12).parent
        self.pc.images[13] = runtime / 'vrmonitor.exe'
        self.pc.images[14] = self.home / 'framework_screens.exe'
        self.assertFalse(self.steam.steamvr_up())
        self.pc.images[15] = runtime / 'VRCompositor.EXE'
        self.assertTrue(self.steam.steamvr_up())

    def test_up_means_signed_in(self):
        key = r'Software\Valve\Steam\ActiveProcess'
        self.assertFalse(self.steam.steam_up())
        self.pc.registered[key, 'pid'] = 10
        self.assertFalse(self.steam.steam_up())
        self.pc.registered[key, 'ActiveUser'] = 123
        self.assertTrue(self.steam.steam_up())
        self.pc.registered[key, 'pid'] = 999
        self.assertFalse(self.steam.steam_up())

    def test_steam_starts_again_with_the_flags_it_had(self):
        remembered = self.home / 'args.json'
        self.assertEqual(self.steam.steam_args(remembered=remembered), [])
        self.pc.arguments[10] = ['steam.exe', '-silent', 'steam://open', '-vrlinkforceenable']
        self.assertEqual(self.steam.steam_args(remembered=remembered), ['-silent', '-vrlinkforceenable'])
        del self.pc.images[10]
        self.assertEqual(self.steam.steam_args(remembered=remembered), ['-silent', '-vrlinkforceenable'])

    def test_games_are_steams_own_list_with_processes_in_their_folder(self):
        for app, running in ((440, 1), (250820, 1), (570, 1), (666, 1), (730, 0)):
            self.pc.registered['Software\\Valve\\Steam\\Apps\\%d' % app, 'Running'] = running
        games = self.steam.running_games()
        self.assertEqual(games, [{'app_id': 440, 'scope': 'app-steam-app440-20.scope', 'name': 'Great Game'}])
        # The form the Frame checks for a game's identity.
        import framework_pc
        self.assertTrue(framework_pc.GAME_SCOPE.fullmatch(games[0]['scope']))

    def test_a_game_is_asked_to_close_before_it_is_ended(self):
        naps = []

        def sleep(seconds):
            naps.append(seconds)
            if len(naps) == 2:
                for pid in (20, 21):
                    del self.pc.images[pid]
        with patch('os.kill') as kill, patch.object(self.steam.threading, 'Thread') as thread:
            self.steam.stop_game(440, sleep)
            self.assertEqual(sorted(self.pc.closed), [20, 21])
            thread.call_args.kwargs['target']()
            kill.assert_not_called()
            self.assertEqual(len(naps), 2)
            self.pc.images.update({20: self.pc.library / 'steamapps/common/Great Game/game.exe'})
            self.steam.stop_game(440, Mock())
            thread.call_args.kwargs['target']()
            kill.assert_called_once_with(20, 15)


@unittest.skipUnless(hostos.WINDOWS, 'Windows')
class RealWindows(Folder):
    def test_processes_registry_and_connections(self):
        import winproc
        me = os.getpid()
        self.assertIn(me, [pid for pid, _name in winproc.processes()])
        self.assertTrue(os.path.samefile(winproc.image(me), sys.executable) or
                        Path(winproc.image(me)).name.lower() == 'python.exe')
        self.assertTrue(winproc.alive(me))
        child = subprocess.Popen([sys.executable, '-c', 'input()', 'a b', 'ü'], stdin=subprocess.PIPE)
        self.assertEqual(winproc.command(child.pid)[-2:], ['a b', 'ü'])
        child.communicate(b'\n')
        self.assertFalse(winproc.alive(child.pid))
        self.assertTrue(Path(winproc.documents()).is_absolute())
        self.assertIsNone(winproc.registry('Software\\None\\Such', 'x'))
        with socket.create_server(('127.0.0.1', 0)) as server:
            with socket.create_connection(server.getsockname()[:2]):
                self.assertIn(server.getsockname()[1], winproc.established_ports(2))
        winproc.established_ports(23)
        winproc.close_windows([])

    def test_the_companion_service_answers(self):
        import time
        import urllib.request
        with socket.create_server(('127.0.0.1', 0)) as free:
            port = free.getsockname()[1]
        env = {**os.environ, 'XDG_CONFIG_HOME': str(self.home), 'FRAMEWORK_PC_PORT': str(port)}
        service = subprocess.Popen([sys.executable, '-I', str(ROOT / 'pc/framework_pc.py')], env=env)
        self.addCleanup(service.wait)
        self.addCleanup(service.kill)
        token = self.home / 'framework-pc/token'
        for _ in range(100):
            try:
                request = urllib.request.Request(f'http://127.0.0.1:{port}/status', headers={
                    'Authorization': 'Bearer ' + token.read_text().strip()})
                with urllib.request.urlopen(request, timeout=5) as reply:
                    status = json.load(reply)
                break
            except OSError:
                time.sleep(.1)
        self.assertEqual(status['platform'], 'windows')
        self.assertEqual(status['games'], [])
        self.assertTrue((self.home / 'framework-pc/tls.crt').is_file())


if __name__ == '__main__':
    unittest.main()
