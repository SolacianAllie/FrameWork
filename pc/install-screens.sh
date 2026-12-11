#!/usr/bin/env bash
# Stage a Screens-only update. Never restart a service or a connected OpenVR client.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
dest="${XDG_DATA_HOME:-$HOME/.local/share}/framework-pc"
install -d -m 700 "$dest" "$dest/native"
bash "$here/install-screens-identities.sh"
bash "$here/install-screens-input.sh" "$dest/native"
bash "$here/build-screens.sh" "$dest/native/framework_screens"
stage_file() {
  local source="$1" name="$2" temporary
  temporary="$(mktemp "$dest/$name.XXXXXX")"
  if ! install -m 644 "$source" "$temporary"; then
    rm -f -- "$temporary"
    return 1
  fi
  mv -f -- "$temporary" "$dest/$name"
}
# The app's files (app-files.txt) and its parts (pc_gui/), so the companion and the app match the helper.
while read -r source name; do
  [[ -z "$source" || "$source" == '#'* ]] && continue
  stage_file "$here/../$source" "${name:-${source##*/}}"
done < "$here/app-files.txt"
install -d "$dest/pc_gui"
for part in "$here"/pc_gui/*.py; do stage_file "$part" "pc_gui/${part##*/}"; done
for part in "$dest"/pc_gui/*.py; do [[ -e "$here/pc_gui/${part##*/}" ]] || rm -f -- "$part"; done
python3 -m py_compile "$dest"/*.py "$dest"/pc_gui/*.py
echo 'Screens update staged. The running helper and SteamVR connection remain unchanged.'
echo 'Quit SteamVR normally and start it again to load the new helper.'
echo 'Restart the PC companion and GUI to load the monitor API and Settings → PC App → Monitors:'
echo 'systemctl --user restart framework-pc.service framework-pc-gui.service'
