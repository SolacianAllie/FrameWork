"""Backup and restore of FrameWork's own configuration on the Frame.

A backup is one JSON document holding FrameWork's settings files. Pairing tokens, logs and
anything outside FrameWork's configuration folder are never included.
"""
import json
import time
from pathlib import Path
from . import storage

KIND = 'framework-backup'
# Settings files in ~/.config/framework that describe the user's setup.
FRAME_FILES = ('layout.json', 'native_panel.json', 'splash.json', 'pc_vr_saved.json', 'frame_vr_saved.json')
MAX_FILE_BYTES = 512 * 1024
MAX_BACKUPS = 20


def collect(directory, version=''):
    """A backup document for the settings files that exist and parse."""
    files = {}
    for name in FRAME_FILES:
        path = Path(directory) / name
        try:
            if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_FILE_BYTES:
                continue
            value = json.loads(path.read_text('utf-8'))
        except (OSError, ValueError, UnicodeError):
            continue
        if isinstance(value, dict):
            files[name] = value
    return {'kind': KIND, 'schema': 1, 'device': 'frame', 'version': version,
            'created_at': int(time.time()), 'files': files}


def checked(bundle):
    """The files of a backup document that restore may write, or ValueError."""
    if (not isinstance(bundle, dict) or bundle.get('kind') != KIND or bundle.get('schema') != 1 or
            bundle.get('device') != 'frame' or not isinstance(bundle.get('files'), dict)):
        raise ValueError('This is not a FrameWork Frame backup')
    files = {name: value for name, value in bundle['files'].items()
             if name in FRAME_FILES and isinstance(value, dict)}
    if not files or len(json.dumps(files)) > len(FRAME_FILES) * MAX_FILE_BYTES:
        raise ValueError('The backup holds no FrameWork settings')
    return files


def save(folder, bundle):
    """Write a backup document into `folder`, keeping the newest MAX_BACKUPS."""
    folder = Path(folder)
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    target = folder / time.strftime('FrameWork-frame-backup-%Y%m%d-%H%M%S.json', time.localtime(bundle['created_at']))
    storage.write_json(target, bundle, indent=1)
    for old in saved(folder)[MAX_BACKUPS:]:
        old.unlink(missing_ok=True)
    return target


def saved(folder):
    """Backup files in `folder`, newest first."""
    try:
        found = [path for path in Path(folder).iterdir()
                 if path.name.startswith('FrameWork-frame-backup-') and path.suffix == '.json'
                 and path.is_file() and not path.is_symlink()]
    except OSError:
        return []
    return sorted(found, key=lambda path: path.name, reverse=True)


def load(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > len(FRAME_FILES) * MAX_FILE_BYTES:
        raise ValueError('The backup file is unavailable')
    try:
        return json.loads(path.read_text('utf-8'))
    except (OSError, ValueError, UnicodeError) as exc:
        raise ValueError('The backup file cannot be read') from exc
