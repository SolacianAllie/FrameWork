"""User-owned SteamOS boot image overrides for Steam Frame."""
import hashlib
import itertools
import struct
import zlib
from pathlib import Path

from . import storage
from .customization import readable_name

DEFAULT_SPLASH_FOLDER = '~/Documents/FrameWork/Splash_Images'
MAX_SPLASH_BYTES = 20 * 1024 * 1024
SLOTS = {'background': 'bg.png', 'logo': 'logo.png'}
_IMAGE_CACHE = {}


def source_dir(folder=DEFAULT_SPLASH_FOLDER, home=None):
    home = Path(home or Path.home()).resolve()
    if not isinstance(folder, str) or not folder.startswith('~/') or len(folder) > 512:
        raise ValueError('Choose a folder under your home folder')
    path = (home / folder[2:]).resolve()
    if path == home or not path.is_relative_to(home):
        raise ValueError('Choose a folder under your home folder')
    return path


def save_folder(folder, home=None):
    path = source_dir(folder, home)
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    return '~/' + path.relative_to(Path(home or Path.home()).resolve()).as_posix()


def image_info(path):
    """Validate the complete PNG before offering it for a boot image."""
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError('Choose a PNG image up to 20 MB')
    stat = path.stat()
    if not 0 < stat.st_size <= MAX_SPLASH_BYTES:
        raise ValueError('Choose a PNG image up to 20 MB')
    key = (str(path), stat.st_ino, stat.st_size, stat.st_mtime_ns)
    if key in _IMAGE_CACHE:
        return dict(_IMAGE_CACHE[key])
    with path.open('rb') as stream:
        if stream.read(8) != b'\x89PNG\r\n\x1a\n':
            raise ValueError('Choose a valid PNG image')
        header = stream.read(8)
        if len(header) != 8 or header[:4] != struct.pack('>I', 13) or header[4:] != b'IHDR':
            raise ValueError('Choose a valid PNG image')
        ihdr = stream.read(13)
        crc = stream.read(4)
        if len(ihdr) != 13 or crc != struct.pack('>I', zlib.crc32(b'IHDR' + ihdr)):
            raise ValueError('Choose a valid PNG image')
        width, height, depth, color, compression, filter_method, interlace = struct.unpack('>IIBBBBB', ihdr)
        if compression or filter_method or interlace not in (0, 1):
            raise ValueError('Choose a valid PNG image')
        compressed = bytearray()
        ended = False
        while stream.tell() < stat.st_size:
            chunk_header = stream.read(8)
            if len(chunk_header) != 8:
                break
            length, kind = struct.unpack('>I4s', chunk_header)
            if length > MAX_SPLASH_BYTES or length > stat.st_size - stream.tell() - 4:
                break
            data = stream.read(length)
            checksum = stream.read(4)
            if len(data) != length or checksum != struct.pack('>I', zlib.crc32(kind + data)):
                break
            if kind == b'IDAT':
                compressed.extend(data)
            elif kind == b'IEND':
                ended = length == 0 and stream.tell() == stat.st_size
                break
        if not ended or not compressed:
            raise ValueError('Choose a complete PNG image')
    if (width, height) != (2048, 2048) or depth != 8 or color not in (2, 6):
        raise ValueError('Use a 2048 × 2048, 8-bit RGB or RGBA PNG')
    channels = 3 if color == 2 else 4
    passes = ((0, 0, 1, 1),) if interlace == 0 else (
        (0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4),
        (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2))
    rows = []
    for x, y, dx, dy in passes:
        pw = max(0, (width - x + dx - 1) // dx)
        ph = max(0, (height - y + dy - 1) // dy)
        if pw and ph:
            rows.extend([1 + pw * channels] * ph)
    expected = sum(rows)
    decoder = zlib.decompressobj()
    try:
        pixels = decoder.decompress(compressed, expected + 1)
    except zlib.error as exc:
        raise ValueError('Choose a complete PNG image') from exc
    if len(pixels) != expected or not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
        raise ValueError('Choose a complete PNG image')
    offset = 0
    for row_length in rows:
        if pixels[offset] > 4:
            raise ValueError('Choose a valid PNG image')
        offset += row_length
    result = {'width': width, 'height': height, 'bytes': stat.st_size}
    if len(_IMAGE_CACHE) > 64:
        _IMAGE_CACHE.clear()
    _IMAGE_CACHE[key] = result
    return dict(result)


def image_list(folder=DEFAULT_SPLASH_FOLDER, home=None):
    base = source_dir(folder, home)
    if not base.is_dir():
        return []
    found = []
    for path in itertools.islice(base.iterdir(), 300):
        if path.suffix.lower() != '.png':
            continue
        try:
            info = image_info(path)
        except (OSError, ValueError):
            continue
        try:
            modified = int(path.stat().st_mtime)  # lets a copy elsewhere tell a replaced file
        except OSError:
            continue
        found.append({'path': str(path), 'name': readable_name(path.stem, 'Splash'),
                      'file_url': path.as_uri(), 'modified': modified, **info})
    return sorted(found, key=lambda item: item['name'].casefold())[:40]


def _paths(home):
    home = Path(home or Path.home()).resolve()
    override = home / '.config/steamos/boot-images'
    state = home / '.config/framework/splash.json'
    if (not override.resolve().is_relative_to(home) or
            not state.parent.resolve().is_relative_to(home)):
        raise ValueError('Splash image folders must remain under your home folder')
    return override, state


def _digest(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def status(folder=DEFAULT_SPLASH_FOLDER, home=None):
    override, state = _paths(home)
    managed = storage.read_json(state, {}, dict)
    slots = {}
    for slot, name in SLOTS.items():
        target = override / name
        entry = managed.get(slot, {})
        managed_now = (target.is_file() and not target.is_symlink() and
                       isinstance(entry, dict) and entry.get('digest') == _digest(target))
        # `source`: the file in the folder this slot was set from, so the pickers can show it.
        source = entry.get('source', '') if managed_now and isinstance(entry.get('source', ''), str) else ''
        slots[slot] = {'installed': target.is_file(), 'managed': managed_now, 'source': source}
    return {'folder': folder, 'images': image_list(folder, home), 'slots': slots}


def set_image(slot, source, folder=DEFAULT_SPLASH_FOLDER, home=None):
    if slot not in SLOTS or not isinstance(source, str):
        raise ValueError('Choose a splash image and destination')
    base = source_dir(folder, home)
    path = Path(source)
    if path.is_symlink() or path.parent.resolve() != base or path.suffix.lower() != '.png':
        raise ValueError('Choose an image in the saved folder')
    image_info(path)
    override, state = _paths(home)
    target = override / SLOTS[slot]
    manifest = storage.read_json(state, {}, dict)
    entry = manifest.get(slot, {})
    if target.is_symlink() or (target.exists() and entry and entry.get('digest') != _digest(target)):
        raise ValueError('This splash image was changed outside FrameWork; review it before replacing')
    backup = state.parent / ('splash-original-' + SLOTS[slot])
    original = bool(entry.get('original')) if isinstance(entry, dict) and entry else target.is_file()
    if target.is_file() and not entry:
        storage.copy_file(target, backup)
    storage.copy_file(path, target)
    manifest[slot] = {'digest': _digest(target), 'original': original, 'source': path.name}
    storage.write_json(state, manifest)
    return status(folder, home)


def restore_image(slot, folder=DEFAULT_SPLASH_FOLDER, home=None):
    if slot not in SLOTS:
        raise ValueError('Choose a splash image destination')
    override, state = _paths(home)
    target = override / SLOTS[slot]
    manifest = storage.read_json(state, {}, dict)
    entry = manifest.get(slot)
    if not isinstance(entry, dict) or not target.is_file() or target.is_symlink() or entry.get('digest') != _digest(target):
        raise ValueError('This image is not managed by FrameWork')
    backup = state.parent / ('splash-original-' + SLOTS[slot])
    if entry.get('original'):
        if not backup.is_file():
            raise ValueError('Original splash image backup is missing')
        storage.copy_file(backup, target)
        backup.unlink()
    else:
        target.unlink()
    del manifest[slot]
    storage.write_json(state, manifest)
    return status(folder, home)
