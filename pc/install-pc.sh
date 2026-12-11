#!/usr/bin/env bash
# Installs the FrameWork PC companion as a systemd user service and pairs it with the Frame.
#   bash pc/install-pc.sh [steamos@frame]
# The optional SSH target receives only the pairing (token and certificate fingerprint); omit it
# to pair later by copying
# ~/.config/framework-pc/pairing.json to the Frame's ~/.config/framework/pc_companion.json.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
dest="${XDG_DATA_HOME:-$HOME/.local/share}/framework-pc"
units="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
state="${XDG_CONFIG_HOME:-$HOME/.config}/framework-pc"
install -d -m 700 "$dest" "$state"
exec 9>"$state/install.lock"
if ! flock -n 9; then
  echo 'Another FrameWork PC installation is running.' >&2
  exit 1
fi
# A failed update leaves the version that was installed: the files, service units and launcher
# entry this script replaces are copied first and put back if any step fails. The copy stays as
# framework-pc.previous until the next install.
previous="$dest.previous"
desktop_file="${XDG_DATA_HOME:-$HOME/.local/share}/applications/org.framework.PCCompanion.desktop"
committed=false
restarted=false
had_install=false
had_gui_unit=false
if [[ -f "$units/framework-pc-gui.service" ]]; then had_gui_unit=true; fi
if [[ -f "$dest/framework_gui.py" ]]; then
  had_install=true
  rm -rf -- "$previous.tmp"
  mkdir -p "$previous.tmp/files" "$previous.tmp/units"
  cp -a "$dest/." "$previous.tmp/files/"
  for unit in framework-pc.service framework-pc-gui.service; do
    if [[ -f "$units/$unit" ]]; then cp -a "$units/$unit" "$previous.tmp/units/"; fi
  done
  if [[ -f "$desktop_file" ]]; then cp -a "$desktop_file" "$previous.tmp/"; fi
  rm -rf -- "$previous"
  mv -- "$previous.tmp" "$previous"
fi
rollback() {
  local status=$?
  trap - EXIT
  if [[ "$committed" != true ]]; then
    if [[ "$had_install" == true ]]; then
      echo 'The PC companion update stopped; restoring the version that was installed.' >&2
      rm -rf -- "$dest"
      cp -a "$previous/files" "$dest"
      for unit in "$previous"/units/*.service; do
        if [[ -e "$unit" ]]; then cp -a "$unit" "$units/"; fi
      done
      if [[ -f "$previous/${desktop_file##*/}" ]]; then cp -a "$previous/${desktop_file##*/}" "$desktop_file"; fi
      systemctl --user daemon-reload >/dev/null 2>&1 || true
      if [[ "$restarted" == true ]]; then
        systemctl --user restart framework-pc.service framework-pc-gui.service >/dev/null 2>&1 || true
      fi
    else
      echo 'The PC companion install stopped before it finished.' >&2
    fi
  fi
  exit "$status"
}
trap rollback EXIT
python=/usr/bin/python3
if [[ -n "${FRAMEWORK_PC_RUNTIME_BUNDLE:-}" ]]; then
  bundle="$FRAMEWORK_PC_RUNTIME_BUNDLE"
  runtime="$(<"$bundle/runtime-id")"
  [[ "$runtime" =~ ^[a-zA-Z0-9][a-zA-Z0-9._-]*$ ]]
  if [[ ! -x "$dest/runtime/$runtime/bin/python3" ]]; then
    echo 'FrameWork install: Installing the bundled Python and Qt'
    install -d "$dest/runtime"
    rm -rf -- "$dest/runtime/.incoming"
    cp -a "$bundle" "$dest/runtime/.incoming"
    # AppImage extraction may leave the originating directories read-only.
    chmod -R u+w "$dest/runtime/.incoming"
    mv -T -- "$dest/runtime/.incoming" "$dest/runtime/$runtime"
  fi
  printf '%s\n' "$runtime" > "$dest/appimage-runtime"
