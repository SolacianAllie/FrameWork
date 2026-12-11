"""Bounded, user-owned clipboard, file and diagnostic helpers for the desktop companion."""
import io
import json
import os
import shutil
import subprocess
import zipfile
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_CONTENT_ROOT = '~/Documents/FrameWork'
DEFAULT_TRANSFER_FOLDER = DEFAULT_CONTENT_ROOT + '/Transfer'
DEFAULT_PC_TRANSFER_FOLDER = DEFAULT_TRANSFER_FOLDER
CONTENT_SUBFOLDERS = {'transfer': 'Transfer', 'logs': 'Logs',
                      'boot_videos': 'Boot_Videos', 'splash_images': 'Splash_Images',
                      'screenshots': 'Screenshots', 'recordings': 'Recordings'}


def content_folders(root):
    """Keep content paths tied to one configurable root on either device."""
    root = root.rstrip('/')
    return {kind: root + '/' + name if name else root
            for kind, name in CONTENT_SUBFOLDERS.items()}


MAX_CLIPBOARD = 256 * 1024
MAX_TRANSFER_FILE = 2 * 1024 * 1024 * 1024


def validate_pc_folder(raw):
    if not isinstance(raw, str) or len(raw) > 512 or any(ord(char) < 32 for char in raw):
        raise ValueError('Invalid PC transfer folder')
    if raw.startswith('~/'):
        parts = raw[2:].split('/')
    elif raw.startswith('/'):
        parts = raw[1:].split('/')
    else:
        raise ValueError('Use an absolute PC folder or a path starting with ~/')
    if not parts or any(part in ('', '.', '..') for part in parts):
        raise ValueError('Invalid PC transfer folder')
    return raw


def transfer_folder(raw, create=False):
    if (not isinstance(raw, str) or not raw.startswith('~/') or len(raw) > 512 or
            any(part in ('', '.', '..') for part in raw[2:].split('/'))):
        raise ValueError('Use a folder under your home directory, starting with ~/')
    path = Path.home() / raw[2:]
    if path.is_symlink() or not path.resolve().is_relative_to(Path.home().resolve()):
        raise ValueError('Transfer folder must stay under your home directory')
    if create:
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
    return path


def browser_directory(root, relative=''):
    root = Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError('Transfer folder is unavailable')
    if not isinstance(relative, str) or len(relative) > 512 or any(ord(c) < 32 or ord(c) == 127 for c in relative):
        raise ValueError('Invalid transfer subfolder')
    parts = relative.split('/') if relative else []
    if any(part in ('', '.', '..') for part in parts):
        raise ValueError('Invalid transfer subfolder')
    target = root.joinpath(*parts)
    if target.is_symlink() or not target.resolve().is_relative_to(root.resolve()) or not target.is_dir():
        raise ValueError('Transfer subfolder is unavailable')
    return target


def browser_name(name):
    if (not isinstance(name, str) or not 1 <= len(name) <= 255 or name in ('.', '..') or
            '/' in name or '\\' in name or any(ord(c) < 32 or ord(c) == 127 for c in name)):
        raise ValueError('Invalid file or folder name')
    return name


def create_directory(root, relative, name):
    target = browser_directory(root, relative) / browser_name(name)
    target.mkdir(mode=0o700)
    return target


def delete_entries(root, relative, names):
    if not isinstance(names, list) or not 1 <= len(names) <= 20 or len(set(map(str, names))) != len(names):
        raise ValueError('Select 1–20 distinct items to delete')
    directory = browser_directory(root, relative)
    targets = []
    for name in names:
        target = directory / browser_name(name)
        if target.is_symlink() or not target.exists() or not target.resolve().is_relative_to(Path(root).resolve()):
            raise ValueError('Selected item is unavailable')
        if not target.is_file() and not target.is_dir():
            raise ValueError('Only files and folders can be deleted')
        targets.append(target)
    for target in targets:
        if target.is_dir():
            shutil.rmtree(target)
        else:
            target.unlink()


