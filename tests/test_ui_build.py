"""The shared panel script must match its parts and module icons."""
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import build_main_ui  # noqa: E402
from framework.icon_artwork import render_svg  # noqa: E402


class MainUiBuildTests(unittest.TestCase):
    def test_main_ui_matches_its_parts(self):
        self.assertEqual((ROOT / 'modules/dock_folders/main_ui.js').read_text('utf-8'), build_main_ui.build(),
                         'main_ui.js is out of date: edit the UI parts or icons and run '
                         'python3 tools/build_main_ui.py')

    def test_check_mode_reports_a_stale_file(self):
        result = subprocess.run([sys.executable, str(ROOT / 'tools/build_main_ui.py'), '--check'],
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_parts_are_pieces_of_one_function(self):
        parts = sorted((ROOT / 'modules/dock_folders/ui').glob('*.js'))
        self.assertTrue(parts[0].read_text('utf-8').splitlines()[1].startswith('(() => {'))
        self.assertTrue(parts[-1].read_text('utf-8').rstrip().endswith('})();'))

    def test_replacement_module_svg_is_validated_and_themed(self):
        with tempfile.TemporaryDirectory() as tmp:
            icons = Path(tmp) / 'icons'
            shutil.copytree(build_main_ui.ICONS, icons)
            svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">{}</svg>'
            monitors = icons / 'monitors.svg'
            monitors.write_text(svg.format('<circle cx="32" cy="32" r="7" fill="#9d66ff"/>'), 'utf-8')
            script = build_main_ui.build(icons=icons)
            self.assertIn('"module:screens": ["svg",{"viewBox":"0 0 64 64"},'
                          '[["circle",{"cx":"32","cy":"32","r":"7","fill":"var(--fw-accent)"},[]]]]', script)
            imported = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="-20 40 400 200">'
                        '<rect x="-20" y="40" width="400" height="200" fill="currentColor"/></svg>')
            monitors.write_text(imported, 'utf-8')
            script = build_main_ui.build(icons=icons)
            self.assertIn('"module:screens": ["svg",{"viewBox":"0 0 64 64",'
                          '"transform":"translate(15.8 19.4) scale(0.09)"},'
                          '[["rect",{"x":"-20","y":"40","width":"400","height":"200","fill":"var(--fw-accent)"},[]]]]', script)
            monitors.write_text(imported.replace('viewBox="-20 40 400 200"', 'width="400px" height="200"'), 'utf-8')
            self.assertIn('"transform":"translate(14 23) scale(0.09)"', build_main_ui.build(icons=icons))
            monitors.write_text(svg.format('<script/>'), 'utf-8')
            with self.assertRaisesRegex(SystemExit, r'monitors\.svg: .*<script>'):
                build_main_ui.build(icons=icons)

    def test_framework_import_fits_and_preserves_the_theme(self):
        source = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 256">'
                  '<rect width="512" height="256" fill="currentColor"/></svg>')
        icon = build_main_ui.framework_artwork(source)
        self.assertIn(b'width="1024" height="1024" viewBox="0 0 64 64"', icon)
        self.assertIn(b'transform="translate(1 16.5) scale(0.12109375)"', icon)
        self.assertIn(b'inkscape:label="FrameWork artwork"', icon)
        self.assertIn(b'fill="#9d66ff"', icon)

    def test_flat_magenta_creates_a_themed_gradient_for_fills_and_strokes(self):
        source = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 256">'
                  '<rect id="icon-artwork-gradient" width="512" height="256" fill="#ff00ff"/>'
                  '<path d="M0 128h512" stroke="rgb(255, 0, 255)" fill="none"/>'
                  '<circle cx="256" cy="128" r="16" fill="#17283b"/></svg>')
        icon = build_main_ui.framework_artwork(source)
        self.assertIn(b'id="icon-artwork-gradient-1" gradientUnits="userSpaceOnUse"', icon)
        self.assertIn(b'x1="0" y1="0" x2="512" y2="256"', icon)
        self.assertIn(b'fill="url(#icon-artwork-gradient-1)"', icon)
        self.assertIn(b'stroke="url(#icon-artwork-gradient-1)"', icon)
        self.assertIn(b'stop-color="#30b9ff"', icon)
        self.assertIn(b'stop-color="#9d66ff"', icon)
        self.assertIn(b'fill="#17283b"', icon)
        script = build_main_ui.build(replacement=('monitors.svg', source))
        self.assertIn('"stop-color":"var(--fw-accent-blue)"', script)
        self.assertIn('"stop-color":"var(--fw-accent)"', script)
        self.assertNotIn('#ff00ff', script)

    def test_palette_overrides_are_independent_and_survive_the_next_module_build(self):
        source = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
                  '<path d="M20 10H44L54 20V44L44 54H20L10 44V20Z" fill="#101c2b" stroke="#ff00ff"/>'
                  '<circle cx="32" cy="32" r="7" fill="#17283b"/></svg>')
        palette = ['--gradient-start', '30b9ff', '--gradient-end', 'f2c078',
                   '--background', '#ff00ff', '--face', 'f2c078']
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            icons = root / 'icons'
            shutil.copytree(build_main_ui.ICONS, icons)
            artist = root / 'art.svg'
            artist.write_text(source, 'utf-8')
            panel, logo = root / 'main_ui.js', root / 'framework.svg'
            with patch.multiple(build_main_ui, ICONS=icons, OUTPUT=panel, FRAMEWORK_ICON=logo):
                self.assertEqual(build_main_ui.main(['--replace', 'framework', str(artist), *palette]), 0)
                self.assertEqual(build_main_ui.main(['--replace', 'monitors', str(artist), *palette]), 0)
                self.assertEqual(build_main_ui.main(['--check']), 0)
            for artwork in (logo, icons / 'monitors.svg'):
                svg = artwork.read_text('utf-8')
                self.assertIn('stop-color="rgb(48.0,185,255)"', svg)
                self.assertIn('stop-color="#f2c078"', svg)
                self.assertIn('fill="rgb(255.0,0,255)"', svg)
                self.assertIn('fill="#f2c078"', svg)
            script = panel.read_text('utf-8')
            self.assertIn('"stop-color":"rgb(48.0,185,255)"', script)
            self.assertIn('"fill":"rgb(255.0,0,255)"', script)
            themed = build_main_ui.build(replacement=('monitors.svg', source.encode()))
            self.assertIn('"fill":"var(--fw-surface-raised)"', themed)

    def test_icon_tool_works_with_only_the_script_and_a_palette(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tool = root / 'icon_artwork.py'
            shutil.copyfile(ROOT / 'framework' / tool.name, tool)
            command = [sys.executable, '-I', '-S', str(tool)]
            subprocess.run([*command, 'template', 'art.svg'], cwd=root, check=True, capture_output=True, timeout=10)
            source = (root / 'art.svg').read_bytes()
            tree = ET.fromstring(source)
            self.assertEqual(len(tree.findall('.//{*}path')), 1)
            self.assertEqual(len(tree.find("./{*}g[@id='face']")), 0)
            (root / 'face.svg').write_text(
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="10 -20 100 50">'
                '<path d="M10 -20H110L60 30Z" fill="#000"/><circle cx="60" cy="-5" r="4" fill="#fff"/>'
                '</svg>', 'utf-8')
            subprocess.run([*command, 'template', 'with-face.svg', '--face-artwork', 'face.svg'],
                           cwd=root, check=True, capture_output=True, timeout=10)
            editable = ET.parse(root / 'with-face.svg').getroot().find("./{*}g[@id='face']")
            self.assertEqual(editable.find('./{*}g').get('transform'), 'translate(10.4 30.2) scale(0.36)')
            self.assertEqual(editable.find('.//{*}path').get('d'), 'M10 -20H110L60 30Z')
            (root / 'colours.json').write_text(
                '{"gradient-start":"16A6A0","gradient-end":"F2C078","background":"142032","face":"F2C078"}', 'utf-8')
            render = [*command, 'render', 'art.svg', 'icon.svg', '--palette', 'colours.json',
                      '--face-artwork', 'face.svg']
            subprocess.run([*render, '--face', 'E96B58'], cwd=root, check=True, capture_output=True, timeout=10)
            self.assertEqual((root / 'art.svg').read_bytes(), source)
            result = (root / 'icon.svg').read_bytes()
            for colour in (b'stop-color="#16a6a0"', b'stop-color="#f2c078"', b'fill="#142032"', b'fill="#e96b58"'):
                self.assertIn(colour, result)
            self.assertIn(b'fill="#ffffff"', result)
            face = ET.fromstring(result).find("./{*}g[@id='face']/{*}g")
            self.assertEqual(face.get('fill'), '#e96b58')
            self.assertEqual(face.find('./{*}path').attrib, {'d': 'M10 -20H110L60 30Z', 'fill': '#e96b58'})
            conflict = subprocess.run([*command, 'template', 'face.svg'], cwd=root, capture_output=True, timeout=10)
            self.assertEqual(conflict.returncode, 2)
            self.assertIn(b'already exists', conflict.stderr)
            self.assertIn(b'M10 -20H110L60 30Z', (root / 'face.svg').read_bytes())
            (root / 'colours.json').write_text('{"face": 42}', 'utf-8')
            invalid = subprocess.run(render, cwd=root, capture_output=True, timeout=10)
            self.assertEqual(invalid.returncode, 2)
            self.assertIn(b'hex colour', invalid.stderr)
            self.assertEqual((root / 'icon.svg').read_bytes(), result)

    def test_replace_or_clear_an_older_face_without_changing_the_base(self):
        legacy = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
            '<defs><linearGradient id="paint"><stop offset="0" stop-color="#fff"/></linearGradient></defs>'
            '<path id="frame" d="M10 10H54V54H10Z" fill="url(#paint)"/>'
            '<g id="face"><path d="M28 20H36L44 28V36L36 44H28L20 36V28Z" fill="#17283b"/></g>'
            '</svg>'
        )
        custom = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">'
            '<defs><linearGradient id="paint"><stop offset="0" stop-color="#17283b"/></linearGradient>'
            '<radialGradient id="highlight" href="#paint"/></defs>'
            '<path d="M4 4H28L16 28Z" fill="url(#highlight)" stroke="#ff00ff"/>'
            '</svg>'
        )
        palette = {'face': '#f2c078'}
        old = ET.fromstring(legacy)
        base = old.find("./{*}path[@id='frame']").attrib
        preserved = ET.fromstring(render_svg(legacy, palette)).find("./{*}g[@id='face']/{*}path")
        self.assertEqual(preserved.get('fill'), '#f2c078')
        updated = ET.fromstring(render_svg(legacy, palette, face_source=custom))
        self.assertEqual(updated.find("./{*}path[@id='frame']").attrib, base)
        face = updated.find("./{*}g[@id='face']")
        self.assertEqual(face.find('.//{*}path').get('d'), 'M4 4H28L16 28Z')
        radial = face.find('.//{*}radialGradient')
        paint = next(gradient for gradient in face.findall('.//{*}linearGradient')
                     if '#' + gradient.get('id') == radial.get('{http://www.w3.org/1999/xlink}href'))
        self.assertNotEqual(paint.get('id'), 'paint')
        self.assertEqual(paint.find('./{*}stop').get('stop-color'), '#f2c078')
        diagonal = face.find('.//{*}path').get('stroke')
        self.assertTrue(any(diagonal == f"url(#{g.get('id')})" and g.get('x2') == '32'
                            for g in face.findall('.//{*}linearGradient')))
        cleared = ET.fromstring(render_svg(legacy, palette, clear_face=True))
        self.assertEqual(cleared.find("./{*}path[@id='frame']").attrib, base)
        self.assertEqual(len(cleared.find("./{*}g[@id='face']")), 0)


if __name__ == '__main__':
    unittest.main()
