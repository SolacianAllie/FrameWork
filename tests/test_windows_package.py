"""The Windows installer's parts that can be checked anywhere: the staged app folder against what
install-pc.sh installs on Linux, the install layout, the installer's helper steps, the icon and the
Inno Setup script. CI builds, installs and uninstalls the real setup program on Windows
(tools/windows/smoke-test.ps1)."""
import contextlib
import io
import json
import os
import re
import struct
import subprocess
import sys
import tarfile
import tempfile
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for folder in (ROOT / 'pc', ROOT / 'tools'):
    sys.path.insert(0, str(folder))
import build_windows  # noqa: E402
import hostos  # noqa: E402
import screensctl  # noqa: E402
import windows_setup  # noqa: E402

ISS = (ROOT / 'tools/windows/framework-pc.iss').read_text('utf-8')


def install_pc_files(base):
    """What install-pc.sh puts in its app folder, run against a scratch home."""
    bin_dir = base / 'bin'
    bin_dir.mkdir()
    (bin_dir / 'systemctl').write_text('#!/bin/sh\n[ "$*" = "is-active --quiet ufw" ] && exit 1\nexit 0\n')
    (bin_dir / 'systemctl').chmod(0o755)
    bundle = base / 'runtime-bundle'
    (bundle / 'bin').mkdir(parents=True)
    (bundle / 'bin/python3').symlink_to(sys.executable)
    (bundle / 'runtime-id').write_text('test-runtime\n')
    env = dict(os.environ, HOME=str(base), XDG_DATA_HOME=str(base / 'data'), XDG_CONFIG_HOME=str(base / 'config'),
               FRAMEWORK_PC_RUNTIME_BUNDLE=str(bundle), FRAMEWORK_PC_DEFER_RESTART='1', FRAMEWORK_PC_BUILD_SCREENS='0',
               PATH=str(bin_dir) + os.pathsep + os.environ.get('PATH', ''))
    done = subprocess.run(['bash', str(ROOT / 'pc/install-pc.sh')], env=env, capture_output=True, text=True,
                          timeout=60, check=False)
    assert done.returncode == 0, done.stdout + done.stderr
    return base / 'data/framework-pc'


def files(folder, skip=()):
    return {str(path.relative_to(folder)) for path in folder.rglob('*')
            if path.is_file() and '__pycache__' not in path.parts and not str(path.relative_to(folder)).startswith(skip)}


