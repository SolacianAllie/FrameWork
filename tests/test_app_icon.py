"""FrameWork's icon: native/framework.svg is checked (framework/app_icon.py) and every place
draws that one file."""
import asyncio
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'framework'))
import app_icon  # noqa: E402

NS = 'xmlns="http://www.w3.org/2000/svg"'


def svg(body, view='0 0 64 64', extra=''):
    return '<svg %s viewBox="%s"%s>%s</svg>' % (NS, view, extra, body)


class IconCheckTests(unittest.TestCase):
    def test_the_shipped_icon_is_usable_and_uses_all_four_roles(self):
        tree, notes = app_icon.check((ROOT / 'native/framework.svg').read_bytes())
        self.assertEqual(tree[0], 'svg')
        self.assertEqual(notes, [])
        self.assertEqual(app_icon.roles(tree), {'face', 'blue', 'accent', 'edge'})

    def test_editor_exports_are_tidied(self):
        tree, notes = app_icon.check(svg(
            '<metadata>x</metadata><title>Icon</title>'
            '<path xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" inkscape:label="piece" class="a" '
            'style="fill:#30B9FF;stroke:#DFCAFF;stroke-width:2" d="M0 0H64"/>',
            extra=' width="512" height="512" fill="none" version="1.1"'))
        self.assertEqual(tree, ['svg', {'fill': 'none', 'viewBox': '0 0 64 64'},
                                [['path', {'fill': '#30b9ff', 'stroke': '#dfcaff', 'stroke-width': '2', 'd': 'M0 0H64'}, []]]])
        self.assertEqual(notes, [])
        self.assertEqual(app_icon.roles(tree), {'blue', 'edge'})

    def test_gradients_and_local_links_are_kept(self):
        tree, _ = app_icon.check(svg('<defs><linearGradient id="g"><stop offset="0" stop-color="#9d66ff"/></linearGradient>'
                                     '<radialGradient id="h" xmlns:xlink="http://www.w3.org/1999/xlink" xlink:href="#g"/></defs>'
                                     '<circle cx="32" cy="32" r="20" fill="url(#h)"/>'))
        defs = tree[2][0]
        self.assertEqual(defs[2][1], ['radialGradient', {'id': 'h', 'href': '#g'}, []])

    def test_what_would_not_draw_alike_or_safely_is_refused_with_a_reason(self):
        refused = {
            svg('<path d="M0 0"/>', view='0 0 100 100'): 'viewBox="0 0 64 64"',
            svg('<script>alert(1)</script>'): 'remove scripts',
            svg('<path d="M0 0" onclick="x()"/>'): 'event handler',
            svg('<text>FW</text>'): 'convert text to paths',
            svg('<image href="a.png"/>'): 'embed no images',
            svg('<style>.a{fill:red}</style>'): 'not a <style> block',
            svg('<path d="M0 0" clip-path="url(#c)"/>'): 'flatten clips',
            svg('<path d="M0 0" filter="url(#f)"/>'): 'leave out effects',
            svg('<use href="#p"/>'): 'unlink clones',
            svg('<linearGradient id="g" href="other.svg#x"/>'): 'links outside itself',
            svg('<path d="M0 0" fill="url(http://example.com/#g)"/>'): 'refers outside itself',
            svg('<path d="M0 0" fill="url(#missing)"/>'): 'does not define',
            '<!DOCTYPE svg><svg %s viewBox="0 0 64 64"/>' % NS: 'DOCTYPE',
            '<svg viewBox="0 0 64 64"/>': 'SVG namespace',
            'not svg': 'not valid SVG',
            svg('<path d="M0 0"/>' * 401): 'more than 400',
            svg('<path d="%s"/>' % ('M0 0' * 20000)): 'larger than 64 KB',
        }
        for source, reason in refused.items():
            with self.subTest(reason=reason), self.assertRaises(app_icon.IconError) as caught:
                app_icon.check(source)
            self.assertIn(reason, str(caught.exception))

    def test_cached_reads_again_when_the_file_changes(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'framework.svg'
            path.write_text(svg('<path d="M0 0" fill="#30b9ff"/>'))
            self.assertEqual(app_icon.cached(path)[2][0][1]['d'], 'M0 0')
            path.write_text(svg('<path d="M1 1 L2 2" fill="#30b9ff"/>'))
            self.assertEqual(app_icon.cached(path)[2][0][1]['d'], 'M1 1 L2 2')
            path.unlink()
            with self.assertRaises(app_icon.IconError):
                app_icon.cached(path)

    def test_check_icon_tool(self):
        tool = [sys.executable, str(ROOT / 'tools/check_icon.py')]
        good = subprocess.run(tool + [str(ROOT / 'native/framework.svg')], capture_output=True, text=True)
        self.assertEqual(good.returncode, 0, good.stderr)
        self.assertIn('Usable', good.stdout)
        with tempfile.TemporaryDirectory() as folder:
            plain = Path(folder) / 'plain.svg'
            plain.write_text(svg('<path d="M0 0H64" fill="#ff0000"/>'))
            note = subprocess.run(tool + [str(plain)], capture_output=True, text=True)
            self.assertEqual(note.returncode, 0)
            self.assertIn("will not take the theme", note.stdout)
            bad = Path(folder) / 'bad.svg'
            bad.write_text(svg('<text>FW</text>'))
            refused = subprocess.run(tool + [str(bad)], capture_output=True, text=True)
            self.assertEqual(refused.returncode, 1)
            self.assertIn('convert text to paths', refused.stderr)


class IconSourcesTests(unittest.TestCase):
    """Each device draws its own copy of the one file, and nothing draws the icon from code."""
    def test_service_answers_framework_icon_from_the_installed_file(self):
        from framework.rpc.panel import ICON, PanelActions
        self.assertEqual(ICON, ROOT / 'native/framework.svg')
        handler = PanelActions._rpc_framework_icon
        self.assertEqual(handler.rpc_routes[:2], (('framework_icon',), ('main', 'bar')))
        tree = asyncio.run(handler(None, 'framework_icon', {}, 'bar'))
        self.assertEqual(tree, app_icon.load(ROOT / 'native/framework.svg'))

    def test_installers_put_the_file_on_both_devices(self):
        install = (ROOT / 'install.sh').read_text()
        self.assertIn('"$SOURCE_DIR/native/framework.svg"', install)
        # Every PC installer (install-pc.sh, install-screens.sh, the Windows build) installs pc/app-files.txt.
        pc = (ROOT / 'pc/app-files.txt').read_text().splitlines()
        for line in ('native/framework.svg framework-template.svg', 'framework/app_icon.py', 'framework/icon_artwork.py'):
            self.assertIn(line, pc)
        self.assertIn('Qt6Svg', (ROOT / 'pc/build-screens.sh').read_text())

    def test_the_monitor_header_and_native_views_read_the_file(self):
        helper = (ROOT / 'pc/native/framework_screens.cpp').read_text()
        self.assertIn('loadFrameworkIcon(QCoreApplication::applicationDirPath()+"/../framework-template.svg"', helper)
        overlay = (ROOT / 'native/frame_overlay.cpp').read_text()
        self.assertEqual(overlay.count('"/framework.svg"'), 3)   # both Bracers and the Visor
        bridge = (ROOT / 'pc/pc_gui/bridge.py').read_text()
        self.assertIn("app_icon.cached(ICON_TEMPLATE)", bridge)

    def test_no_code_draws_its_own_copy_of_the_icon(self):
        drawn = ('M19 20H27', 'fw-puzzle-blue-purple', 'hypot(a,b+15)', 'puzzleGlyph')
        sources = [*ROOT.glob('modules/dock_folders/*.js'), *ROOT.glob('modules/dock_folders/ui/*.js'),
                   *ROOT.glob('native/**/*.cpp'), *ROOT.glob('native/**/*.hpp'), *ROOT.glob('native/*.html'),
                   *ROOT.glob('pc/**/*.py'), *ROOT.glob('pc/**/*.hpp'), *ROOT.glob('pc/**/*.cpp'), *ROOT.glob('pc/*.html')]
        for path in sources:
            text = path.read_text('utf-8', errors='replace')
            for mark in drawn:
                self.assertNotIn(mark, text, '%s draws its own icon (%s)' % (path.relative_to(ROOT), mark))


if __name__ == '__main__':
    unittest.main()
