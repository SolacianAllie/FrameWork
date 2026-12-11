"""The Windows installer's steps that run with the bundled Python (tools/windows/framework-pc.iss).

    windows_setup.py register --login on|off|keep   after installing: make this version current
    windows_setup.py uninstall                       before removing files: stop and unregister
    windows_setup.py cleanup                         remove versions and runtimes nothing uses

`register` writes ROOT/current.json, points the companion's sign-in entry at this version, sets the
tray's (on: start it at sign-in, off: do not, keep: follow the user's choice in the app), points
SteamVR's Monitors manifest (when registered) at this version's helper and removes older versions
that are not running. The running app keeps its own folder until it restarts. `uninstall` also
returns any virtual monitor Monitors added to Windows and removes the helper from SteamVR.
"""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

# The installer runs this with `python -I`, which leaves this file's own folder off sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hostos  # noqa: E402
hostos.use_shared_modules(Path(__file__).resolve().parent)
import screensctl  # noqa: E402
import storage  # noqa: E402


def _winproc():
    import winproc
    return winproc


def register(install, login, system=None):
    system = system or _winproc()
    current = {'version': install['version'], 'app': str(install['app']),
               'python': str(install['python']), 'pythonw': str(install['pythonw'])}
    path = install['root'] / hostos.CURRENT_FILE
    storage.write_json(path, current, indent=1)
    system.set_run_entry(hostos.RUN_COMPANION, hostos.install_command(install, 'framework_pc.py'))
    tray = hostos.install_command(install, 'framework_gui.py', '--login')
    if login == 'on' or (login == 'keep' and system.run_entry(hostos.RUN_TRAY) is not None):
        system.set_run_entry(hostos.RUN_TRAY, tray)
    elif login == 'off':
        system.set_run_entry(hostos.RUN_TRAY, None)
    try:
        screensctl.repoint_manifest(install['app'])
    except (OSError, ValueError) as exc:
        print(f'windows_setup: Monitors manifest not updated: {exc}', file=sys.stderr)
    cleanup(install, system)


def _inside(path, folder):
    try:
        Path(path).resolve().relative_to(folder.resolve())
    except (ValueError, OSError):
        return False
    return True


def in_use(folder, system=None):
    """Whether a process runs a program in `folder` or a script from it."""
    system = system or _winproc()
    for pid, _name in system.processes():
        if pid == os.getpid():
            continue
        program = system.image(pid)
        if program and _inside(program, folder):
            return True
        if any(_inside(part, folder) for part in system.command(pid)[1:] if part.lower().endswith('.py')):
            return True
    return False


def cleanup(install, system=None):
    """Removes the versions and runtimes other than this one's that nothing is running from."""
    system = system or _winproc()
    keep = {install['root'] / 'versions' / install['version'], install['root'] / 'runtimes' / install['runtime']}
    for kind in ('versions', 'runtimes'):
        folder = install['root'] / kind
        for item in sorted(folder.iterdir()) if folder.is_dir() else ():
            if item.is_dir() and item not in keep and not in_use(item, system):
                shutil.rmtree(item, ignore_errors=True)


def detach_virtual(install, run=subprocess.run):
    """Returns the virtual monitors Monitors added to the desktop (the helper's claims) to Windows."""
    helper = screensctl.helper_binary(install['app'])
    if helper.is_file():
        try:
            run([str(helper), '--detach-virtual'], timeout=30, check=False)
        except (OSError, subprocess.SubprocessError) as exc:
            print(f'windows_setup: virtual monitors not detached: {exc}', file=sys.stderr)


def uninstall(install, system=None, run=subprocess.run, steam_config=None):
    system = system or _winproc()
    system.stop_under(install['root'])
    detach_virtual(install, run)
    for name in (hostos.RUN_TRAY, hostos.RUN_COMPANION):
        system.set_run_entry(name, None)
    try:
        screensctl.unregister(install['app'], steam_config or screensctl.steam_config())
    except (OSError, ValueError) as exc:
        print(f'windows_setup: Monitors not removed from SteamVR: {exc}', file=sys.stderr)
    (install['root'] / hostos.CURRENT_FILE).unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest='step', required=True)
    sub.add_parser('register').add_argument('--login', choices=('on', 'off', 'keep'), required=True)
    sub.add_parser('uninstall')
    sub.add_parser('cleanup')
    args = parser.parse_args(argv)
    install = hostos.windows_install(Path(__file__).resolve().parent)
    if install is None:
        print('windows_setup.py runs from an installed FrameWork PC only', file=sys.stderr)
        return 2
    if args.step == 'register':
        register(install, args.login)
    elif args.step == 'uninstall':
        uninstall(install)
    else:
        cleanup(install)
    return 0


if __name__ == '__main__':
    sys.exit(main())
