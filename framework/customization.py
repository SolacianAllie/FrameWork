"""Scoped FrameWork themes and locally installed Steam startup movies."""
import colorsys
import hashlib
import itertools
import json
import re
import shutil
import subprocess
import uuid
from urllib.parse import quote
from pathlib import Path
try:
    from . import storage
except ImportError:  # installed on its own beside the PC app (pc/app-files.txt)
    import storage

THEMES = {
    'classic': {'name': 'Classic', 'colors': {'passthrough': '#0500ff'}},
    'ember': {'name': 'Ember', 'colors': {
        'passthrough': '#ff6f00',
        'accent': '#ffae70', 'accent-soft': '#744733', 'blue': '#f47b73',
        'surface': '#251a1b', 'surface-raised': '#382629', 'control': '#513239',
        'control-hover': '#75454d', 'border': '#a46c64', 'focus': '#ffd1aa',
        'selected': '#70434b', 'scroll-thumb': '#a45d58'}},
    'mint': {'name': 'Mint', 'colors': {
        'passthrough': '#00ffa1',
        'accent': '#7ee2bd', 'accent-soft': '#245b57', 'blue': '#65bde8',
        'surface': '#102b30', 'surface-raised': '#1b3c41', 'control': '#28505a',
        'control-hover': '#39727b', 'border': '#578b8e', 'focus': '#b5fff0',
        'selected': '#286b69', 'scroll-thumb': '#62a8a6'}},
    'nature': {'name': 'Nature', 'colors': {
        'passthrough': '#a5ff00',
        'accent': '#c7e88a', 'accent-soft': '#506a38', 'blue': '#91d7be',
        'surface': '#17251e', 'surface-raised': '#24382b', 'control': '#34513b',
        'control-hover': '#487250', 'border': '#76977b', 'focus': '#e2ffb5',
        'selected': '#3f633e', 'scroll-thumb': '#8dbb78'}},
    'ocean': {'name': 'Ocean', 'colors': {
        'passthrough': '#00e8ff',
        'accent': '#8ce5ee', 'accent-soft': '#23566b', 'blue': '#6ab7ff',
        'surface': '#0d2335', 'surface-raised': '#18354a', 'control': '#254e69',
        'control-hover': '#326c8c', 'border': '#5c94a9', 'focus': '#b5f7ff',
        'selected': '#245b75', 'scroll-thumb': '#5ca9c0'}},
    'moonlight': {'name': 'Moonlight', 'colors': {
        'passthrough': '#3c00ff',
        'accent': '#d5c8ff', 'accent-soft': '#51466d', 'blue': '#8cbcff',
        'surface': '#171827', 'surface-raised': '#25273d', 'control': '#363a55',
        'control-hover': '#4b5274', 'border': '#767eab', 'focus': '#eee7ff',
        'selected': '#514b7a', 'scroll-thumb': '#8d89b9'}},
    'hev': {'name': 'HEV', 'colors': {
        'passthrough': '#ff8f00',
        'accent': '#ffb454', 'accent-soft': '#754415', 'blue': '#ff8c32',
        'surface': '#151515', 'surface-raised': '#252321', 'control': '#3d3227',
        'control-hover': '#65472a', 'border': '#a8743e', 'focus': '#ffd395',
        'selected': '#67431c', 'scroll-thumb': '#c77b2a',
        'text': '#fff4e6', 'inactive': '#b9a99a'}},
    'contrast': {'name': 'High contrast', 'colors': {
        'passthrough': '#ffcb00',
        'accent': '#ffdc55', 'accent-soft': '#62531c', 'blue': '#81d6ff',
        'surface': '#070a10', 'surface-raised': '#171d28', 'control': '#26364b',
        'control-hover': '#3c5877', 'border': '#b5c6d9', 'focus': '#ffffff',
        'selected': '#4e430d', 'scroll-thumb': '#ffdc55', 'text': '#ffffff',
        'inactive': '#c7d2de'}},
}

MAX_SOURCE_BYTES = 80 * 1024 * 1024
MAX_DURATION = 120
KEYBOARD_COLOR_SOURCES = {'background': 'surface', 'key': 'surface-raised', 'label': 'text',
                          'special': 'control', 'highlight': 'accent', 'active': 'selected',
                          'hover': 'accent', 'pressed': 'accent'}
THEME_COLORS = ('accent', 'accent-soft', 'blue', 'surface', 'surface-raised',
                'control', 'control-hover', 'border', 'focus', 'selected',
                'scroll-thumb', 'text', 'inactive', 'passthrough', *('keyboard-' + role for role in KEYBOARD_COLOR_SOURCES))
