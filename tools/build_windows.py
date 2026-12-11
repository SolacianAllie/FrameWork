#!/usr/bin/env python3
"""Builds FrameWork-PC-Setup.exe, FrameWork PC's Windows installer (run on Windows x64).

    python tools/build_windows.py OUT_DIR [--cache DIR] [--iscc PATH\\ISCC.exe]
    python tools/build_windows.py --stage-app DIR    (the app's files only, on any system: for tests)
    python tools/build_windows.py --screens DIR      (only the Monitors helper, into DIR\\native)

It stages Python (python-build-standalone, the build the Linux AppImage uses) with PySide6, the
app's files as pc/install-pc.sh installs them on Linux, the Frame's install archive, the Monitors
helper (built with Visual Studio's C++ tools against Qt's MSVC build) and the icon, then compiles tools/windows/framework-pc.iss with Inno Setup 6 (installed into the cache when
--iscc is not given). Every download is pinned to its SHA-256.
"""
import argparse
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON = ('cpython-3.14.10+20261124-x86_64-pc-windows-msvc-install_only_stripped.tar.gz',
          '72d45d2d16c509293999550c684003b0411ab9ec6e473675d1df2af5be050790',
          'https://github.com/astral-sh/python-build-standalone/releases/download/20261124/'
          'cpython-3.14.10%2B20261124-x86_64-pc-windows-msvc-install_only_stripped.tar.gz')
QT_LICENSE = ('QT-LGPL-3.0.txt', 'da7eabb7bafdf7d3ae5e9f223aa5bdc1eece45ac569dc21b3b037520b4464768',
              'https://raw.githubusercontent.com/qt/qtbase/v6.12.0/LICENSES/LGPL-3.0-only.txt')
INNO_SETUP = ('innosetup-6.7.4.exe', 'a549929319f9120716677c685535ca4671e4b937b5fdc87e2585f32d8eb30e8c',
              'https://github.com/jrsoftware/issrc/releases/download/is-6_7_4/innosetup-6.7.4.exe')
QT = ('PySide6==6.12.0', 'PySide6-WebEngine==6.12.0.140', 'PySide6-Pdf==6.12.0.140')
RUNTIME_ID = 'cpython-3.14.10-20261124-pyside6-6.12.0'  # as the AppImage names the same pair
SETUP = 'FrameWork-PC-Setup.exe'
# Windows refuses paths over 259 characters (MAX_PATH), so the setup takes install folders up to
# MAX_ROOT characters and the build checks every installed path fits under one that long.
MAX_PATH, MAX_ROOT = 259, 100
# Runtime parts FrameWork PC never loads (it uses Qt Widgets and WebEngine widgets, not QML): QML
# modules with their build leftovers (the deepest paths in Qt), and headers and type systems for
# building bindings.
UNUSED_RUNTIME = ('include', 'Lib/test', 'Lib/site-packages/PySide6/qml', 'Lib/site-packages/PySide6/include',
                  'Lib/site-packages/PySide6/typesystems', 'Lib/site-packages/PySide6/glue')
ICON_SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)
# The Monitors helper (pc/native/framework_screens.cpp), built with MSVC against Qt's own MSVC
# build and Valve's OpenVR loader, which it ships beside (SteamVR provides no Windows loader to
# link against; Linux uses SteamVR's libopenvr_api.so).
OPENVR = 'https://raw.githubusercontent.com/ValveSoftware/openvr/v2.15.6/'
OPENVR_LIB = ('openvr_api-2.15.6.lib', 'a0bf57c5920f569e8d21ab3e5bc95bac4b73e2016217f8b5b93495a2a7197bbb',
              OPENVR + 'lib/win64/openvr_api.lib')
OPENVR_DLL = ('openvr_api-2.15.6.dll', 'bab8ac6ef64e68a9ca53315b0014d131088584b2efdfa6db511d67ec03cfcb4a',
              OPENVR + 'bin/win64/openvr_api.dll')
QT_SDK_URL = ('https://download.qt.io/online/qtsdkrepository/windows_x86/desktop/qt6_6120/qt6_6120_msvc2022_64/'
              'qt.qt6.6120.win64_msvc2022_64/6.12.0-0-202609280346')
