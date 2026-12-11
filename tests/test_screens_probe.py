"""M0 receipts distinguish advertised support, missing evidence and unsupported routes."""
import contextlib
import io
import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'pc'))
import screens_probe as probe


DMABUF = """interface: 'zwp_linux_dmabuf_v1',                 version:  5, name: 42
    main device: /dev/dri/card1
    tranche
        target device: /dev/dri/card1
        formats (fourcc) and modifiers (names):
        0x34325258 = 'XR24'; 0x0000000000000000 = LINEAR
        0x34325241 = 'AR24'; 0x0300000000606010 = NVIDIA_BLOCK_LINEAR_2D
        0x34325241 = 'AR24'; 0x0300000000606010 = NVIDIA_BLOCK_LINEAR_2D
"""
ENV = {'XDG_SESSION_TYPE': 'wayland', 'XDG_CURRENT_DESKTOP': 'KDE',
       'WAYLAND_DISPLAY': 'wayland-0'}


class FakeDesktop:
    def __init__(self, source_mask=7, portal_running=True):
        self.commands = []
        self.source_mask = source_mask
        self.portal_running = portal_running

    def __call__(self, argv):
        self.commands.append(argv)
        if argv[0] == 'gdbus':
            method = argv[argv.index('--method') + 1]
            if method == 'org.freedesktop.DBus.NameHasOwner':
                value = self.portal_running if argv[-1] == probe.PORTAL else True
                output = '(true,)' if value else '(false,)'
            elif method == 'org.freedesktop.DBus.GetNameOwner':
                output = "(':1.99',)"
            elif method == 'org.freedesktop.DBus.Properties.Get':
                values = {'version': 4, 'AvailableSourceTypes': self.source_mask,
                          'AvailableCursorModes': 7}
                output = f'(<uint32 {values[argv[-1]]}>,)'
            else:
                raise AssertionError(f'Unexpected D-Bus call: {argv}')
        elif argv == ['pacman', '-Q', *probe.PACKAGES]:
            output = '\n'.join(f'{name} 1.2.3-1' for name in probe.PACKAGES)
        elif argv == ['pw-cli', 'info', '0']:
            output = ('\tid: 0\n\ttype: PipeWire:Interface:Core/4\n'
                      '\thost-name: "private-host"\n\tversion: "1.6.11"\n'
                      '*\tproperties:\n*\t\tcore.name = "pipewire-0"\n')
        elif argv == ['nvidia-smi', '--query-gpu=name,driver_version', '--format=csv,noheader,nounits']:
            output = 'NVIDIA GeForce RTX 4090, 620.70.06\n'
        elif argv == ['wayland-info', '-i', 'zwp_linux_dmabuf_v1']:
            output = DMABUF
        else:
            raise AssertionError(f'Unexpected command: {argv}')
        return {'output': output, 'error': None}