CLASSIC_COLORS = {
    'accent': '#a675ff', 'accent-soft': '#7050b8', 'blue': '#30b9ff',
    'surface': '#111e2c', 'surface-raised': '#1a2e42', 'control': '#29445e',
    'control-hover': '#40739a', 'border': '#547b9a', 'focus': '#9ad5ff',
    'selected': '#353365', 'scroll-thumb': '#6555b5', 'text': '#f4f8ff',
    'inactive': '#8795a5', 'passthrough': '#0500ff',
}
HEX_COLOR = re.compile(r'^#[0-9a-fA-F]{6}$')
MAX_USER_THEMES = 20


def passthrough_hue(colors):
    """The Room View tint hue (0-1, as SteamVR stores it) a theme defines: its passthrough colour,
    or for a custom theme made before themes had one, its accent's hue."""
    color = colors.get('passthrough') or colors.get('accent') or CLASSIC_COLORS['passthrough']
    red, green, blue = (int(color[index:index + 2], 16) / 255 for index in (1, 3, 5))
    hue, saturation, _ = colorsys.rgb_to_hsv(red, green, blue)
    if saturation < 0.1:  # grey has no hue; SteamVR's own default instead of red
        return passthrough_hue(CLASSIC_COLORS)
    return round(hue, 3)


def _hue_color(hue):
    red, green, blue = colorsys.hsv_to_rgb(hue, 1, 1)
    return '#%02x%02x%02x' % (round(red * 255), round(green * 255), round(blue * 255))


def theme_catalog(customization=None):
    """Every theme with its effective colours. A built-in theme the user edited keeps only the
    changed colours in `overrides`; it is marked `edited` and carries its `defaults` for Reset."""
    customization = customization or {}
    overrides = customization.get('overrides', {})
    builtins = [{'id': key, 'name': value['name'], 'colors': {**value['colors'], **overrides.get(key, {})},
                 'builtin': True, 'edited': bool(overrides.get(key)), 'defaults': value['colors']}
                for key, value in THEMES.items()]
    profiles = [dict(profile, builtin=False, colors={
        'passthrough': _hue_color(passthrough_hue(profile['colors'])), **profile['colors']})
        for profile in customization.get('profiles', [])]
    return builtins + profiles


def theme_colors(customization):
    theme = customization.get('theme', 'classic')
    return next((item['colors'] for item in theme_catalog(customization) if item['id'] == theme), {})


def validate_theme_colors(colors):
    if (not isinstance(colors, dict) or not colors or set(colors) - set(THEME_COLORS) or
            any(not isinstance(color, str) or not HEX_COLOR.fullmatch(color)
                for color in colors.values())):
        raise ValueError('Use six-digit hex colors such as #30b9ff')


def validate_overrides(overrides):
    if not isinstance(overrides, dict) or set(overrides) - set(THEMES):
        raise ValueError('Invalid theme edits')
    for colors in overrides.values():
        validate_theme_colors(colors)


def validate_theme_profile(profile):
    if not isinstance(profile, dict) or set(profile) != {'id', 'name', 'colors'}:
        raise ValueError('Invalid theme profile')
    if not isinstance(profile['id'], str) or not re.fullmatch(r'user_[0-9a-f]{32}', profile['id']):
        raise ValueError('Invalid theme ID')
    if not isinstance(profile['name'], str) or not 1 <= len(profile['name'].strip()) <= 40:
        raise ValueError('Theme name must be 1–40 characters')
    validate_theme_colors(profile['colors'])


def save_theme(customization, name, colors, theme_id=None, create_id=None):
    if theme_id in THEMES:
        # A built-in theme keeps its name; only the colours that differ from its own are stored.
        validate_theme_colors(colors)
        base = {**CLASSIC_COLORS, **THEMES[theme_id]['colors']}
        changed = {key: color.lower() for key, color in colors.items() if color.lower() != base.get(key, '').lower()}
        overrides = customization.setdefault('overrides', {})
        if changed:
            overrides[theme_id] = changed
        else:
            overrides.pop(theme_id, None)
        return theme_id
    profiles = customization.setdefault('profiles', [])
    if theme_id is None:
        # A desktop can create a theme offline and select it before sending either change.
        if create_id is not None and (not isinstance(create_id, str) or not re.fullmatch(r'user_[0-9a-f]{32}', create_id)):
            raise ValueError('Invalid custom theme ID')
        if len(profiles) >= MAX_USER_THEMES and not any(p['id'] == create_id for p in profiles):
            raise ValueError('Theme limit reached (20)')
        theme_id = create_id or 'user_' + uuid.uuid4().hex
    elif not any(profile['id'] == theme_id for profile in profiles):
        raise ValueError('Unknown custom theme')
    if not isinstance(name, str) or not isinstance(colors, dict):
        raise ValueError('Invalid theme')
    profile = {'id': theme_id, 'name': name.strip(), 'colors': colors}
    validate_theme_profile(profile)
    if (any(item['id'] != theme_id and item['name'].casefold() == profile['name'].casefold()
            for item in profiles) or
            profile['name'].casefold() in {theme['name'].casefold() for theme in THEMES.values()}):
        raise ValueError('A theme already has that name')
    for index, item in enumerate(profiles):
        if item['id'] == theme_id:
            profiles[index] = profile
            break
    else:
        profiles.append(profile)
    return theme_id


