#!/usr/bin/env bash
# FrameWork developer preview. User-level only; never run as root.
set -Eeuo pipefail
if [[ "$(id -u)" -eq 0 ]]; then
  echo 'ERROR: Run as the steamos user, WITHOUT sudo.' >&2
  exit 1
fi
# The Frame password, for the Cooling controller only: the PC app sends it as the first line of
# stdin (FRAMEWORK_SUDO_STDIN=1). It is never written anywhere.
SUDO_PASSWORD=''
if [[ "${FRAMEWORK_SUDO_STDIN:-}" == 1 ]]; then
  IFS= read -r SUDO_PASSWORD || true
fi
unset FRAMEWORK_SUDO_STDIN
for program in python3 systemctl ss; do
  command -v "$program" >/dev/null || { echo "ERROR: Missing $program" >&2; exit 1; }
done
SOURCE_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
# One line per stage, so a long step shows what it is doing (the PC app's updater shows these live).
stage() { printf 'FrameWork install: %s\n' "$*"; }
ROOT="$HOME/.local/share/framework"
RELEASES="$ROOT/releases"
USER_UNITS="$HOME/.config/systemd/user"
UNIT="$USER_UNITS/framework.service"
if [[ -f "$UNIT" ]] && ! grep -q 'FrameWork user service' "$UNIT"; then
  echo 'ERROR: framework.service exists but was not installed by FrameWork. Refusing overwrite.' >&2
  exit 1
fi
if [[ -e "$ROOT/current" && ! -L "$ROOT/current" ]]; then
  echo 'ERROR: FrameWork current path is not a symlink. Refusing overwrite.' >&2
  exit 1
fi
# Cooling's own fan and performance profiles need the root Cooling controller
# (tools/install-cooling-root.sh). It installs with FrameWork, and again whenever its code changes;
# the copy it runs is root-owned, so this needs sudo once. Without a password it is left as it is.
COOLING_DROPIN='/etc/systemd/system/deckard-fan-control.service.d/framework-cooling.conf'
cooling_current() {
  local pair
  [[ -f "$COOLING_DROPIN" ]] || return 1
  for pair in tools/cooling_controller.py:controller.py framework/cooling.py:cooling.py \
              framework/conflicts.py:conflicts.py framework/perf_profiles.py:perf_profiles.py; do
    cmp -s -- "$SOURCE_DIR/${pair%%:*}" "/var/lib/framework-cooling/${pair#*:}" || return 1
  done
}
COOLING_NEEDED=0
if [[ "${FRAMEWORK_COOLING:-}" != skip && -f /usr/share/deckard-fan-control/fancontrol.py ]] && ! cooling_current; then
  COOLING_NEEDED=1
fi
if [[ "$COOLING_NEEDED" == 1 && -z "$SUDO_PASSWORD" && -t 0 ]] && ! sudo -n true 2>/dev/null; then
  echo 'FrameWork installs its Cooling controller (fan and performance profiles) with sudo.'
  IFS= read -r -s -p 'Frame password (Enter to skip): ' SUDO_PASSWORD || true
  echo
fi
stage 'Checking Steam access on the Frame'
echo 'Checking Steam UI and debugger exposure before changing files...'
python3 "$SOURCE_DIR/frameworkctl.py" preflight
OPENVR_HEADERS='/opt/steamvr/tools/hellovr_vulkan_linux/src/openvr/headers'