QT_SDK_SUFFIX = '-Windows-Windows_11_24H2-MSVC2022-Windows-Windows_11_24H2-X86_64.7z'
QT_SDK = tuple((f'qt-6.12.0-msvc2022_64-{module}.7z', digest, f'{QT_SDK_URL}{module}{QT_SDK_SUFFIX}')
               for module, digest in (('qtbase', '219d1b86def3be418e31d704572bc4acc91b2ec373c65595c9fb12b42bf098dc'),
                                      ('qtsvg', 'dfcad02224b71724e3314d0bc3ffc0b862dfa6e02bc4aadd39f1738f6c364c79')))
QT_MODULES = ('Qt6Core', 'Qt6Gui', 'Qt6Svg', 'Qt6Network')
SYSTEM_LIBS = ('d3d11', 'dxgi', 'user32', 'advapi32', 'shell32', 'ole32')
# The Visual C++ runtime DLLs the helper and Qt load, shipped app-locally beside them.
CRT_DLLS = ('msvcp140.dll', 'msvcp140_1.dll', 'msvcp140_2.dll', 'vcruntime140.dll', 'vcruntime140_1.dll')
# Virtual monitor support, installed only when its setup task is ticked (tools/windows/install-vdd.ps1):
# Virtual Display Driver's signed driver (release 25.7.23 carries driver 24.12.24) and nefcon,
# which adds its device. Both MIT; their licences are installed beside the scripts.
VDD_DRIVER = ('VirtualDisplayDriver-25.7.23.zip', 'e24210692b442b39af763536330ce78b423f19342b7a7792c26de3944e418b3a',
              'https://github.com/VirtualDrivers/Virtual-Display-Driver/releases/download/25.7.23/'
              'VirtualDisplayDriver-x86.Driver.Only.zip')
VDD_LICENSE = ('VDD-LICENSE-25.7.23.txt', 'c2285c867ddc9b88f43b4f8fa2c77a9eec66207166c1217b37353a2ccd62ac03',
               'https://raw.githubusercontent.com/VirtualDrivers/Virtual-Display-Driver/25.7.23/LICENSE')
NEFCON = ('nefcon_v1.21.1.zip', '28292f4b1417484db6ad23c47ffc18ea99d3de3bdb3bbbe60c8ed11703a3780a',
          'https://github.com/nefarius/nefcon/releases/download/v1.21.1/nefcon_v1.21.1.zip')
NEFCON_LICENSE = ('NEFCON-LICENSE-1.21.1.txt', '6e07dc26b416c292d55516d33f0e6fbd4567c250c65d11095b85199d98fb8e23',
                  'https://raw.githubusercontent.com/nefarius/nefcon/v1.21.1/LICENSE')
SCREENS_DEFINES = ('NOMINMAX', 'UNICODE', '_UNICODE', 'WIN32_LEAN_AND_MEAN', 'QT_NO_KEYWORDS', '_WIN32_WINNT=0x0A00',
                   'WINVER=0x0A00')

# The app's files, (source in the repository, name in the app folder): what install-pc.sh installs
# on Linux, less the runtime marker and the Monitors helper (built separately, by build_screens),
# plus the installer's own helper (tests/test_windows_package.py compares the two).
APP_FILES = (
    *((f'pc/{name}', name) for name in (
        'framework_pc.py', 'framework_gui.py', 'frame_panel.html', 'frame_install.py', 'screens_probe.py',
        'screensctl.py', 'hostos.py', 'selfsigned.py', 'winproc.py', 'steam_windows.py', 'stream_budget.py', 'audio_mirror.py', 'key_passthrough.py',
        'desktop_layout.py', 'windows_setup.py')),
    *((f'framework/{name}', name) for name in (
        'cdp.py', 'controls.py', 'cooling.py', 'panel_edits.py', 'playspaces.py', 'customization.py', 'desktop_utilities.py', 'release_files.py', 'vrsettings.py',
        'screen_docking.py', 'icon_artwork.py', 'app_icon.py')),
    ('modules/dock_folders/main_ui.js', 'main_ui.js'),
    ('native/framework.svg', 'framework.svg'),
    ('native/framework.svg', 'framework-template.svg'),
)
# What the Frame's install needs (pc/frame_install.py FRAME_SOURCES).
FRAME_SOURCES = ('framework', 'modules', 'native', 'tools', 'frameworkd.py', 'frameworkctl.py', 'install.sh',
                 'LICENSE', 'docs/THIRD_PARTY_NOTICES.md')


