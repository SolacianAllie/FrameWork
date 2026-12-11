"""The guided PC update stages files before asking for a restart."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def runtime_bundle(base):
    """Use the Qt-enabled test interpreter through the installer's runtime bundle."""
    bundle = base / 'test-runtime'
    (bundle / 'bin').mkdir(parents=True)
    (bundle / 'bin/python3').symlink_to(sys.executable)
    (bundle / 'runtime-id').write_text('test-runtime\n')
    return str(bundle)


class PCInstallTests(unittest.TestCase):
    def test_deferred_update_does_not_restart_running_services(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            fake_bin = base / 'bin'
            fake_bin.mkdir()
            log = base / 'systemctl.log'
            systemctl = fake_bin / 'systemctl'
            systemctl.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$FRAMEWORK_TEST_SYSTEMCTL_LOG"\n'
                                 'if [ "$*" = "is-active --quiet ufw" ]; then exit 1; fi\n')
            systemctl.chmod(0o755)
            env = os.environ.copy()
            env.update({'HOME': str(base), 'XDG_DATA_HOME': str(base / 'data'),
                        'XDG_CONFIG_HOME': str(base / 'config'),
                        'FRAMEWORK_PC_RUNTIME_BUNDLE': runtime_bundle(base),
                        'FRAMEWORK_PC_DEFER_RESTART': '1',
                        'FRAMEWORK_PC_BUILD_SCREENS': '0',
                        'FRAMEWORK_TEST_SYSTEMCTL_LOG': str(log),
                        'PATH': str(fake_bin) + os.pathsep + env.get('PATH', '')})
            completed = subprocess.run(['bash', str(ROOT / 'pc/install-pc.sh')],
                                       cwd=ROOT, env=env, text=True, capture_output=True,
                                       timeout=30, check=False)
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            self.assertIn('Application Restart is required', completed.stdout)
            self.assertNotIn('restart', log.read_text())
            self.assertNotIn('stop', log.read_text())
            self.assertIn('--user enable framework-pc-gui.service', log.read_text())
            self.assertTrue((base / 'data/framework-pc/framework_gui.py').is_file())
            probe = base / 'data/framework-pc/screens_probe.py'
            self.assertEqual(probe.read_bytes(), (ROOT / 'pc/screens_probe.py').read_bytes())
            # The staged probe is independently runnable without connecting to a desktop.
            help_result = subprocess.run(['python3', str(probe), '--help'], env=env,
                                         text=True, capture_output=True, timeout=5)
            self.assertEqual(help_result.returncode, 0, help_result.stderr)
            self.assertIn('--json', help_result.stdout)
            ctl = base / 'data/framework-pc/screensctl.py'
            self.assertEqual(ctl.read_bytes(), (ROOT / 'pc/screensctl.py').read_bytes())
            self.assertFalse((base / 'data/framework-pc/screens_ui.py').exists())
            self.assertEqual((base / 'data/framework-pc/screen_docking.py').read_bytes(),
                             (ROOT / 'framework/screen_docking.py').read_bytes())
            self.assertFalse((base / 'config/framework-pc/screens.json').exists())
            self.assertFalse((base / 'data/framework-pc/native/framework_screens').exists())
            # The service runs `python3 -I`, which keeps the script's own folder off sys.path:
            # the staged companion must still import its sibling helpers (2026-11-17 crash loop).
            staged = base / 'data/framework-pc/framework_pc.py'
            loaded = subprocess.run(['python3', '-I', '-c', 'import runpy, sys; '
                                     'runpy.run_path(sys.argv[1], run_name="staged")', str(staged)],
                                    env=env, cwd=base, text=True, capture_output=True, timeout=30)
            self.assertEqual(loaded.returncode, 0, loaded.stderr)
            # The same for the GUI and its pc_gui package.
            gui = base / 'data/framework-pc/framework_gui.py'
            for part in (ROOT / 'pc/pc_gui').glob('*.py'):
                self.assertEqual((base / 'data/framework-pc/pc_gui' / part.name).read_bytes(), part.read_bytes())
            loaded = subprocess.run(['python3', '-I', '-c', 'import runpy, sys; '
                                     'runpy.run_path(sys.argv[1], run_name="staged")', str(gui)],
                                    env=env, cwd=base, text=True, capture_output=True, timeout=30)
            self.assertEqual(loaded.returncode, 0, loaded.stderr)

            # A disabled GUI unit stays disabled on update. The separate PC service stays enabled.
            log.write_text('')
            updated = subprocess.run(['bash', str(ROOT / 'pc/install-pc.sh')], cwd=ROOT, env=env,
                                     text=True, capture_output=True, timeout=30, check=False)
            self.assertEqual(updated.returncode, 0, updated.stdout + updated.stderr)
            self.assertIn('--user enable framework-pc.service', log.read_text())
            self.assertNotIn('--user enable framework-pc-gui.service', log.read_text())

    def test_a_failed_update_restores_the_installed_version(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            fake_bin = base / 'bin'
            fake_bin.mkdir()
            systemctl = fake_bin / 'systemctl'
            # daemon-reload fails when asked to: a late step, after every file has been replaced.
            systemctl.write_text('#!/bin/sh\nif [ "$*" = "is-active --quiet ufw" ]; then exit 1; fi\n'
                                 'if [ "$2" = "daemon-reload" ] && [ -e "$FRAMEWORK_TEST_FAIL" ]; then exit 3; fi\n')
            systemctl.chmod(0o755)
            env = os.environ.copy()
            env.update({'HOME': str(base), 'XDG_DATA_HOME': str(base / 'data'),
                        'XDG_CONFIG_HOME': str(base / 'config'), 'FRAMEWORK_PC_DEFER_RESTART': '1',
                        'FRAMEWORK_PC_RUNTIME_BUNDLE': runtime_bundle(base),
                        'FRAMEWORK_PC_BUILD_SCREENS': '0', 'FRAMEWORK_TEST_FAIL': str(base / 'fail'),
                        'PATH': str(fake_bin) + os.pathsep + env.get('PATH', '')})
            install = lambda: subprocess.run(['bash', str(ROOT / 'pc/install-pc.sh')], cwd=ROOT, env=env,
                                             text=True, capture_output=True, timeout=30, check=False)
            first = install()
            self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
            dest = base / 'data/framework-pc'
            unit = base / 'config/systemd/user/framework-pc-gui.service'
            launcher = base / 'data/applications/org.framework.PCCompanion.desktop'
            # The version "running now": marked so a restore is recognisable.
            (dest / 'framework_gui.py').write_text('# installed version\n')
            (dest / 'pc_gui/old_part.py').write_text('# a part only the installed version has\n')
            unit.write_text('[Unit]\n# installed unit\n')
            launcher.write_text('[Desktop Entry]\n# installed launcher\n')
            (base / 'fail').touch()
            failed = install()
            self.assertNotEqual(failed.returncode, 0)
            self.assertIn('restoring the version that was installed', failed.stderr)
            self.assertEqual((dest / 'framework_gui.py').read_text(), '# installed version\n')
            self.assertTrue((dest / 'pc_gui/old_part.py').is_file())
            self.assertEqual(unit.read_text(), '[Unit]\n# installed unit\n')
            self.assertEqual(launcher.read_text(), '[Desktop Entry]\n# installed launcher\n')
            # A successful install keeps the version it replaced as framework-pc.previous.
            (base / 'fail').unlink()
            done = install()
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
            self.assertEqual((dest / 'framework_gui.py').read_bytes(), (ROOT / 'pc/framework_gui.py').read_bytes())
            self.assertFalse((dest / 'pc_gui/old_part.py').exists())
            self.assertEqual((base / 'data/framework-pc.previous/files/framework_gui.py').read_text(),
                             '# installed version\n')

    def test_an_update_rebuilds_an_installed_monitors_helper_only_when_its_sources_changed(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            fake_bin = base / 'bin'
            fake_bin.mkdir()
            (fake_bin / 'systemctl').write_text('#!/bin/sh\nif [ "$*" = "is-active --quiet ufw" ]; then exit 1; fi\n')
            # The compiler writes a stand-in helper and logs each build; pkg-config knows every library.
            (fake_bin / 'g++').write_text('#!/bin/sh\nif [ "$1" = "--version" ]; then echo "g++ (test) 1"; exit 0; fi\n'
                                          '[ -e "$FRAMEWORK_TEST_GXX_FAIL" ] && exit 1\n'
                                          'while [ $# -gt 0 ]; do if [ "$1" = "-o" ]; then printf "built\\n" > "$2"; fi; shift; done\n'
                                          'echo build >> "$FRAMEWORK_TEST_GXX_LOG"\n')
            (fake_bin / 'pkg-config').write_text('#!/bin/sh\ncase "$1" in --atleast-version) exit 1;; --modversion) echo 1;; esac\nexit 0\n')
            for tool in fake_bin.iterdir():
                tool.chmod(0o755)
            library = base / 'openvr-lib'
            library.mkdir()
            (library / 'libopenvr_api.so').write_bytes(b'')
            log = base / 'gxx.log'
            env = os.environ.copy()
            env.update({'HOME': str(base), 'XDG_DATA_HOME': str(base / 'data'),
                        'XDG_CONFIG_HOME': str(base / 'config'), 'FRAMEWORK_PC_DEFER_RESTART': '1',
                        'FRAMEWORK_PC_RUNTIME_BUNDLE': runtime_bundle(base),
                        'FRAMEWORK_PC_BUILD_SCREENS': '0', 'FRAMEWORK_OPENVR_LIB': str(library),
                        'FRAMEWORK_TEST_GXX_LOG': str(log), 'FRAMEWORK_TEST_GXX_FAIL': str(base / 'fail'),
                        'PATH': str(fake_bin) + os.pathsep + env.get('PATH', '')})
            env.pop('FRAMEWORK_OPENVR_HEADERS', None)
            install = lambda: subprocess.run(['bash', str(ROOT / 'pc/install-pc.sh')], cwd=ROOT, env=env,
                                             text=True, capture_output=True, timeout=60, check=False)
            builds = lambda: log.read_text().count('build') if log.exists() else 0
            first = install()
            self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
            native = base / 'data/framework-pc/native'
            helper, key = native / 'framework_screens', native / 'screens-build-key'
            self.assertFalse(helper.exists())  # Monitors not installed: nothing built
            self.assertEqual(builds(), 0)
            # Monitors installed by an earlier version, with no record of what it was built from.
            native.mkdir(parents=True, exist_ok=True)
            helper.write_text('old helper\n')
            helper.chmod(0o755)
            updated = install()
            self.assertEqual(updated.returncode, 0, updated.stdout + updated.stderr)
            self.assertIn('FrameWork install: Building the Monitors helper', updated.stdout)
            self.assertEqual(helper.read_text(), 'built\n')
            self.assertEqual(builds(), 1)
            self.assertTrue((native / 'input-r18/actions.json').is_file())
            self.assertRegex(key.read_text(), r'^[0-9a-f]{64}\n$')
            # Unchanged sources: the helper is left as it is.
            again = install()
            self.assertEqual(again.returncode, 0, again.stdout + again.stderr)
            self.assertNotIn('Monitors helper', again.stdout)
            self.assertEqual(builds(), 1)
            # A build that fails keeps the installed helper and lets the update finish; the next
            # update tries again.
            key.write_text('older sources\n')
            (base / 'fail').touch()
            failed = install()
            self.assertEqual(failed.returncode, 0, failed.stdout + failed.stderr)
            self.assertIn('could not be built; the installed one stays in use', failed.stderr)
            self.assertEqual(helper.read_text(), 'built\n')
            self.assertFalse(key.exists())


if __name__ == '__main__':
    unittest.main()
