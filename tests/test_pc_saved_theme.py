"""The PC app keeps the Frame's theme while the Frame is away, and its icon in those colours."""
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pc'))
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import pc_gui  # noqa: E402,F401
from customization import CLASSIC_COLORS, THEMES  # noqa: E402
from pc_gui import saved_theme as st  # noqa: E402

HEV = {**CLASSIC_COLORS, **THEMES['hev']['colors']}


class SavedThemeTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name).resolve()
        self.path = self.base / 'state/theme.json'
        self.offline = self.base / 'frame_offline.json'

    def read(self):
        return st.saved_theme(self.path, self.offline)

    def test_the_frames_theme_is_kept(self):
        self.assertIsNone(self.read(), 'nothing seen yet')
        st.save_theme('HEV', HEV, self.path)
        self.assertEqual(self.read(), ('HEV', HEV))
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)
        with patch.object(st.storage, 'write_text') as replace:
            st.save_theme('HEV', HEV, self.path)
        replace.assert_not_called()

    def test_before_it_was_saved_the_state_kept_for_frame_controls_has_it(self):
        self.offline.write_text(json.dumps({'state': {'config': {'modules': {'customization': {
            'theme': 'hev', 'profiles': []}}}}}))
        self.assertEqual(self.read(), ('HEV', HEV))
        for state in (None, [], {}, {'config': {'modules': {'customization': {'theme': 'gone'}}}}):
            self.offline.write_text(json.dumps({'state': state}))
            self.assertIsNone(self.read(), state)
        self.offline.write_text('[]')
        self.assertIsNone(self.read())

    def test_a_damaged_file_is_not_used(self):
        self.path.parent.mkdir()
        good = {'name': 'HEV', 'colors': HEV}
        for bad in ('', '[]', '{}', json.dumps({**good, 'name': ''}), json.dumps({**good, 'colors': []}),
                    json.dumps({**good, 'colors': {**HEV, 'accent': 'red;} *{'}}),
                    json.dumps({**good, 'colors': {**HEV, 'other': '#000000'}})):
            self.path.write_text(bad)
            self.assertIsNone(self.read(), bad)

    def test_the_icon_is_drawn_for_the_tray_and_under_its_own_name_for_the_launcher(self):
        icon, template = self.base / 'framework.svg', self.base / 'framework-template.svg'
        for path in (icon, template):
            path.write_bytes((ROOT / 'native/framework.svg').read_bytes())
        launcher = self.base / 'app.desktop'
        entry = f'[Desktop Entry]\nName=FrameWork PC\nIcon={icon}\nTerminal=false\n'
        launcher.write_text(entry)
        launcher_icon = lambda: Path(next(line[5:] for line in launcher.read_text().splitlines() if line.startswith('Icon=')))
        with patch.multiple(st, HERE=self.base, ICON=icon, ICON_TEMPLATE=template):
            st.install_icon(HEV, launcher)
            orange = launcher_icon()
            self.assertIn('#ff8c32', icon.read_text())
            self.assertEqual(orange.read_text(), icon.read_text())
            self.assertEqual(launcher.read_text(), entry.replace(str(icon), str(orange)))
            # Unchanged: nothing is written again.
            with patch.object(st.storage, 'write_text') as replace:
                st.install_icon(HEV, launcher)
            replace.assert_not_called()
            # Another theme is another path (a desktop keeps an icon by its path), and only one is kept.
            st.install_icon(dict(CLASSIC_COLORS), launcher)
            blue = launcher_icon()
            self.assertNotEqual(blue, orange)
            self.assertEqual(list((self.base / 'icons').iterdir()), [blue])
            # An update puts the icon and the entry back as drawn.
            icon.write_bytes(template.read_bytes())
            launcher.write_text(entry)
            st.install_icon(HEV, launcher)
            self.assertEqual(launcher_icon(), orange)
            self.assertIn('#ff8c32', icon.read_text())
            # The user's own icon for the entry stays, and no entry is made.
            launcher.write_text('[Desktop Entry]\nIcon=video-display\n')
            st.install_icon(HEV, launcher)
            self.assertEqual(launcher.read_text(), '[Desktop Entry]\nIcon=video-display\n')
            launcher.unlink()
            st.install_icon(HEV, launcher)
            self.assertFalse(launcher.exists())

    def test_a_source_tree_is_left_alone(self):
        before = (ROOT / 'native/framework.svg').read_bytes()
        st.install_icon(HEV, self.base / 'app.desktop')
        self.assertEqual((ROOT / 'native/framework.svg').read_bytes(), before)
        self.assertFalse((ROOT / 'pc/icons').exists())

    def test_window_and_tray_start_in_the_saved_theme(self):
        code = '''
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from PySide6.QtWidgets import QApplication
import framework_gui
from pc_gui import saved_theme, theme
from unittest.mock import Mock, patch
app = QApplication([])
with patch.object(framework_gui.Window, 'refresh_theme', Mock()), \\
        patch.object(framework_gui.Window, 'open_window', Mock()), \\
        patch.object(theme, 'install_icon') as icon:
    win = framework_gui.Window(start_polling=False)
    for timer in (win.status_timer, win.dashboard_timer, win.theme_timer):
        timer.stop()
    print(win.theme_name, win.colors['blue'], '#ff8c32' in win.styleSheet() or '#ffb454' in win.styleSheet(),
          icon.call_count, saved_theme.THEME_FILE.is_file(), flush=True)
import os
os._exit(0)
'''
        state = self.base / 'config/framework-pc'
        state.mkdir(parents=True)
        (state / 'gui.json').write_text(json.dumps({'frame_host': 'steamos@frame.invalid'}))
        st.save_theme('HEV', HEV, state / 'theme.json')
        env = {**os.environ, 'HOME': str(self.base), 'XDG_CONFIG_HOME': str(self.base / 'config'),
               'XDG_DATA_HOME': str(self.base / 'data'), 'QT_QPA_PLATFORM': 'offscreen'}
        done = subprocess.run([sys.executable, '-c', code, str(ROOT / 'pc')], env=env, cwd=self.base,
                              text=True, capture_output=True, timeout=60)
        self.assertEqual(done.stdout.split(), ['HEV', '#ff8c32', 'True', '1', 'True'], done.stderr[-2000:])
        tray = (ROOT / 'pc/pc_gui/tray.py').read_text()
        self.assertLess(tray.index('    restore_icon()\n'), tray.index('    tray = Tray(server)'))
        install = (ROOT / 'pc/install-pc.sh').read_text()
        self.assertLess(install.index('<<DESKTOP'), install.index('start framework-pc-gui.service'),
                        'the tray finds the launcher entry it gives the icon to')


if __name__ == '__main__':
    unittest.main()