class StagedAppTests(unittest.TestCase):
    def test_the_windows_app_folder_holds_what_linux_installs(self):
        with tempfile.TemporaryDirectory() as linux_home, tempfile.TemporaryDirectory() as windows:
            linux = install_pc_files(Path(linux_home))
            staged = build_windows.stage_app(Path(windows) / 'app', '9.9.9-beta.1', 'test-runtime')
            # Linux only: the runtime marker, the bundled runtime and the Monitors helper.
            linux_files = files(linux, skip=('runtime/', 'native/')) - {'appimage-runtime', 'install.lock'}
            # The licence is LICENSE.txt on Windows, so Notepad opens it; About reads either.
            windows_only = {'windows_setup.py', 'windows-install.json', 'LICENSE.txt'}
            self.assertEqual(files(staged) - windows_only, linux_files - {'LICENSE'})
            for name in linux_files - {'frame-install.tar.gz', 'LICENSE'}:
                self.assertEqual((staged / name).read_bytes(), (linux / name).read_bytes(), name)
            with tarfile.open(staged / 'frame-install.tar.gz') as archive:
                names = set(archive.getnames())
            self.assertIn('install.sh', names)
            self.assertIn('modules/dock_folders/main_ui.js', names)
            self.assertFalse([name for name in names if '__pycache__' in name or name.endswith('.pyc')])
            self.assertEqual(hostos.windows_install(staged), None, 'not inside ROOT/versions/<version>/app')
            # The installer runs its helper as `python -I`, from the app folder alone.
            helper = subprocess.run([sys.executable, '-I', str(staged / 'windows_setup.py'), 'cleanup'],
                                    capture_output=True, text=True, timeout=30, check=False)
            self.assertEqual((helper.returncode, helper.stderr.strip()),
                             (2, 'windows_setup.py runs from an installed FrameWork PC only'))

    def test_the_monitors_helper_build(self):
        qt = Path('/qt')
        command = build_windows.screens_command(qt, Path('/cache/openvr_api.lib'), Path('/app/native/framework_screens.exe'),
                                                Path('/objects'))
        self.assertEqual(command[0], 'cl')
        source = Path(next(part for part in command if part.endswith('framework_screens.cpp')))
        self.assertTrue(source.is_file())
        includes = [Path(part[2:]) for part in command if part.startswith('/I')]
        self.assertTrue((includes[0] / 'openvr.h').is_file())
        self.assertEqual(includes[1:], [qt / 'include', *(qt / 'include' / name for name in ('QtCore', 'QtGui', 'QtSvg', 'QtNetwork'))])
        linked = command[command.index('/link'):]
        for name in ('Qt6Core.lib', 'Qt6Gui.lib', 'Qt6Svg.lib', 'Qt6Network.lib', 'd3d11.lib', 'dxgi.lib', 'user32.lib'):
            self.assertIn(name, linked)
        self.assertIn('/SUBSYSTEM:WINDOWS', linked, 'no console window')
        # The helper finds its input files where install-screens-input.sh puts them on Linux.
        self.assertIn('"/input-r18/actions.json"', (ROOT / 'pc/native/framework_screens.cpp').read_text('utf-8'))
        for pin in (build_windows.OPENVR_LIB, build_windows.OPENVR_DLL, *build_windows.QT_SDK):
            self.assertRegex(pin[1], '^[0-9a-f]{64}$')
            self.assertTrue(pin[2].startswith('https://'))

    def test_installed_paths_fit_windows_path_limit(self):
        with tempfile.TemporaryDirectory() as folder:
            stage = Path(folder)
            build_windows.stage_app(stage / 'app', '9.9.9-beta.1', 'test-runtime')
            deep = stage / 'runtime/Lib/site-packages/PySide6'
            deep.mkdir(parents=True)
            (deep / 'QtCore.pyd').write_bytes(b'')
            paths = set(build_windows.installed_paths(stage, '9.9.9-beta.1'))
            self.assertIn('runtimes\\' + build_windows.RUNTIME_ID + '\\Lib\\site-packages\\PySide6\\QtCore.pyd', paths)
            self.assertIn('versions\\9.9.9-beta.1\\app\\framework_gui.py', paths)
            with contextlib.redirect_stdout(io.StringIO()):
                build_windows.check_path_lengths(stage, '9.9.9-beta.1')
                (deep / ('x' * 120)).write_bytes(b'')
                with self.assertRaises(SystemExit) as failed:
                    build_windows.check_path_lengths(stage, '9.9.9-beta.1')
            self.assertIn('x' * 120, str(failed.exception))
        # The setup refuses install folders longer than the build allowed for.
        self.assertIn("'/DMaxRoot=' + str(MAX_ROOT)", (ROOT / 'tools/build_windows.py').read_text())
        self.assertIn('Result := RootTooLong;', ISS)

    def test_versions_and_the_icon(self):
        self.assertEqual(build_windows.numeric_version('1.1.1-beta.7'), '1.1.1.7')
        self.assertEqual(build_windows.numeric_version('1.1.4-RC.1'), '1.1.4.1')
        self.assertEqual(build_windows.numeric_version('1.2.0'), '1.2.0.65535')
        png = b'\x89PNG\r\n\x1a\nxx'
        icon = build_windows.ico([(16, png), (256, png)])
        self.assertEqual(struct.unpack('<HHH', icon[:6]), (0, 1, 2))
        first = struct.unpack('<BBBBHHII', icon[6:22])
        second = struct.unpack('<BBBBHHII', icon[22:38])
        self.assertEqual((first[0], second[0]), (16, 0), '256 pixels is written as 0')
        self.assertEqual(icon[first[7]:first[7] + first[6]], png)
        self.assertEqual(icon[second[7]:], png)


class FakeWindows:
    """The HKCU Run values and the processes windows_setup.py sees."""
    def __init__(self):
        self.run, self.running, self.stopped = {}, [], []

    def run_entry(self, name):
        return self.run.get(name)

    def set_run_entry(self, name, value):
        if value is None:
            self.run.pop(name, None)
        else:
            self.run[name] = value

    def processes(self):
        return [(pid, 'pythonw.exe') for pid, _image, _command in self.running]

    def image(self, pid):
        return next(image for p, image, _command in self.running if p == pid)

    def command(self, pid):
        return next(command for p, _image, command in self.running if p == pid)

    def stop_under(self, root):
        self.stopped.append(root)


class InstallLayoutTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix='FrameWork PC '))
        self.addCleanup(__import__('shutil').rmtree, self.root, True)

    def version(self, version, runtime='rt-1'):
        app = self.root / 'versions' / version / 'app'
        app.mkdir(parents=True)
        (app / hostos.INSTALL_MARKER).write_text(json.dumps({'version': version, 'runtime': runtime}))
        (self.root / 'runtimes' / runtime).mkdir(parents=True, exist_ok=True)
        return hostos.windows_install(app)

    def test_an_install_knows_its_runtime_and_root(self):
        install = self.version('1.2.0-beta.1')
        self.assertEqual(install['root'], self.root)
        self.assertEqual(install['python'], self.root / 'runtimes/rt-1/python.exe')
        line = hostos.install_command(install, 'framework_gui.py', '--login')
        self.assertTrue(line.startswith('"' + str(self.root / 'runtimes/rt-1/pythonw.exe') + '" -I "'), line)
        self.assertTrue(line.endswith('framework_gui.py" --login'), line)
        broken = self.root / 'versions/x/app'
        broken.mkdir(parents=True)
        for marker in ('{', '[]', '{"version": "../x", "runtime": "rt"}', '{"version": "x"}',
                       '{"version": "y", "runtime": "rt"}'):
            (broken / hostos.INSTALL_MARKER).write_text(marker)
            self.assertIsNone(hostos.windows_install(broken), marker)

    def test_register_makes_the_version_current_and_keeps_the_users_login_choice(self):
        system = FakeWindows()
        old = self.version('1.2.0-beta.1', 'rt-1')
        windows_setup.register(old, 'off', system)
        self.assertIn('framework_pc.py', system.run[hostos.RUN_COMPANION])
        self.assertNotIn(hostos.RUN_TRAY, system.run)
        self.assertEqual(hostos.current_install(self.root)['version'], '1.2.0-beta.1')
        system.run[hostos.RUN_TRAY] = hostos.install_command(old, 'framework_gui.py', '--login')  # Start on Login
        new = self.version('1.2.0-beta.2', 'rt-2')
        windows_setup.register(new, 'keep', system)
        self.assertIn(str(new['app']), system.run[hostos.RUN_TRAY], 'kept, and pointed at the new version')
        self.assertIn('rt-2', system.run[hostos.RUN_COMPANION])
        self.assertEqual(hostos.current_install(self.root)['version'], '1.2.0-beta.2')
        self.assertFalse((self.root / 'versions/1.2.0-beta.1').exists(), 'nothing ran the old version')
        self.assertFalse((self.root / 'runtimes/rt-1').exists())
        windows_setup.register(new, 'off', system)
        self.assertNotIn(hostos.RUN_TRAY, system.run)

    def test_a_running_version_is_left_until_it_has_stopped(self):
        system = FakeWindows()
        old = self.version('1.2.0-beta.1', 'rt-1')
        new = self.version('1.2.0-beta.2', 'rt-2')
        system.running = [(41, str(old['pythonw']), [str(old['pythonw']), '-I', str(old['app'] / 'framework_gui.py')])]
        windows_setup.cleanup(new, system)
        self.assertTrue(old['app'].is_dir())
        self.assertTrue((self.root / 'runtimes/rt-1').is_dir())
        system.running = []
        windows_setup.cleanup(new, system)
        self.assertFalse((self.root / 'versions/1.2.0-beta.1').exists())

    def test_uninstall_stops_it_and_removes_the_sign_in_entries(self):
        system = FakeWindows()
        install = self.version('1.2.0')
        windows_setup.register(install, 'on', system)
        native = install['app'] / 'native'
        native.mkdir()
        (native / 'framework_screens.exe').write_text('fake')
        steam = self.root / 'Steam/config'
        steam.mkdir(parents=True)
        (self.root / 'framework_screens.vrmanifest').write_text('{}')
        (steam / 'appconfig.json').write_text(json.dumps({'manifest_paths': [str(self.root / 'framework_screens.vrmanifest'), 'x']}))
        ran = []
        with unittest.mock.patch.object(hostos, 'WINDOWS', True):
            windows_setup.uninstall(install, system, run=lambda command, **_: ran.append(command), steam_config=steam)
        self.assertEqual((system.run, system.stopped), ({}, [self.root]))
        self.assertEqual(ran, [[str(native / 'framework_screens.exe'), '--detach-virtual']], 'after the helper stopped')
        self.assertEqual(json.loads((steam / 'appconfig.json').read_text())['manifest_paths'], ['x'])
        self.assertFalse((self.root / 'framework_screens.vrmanifest').exists())
        self.assertIsNone(hostos.current_install(self.root))


