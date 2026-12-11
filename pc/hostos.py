"""What differs between the PCs FrameWork runs on: folders, Steam's place, processes and services.

Standard library only: the companion service, screensctl.py and the window all use it.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

WINDOWS = os.name == 'nt'
PC_GUI_UNIT = 'framework-pc-gui.service'
# Child processes of a windowless program would each flash a console on Windows.
NO_WINDOW = {'creationflags': 0x08000000} if WINDOWS else {}


def _local_app_data():
    return Path(os.environ.get('LOCALAPPDATA') or Path.home() / 'AppData/Local')


def config_home():
    """XDG_CONFIG_HOME wins on Windows too: the tests and the screenshot tool point it elsewhere."""
    if os.environ.get('XDG_CONFIG_HOME'):
        return Path(os.environ['XDG_CONFIG_HOME'])
    return _local_app_data() if WINDOWS else Path.home() / '.config'


def state_dir():
    """FrameWork PC's own settings and state: the pairing, its token and each feature's choices."""
    return config_home() / 'framework-pc'


def use_shared_modules(folder):
    """Puts the Frame's modules the PC app shares (pc/app-files.txt) on the import path: they sit
    beside the app's own files once installed, and in ../framework in this repository."""
    folder = Path(folder).resolve()
    shared = folder if (folder / 'storage.py').is_file() else folder.parent / 'framework'
    if str(shared) not in sys.path:
        sys.path.insert(1, str(shared))


def cache_dir():
    if WINDOWS:
        return _local_app_data() / 'framework-pc/cache'
    return Path.home() / '.cache/framework-pc'


def documents():
    """The user's Documents folder (Windows may keep it in OneDrive)."""
    if WINDOWS:
        import winproc
        found = winproc.documents()
        if found:
            return Path(found)
    return Path.home() / 'Documents'


def user_tag():
    """Names this user in machine-wide names (local sockets)."""
    if hasattr(os, 'getuid'):
        return str(os.getuid())
    return re.sub(r'[^A-Za-z0-9_-]', '_', os.environ.get('USERNAME') or 'user')


# ---- Steam ---------------------------------------------------------------------------------

def _steam_roots(home):
    """Where Steam keeps its files: the packages of the distributions differ."""
    yield home / '.local/share/Steam'
    for link in ('.steam/root', '.steam/steam', '.steam/debian-installation'):
        yield home / link
    yield home / '.var/app/com.valvesoftware.Steam/.local/share/Steam'
    yield home / 'snap/steam/common/.local/share/Steam'


def steam_root(home=None):
    home = Path(home or Path.home())
    if os.environ.get('FRAMEWORK_PC_STEAM'):
        return Path(os.environ['FRAMEWORK_PC_STEAM'])
    if WINDOWS:
        import winproc
        found = winproc.registry(r'Software\Valve\Steam', 'SteamPath')
        return Path(found) if found else Path(os.environ.get('ProgramFiles(x86)', r'C:\Program Files (x86)')) / 'Steam'
    for root in _steam_roots(home):
        if (root / 'steamapps').is_dir():
            # (Processes are compared by their real path.)
            return root.resolve() if root.is_symlink() else root
    return home / '.local/share/Steam'


def openvr_paths():
    """SteamVR's own record of where it is: {'runtime': [...], 'config': [...]}, or {}."""
    path = (_local_app_data() if WINDOWS else config_home()) / 'openvr/openvrpaths.vrpath'
    try:
        if path.stat().st_size > 65536:
            return {}
        value = json.loads(path.read_text('utf-8'))
    except (OSError, ValueError):
        return {}
    if not isinstance(value, dict):
        return {}
    return {key: [entry for entry in value[key] if isinstance(entry, str) and entry]
            for key in ('runtime', 'config') if isinstance(value.get(key), list)}


def steam_libraries(steam):
    """Steam's library folders (the games may be on another drive)."""
    found = [Path(steam)]
    try:
        text = (Path(steam) / 'steamapps/libraryfolders.vdf').read_text('utf-8', 'replace')
    except OSError:
        return found
    for path in re.findall(r'"path"\s+"((?:[^"\\]|\\.)+)"', text):
        path = Path(path.replace('\\\\', '\\'))
        if path not in found:
            found.append(path)
    return found


def steamvr_runtime(steam):
    """SteamVR's folder, in whichever library it is."""
    for library in steam_libraries(steam):
        runtime = library / 'steamapps/common/SteamVR'
        if runtime.is_dir():
            return runtime
    return Path(steam) / 'steamapps/common/SteamVR'


