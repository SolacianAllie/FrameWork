"""The Panel keeps the size last set at each place (native/overlay/panel_pose.hpp): free, beside
Steam's window, beside a monitor and above a window. Docking never changes the free size, a
resized window moves the docked panel but never resizes it, and detaching gives the free size back.
(It used to follow the window's height, and docking above a narrow window or detaching wrote the
docked size over the free one, so the panel kept shrinking.)"""
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
from native_source import overlay_source  # noqa: E402

HEADERS = Path(os.environ.get('FRAMEWORK_OPENVR_HEADERS', ROOT / 'pc/native/openvr'))
LIB = Path(os.environ.get('FRAMEWORK_OPENVR_LIB',
                          str(Path.home() / '.local/share/Steam/steamapps/common/SteamVR/bin/linux64')))

FIXTURE = r'''
#define main framework_unused_main
#include "overlay_fixture.cpp"
#undef main
#include <cstdio>
#include <cstdlib>
static uintptr_t noop() { return 0; }
static void check(bool ok, const char *what) { if (!ok) { std::fprintf(stderr, "failed: %s\n", what); std::abort(); } }
static bool near(float a, float b) { return std::abs(a - b) < 0.002f; }
// A flat window 1 m wide, its right edge at x = 0.5 and its middle 1.5 m up, `h` tall.
static PanelPose::SteamRect window(float h) {
  PanelPose::SteamRect r;
  r.edge = {0.5f, 1.5f, -1}; r.x = {1, 0, 0}; r.y = {0, 1, 0}; r.z = {0, 0, 1};
  r.height = h; r.span = 1.0f; r.side = 1; r.target = 7;
  return r;
}
int main(int argc, char **argv) {
  QGuiApplication app(argc, argv);
  void *table[256]; for (auto &p : table) p = reinterpret_cast<void*>(noop);
  struct Fake { void **table; } fake{table};
  PanelPose pose(reinterpret_cast<vr::IVROverlay*>(&fake), 1);
  pose.placement.width = 0.5f; pose.placement.height = 0.6f; pose.placement.ratio = 0.55f;

  // Beside Steam's window, the first time: the window's height and the old proportions.
  pose.placement.attached = true;
  check(pose.layoutAttached(window(1.0f)), "docks");
  check(near(pose.widthMeters(), 0.55f) && near(pose.heightMeters(), 1.0f), "first size beside Steam");
  // The window made smaller: the panel stays its size, top-aligned with it.
  pose.layoutAttached(window(0.4f));
  check(near(pose.widthMeters(), 0.55f) && near(pose.heightMeters(), 1.0f), "a smaller window does not shrink it");
  check(near(column(pose.transform(), 3).y, 1.5f + 0.2f - 0.5f), "top-aligned");
  // Made larger there: kept there, the free size untouched.
  pose.scale(1.2f);
  check(near(pose.placement.steamSide.width, 0.66f) && near(pose.placement.steamSide.height, 1.2f), "beside-Steam size kept");
  check(near(pose.placement.width, 0.5f) && near(pose.placement.height, 0.6f), "free size untouched while docked");
  pose.remember();
  check(near(pose.placement.width, 0.5f), "remembering a docked panel leaves the free size");
  // Detached: the free size again, its left edge and top where they were by the window.
  const V3 before = column(pose.transform(), 3);
  const float left = before.x - pose.widthMeters() / 2, top = before.y + pose.heightMeters() / 2;
  pose.setAttach(false);
  check(!pose.attached() && near(pose.widthMeters(), 0.5f) && near(pose.heightMeters(), 0.6f), "detached at the free size");
  const V3 after = column(pose.transform(), 3);
  check(near(after.x - 0.25f, left) && near(after.y + 0.3f, top), "the edge by the window stays put");

  // Beside a monitor: Steam's size the first time, then its own.
  PanelPose::DockDrop monitor; monitor.valid = true; monitor.steam = false; monitor.side = 1;
  monitor.monitor = QJsonObject{{"id", "m1"}}; monitor.rect = window(0.3f);
  check(pose.applyDrop(monitor), "docks beside the monitor");
  check(near(pose.widthMeters(), 0.66f) && near(pose.heightMeters(), 1.2f), "a monitor starts from Steam's size");
  pose.scale(0.75f);
  check(near(pose.placement.monitorSide.width, 0.495f) && near(pose.placement.steamSide.width, 0.66f), "each side keeps its own");
  pose.setMonitor(false, {});
  check(near(pose.placement.width, 0.5f) && near(pose.placement.height, 0.6f), "off the monitor: the free size");

  // Above a window narrower than the panel: narrowed there, nothing saved narrower.
  pose.placement.width = 0.9f; pose.placement.height = 0.3f;
  PanelPose::DockDrop above; above.valid = true; above.steam = true; above.side = 1; above.top = 1;
  above.rect = window(1.0f); above.rect.span = 0.6f;
  check(pose.applyDrop(above), "docks above");
  check(near(pose.widthMeters(), 0.6f) && near(pose.heightMeters(), 0.3f), "as wide as the window at most");
  check(near(pose.placement.above.width, 0.9f) && near(pose.placement.width, 0.9f), "no saved size narrowed");
  pose.setAttach(false);
  check(near(pose.widthMeters(), 0.9f), "detached from above: the free width");

  // Saved and loaded.
  Placement loaded;
  check(loaded.load(pose.placement.json()), "loads");
  check(near(loaded.steamSide.width, 0.66f) && near(loaded.monitorSide.height, 0.9f) && near(loaded.above.width, 0.9f), "sizes saved");
  Placement old;
  check(old.load(QJsonObject{{"width", 0.5}, {"right", 0}, {"up", 0}, {"ahead", 1}}) && !old.steamSide.set(), "older saves load");
  std::puts("panel size ok");
  return 0;
}
'''


class NativePanelSizeTest(unittest.TestCase):
    def test_each_place_keeps_its_size(self):
        if not (shutil.which('g++') and shutil.which('pkg-config') and (HEADERS / 'openvr.h').is_file() and
                (LIB / 'libopenvr_api.so').exists() and
                subprocess.run(['pkg-config', '--exists', 'Qt6WebEngineWidgets', 'Qt6Svg', 'vulkan']).returncode == 0):
            self.skipTest('native overlay build dependencies unavailable')
        with tempfile.TemporaryDirectory(prefix='framework-panel-size-') as work:
            dest = Path(work)
            (dest / 'overlay_fixture.cpp').write_text(overlay_source())
            (dest / 'main.cpp').write_text(FIXTURE)
            flags = shlex.split(subprocess.check_output(
                ['pkg-config', '--cflags', '--libs', 'Qt6WebEngineWidgets', 'Qt6Svg', 'vulkan'], text=True))
            subprocess.run(['g++', '-std=c++17', '-O0', '-Wno-subobject-linkage', '-fPIC', '-pthread', '-I' + str(HEADERS),
                            '-I' + str(ROOT / 'native'), '-I' + str(ROOT / 'native/overlay'), str(dest / 'main.cpp'), *flags,
                            '-L' + str(LIB), '-lopenvr_api', '-Wl,-rpath,' + str(LIB), '-o', str(dest / 'test')], check=True)
            result = subprocess.run([str(dest / 'test'), '-platform', 'offscreen'], capture_output=True, text=True,
                                    env={**os.environ, 'QT_QPA_PLATFORM': 'offscreen'}, timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr[-3000:])
            self.assertIn('panel size ok', result.stdout)


if __name__ == '__main__':
    unittest.main()