fi
if [[ -f "$dest/appimage-runtime" ]]; then
  runtime="$(<"$dest/appimage-runtime")"
  [[ "$runtime" =~ ^[a-zA-Z0-9][a-zA-Z0-9._-]*$ ]]
  python="$dest/runtime/$runtime/bin/python3"
fi
"$python" -I -c 'import PySide6.QtWebEngineWidgets, PySide6.QtWebChannel' || {
  echo 'The FrameWork GUI needs PySide6 with Qt WebEngine and WebChannel.' >&2
  exit 1
}
bash "$here/install-screens-identities.sh"
content_root="$HOME/Documents/FrameWork"
install -d -m 700 "$content_root" "$content_root/Transfer" "$content_root/Logs" \
  "$content_root/Boot_Videos" "$content_root/Splash_Images" "$content_root/Screenshots"
# v1.0.18–1.0.20 kept splash PNGs in the content root; they belong in Splash_Images.
for image in "$content_root"/*; do
  if [[ "${image,,}" == *.png && -f "$image" && ! -L "$image" && ! -e "$content_root/Splash_Images/${image##*/}" ]]; then
    mv -- "$image" "$content_root/Splash_Images/"
  fi
done
install -d "$units"
install -m 644 "$here/framework_pc.py" "$dest/framework_pc.py"
# M0 is an on-demand diagnostic, never run by the installer or status polling.
install -m 644 "$here/screens_probe.py" "$dest/screens_probe.py"
install -m 644 "$here/screensctl.py" "$dest/screensctl.py"
install -m 644 "$here"/hostos.py "$here"/selfsigned.py "$here"/winproc.py "$here"/steam_windows.py "$dest/"
install -m 644 "$here/stream_budget.py" "$dest/stream_budget.py"
install -m 644 "$here/audio_mirror.py" "$dest/audio_mirror.py"
install -m 644 "$here/key_passthrough.py" "$dest/key_passthrough.py"
install -m 644 "$here/desktop_layout.py" "$dest/desktop_layout.py"
# About shows these copies (the repository is not always public).
install -m 644 "$here/../LICENSE" "$here/../docs/THIRD_PARTY_NOTICES.md" "$dest/"
install -m 644 "$here/../framework/cdp.py" "$dest/cdp.py"
# The old Qt Monitors controls, replaced by the shared Monitors page.
rm -f "$dest/screens_ui.py"
# The Monitors helper. SteamVR starts it, so it is only replaced on disk here (never registered,
# started or connected to SteamVR) and the new one runs from the next SteamVR start. It is built
# when Monitors is installed (or FRAMEWORK_PC_BUILD_SCREENS=1) and what it is built from changed:
# its sources, the bundled OpenVR header, the build scripts, the controller bindings, the compiler
# and the libraries' versions (native/screens-build-key). If it cannot be built, the installed
# helper stays and the rest of the update goes on.
screens_key() {
  {
    cat "$here"/native/*.cpp "$here"/native/*.hpp "$here"/native/openvr/openvr.h "$here"/../native/monitor_*.hpp \
      "$here/build-screens.sh" "$here/install-screens-input.sh" "$here"/input/*.json
    g++ --version 2>/dev/null | head -n 1 || true
    for library in Qt6Core Qt6Gui Qt6Svg Qt6Network gio-unix-2.0 libpipewire-0.3 vulkan xcb libei-1.0; do
      printf '%s %s\n' "$library" "$(pkg-config --modversion "$library" 2>/dev/null || true)"
    done
  } | sha256sum | cut -d ' ' -f 1
}
if [[ -n "${FRAMEWORK_PC_SCREENS_BUNDLE:-}" ]]; then
  echo 'FrameWork install: Installing the Monitors helper'
  install -d "$dest/native"
  cp -a --remove-destination "$FRAMEWORK_PC_SCREENS_BUNDLE/." "$dest/native/"
  install -m 755 "$here/screens-appimage.sh" "$dest/native/framework_screens"
  rm -f -- "$dest/native/screens-build-key"
  echo 'The new Monitors helper starts with the next SteamVR start.'
elif [[ "${FRAMEWORK_PC_BUILD_SCREENS:-0}" == 1 || -e "$dest/native/framework_screens" ]]; then
  key="$(screens_key)"
  if [[ "${FRAMEWORK_PC_BUILD_SCREENS:-0}" == 1 || ! -x "$dest/native/framework_screens" ||
        "$(cat "$dest/native/screens-build-key" 2>/dev/null || true)" != "$key" ]]; then
    echo 'FrameWork install: Building the Monitors helper'
    if bash "$here/install-screens-input.sh" "$dest/native" && bash "$here/build-screens.sh" "$dest/native/framework_screens"; then
      printf '%s\n' "$key" > "$dest/native/screens-build-key"
      echo 'The new Monitors helper starts with the next SteamVR start.'
    else
      rm -f -- "$dest/native/screens-build-key"
      echo 'The Monitors helper could not be built; the installed one stays in use.' >&2
    fi
  fi
fi
install -m 644 "$here/framework_gui.py" "$dest/framework_gui.py"
# The app's parts (pc_gui/); framework_gui.py puts its own folder on the import path.
install -d "$dest/pc_gui"
for part in "$dest"/pc_gui/*.py; do [[ -e "$here/pc_gui/${part##*/}" ]] || rm -f -- "$part"; done
install -m 644 "$here"/pc_gui/*.py "$dest/pc_gui/"
install -m 644 "$here/frame_panel.html" "$dest/frame_panel.html"
install -m 644 "$here/../modules/dock_folders/main_ui.js" "$dest/main_ui.js"
install -m 644 "$here/../framework/controls.py" "$dest/controls.py"
install -m 644 "$here/../framework/cooling.py" "$dest/cooling.py"
install -m 644 "$here/../framework/panel_edits.py" "$dest/panel_edits.py"
install -m 644 "$here/../framework/playspaces.py" "$dest/playspaces.py"
install -m 644 "$here/../framework/customization.py" "$dest/customization.py"
install -m 644 "$here/../framework/desktop_utilities.py" "$dest/desktop_utilities.py"
install -m 644 "$here/frame_install.py" "$dest/frame_install.py"
install -m 644 "$here/../framework/release_files.py" "$dest/release_files.py"
# What the Frame's install needs (frame_install.FRAME_SOURCES).
tar -czf "$dest/frame-install.tar.gz" -C "$here/.." framework modules native tools frameworkd.py frameworkctl.py install.sh \
  LICENSE docs/THIRD_PARTY_NOTICES.md
install -m 644 "$here/../native/framework.svg" "$dest/framework.svg"
# The modules' rail icons, for the Dashboard's cards (pc_gui/common.py MODULE_ICON_DIR).
install -d "$dest/module-icons"
install -m 644 "$here"/../modules/dock_folders/icons/*.svg "$dest/module-icons/"
install -m 644 "$here/../native/framework.svg" "$dest/framework-template.svg"
install -m 644 "$here/../framework/vrsettings.py" "$dest/vrsettings.py"
install -m 644 "$here/../framework/screen_docking.py" "$dest/screen_docking.py"
install -m 644 "$here/../framework/icon_artwork.py" "$dest/icon_artwork.py"
install -m 644 "$here/../framework/app_icon.py" "$dest/app_icon.py"
# Write the real XDG install path and interpreter into the service templates.
"$python" -I - "$here" "$dest" "$units" <<'PY'
import re
import sys
from pathlib import Path


def systemd_quote(path):
    return '"' + str(path).replace('\\', '\\\\').replace('"', '\\"').replace('%', '%%').replace('$', '$$') + '"'


source, dest, units = map(Path, sys.argv[1:])
for name in ('framework-pc.service', 'framework-pc-gui.service'):
    unit = (source / name).read_text()
    unit = re.sub(r'^ExecStart=/usr/bin/python3 -I %h/\.local/share/framework-pc/([\w.]+)',
                  lambda match: f'ExecStart={systemd_quote(sys.executable)} -I {systemd_quote(dest / match[1])}',
                  unit, flags=re.M)
    (units / name).write_text(unit)
PY
"$python" -I -m py_compile "$dest/framework_pc.py" "$dest/framework_gui.py" "$dest"/pc_gui/*.py "$dest/customization.py" "$dest/desktop_utilities.py" "$dest/frame_install.py" "$dest/release_files.py" "$dest/screens_probe.py" "$dest/screensctl.py" "$dest/hostos.py" "$dest/selfsigned.py" "$dest/screen_docking.py" "$dest/app_icon.py" "$dest/icon_artwork.py"
if [[ ! -s "$state/token" ]]; then
  ( umask 077; "$python" -I -c 'import secrets; print(secrets.token_urlsafe(32))' > "$state/token" )
fi
# The pairing the Frame receives: the token, the port and this PC's TLS certificate fingerprint.
"$python" -I "$dest/framework_pc.py" --pairing
systemctl --user daemon-reload
systemctl --user enable framework-pc.service
# First installs enable the GUI on login. Updates keep the user's systemd setting.
if [[ "$had_gui_unit" == false ]]; then systemctl --user enable framework-pc-gui.service; fi
# Before the tray starts: it gives this entry the icon in the saved theme's colours.
apps="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
install -d "$apps"
cat > "$apps/org.framework.PCCompanion.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=FrameWork PC
GenericName=Steam Frame companion
Comment=Open the FrameWork workstation controls
Exec="$python" "$dest/framework_gui.py"
Icon=$dest/framework.svg
Terminal=false
Categories=Utility;Settings;
StartupWMClass=org.framework.PCCompanion
DESKTOP
if [[ "${FRAMEWORK_PC_DEFER_RESTART:-0}" != 1 ]]; then
  restarted=true
  systemctl --user restart framework-pc.service
  # Ask any launcher-started GUI to quit before taking over its single-instance socket.
  # Then wait until it has gone: a new window started while the old one is still closing hands
  # over to it and exits, and the old one then quits too, leaving no window at all.
  "$python" -I -c 'import os, time; from PySide6.QtNetwork import QLocalSocket
name = f"framework-pc-gui-{os.getuid()}"
s = QLocalSocket(); s.connectToServer(name)
if s.waitForConnected(250):
    s.write(b"quit"); s.waitForBytesWritten(500)
    for _ in range(50):
        time.sleep(0.1)
        probe = QLocalSocket(); probe.connectToServer(name)
        if not probe.waitForConnected(100):
            break
        probe.abort()' || true
  systemctl --user stop framework-pc-gui.service
  systemctl --user start framework-pc-gui.service
  sleep 0.3
  if [[ "$(systemctl --user is-active framework-pc-gui.service)" != active ]]; then
    echo 'The GUI service did not take over its single-instance socket. Close any older FrameWork PC window and rerun this installer.' >&2
    exit 1
  fi
fi
committed=true
if [[ "${FRAMEWORK_PC_DEFER_RESTART:-0}" == 1 ]]; then
  echo 'PC companion files installed. Application Restart is required to apply the update.'
else
  echo "FrameWork PC companion and tray are running. Open FrameWork PC from the app launcher."
fi
if [[ $# -ge 1 ]]; then
  ssh "$1" 'install -d -m 700 ~/.config/framework'
  scp -q "$state/pairing.json" "$1:.config/framework/pc_companion.json"
  ssh "$1" 'chmod 600 ~/.config/framework/pc_companion.json'
  echo "Paired with $1."
fi
if systemctl is-active --quiet ufw 2>/dev/null; then
  echo
  # The local IPv4 subnets this PC is on; the Frame connects from one of them.
  nets=$(ip -4 -o route show scope link 2>/dev/null | awk '$1 ~ /\// && $1 !~ /^169\.254\./ {print $1}' | sort -u)
  echo "ufw is active. Allow the Frame's network to reach the companion (the one the Frame is on):"
  for net in ${nets:-<frame-subnet>/24}; do
    echo "  sudo ufw allow from $net to any port 47621 proto tcp comment 'FrameWork PC companion'"
  done
fi