# ---- The Windows installation ----------------------------------------------------------------
# FrameWork-PC-Setup.exe installs per user (tools/windows/framework-pc.iss):
#   ROOT/runtimes/<runtime id>/   Python with PySide6, shared by the versions that use it
#   ROOT/versions/<version>/app/  this folder: the app's files and windows-install.json
#   ROOT/current.json             the version the shortcuts and sign-in entries start
# Each version has its own folder, so an update never replaces a file that is running.
INSTALL_MARKER = 'windows-install.json'
CURRENT_FILE = 'current.json'
RUN_TRAY, RUN_COMPANION = 'FrameWork PC', 'FrameWork PC companion'


def windows_install(here=None):
    """The packaged Windows install this copy runs from, or None (a source run, or Linux):
    {'root', 'app', 'version', 'runtime', 'python', 'pythonw'}."""
    app = Path(here) if here else Path(__file__).resolve().parent
    try:
        info = json.loads((app / INSTALL_MARKER).read_text('utf-8'))
    except (OSError, ValueError):
        return None
    if not isinstance(info, dict) or not all(isinstance(info.get(key), str) and re.fullmatch(r'[\w.+-]+', info[key])
                                             for key in ('version', 'runtime')):
        return None
    if (app.name, app.parent.name, app.parent.parent.name) != ('app', info['version'], 'versions'):
        return None  # a staged copy, not an installed one
    root = app.parents[2]
    runtime = root / 'runtimes' / info['runtime']
    return {'root': root, 'app': app, 'version': info['version'], 'runtime': info['runtime'],
            'python': runtime / 'python.exe', 'pythonw': runtime / 'pythonw.exe'}


def install_command(install, script, *args):
    """The command line that starts one of the installed app's scripts without a console."""
    return subprocess.list2cmdline([str(install['pythonw']), '-I', str(install['app'] / script), *args])


def current_install(root):
    """The version the installer last made current (its windows_install()), or None."""
    try:
        app = Path(json.loads((Path(root) / CURRENT_FILE).read_text('utf-8'))['app'])
    except (OSError, ValueError, KeyError, TypeError):
        return None
    install = windows_install(app)
    return install if install and install['root'] == Path(root) else None


# ---- FrameWork's own companion service -------------------------------------------------------

def pc_gui_installed():
    return not WINDOWS and (config_home() / 'systemd/user' / PC_GUI_UNIT).is_file()


def login_start_available():
    """Whether Start on Login can be changed: the systemd user units, or the Windows install."""
    return windows_install() is not None if WINDOWS else pc_gui_installed()


def set_login_start(enabled):
    """Windows: starts the tray at sign-in (or stops doing so) through the HKCU Run key."""
    import winproc
    install = windows_install()
    if install is None:
        raise RuntimeError('Start on Login needs FrameWork PC installed with its setup program')
    winproc.set_run_entry(RUN_TRAY, install_command(install, 'framework_gui.py', '--login') if enabled else None)


def pc_gui_login_enabled():
    if WINDOWS:
        if windows_install() is None:
            return None
        import winproc
        return winproc.run_entry(RUN_TRAY) is not None
    if not pc_gui_installed():
        return None
    try:
        status = subprocess.run(['systemctl', '--user', 'is-enabled', PC_GUI_UNIT],
                                capture_output=True, text=True, timeout=3, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    state = status.stdout.strip()
    return state == 'enabled' if state in ('enabled', 'disabled', 'enabled-runtime') else None


def restart_companion():
    """Runs the companion service afresh (a new pairing token); raises when it cannot."""
    if not WINDOWS:
        subprocess.run(['systemctl', '--user', 'restart', 'framework-pc.service'],
                       check=True, capture_output=True, timeout=15)
        return
    import winproc
    script = Path(__file__).resolve().parent / 'framework_pc.py'
    winproc.stop_python(script.name)
    start_companion(script)


def start_companion(script, python=None):
    """Windows: the service as a program of its own, without a window."""
    start_detached([str(python or sys.executable), '-I', str(script)])


def start_detached(command):
    """Windows: a program that outlives this one, without a console window."""
    script = next((part for part in command if part.endswith('.py')), command[0])
    subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     close_fds=True, cwd=str(Path(script).parent),
                     creationflags=0x08000000 | 0x00000200)  # no window, its own process group


def ensure_companion():
    """Windows: starts the companion service if it is not running (nothing keeps it running there
    as systemd does on Linux: the sign-in entry starts it, and so does opening the app)."""
    if not WINDOWS:
        return
    import winproc
    script = Path(__file__).resolve().parent / 'framework_pc.py'
    if script.is_file() and not winproc.python_running(script.name):
        start_companion(script)


def start_installed_version():
    """Windows, after an update: starts the version the installer made current, which takes over
    from this one (framework_gui.py --replace). Returns why it could not, or ''."""
    install = windows_install()
    current = current_install(install['root']) if install else None
    if current is None:
        return 'The updated FrameWork PC could not be found. Open it from the Start menu.'
    try:
        start_detached([str(current['pythonw']), '-I', str(current['app'] / 'framework_gui.py'), '--replace'])
    except OSError as exc:
        return str(exc)[:180]
    return ''