class InnoScriptTests(unittest.TestCase):
    def define(self, name):
        return re.search(rf'^#define {name} "([^"]*)"', ISS, re.M).group(1)

    def test_names_match_the_app(self):
        self.assertEqual(self.define('RunTray'), hostos.RUN_TRAY)
        self.assertEqual(self.define('RunCompanion'), hostos.RUN_COMPANION)
        from pc_gui.tray import APP_ID
        self.assertEqual(self.define('AppId'), APP_ID)
        self.assertEqual(self.define('CompanionPort'), '47621')
        self.assertIn('OutputBaseFilename=' + Path(build_windows.SETUP).stem, ISS)
        # The layout hostos.windows_install() reads: ROOT\versions\<version>\app, ROOT\runtimes\<id>.
        self.assertIn(r'#define AppDir "{app}\versions\" + AppVersion + "\app"', ISS)
        self.assertIn(r'#define Runtime "{app}\runtimes\" + RuntimeId', ISS)
        self.assertIn('Name: "{autoprograms}\\{#AppName}"', ISS)

    def test_every_define_the_script_needs_is_passed_by_the_build(self):
        needed = {'AppVersion', 'NumericVersion', 'RuntimeId', 'MaxRoot', 'StageDir', 'OutputDir'}
        used = set(re.findall(r'\{#(\w+)\}', ISS)) | set(re.findall(r'" \+ (\w+)', ISS))
        defined = set(re.findall(r'^#define (\w+)', ISS, re.M))
        self.assertEqual(used - defined, needed)
        source = (ROOT / 'tools/build_windows.py').read_text()
        for name in needed:
            self.assertIn(f"'/D{name}=' +", source)

    def test_helper_steps_exist(self):
        for step in re.findall(r'windows_setup\.py"" (\w+)', ISS) + re.findall(r"RunHelper\('(\w+)'\)", ISS):
            self.assertIn(step, ('register', 'uninstall', 'cleanup'))
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                windows_setup.main(['register', '--login', 'sometimes'])
            self.assertEqual(windows_setup.main(['cleanup']), 2, 'only from an installed copy')

    def test_the_silent_update_never_asks_for_administrator_approval(self):
        self.assertIn('Result := not IsAppUpdate and not FirewallRuleExists;', ISS)
        self.assertIn('Check: ShowFirewallTask', ISS)
        self.assertIn('Flags: postinstall nowait skipifsilent', ISS)
        self.assertIn('Result := not IsAppUpdate and not VddInstalled;', ISS)
        task = next(line for line in ISS.splitlines() if line.startswith('Name: virtualmonitors;'))
        self.assertIn('Flags: unchecked; Check: ShowVddTask', task)

    def test_code_comments_hold_no_braces(self):
        # Pascal's { } comments do not nest: a constant such as {app} in one ends it early.
        for number, line in enumerate(ISS.split('[Code]', 1)[1].splitlines(), 1):
            comment = line.strip()
            if comment.startswith('{'):
                self.assertNotIn('{', comment[1:comment.index('}')] if '}' in comment else comment[1:], f'[Code] line {number}')

    def test_virtual_monitor_support(self):
        install = (ROOT / 'tools/windows/install-vdd.ps1').read_text('utf-8')
        modes = [tuple(map(int, pair)) for pair in re.findall(r'@\((\d+), (\d+)\)', install.split('$modes =', 1)[1].split('\n', 1)[0])]
        self.assertEqual(modes, [tuple(mode) for mode in screensctl.VIRTUAL_MODES], 'the sizes Monitors offers')
        # What the helper looks for (screens_windows_display.hpp) is what the scripts install and remove.
        helper = (ROOT / 'pc/native/screens_windows_display.hpp').read_text('utf-8')
        self.assertIn('MTTVirtualDisplayPipe', helper)
        for script in ('install-vdd.ps1', 'remove-vdd.ps1'):
            text = (ROOT / 'tools/windows' / script).read_text('utf-8')
            self.assertIn(r"'Root\MttVDD'", text, script)
            self.assertIn(r"'HKLM:\SOFTWARE\FrameWork PC\VirtualMonitors'", text, script)
            self.assertIn("RunPowerShellElevated('" + script, ISS)
        self.assertIn(r'#define VddRecord "SOFTWARE\FrameWork PC\VirtualMonitors"', ISS)
        self.assertIn('$store.Remove($trusted)', install, 'the publisher is trusted only while the driver installs')
        self.assertIn("'--detach-virtual-all'", ISS)
        source = (ROOT / 'pc/native/framework_screens.cpp').read_text('utf-8')
        self.assertIn('"--detach-virtual-all"', source)
        self.assertIn('"--detach-virtual"', source)
        for pin in (build_windows.VDD_DRIVER, build_windows.VDD_LICENSE, build_windows.NEFCON, build_windows.NEFCON_LICENSE):
            self.assertRegex(pin[1], '^[0-9a-f]{64}$')


if __name__ == '__main__':
    unittest.main()
