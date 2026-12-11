"""Custom app icons: search installed icons and user images, and keep chosen copies.

A chosen icon is copied into FrameWork's config folder under a content hash, so it
survives the original being moved or deleted, and the layout only stores that name.
"""
import base64
import hashlib
import os
import re
import time
from pathlib import Path

from . import storage
from .config import ICON_ID, ROOT

ICON_DIR = ROOT / 'icons'
MIME = {'.png': 'png', '.svg': 'svg+xml', '.jpg': 'jpeg', '.jpeg': 'jpeg', '.webp': 'webp', '.gif': 'gif'}
MAX_ICON = 384 * 1024      # a chosen icon (sent with every state update)
MAX_PREVIEW = 48 * 1024    # a search result shown inline; larger files list by name only
MAX_RESULTS = 48
INDEX_SECONDS = 300
HOME = Path.home()


def system_roots():
    data = os.environ.get('XDG_DATA_HOME', str(HOME / '.local/share'))
    return [Path('/usr/share/icons'), Path('/usr/share/pixmaps'), Path(data) / 'icons',
            Path('/var/lib/flatpak/exports/share/icons'), Path(data) / 'flatpak/exports/share/icons']


def file_roots():
    return [HOME / name for name in ('Pictures', 'Downloads', 'Desktop', 'Documents')]


def sniff(data, suffix):
    """True when the bytes really are the image type their extension claims."""
    if suffix == '.png':
        return data.startswith(b'\x89PNG\r\n\x1a\n')
    if suffix in ('.jpg', '.jpeg'):
        return data.startswith(b'\xff\xd8\xff')
    if suffix == '.gif':
        return data[:6] in (b'GIF87a', b'GIF89a')
    if suffix == '.webp':
        return data[:4] == b'RIFF' and data[8:12] == b'WEBP'
    if suffix == '.svg':
        head = data[:4096].lower()
        # Inline SVG is shown via <img>, which never runs scripts; still refuse obvious ones.
        return b'<svg' in head and b'<script' not in data.lower()
    return False


def data_url(path, data):
    return 'data:image/%s;base64,%s' % (MIME[path.suffix.lower()], base64.b64encode(data).decode())


def _size_rank(path):
    """Prefer scalable icons, then the largest raster size up to 256 px."""
    text = str(path)
    if path.suffix.lower() == '.svg':
        return 1000
    match = re.search(r'/(\d+)x\d+/', text)
    size = int(match.group(1)) if match else 48
    return size if size <= 256 else 256 - size / 1000


class Icons:
    def __init__(self, directory=None, system=None, files=None):
        self.directory = Path(directory) if directory else ICON_DIR
        self._system = system
        self._files = files
        self._index = None
        self._indexed = 0.0
        self._cache = {}

    def system_roots(self):
        return [Path(p) for p in self._system] if self._system is not None else system_roots()

    def file_roots(self):
        return [Path(p) for p in self._files] if self._files is not None else file_roots()

    def _system_index(self):
        """Best file per icon name across installed themes and pixmaps (cached)."""
        if self._index is not None and time.monotonic() - self._indexed < INDEX_SECONDS:
            return self._index
        best = {}
        for root in self.system_roots():
            if not root.is_dir():
                continue
            for folder, _dirs, names in os.walk(root, followlinks=False):
                for name in names:
                    path = Path(folder) / name
                    if path.suffix.lower() not in MIME:
                        continue
                    stem = path.stem.lower()
                    rank = _size_rank(path)
                    if stem not in best or rank > best[stem][0]:
                        best[stem] = (rank, path)
        self._index = {stem: path for stem, (_rank, path) in best.items()}
        self._indexed = time.monotonic()
        return self._index

    def _user_files(self):
        found = []
        for root in self.file_roots():
            if not root.is_dir():
                continue
            base = len(root.parts)
            for folder, dirs, names in os.walk(root, followlinks=False):
                depth = len(Path(folder).parts) - base
                dirs[:] = [] if depth >= 2 else [d for d in dirs if not d.startswith('.')]
                for name in names:
                    path = Path(folder) / name
                    if path.suffix.lower() in MIME:
                        found.append(path)
                    if len(found) >= 5000:
                        return found
        return found

    def allowed(self, path):
        """Resolved path when it is a readable image under a permitted root, else None."""
        try:
            real = Path(path).resolve(strict=True)
        except (OSError, RuntimeError, ValueError):
            return None
        if real.suffix.lower() not in MIME or not real.is_file():
            return None
        for root in [*self.system_roots(), *self.file_roots()]:
            try:
                real.relative_to(root.resolve())
                return real
            except (OSError, ValueError):
                continue
        return None

    def _entry(self, path):
        try:
            size = path.stat().st_size
        except OSError:
            return None
        preview = ''
        if size <= MAX_PREVIEW:
            try:
                data = path.read_bytes()
                if sniff(data, path.suffix.lower()):
                    preview = data_url(path, data)
            except OSError:
                pass
        return {'path': str(path), 'name': path.stem, 'preview': preview, 'too_large': size > MAX_ICON}

    def search(self, source, query):
        typed = query.strip() if isinstance(query, str) else ''
        if len(typed) > 255:
            raise ValueError('Search is too long')
        query = typed.lower()
        if typed.startswith(('/', '~')):
            # A typed path: show that file if it is a permitted image.
            path = self.allowed(Path(typed).expanduser())
            entry = path and self._entry(path)
            return [entry] if entry else []
        if source == 'system':
            index = self._system_index()
            names = sorted(index, key=lambda n: (not n.startswith(query), len(n), n))
            matches = [index[n] for n in names if query in n] if query else [index[n] for n in names]
        elif source == 'files':
            def newest(path):
                try:
                    return -path.stat().st_mtime
                except OSError:
                    return 0
            files = sorted(self._user_files(), key=newest)
            matches = [p for p in files if query in p.name.lower()]
        else:
            raise ValueError('Unknown icon source')
        results = []
        for path in matches:
            entry = self._entry(path)
            if entry:
                results.append(entry)
            if len(results) >= MAX_RESULTS:
                break
        return results

    def save(self, path):
        """Copies a permitted image into FrameWork's icon folder; returns its icon ID."""
        real = self.allowed(path)
        if not real:
            raise ValueError('Choose an image from installed icons, Pictures, Downloads, Desktop or Documents')
        data = real.read_bytes()
        if len(data) > MAX_ICON:
            raise ValueError('That image is larger than %d KB' % (MAX_ICON // 1024))
        suffix = '.jpg' if real.suffix.lower() == '.jpeg' else real.suffix.lower()
        if not sniff(data, suffix):
            raise ValueError('That file is not a valid image')
        icon_id = hashlib.sha256(data).hexdigest()[:20] + suffix
        self.directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        target = self.directory / icon_id
        if not target.exists():
            storage.write_bytes(target, data)
        return icon_id

    def url(self, icon_id):
        if not isinstance(icon_id, str) or not ICON_ID.fullmatch(icon_id):
            return ''
        if icon_id not in self._cache:
            try:
                data = (self.directory / icon_id).read_bytes()
            except OSError:
                return ''
            self._cache[icon_id] = data_url(Path(icon_id), data) if len(data) <= MAX_ICON else ''
        return self._cache[icon_id]

    def prune(self, keep):
        """Deletes saved icons no layout entry uses any more."""
        if not self.directory.is_dir():
            return
        for path in self.directory.iterdir():
            if ICON_ID.fullmatch(path.name) and path.name not in keep:
                try:
                    path.unlink()
                except OSError:
                    pass
                self._cache.pop(path.name, None)