# Where an interrupted transfer (rsync --partial-dir) waits beside its destination.
PARTIAL_DIR = '.framework-partial'


def browse_path(raw):
    """A folder anywhere on the Frame, for the PC's Files pane: `~`, `~/…` or an absolute path."""
    if not isinstance(raw, str) or not raw or len(raw) > 1024 or any(ord(c) < 32 or ord(c) == 127 for c in raw):
        raise ValueError('Invalid folder')
    if raw == '~' or raw.startswith('~/'):
        path = Path.home().joinpath(*[part for part in raw[2:].split('/') if part])
    elif raw.startswith('/'):
        path = Path(raw)
    else:
        raise ValueError('Use a folder starting with / or ~/')
    if '..' in path.parts:
        raise ValueError('Invalid folder')
    path = path.resolve()
    if not path.is_dir():
        raise ValueError('That folder does not exist on the Frame')
    return path


def writable_path(raw):
    """New folders and deletions stay under the home folder (the rest of SteamOS is the system's)."""
    path = browse_path(raw)
    if not path.is_relative_to(Path.home().resolve()):
        raise ValueError('New folders and deletions on the Frame are kept to your home folder')
    return path


def list_path(raw):
    target = browse_path(raw)
    try:
        listing = _listing(target)
    except PermissionError:
        raise ValueError('That folder cannot be read') from None
    return {'path': str(target), 'writable': target.is_relative_to(Path.home().resolve()), **listing}


def list_files(folder, relative=''):
    root = transfer_folder(folder, create=True)
    target = browser_directory(root, relative)
    return {'folder': folder, 'relative': relative, **_listing(target)}


def _listing(target):
    files = []
    directories = []
    for path in sorted(target.iterdir(), key=lambda item: item.name.casefold()):
        if len(files) + len(directories) >= 300:
            break
        if path.is_symlink() or any(ord(char) < 32 or ord(char) == 127 for char in path.name):
            continue
        if path.name == PARTIAL_DIR:  # interrupted transfers waiting for a resume
            continue
        if path.is_dir():
            directories.append({'name': path.name})
            continue
        if not path.is_file():
            continue
        size = path.stat().st_size
        if 0 <= size <= MAX_TRANSFER_FILE:
            files.append({'name': path.name, 'path': str(path), 'size': size})
    return {'directories': directories, 'files': files}


def _command_text(args):
    try:
        result = subprocess.run(args, capture_output=True, timeout=12, check=False)
        return result.stdout[-2 * 1024 * 1024:].decode('utf-8', errors='replace')
    except (OSError, subprocess.TimeoutExpired) as exc:
        return str(exc)


def diagnostic_archive():
    """Return a ZIP with bounded user logs; no layout, pairing token or clipboard content."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('manifest.json', json.dumps({
            'created_utc': datetime.now(timezone.utc).isoformat(),
            'host': os.uname().nodename,
            'sources': ['framework.service', 'framey.service', 'Steam console tail'],
        }, indent=2))
        for unit in ('framework.service', 'framey.service'):
            archive.writestr(unit + '.log', _command_text(
                ['journalctl', '--user', '-u', unit, '-n', '1200', '--no-pager', '--output=short-iso']))
        try:  # incident captures (Diagnostics), already redacted; only on the Frame
            from .incidents import Recorder
            incidents = zipfile.ZipFile(io.BytesIO(Recorder(Path.home() / '.config/framework/incidents').archive()))
            for name in incidents.namelist():
                archive.writestr(name, incidents.read(name))
        except (ImportError, OSError, ValueError, zipfile.BadZipFile):
            pass
        steam = Path.home() / '.local/share/Steam/logs/console-linux.txt'
        if steam.is_file() and not steam.is_symlink():
            with steam.open('rb') as stream:
                stream.seek(max(0, steam.stat().st_size - 1024 * 1024))
                archive.writestr('steam-console-tail.log', stream.read(1024 * 1024))
    if out.tell() > 8 * 1024 * 1024:
        raise ValueError('Diagnostic archive is too large')
    return out.getvalue()
