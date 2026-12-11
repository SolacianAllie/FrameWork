"""Backup and restore of the Frame's rooms: the tracking map and each room's home and boundary.

The Frame's tracking (driver_cv's XRService) maps the space it sees into a persistent world
(`cv/xrservice/serializedmap/persistent_world_<id>.pb`) and keeps one playspace per room in it, under
a room id, in `chaperone_info.vrchap`; `steamvr.vrsettings` ties SteamVR's stationary space to the
world (`XRStationaryReferenceCache`). A Frame reset loses them, and with them every room id that
Playspaces names. A backup is one tar of those files with a manifest; the PC App keeps it inside its
configuration backup zip.

SteamVR holds the files while it runs and writes them again on its own, so a restore is staged and
put in place only while SteamVR is stopped (vrserver and XRService both gone): on the next SteamVR
restart. What it replaces is kept beside the staged copy. Only files under ~/.config/openvr/config
are written; nothing on the read-only system."""
import hashlib
import io
import json
import os
import re
import shutil
import tarfile
import tempfile
import time
from pathlib import Path

KIND = 'framework-rooms'
OPENVR = Path.home() / '.config' / 'openvr' / 'config'
EXPORTS = Path.home() / '.cache' / 'framework' / 'rooms'
STAGE = Path.home() / '.local' / 'share' / 'framework' / 'rooms-restore'
VRCHAP = 'chaperone_info.vrchap'
MAPS = 'cv/xrservice/serializedmap'
SETTINGS = 'steamvr.vrsettings'
REFERENCE = 'XRStationaryReferenceCache'
MAP_NAME = re.compile(r'^persistent_world_[0-9]{1,20}\.pb$')
INCOMING_NAME = re.compile(r'^FrameWork-rooms-[0-9]{8}-[0-9]{6}\.tar$')
MAX_VRCHAP = 4 * 1024 * 1024
MAX_MAP = 768 * 1024 * 1024
MAX_MAPS = 4
MAX_TOTAL = 1024 * 1024 * 1024
STEAMVR = {'vrserver', 'vrcompositor', 'XRService', 'vrmonitor', 'vrstartup'}
KEEP_PREVIOUS = 2


def _member_names(openvr=OPENVR):
    """The files a backup holds, as tar names: the vrchap, then the world maps."""
    names = []
    if (openvr / VRCHAP).is_file():
        names.append(VRCHAP)
    try:
        maps = sorted(path.name for path in (openvr / MAPS).iterdir()
                      if MAP_NAME.fullmatch(path.name) and path.is_file() and not path.is_symlink())
    except OSError:
        maps = []
    return names + [f'{MAPS}/{name}' for name in maps[:MAX_MAPS]]


def rooms_in(vrchap_bytes):
    """The room ids in a vrchap file's contents (ValueError if it is not one)."""
    try:
        data = json.loads(vrchap_bytes)
    except (ValueError, UnicodeError) as exc:
        raise ValueError('The playspace file cannot be read') from exc
    if not isinstance(data, dict) or data.get('jsonid') != 'chaperone_info' or not isinstance(data.get('universes'), list):
        raise ValueError('The playspace file is not SteamVR’s')
    return [str(u.get('universeID')) for u in data['universes'] if isinstance(u, dict) and u.get('universeID')]


def _reference(openvr=OPENVR):
    try:
        value = json.loads((openvr / SETTINGS).read_text('utf-8')).get(REFERENCE)
    except (OSError, ValueError, UnicodeError, AttributeError):
        return None
    return value if isinstance(value, dict) else None


def summary(openvr=OPENVR):
    """What the Frame has now: its room ids and how much a backup would hold."""
    rooms, size = [], 0
    for name in _member_names(openvr):
        path = openvr / name
        try:
            size += path.stat().st_size
            if name == VRCHAP:
                rooms = rooms_in(path.read_bytes())
        except (OSError, ValueError):
            pass
    return {'rooms': rooms, 'bytes': size}


# ---- export ------------------------------------------------------------------------------------
def _clean_exports(folder, keep=None, older=3600):
    try:
        for path in folder.iterdir():
            if path != keep and path.is_file() and time.time() - path.stat().st_mtime > older:
                path.unlink(missing_ok=True)
    except OSError:
        pass


