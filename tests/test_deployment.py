"""Deployment gates and rollback behavior without touching a real user service."""
import asyncio
import io
import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import frameworkctl
from framework.config import Store
from framework.modules import BUILT_IN as BUILT_IN_MODULES
from framework.server import FrameWork, Session


class PreflightTests(unittest.TestCase):
    @staticmethod
    def page(key, suffix):
        return {'type': 'page', 'url': f'https://steam/?vrOverlayKey={key}',
                'webSocketDebuggerUrl': f'ws://127.0.0.1:8080/devtools/page/{suffix}'}

    def test_non_loopback_debugger_listener_blocks_install(self):
        output = ('LISTEN 0 10 127.0.0.1:8080 0.0.0.0:*\n'
                  'LISTEN 0 10 0.0.0.0:8088 0.0.0.0:*\n')
        with patch('frameworkctl.subprocess.run', return_value=subprocess.CompletedProcess(
                ['ss', '-ltnH'], 0, stdout=output)):
            self.assertEqual(frameworkctl.debugger_exposures(), ['0.0.0.0:8088'])
        # SteamOS's own forwards (Steam's Developer Mode): the message says how to turn them off.
        message = frameworkctl.exposure_message(['0.0.0.0:8081', '0.0.0.0:8088'],
                                                list(frameworkctl.PORT_FORWARDS.values()))
        self.assertIn('sudo systemctl disable --now steam-web-debug-portforward.service '
                      'steamvr-web-debug-portforward.service', message)
        self.assertNotIn('systemctl', frameworkctl.exposure_message(['0.0.0.0:8080']))

    def test_known_steamos_forward_requires_password_and_is_audited_again(self):
        unit = 'steam-web-debug-portforward.service'
        active = subprocess.CompletedProcess([], 0, stdout=f'ActiveState=active\nFragmentPath=/usr/lib/systemd/system/{unit}\n')
        with patch.object(frameworkctl, 'audit_debugger', return_value=['0.0.0.0:8081']), \
                patch.object(frameworkctl.subprocess, 'run', return_value=active) as run:
            with self.assertRaises(frameworkctl.DebuggerForwardsActive):
                asyncio.run(frameworkctl.preflight())
            self.assertEqual([call.args[0][0] for call in run.call_args_list], ['systemctl'])
        with patch.object(frameworkctl, 'audit_debugger', side_effect=[['0.0.0.0:8081'], []]) as audit, \
                patch.object(frameworkctl.sys, 'stdin', io.StringIO('password with $ and \'\n')), \
                patch.object(frameworkctl.subprocess, 'run', side_effect=[active, subprocess.CompletedProcess([], 0)]) as run:
            frameworkctl.close_debugger_forwards()
            command = run.call_args.args[0]
            self.assertEqual(command, ['sudo', '-S', '-k', '-p', '', '--', '/usr/bin/systemctl', 'disable', '--now', unit])
            self.assertEqual(run.call_args.kwargs['input'], 'password with $ and \'\n')
            self.assertEqual(audit.call_count, 2)

    def test_other_listener_and_overridden_forward_never_run_sudo(self):
        with patch.object(frameworkctl, 'audit_debugger', return_value=['0.0.0.0:8080']), \
                patch.object(frameworkctl.subprocess, 'run') as run:
            with self.assertRaisesRegex(RuntimeError, 'exposed beyond loopback'):
                frameworkctl.close_debugger_forwards()
            run.assert_not_called()
        override = subprocess.CompletedProcess([], 0, stdout='ActiveState=active\nFragmentPath=/etc/systemd/system/custom.service\n')
        with patch.object(frameworkctl, 'audit_debugger', return_value=['0.0.0.0:8088']), \
                patch.object(frameworkctl.subprocess, 'run', return_value=override) as run:
            with self.assertRaisesRegex(RuntimeError, 'exposed beyond loopback'):
                frameworkctl.close_debugger_forwards()
            self.assertEqual([call.args[0][0] for call in run.call_args_list], ['systemctl'])

    def test_duplicate_target_is_rejected(self):
        main = self.page('valve.steam.gamepadui.main', 'main')
        bar = self.page('valve.steam.gamepadui.bar', 'bar')
        with self.assertRaisesRegex(RuntimeError, 'bar page; found 2'):
            frameworkctl.target_pages([main, bar, bar])

    def test_real_bar_is_selected_without_barpopups(self):
        main = self.page('valve.steam.gamepadui.main', 'main')
        bar = self.page('valve.steam.gamepadui.bar', 'bar')
        tabs = [main, bar,
                self.page('valve.steam.gamepadui.barpopup.57400001', 'popup1'),
                self.page('valve.steam.gamepadui.barpopup.57400006', 'popup2')]
        self.assertIs(frameworkctl.target_pages(tabs)['bar'], bar)


