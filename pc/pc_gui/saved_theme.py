"""The Frame's theme as this PC last saw it, and FrameWork's icon in its colours.

The window and the tray start in this theme, so the PC app looks the same while the Frame is away.
The icon is drawn for the tray (framework.svg) and, under a name of its own for each colouring, for
the app launcher and the taskbar: desktops keep an icon they have loaded by its path, so a file
recoloured in place can stay in the old colours there.
"""
import hashlib
import json
import os
import re
from pathlib import Path
import storage
from customization import CLASSIC_COLORS
from .common import HERE, ICON, ICON_TEMPLATE, STATE_DIR, parse_frame_theme
from .offline import OFFLINE_FILE
from .widgets import themed_svg

THEME_FILE = STATE_DIR / 'theme.json'
LAUNCHER = (Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share') /
            'applications/org.framework.PCCompanion.desktop')


def save_theme(name, colors, path=None):
    """Keeps a theme the Frame just sent. Written only when it changed."""
    path = path or THEME_FILE
    text = json.dumps({'name': name, 'colors': {key: colors[key] for key in sorted(CLASSIC_COLORS)}}) + '\n'
    try:
        if path.read_text('utf-8') == text:
            return
    except (OSError, UnicodeError):
        pass
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    storage.write_text(path, text, 0o600)


def saved_theme(path=None, offline=None):
    """(name, colors) as the Frame last sent them, or None when it never has."""
    try:
        data = json.loads((path or THEME_FILE).read_text('utf-8'))
        name, colors = data['name'], {**CLASSIC_COLORS, **data['colors']}
        if (not isinstance(name, str) or not 0 < len(name) <= 40 or set(colors) != set(CLASSIC_COLORS) or
                not all(isinstance(v, str) and re.fullmatch(r'#[0-9a-fA-F]{6}', v) for v in colors.values())):
            raise ValueError('Invalid saved theme')
        return name, colors
    except (OSError, ValueError, KeyError, TypeError):
        pass
    # Before v1.1.1-beta.2 the theme was only in the state kept for Frame Controls.
    try:
        state = json.loads((offline or OFFLINE_FILE).read_text('utf-8'))['state']
        return parse_frame_theme(json.dumps(state['config']).encode())
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def _point_launcher(launcher, folder, icon):
    """Gives the app's launcher entry this icon, unless its icon is not one of FrameWork's own."""
    try:
        lines = launcher.read_text('utf-8').splitlines(keepends=True)
    except (OSError, UnicodeError):
        return
    for number, line in enumerate(lines):
        if line.startswith('Icon='):
            current = line[len('Icon='):].strip()
            if current != str(icon) and current.startswith('/') and Path(current).resolve().is_relative_to(folder):
                lines[number] = f'Icon={icon}\n'
                storage.write_text(launcher, ''.join(lines), 0o644)
            return


def install_icon(colors, launcher=None):
    """Draws the installed icon in these colours, for the tray and for the launcher and taskbar.
    Does nothing in a source tree. Raises OSError or ValueError."""
    if ICON_TEMPLATE.parent != HERE or ICON.parent != HERE:
        return
    svg = themed_svg(ICON_TEMPLATE.read_text('utf-8'), colors)
    try:
        current = ICON.read_text('utf-8')
    except FileNotFoundError:
        current = None
    if current != svg:
        storage.write_text(ICON, svg, 0o644)
    folder = HERE / 'icons'
    own = folder / ('framework-' + hashlib.sha256(svg.encode()).hexdigest()[:12] + '.svg')
    folder.mkdir(mode=0o755, exist_ok=True)
    if not own.is_file():
        storage.write_text(own, svg, 0o644)
    _point_launcher(launcher or LAUNCHER, HERE, own)
    for old in folder.glob('framework-*.svg'):
        if old != own:
            old.unlink(missing_ok=True)
