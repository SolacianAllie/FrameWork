"""Finding and fetching FrameWork releases for the PC app, and the scripts that install one on the Frame.

Run by the app as a program of its own, so a slow network never holds the window:
    frame_install.py --latest CHANNEL              the newest release: {tag, manifest, notes}
    frame_install.py --download TAG FOLDER WHAT…   `frame`: FOLDER/frame-install.tar.gz, `pc`: FOLDER/source
Releases are GitHub's release files (release_files.py); while the repository is private, the same
through git with the user's own credentials, or through GitHub's API with a token: a `github-token`
file in the PC app's settings folder (TOKEN_FILE; read-only access to the repository's contents is
enough). It is for testing while the repository is private; the GUI does not mention it."""
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

_HERE = Path(__file__).resolve().parent
import hostos  # noqa: E402
hostos.use_shared_modules(_HERE)
from release_files import (CHANNELS, MAX_NOTES, PC_APPIMAGE, PC_WINDOWS_SETUP, TOKEN, NotPublic, Releases, frame_package, is_prerelease,  # noqa: E402,F401
                           latest_release_tag, parse_release_manifest, pc_package, release_notes, unpack,
                           version_tuple)

GITHUB_REPO = 'https://github.com/ZoliSoft/FrameWork.git'
SOURCE_VERSION = '1.2.1'
DEBUG_FORWARDS_PASSWORD_NEEDED = 42  # frameworkctl.py preflight found active SteamOS forwards

# ~/.config/framework-pc/github-token (Windows: %LOCALAPPDATA%\framework-pc\github-token): kept with the
# app's settings, so an update (which replaces the app's own folder) leaves it.
TOKEN_FILE = hostos.state_dir() / 'github-token'


def github_token(path=None):
    """The token in github-token, or None when there is no such file."""
    path = Path(path or TOKEN_FILE)
    try:
        if not path.is_file():
            return None
        if not hostos.WINDOWS and path.stat().st_mode & 0o077:
            raise RuntimeError(f'{path} can be read by other users: make it private (chmod 600) and try again')
        token = path.read_text('utf-8', errors='replace')[:1024].strip()
    except OSError as exc:
        raise RuntimeError(f'Could not read {path}: {exc.strerror or exc}') from None
    if not TOKEN.fullmatch(token):
        raise RuntimeError(f'{path} does not hold a GitHub token')
    return token


def github_releases():
    """GitHub's release files, through the API with the github-token file's token when there is one."""
    return Releases(token=github_token())


def newer_release(tag, current=SOURCE_VERSION):
    version = version_tuple(tag)
    installed = version_tuple(current)
    return bool(version and installed and version > installed)


# What the Frame's install needs from the source (as tools/build_release.py packages it).
FRAME_SOURCES = ('framework', 'modules', 'native', 'tools', 'frameworkd.py', 'frameworkctl.py', 'install.sh',
                 'LICENSE', 'docs/THIRD_PARTY_NOTICES.md')


def git(*arguments, timeout, check=True):
    try:
        result = subprocess.run(['git', *arguments], capture_output=True, timeout=timeout, check=False,
                                env=dict(os.environ, GIT_TERMINAL_PROMPT='0'), **hostos.NO_WINDOW)
    except FileNotFoundError:
        raise RuntimeError('Git is unavailable for checking private FrameWork releases.') from None
    if check and result.returncode:
        raise RuntimeError(result.stderr.decode('utf-8', 'replace').strip()[-180:] or 'GitHub is unavailable')
    return result.stdout if not result.returncode else None


def git_details(tag):
    """One tag's manifest and release notes through one fetch."""
    with tempfile.TemporaryDirectory(prefix='framework-release-') as root:
        git('init', '--bare', '--quiet', root, timeout=10)
        git('--git-dir=' + root, 'fetch', '--quiet', '--depth=1', GITHUB_REPO, 'refs/tags/' + tag, timeout=30)
        manifest = git('--git-dir=' + root, 'show', 'FETCH_HEAD:release.json', timeout=5)
        notes = git('--git-dir=' + root, 'show', 'FETCH_HEAD:docs/RELEASE_NOTES.md', timeout=5, check=False)
    parse_release_manifest(manifest, tag)
    return manifest, (notes or b'')[:MAX_NOTES].decode('utf-8', 'replace')