def reset_theme(customization, theme_id):
    """A built-in theme back to its own colours."""
    if theme_id not in THEMES:
        raise ValueError('Only a built-in theme can be reset')
    customization.setdefault('overrides', {}).pop(theme_id, None)


def delete_theme(customization, theme_id):
    profiles = customization.setdefault('profiles', [])
    if not any(item['id'] == theme_id for item in profiles):
        raise ValueError('Unknown custom theme')
    customization['profiles'] = [item for item in profiles if item['id'] != theme_id]
    if customization.get('theme') == theme_id:
        customization['theme'] = 'classic'


def steamui_dir(home=None):
    return Path(home or Path.home()) / '.local/share/Steam/steamui'


def movie_override_dir(home=None):
    return Path(home or Path.home()) / '.local/share/Steam/config/uioverrides/movies'


MANAGED_MOVIE = re.compile(r'^framework_([A-Za-z0-9_]+)_([0-9a-f]{16})\.webm$')
DEFAULT_MOVIE_FOLDER = '~/Documents/FrameWork/Boot_Videos'
MAX_IMPORTABLE = 40


def movie_source_dir(folder=DEFAULT_MOVIE_FOLDER, home=None):
    """Resolve a configured source folder without letting the UI browse outside the user home."""
    home = Path(home or Path.home()).resolve()
    if not isinstance(folder, str) or not folder.strip() or len(folder) > 512:
        raise ValueError('Choose a folder under your home folder')
    raw = Path(folder.strip().replace('~/', str(home) + '/', 1))
    path = (raw if raw.is_absolute() else home / raw).resolve()
    if not path.is_relative_to(home) or path == home or path.is_relative_to(movie_override_dir(home)):
        raise ValueError('Choose a folder under your home folder, outside Steam’s movie folder')
    return path


def save_movie_folder(folder, home=None):
    path = movie_source_dir(folder, home)
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    return '~/' + path.relative_to(Path(home or Path.home()).resolve()).as_posix()


def readable_name(stem, fallback):
    """A file's name as a label, in its own capitals: underscores and dashes become spaces, and only
    a name with no capitals at all gets one at its start ("oled_startup" is "Oled startup";
    "MyBoot_HD" stays "MyBoot HD")."""
    words = re.sub(r'[_\s-]+', ' ', stem).strip()
    if not words:
        return fallback
    return words if words != words.lower() else words[:1].upper() + words[1:]


def movie_name(filename, originals=None):
    """A readable label: FrameWork's own imports drop their prefix and content hash. A copy
    imported before names kept their capitals is named after its original (`originals`: the
    import folder's stems by their lower-case import name), when that is still there."""
    managed = MANAGED_MOVIE.fullmatch(filename)
    stem = managed.group(1) if managed else Path(filename).stem
    if managed and originals and stem == stem.lower():
        stem = originals.get(stem, stem)
    return readable_name(stem, 'Movie')


def import_stem(stem):
    """The part of an imported copy's file name that comes from its original's (capitals kept)."""
    return re.sub(r'[^A-Za-z0-9]+', '_', stem).strip('_')[:40] or 'movie'


def movie_originals(folder=DEFAULT_MOVIE_FOLDER, home=None):
    """The import folder's WebM stems by the lower-case name an older import gave its copy."""
    try:
        base = movie_source_dir(folder, home)
        paths = list(itertools.islice(base.iterdir(), 500)) if base.is_dir() else []
    except (OSError, ValueError):
        return {}
    return {import_stem(path.stem).lower(): import_stem(path.stem) for path in paths
            if path.suffix.lower() == '.webm'}