class RuntimeTargetTests(unittest.IsolatedAsyncioTestCase):
    async def test_bar_menu_action_toggles_without_switching_dashboard(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = FrameWork(Store(Path(tmp) / 'layout.json'))
            sent = []

            class MainSession:
                async def evaluate(self, expr):
                    sent.append(expr)
                    return True
            app.sessions['main'] = MainSession()
            with patch.object(FrameWork, 'refresh_active_frame', return_value=None):
                result = await app.rpc('bar', {'action': 'toggle_menu', 'arg': {}})
            self.assertEqual(result, {'ok': True, 'open': True})
            self.assertEqual(sent, ['window.FrameWorkUI ? FrameWorkUI.toggleMenu() : null'])
            result = await app.rpc('main', {'action': 'menu_state', 'arg': {'open': False}})
            self.assertEqual(result, {'ok': True})

            async def send(which, expr, require_truthy=False):
                sent.append((which, expr))
                return True
            app.send_js = send
            await app.rpc('main', {'action': 'menu_state', 'arg': {'open': False}})
            self.assertEqual(sent[-1], ('bar', 'window.FrameWorkBar&&FrameWorkBar.setMenuOpen(false)'))

    async def test_daemon_attaches_to_exact_bar(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = FrameWork(Store(Path(tmp) / 'layout.json'))
            bar = PreflightTests.page('valve.steam.gamepadui.bar', 'bar')
            tabs = [PreflightTests.page('valve.steam.gamepadui.barpopup.57400001', 'popup1'),
                    bar,
                    PreflightTests.page('valve.steam.gamepadui.barpopup.57400006', 'popup2')]

            async def stop_after_attach():
                app.stop.set()
            with patch('framework.server.pages', new=AsyncMock(return_value=tabs)), \
                 patch('framework.server.Session') as session_class:
                session_class.return_value.run = stop_after_attach
                await app.watch('bar')
                self.assertIs(session_class.call_args.args[2], bar)


class AcknowledgementTests(unittest.IsolatedAsyncioTestCase):
    async def test_cdp_false_and_exception_are_not_reported_as_success(self):
        class FakeSocket:
            def __init__(self):
                self.answers = asyncio.Queue()

            async def send(self, request):
                expression = request['params']['expression']
                result = ({'exceptionDetails': {'text': 'boom'}} if expression == 'throw'
                          else {'result': {'value': False}})
                await self.answers.put({'id': request['id'], 'result': result})

            async def recv(self):
                return await self.answers.get()

        with tempfile.TemporaryDirectory() as tmp:
            app = FrameWork(Store(Path(tmp) / 'layout.json'))
            session = Session(app, 'bar', {})
            session.ws = FakeSocket()
            app.sessions['bar'] = session
            reader = asyncio.create_task(session.read())
            try:
                self.assertFalse(await app.send_js('bar', 'false', True))
                self.assertFalse(await app.send_js('bar', 'throw', True))
            finally:
                reader.cancel()
                await asyncio.gather(reader, return_exceptions=True)


class InstallerRollbackTests(unittest.TestCase):
    @staticmethod
    def fake_commands(fake_bin, doctor_ok=False, enabled=True):
        scripts = {
            'python3': ('#!/bin/sh\ncase "$*" in\n'
                        '  *"frameworkctl.py preflight") exit 0 ;;\n'
                        f'  *"frameworkctl.py doctor") exit {0 if doctor_ok else 1} ;;\n'
                        'esac\nexec /usr/bin/python3 "$@"\n'),
            'systemctl': ('#!/bin/sh\ncase "$2" in\n'
                          f'  is-enabled) echo {"enabled" if enabled else "disabled"} ;;\n'
                          '  is-active) echo active ;;\n'
                          'esac\nexit 0\n'),
            'sleep': '#!/bin/sh\nexit 0\n',
        }
        for name, content in scripts.items():
            path = fake_bin / name
            path.write_text(content)
            path.chmod(0o755)

    def test_failed_health_check_restores_previous_release_and_unit(self):
        source = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / 'home'
            fake_bin = Path(tmp) / 'bin'
            fake_bin.mkdir()
            root = home / '.local/share/framework'
            old_release = root / 'releases/old'
            old_release.mkdir(parents=True)
            (root / 'current').symlink_to(old_release)
            unit = home / '.config/systemd/user/framework.service'
            unit.parent.mkdir(parents=True)
            old_text = '# FrameWork user service\n[Service]\nExecStart=/old/frameworkd.py\n'
            unit.write_text(old_text)
            self.fake_commands(fake_bin)
            env = dict(os.environ, HOME=str(home), PATH=str(fake_bin) + ':' + os.environ['PATH'],
                       FRAMEWORK_NATIVE_OVERLAY='skip')
            result = subprocess.run(['bash', str(source / 'install.sh')], cwd=source,
                                    env=env, text=True, capture_output=True, timeout=20)
            self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
            self.assertEqual((root / 'current').resolve(), old_release)
            self.assertEqual(unit.read_text(), old_text)
            self.assertEqual(list((root / 'releases').iterdir()), [old_release])

    def test_failed_first_install_leaves_no_service_or_release(self):
        source = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / 'home'
            fake_bin = Path(tmp) / 'bin'
            fake_bin.mkdir()
            self.fake_commands(fake_bin)
            env = dict(os.environ, HOME=str(home), PATH=str(fake_bin) + ':' + os.environ['PATH'],
                       FRAMEWORK_NATIVE_OVERLAY='skip')
            result = subprocess.run(['bash', str(source / 'install.sh')], cwd=source,
                                    env=env, text=True, capture_output=True, timeout=20)
            self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
            self.assertFalse((home / '.local/share/framework/current').exists())
            self.assertFalse((home / '.config/systemd/user/framework.service').exists())
            self.assertEqual(list((home / '.local/share/framework/releases').iterdir()), [])

    def test_healthy_first_install_keeps_release_and_unit(self):
        source = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / 'home'
            fake_bin = Path(tmp) / 'bin'
            fake_bin.mkdir()
            self.fake_commands(fake_bin, doctor_ok=True)
            env = dict(os.environ, HOME=str(home), PATH=str(fake_bin) + ':' + os.environ['PATH'],
                       FRAMEWORK_NATIVE_OVERLAY='skip')
            result = subprocess.run(['bash', str(source / 'install.sh')], cwd=source,
                                    env=env, text=True, capture_output=True, timeout=20)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            root = home / '.local/share/framework'
            self.assertTrue((root / 'current/frameworkd.py').is_file())
            self.assertIn('WantedBy=default.target',
                          (home / '.config/systemd/user/framework.service').read_text())
            # Every built-in module the service loads (its manifest is read at start).
            for module in BUILT_IN_MODULES:
                self.assertTrue((root / f'current/modules/{module}/manifest.json').is_file(), module)
            self.assertTrue((root / 'current/native/framework.svg').is_file())
            # The Visor's gaze helper: its source (built with the panel) and its action manifest.
            self.assertTrue((root / 'current/native/framework_gaze.cpp').is_file())
            gaze = root / 'current/native/gaze'
            manifest = json.loads((gaze / 'actions.json').read_text())
            for binding in manifest['default_bindings']:
                self.assertTrue((gaze / binding['binding_url']).is_file(), binding)
            # Scripts the service reads at import (the system and keyboard themes) are installed,
            # and the installed service imports: a missing file would stop it starting.
            for script in (source / 'modules/customization').glob('*.js'):
                self.assertTrue((root / 'current/modules/customization' / script.name).is_file(), script.name)
            imported = subprocess.run(['/usr/bin/python3', '-I', '-c', 'import sys; sys.path.insert(0, "."); import framework.server'],
                                      cwd=root / 'current', capture_output=True, text=True, timeout=60)
            self.assertEqual(imported.returncode, 0, imported.stderr[-2000:])
            launcher = (home / '.local/share/applications/framework.desktop').read_text()
            self.assertIn('Exec=systemctl --user start framework.service', launcher)
            self.assertIn('Icon=%s/current/native/framework.svg' % root, launcher)
            self.assertIn('X-FrameWork-Managed=true', launcher)

    def test_installer_requires_persistent_login_start(self):
        source = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / 'home'
            fake_bin = Path(tmp) / 'bin'
            fake_bin.mkdir()
            self.fake_commands(fake_bin, doctor_ok=True, enabled=False)
            env = dict(os.environ, HOME=str(home), PATH=str(fake_bin) + ':' + os.environ['PATH'],
                       FRAMEWORK_NATIVE_OVERLAY='skip')
            result = subprocess.run(['bash', str(source / 'install.sh')], cwd=source,
                                    env=env, text=True, capture_output=True, timeout=20)
            self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
            self.assertIn('could not be enabled to start with the SteamOS user session', result.stderr)
            self.assertFalse((home / '.local/share/framework/current').exists())

    def test_unchanged_native_helpers_are_reused_without_a_compiler(self):
        source = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / 'home'
            fake_bin = Path(tmp) / 'bin'
            fake_bin.mkdir()
            self.fake_commands(fake_bin, doctor_ok=True)
            env = dict(os.environ, HOME=str(home), PATH=str(fake_bin) + ':' + os.environ['PATH'],
                       FRAMEWORK_NATIVE_OVERLAY='skip')
            install = lambda: subprocess.run(['bash', str(source / 'install.sh')], cwd=source,
                                             env=env, text=True, capture_output=True, timeout=60)
            first = install()
            self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
            self.assertIn('Building the clipboard helper', first.stdout)
            root = home / '.local/share/framework'
            built = (root / 'current/native/framework_clipboard').read_bytes()
            key = (root / 'current/native/build-key').read_text()
            # A SteamOS update removed the compiler: unchanged helpers still install.
            (fake_bin / 'g++').write_text('#!/bin/sh\necho no compiler >&2\nexit 1\n')
            (fake_bin / 'g++').chmod(0o755)
            second = install()
            self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
            self.assertIn('Reusing the native helpers', second.stdout)
            self.assertNotIn('Building the clipboard helper', second.stdout)
            self.assertEqual((root / 'current/native/framework_clipboard').read_bytes(), built)
            self.assertEqual((root / 'current/native/build-key').read_text(), key)
            # Anything they are built from changed (here, the recorded key): built again, which
            # now needs the compiler.
            (root / 'current/native/build-key').write_text('changed\n')
            third = install()
            self.assertNotEqual(third.returncode, 0)
            self.assertIn('no compiler', third.stderr)

    def test_clean_install_rebuilds_and_prunes_only_after_success(self):
        """Reinstall → Clean install: the helpers are built afresh (never reused) and the older
        releases go once the new one runs. When it fails, nothing is removed."""
        source = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / 'home'
            fake_bin = Path(tmp) / 'bin'
            fake_bin.mkdir()
            self.fake_commands(fake_bin, doctor_ok=True)
            env = dict(os.environ, HOME=str(home), PATH=str(fake_bin) + ':' + os.environ['PATH'],
                       FRAMEWORK_NATIVE_OVERLAY='skip')
            install = lambda **extra: subprocess.run(['bash', str(source / 'install.sh')], cwd=source,
                                                     env={**env, **extra}, text=True, capture_output=True, timeout=60)
            releases = home / '.local/share/framework/releases'
            for _ in range(2):
                done = install()
                self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
            self.assertEqual(len([p for p in releases.iterdir() if p.is_dir()]), 2)
            # Without a compiler a clean install stops, and every release stays.
            (fake_bin / 'g++').write_text('#!/bin/sh\necho no compiler >&2\nexit 1\n')
            (fake_bin / 'g++').chmod(0o755)
            failed = install(FRAMEWORK_CLEAN_INSTALL='1')
            self.assertNotEqual(failed.returncode, 0)
            self.assertNotIn('Reusing the native helpers', failed.stdout)
            self.assertEqual(len([p for p in releases.iterdir() if p.is_dir()]), 2)
            current = (home / '.local/share/framework/current').resolve()
            self.assertTrue(current.is_dir(), 'the release it had still runs')
            (fake_bin / 'g++').unlink()
            clean = install(FRAMEWORK_CLEAN_INSTALL='1')
            self.assertEqual(clean.returncode, 0, clean.stdout + clean.stderr)
            self.assertIn('Building the clipboard helper', clean.stdout)
            self.assertIn('removing older installed versions', clean.stdout)
            left = [p for p in releases.iterdir()]
            self.assertEqual(left, [(home / '.local/share/framework/current').resolve()])

    def test_failed_install_writes_no_launcher(self):
        source = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / 'home'
            fake_bin = Path(tmp) / 'bin'
            fake_bin.mkdir()
            self.fake_commands(fake_bin)
            env = dict(os.environ, HOME=str(home), PATH=str(fake_bin) + ':' + os.environ['PATH'],
                       FRAMEWORK_NATIVE_OVERLAY='skip')
            subprocess.run(['bash', str(source / 'install.sh')], cwd=source,
                           env=env, text=True, capture_output=True, timeout=20)
            self.assertFalse((home / '.local/share/applications/framework.desktop').exists())


class VersionTests(unittest.TestCase):
    def test_every_version_declaration_matches_the_release(self):
        """The PC app's update check compares these, and the Frame's About page shows one of them."""
        import framework
        root = Path(__file__).resolve().parents[1]
        release = json.loads((root / 'release.json').read_text())
        frame, pc = release['frame_version'], release['pc_version']
        self.assertEqual(release['tag'], 'v' + frame)
        self.assertEqual(framework.__version__, frame)
        self.assertIn(f"VERSION='v{frame}'", (root / 'install.sh').read_text())
        for manifest in sorted((root / 'modules').glob('*/manifest.json')):
            self.assertEqual(json.loads(manifest.read_text())['version'], frame, manifest.parent.name)
        self.assertRegex((root / 'pc/framework_pc.py').read_text(), rf"\nVERSION = '{re.escape(pc)}'\n")
        self.assertRegex((root / 'pc/frame_install.py').read_text(), rf"\nSOURCE_VERSION = '{re.escape(pc)}'\n")


if __name__ == '__main__':
    unittest.main()