def latest_release(channel, releases=None):
    """{'tag', 'manifest', 'notes'} of the newest release on `channel` (tag None: there is none)."""
    if channel not in CHANNELS:
        raise ValueError('Choose Stable or Beta')
    releases = releases or github_releases()
    try:
        tag = releases.latest(channel)
        manifest, notes = releases.details(tag) if tag else (b'', '')
    except NotPublic:
        tag = latest_release_tag(git('ls-remote', '--tags', '--refs', GITHUB_REPO, timeout=15), channel)
        manifest, notes = git_details(tag) if tag else (b'', '')
    return {'tag': tag, 'manifest': manifest.decode('utf-8'), 'notes': notes}


def download_release(tag, folder, what, releases=None, say=lambda text: None):
    """Stage the Frame archive and the PC's installer: the Windows setup program, the Linux AppImage
    or (a source install) the PC source tree."""
    if not version_tuple(tag):
        raise ValueError('Invalid release tag')
    folder, what = Path(folder), set(what)
    if not what or not what <= {'frame', 'pc'}:
        raise ValueError('Choose what to download')
    releases = releases or github_releases()
    shown = [-1]

    def progress(done, size):
        percent = 100 * done // size if size else 0
        if percent // 10 != shown[0]:
            shown[0] = percent // 10
            say(f'Downloading FrameWork {tag} · {percent}%')
    source, bundle = folder / 'source', folder / 'frame-install.tar.gz'
    appimage = 'pc' in what and (_HERE / 'appimage-runtime').is_file()
    setup = 'pc' in what and hostos.windows_install(_HERE) is not None
    try:
        if 'frame' in what:
            os.replace(releases.download(tag, frame_package(tag), folder, progress), bundle)
        if setup:
            releases.download(tag, PC_WINDOWS_SETUP, folder, progress)
        elif appimage:
            releases.download(tag, PC_APPIMAGE, folder, progress).chmod(0o700)
        elif 'pc' in what:
            package = releases.download(tag, pc_package(tag), folder, progress)
            unpack(package, source)
            package.unlink()
    except NotPublic:
        if setup:
            raise RuntimeError(f'Download {PC_WINDOWS_SETUP} from the GitHub release page and run it to update.') from None
        if appimage:
            raise RuntimeError('Download the AppImage from the GitHub release page and run it to update.') from None
        shutil.rmtree(source, ignore_errors=True)
        say(f'Downloading FrameWork {tag} with git')
        git('clone', '--quiet', '--depth', '1', '--branch', tag, '--single-branch', GITHUB_REPO, str(source), timeout=120)
        if 'frame' in what:
            with tarfile.open(bundle, 'w:gz') as package:
                for name in FRAME_SOURCES:
                    package.add(source / name, name)


def available_updates(tag, frame_version, pc_version, release_versions=None):
    """Return installations older than their own version in this release."""
    targets = release_versions or {'frame': tag, 'pc': tag}
    return frozenset(name for name, version in (('frame', frame_version), ('pc', pc_version))
                     if newer_release(targets[name], version))


def install_archive_name(token):
    if not re.fullmatch(r'[0-9a-f]{32}', token):
        raise ValueError('Invalid installation token')
    return '/home/steamos/Downloads/framework-oneclick-' + token + '.tar.gz'


def password_stdin(command, password):
    if any(character in password for character in '\r\n\0'):
        raise ValueError('The Frame password cannot contain line breaks')
    end = 'FRAMEWORK_PASSWORD_' + secrets.token_hex(8)
    return f"{command} <<'{end}'\n{password}\n{end}"