def export(version='', openvr=OPENVR, folder=EXPORTS):
    """A backup tar of the rooms in `folder`; {path, size, sha256, rooms}. A file SteamVR changes
    while it is copied is copied again (three tries)."""
    names = _member_names(openvr)
    if VRCHAP not in names:
        raise ValueError('The Frame has no playspace saved yet')
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    _clean_exports(folder, older=0)
    stamp = time.strftime('%Y%m%d-%H%M%S')
    target = folder / f'FrameWork-rooms-{stamp}.tar'
    for _attempt in range(3):
        files, steady = {}, True
        fd, temp = tempfile.mkstemp(prefix='.rooms-', suffix='.tar', dir=folder)
        try:
            with os.fdopen(fd, 'wb') as stream, tarfile.open(fileobj=stream, mode='w', format=tarfile.PAX_FORMAT) as tar:
                for name in names:
                    path = openvr / name
                    before = path.stat()
                    limit = MAX_VRCHAP if name == VRCHAP else MAX_MAP
                    if before.st_size > limit:
                        raise ValueError(f'{name} is larger than a backup takes')
                    data = path.read_bytes()
                    after = path.stat()
                    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns) or len(data) != after.st_size:
                        steady = False
                        break
                    if name == VRCHAP:
                        rooms = rooms_in(data)
                    files[name] = {'size': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
                    _add(tar, name, data)
                if steady:
                    manifest = {'kind': KIND, 'schema': 1, 'version': version, 'created_at': int(time.time()),
                                'rooms': rooms, 'files': files, 'reference': _reference(openvr)}
                    _add(tar, 'manifest.json', json.dumps(manifest, indent=1).encode())
            if steady:
                os.chmod(temp, 0o600)
                os.replace(temp, target)
                digest = hashlib.sha256()
                with open(target, 'rb') as stream:
                    for block in iter(lambda: stream.read(1 << 20), b''):
                        digest.update(block)
                return {'path': str(target), 'size': target.stat().st_size, 'sha256': digest.hexdigest(),
                        'rooms': rooms}
        finally:
            if os.path.exists(temp):
                os.unlink(temp)
        time.sleep(1)
    raise ValueError('SteamVR kept changing the room data; try again in a moment')


def _add(tar, name, data):
    info = tarfile.TarInfo(name)
    info.size, info.mode, info.mtime = len(data), 0o600, int(time.time())
    tar.addfile(info, io.BytesIO(data))


def remove_export(path, folder=EXPORTS):
    path = Path(path)
    if path.parent == folder and INCOMING_NAME.fullmatch(path.name):
        path.unlink(missing_ok=True)


# ---- restore -----------------------------------------------------------------------------------
def incoming(stage=STAGE):
    """Where the PC App puts a backup tar for restore_from()."""
    return stage / 'incoming'


def read_backup(path):
    """(manifest, {member name: bytes}) of a backup tar, every file checked; ValueError if it is not one."""
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_TOTAL + (1 << 20):
        raise ValueError('The room backup is unavailable')
    allowed = {VRCHAP, 'manifest.json'}
    files = {}
    try:
        with tarfile.open(path, mode='r:') as tar:
            for member in tar:
                name = member.name
                if (not member.isfile() or (name not in allowed and not (
                        name.startswith(MAPS + '/') and MAP_NAME.fullmatch(name[len(MAPS) + 1:]))) or name in files):
                    raise ValueError('The room backup holds an unexpected file')
                limit = MAX_VRCHAP if name in allowed else MAX_MAP
                if member.size > limit or sum(map(len, files.values())) + member.size > MAX_TOTAL:
                    raise ValueError('The room backup is larger than a restore takes')
                files[name] = tar.extractfile(member).read()
    except (tarfile.TarError, OSError) as exc:
        raise ValueError('The room backup cannot be read') from exc
    try:
        manifest = json.loads(files.pop('manifest.json'))
    except (KeyError, ValueError, UnicodeError) as exc:
        raise ValueError('This is not a FrameWork room backup') from exc
    if (not isinstance(manifest, dict) or manifest.get('kind') != KIND or manifest.get('schema') != 1 or
            not isinstance(manifest.get('files'), dict) or set(manifest['files']) != set(files) or VRCHAP not in files):
        raise ValueError('This is not a FrameWork room backup')
    for name, data in files.items():
        if hashlib.sha256(data).hexdigest() != manifest['files'][name].get('sha256'):
            raise ValueError('The room backup is damaged')
    if sum(1 for name in files if name.startswith(MAPS + '/')) > MAX_MAPS:
        raise ValueError('The room backup holds too many maps')
    rooms_in(files[VRCHAP])
    if manifest.get('reference') is not None and not isinstance(manifest['reference'], dict):
        raise ValueError('The room backup is damaged')
    return manifest, files


def restore_from(name, stage=STAGE):
    """Stages an uploaded backup (in incoming()) to be put in place while SteamVR is stopped; its
    manifest. A later one replaces an earlier one not yet in place."""
    if not isinstance(name, str) or not INCOMING_NAME.fullmatch(name):
        raise ValueError('Invalid room backup name')
    upload = incoming(stage) / name
    try:
        manifest, files = read_backup(upload)
        pending = stage / 'pending'
        temp = stage / '.pending-new'
        shutil.rmtree(temp, ignore_errors=True)
        temp.mkdir(mode=0o700, parents=True)
        for member, data in files.items():
            target = temp / member
            target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            target.write_bytes(data)
        (temp / 'manifest.json').write_text(json.dumps(manifest), 'utf-8')
        shutil.rmtree(pending, ignore_errors=True)
        os.replace(temp, pending)
    finally:
        upload.unlink(missing_ok=True)
    return manifest


def pending(stage=STAGE):
    """The manifest of a restore waiting for SteamVR to stop, or None."""
    try:
        return json.loads((stage / 'pending' / 'manifest.json').read_text('utf-8'))
    except (OSError, ValueError, UnicodeError):
        return None


def cancel(stage=STAGE):
    shutil.rmtree(stage / 'pending', ignore_errors=True)


def steamvr_running(proc=Path('/proc')):
    """Whether any SteamVR or tracking process runs (they hold the room files)."""
    try:
        entries = list(proc.iterdir())
    except OSError:
        return True
    for entry in entries:
        if not entry.name.isdigit():
            continue
        try:
            argv0 = (entry / 'cmdline').read_bytes().split(b'\0', 1)[0].decode('utf-8', 'replace')
        except OSError:
            continue
        if os.path.basename(argv0) in STEAMVR:
            return True
    return False


def apply_pending(stage=STAGE, openvr=OPENVR, running=steamvr_running):
    """Puts a staged restore in place if SteamVR is stopped; the manifest applied, or None. The
    files replaced go to stage/previous-<time> (the newest few kept)."""
    manifest = pending(stage)
    if manifest is None or running():
        return None
    source = stage / 'pending'
    keep = stage / time.strftime('previous-%Y%m%d-%H%M%S')
    keep.mkdir(mode=0o700, parents=True, exist_ok=True)
    maps = openvr / MAPS
    current = [VRCHAP] + [f'{MAPS}/{p.name}' for p in (maps.iterdir() if maps.is_dir() else [])
                          if MAP_NAME.fullmatch(p.name) and p.is_file()]
    for name in current:
        if (openvr / name).is_file():
            (keep / name).parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            shutil.copy2(openvr / name, keep / name)
    if (openvr / SETTINGS).is_file():
        shutil.copy2(openvr / SETTINGS, keep / SETTINGS)
    if running():  # SteamVR came back while the old files were kept: next time
        shutil.rmtree(keep, ignore_errors=True)
        return None
    maps.mkdir(parents=True, exist_ok=True)
    restored = set(manifest['files'])
    for name in current:
        if name.startswith(MAPS + '/') and name not in restored:
            (openvr / name).unlink(missing_ok=True)  # another world's map: kept in `keep`
    for name in sorted(restored):
        target = openvr / name
        temp = target.with_name('.' + target.name + '.framework-restore')
        shutil.copyfile(source / name, temp)
        os.replace(temp, target)
    if manifest.get('reference') is not None:
        _set_reference(openvr / SETTINGS, manifest['reference'])
    shutil.rmtree(source, ignore_errors=True)
    (stage / 'last.json').write_text(json.dumps({'applied_at': int(time.time()), 'rooms': manifest.get('rooms', []),
                                                 'kept': keep.name}), 'utf-8')
    previous = sorted((p for p in stage.iterdir() if p.is_dir() and p.name.startswith('previous-')), reverse=True)
    for old in previous[KEEP_PREVIOUS:]:
        shutil.rmtree(old, ignore_errors=True)
    return manifest


def _set_reference(path, value):
    try:
        settings = json.loads(path.read_text('utf-8'))
    except (OSError, ValueError, UnicodeError):
        settings = {}
    if not isinstance(settings, dict):
        settings = {}
    settings[REFERENCE] = value
    temp = path.with_name('.' + path.name + '.framework-restore')
    temp.write_text(json.dumps(settings, indent=3) + '\n', 'utf-8')
    os.replace(temp, path)


def last(stage=STAGE):
    try:
        return json.loads((stage / 'last.json').read_text('utf-8'))
    except (OSError, ValueError, UnicodeError):
        return None