# The native helpers. $1: build (the OpenVR panel, Controls helper and timing probe as well) or
# skip (the clipboard helper only); $2: the release being staged.
build_native() {
  if [[ "$1" != skip ]]; then
    stage 'Building the native panel (about 20 seconds)'
    read -r -a QT_FLAGS <<<"$(pkg-config --cflags --libs Qt6WebEngineWidgets Qt6Svg vulkan)"
    # -Wno-subobject-linkage: the parts in native/overlay/ use the file's anonymous-namespace types.
    g++ -std=c++17 -O2 -fPIC -no-pie -Wno-subobject-linkage -I"$OPENVR_HEADERS" "$2/native/frame_overlay.cpp" \
      -L/usr/lib -lopenvr_api -Wl,-rpath,/usr/lib "${QT_FLAGS[@]}" -o "$2/native/frame_overlay"
    stage 'Building the Controls helper'
    # Controls: the aux button, knocks and headset taps (no Qt).
    g++ -std=c++17 -O2 -I"$OPENVR_HEADERS" "$2/native/framework_input.cpp" \
      -L/usr/lib -lopenvr_api -Wl,-rpath,/usr/lib -o "$2/native/framework_input"
    # The Visor's gaze helper: where the wearer looks (no Qt; started by the native panel).
    g++ -std=c++17 -O2 -I"$OPENVR_HEADERS" "$2/native/framework_gaze.cpp" \
      -L/usr/lib -lopenvr_api -Wl,-rpath,/usr/lib -o "$2/native/framework_gaze"
    # The performance suite's read-only SteamVR frame-timing probe.
    g++ -std=c++17 -O2 -I"$OPENVR_HEADERS" "$2/tools/perf_timing.cpp" \
      -L/usr/lib -lopenvr_api -Wl,-rpath,/usr/lib -o "$2/tools/perf_timing"
  fi
  stage 'Building the clipboard helper'
  read -r -a CLIP_FLAGS <<<"$(pkg-config --cflags --libs Qt6Gui)"
  g++ -std=c++17 -O2 -fPIC -no-pie "$2/native/framework_clipboard.cpp" \
    "${CLIP_FLAGS[@]}" -o "$2/native/framework_clipboard"
}
native_binaries() {
  if [[ "$1" != skip ]]; then
    printf '%s\n' native/frame_overlay native/framework_input native/framework_gaze tools/perf_timing
  fi
  printf '%s\n' native/framework_clipboard
}
# What the helpers are built from: their sources, the build commands and the Qt libraries they
# run against. While it is unchanged, the installed release's helpers are reused instead of built,
# so most updates skip the compile and need no g++ or Qt development files.
native_key() {
  {
    printf 'mode %s\n' "$1"
    declare -f build_native
    readlink -f /usr/lib/libQt6Core.so.6 /usr/lib/libQt6WebEngineCore.so.6 2>/dev/null || true
    cat "$SOURCE_DIR"/native/*.cpp "$SOURCE_DIR"/native/*.hpp "$SOURCE_DIR"/native/overlay/*.hpp \
      "$SOURCE_DIR/tools/perf_timing.cpp"
  } | sha256sum | cut -d' ' -f1
}
native_reusable() {
  local previous="$ROOT/current" binary links
  [[ -r "$previous/native/build-key" && "$(cat "$previous/native/build-key")" == "$(native_key "$1")" ]] || return 1
  while read -r binary; do
    [[ -x "$previous/$binary" ]] || return 1
    # Every library it links must still be on the Frame.
    links="$(ldd "$previous/$binary" 2>/dev/null)" || return 1
    [[ "$links" != *'not found'* ]] || return 1
  done < <(native_binaries "$1")
}
NATIVE_REUSE=0
if [[ -n "${FRAMEWORK_NATIVE_OVERLAY:-}" && "$FRAMEWORK_NATIVE_OVERLAY" != skip ]]; then
  FRAMEWORK_NATIVE_OVERLAY=build
fi
# A clean install (the PC app's Reinstall → Clean install): every helper is built afresh, and a
# Frame that had the native panel must build it again (missing build files stop the install,
# which keeps the release it had, instead of falling back to the Steam dashboard).
CLEAN_INSTALL=0
if [[ "${FRAMEWORK_CLEAN_INSTALL:-}" == 1 ]]; then
  CLEAN_INSTALL=1
  if [[ -z "${FRAMEWORK_NATIVE_OVERLAY:-}" && -x "$ROOT/current/native/frame_overlay" ]]; then
    FRAMEWORK_NATIVE_OVERLAY=build
  fi
fi
if [[ "$CLEAN_INSTALL" == 1 ]]; then
  stage 'Clean install: building every native helper afresh'
elif native_reusable "${FRAMEWORK_NATIVE_OVERLAY:-build}"; then
  FRAMEWORK_NATIVE_OVERLAY="${FRAMEWORK_NATIVE_OVERLAY:-build}"
  NATIVE_REUSE=1
elif [[ -z "${FRAMEWORK_NATIVE_OVERLAY:-}" ]] && native_reusable skip &&
     ! pkg-config --exists Qt6WebEngineWidgets Qt6Gui Qt6Svg vulkan 2>/dev/null; then
  FRAMEWORK_NATIVE_OVERLAY=skip
  NATIVE_REUSE=1
fi
if [[ "$NATIVE_REUSE" == 0 ]]; then
for program in g++ pkg-config; do
  command -v "$program" >/dev/null || { echo "ERROR: Missing $program (needed to build the native helpers)" >&2; exit 1; }
done
if ! pkg-config --exists Qt6Gui; then
  echo 'ERROR: Qt GUI build dependencies are missing.' >&2
  exit 1
fi
# The native OpenVR panel (move, resize, Dock, detachable Command Bar) is built whenever this
# Frame has what it needs. FRAMEWORK_NATIVE_OVERLAY=skip keeps the Steam dashboard fallback.
if [[ -z "${FRAMEWORK_NATIVE_OVERLAY:-}" ]]; then
  if [[ -r "$OPENVR_HEADERS/openvr.h" && -r /usr/lib/libopenvr_api.so ]] &&
     pkg-config --exists Qt6WebEngineWidgets Qt6Gui Qt6Svg vulkan; then
    FRAMEWORK_NATIVE_OVERLAY=build
  else
    FRAMEWORK_NATIVE_OVERLAY=skip
    echo 'Native panel dependencies are missing; installing the Steam dashboard fallback.'
  fi
fi
if [[ "${FRAMEWORK_NATIVE_OVERLAY:-skip}" != skip ]]; then
  if [[ ! -r "$OPENVR_HEADERS/openvr.h" ]] || [[ ! -r /usr/lib/libopenvr_api.so ]] ||
     ! pkg-config --exists Qt6WebEngineWidgets Qt6Gui Qt6Svg vulkan; then
    echo 'ERROR: Native OpenVR, Vulkan, or Qt WebEngine build dependencies are missing.' >&2
    exit 1
  fi
fi
fi

mkdir -p "$RELEASES" "$USER_UNITS"
CONTENT_ROOT="$HOME/Documents/FrameWork"
install -d -m 700 "$CONTENT_ROOT" "$CONTENT_ROOT/Transfer" "$CONTENT_ROOT/Logs" \
  "$CONTENT_ROOT/Boot_Videos" "$CONTENT_ROOT/Splash_Images"
# v1.0.18–1.0.20 kept splash PNGs in the content root; they belong in Splash_Images.
for image in "$CONTENT_ROOT"/*; do
  if [[ "${image,,}" == *.png && -f "$image" && ! -L "$image" && ! -e "$CONTENT_ROOT/Splash_Images/${image##*/}" ]]; then
    mv -- "$image" "$CONTENT_ROOT/Splash_Images/"
  fi
done
VERSION='v1.2.1'
RELEASE="$RELEASES/${VERSION}-$(date -u +%Y%m%d%H%M%S)-$$"
STAGE="$(mktemp -d "$RELEASES/.stage.XXXXXXXX")"
TMP_LINK="$ROOT/.current-$$"
TMP_UNIT="$(mktemp "$USER_UNITS/.framework-unit.XXXXXXXX")"
OLD_UNIT="$(mktemp "$USER_UNITS/.framework-previous.XXXXXXXX")"
OLD_TARGET=''
OLD_ENABLED=''
OLD_ACTIVE=''
HAD_UNIT=false
COMMITTED=false
if [[ -L "$ROOT/current" ]]; then OLD_TARGET="$(readlink "$ROOT/current")"; fi
if [[ -f "$UNIT" ]]; then
  cp -- "$UNIT" "$OLD_UNIT"
  HAD_UNIT=true
  OLD_ENABLED="$(systemctl --user is-enabled framework.service 2>/dev/null || true)"
  OLD_ACTIVE="$(systemctl --user is-active framework.service 2>/dev/null || true)"
fi
cleanup() {
  local status=$?
  trap - EXIT
  if [[ "$COMMITTED" != true ]]; then
    echo 'Installation failed; restoring the previous FrameWork service and release.' >&2
    systemctl --user disable --now framework.service >/dev/null 2>&1 || true
    if [[ -n "$OLD_TARGET" ]]; then
      ln -s "$OLD_TARGET" "$TMP_LINK" 2>/dev/null || true
      mv -Tf -- "$TMP_LINK" "$ROOT/current" 2>/dev/null || true
    else
      rm -f -- "$ROOT/current"
    fi
    if [[ "$HAD_UNIT" == true ]]; then cp -- "$OLD_UNIT" "$UNIT"; else rm -f -- "$UNIT"; fi
    systemctl --user daemon-reload >/dev/null 2>&1 || true
    if [[ "$HAD_UNIT" == true ]]; then
      if [[ "$OLD_ENABLED" == enabled ]]; then systemctl --user enable framework.service >/dev/null 2>&1 || true; fi
      if [[ "$OLD_ACTIVE" == active ]]; then systemctl --user restart framework.service >/dev/null 2>&1 || true; fi
    fi
    rm -rf -- "$RELEASE"
  fi
  rm -rf -- "$STAGE"
  rm -f -- "$TMP_LINK" "$TMP_UNIT" "$OLD_UNIT"
  exit "$status"
}
trap cleanup EXIT
stage 'Copying FrameWork into place'

cp -R "$SOURCE_DIR/framework" "$STAGE/"
mkdir -p "$STAGE/modules/dock_folders"
cp "$SOURCE_DIR/modules/dock_folders/"*.js "$SOURCE_DIR/modules/dock_folders/manifest.json" "$STAGE/modules/dock_folders/"
# Every other built-in module (framework/modules.py BUILT_IN) is its manifest; Customization adds its scripts.
for module in cooling diagnostics tweaks capture playspaces devices control_strip controls screens customization; do
  mkdir -p "$STAGE/modules/$module"
  cp "$SOURCE_DIR/modules/$module/manifest.json" "$STAGE/modules/$module/"
done
cp "$SOURCE_DIR/modules/customization/system_theme.js" "$SOURCE_DIR/modules/customization/keyboard_theme.js" \
   "$SOURCE_DIR/modules/customization/framework_keyboard.js" "$SOURCE_DIR/modules/customization/keyboard_handle.js" \
   "$SOURCE_DIR/modules/customization/keyboard_layouts.json" "$STAGE/modules/customization/"
mkdir -p "$STAGE/native"
cp "$SOURCE_DIR/native/frame_overlay.cpp" "$SOURCE_DIR/native/framework_clipboard.cpp" \
   "$SOURCE_DIR/native/framework_input.cpp" "$SOURCE_DIR/native/framework_gaze.cpp" "$SOURCE_DIR/native/gestures.hpp" "$SOURCE_DIR/native/bracer_layout.hpp" "$SOURCE_DIR/native/monitor_tracking.hpp" "$SOURCE_DIR/native/monitor_controls.hpp" "$SOURCE_DIR/native/monitor_follow.hpp" "$SOURCE_DIR/native/bar_docking.hpp" "$SOURCE_DIR/native/overlay_coordinates.hpp" \
   "$SOURCE_DIR/native/panel.html" "$SOURCE_DIR/native/bar.html" "$SOURCE_DIR/native/framework.svg" "$STAGE/native/"
# frame_overlay.cpp's parts, compiled with it as one unit.
mkdir -p "$STAGE/native/overlay"
cp "$SOURCE_DIR/native/overlay/"*.hpp "$STAGE/native/overlay/"
# The gaze helper's action manifest and bindings.
mkdir -p "$STAGE/native/gaze"
cp "$SOURCE_DIR/native/gaze/"*.json "$STAGE/native/gaze/"
mkdir -p "$STAGE/tools"
cp "$SOURCE_DIR/tools/cooling_controller.py" "$SOURCE_DIR/tools/install-cooling-root.sh" \
   "$SOURCE_DIR/tools/perf_suite.py" "$SOURCE_DIR/tools/perf_timing.cpp" "$SOURCE_DIR/tools/repair_recording.py" \
   "$STAGE/tools/"
if [[ "$NATIVE_REUSE" == 1 ]]; then
  stage 'Reusing the native helpers (unchanged since the installed release)'
  while read -r binary; do
    cp -p -- "$ROOT/current/$binary" "$STAGE/$binary"
  done < <(native_binaries "$FRAMEWORK_NATIVE_OVERLAY")
else
  build_native "${FRAMEWORK_NATIVE_OVERLAY:-skip}" "$STAGE"
fi
native_key "${FRAMEWORK_NATIVE_OVERLAY:-skip}" > "$STAGE/native/build-key"
cp "$SOURCE_DIR/frameworkd.py" "$SOURCE_DIR/frameworkctl.py" "$STAGE/"
# Compile every runtime module so a syntax error fails the install, not the service.
stage 'Checking the service code'
python3 -m compileall -q "$STAGE/framework" >/dev/null
# About shows these copies (Settings → About → License). A bundle without them (from a PC app
# older than v1.1.1-beta.12) still installs; About then says they are missing.
for legal in LICENSE docs/THIRD_PARTY_NOTICES.md; do
  if [[ -f "$SOURCE_DIR/$legal" ]]; then cp -- "$SOURCE_DIR/$legal" "$STAGE/"; fi
done
python3 -m py_compile "$STAGE/frameworkd.py" "$STAGE/frameworkctl.py"
chmod -R u+rwX,go-rwx "$STAGE"
mv -- "$STAGE" "$RELEASE"
ln -s "$RELEASE" "$TMP_LINK"
mv -Tf -- "$TMP_LINK" "$ROOT/current"
cat > "$TMP_UNIT" <<SYSTEMD
# FrameWork user service, managed by the FrameWork installer
[Unit]
Description=FrameWork user service (Steam Frame dashboard customization)

[Service]
Type=simple
ExecStart=/usr/bin/python3 "$ROOT/current/frameworkd.py"
# Controls: if the service ends in a way its helper could not see, the aux button goes back to SteamVR.
ExecStopPost=-"$ROOT/current/native/framework_input" --restore-aux
Restart=on-failure
RestartSec=5
Environment=PYTHONDONTWRITEBYTECODE=1
NoNewPrivileges=yes
Nice=15
CPUWeight=10
MemoryHigh=450M
MemoryMax=700M

[Install]
WantedBy=default.target
SYSTEMD
chmod 0644 "$TMP_UNIT"
mv -f -- "$TMP_UNIT" "$UNIT"
UID_NOW="$(id -u)"
if [[ -S "/run/user/$UID_NOW/bus" ]]; then
  export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$UID_NOW}"
  export DBUS_SESSION_BUS_ADDRESS="${DBUS_SESSION_BUS_ADDRESS:-unix:path=/run/user/$UID_NOW/bus}"
