#!/usr/bin/env python3
"""Builds modules/dock_folders/main_ui.js from its UI parts and module SVGs.

main_ui.js runs as one script in Steam's overlay, the native panel, the PC app and its preview.
The build checks and embeds the artwork from modules/dock_folders/icons/.

    python3 tools/build_main_ui.py          # write main_ui.js
    python3 tools/build_main_ui.py --check  # exit 1 if main_ui.js is out of date
    python3 tools/build_main_ui.py --replace monitors artist.svg
    python3 tools/build_main_ui.py --replace framework logo.svg
"""
import argparse
import json
import math
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from framework.app_icon import VIEWBOX, check  # noqa: E402
from framework.icon_artwork import (DEFAULT_COLOURS, INKSCAPE, IconError, add_gradient, add_palette_arguments,  # noqa: E402
                                    apply_palette, palette_from_args, serialize_svg, svg_element)

PARTS = ROOT / 'modules/dock_folders/ui'
ICONS = ROOT / 'modules/dock_folders/icons'
FRAMEWORK_ICON = ROOT / 'native/framework.svg'
OUTPUT = ROOT / 'modules/dock_folders/main_ui.js'
BANNER = '// Built by tools/build_main_ui.py from modules/dock_folders/ui/ and icons/.\n'
MODULE_ICONS = {
    'home': 'apps.svg',
    'cooling': 'cooling.svg',
    'diagnostics': 'diagnostics.svg',
    'devices': 'devices.svg',
    'controls': 'controls.svg',
    'screens': 'monitors.svg',
    'customization': 'customization.svg',
    'capture': 'capture.svg',
    'playspaces': 'playspaces.svg',
    'tweaks': 'tweaks.svg',
    'manage': 'settings.svg',
    'accessibility': 'keyboard.svg',
}
THEME_COLOURS = {
    'face': 'var(--fw-surface)',
    'background': 'var(--fw-surface-raised)',
    'blue': 'var(--fw-accent-blue)',
    'accent': 'var(--fw-accent)',
    'edge': 'var(--fw-accent)',
}


def fit_canvas(tree, size=36):
    attributes = tree[1]
    if attributes['viewBox'] == VIEWBOX:
        return
    x, y, width, height = map(float, attributes['viewBox'].split())
    scale = size / max(width, height)
    offset_x = 32 - width * scale / 2 - x * scale
    offset_y = 32 - height * scale / 2 - y * scale
    if not all(map(math.isfinite, (scale, offset_x, offset_y))) or scale == 0:
        raise IconError('The SVG canvas has coordinates too large or too small to fit')
    fit = f'translate({offset_x:.12g} {offset_y:.12g}) scale({scale:.12g})'
    attributes['transform'] = (fit + ' ' + attributes.get('transform', '')).rstrip()
    attributes['viewBox'] = VIEWBOX


def framework_artwork(source, palette=None):
    tree, _ = check(source, any_canvas=True)
    add_gradient(tree)
    fit_canvas(tree, size=62)
    apply_palette(tree, {**DEFAULT_COLOURS, **(palette or {})}, current_colour_role='accent')
    tree[1].pop('viewBox')
    root = ET.Element('svg', {
        'xmlns:inkscape': INKSCAPE,
        'width': '1024', 'height': '1024', 'viewBox': VIEWBOX,
    })
    ET.SubElement(root, 'title').text = 'FrameWork'

    root.append(svg_element(['g', {**tree[1], 'inkscape:groupmode': 'layer',
                                   'inkscape:label': 'FrameWork artwork'}, tree[2]]))
    output = serialize_svg(root)
    check(output)
    return output


def module_source(source, palette):
    """Save fixed paint choices with the module so they survive subsequent builds."""
    tree, _ = check(source, any_canvas=True)
    add_gradient(tree)
    apply_palette(tree, {**DEFAULT_COLOURS, **palette}, current_colour_role='accent')
    root = svg_element(tree)
    root.set('width', '1024')
    root.set('height', '1024')
    return serialize_svg(root)


def module_artwork(icons, replacement):
    lines = ['  const MODULE_ARTWORK = {']
    for page, filename in MODULE_ICONS.items():
        try:
            source = replacement[1] if replacement and replacement[0] == filename else (icons / filename).read_bytes()
            tree, _ = check(source, any_canvas=True)
            add_gradient(tree)
            fit_canvas(tree)
        except (IconError, OSError, UnicodeError) as exc:
            raise SystemExit(f'{filename}: {exc}') from None
        apply_palette(tree, THEME_COLOURS, current_colour_role='accent')
        lines.append(f'    "module:{page}": {json.dumps(tree, separators=(",", ":"))},')
    return '\n'.join([*lines, '  };', ''])


def build(parts=PARTS, icons=ICONS, replacement=None):
    files = sorted(parts.glob('*.js'))
    if not files:
        raise SystemExit('No parts in ' + str(parts))
    text = BANNER
    for path in files:
        part = path.read_text('utf-8')
        if not part.endswith('\n'):
            raise SystemExit(path.name + ' must end with a newline')
        text += f'  // ── ui/{path.name} ──\n' + part
        if path.name == '00-start.js':
            text += module_artwork(icons, replacement)
    return text


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check', action='store_true', help='check that the generated script is current')
    mode.add_argument('--replace', nargs=2, metavar=('ICON', 'SVG'), help='replace a module icon or the FrameWork logo')
    add_palette_arguments(parser)
    args = parser.parse_args(argv)
    try:
        palette = palette_from_args(args)
    except (argparse.ArgumentTypeError, OSError, UnicodeError, ValueError) as exc:
        parser.error(str(exc))
    if (args.palette is not None or palette) and not args.replace:
        parser.error('palette options require --replace ICON SVG')
    replacement = None
    if args.replace:
        name, source = args.replace
        filename = name.removesuffix('.svg') + '.svg'
        if filename != FRAMEWORK_ICON.name and filename not in MODULE_ICONS.values():
            names = [FRAMEWORK_ICON.name, *MODULE_ICONS.values()]
            parser.error('choose an icon from ' + ', '.join(Path(icon).stem for icon in names))
        try:
            artwork = Path(source).read_bytes()
            if filename == FRAMEWORK_ICON.name:
                FRAMEWORK_ICON.write_bytes(framework_artwork(artwork, palette))
                print('Replaced native/framework.svg.')
                return 0
            replacement = filename, module_source(artwork, palette) if palette else artwork
        except (IconError, OSError, UnicodeError) as exc:
            parser.error(str(exc))
    text = build(icons=ICONS, replacement=replacement)
    if args.check:
        current = OUTPUT.read_text('utf-8') if OUTPUT.exists() else ''
        if current != text:
            print('main_ui.js is out of date: run python3 tools/build_main_ui.py', file=sys.stderr)
            return 1
        return 0
    if replacement:
        (ICONS / replacement[0]).write_bytes(replacement[1])
    OUTPUT.write_text(text, 'utf-8')
    if replacement:
        print(f'Replaced {replacement[0]} and rebuilt {OUTPUT.name}.')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