def movie_catalog(home=None, folder=None):
    """Steam's startup movies and the installed custom ones. `folder`: the import folder, whose
    files name copies imported before names kept their capitals."""
    steamui = steamui_dir(home)
    originals = movie_originals(folder, home) if folder else {}
    entries = []
    for source, directory in [('Steam', steamui / 'movies'),
                              ('Custom', movie_override_dir(home))]:
        if not directory.is_dir():
            continue
        for path in sorted(directory.glob('*.webm')):
            if not path.is_file() or path.is_symlink():
                continue
            if source == 'Steam' and 'startup' not in path.stem.lower():
                continue
            try:
                size = path.stat().st_size
            except OSError:
                continue
            url = ('/movies/' if source == 'Steam' else '/uioverrides/movies/') + quote(path.name)
            entries.append({'id': source.lower() + ':' + path.name,
                            'name': movie_name(path.name, originals),
                            'filename': path.name, 'source': source, 'steam_url': url,
                            'file_url': path.resolve().as_uri(), 'selectable': source == 'Custom',
                            'managed': source == 'Custom' and bool(MANAGED_MOVIE.fullmatch(path.name)),
                            'bytes': size})
    return entries[:80]


def importable_movies(home=None, folder=DEFAULT_MOVIE_FOLDER):
    """WebM files directly in the configured folder, newest first."""
    home = Path(home or Path.home())
    base = movie_source_dir(folder, home)
    if not base.is_dir():
        return []
    found, seen = [], set()
    for path in base.iterdir():
        try:
            if path.is_symlink() or not path.is_file() or path.suffix.lower() != '.webm':
                continue
            stat = path.stat()
        except OSError:
            continue
        if path in seen or not 0 < stat.st_size <= MAX_SOURCE_BYTES:
            continue
        seen.add(path)
        found.append((stat.st_mtime, {'path': str(path), 'name': movie_name(path.name),
                                      'folder': str(base.relative_to(home)), 'bytes': stat.st_size}))
    found.sort(key=lambda item: item[0], reverse=True)
    return [entry for _, entry in found[:MAX_IMPORTABLE]]


def remove_movie(filename, home=None):
    """Delete a clip FrameWork imported; Steam's own and hand-placed clips are left alone."""
    if not isinstance(filename, str) or not MANAGED_MOVIE.fullmatch(filename):
        raise ValueError('Only videos FrameWork imported can be removed here')
    target = movie_override_dir(home) / filename
    if target.is_symlink() or not target.is_file():
        raise ValueError('That video is no longer installed')
    target.unlink()


def _probe(path):
    result = subprocess.run(['ffprobe', '-v', 'error', '-show_entries',
                             'format=duration:stream=codec_type,codec_name,width,height',
                             '-of', 'json', str(path)], capture_output=True, text=True, timeout=8,
                            check=True)
    data = json.loads(result.stdout)
    duration = float(data.get('format', {}).get('duration', 0))
    videos = [stream for stream in data.get('streams', []) if stream.get('codec_type') == 'video']
    audio = [stream for stream in data.get('streams', []) if stream.get('codec_type') == 'audio']
    if not 0 < duration <= MAX_DURATION or len(videos) != 1 or videos[0].get('codec_name') not in ('vp8', 'vp9', 'av1'):
        raise ValueError('Use a WebM video up to 2 minutes with VP8, VP9, or AV1 video')
    if not 0 < videos[0].get('width', 0) <= 1920 or not 0 < videos[0].get('height', 0) <= 1200:
        raise ValueError('Video resolution must be at most 1920 × 1200')
    if any(stream.get('codec_name') not in ('vorbis', 'opus') for stream in audio):
        raise ValueError('WebM audio must use Vorbis or Opus')


def import_movie(source, home=None):
    if not isinstance(source, str) or not source or len(source) > 1024:
        raise ValueError('Enter a local WebM file path')
    path = Path(source).expanduser().resolve(strict=True)
    home = Path(home or Path.home()).resolve()
    if not path.is_relative_to(home) or not path.is_file() or path.suffix.lower() != '.webm':
        raise ValueError('Choose a WebM file under your home folder')
    if path.stat().st_size > MAX_SOURCE_BYTES:
        raise ValueError('Video must be 80 MB or smaller')
    _probe(path)
    target_dir = movie_override_dir(home)
    target_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not target_dir.resolve().is_relative_to(home):
        raise ValueError('Steam movie folder is outside your home folder')
    if shutil.disk_usage(target_dir).free < path.stat().st_size + 32 * 1024 * 1024:
        raise ValueError('Not enough free space to import this video')
    digest_state = hashlib.sha256()
    with path.open('rb') as input_file:
        for block in iter(lambda: input_file.read(1024 * 1024), b''):
            digest_state.update(block)
    digest = digest_state.hexdigest()[:16]
    filename = f'framework_{import_stem(path.stem)}_{digest}.webm'
    target = target_dir / filename
    if target.exists():
        return filename
    # The same video imported before (its name then in lower case, or since renamed): that copy.
    for existing in target_dir.glob(f'framework_*_{digest}.webm'):
        if MANAGED_MOVIE.fullmatch(existing.name) and existing.is_file() and not existing.is_symlink():
            return existing.name
    storage.copy_file(path, target, sync=True)
    return filename