fi
stage 'Restarting FrameWork (its panel closes and comes back; SteamVR keeps running)'
systemctl --user daemon-reload
systemctl --user enable framework.service
if [[ "$(systemctl --user is-enabled framework.service 2>/dev/null || true)" != enabled ]]; then
  echo 'ERROR: FrameWork could not be enabled to start with the SteamOS user session.' >&2
  exit 2
fi
systemctl --user restart framework.service
stage "Waiting for FrameWork to reach Steam's UI (up to 30 seconds)"
READY=false
for _ in {1..15}; do
  if systemctl --user is-active --quiet framework.service &&
     python3 "$ROOT/current/frameworkctl.py" doctor >/dev/null 2>&1; then
    READY=true
    break
  fi
  sleep 2
done
if [[ "$READY" != true ]]; then
  echo 'ERROR: Service or Steam UI injection did not become healthy within 30 seconds.' >&2
  python3 "$ROOT/current/frameworkctl.py" doctor >&2 || true
  exit 2
fi
# Start-menu launcher (also listed in Steam's "+" launch menu): starts FrameWork after Exit.
LAUNCHER="${XDG_DATA_HOME:-$HOME/.local/share}/applications/framework.desktop"
if [[ ! -e "$LAUNCHER" ]] || grep -q '^X-FrameWork-Managed=true' "$LAUNCHER"; then
  mkdir -p "$(dirname -- "$LAUNCHER")"
  cat > "$LAUNCHER.tmp" <<DESKTOP