def preflight_script(archive, password=''):
    """Check readiness, optionally closing SteamOS network forwards first with the Frame password."""
    if not re.fullmatch(r'/home/steamos/Downloads/framework-oneclick-[0-9a-f]{32}\.tar\.gz', archive):
        raise ValueError('Invalid archive path')
    repair = password_stdin('python3 "$stage/frameworkctl.py" close-debugger-forwards', password) + '\n' if password else ''
    return f'''set -euo pipefail
test "$(id -un)" = steamos || {{ echo 'Use the steamos account on the Frame.'; exit 2; }}
test -S "/run/user/$(id -u)/bus" || {{ echo 'Log into the Frame desktop first; the user session is unavailable.'; exit 2; }}
command -v python3 >/dev/null && command -v systemctl >/dev/null && command -v ss >/dev/null || {{ echo 'Frame system tools are missing.'; exit 2; }}
command -v g++ >/dev/null && command -v pkg-config >/dev/null && pkg-config --exists Qt6Gui || {{ echo 'Frame clipboard build tools or Qt GUI files are missing.'; exit 2; }}
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
tar -xzf {archive} -C "$stage"
{repair}python3 "$stage/frameworkctl.py" preflight
echo 'Ready to install FrameWork.'
'''


# Before a reinstall: what is on the Frame now, read-only. It stops (status 2) only when the Frame has
# too little space for a release beside the one it runs.
REINSTALL_CHECK = r'''set -uo pipefail
root="$HOME/.local/share/framework"
if [[ -L "$root/current" && -f "$root/current/frameworkctl.py" ]]; then
  version=$(sed -n "s/^__version__ = '\(.*\)'$/\1/p" "$root/current/framework/__init__.py" 2>/dev/null)
  echo "Installed: FrameWork ${version:-(version unknown)}"
elif [[ -e "$root" ]]; then
  echo 'Installed: FrameWork is damaged (its current release is missing); it is installed again.'
else
  echo 'Installed: none; FrameWork is installed fresh.'
fi
if systemctl --user is-active --quiet framework.service; then echo 'Service: running'; else echo 'Service: not running'; fi
if [[ -x "$root/current/native/frame_overlay" ]]; then echo 'Native panel: built'; else echo 'Native panel: not built'; fi
kept=$(find "$root/releases" -mindepth 1 -maxdepth 1 -type d ! -name '.stage.*' 2>/dev/null | wc -l)
echo "Installed versions kept on the Frame: $kept"
if [[ -d "$HOME/.config/framework" ]]; then echo 'Settings: found, and kept'; else echo 'Settings: none yet'; fi
free=$(df -Pk "$HOME" | awk 'NR==2 {print $4}')
echo "Free space: $(( free / 1024 )) MB"
if (( free < 524288 )); then echo 'Less than 512 MB is free on the Frame: free some space, then try again.'; exit 2; fi
echo 'Reinstall check passed.'
'''


def installation_script(archive, clean=False, password=''):
    """`clean`: the native helpers are built afresh (never reused) and, once the new release runs,
    the older ones on the Frame are removed. Settings are kept either way. `password`: the Frame's,
    for the Cooling controller's sudo; it travels inside this script (ssh's stdin), never in a
    command line, and install.sh reads it as its first line of stdin."""
    if not re.fullmatch(r'/home/steamos/Downloads/framework-oneclick-[0-9a-f]{32}\.tar\.gz', archive):
        raise ValueError('Invalid archive path')
    command = f'{"FRAMEWORK_CLEAN_INSTALL=1 " if clean else ""}bash "$stage/install.sh"'
    if password:
        command = password_stdin('FRAMEWORK_SUDO_STDIN=1 ' + command, password)
    else:
        command += ' </dev/null'
    return f'''set -euo pipefail
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"; rm -f -- "{archive}"' EXIT
tar -xzf {archive} -C "$stage"
# Older Windows bundles can still have CRLF even when the installer was updated.
find "$stage" -type f -name '*.sh' -exec sed -i 's/\\r$//' {{}} +
{command}
'''


def main(arguments):
    try:
        if len(arguments) == 2 and arguments[0] == '--latest':
            sys.stdout.write(json.dumps(latest_release(arguments[1])))
        elif len(arguments) >= 4 and arguments[0] == '--download':
            download_release(arguments[1], arguments[2], arguments[3:],
                             say=lambda text: print('FrameWork install: ' + text, flush=True))
        else:
            raise ValueError('Usage: frame_install.py --latest CHANNEL | --download TAG FOLDER frame|pc…')
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        print(str(exc)[:300], file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