class ReceiptTests(unittest.TestCase):
    def test_complete_receipt_preserves_evidence_without_claiming_import_or_acceptance(self):
        desktop = FakeDesktop(source_mask=15)
        report = probe.collect(desktop, ENV)
        self.assertEqual(report['gate'], 'pass')
        self.assertEqual(report['portal']['source_types'], ['monitor', 'window', 'virtual'])
        self.assertEqual(report['portal']['unknown_source_bits'], 8)
        self.assertEqual(report['pipewire']['core_version'], '1.6.11')
        self.assertEqual(report['nvidia'][0]['driver_version'], '620.70.06')
        self.assertEqual(len(report['dmabuf']['formats']), 2)
        self.assertEqual(report['dmabuf']['protocol_version'], 5)
        self.assertIn('untested', report['dmabuf']['scope'])
        self.assertIn('pending user review', report['acceptance'])
        serialized = json.dumps(report)
        self.assertNotIn('private-host', serialized)
        self.assertNotIn('/dev/dri', serialized)
        self.assertNotIn('OpenVR', str(desktop.commands))
        properties = [argv for argv in desktop.commands if
                      'org.freedesktop.DBus.Properties.Get' in argv]
        self.assertTrue(all(argv[argv.index('--dest') + 1] == ':1.99' for argv in properties))

    def test_monitor_only_portal_blocks_virtual_monitor_route(self):
        report = probe.collect(FakeDesktop(source_mask=3), ENV)
        self.assertEqual(report['gate'], 'blocked')
        checks = {item['name']: item['status'] for item in report['checks']}
        self.assertEqual(checks['monitor'], 'pass')
        self.assertEqual(checks['virtual'], 'blocked')

    def test_zero_source_mask_is_known_unsupported(self):
        report = probe.collect(FakeDesktop(source_mask=0), ENV)
        self.assertEqual(report['gate'], 'blocked')
        self.assertEqual(report['portal']['source_mask'], 0)

    def test_absent_portal_is_not_activated(self):
        desktop = FakeDesktop(portal_running=False)
        report = probe.collect(desktop, ENV)
        self.assertEqual(report['gate'], 'blocked')
        self.assertFalse(report['portal']['running'])
        self.assertFalse(any('org.freedesktop.DBus.Properties.Get' in argv
                             for argv in desktop.commands))

    def test_missing_tools_or_session_bus_produce_unknowns(self):
        report = probe.collect(lambda _: {'output': '', 'error': 'command unavailable'}, {})
        self.assertEqual(report['gate'], 'incomplete')
        self.assertIsNone(report['portal']['source_mask'])
        self.assertIsNone(report['session']['kwin_running'])
        self.assertEqual(report['nvidia'], [])
        self.assertTrue(all(item['status'] == 'unknown' for item in report['checks']))
        self.assertIn('command unavailable', probe.render(report))

    def test_portal_exiting_during_check_cannot_be_reactivated(self):
        desktop = FakeDesktop()

        def run(argv):
            if 'org.freedesktop.DBus.GetNameOwner' in argv:
                desktop.commands.append(argv)
                return {'output': '', 'error': 'query exited 1'}
            return desktop(argv)
        report = probe.collect(run, ENV)
        self.assertEqual(report['gate'], 'incomplete')
        self.assertFalse(any('org.freedesktop.DBus.Properties.Get' in argv
                             for argv in desktop.commands))

    def test_x11_is_a_blocker_even_with_portal_capabilities(self):
        desktop = FakeDesktop()
        report = probe.collect(desktop, {**ENV, 'XDG_SESSION_TYPE': 'x11', 'WAYLAND_DISPLAY': ''})
        self.assertEqual(report['gate'], 'blocked')
        self.assertFalse(any(argv[0] == 'wayland-info' for argv in desktop.commands))

    def test_malformed_or_failed_evidence_cannot_pass_gate(self):
        desktop = FakeDesktop()
        for target in ('AvailableSourceTypes', 'version', 'pw-cli', 'nvidia-smi', 'wayland-info'):
            with self.subTest(target=target):
                def run(argv):
                    if target in argv:
                        return {'output': 'not a property or format', 'error': None}
                    return desktop(argv)
                report = probe.collect(run, ENV)
                self.assertEqual(report['gate'], 'incomplete')

    def test_installed_pipewire_does_not_prove_running_core(self):
        desktop = FakeDesktop()

        def run(argv):
            if argv[0] == 'pw-cli':
                return {'output': '\tversion: "1.6.11"', 'error': 'query timed out'}
            return desktop(argv)
        report = probe.collect(run, ENV)
        self.assertIsNotNone(report['packages']['pipewire'])
        self.assertIsNone(report['pipewire']['core_version'])
        self.assertEqual(report['gate'], 'incomplete')

    def test_package_query_keeps_partial_results(self):
        desktop = FakeDesktop()

        def run(argv):
            if argv[0] == 'pacman':
                return {'output': 'kwin 6.8.2-1\npipewire 1:1.6.11-1\n', 'error': 'query exited 1'}
            return desktop(argv)
        report = probe.collect(run, ENV)
        self.assertEqual(report['packages']['kwin'], '6.8.2-1')
        self.assertIsNone(report['packages']['wayland-utils'])
        self.assertIn('packages', report['query_failures'])
        self.assertEqual(report['gate'], 'incomplete')

    def test_json_cli_exit_codes_and_receipt(self):
        for state, code in (('pass', 0), ('blocked', 1), ('incomplete', 2)):
            with self.subTest(state=state):
                report = {'gate': state, 'schema_version': 1}
                stdout = io.StringIO()
                with patch.object(probe, 'collect', return_value=report), contextlib.redirect_stdout(stdout):
                    self.assertEqual(probe.main(['--json']), code)
                self.assertEqual(json.loads(stdout.getvalue()), report)


class ParserTests(unittest.TestCase):
    def test_uint_replies_are_strict_and_bounded(self):
        self.assertEqual(probe.parse_uint('(<uint32 7>,)\n'), 7)
        self.assertEqual(probe.parse_uint('(<uint32 0>,)'), 0)
        for reply in ('(<uint32 -1>,)', '(<uint32 4294967296>,)', '(<7>,)',
                      '(true,)', 'uint32 7', '__import__("os")'):
            self.assertIsNone(probe.parse_uint(reply))

    def test_legacy_modifier_events_and_modern_feedback(self):
        modern = probe.parse_dmabuf(DMABUF)
        legacy = probe.parse_dmabuf("interface: 'zwp_linux_dmabuf_v1', version: 3, name: 4\n"
                                    " formats (fourcc) and modifiers (names):\n"
                                    " 0x34325258 = 'XR24'; 0x00ffffffffffffff = INVALID\n")
        self.assertEqual(modern['protocol_version'], 5)
        self.assertEqual(legacy['protocol_version'], 3)
        self.assertEqual(legacy['formats'][0]['modifier'], '0x00ffffffffffffff')
        self.assertEqual(probe.parse_dmabuf('no supported global')['formats'], [])


class CommandTests(unittest.TestCase):
    def test_command_failures_are_bounded_and_do_not_expose_stderr(self):
        for error, expected in ((FileNotFoundError(), 'command unavailable'),
                                (subprocess.TimeoutExpired('gdbus', 4), 'query timed out'),
                                (PermissionError(), 'could not execute query')):
            with patch.object(probe.subprocess, 'run', side_effect=error):
                self.assertEqual(probe.run_command(['gdbus'])['error'], expected)
        with patch.object(probe.subprocess, 'run', return_value=subprocess.CompletedProcess(
                ['gdbus'], 1, stdout='', stderr='private session address')) as run:
            result = probe.run_command(['gdbus'])
        self.assertEqual(result, {'output': '', 'error': 'query exited 1'})
        self.assertEqual(run.call_args.kwargs['timeout'], 4)
        self.assertFalse(run.call_args.kwargs.get('shell', False))


if __name__ == '__main__':
    unittest.main()