[Desktop Entry]
Type=Application
Name=FrameWork
GenericName=Steam Frame dashboard tools
Comment=Start FrameWork after it has been exited
Exec=systemctl --user start framework.service
Icon=$ROOT/current/native/framework.svg
Terminal=false
Categories=Utility;
X-FrameWork-Managed=true
DESKTOP
  chmod 0644 "$LAUNCHER.tmp"
  mv -f -- "$LAUNCHER.tmp" "$LAUNCHER"
  command -v update-desktop-database >/dev/null && update-desktop-database -q "$(dirname -- "$LAUNCHER")" || true
fi
COMMITTED=true
# FrameWork itself is installed; the Cooling controller never undoes that if it fails.
if [[ "$COOLING_NEEDED" == 1 ]]; then
  COOLING_SCRIPT="$ROOT/current/tools/install-cooling-root.sh"
  if [[ -n "$SUDO_PASSWORD" ]] || sudo -n true 2>/dev/null; then
    stage 'Installing the Cooling controller'
    if [[ -n "$SUDO_PASSWORD" ]]; then
      cooling_install() { printf '%s\n' "$SUDO_PASSWORD" | sudo -S -p '' bash "$COOLING_SCRIPT"; }
    else
      cooling_install() { sudo -n bash "$COOLING_SCRIPT"; }
    fi
    if ! cooling_install; then
      echo 'The Cooling controller was not installed (check the Frame password); stock fan control stays on.' >&2
    fi
  elif [[ -f "$COOLING_DROPIN" ]]; then
    echo 'Cooling controller: the installed one keeps running. Install FrameWork with the Frame password to update it.'
  else
    echo 'Cooling controller: not installed (no Frame password). Stock fan control stays on until it is.'
  fi
fi
SUDO_PASSWORD=''
if [[ "$CLEAN_INSTALL" == 1 ]]; then
  # Only now that the new release runs: the older ones and any unfinished stages go.
  stage 'Clean install: removing older installed versions'
  for old in "$RELEASES"/* "$RELEASES"/.stage.*; do
    if [[ -d "$old" && "$old" != "$RELEASE" ]]; then rm -rf -- "$old"; fi
  done
fi
stage 'Done'
echo 'FrameWork installed and both Steam UI injections verified.'
echo 'Consolidation remains off by default; enabling it hides assigned originals immediately.'
