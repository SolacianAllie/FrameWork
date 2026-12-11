"""Small, safe file helpers for FrameWork's own settings and state, on the Frame and on the PC.

Every write replaces its file in one step (a temporary file beside it, then a rename), so a reader,
a crash or a full disk leaves either the old file or the new one, never part of one. The temporary
file is removed when anything fails. FrameWork's files are private: a folder made here is 0700 and
a file 0600, unless the caller asks for another mode (a file another program reads).

Standard library only, and no package imports: the PC app ships this file on its own beside its
other modules (pc/install-pc.sh, tools/build_windows.py)."""
import contextlib
import json
import os
import shutil
import tempfile
from pathlib import Path

PRIVATE_FOLDER = 0o700
PRIVATE_FILE = 0o600
READ_ERRORS = (OSError, ValueError, UnicodeError)


def read_json(path, default=None, kind=None):
    """The JSON value in `path`; `default` when the file is missing, unreadable or not JSON, or,
    given `kind` (a type or a tuple of types), when its value is not one."""
    try:
        value = json.loads(Path(path).read_text('utf-8'))
    except READ_ERRORS:
        return default
    if kind is not None and not isinstance(value, kind):
        return default
    return value


@contextlib.contextmanager
def replacing(path, mode=PRIVATE_FILE, sync=False):
    """Yields a binary stream; on leaving, the stream's contents replace `path` in one step. With
    `sync`, the file and the rename are on the disk before it returns."""
    path = Path(path)
    path.parent.mkdir(mode=PRIVATE_FOLDER, parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix=f'.{path.name}.', suffix='.tmp', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            yield stream
            if sync:
                stream.flush()
                os.fsync(stream.fileno())
        os.chmod(temp, mode)
        os.replace(temp, path)
        if sync and os.name != 'nt':  # the rename itself survives a power cut (Windows cannot open a folder)
            folder = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(folder)
            finally:
                os.close(folder)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(temp)
        raise


def write_bytes(path, data, mode=PRIVATE_FILE, sync=False):
    """Replaces `path` with `data` in one step."""
    with replacing(path, mode, sync) as stream:
        stream.write(data)


def write_text(path, text, mode=PRIVATE_FILE, sync=False):
    write_bytes(path, text.encode('utf-8'), mode, sync)


def write_json(path, value, indent=None, mode=PRIVATE_FILE, sync=False):
    """Replaces `path` with `value` as JSON (and a final newline)."""
    write_text(path, json.dumps(value, indent=indent) + '\n', mode, sync)


def copy_file(source, target, mode=PRIVATE_FILE, sync=False):
    """Replaces `target` with a copy of `source` in one step."""
    with replacing(target, mode, sync) as output, Path(source).open('rb') as stream:
        shutil.copyfileobj(stream, output, 1024 * 1024)