def say(text):
    print('build_windows: ' + text, flush=True)


def sha256(path):
    with open(path, 'rb') as file:
        return hashlib.file_digest(file, 'sha256').hexdigest()


def fetch(cache, pin):
    name, digest, url = pin
    target = Path(cache) / name
    if target.is_file() and sha256(target) == digest:
        return target
    say('downloading ' + name)
    part = target.with_name(name + '.part')
    with urllib.request.urlopen(url, timeout=120) as reply, open(part, 'wb') as out:
        shutil.copyfileobj(reply, out)
    if sha256(part) != digest:
        part.unlink()
        raise SystemExit(f'{name}: SHA-256 does not match the pinned one')
    os.replace(part, target)
    return target


def version():
    manifest = json.loads((ROOT / 'release.json').read_text('utf-8'))
    return manifest['pc_version']


def numeric_version(value):
    """Windows' four-number file version: 1.1.1-beta.7 is 1.1.1.7, a stable 1.1.1 is 1.1.1.65535."""
    core, _, pre = value.partition('-')
    major, minor, patch = (int(part) for part in core.split('.'))
    return f'{major}.{minor}.{patch}.{int(pre.rsplit(".", 1)[1]) if pre else 65535}'


def tracked(names):
    """The repository's tracked files under `names` (the release archives hold the same)."""
    try:
        out = subprocess.run(['git', 'ls-files', '-z', '--', *names], cwd=ROOT, capture_output=True,
                             check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        out = b''
    files = [name for name in out.decode('utf-8').split('\0') if name]
    if files:
        return files
    found = []
    for name in names:
        path = ROOT / name
        items = [path] if path.is_file() else sorted(p for p in path.rglob('*') if p.is_file())
        found += [str(p.relative_to(ROOT)).replace(os.sep, '/') for p in items
                  if '__pycache__' not in p.parts and p.suffix != '.pyc']
    return found


def frame_archive(target):
    with tarfile.open(target, 'w:gz') as archive:
        for name in tracked(FRAME_SOURCES):
            info = archive.gettarinfo(ROOT / name, name)
            info.uid = info.gid = 0
            info.uname = info.gname = ''
            with open(ROOT / name, 'rb') as file:
                archive.addfile(info, file)


def stage_app(dest, app_version=None, runtime_id=RUNTIME_ID):
    """The app folder (versions\\<version>\\app on Windows)."""
    dest = Path(dest)
    (dest / 'pc_gui').mkdir(parents=True, exist_ok=True)
    for source, name in APP_FILES:
        shutil.copyfile(ROOT / source, dest / name)
    for part in sorted((ROOT / 'pc/pc_gui').glob('*.py')):
        shutil.copyfile(part, dest / 'pc_gui' / part.name)
    # The modules' rail icons, for the Dashboard's cards (as install-pc.sh installs them).
    (dest / 'module-icons').mkdir(exist_ok=True)
    for icon in sorted((ROOT / 'modules/dock_folders/icons').glob('*.svg')):
        shutil.copyfile(icon, dest / 'module-icons' / icon.name)
    frame_archive(dest / 'frame-install.tar.gz')
    shutil.copyfile(ROOT / 'LICENSE', dest / 'LICENSE.txt')
    shutil.copyfile(ROOT / 'docs/THIRD_PARTY_NOTICES.md', dest / 'THIRD_PARTY_NOTICES.md')
    marker = {'version': app_version or version(), 'runtime': runtime_id}
    (dest / 'windows-install.json').write_text(json.dumps(marker, indent=1) + '\n', 'utf-8')
    return dest


def stage_runtime(dest, cache):
    dest = Path(dest)
    with tarfile.open(fetch(cache, PYTHON)) as archive:
        for member in archive.getmembers():
            parts = member.name.split('/', 1)
            if parts[0] != 'python' or len(parts) < 2:
                continue
            member.name = parts[1]
            archive.extract(member, dest, filter='data')
    python = dest / 'python.exe'
    say('installing PySide6 into the runtime')
    subprocess.run([str(python), '-I', '-m', 'pip', 'install', '--disable-pip-version-check', '--no-warn-script-location',
                    '--only-binary=:all:', '--cache-dir', str(Path(cache) / 'pip'), *QT], check=True)
    for name in UNUSED_RUNTIME:
        shutil.rmtree(dest / name, ignore_errors=True)
    for folder in sorted(dest.rglob('*'), reverse=True):
        if folder.is_dir() and (folder.name == '__pycache__' or folder.name.startswith('objects-')):
            shutil.rmtree(folder, ignore_errors=True)
    subprocess.run([str(python), '-I', '-B', '-c', 'from PySide6 import QtSvg, QtWebChannel, QtWebEngineWidgets'],
                   check=True)
    (dest / 'licenses').mkdir(exist_ok=True)
    shutil.copyfile(fetch(cache, QT_LICENSE), dest / 'licenses' / QT_LICENSE[0])
    (dest / 'runtime-id').write_text(RUNTIME_ID + '\n', 'ascii')
    return python


ICON_SCRIPT = r'''
import sys
from pathlib import Path
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer
app = QGuiApplication([])
renderer = QSvgRenderer(sys.argv[1])
for size in map(int, sys.argv[3:]):
    image = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    renderer.render(painter)
    painter.end()
    image.save(str(Path(sys.argv[2]) / f'{size}.png'), 'PNG')
'''


def ico(pngs):
    """A Windows .ico holding PNG images: [(size, png bytes)] (256 is written as 0, as the format says)."""
    header = struct.pack('<HHH', 0, 1, len(pngs))
    offset, entries, data = 6 + 16 * len(pngs), b'', b''
    for size, png in pngs:
        entries += struct.pack('<BBBBHHII', size % 256, size % 256, 0, 0, 1, 32, len(png), offset + len(data))
        data += png
    return header + entries + data


def make_icon(python, target):
    with tempfile.TemporaryDirectory() as folder:
        env = dict(os.environ, QT_QPA_PLATFORM='offscreen')
        subprocess.run([str(python), '-I', '-c', ICON_SCRIPT, str(ROOT / 'native/framework.svg'), folder,
                        *map(str, ICON_SIZES)], check=True, env=env)
        Path(target).write_bytes(ico([(size, (Path(folder) / f'{size}.png').read_bytes()) for size in ICON_SIZES]))


def qt_sdk(cache):
    """Qt 6.12.0's MSVC 2022 x64 build (qtbase and qtsvg), unpacked once into the cache."""
    folder = Path(cache) / 'qt-6.12.0-msvc2022_64'
    marker = folder / 'unpacked'
    wanted = ' '.join(pin[1] for pin in QT_SDK)
    if marker.is_file() and marker.read_text('ascii').strip() == wanted:
        return folder
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    for pin in QT_SDK:
        say('unpacking ' + pin[0])
        subprocess.run([seven_zip(), 'x', '-y', '-bso0', '-bsp0', '-o' + str(folder), str(fetch(cache, pin))], check=True)
    marker.write_text(wanted + '\n', 'ascii')
    return folder


def seven_zip():
    for candidate in (shutil.which('7z'), shutil.which('7za'),
                      os.path.join(os.environ.get('ProgramFiles', r'C:\Program Files'), '7-Zip', '7z.exe')):
        if candidate and Path(candidate).is_file():
            return candidate
    raise SystemExit('build_windows: 7-Zip (7z.exe) is needed to unpack Qt')


def msvc_environment():
    """The environment vcvars64.bat sets up for the newest Visual Studio with the C++ x64 tools."""
    if os.environ.get('VCToolsRedistDir') and shutil.which('cl'):
        return dict(os.environ)
    program_files = os.environ.get('ProgramFiles(x86)', r'C:\Program Files (x86)')
    vswhere = Path(program_files) / 'Microsoft Visual Studio/Installer/vswhere.exe'
    if not vswhere.is_file():
        raise SystemExit('build_windows: Visual Studio (C++ x64 build tools) is needed to build the Monitors helper')
    found = subprocess.run([str(vswhere), '-latest', '-products', '*', '-requires',
                            'Microsoft.VisualStudio.Component.VC.Tools.x86.x64', '-property', 'installationPath'],
                           capture_output=True, text=True, check=True).stdout.strip().splitlines()
    if not found:
        raise SystemExit('build_windows: no Visual Studio with the C++ x64 build tools')
    vcvars = Path(found[0]) / 'VC/Auxiliary/Build/vcvars64.bat'
    out = subprocess.run(f'cmd /d /s /c ""{vcvars}" >nul && set"', capture_output=True, text=True,
                         check=True).stdout
    env = {}
    for line in out.splitlines():
        name, sep, value = line.partition('=')
        if sep and name:
            env[name] = value
    return env


def msvc_tool(env, name):
    """A Visual Studio tool's full path. Windows finds a program on the parent process's PATH,
    not on the PATH of the environment the child is given, so it is looked up there first."""
    search = next((value for key, value in env.items() if key.upper() == 'PATH'), '')
    found = shutil.which(name, path=search)
    if not found:
        raise SystemExit(f'build_windows: {name} is not in the Visual Studio environment')
    return found


def crt_dlls(env):
    redist = Path(env['VCToolsRedistDir']) / 'x64'
    folders = sorted(redist.glob('Microsoft.VC*.CRT'))
    if not folders:
        raise SystemExit(f'build_windows: no Visual C++ runtime under {redist}')
    return [folders[-1] / name for name in CRT_DLLS]


def screens_command(qt, openvr_lib, output, objects, cl='cl'):
    """The cl command line that builds framework_screens.exe."""
    include = [ROOT / 'pc/native/openvr', qt / 'include', *(qt / 'include' / module.replace('6', '') for module in QT_MODULES)]
    return [cl, '/nologo', '/std:c++17', '/EHsc', '/O2', '/MD', '/W3', '/permissive-', '/Zc:__cplusplus', '/utf-8',
            *('/D' + name for name in SCREENS_DEFINES), *('/I' + str(path) for path in include),
            '/Fo' + str(objects) + os.sep, str(ROOT / 'pc/native/framework_screens.cpp'), '/Fe' + str(output),
            '/link', '/SUBSYSTEM:WINDOWS', '/ENTRY:mainCRTStartup', '/LIBPATH:' + str(qt / 'lib'),
            *(module + '.lib' for module in QT_MODULES), str(openvr_lib), *(name + '.lib' for name in SYSTEM_LIBS)]


def build_screens(app, cache):
    """framework_screens.exe in app\\native, with the libraries and input files it loads."""
    native = Path(app).resolve() / 'native'  # cl runs in its objects folder
    (native / 'input-r18').mkdir(parents=True, exist_ok=True)
    qt = qt_sdk(cache)
    env = msvc_environment()
    with tempfile.TemporaryDirectory(prefix='framework-screens-') as objects:
        say('compiling the Monitors helper')
        subprocess.run(screens_command(qt, fetch(cache, OPENVR_LIB), native / 'framework_screens.exe', objects,
                                       msvc_tool(env, 'cl')), check=True, env=env, cwd=objects)
    for module in QT_MODULES:
        shutil.copyfile(qt / 'bin' / (module + '.dll'), native / (module + '.dll'))
    shutil.copyfile(fetch(cache, OPENVR_DLL), native / 'openvr_api.dll')
    for dll in crt_dlls(env):
        shutil.copyfile(dll, native / dll.name)
    for source in sorted((ROOT / 'pc/input').glob('*.json')):
        shutil.copyfile(source, native / 'input-r18' / source.name)
    shutil.copyfile(ROOT / 'pc/native/openvr/LICENSE', native / 'OPENVR-LICENSE.txt')
    return native / 'framework_screens.exe'


def stage_virtual_monitors(stage, cache):
    """virtual-monitors\\ (installed always: the scripts and licences, for a later uninstall) and
    vdd-setup\\ (the driver and nefconw, unpacked to the setup's temporary folder when ticked)."""
    scripts, setup = Path(stage) / 'virtual-monitors', Path(stage) / 'vdd-setup'
    (scripts / 'licenses').mkdir(parents=True, exist_ok=True)
    setup.mkdir(parents=True, exist_ok=True)
    for name in ('install-vdd.ps1', 'remove-vdd.ps1'):
        shutil.copyfile(ROOT / 'tools/windows' / name, scripts / name)
    shutil.copyfile(fetch(cache, VDD_LICENSE), scripts / 'licenses/Virtual-Display-Driver-LICENSE.txt')
    shutil.copyfile(fetch(cache, NEFCON_LICENSE), scripts / 'licenses/nefcon-LICENSE.txt')
    shutil.copyfile(fetch(cache, VDD_DRIVER), setup / 'VirtualDisplayDriver.zip')
    with zipfile.ZipFile(fetch(cache, NEFCON)) as archive:
        (setup / 'nefconw.exe').write_bytes(archive.read('x64/nefconw.exe'))
    return scripts


def inno_compiler(cache, given):
    if given:
        return Path(given)
    folder = Path(cache) / 'innosetup-6.7.4'
    compiler = folder / 'ISCC.exe'
    if not compiler.is_file():
        say('installing Inno Setup into the cache')
        subprocess.run([str(fetch(cache, INNO_SETUP)), '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/SP-',
                        '/CURRENTUSER', '/NOICONS', '/DIR=' + str(folder)], check=True)
    return compiler


def installed_paths(stage, app_version, runtime_id=RUNTIME_ID):
    """Each staged file's path under the install folder, as framework-pc.iss places it."""
    for staged, installed in (('runtime', f'runtimes\\{runtime_id}'), ('app', f'versions\\{app_version}\\app')):
        folder = Path(stage) / staged
        for path in folder.rglob('*'):
            if path.is_file():
                yield '\\'.join((installed, *path.relative_to(folder).parts))


def check_path_lengths(stage, app_version, runtime_id=RUNTIME_ID):
    """Fails when a file would pass MAX_PATH inside an install folder MAX_ROOT characters long."""
    room = MAX_PATH - MAX_ROOT - 1
    longest = sorted(installed_paths(stage, app_version, runtime_id), key=len, reverse=True)
    say(f'longest installed path: {len(longest[0])} of {room} characters ({longest[0]})')
    too_long = [path for path in longest if len(path) > room]
    if too_long:
        raise SystemExit('build_windows: paths too long for Windows:\n  ' + '\n  '.join(too_long[:20]))


def build(out, cache, iscc=None):
    out, cache = Path(out).resolve(), Path(cache).resolve()
    out.mkdir(parents=True, exist_ok=True)
    cache.mkdir(parents=True, exist_ok=True)
    app_version = version()
    with tempfile.TemporaryDirectory(prefix='framework-windows-') as folder:
        stage = Path(folder)
        python = stage_runtime(stage / 'runtime', cache)
        stage_app(stage / 'app', app_version)
        build_screens(stage / 'app', cache)
        stage_virtual_monitors(stage, cache)
        make_icon(python, stage / 'framework.ico')
        check_path_lengths(stage, app_version)
        say('compiling the installer')
        subprocess.run([str(inno_compiler(cache, iscc)), '/Q',
                        '/DAppVersion=' + app_version, '/DNumericVersion=' + numeric_version(app_version),
                        '/DRuntimeId=' + RUNTIME_ID, '/DMaxRoot=' + str(MAX_ROOT), '/DStageDir=' + str(stage), '/DOutputDir=' + str(out),
                        str(ROOT / 'tools/windows/framework-pc.iss')], check=True)
    say(f'{out / SETUP} ({(out / SETUP).stat().st_size // (1 << 20)} MB)')
    return out / SETUP


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('out', type=Path, nargs='?', help='where FrameWork-PC-Setup.exe is written')
    parser.add_argument('--cache', type=Path, default=ROOT / '.cache/windows', help='downloads, kept between builds')
    parser.add_argument('--iscc', help='Inno Setup 6 ISCC.exe to use instead of installing one into the cache')
    parser.add_argument('--stage-app', type=Path, metavar='DIR', help='only stage the app folder in DIR')
    parser.add_argument('--screens', type=Path, metavar='DIR', help='only build the Monitors helper, into DIR\\native')
    args = parser.parse_args(argv)
    if args.stage_app:
        stage_app(args.stage_app)
        return 0
    if not args.out and not args.screens:
        parser.error('give OUT_DIR, --screens DIR or --stage-app DIR')
    if os.name != 'nt':
        parser.error('the installer is built on Windows (the app folder alone: --stage-app DIR)')
    if args.screens:
        args.cache.mkdir(parents=True, exist_ok=True)
        say(str(build_screens(args.screens, args.cache.resolve())))
        return 0
    build(args.out, args.cache, args.iscc)
    return 0


if __name__ == '__main__':
    sys.exit(main())
