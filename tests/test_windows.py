"""Gamescope window -> launch-menu program, through the window's process tree."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from framework import windows

PROGRAMS = [
    {'key': 'program:desktop', 'label': 'Desktop', 'cmdline': 'steamos-nested-desktop'},
    {'key': 'program:discover', 'label': 'Discover', 'cmdline': 'plasma-discover'},
    {'key': 'program:chromium', 'label': 'Chromium', 'cmdline':
        '/usr/bin/flatpak "run" "--branch=stable" "--command=/app/bin/chromium" "org.chromium.Chromium" "@@u"'},
    {'key': 'program:steam', 'label': 'Steam', 'cmdline': '/usr/bin/steam'},
]


class ProcessTreeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.proc = Path(tmp.name)
        # steam(10) -> reaper(20) -> sh steamos-nested-desktop(30) -> kwin_wayland_wrapper(40) -> kwin_wayland(50)
        self.add(10, 1, ['/home/steamos/.local/share/Steam/ubuntu12_64/steam'])
        self.add(20, 10, ['/home/steamos/.local/share/Steam/ubuntu12_64/reaper', 'SteamLaunch', '--', 'x'])
        self.add(30, 20, ['/bin/sh', '/usr/bin/steamos-nested-desktop'])
        self.add(40, 30, ['/usr/bin/kwin_wayland_wrapper', '--xwayland'])
        self.add(50, 40, ['/usr/bin/kwin_wayland', '--wayland-fd', '7'])
        self.add(60, 20, ['plasma-discover'])
        self.add(70, 20, ['/app/bin/chromium'], cgroup='0::/app-flatpak-org.chromium.Chromium-1234.scope')
        self.add(80, 20, ['/usr/bin/unknown-tool'])

    def add(self, pid, ppid, argv, cgroup='0::/user.slice'):
        d = self.proc / str(pid)
        d.mkdir()
        (d / 'cmdline').write_bytes(b'\0'.join(a.encode() for a in argv) + b'\0')
        (d / 'stat').write_text('%d (%s) S %d 0 0' % (pid, Path(argv[0]).name[:15], ppid))
        (d / 'cgroup').write_text(cgroup + '\n')

    def test_nearest_program_through_script_launcher(self):
        self.assertEqual(windows.program_for_pid(50, PROGRAMS, self.proc), 'program:desktop')
        self.assertEqual(windows.program_for_pid(60, PROGRAMS, self.proc), 'program:discover')

    def test_flatpak_by_cgroup(self):
        self.assertEqual(windows.program_for_pid(70, PROGRAMS, self.proc), 'program:chromium')

    def test_stops_at_steam_launcher_instead_of_matching_steam(self):
        self.assertIsNone(windows.program_for_pid(80, PROGRAMS, self.proc))

    def test_owners_maps_titles_and_skips_ambiguous(self):
        tree = 'xwininfo: Window id: 0x1 (the root window)\n  3 children:\n' \
               '     0x4400000 "KDE": ()\n     0x4200014 "Home": ()\n     0x4200099 "dup": ()\n'
        props = {
            '0x4400000': '_NET_WM_PID(CARDINAL) = 50\n_NET_WM_NAME(UTF8_STRING) = "KDE Wayland Compositor"\n',
            '0x4200014': '_NET_WM_PID(CARDINAL) = 60\n_NET_WM_NAME(UTF8_STRING) = "Home \\342\\200\\224 Discover"\n',
            '0x4200099': '_NET_WM_PID(CARDINAL) = 60\n_NET_WM_NAME(UTF8_STRING) = "KDE Wayland Compositor"\n',
        }

        def run(cmd, **_):
            return SimpleNamespace(stdout=tree if cmd[0] == 'xwininfo' else props[cmd[2]])
        found = windows.owners([{'key': 'w129', 'label': 'KDE Wayland Compositor'},
                                {'key': 'w124', 'label': 'Home — Discover'}], PROGRAMS, run=run, proc=self.proc)
        self.assertEqual(found, {'w124': 'program:discover'}, 'two programs share the KDE title: ambiguous')


class SignatureTests(unittest.TestCase):
    def test_signatures(self):
        self.assertEqual(windows.signature('plasma-discover %F'), ('exe', 'plasma-discover'))
        self.assertEqual(windows.signature(PROGRAMS[2]['cmdline']), ('flatpak', 'org.chromium.Chromium'))


if __name__ == '__main__':
    unittest.main()
