// FrameWork's independent OpenVR panel. Built on the Frame from its installed SDK.
// JSON lines on stdin: state, reply, toggle, hide, placement, attach, panel, playspace, stop
//   (test_* only with FRAMEWORK_OVERLAY_TEST_INPUT).
// JSON lines on stdout: ready, rpc, menu, shown, placement, playspace, log. No network listener or root privileges.
#include <openvr.h>
#include <vulkan/vulkan.h>
#include "monitor_tracking.hpp"
#include "monitor_controls.hpp"
#include "monitor_follow.hpp"
#include "bar_docking.hpp"
#include "bracer_layout.hpp"
#include "overlay_coordinates.hpp"
#include <QUuid>

#include <QApplication>
#include <QByteArray>
#include <QDateTime>
#include <QElapsedTimer>
#include <QEvent>
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QMouseEvent>
#include <QPainter>
#include <QPainterPath>
#include <QProcess>
#include <QRegularExpression>
#include <QSvgRenderer>
#include <QSocketNotifier>
#include <QTimer>
#include <QUrl>
#include <QWebEnginePage>
#include <QWebEngineSettings>
#include <QWebEngineView>
#include <QWheelEvent>

#include <algorithm>
#include <array>
#include <atomic>
#include <cerrno>
#include <condition_variable>
#include <deque>
#include <fcntl.h>
#include <mutex>
#include <pthread.h>
#include <sstream>
#include <thread>
#include <unistd.h>
#include <cmath>
#include <chrono>
#include <csignal>
#include <cstdio>
#include <cstring>
#include <functional>
#include <map>
#include <memory>
#include <unordered_map>
#include <sstream>
#include <string>
#include <unistd.h>
#include <vector>

namespace {
// Largest page (and texture) in pixels. The texture always matches the page exactly: SteamVR
// maps laser hits over the whole texture, so a partly used texture misplaces every click.
constexpr int kTexW = 1200, kTexH = 1200;
// A Command Bar docked across the window's top is as wide as the window, so the page (and the
// bar's texture) may be wider than any panel.
constexpr int kPageW = 2048;
// The Command Bar's own page (docked to the window) may be wider than the panel's: as wide as
// the largest Steam window at the panel's text size.
constexpr int kBarPageW = 8192;
// A docked bar's width meaning "the window's whole width", whatever that becomes.
constexpr float kBarFull = 8.0f;
constexpr float kMinWidth = 0.22f, kMaxWidth = 1.40f, kMinHeight = 0.20f, kMaxHeight = 1.40f;
constexpr float kMinRatio = 0.25f, kMaxRatio = 2.5f, kMinZoom = 0.6f, kMaxZoom = 2.0f;
// Free-standing panels keep a constant pixel density, so dragging an edge adds room rather
// than stretching: 1250 px per metre (600 px across the default 0.48 m).
constexpr float kDensity = 1250.0f;
// Docked panels use the same density, so the page looks the same wherever the panel is (it
// used to follow the Steam window's scale, which squeezed the page beside a small window).
constexpr float kPi = 3.14159265f;

struct Pixels { int w = 600, h = 720; double zoom = 1.0; };
Pixels pixelsFor(float widthM, float heightM, float zoom) {
  const double pw = widthM * kDensity, ph = heightM * kDensity, z = zoom;
  const double fit = std::min({1.0, kTexW / pw, kTexH / ph});
  return {std::max(16, int(std::lround(pw * fit))), std::max(16, int(std::lround(ph * fit))), z * fit};
}

void sendLine(const QJsonObject &object) {
  const QByteArray line = QJsonDocument(object).toJson(QJsonDocument::Compact) + '\n';
  std::fwrite(line.constData(), 1, line.size(), stdout);
  std::fflush(stdout);
}
// Logs a step of the helper's main thread that took long enough to hold up following the window.
struct SlowLog {
  const char *name; QElapsedTimer timer; qint64 limit;
  explicit SlowLog(const char *step, qint64 ms = 40) : name(step), limit(ms) { timer.start(); }
  ~SlowLog() {
    const qint64 ms = timer.elapsed();
    if (ms >= limit) sendLine(QJsonObject{{"type", "log"}, {"text", QString("Slow step: %1 took %2 ms").arg(name).arg(ms)}});
  }
};
QString jsValue(const QJsonValue &value) {
  const QByteArray wrapped = QJsonDocument(QJsonArray{value}).toJson(QJsonDocument::Compact);
  return QString::fromUtf8(wrapped.mid(1, wrapped.size() - 2));
}
bool testMode() { return qEnvironmentVariableIsSet("FRAMEWORK_OVERLAY_TEST_INPUT"); }
// The page's pixels as the textures take them: Qt's premultiplied ARGB, which is BGRA in memory
// (the textures are B8G8R8A8 and the overlays are flagged premultiplied).
QImage asTexture(const QImage &image) {
  return image.format() == QImage::Format_ARGB32_Premultiplied ? image
                                                               : image.convertToFormat(QImage::Format_ARGB32_Premultiplied);
}
// A fast 64-bit fingerprint of a frame's pixels, to skip uploading an unchanged frame.
// (SHA-1 over every 4-8 MB frame took most of the helper's CPU time.) Four independent lanes
// keep the multiplier busy; a collision only delays one frame until the next change.
QByteArray frameHash(const uchar *data, size_t size) {
  constexpr uint64_t k = 0x9E3779B97F4A7C15ull;
  uint64_t a = 0x243F6A8885A308D3ull ^ size, b = 0x13198A2E03707344ull, c = 0xA4093822299F31D0ull,
           d = 0x082EFA98EC4E6C89ull;
  const auto mix = [](uint64_t h, uint64_t w) { h = (h ^ w) * 0xFF51AFD7ED558CCDull; return (h << 29) | (h >> 35); };
  size_t i = 0;
  for (; i + 32 <= size; i += 32) {
    uint64_t w[4]; std::memcpy(w, data + i, 32);
    a = mix(a, w[0]); b = mix(b, w[1]); c = mix(c, w[2]); d = mix(d, w[3]);
  }
  for (; i < size; ++i) a = mix(a, data[i]);
  uint64_t h = a ^ (b * k) ^ ((c << 17) | (c >> 47)) ^ (d * 0xC4CEB9FE1A85EC53ull);
  h ^= h >> 33; h *= 0xFF51AFD7ED558CCDull; h ^= h >> 33;
  return QByteArray(reinterpret_cast<const char *>(&h), sizeof h);
}

// A surface being resized shows the page at its own scale on a larger canvas, of which it shows
// the part matching its size of the moment (a SteamVR surface keeps its picture's proportions,
// so a stretched picture would grow both ways). Canvas the page does not cover yet takes the
// page's background (the most common colour down its right edge) as one block: beside the
// panel's rows (its painted right edge, widened over its rounded corners) and below the page
// when the panel reaches its bottom. Premultiplied BGRA pixels, `w` x `h`, at the top left.
void fillCanvas(QImage &canvas, int cw, int ch, const uchar *pixels, int w, int h) {
  if (canvas.width() != cw || canvas.height() != ch) canvas = QImage(cw, ch, QImage::Format_ARGB32_Premultiplied);
  const int rows = std::min(h, ch), cols = std::min(w, cw);
  const auto *source = reinterpret_cast<const uint32_t *>(pixels);
  auto opaque = [&](int x, int y) { return w > 0 && (source[size_t(y) * w + std::max(0, x)] >> 24) == 255; };
  // The longest run of rows with a painted right edge: the panel (or the bar), not a tab above it.
  int runStart = 0, runLength = 0;
  for (int y = 0, start = -1; y < rows; ++y) {
    if (!opaque(w - 1, y)) { start = -1; continue; }
    if (start < 0) start = y;
    if (y - start + 1 > runLength) { runLength = y - start + 1; runStart = start; }
  }
  constexpr int kCorner = 24;  // a little more than the cards' 18 px corner radius
  int top = runStart, bottom = runStart + runLength;
  while (top > 0 && runStart - top < kCorner && opaque(w - 1 - kCorner, top - 1)) --top;
  while (bottom < rows && bottom - (runStart + runLength) < kCorner && opaque(w - 1 - kCorner, bottom)) ++bottom;
  std::unordered_map<uint32_t, int> counts;
  uint32_t background = 0; int best = 0;
  for (int y = runStart; y < runStart + runLength && w >= 2; ++y) {
    const uint32_t pixel = source[size_t(y) * w + w - 2];
    if ((pixel >> 24) == 255 && ++counts[pixel] > best) { best = counts[pixel]; background = pixel; }
  }
  const bool reachesBottom = runLength > 0 && bottom >= rows;
  for (int y = 0; y < ch; ++y) {
    auto *line = reinterpret_cast<uint32_t *>(canvas.scanLine(y));
    if (y < rows) {
      std::memcpy(line, source + size_t(y) * w, size_t(cols) * 4);
      std::fill(line + cols, line + cw, y >= top && y < bottom ? background : 0u);
    } else {
      std::fill(line, line + cw, reachesBottom ? background : 0u);
    }
  }
}

class BridgePage : public QWebEnginePage {
 public:
  std::function<void(const QString &)> onConsole;
  using QWebEnginePage::QWebEnginePage;
 protected:
  void javaScriptConsoleMessage(JavaScriptConsoleMessageLevel, const QString &message,
                                int, const QString &) override {
    if (onConsole) onConsole(message);
  }
};

// The overlay's mouse scale: always the size of the texture on screen, which is exactly the
// page (origin bottom-left in OpenVR, top-left in the page).
// A surface may show only a horizontal band of the page (a detached Command Bar and the panel
// below it share one page): `offsetY` is where that band starts in the page.
struct MouseMap { int w = 600, h = 720, offsetY = 0; };
MouseMap gMainMap, gStripMap;
const MouseMap *gMap = &gMainMap;
QPoint viewPointOf(const vr::VREvent_Mouse_t &mouse, QSize size) {
  return QPoint(std::clamp(int(mouse.x), 0, size.width() - 1),
                std::clamp(gMap->offsetY + gMap->h - 1 - int(mouse.y), 0, size.height() - 1));
}
void mouseEvent(QWebEngineView &view, QEvent::Type type, const vr::VREvent_Mouse_t &mouse,
                Qt::MouseButton button, Qt::MouseButtons buttons) {
  const QPoint viewPoint = viewPointOf(mouse, view.size());
  QWidget *target = view.childAt(viewPoint);
  if (!target) target = &view;
  const QPoint local = target->mapFrom(&view, viewPoint);
  QMouseEvent event(type, QPointF(local), QPointF(viewPoint), QPointF(view.mapToGlobal(viewPoint)),
                    button, buttons, Qt::NoModifier);
  QApplication::sendEvent(target, &event);
}
// A pointer event at `viewPoint` (view pixels; outside the view, it leaves the page).
void pageMouse(QWebEngineView &view, QEvent::Type type, QPoint viewPoint, Qt::MouseButton button,
               Qt::MouseButtons buttons) {
  const QPoint inside(std::clamp(viewPoint.x(), 0, std::max(0, view.width() - 1)),
                      std::clamp(viewPoint.y(), 0, std::max(0, view.height() - 1)));
  QWidget *target = view.childAt(inside);
  if (!target) target = &view;
  const QPoint local = target->mapFrom(&view, viewPoint);
  QMouseEvent event(type, QPointF(local), QPointF(viewPoint), QPointF(view.mapToGlobal(viewPoint)),
                    button, buttons, Qt::NoModifier);
  QApplication::sendEvent(target, &event);
}
void wheelAngle(QWebEngineView &view, const QPoint &viewPoint, const QPoint &angle) {
  QWidget *target = view.childAt(viewPoint);
  if (!target) target = &view;
  const QPoint local = target->mapFrom(&view, viewPoint);
  if (angle.isNull()) return;
  QWheelEvent event(QPointF(local), QPointF(view.mapToGlobal(viewPoint)), QPoint(), angle,
                    Qt::NoButton, Qt::NoModifier, Qt::NoScrollPhase, false);
  QApplication::sendEvent(target, &event);
}

// ---- small rigid-transform math -------------------------------------------------------
struct V3 { float x = 0, y = 0, z = 0; };
V3 operator+(V3 a, V3 b) { return {a.x + b.x, a.y + b.y, a.z + b.z}; }
V3 operator-(V3 a, V3 b) { return {a.x - b.x, a.y - b.y, a.z - b.z}; }
V3 operator*(V3 a, float s) { return {a.x * s, a.y * s, a.z * s}; }
float dot(V3 a, V3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
float length(V3 a) { return std::sqrt(dot(a, a)); }
V3 cross(V3 a, V3 b) { return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x}; }
V3 unit(V3 a) { const float l = length(a); return l > 1e-6f ? a * (1.0f / l) : a; }
V3 column(const vr::HmdMatrix34_t &m, int c) { return {m.m[0][c], m.m[1][c], m.m[2][c]}; }
V3 apply(const vr::HmdMatrix34_t &m, V3 p) {
  return column(m, 0) * p.x + column(m, 1) * p.y + column(m, 2) * p.z + column(m, 3);
}
// Inverse of a rotation with per-axis scale. Steam's overlay coordinate transforms
// are scaled (metres per unit width), so a plain transpose would shrink the result.
V3 applyInverse(const vr::HmdMatrix34_t &m, V3 p) {
  const V3 d = p - column(m, 3);
  auto along = [&](int c) {
    const V3 axis = column(m, c);
    const float squared = dot(axis, axis);
    return squared > 1e-12f ? dot(axis, d) / squared : 0.0f;
  };
  return {along(0), along(1), along(2)};
}
vr::HmdMatrix34_t fromAxes(V3 x, V3 y, V3 z, V3 t) {
  return {{{x.x, y.x, z.x, t.x}, {x.y, y.y, z.y, t.y}, {x.z, y.z, z.z, t.z}}};
}
// Upright panel at `center` whose face points (horizontally) toward `viewer`.
vr::HmdMatrix34_t facing(V3 center, V3 viewer) {
  V3 z = viewer - center; z.y = 0;
  float l = length(z);
  if (l < 0.05f) { z = {0, 0, 1}; l = 1; }
  z = z * (1.0f / l);
  return fromAxes({z.z, 0, -z.x}, {0, 1, 0}, z, center);
}

// ---- persistent placement --------------------------------------------------------------
// Offsets are relative to the wearer's gaze (yaw only) at the moment the panel opens, so a
// panel moved "low and to the left" opens low and to the left next time too.
struct Placement {
  // `width`/`height`: the free panel's size.
  float width = 0.48f, height = 0.576f, zoom = 0.81f, right = 0.0f, up = -0.10f, ahead = 0.85f;
  // Attached: docked beside a window (top-aligned) or above it.
  bool attached = false;
  // The width over the window's height the panel took beside a window before it kept sizes of
  // its own: only the first size beside a window comes from it now.
  float ratio = 0.55f;
  int top = -1;  // -1 side docking; 0/1/2 above left/center/right
  int side = 1;  // docked on the window's right (1) or left (-1)
  // Each place keeps the size last set there (0: none yet), whatever the window's size: beside
  // Steam's window, beside a monitor, and above a window. Docking never changes the free size.
  struct Size {
    float width = 0, height = 0;
    bool set() const { return width > 0 && height > 0; }
  };
  Size steamSide, monitorSide, above;
  QJsonObject json() const {
    QJsonObject out{{"width", width}, {"height", height}, {"zoom", zoom}, {"right", right}, {"up", up},
            {"ahead", ahead}, {"attached", attached}, {"ratio", ratio}, {"side", side}};
    if(top>=0)out.insert("top",top);
    QJsonObject places;
    for (const auto &[name, size] : {std::pair<const char *, const Size &>{"steam", steamSide}, {"monitor", monitorSide}, {"above", above}})
      if (size.set()) places.insert(name, QJsonObject{{"width", size.width}, {"height", size.height}});
    if (!places.isEmpty()) out.insert("places", places);
    return out;
  }
  static bool finiteIn(const QJsonValue &v, double lo, double hi) {
    return v.isDouble() && std::isfinite(v.toDouble()) && v.toDouble() >= lo && v.toDouble() <= hi;
  }
  static Size sizeFrom(const QJsonValue &v) {
    const QJsonObject o = v.toObject();
    if (!finiteIn(o.value("width"), kMinWidth, kMaxWidth) || !finiteIn(o.value("height"), kMinHeight, kMaxHeight)) return {};
    return {float(o.value("width").toDouble()), float(o.value("height").toDouble())};
  }
  bool load(const QJsonObject &o) {
    if (!finiteIn(o.value("width"), kMinWidth, kMaxWidth) || !finiteIn(o.value("right"), -2, 2) ||
        !finiteIn(o.value("up"), -2, 2) || !finiteIn(o.value("ahead"), 0.3, 3)) return false;
    width = float(o.value("width").toDouble()); right = float(o.value("right").toDouble());
    up = float(o.value("up").toDouble()); ahead = float(o.value("ahead").toDouble());
    // Older saves have only a width with the original 600x720 shape.
    height = finiteIn(o.value("height"), kMinHeight, kMaxHeight) ? float(o.value("height").toDouble())
                                                                   : std::clamp(width * 1.2f, kMinHeight, kMaxHeight);
    zoom = finiteIn(o.value("zoom"), kMinZoom, kMaxZoom) ? float(o.value("zoom").toDouble()) : 0.81f;
    // The previous default was 1.0. Apply the new two-step-smaller default to
    // existing untouched placements while preserving other saved text sizes.
    if (std::abs(zoom - 1.0f) < 0.0001f) zoom = 0.81f;
    attached = o.value("attached").toBool(false);
    ratio = finiteIn(o.value("ratio"), kMinRatio, kMaxRatio) ? float(o.value("ratio").toDouble()) : 0.55f;
    side = o.value("side").toInt(1) < 0 ? -1 : 1;
    top=std::clamp(o.value("top").toInt(-1),-1,2);
    const QJsonObject places = o.value("places").toObject();
    steamSide = sizeFrom(places.value("steam")); monitorSide = sizeFrom(places.value("monitor"));
    above = sizeFrom(places.value("above"));
    return true;
  }
};

#include "overlay/vulkan_upload.hpp"
#include "overlay/capture.hpp"

#include "overlay/panel_pose.hpp"
}

#include "overlay/wrist_settings.hpp"

#include "overlay/laser_gate.hpp"

// Resolve the role colours in one pass so a theme colour can itself match a swatch.
static QString themedIcon(const QString &icon, const QColor &face, const QColor &blue,
                          const QColor &accent, const QColor &background) {
  static const QRegularExpression swatches("#17283b|#30b9ff|#9d66ff|#101c2b",
                                         QRegularExpression::CaseInsensitiveOption);
  const std::map<QString, QString> paints{
    {"#17283b", face.name()}, {"#30b9ff", blue.name()}, {"#9d66ff", accent.name()}, {"#101c2b", background.name()}
  };
  QString svg;
  qsizetype end = 0;
  auto matches = swatches.globalMatch(icon);
  while (matches.hasNext()) {
    const auto match = matches.next();
    svg += QStringView(icon).mid(end, match.capturedStart() - end);
    svg += paints.at(match.captured().toLower());
    end = match.capturedEnd();
  }
  svg += QStringView(icon).mid(end);
  return svg;
}

#include "overlay/wrist_menu.hpp"
#include "overlay/keyboard_dock.hpp"
#include "overlay/visor.hpp"
#include "overlay/playspace.hpp"

// The Command Bar on the Visor: a copy of the panel page showing the bar alone (`?view=visorbar`),
// as wide as kVisorBarW and as tall as the bar is (it grows as its cards open).
constexpr int kVisorBarW = 1000;
constexpr float kVisorBarDensity = 1600.0f;  // pixels per metre at a metre away
// The Visor's Panel page's requests go out as 3 x kWristRpc + kVisorPanelRpc + id (an int: id
// stays under 40 million); the Visor's bar page uses the ids below kVisorPanelRpc.
constexpr int kVisorPanelRpc = 300000000;
// The reply to a Bracer action button's request (below the Visor's own kRpcId); nothing waits for it.
constexpr int kBracerRunRpc = 599999998;
// The reply to the keyboard's resize grip saving its size; nothing waits for it.
constexpr int kKeyboardSizeRpc = 599999997;
struct VisorBarPage {
  std::unique_ptr<QWebEngineView> view;
  BridgePage *page = nullptr;
  bool loaded = false, down = false, captureQueued = false;
  int height = 0, texH = 0;
  QString place;
  QByteArray hash;
  QElapsedTimer dirty, upload, input, wanted;
  QPoint at;
};
// The Visor's own Panel: another copy of the panel page (`?view=visorpanel`), rail first, its
// rail on the side of the Visor's button. Closed to its rail, only the rail's part of the page is
// shown (`region`, in the view's pixels), so the empty rest takes no laser.
struct VisorPanelPage {
  std::unique_ptr<QWebEngineView> view;
  BridgePage *page = nullptr;
  bool loaded = false, down = false, captureQueued = false, shown = false;
  QString side;
  QByteArray hash;
  QRect rail, region;
  QElapsedTimer dirty, upload, input, wanted;
  QPoint at;
  vr::TrackedDeviceIndex_t device = vr::k_unTrackedDeviceIndexInvalid;
};
struct BracerPageState {
  std::unique_ptr<QWebEngineView> view;
  BridgePage *page=nullptr;
  bool loaded=false,await=false,keyboardNoted=false,laserDown=false,captureQueued=false,viewportReady=false;
  int layoutEpoch=0;
  double zoom=1.;
  QString showing,railJson;
  QByteArray previousHash;
  QElapsedTimer dirty,input,upload,show,used,scrollClock;
  QPointF scroll,scrollAt;
  QPoint laserAt;
  std::function<void()> showModule,ensureView,grabNow,flushScroll,pollLaser,refreshRail;
  std::function<void(bool)> copy;
  std::unique_ptr<QTimer> timer;
};

int main(int argc, char **argv) {
  if (argc != 2 || !QFileInfo::exists(QString::fromLocal8Bit(argv[1]))) {
    std::fprintf(stderr, "Usage: frame_overlay /path/to/panel.html\n");
    return 2;
  }
  QApplication app(argc, argv);
  vr::EVRInitError initError = vr::VRInitError_None;
  vr::VR_Init(&initError, vr::VRApplication_Overlay);
  if (initError != vr::VRInitError_None || !vr::VROverlay()) {
    std::fprintf(stderr, "OpenVR init failed: %d\n", int(initError));
    return 1;
  }
  auto *overlay = vr::VROverlay();
  vr::VROverlayHandle_t handle = vr::k_ulOverlayHandleInvalid;
  // Test runs use their own key so they can't collide with an installed service's panel.
  auto error = overlay->CreateOverlay(testMode() ? "com.framework.panel.test" : "com.framework.panel",
                                      "FrameWork", &handle);
  if (error != vr::VROverlayError_None) {
    std::fprintf(stderr, "CreateOverlay failed: %d\n", int(error));
    vr::VR_Shutdown();
    return 1;
  }
  vr::HmdVector2_t mouseScale = {{600.0f, 720.0f}};
  PanelPose panelPose(overlay, handle);
  panelPose.snaps = true;
  error = overlay->SetOverlayInputMethod(handle, vr::VROverlayInputMethod_Mouse);
  if (error == vr::VROverlayError_None) error = overlay->SetOverlayMouseScale(handle, &mouseScale);
  // Stay visible while Steam's dashboard is open (the toggle lives in its bar). Over Desktop, games
  // or other utilities it takes the laser only while it is aimed at (LaserGate).
  if (error == vr::VROverlayError_None)
    error = overlay->SetOverlayFlag(handle, vr::VROverlayFlags_VisibleInDashboard, true);
  if (error == vr::VROverlayError_None)
    error = overlay->SetOverlayFlag(handle, vr::VROverlayFlags_SendVRSmoothScrollEvents, true);
  overlay->SetOverlayFlag(handle, vr::VROverlayFlags_IsPremultiplied, true);
  if (error != vr::VROverlayError_None) {
    std::fprintf(stderr, "Overlay setup failed: %d\n", int(error));
    overlay->DestroyOverlay(handle); vr::VR_Shutdown(); return 1;
  }
  panelPose.placeFromSaved();
  overlay->SetOverlaySortOrder(handle,4);
  // A second surface that can show the Command Bar on its own. Without it the bar simply
  // stays on the panel.
  vr::VROverlayHandle_t stripHandle = vr::k_ulOverlayHandleInvalid;
  if (overlay->CreateOverlay(testMode() ? "com.framework.bar.test" : "com.framework.bar",
                             "FrameWork Command Bar", &stripHandle) == vr::VROverlayError_None) {
    overlay->SetOverlayInputMethod(stripHandle, vr::VROverlayInputMethod_Mouse);
    overlay->SetOverlaySortOrder(stripHandle,5);
    overlay->SetOverlayFlag(stripHandle, vr::VROverlayFlags_VisibleInDashboard, true);
    overlay->SetOverlayFlag(stripHandle, vr::VROverlayFlags_IsPremultiplied, true);
  } else {
    stripHandle = vr::k_ulOverlayHandleInvalid;
  }
  PanelPose stripPose(overlay, stripHandle);
  stripPose.placement.up = 0.25f;
  // The Bracer button (the icon sits beside the panel page).
  WristMenu wrist(overlay, QFileInfo(QString::fromLocal8Bit(argv[1])).absolutePath() + "/framework.svg");
  WristMenu secondaryWrist(overlay,QFileInfo(QString::fromLocal8Bit(argv[1])).absolutePath()+"/framework.svg","secondary");
  LaserGate laserGate(overlay);
  wrist.gate = &laserGate;secondaryWrist.gate=&laserGate;
  // The resize grip follows Steam's keyboard.
  KeyboardDock keyboardDock(overlay);
  keyboardDock.gate = &laserGate;
  // The Visor: the Panel's button and the clock and battery cards, held in view.
  Visor visor(overlay, QFileInfo(QString::fromLocal8Bit(argv[1])).absolutePath() + "/framework.svg");
  visor.gate = &laserGate;
  laserGate.clicked = [&](const vr::HmdVector3_t &p) { visor.clicked(V3{p.v[0], p.v[1], p.v[2]}); };
  // The Diagnostics card's frames: SteamVR's frame timings since the last reading (up to 64, about
  // half a second at 120 Hz: it reads five times a second), and the headset's refresh rate.
  visor.readTimings = [](std::vector<vr::Compositor_FrameTiming> &out, float &hz) {
    vr::IVRCompositor *compositor = vr::VRCompositor();
    vr::IVRSystem *system = vr::VRSystem();
    if (system) hz = system->GetFloatTrackedDeviceProperty(vr::k_unTrackedDeviceIndex_Hmd, vr::Prop_DisplayFrequency_Float);
    if (!compositor) return;
    out.assign(64, vr::Compositor_FrameTiming{});
    out[0].m_nSize = sizeof(vr::Compositor_FrameTiming);
    out.resize(compositor->GetFrameTimings(out.data(), uint32_t(out.size())));
  };
  // The Controllers card: each hand's controller battery, from SteamVR.
  visor.readControllers = [](std::vector<Visor::Controller> &out) {
    out.clear();
    vr::IVRSystem *system = vr::VRSystem();
    if (!system) return;
    for (vr::TrackedDeviceIndex_t d = 1; d < vr::k_unMaxTrackedDeviceCount; ++d) {
      if (system->GetTrackedDeviceClass(d) != vr::TrackedDeviceClass_Controller || !system->IsTrackedDeviceConnected(d)) continue;
      const vr::ETrackedControllerRole role = system->GetControllerRoleForTrackedDeviceIndex(d);
      if (role != vr::TrackedControllerRole_LeftHand && role != vr::TrackedControllerRole_RightHand) continue;
      vr::ETrackedPropertyError error = vr::TrackedProp_Success;
      const float level = system->GetFloatTrackedDeviceProperty(d, vr::Prop_DeviceBatteryPercentage_Float, &error);
      Visor::Controller c;
      c.left = role == vr::TrackedControllerRole_LeftHand;
      c.percent = error == vr::TrackedProp_Success ? std::clamp(int(std::lround(level * 100)), 0, 100) : -1;
      c.charging = system->GetBoolTrackedDeviceProperty(d, vr::Prop_DeviceIsCharging_Bool);
      out.push_back(c);
    }
    std::sort(out.begin(), out.end(), [](const Visor::Controller &a, const Visor::Controller &b) { return a.left > b.left; });
  };
  // `split*`: page rows (pixels) where the bar ends and the panel body begins, reported by
  // the page. `splitActive`: the two surfaces currently show separate bands of the page.
  BarPanelRelease barRelease;
  bool saveBarRelease=false;
  bool &stripNeedsPlace=barRelease.pending;
  bool stripDetached = false, stripShown = false, splitActive = false, sparsePage = false;
  int splitStrip = 0, splitBody = 0;
  // Where a detached bar is docked above the window: -1 free, 0 left, 1 middle, 2 right, or
  // 3 across the window's whole width.
  BarDockBinding barBinding;
  int &stripDock=barBinding.position;
  // A detached bar's own width in metres (its end is dragged); 0 keeps the panel's width.
  float stripWidth = 0.0f;
  QJsonObject &barMonitorTarget=barBinding.target;QElapsedTimer sinceBarMonitor;MonitorFollow barMonitorFollow;
  bool &barMonitorOn=barBinding.monitor,&barSteamOn=barBinding.steam;
  auto barMonitorFresh=[&](){return barMonitorOn && sinceBarMonitor.isValid() && sinceBarMonitor.elapsed()<750 && !barMonitorTarget.isEmpty();};
  bool monitorWasOn=false;
  // `stripPagePx`: the bar's width in page pixels when it is narrower than the page, else 0.
  // `stripFraction`: that width as a part of the page, for the page.
  int stripPagePx = 0;
  double stripFraction = 1.0;
  bool stripSaved = false;
  int lastStripDock = -1;
  bool pushPanelStateLater = false;
  // `pagePanelW`: the panel's width in page pixels when the page is wider than the panel (a bar
  // across the window), else 0. `panelFraction`: that width as a part of the page, for the page.
  int pagePanelW = 0;
  double panelFraction = 1.0;
  // After the page is resized or zoomed, the bar/panel split it reported is stale until it
  // reports again; frames wait briefly for that so the panel never shows a misplaced band.
  bool awaitLayout = false, layoutInFlight = false;
  QElapsedTimer sinceResize; sinceResize.start();
  VulkanUploader uploader;
  uploader.init(kPageW, kTexH);
  HeadsetRecorder recorder;  // Capture's recording (capture.hpp)
  int recordingReported = -1;
  // The Visor's buttons, cards, ring and frame: each its own pair of images (made on its first
  // picture), so a repaint never flashes.
  std::map<vr::VROverlayHandle_t, int> visorSlots;
  visor.texture = [&](vr::VROverlayHandle_t surface, const QImage &image) {
    auto found = visorSlots.find(surface);
    if (found == visorSlots.end()) {
      const int next = VulkanUploader::kVisorSlots + int(visorSlots.size());
      if (next >= uploader.slotCount()) return false;
      found = visorSlots.emplace(surface, next).first;
    }
    const QImage bgra = asTexture(image);
    return uploader.upload(overlay, surface, bgra.constBits(), bgra.width(), bgra.height(), found->second);
  };
  QByteArray previousStripHash;
  // A Command Bar docked across the window is drawn by a page of its own (bar.html), as wide as
  // the window and as tall as the bar, so the panel's page keeps the panel's width: pages are
  // drawn in software here, and each frame costs in proportion to the page's size. The panel
  // page keeps the bar's state and actions; the bar page shows a copy and passes taps back.
  // `barMode`: the bar page is up and showing the bar. `barH`: the bar's height it reported.
  std::unique_ptr<QWebEngineView> barView;
  BridgePage *barPage = nullptr;
  bool barLoaded = false, barMode = false, barNeedsAll = true;
  // The docked bar's page is not yet laid out for the width the window now gives it: the bar
  // takes that width at once, showing its last picture on a canvas until the page catches up.
  bool barFollowing = false;
  int barLaidW = 0;  // the width (pixels) the bar's page last reported drawing at
  int barH = 0;
  QElapsedTimer sinceBarDirty, sinceBarInput, sinceBarUpload;
  sinceBarDirty.start(); sinceBarInput.start(); sinceBarUpload.start();
  QWebEngineView *moveTarget = nullptr, *wheelTarget = nullptr;
  // The wrist's module panel: a second copy of the panel page (`?view=wrist`) showing one module,
  // made when a module is first opened from the arm and let go after 5 minutes unused. Its
  // requests to the service carry ids from kWristRpc up, so their replies come back to it.
  std::array<BracerPageState,2> bracerPages;
  VisorBarPage visorBar;
  std::function<void()> syncVisorBar, pollVisorBar;
  std::function<void(bool)> copyVisorBar;
  VisorPanelPage visorPanelPage;
  std::function<void()> syncVisorPanel, pollVisorPanel;
  std::function<void(bool)> copyVisorPanel;
  QString lastStateScript;
  constexpr int kWristRpc=600000000;
  std::function<void()> refreshWristRail,pollWristLaser;

  QWebEngineView view;
  view.resize(600, 720);
  view.setAttribute(Qt::WA_TranslucentBackground);
  auto *page = new BridgePage(&view);
  page->setBackgroundColor(Qt::transparent);
  // Its tap sounds also play for the wrist's native buttons, which are not taps on the page.
  page->settings()->setAttribute(QWebEngineSettings::PlaybackRequiresUserGesture, false);
  view.setPage(page);
  bool open = false, shown = false, leftDown = false, loaded = false;
  // The Panel is open on the Visor (held in view, not at its own place).
  QWebEngineView *pressedView=&view;
  bool stowed = false;  // docked, with its window closed: hidden (PanelPose::away)
  // One of the streaming PC's tabs (Desktop, Library, Settings) is selected (the service says so):
  // the panel and the Command Bar are put away like `stowed`, a free bar too, until the FrameWork
  // button lifts it.
  bool covered = false, coverLifted = false;
  auto coverHides = [&]() { return covered && !coverLifted && !panelPose.monitorRequested() && !barMonitorOn && !barSteamOn; };
  auto independentBar=[&](){return stripDetached;};
  auto barAvailable=[&](){return barBinding.available(barMonitorFresh(),!barSteamOn || panelPose.steamSpan()>0);};
  QPoint lastMouse(300, 360);
  vr::TrackedDeviceIndex_t lastPointer = vr::k_unTrackedDeviceIndexInvalid;
  QByteArray previousImageHash;
  // Frames are copied from the page only while something may be changing: for a moment after a
  // click or scroll (`sinceInput`) and after the page reports a change (`sinceDirty`, which
  // includes the laser moving onto another element); otherwise every 2 s.
  QElapsedTimer sinceInput, sinceUpload, sinceDirty;
  // The page is moving on purpose (a module sliding out of the rail): frames are copied at about
  // 60 fps until `motionMs` has passed since `sinceMotion`, then at the usual 20 fps.
  QTimer imageTimer;  // copies the page into the headset (see copyFrame)
  QElapsedTimer sinceMotion;
  qint64 motionMs = 0;
  auto moving = [&]() { return motionMs > 0 && sinceMotion.isValid() && sinceMotion.elapsed() < motionMs; };
  sinceInput.start(); sinceUpload.start(); sinceDirty.start();
  // Copies a frame at once (the page just reported a change); set once the frame timer exists.
  std::function<void()> grabNow;
  bool panelCaptureQueued=false;
  // Matches the page to the panel's physical shape: its pixel size and magnification.
  // While the corner is dragged, re-layout at most every 150 ms; the last size always lands.
  bool pixelsPending = false;
  QElapsedTimer sinceRelayout; sinceRelayout.start();
  struct LaidOut { int w, h; float wm, hm; };
  std::vector<LaidOut> laidOut;
  // While a surface is resized it shows part of a larger texture: its size (pixels) and the
  // page's pixels per metre in it. w == 0: the surface shows its exact texture as usual.
  struct SizingTexture { int w = 0, h = 0; float d = 0; };
  SizingTexture panelTex, barTex;
  // A detached bar's own width in page pixels (the panel being `panelPx` wide), or 0 when it
  // simply takes the page's width.
  // The widest the detached bar may be: docked above the window, the window's width (Steam's
  // own surface), else the general limit.
  auto barMaxWidth = [&]() {
    const float span = barMonitorFresh()?float(barMonitorTarget.value("width_m").toDouble()):barSteamOn?panelPose.steamSpan():panelPose.windowSpan();
    return stripDock >= 0 && span > 0 ? std::clamp(span, kMinWidth, kBarFull) : kMaxWidth;
  };
  // A docked bar dragged out to the window's whole width keeps the window's width as it changes.
  auto chooseBarWidth = [&](float dragged) {
    const float most = barMaxWidth();
    // (Within a few centimetres of the window's end counts: the end is hard to hit exactly.)
    stripWidth = stripDock >= 0 && dragged >= most - std::max(0.03f, most * 0.03f) ? kBarFull
                                                                                 : std::clamp(dragged, kMinWidth, most);
  };
  // The docked bar's width now: its own, or the window's.
  auto dockedBarWidth = [&]() {
    if (stripDock == 3) return barMonitorFresh()?float(barMonitorTarget.value("width_m").toDouble()):barSteamOn?panelPose.steamSpan():panelPose.windowSpan();
    return stripWidth > 0 ? std::min(stripWidth, barMaxWidth()) : panelPose.widthMeters();
  };
  // ... in pixels of its own page, the panel's page being `panelPx` wide.
  auto barPixels = [&](int panelPx) {
    const float barM = dockedBarWidth();
    if (!(barM > 0 && panelPose.widthMeters() > 0)) return panelPx;
    return std::clamp(int(std::lround(panelPx * barM / panelPose.widthMeters())), stripDock == 3 ? panelPx : 120, kBarPageW);
  };
  auto barColumns = [&](int panelPx) {
    if (barMode || !stripDetached || stripDock == 3 || stripWidth <= 0 || panelPose.targetWidthMeters() <= 0) return 0;
    const float width = std::min(stripWidth, barMaxWidth());
    return std::max(120, int(std::lround(panelPx * width / panelPose.targetWidthMeters())));
  };
  // The bar's part of a page `pageW` wide, for the next upload and for the page's layout.
  auto updateBarColumns = [&](int panelPx, int pageW) {
    const int cols = barColumns(panelPx);
    stripPagePx = cols > 0 && cols < pageW - 4 ? cols : 0;
    const double barFraction = stripPagePx > 0 ? double(stripPagePx) / pageW : 1.0;
    if (std::abs(barFraction - stripFraction) > 0.0005) { stripFraction = barFraction; pushPanelStateLater = true; }
  };
  auto applyPixelsNow = [&]() {
    SlowLog slow("page layout");
    pixelsPending = false; sinceRelayout.restart();
    Pixels px = panelPose.pixels();
    // Docked with the Command Bar on its own surface, the panel keeps the window's full height:
    // the page grows by the rows the bar takes, and the panel shows the page from below them.
    if (!barMode && stripDetached && splitBody > 0 && panelPose.attached()) px.h = std::min(kTexH, px.h + splitBody);
    // A bar docked across the window is as wide as the window: the page widens to it and the
    // panel shows only its own width, from the left of the page.
    // A detached bar with a width of its own does the same when wider than the panel, and
    // when narrower shows only its own width of the page, from the left.
    // (While a surface is resized it shows its last picture on a canvas; see relayoutDue.)
    int pageW = px.w;
    const float span = panelPose.windowSpan();
    if (barMode) {
      // A docked bar has a page of its own, as wide as the bar (up to the whole window); this
      // page is the panel alone.
      int barW = barPixels(px.w);
      // The window's measured width wavers by a few pixels; don't re-lay the bar out for that.
      if (std::abs(barW - barView->width()) <= 8 && barView->width() > 0) barW = barView->width();
      const int barRows = std::clamp(barH > 0 ? barH : 200, 32, kTexH);
      if (barView->width() != barW || barView->height() != barRows) {
        barView->resize(barW, barRows);
        previousStripHash.clear(); sinceBarInput.restart();
      }
      if (std::abs(barView->zoomFactor() - px.zoom) > 0.001) { barView->setZoomFactor(px.zoom); previousStripHash.clear(); }
    } else if (stripDetached && stripDock == 3 && span > 0 && panelPose.widthMeters() > 0) {
      pageW = std::clamp(int(std::lround(px.w * span / panelPose.widthMeters())), px.w, kPageW);
      // The window's measured width wavers by a few pixels; don't re-lay the page out for that.
      if (view.width() > px.w && std::abs(pageW - view.width()) <= 8) pageW = view.width();
    } else {
      pageW = std::clamp(std::max(px.w, barColumns(px.w)), px.w, kPageW);
    }
    pagePanelW = pageW > px.w ? px.w : 0;
    const double fraction = pageW > px.w ? double(px.w) / pageW : 1.0;
    if (std::abs(fraction - panelFraction) > 0.0005) { panelFraction = fraction; pushPanelStateLater = true; }
    updateBarColumns(px.w, pageW);
    // What each laid-out size is in metres, for the surface to take when its frame is shown.
    laidOut.push_back({px.w, px.h, panelPose.targetWidthMeters(), panelPose.targetHeightMeters()});
    if (laidOut.size() > 16) laidOut.erase(laidOut.begin());
    bool relayout = false;
    if (pageW != view.width() || px.h != view.height()) {
      view.resize(pageW, px.h);
      previousImageHash.clear();
      sinceInput.restart();  // refresh quickly while the shape changes
      relayout = true;
    }
    if (std::abs(view.zoomFactor() - px.zoom) > 0.001) { view.setZoomFactor(px.zoom); previousImageHash.clear(); relayout = true; }
    // While a resize grip is held, each layout is waited for (the page reports it once drawn)
    // and shown before the next is asked for.
    const bool held = panelPose.resizing() || stripPose.resizing();
    if (relayout && held) layoutInFlight = true;
    if (relayout && (stripDetached || held)) {
      awaitLayout = true; sinceResize.restart();
      page->runJavaScript("window.FrameWorkUI&&FrameWorkUI.relayout&&FrameWorkUI.relayout()");
    }
  };
  // While a resize grip is held the page is laid out for the size of the moment continuously, but
  // one layout at a time: the next is asked for once the last is on screen (`layoutInFlight`).
  // Asking every 60 ms regardless queued layouts faster than the software renderer draws them
  // (it and this thread used most of a core each), so the edge lagged the hand and the picture
  // jumped between sizes. Between layouts the surface follows the hand on a canvas (fillCanvas).
  auto resizeHeld = [&]() { return panelPose.resizing() || stripPose.resizing(); };
  auto relayoutDue = [&]() {
    if (panelPose.windowResizing()) return false;
    if (resizeHeld()) return !layoutInFlight || sinceRelayout.elapsed() > 600;
    return !panelPose.grabbing() || sinceRelayout.elapsed() > 60;
  };
  auto applyPixels = [&]() {
    pixelsPending = true;
    if (!resizeHeld() && relayoutDue()) applyPixelsNow();
  };
  // Page pixels per metre in a frame `panelW` x `ph` (from the size it was laid out for).
  auto drawnDensity = [&](int panelW, int ph) -> float {
    for (auto it = laidOut.rbegin(); it != laidOut.rend(); ++it)
      if (it->w == panelW && it->h == ph && it->wm > 0) return panelW / it->wm;
    return panelPose.widthMeters() > 0 ? panelW / panelPose.widthMeters() : kDensity;
  };
  // While a surface is resized: the part of its texture that matches its size right now, set
  // every frame so the edge follows the controller while the page catches up.
  auto applySizingBounds = [&]() {
    if (panelTex.w > 0) {
      const bool split = !barMode && splitActive;
      const float top = split ? float(splitBody) / panelTex.h : 0.0f;
      // Docked, the page has the bar's rows above the panel's full height (see applyPixelsNow).
      const float rows = panelPose.heightMeters() * panelTex.d / panelTex.h;
      const vr::VRTextureBounds_t b{0.0f, top, std::min(1.0f, panelPose.widthMeters() * panelTex.d / panelTex.w),
                                    std::min(1.0f, split && panelPose.attached() ? top + rows : rows)};
      overlay->SetOverlayTextureBounds(handle, &b);
    }
    if (barTex.w > 0 && splitActive) {
      const vr::VRTextureBounds_t b{0.0f, 0.0f, std::min(1.0f, stripPose.widthMeters() * barTex.d / barTex.w), 1.0f};
      overlay->SetOverlayTextureBounds(stripHandle, &b);
    }
  };
  // Matches both surfaces to the texture now on screen: which band of the page each shows,
  // its mouse space, and where the panel body sits once the bar has its own surface.
  // Where the bar's surface goes and how big it is, from its size in page pixels at the panel's
  // page density (`density`).
  auto placeBar = [&](float barWidth, float barHeight) {
    if (stripNeedsPlace) {
      barRelease.apply(stripPose,barWidth,barHeight);stripSaved=true;saveBarRelease=true;
      const V3 centre=stripPose.centre();
      sendLine(QJsonObject{{"type", "log"}, {"text", QString("Command Bar detached at %1 %2 %3, %4 x %5 m")
          .arg(centre.x, 0, 'f', 2).arg(centre.y, 0, 'f', 2).arg(centre.z, 0, 'f', 2)
          .arg(barWidth, 0, 'f', 2).arg(barHeight, 0, 'f', 3)}});
    } else if (!stripPose.sizing()) {
      // (While its end is dragged the bar follows the controller instead.)
      stripPose.setDimensions(barWidth, barHeight);
    }
  };
  auto applySplit = [&](int pw, int ph) {
    if (barMode) {
      // The panel shows its whole page; the bar's surface its own page (copyBar).
      const bool panelSizing = panelTex.w > 0;
      const vr::VRTextureBounds_t mainBounds{0.0f, 0.0f, 1.0f, 1.0f};
      if (!panelSizing) overlay->SetOverlayTextureBounds(handle, &mainBounds);
      panelPose.setCrop(0.0f);
      panelPose.setRowOffset(0);
      const MouseMap mainMap = panelSizing ? MouseMap{panelTex.w, panelTex.h, 0} : MouseMap{pw, ph, 0};
      if (mainMap.w != gMainMap.w || mainMap.h != gMainMap.h) {
        const vr::HmdVector2_t scale = {{float(mainMap.w), float(mainMap.h)}};
        overlay->SetOverlayMouseScale(handle, &scale);
      }
      gMainMap = mainMap;
      applySizingBounds();
      applyPixels();
      return;
    }
    const bool split = stripDetached && stripHandle != vr::k_ulOverlayHandleInvalid &&
        splitStrip > 8 && splitBody >= splitStrip && splitBody < ph - 32;
    const float top = split ? float(splitBody) / ph : 0.0f;
    const bool panelSizing = panelTex.w > 0;
    const vr::VRTextureBounds_t mainBounds{0.0f, top, 1.0f, 1.0f};
    if (!panelSizing) overlay->SetOverlayTextureBounds(handle, &mainBounds);
    // `fill`: the page already has the extra rows (see applyPixelsNow), so what shows below the
    // bar is the panel's whole height. Otherwise the panel is simply shorter by the bar's rows.
    const bool fill = split && panelPose.attached() && ph > panelPose.pixels().h;
    const int rows = fill ? ph - splitBody : ph;  // page rows across the panel's height in metres
    const int panelW = pagePanelW > 0 && pagePanelW < pw ? pagePanelW : pw;
    const float density = drawnDensity(panelW, ph);  // page pixels per metre in this frame
    panelPose.setCrop(!split || fill ? 0.0f : panelSizing ? splitBody / density : panelPose.heightMeters() * top);
    panelPose.setRowOffset(fill ? splitBody : 0);
    // SteamVR reports laser positions across the whole texture even when only the part below
    // the bar is shown, so the mouse space is always the panel's whole texture: the full page,
    // or its left part when the page is wider for a bar across the window.
    const MouseMap mainMap = panelSizing ? MouseMap{panelTex.w, panelTex.h, 0} : MouseMap{panelW, ph, 0};
    if (mainMap.w != gMainMap.w || mainMap.h != gMainMap.h) {
      const vr::HmdVector2_t scale = {{float(mainMap.w), float(mainMap.h)}};
      overlay->SetOverlayMouseScale(handle, &scale);
    }
    gMainMap = mainMap;
    if (split) {
      // The bar's own columns of the page: all of it, or its own narrower width.
      const int barCols = stripPagePx > 0 && stripPagePx < pw ? stripPagePx : pw;
      // The bar's size comes from the page's pixels, never from the panel's size of the moment,
      // so resizing either surface leaves the other alone.
      (void)rows;
      placeBar(barCols / density, splitStrip / density);
      const int mapCols = barTex.w > 0 ? barTex.w : barCols;
      if (gStripMap.w != mapCols || gStripMap.h != splitStrip) {
        const vr::HmdVector2_t scale = {{float(mapCols), float(splitStrip)}};
        overlay->SetOverlayMouseScale(stripHandle, &scale);
      }
      gStripMap = {mapCols, splitStrip, 0};
    }
    splitActive = split;
    applySizingBounds();
    applyPixels();  // the page height depends on whether the bar has left the panel
  };
  { const vr::VRTextureBounds_t full{0.0f, 0.0f, 1.0f, 1.0f}; overlay->SetOverlayTextureBounds(handle, &full); }
  auto pushPanelState = [&]() {
    const QString script = "window.frameworkPanel&&frameworkPanel.setState&&frameworkPanel.setState(" +
        jsValue(QJsonObject{{"attached", panelPose.attached()}, {"stripDetached", stripDetached},
                            {"stripDock", stripDock}, {"panelFraction", panelFraction},
                            {"stripFraction", stripFraction}, {"stripSized", stripWidth > 0},
                            {"barView", barMode}, {"wrist", wrist.settings.json()}, {"wristSecondary",secondaryWrist.settings.json()},
                            {"zoom", double(panelPose.zoomLevel())}}) + ")";
    page->runJavaScript(script);
    // The wrist's page shows the same Settings (its panel and bar facts only matter there).
    for(auto &p:bracerPages)if(p.loaded)p.page->runJavaScript(script);
    // The Visor's Panel is its own: never attached, its bar on it.
    if (visorPanelPage.loaded)
      visorPanelPage.page->runJavaScript("window.frameworkPanel&&frameworkPanel.setState&&frameworkPanel.setState(" +
          jsValue(QJsonObject{{"wrist", wrist.settings.json()}, {"wristSecondary", secondaryWrist.settings.json()},
                              {"zoom", double(panelPose.zoomLevel())}}) + ")");
  };
  panelPose.resized = applyPixels;
  // Dragging the detached bar's end: the page is laid out again for its new width.
  stripPose.resized = [&]() {
    if (!stripPose.resizing()) return;
    const bool first = stripWidth <= 0;
    chooseBarWidth(stripPose.targetWidthMeters());
    if (first) pushPanelStateLater = true;  // Settings: the bar now has a width of its own
    // The bar follows the hand on its canvas; the page is laid out for the new width once the
    // hand pauses.
    applyPixels();
    sinceInput.restart();
  };
  panelPose.changed = pushPanelState;
  auto savePlacement = [&]() {
    panelPose.remember();
    if (splitActive) stripPose.remember();
    QJsonObject saved = panelPose.savedPlacement().json();
    saved.insert("strip", QJsonObject{{"detached", stripDetached}, {"right", stripPose.placement.right},
                                      {"up", stripPose.placement.up}, {"ahead", stripPose.placement.ahead},
                                      {"dock", stripDock}, {"width", stripWidth},
                                      {"lastDock", stripDetached ? stripDock : lastStripDock},
                                      {"placed", stripSaved || splitActive}});
    saved.insert("wrist", wrist.settings.json());saved.insert("wristSecondary",secondaryWrist.settings.json());
    saved.insert("keyboard", keyboardDock.places.json());
    sendLine(QJsonObject{{"type", "placement"}, {"placement", saved}});
  };
  auto loadStrip = [&](const QJsonObject &saved) {
    const QJsonObject bar = saved.value("strip").toObject();
    if (!Placement::finiteIn(bar.value("right"), -2, 2) || !Placement::finiteIn(bar.value("up"), -2, 2) ||
        !Placement::finiteIn(bar.value("ahead"), 0.3, 3)) return;
    stripPose.placement.right = float(bar.value("right").toDouble());
    stripPose.placement.up = float(bar.value("up").toDouble());
    stripPose.placement.ahead = float(bar.value("ahead").toDouble());
    stripDetached = bar.value("detached").toBool(false) && stripHandle != vr::k_ulOverlayHandleInvalid;
    stripDock = std::clamp(bar.value("dock").toInt(-1), -1, 3);
    stripWidth = Placement::finiteIn(bar.value("width"), kMinWidth, kBarFull) ? float(bar.value("width").toDouble()) : 0.0f;
    // Earlier versions stopped a docked bar at 1.40 m: one saved at that limit was as wide as allowed.
    if (stripDock >= 0 && stripWidth >= kMaxWidth - 0.01f && stripWidth < kBarFull) stripWidth = kBarFull;
    lastStripDock = std::clamp(bar.value("lastDock").toInt(stripDock), -1, 3);
    stripSaved = bar.value("placed").toBool(false) || stripDetached;  // it has had a place of its own
    stripNeedsPlace = false;
  };
  auto hideStrip = [&]() {
    if (stripShown) { overlay->HideOverlay(stripHandle); stripShown = false; previousStripHash.clear(); }
  };
  QString pendingPanelDock,pendingBarDock;QElapsedTimer sincePanelDrop,sinceBarDrop;
  auto monitorSnap=[&](const QJsonObject &arg){
    const QString key=arg.value("screen").toString()+"|"+arg.value(arg.value("component").toString()=="panel"?"side":"bar").toString();
    if(arg.value("component").toString()=="panel"){pendingPanelDock=key;sincePanelDrop.restart();}
    else{pendingBarDock=key;sinceBarDrop.restart();}
    sendLine(QJsonObject{{"type","monitor_snap"},{"arg",arg}});};
  panelPose.monitorSnapped=[&](const QString &id,const QString &position){
    monitorSnap(QJsonObject{{"component","panel"},{"screen",id.isEmpty()?QJsonValue(QJsonValue::Null):QJsonValue(id)},
                           {"side",position}});
  };
  auto endGrabs = [&]() {
    const bool stripMoved = stripPose.moving(), stripResized = stripPose.resizing();
    const bool a = panelPose.endGrab(), b = stripPose.endGrab();
    if (stripResized) {
      chooseBarWidth(stripPose.targetWidthMeters());
      applyPixelsNow();
    }
    if (b && stripMoved) {
      const auto drop=panelPose.findDrop(stripPose,true,true);
      if(drop.valid)sendLine(QJsonObject{{"type","log"},{"text",QString("Docked %1").arg(drop.caption(true))}});
      barMonitorOn=drop.valid && !drop.steam;barSteamOn=drop.valid && drop.steam;
      barMonitorTarget=barMonitorOn?drop.monitor:QJsonObject{};sinceBarMonitor.restart();
      stripDock=drop.valid?drop.top:-1;
      stripNeedsPlace=false;
      if(drop.valid)stripPose.hold(drop.pose,drop.width,drop.height,drop.curvature);
      else stripPose.flatten();
      const QString place=stripDock==0?"left":stripDock==1?"center":stripDock==2?"right":"free";
      monitorSnap(QJsonObject{{"component","bar"},{"screen",barMonitorOn?drop.monitor.value("id"):QJsonValue(QJsonValue::Null)},
                             {"bar",barSteamOn?"steam-"+place:place}});
      if(stripDock<0 && stripWidth>=kBarFull)stripWidth=std::clamp(stripPose.widthMeters(),kMinWidth,kMaxWidth);
      pushPanelStateLater = true;
    }
    return a || b;
  };
  vr::VROverlayHandle_t previewHandle=vr::k_ulOverlayHandleInvalid;
  QString previewImageKey;bool previewShown=false;QImage previewImage;
  auto previewDrop=[&](const PanelPose::DockDrop &drop,bool bar) {
    if(!drop.valid) {if(previewShown){overlay->HideOverlay(previewHandle);previewShown=false;}return;}
    if(previewHandle==vr::k_ulOverlayHandleInvalid) {
      if(overlay->CreateOverlay(testMode()?"com.framework.dock-preview.test":"com.framework.dock-preview","Dock here",&previewHandle)!=vr::VROverlayError_None)return;
      overlay->SetOverlayInputMethod(previewHandle,vr::VROverlayInputMethod_None);
      overlay->SetOverlayFlag(previewHandle,vr::VROverlayFlags_VisibleInDashboard,true);
      overlay->SetOverlaySortOrder(previewHandle,7);
      overlay->SetOverlayFlag(previewHandle,vr::VROverlayFlags_IsPremultiplied,true);
    }
    const QString text=drop.caption(bar);
    const int h=std::clamp(int(640*drop.height/std::max(0.05f,drop.width)),48,1024);
    const QString key=text+QString::number(h);
    if(key!=previewImageKey) {
      previewImage=QImage(640,1024,QImage::Format_ARGB32_Premultiplied);previewImage.fill(Qt::transparent);
      QPainter painter(&previewImage);painter.setRenderHint(QPainter::Antialiasing);
      painter.setBrush(QColor(116,72,190,55));painter.setPen(QPen(QColor(186,145,255,240),5));
      painter.drawRoundedRect(QRectF(4,4,632,h-8),12,12);
      QFont font=painter.font();font.setPixelSize(std::min(24,h-16));font.setBold(true);painter.setFont(font);
      painter.setPen(Qt::white);painter.drawText(QRect(10,6,620,std::min(h-12,44)),Qt::AlignCenter,text);painter.end();
      if(!uploader.upload(overlay,previewHandle,previewImage.constBits(),640,1024,3)) {
        auto rgba=previewImage.convertToFormat(QImage::Format_RGBA8888_Premultiplied);
        if(overlay->SetOverlayRaw(previewHandle,rgba.bits(),640,1024,4)!=vr::VROverlayError_None)return;
      }
      previewImageKey=key;
    }
    auto pose=drop.pose;for(int r=0;r<3;++r)pose.m[r][3]+=pose.m[r][2]*0.012f;
    const vr::VRTextureBounds_t bounds{0,0,1,float(h)/1024};
    overlay->SetOverlayTextureBounds(previewHandle,&bounds);
    overlay->SetOverlayTexelAspect(previewHandle,drop.width*h/(640*drop.height));
    overlay->SetOverlayWidthInMeters(previewHandle,drop.width);
    overlay->SetOverlayCurvature(previewHandle,drop.curvature);
    overlay->SetOverlayTransformAbsolute(previewHandle,vr::TrackingUniverseStanding,&pose);
    if(!previewShown){overlay->ShowOverlay(previewHandle);previewShown=true;}
  };
  bool keyboardShown = false,desktopKeyboard=false;
  // Any SteamVR keyboard up (FrameWork's or another app's): SteamVR hides the hands' places then.
  bool systemKeyboardUp = false;
  bool keyboardSystemOn = false;  // Keyboard system on (Use FrameWork Keyboard), from the service state
  bool keyboardKept = false;
  int64_t pressAtKeyboardOpen = -1;
  QElapsedTimer sinceKeyboardDown;
  QString keyboardField;
  // The surface the keyboard types into: the panel (`handle`, `page`), a Bracer panel or the
  // Visor's Panel.
  vr::VROverlayHandle_t keyboardOwner = handle;
  QWebEnginePage *keyboardPage = page;
  // Its surface is still up: the panel open, or the Bracer panel showing a module.
  auto keyboardOwnerUp = [&]() {
    if(desktopKeyboard)return true;
    if(keyboardOwner==handle)return open;
    if(keyboardOwner==visor.panelHandle())return visor.panelVisible();
    return keyboardOwner==wrist.panelHandle()?wrist.panelWanted():keyboardOwner==secondaryWrist.panelHandle() && secondaryWrist.panelWanted();
  };
  uint64_t keyboardGeneration = 0;
  int keyboardTraceCount = 0;
  QString lastKeyboardText;
  // Text SteamVR's keyboard still reports after Backspace emptied it (see keyboardText), and this
  // showing's key events: how many, how many Backspaces, whether the empty fix was needed.
  QString keyboardStale;
  int keyboardKeys = 0, keyboardBackspaces = 0;
  bool keyboardEmptied = false;
  QElapsedTimer keyboardOpened;
  auto jsString = [](const QString &text) {
    const QByteArray json = QJsonDocument(QJsonArray{text}).toJson(QJsonDocument::Compact);
    return QString::fromUtf8(json.mid(1, json.size() - 2));
  };
  // One line per showing of the keyboard for a field: what its key events carried.
  auto keyboardSummary = [&]() {
    if (keyboardKeys) sendLine(QJsonObject{{"type", "log"}, {"text", QString(
        "Field keyboard: %1 key events, %2 Backspace%3").arg(keyboardKeys).arg(keyboardBackspaces)
        .arg(keyboardEmptied ? "; SteamVR kept the last letter after Backspace, field emptied" : "")}});
    keyboardKeys = keyboardBackspaces = 0; keyboardEmptied = false;
  };
  auto keyboardText = [&](bool finished, const QString &typed = QString()) {
    char buffer[512] = {};
    overlay->GetKeyboardText(buffer, sizeof(buffer));
    QString value = QString::fromUtf8(buffer);
    // Backspace on the last letter can leave SteamVR's text at that letter (it never reports an
    // empty text), so the field kept it. Backspaces that changed nothing, with no more letters
    // left than Backspaces, empty the field; that text then reads as empty until a key types.
    const bool backspaces = !typed.isEmpty() && typed.count(QChar('\b')) == typed.size();
    if (!typed.isEmpty()) { ++keyboardKeys; if (backspaces) ++keyboardBackspaces; else keyboardStale.clear(); }
    if (backspaces && !value.isEmpty() && value == lastKeyboardText && value.size() <= typed.size()) {
      keyboardStale = value; keyboardEmptied = true;
    }
    if (!keyboardStale.isEmpty()) { if (value == keyboardStale) value.clear(); else keyboardStale.clear(); }
    // Buffered keyboards can change without a per-key overlay event. Also avoid applying a
    // transient empty buffer immediately after opening an existing, nonempty field.
    const bool initialEmpty = value.isEmpty() && !lastKeyboardText.isEmpty() &&
        keyboardOpened.isValid() && keyboardOpened.elapsed() < 250;
    if ((finished || !initialEmpty) && value != lastKeyboardText) {
      lastKeyboardText = value;
      keyboardPage->runJavaScript("window.fwKeyboard&&fwKeyboard.text(" + jsString(value) + ")",
                          [](const QVariant &result) {
        if (!result.toBool()) std::fprintf(stderr, "SteamVR keyboard field is no longer available\n");
      });
    }
    if (finished) {
      keyboardSummary();
      keyboardShown = false;
      keyboardField.clear();
      keyboardPage->runJavaScript("window.fwKeyboard&&fwKeyboard.done()");
    }
  };
  auto keyboardEvent = [&](const vr::VREvent_t &event, bool global) {
    switch (event.eventType) {
      case vr::VREvent_KeyboardCharInput:
      case vr::VREvent_KeyboardDone:
      case vr::VREvent_KeyboardClosed:
      case vr::VREvent_KeyboardClosed_Global: break;
      default: return;
    }
    if (keyboardTraceCount < 24) {
      ++keyboardTraceCount;
      std::fprintf(stderr, "FrameWork keyboard event type=%u queue=%s owner=%llu self=%llu token=%llu current=%llu shown=%d\n",
                   event.eventType, global ? "global" : "overlay",
                   static_cast<unsigned long long>(event.data.keyboard.overlayHandle),
                   static_cast<unsigned long long>(keyboardOwner),
                   static_cast<unsigned long long>(event.data.keyboard.uUserValue),
                   static_cast<unsigned long long>(keyboardGeneration), keyboardShown);
    }
    if (!keyboardOwnerUp() || !keyboardShown || (global && event.data.keyboard.overlayHandle != keyboardOwner) ||
        (event.data.keyboard.uUserValue && event.data.keyboard.uUserValue != keyboardGeneration)) return;
    if (event.eventType == vr::VREvent_KeyboardDone) keyboardKept = false;
    if(desktopKeyboard && global && (event.eventType==vr::VREvent_KeyboardDone ||
        event.eventType==vr::VREvent_KeyboardClosed || event.eventType==vr::VREvent_KeyboardClosed_Global)){
      // The global queue is drained before the owner's overlay queue. Let its
      // final characters arrive before a global close clears keyboard state.
      const auto generation=keyboardGeneration;
      QTimer::singleShot(0,[&,generation](){if(generation==keyboardGeneration && desktopKeyboard){keyboardShown=false;desktopKeyboard=false;keyboardField.clear();}});
      return;
    }
    switch (event.eventType) {
      case vr::VREvent_KeyboardCharInput:
        if(desktopKeyboard){
          // Minimal keyboard events are delivered to both queues on some runtimes.
          // Consume only the owner's overlay queue to avoid typing twice.
          if(!global){const QString text=QString::fromUtf8(event.data.keyboard.cNewInput,int(strnlen(event.data.keyboard.cNewInput,sizeof(event.data.keyboard.cNewInput))));
            if(!text.isEmpty())sendLine(QJsonObject{{"type","desktop_key"},{"text",text}});}
        }else keyboardText(false,QString::fromUtf8(event.data.keyboard.cNewInput,
            int(strnlen(event.data.keyboard.cNewInput,sizeof(event.data.keyboard.cNewInput)))));
        break;
      case vr::VREvent_KeyboardDone: if(desktopKeyboard){keyboardShown=false;desktopKeyboard=false;}else keyboardText(true); break;
      case vr::VREvent_KeyboardClosed:
      case vr::VREvent_KeyboardClosed_Global:
        keyboardSummary();
        keyboardShown = false;
        keyboardField.clear();
        keyboardPage->runJavaScript("window.fwKeyboard&&fwKeyboard.done()");
        break;
      default: break;
    }
  };
  // The SteamOS/SteamVR system keyboard for a field on `owner`'s page; text comes back as events.
  auto openKeyboard = [&](vr::VROverlayHandle_t owner, QWebEnginePage *target, const QJsonObject &object) {
    const QString field = object.value("id").toString();
    if (field.isEmpty() || field.size() > 240 || !target) return;
    const QByteArray text = object.value("text").toString().left(100).toUtf8();
    const QByteArray description = object.value("description").toString().left(60).toUtf8();
    const int max = std::clamp(object.value("max").toInt(100), 1, 100);
    if (testMode()) {
      sendLine(QJsonObject{{"type", "keyboard"}, {"text", QString::fromUtf8(text)},
                           {"description", QString::fromUtf8(description)},
                           {"owner", owner == handle ? "panel" : "wrist"}});
      return;
    }
    keyboardKept = false;
    desktopKeyboard = false;
    if (keyboardShown && owner == keyboardOwner && field == keyboardField) {
      std::fprintf(stderr, "FrameWork keyboard reused for current field\n");
      return;
    }
    if (keyboardShown) {
      overlay->HideKeyboard(); keyboardShown = false;
      if (keyboardOwner != owner) keyboardPage->runJavaScript("window.fwKeyboard&&fwKeyboard.done()");
    }
    ++keyboardGeneration;
    const vr::EVROverlayError error = overlay->ShowKeyboardForOverlay(
        owner, vr::k_EGamepadTextInputModeNormal, vr::k_EGamepadTextInputLineModeSingleLine,
        0,
        description.constData(), uint32_t(max), text.constData(), keyboardGeneration);
    keyboardShown = error == vr::VROverlayError_None;
    keyboardTraceCount = 0;
    std::fprintf(stderr, "FrameWork keyboard opened for the %s result=%d token=%llu\n",
                 owner == handle ? "panel" : "Bracer panel", int(error),
                 static_cast<unsigned long long>(keyboardGeneration));
    if (keyboardShown) {
      keyboardOwner = owner; keyboardPage = target;
      keyboardField = field;
      lastKeyboardText = QString::fromUtf8(text);
      keyboardStale.clear(); keyboardKeys = keyboardBackspaces = 0; keyboardEmptied = false;
      keyboardOpened.restart();
      target->runJavaScript("window.fwKeyboard&&fwKeyboard.sync(" + jsString(lastKeyboardText) + ")");
    }
    if (!keyboardShown) std::fprintf(stderr, "ShowKeyboardForOverlay failed: %d\n", int(error));
  };
  // The arm's shortcut shows SteamVR's keyboard immediately, independently of
  // a module page or PC capture. Desktop input still uses the authorized bridge.
  // Opens the keyboard that types on the PC. Steam draws every headset keyboard from one page: one
  // already up (Steam's own, for one of its fields or a game's) refuses it (KeyboardAlreadyInUse),
  // and a keyboard reopened the moment the other closes still types into the field that one was for
  // (seen 2026-12-11: opened 100 ms later, every key went to the VR field). So another keyboard is
  // closed first, and this one opens once SteamVR says it is gone and a moment more has passed, as
  // when the wearer closes it and opens this one by hand. A newer request or a close ends the wait.
  constexpr int kKeyboardStepMs = 100, kKeyboardSettleMs = 400, kKeyboardWaitMs = 3000;
  QElapsedTimer keyboardWait;
  qint64 otherKeyboardGoneAt = -1;
  std::function<void(uint64_t, bool)> openDesktopKeyboard = [&](uint64_t generation, bool replacing) {
    if (generation != keyboardGeneration) return;
    const auto closeOther = [&]() {
      overlay->HideKeyboard();
      keyboardWait.restart();
      otherKeyboardGoneAt = -1;
    };
    if (!replacing && systemKeyboardUp) {
      closeOther();
      replacing = true;
    }
    if (replacing) {
      const qint64 now = keyboardWait.elapsed();
      if (systemKeyboardUp) otherKeyboardGoneAt = -1;
      else if (otherKeyboardGoneAt < 0) otherKeyboardGoneAt = now;
      if (otherKeyboardGoneAt < 0 || now - otherKeyboardGoneAt < kKeyboardSettleMs) {
        if (now < kKeyboardWaitMs) {
          QTimer::singleShot(kKeyboardStepMs, [&, generation]() { openDesktopKeyboard(generation, true); });
        } else {
          sendLine(QJsonObject{{"type","log"},{"text","Desktop keyboard: another keyboard stayed open; close it and try again"}});
        }
        return;
      }
    }
    const auto result=overlay->ShowKeyboardForOverlay(keyboardOwner,vr::k_EGamepadTextInputModeNormal,
        vr::k_EGamepadTextInputLineModeSingleLine,vr::KeyboardFlag_Minimal,"SteamVR keyboard",256,"",keyboardGeneration);
    desktopKeyboard=keyboardShown=result==vr::VROverlayError_None;
    if(keyboardShown){
      if(replacing)
        sendLine(QJsonObject{{"type","log"},{"text",QString("Desktop keyboard opened in place of another keyboard (%1 ms)").arg(keyboardWait.elapsed())}});
      return;
    }
    if(result==vr::VROverlayError_KeyboardAlreadyInUse && !replacing){
      // Up without SteamVR having said so: closed the same way.
      closeOther();
      QTimer::singleShot(kKeyboardStepMs, [&, generation]() { openDesktopKeyboard(generation, true); });
      return;
    }
    sendLine(QJsonObject{{"type","log"},{"text",QString("SteamVR keyboard failed: %1").arg(int(result))}});
  };
  auto showDesktopKeyboard=[&](bool on){
    keyboardKept = false;
    pressAtKeyboardOpen = laserGate.lastPress();
    if(keyboardShown)overlay->HideKeyboard();
    if(keyboardPage)keyboardPage->runJavaScript("window.fwKeyboard&&fwKeyboard.done()");
    keyboardShown=false;desktopKeyboard=false;keyboardField.clear();
    keyboardOwner=handle;keyboardPage=page;
    if(!on)return;
    ++keyboardGeneration;
    openDesktopKeyboard(keyboardGeneration, false);
  };
  // The resize grip let go: its size saved (Controls → Keyboard → Size).
  keyboardDock.resizeDone=[&](int percent){
    sendLine(QJsonObject{{"type","rpc"},{"request",QJsonObject{{"id",kKeyboardSizeRpc},{"action","set_keyboard_theme"},
      {"arg",QJsonObject{{"changes",QJsonObject{{"size",percent}}}}}}}});
  };
  // The keyboard goes when its surface does.
  auto closeKeyboardIfGone = [&]() {
    if (keyboardShown && !keyboardOwnerUp()) {
      overlay->HideKeyboard(); keyboardShown = false; keyboardField.clear();
      if (keyboardPage) keyboardPage->runJavaScript("window.fwKeyboard&&fwKeyboard.done()");
    }
  };
  auto setOpen = [&](bool next) {
    if (next && !open) {
      coverLifted = covered;  // opened on purpose over the PC's tabs: shown
      panelPose.placeFromSaved();
      // A detached Bar already has a world pose this session. Reopening the
      // Panel must not replace that pose with its clamped gaze-relative save.
      if (stripDetached && !stripNeedsPlace && !splitActive) stripPose.placeFromSaved();
      sinceInput.restart();
    }
    if (!next && endGrabs()) savePlacement();
    open = next;
    if (!open) hideStrip();
    if (!open && keyboardShown && !desktopKeyboard && keyboardOwner == handle) { overlay->HideKeyboard(); keyboardShown = false; keyboardField.clear(); }
    if (!open && shown) { overlay->HideOverlay(handle); shown = false; }
    if (!open) previousImageHash.clear();
    sendLine(QJsonObject{{"type", "menu"}, {"open", open}});
  };
  visor.cue = [&](const QString &kind) {
    if (loaded) page->runJavaScript("window.FrameWorkUI&&FrameWorkUI.cue&&FrameWorkUI.cue(" + jsString(kind) + ")");
  };
  // The Visor's gaze helper (native/framework_gaze.cpp), run while a Visor module shows on a look.
  // It is its own OpenVR client: reading gaze takes an action manifest, which would end this
  // one's legacy controller input. Stopped by closing its stdin (killed if it lingers); one that
  // fails within 10 s is tried again after 30 s. While the headset rests it is told to rest, not
  // stopped: a client leaving SteamVR wakes the headset from standby (stopping it there woke the
  // headset again within a second, every few seconds, for as long as it was off).
  QProcess gaze;
  gaze.setStandardErrorFile(QProcess::nullDevice());
  QElapsedTimer gazeClock; gazeClock.start();
  qint64 gazeRetryAt = 0, gazeStartedAt = 0, gazeStopAskedAt = -1;
  const QString nativeDir = QFileInfo(QString::fromLocal8Bit(argv[1])).absolutePath();
  const auto gazeLog = [](const QString &text) { sendLine(QJsonObject{{"type", "log"}, {"text", text}}); };
  QObject::connect(&gaze, &QProcess::readyReadStandardOutput, [&]() {
    while (gaze.canReadLine()) {
      const QString line = QString::fromUtf8(gaze.readLine()).trimmed();
      const QStringList parts = line.split(' ', Qt::SkipEmptyParts);
      if (parts.size() == 3 && parts[0] == "gaze") {
        visor.setGaze(true, parts[1].toFloat(), parts[2].toFloat());
        visor.setGazeState("tracking");
      } else if (line == "none") {
        visor.setGaze(false);
        visor.setGazeState("waiting");
      } else if (parts.value(0) == "error") {
        gazeLog("Visor gaze helper: " + line.mid(6));
      } else if (parts.value(0) == "flags") {
        gazeLog("Visor eye tracking (active, valid, tracked): " + line.mid(6));
      } else if (parts.size() == 2 && parts[0] == "lag") {
        gazeLog("Visor eye tracking: the gaze is placed with the head " + parts[1] + " ms ahead; turned with that head");
      }
    }
  });
  QObject::connect(&gaze, &QProcess::finished, [&](int code, QProcess::ExitStatus) {
    visor.setGaze(false);
    const bool asked = gazeStopAskedAt >= 0;
    gazeStopAskedAt = -1;
    if (asked) { gazeRetryAt = 0; return; }
    const bool quick = gazeClock.elapsed() - gazeStartedAt < 10000;
    gazeRetryAt = gazeClock.elapsed() + (quick ? 30000 : 3000);
    gazeLog(QString("Visor gaze helper ended (%1)%2").arg(code).arg(quick ? "; trying again in 30 s" : ""));
    if (visor.gazeWanted()) visor.setGazeState(quick ? "unavailable" : "waiting");
  });
  bool gazeResting = false;  // the headset resting: no eyes to follow (see the event tick)
  bool gazeToldRest = false;  // the running helper was told to rest
  QObject::connect(&gaze, &QProcess::started, [&]() { gazeToldRest = false; });
  const auto syncGaze = [&]() {
    const bool running = gaze.state() == QProcess::Running;
    if (!visor.gazeWanted()) {
      visor.setGazeState("off");
      if (gaze.state() == QProcess::NotRunning) return;
      if (gazeStopAskedAt < 0) { gazeStopAskedAt = gazeClock.elapsed(); gaze.closeWriteChannel(); }
      else if (gazeClock.elapsed() - gazeStopAskedAt > 2000) gaze.kill();
      return;
    }
    if (gazeResting) {
      // Kept connected, reading nothing (and not started while resting).
      visor.setGazeState("waiting");
      if (running && !gazeToldRest && gazeStopAskedAt < 0) { gaze.write("rest\n"); gazeToldRest = true; visor.setGaze(false); }
      return;
    }
    if (running && gazeToldRest) { gaze.write("wake\n"); gazeToldRest = false; }
    if (gaze.state() != QProcess::NotRunning || gazeClock.elapsed() < gazeRetryAt) return;
    const QString binary = nativeDir + "/framework_gaze";
    if (!QFileInfo(binary).isExecutable()) {
      gazeLog("Visor gaze helper missing: " + binary);
      visor.setGazeState("unavailable"); gazeRetryAt = gazeClock.elapsed() + 30000;
      return;
    }
    gazeStartedAt = gazeClock.elapsed();
    visor.setGazeState("waiting");
    gaze.start(binary, {nativeDir + "/gaze/actions.json"});
  };
  std::function<void(const QJsonObject &)> panelAction;
  std::function<void()> pullBar;
  page->onConsole = [&](const QString &message) {
    if (message.startsWith("FW_RPC:")) {
      const QJsonDocument request = QJsonDocument::fromJson(message.mid(7).toUtf8());
      if (!request.isObject()) return;
      const QJsonObject object = request.object();
      if (object.value("action").toString() == "menu_state") {
        const QJsonValue next = object.value("arg").toObject().value("open");
        if (next.isBool()) setOpen(next.toBool());
      }
      sendLine(QJsonObject{{"type", "rpc"}, {"request", object}});
    } else if (message.startsWith("FW_PANEL:")) {
      const QJsonObject object = QJsonDocument::fromJson(message.mid(9).toUtf8()).object();
      if (object.value("action").toString() == "bar") {
        // The panel page's (hidden) bar changed: its copy goes to the bar's own page.
        QTimer::singleShot(0, [&]() { if (pullBar) pullBar(); });
        return;
      }
      if (!open) return;
      if (object.value("action").toString() == "motion") {
        motionMs = std::clamp<qint64>(object.value("ms").toInteger(), 0, 1000) + 100;
        sinceMotion.restart(); sinceDirty.restart();
        if (imageTimer.interval() != 16) imageTimer.setInterval(16);
        return;
      }
      if (object.value("action").toString() == "dirty") {
        // The page changed (or is animating): copy frames for a moment, the first one now.
        sinceDirty.restart();
        // Outside the console callback: copying renders the view.
        if (!panelCaptureQueued) {
          panelCaptureQueued=true;
          QTimer::singleShot(int(std::max<qint64>(0,45-sinceUpload.elapsed())), [&]() {
            panelCaptureQueued=false;if (grabNow) grabNow();
          });
        }
        return;
      }
      panelAction(object);
    }
  };
  panelAction = [&](const QJsonObject &object) {
    {
      const QString action = object.value("action").toString();
      if (action == "wristTest") {
        (object.value("bracer").toString()=="secondary"?secondaryWrist:wrist).test(object);
        return;
      }
      if (action == "wrist") {
        // Settings: the Bracer button's hand, size, viewing angle and place on the controller.
        auto &selected=object.value("bracer").toString()=="secondary"?secondaryWrist:wrist;
        auto &other=&selected==&wrist?secondaryWrist:wrist;
        // Fit → Keyboard's Move (in the headset): this Bracer's button's keyboard, or Steam's.
        if(object.contains("keyboardMove"))return;  // retired: Steam's handle moves its keyboard
        auto next=selected.settings;next.load(object);
        if(!next.layoutFree()){sendLine(QJsonObject{{"type","log"},{"text","Bracer fit rejected: buttons overlap"}});savePlacement();pushPanelState();return;}
        selected.settings=next;selected.apply();
        if(object.contains("hand")){other.settings.left=!selected.settings.left;other.apply();}
        savePlacement(); pushPanelState();
        if (refreshWristRail) refreshWristRail();
        return;
      }
      if (action == "layout") {
        // What the page looks like now; the next upload applies it to the surfaces.
        sparsePage = object.value("sparse").toBool();
        splitStrip = std::clamp(object.value("strip").toInt(), 0, kTexH);
        splitBody = std::clamp(object.value("body").toInt(), 0, kTexH);
        awaitLayout = false;
        previousImageHash.clear(); sinceInput.restart();
      } else if (action == "strip") {
        const bool on = object.value("on").toBool() && stripHandle != vr::k_ulOverlayHandleInvalid;
        if (on != stripDetached) {
          monitorSnap(QJsonObject{{"component","bar"},{"screen",QJsonValue(QJsonValue::Null)},{"bar",on?"free":"panel"}});
          barBinding.detach();lastStripDock=-1;
          stripDetached = on;stripNeedsPlace=false;
          if (on) {
            barRelease.begin(panelPose);stripWidth=0;
          }
          if (!on) { stripPose.endGrab(); hideStrip(); }
          previousImageHash.clear(); sinceInput.restart();
          pushPanelState(); savePlacement();
        }
      } else if (action == "stripPlace") {
        // Settings: dock the bar above the window's left end (0), middle (1), right end (2) or
        // across its whole width (3), or leave it free (-1). Docking takes it off the panel first.
        const int place = std::clamp(object.value("place").toInt(-1), -1, 3);
        if (stripHandle == vr::k_ulOverlayHandleInvalid) return;
        if (!stripDetached) { stripDetached = true;barRelease.begin(panelPose); }
        if(barMonitorOn || barSteamOn || panelPose.monitorRequested()) {
          const QString id=barMonitorOn?barMonitorTarget.value("id").toString():panelPose.monitorId();
          const QString alignment=place==0?"left":place==1?"center":place==2?"right":"across";
          monitorSnap(QJsonObject{{"component","bar"},{"screen",place<0||barSteamOn?QJsonValue(QJsonValue::Null):QJsonValue(id)},
                                 {"bar",place<0?"free":barSteamOn?"steam-"+alignment:alignment}});
          if(place<0){barMonitorOn=false;barSteamOn=false;barMonitorTarget={};}
        }
        stripDock = place;
        if(place>=0)stripNeedsPlace=false;
        stripWidth = 0.0f;  // a width chosen in Settings replaces one dragged by hand
        applyPixels();
        if (place < 0) stripPose.flatten();
        previousImageHash.clear(); sinceInput.restart();
        pushPanelState(); savePlacement();
      } else if (action == "grab" && leftDown && object.value("mode").toString() == "strip") {
        if (splitActive) {
          const Pixels px = stripPose.pixels();
          if(barBinding.beginMove(stripPose,lastPointer,
              QPoint(int(double(lastMouse.x()) * px.w / std::max(1, gStripMap.w)),
                     int(double(lastMouse.y()) * px.h / std::max(1, gStripMap.h))))){
            stripNeedsPlace=false;
            monitorSnap(QJsonObject{{"component","bar"},{"screen",QJsonValue(QJsonValue::Null)},{"bar","free"}});
            pushPanelStateLater=true;
          }
        }
      } else if (action == "grab" && leftDown && object.value("mode").toString() == "stripResize") {
        // The detached bar's end: its width alone (a bar across the window keeps the window's).
        if (splitActive && stripDock != 3) {
          const Pixels px = stripPose.pixels();
          stripPose.beginGrab("resizeX", lastPointer,
              QPoint(int(double(lastMouse.x()) * px.w / std::max(1, gStripMap.w)),
                     int(double(lastMouse.y()) * px.h / std::max(1, gStripMap.h))));
        }
      } else if (action == "grab" && leftDown) {
        panelPose.beginGrab(object.value("mode").toString(), lastPointer, lastMouse);
      } else if (action == "scale") {
        const double factor = object.value("factor").toDouble();
        if (factor >= 0.5 && factor <= 2.0) { panelPose.scale(float(factor)); savePlacement(); }
      } else if (action == "keyboard") {
        openKeyboard(handle, page, object);
      } else if (action == "zoom") {
        const double factor = object.value("factor").toDouble();
        if (factor >= 0.5 && factor <= 2.0) { panelPose.zoom(float(factor)); savePlacement(); pushPanelState(); }
      } else if (action == "zoomTo") {
        const double value = object.value("value").toDouble();
        if (value >= kMinZoom && value <= kMaxZoom) { panelPose.zoomTo(float(value)); savePlacement(); pushPanelState(); }
      } else if (action == "attach") {
        panelPose.setAttach(object.value("on").toBool());
        pushPanelState();
        savePlacement();
      } else if (action == "reset") {
        panelPose.placement = Placement{};
        stripWidth = 0.0f;
        if (stripDetached) { stripDetached = false; stripDock = -1; hideStrip(); previousImageHash.clear(); pushPanelState(); }
        panelPose.placeFromSaved();
        savePlacement();
      }
    }
  };
  // The bar's own page (see barView): made the first time a bar goes across the window.
  const QString barHtml = QFileInfo(QString::fromLocal8Bit(argv[1])).absoluteDir().filePath("bar.html");
  std::function<void()> grabBarNow;
  pullBar = [&]() {
    if (!barMode || !barPage) return;
    const bool all = barNeedsAll;
    page->runJavaScript(QString("window.FrameWorkUI&&FrameWorkUI.barPayload?FrameWorkUI.barPayload(%1):''")
                            .arg(all ? "true" : "false"), [&, all](const QVariant &result) {
      const QByteArray json = result.toString().toUtf8();
      if (json.isEmpty() || !barPage || !QJsonDocument::fromJson(json).isObject()) return;
      if (all) barNeedsAll = false;
      barPage->runJavaScript("window.fwBar&&fwBar.show(" + QString::fromUtf8(json) + ")");
    });
  };
  auto ensureBarView = [&]() {
    if (barView || !QFileInfo::exists(barHtml)) return;
    barView = std::make_unique<QWebEngineView>();
    barView->resize(kPageW, 200);
    barView->setAttribute(Qt::WA_TranslucentBackground);
    barPage = new BridgePage(barView.get());
    barPage->setBackgroundColor(Qt::transparent);
    barView->setPage(barPage);
    barPage->onConsole = [&](const QString &message) {
      if (message.startsWith("FW_PANEL:")) {
        const QJsonObject object = QJsonDocument::fromJson(message.mid(9).toUtf8()).object();
        if (!open || !barMode) return;
        const QString action = object.value("action").toString();
        if (action == "dirty") {
          sinceBarDirty.restart();
          if (object.value("w").isDouble()) barLaidW = object.value("w").toInt();
          if (sinceBarUpload.elapsed() >= 45) QTimer::singleShot(0, [&]() { if (grabBarNow) grabBarNow(); });
        } else if (action == "grab" && (object.value("mode").toString() == "strip" ||
                                        object.value("mode").toString() == "stripResize")) {
          // The bar's own move grip and width handle.
          panelAction(QJsonObject{{"action", "grab"}, {"mode", object.value("mode").toString()}});
        }
      } else if (message.startsWith("FW_BAR:")) {
        const QJsonObject object = QJsonDocument::fromJson(message.mid(7).toUtf8()).object();
        const QString type = object.value("type").toString();
        if (type == "size") {
          const int rows = std::clamp(object.value("height").toInt(), 0, kTexH);
          if (rows != barH) { barH = rows; previousStripHash.clear(); if (barMode) applyPixelsNow(); }
        } else if (type == "release") {
          page->runJavaScript("window.FrameWorkUI&&FrameWorkUI.barEvent&&FrameWorkUI.barEvent({type:'release'})");
        } else if (open && barMode && (type == "click" || type == "pointerdown" || type == "input" || type == "change")) {
          // Only a bounded, known shape goes on to the panel page's bar.
          const QJsonArray path = object.value("path").toArray();
          if (path.isEmpty() || path.size() > 16) return;
          QJsonArray clean;
          for (const QJsonValue &step : path) {
            if (!step.isDouble() || step.toInt(-1) < 0 || step.toInt() > 400) return;
            clean.append(step.toInt());
          }
          QJsonObject forward{{"type", type}, {"path", clean}};
          if (type == "click") forward.insert("label", object.value("label").toString().left(300));
          if (object.value("value").isDouble()) forward.insert("value", object.value("value").toDouble());
          page->runJavaScript("window.FrameWorkUI&&FrameWorkUI.barEvent&&FrameWorkUI.barEvent(" + jsValue(forward) + ")");
        }
      }
    };
    QObject::connect(barView.get(), &QWebEngineView::loadFinished, [&](bool ok) {
      if (!ok) std::fprintf(stderr, "Command Bar HTML failed to load\n");
      barLoaded = ok; barNeedsAll = true;
    });
    barView->load(QUrl::fromLocalFile(barHtml));
    barView->show();
  };
  // The bar takes its own page while it is docked across the window (and that page is up), and
  // is part of the panel's page otherwise.
  auto updateBarMode = [&]() {
    const bool want = loaded && BarDockBinding::ownPage(stripDetached) && stripHandle != vr::k_ulOverlayHandleInvalid;
    if (want) ensureBarView();
    const bool next = want && barLoaded;
    if (next == barMode) return;
    barMode = next;
    if (barView) { if (barMode) barView->show(); else barView->hide(); }
    if (barMode) {
      barNeedsAll = true;
      barPage->runJavaScript("window.fwBar&&fwBar.refresh()");
    } else splitActive = false;
    // The bar shows again once its page has drawn it (or once the panel page split does).
    hideStrip();
    previousImageHash.clear(); sinceInput.restart(); sinceBarInput.restart();
    applyPixelsNow();
    pushPanelState();
    if (barMode) pullBar();
  };
  QObject::connect(&view, &QWebEngineView::loadFinished, [&](bool ok) {
    if (!ok) { std::fprintf(stderr, "Panel HTML failed to load\n"); app.quit(); return; }
    loaded = true; sendLine(QJsonObject{{"type", "ready"},{"bracerCuff",true},{"bracerSlots",true},
                                  {"captureFormats",QJsonArray{"rgba","nv12"}},{"playspaces",true}});
    applyPixelsNow(); pushPanelState();
  });
  view.load(QUrl::fromLocalFile(QFileInfo(QString::fromLocal8Bit(argv[1])).absoluteFilePath()));
  view.show();
  view.activateWindow();
  view.setFocus();

  auto setTargetKeys = [&](const QJsonValue &value) {
    std::vector<std::string> keys;
    const QJsonArray input = value.toArray();
    for (const QJsonValue &item : input) {
      if (keys.size() >= 8) break;
      const QByteArray bytes = item.toString().toUtf8();
      if (bytes.isEmpty() || bytes.size() > 200) continue;
      const bool valid = std::all_of(bytes.begin(), bytes.end(), [](char c) {
        return (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') ||
               (c >= '0' && c <= '9') || c == '.' || c == '_' || c == '-';
      });
      if (valid) keys.emplace_back(bytes.constData(), bytes.size());
    }
    panelPose.setTargets(std::move(keys));
  };
  const QString monitorFrameSession=QUuid::createUuid().toString(QUuid::Id128);
  qint64 monitorFrameRevision=0;bool monitorWatch=false;
  QTimer monitorTrackingTimer;monitorTrackingTimer.setInterval(33);
  QObject::connect(&monitorTrackingTimer,&QTimer::timeout,[&]{if(monitorWatch){
    auto tracking=monitorTracking(vr::VRSystem(),monitorFrameSession,monitorFrameRevision);QJsonArray attachments;
    if(open && shown && panelPose.monitorRequested() && !panelPose.moving())attachments.append(QJsonObject{
      {"screen",panelPose.monitorId()},{"kind","panel"},{"side",panelPose.placement.top<0?(panelPose.placement.side<0?"left":"right"):"top"},
      {"extent",panelPose.placement.top<0?panelPose.widthMeters()+panelPose.sideGap():panelPose.heightMeters()+panelPose.aboveGap()}});
    if(open && stripShown && barMonitorOn && !stripPose.moving() && barMonitorFresh())attachments.append(QJsonObject{
      {"screen",barMonitorTarget.value("id")},{"kind","bar"},{"side","top"},{"extent",stripPose.heightMeters()+panelPose.aboveGap()}});
    tracking["attachments"]=attachments;tracking["physical_pointer"]=true;tracking["pointer_distances"]=laserGate.pointerDistances({open && shown?handle:0,open && stripShown?stripHandle:0,wrist.panelWanted()?wrist.panelHandle():0,secondaryWrist.panelWanted()?secondaryWrist.panelHandle():0});tracking["clock_ms"]=qint64(LaserGate::clockMs());
    sendLine(QJsonObject{{"type","monitor_tracking"},{"tracking",tracking}});
  }});
  monitorTrackingTimer.start();
  QByteArray inputBuffer;
  QSocketNotifier inputNotifier(STDIN_FILENO, QSocketNotifier::Read);
  QObject::connect(&inputNotifier, &QSocketNotifier::activated, [&]() {
    char buffer[8192];
    const ssize_t count = ::read(STDIN_FILENO, buffer, sizeof(buffer));
    if (count <= 0) { app.quit(); return; }
    inputBuffer.append(buffer, count);
    if (inputBuffer.size() > 2 * 1024 * 1024) { app.quit(); return; }
    while (true) {
      const int end = inputBuffer.indexOf('\n');
      if (end < 0) break;
      const QByteArray line = inputBuffer.left(end);
      inputBuffer.remove(0, end + 1);
      const QJsonDocument message = QJsonDocument::fromJson(line);
      if (!message.isObject()) continue;
      const QJsonObject object = message.object();
      const QString type = object.value("type").toString();
      if(type=="playspace")playspace::handle(object);
      else if(type=="visor_chord")visor.chord();
      else if(type=="visor_unlock")visor.setUnlocked(object.value("on").toBool());
      else if(type=="visor_calibrate")visor.calibrate(object.value("on").toBool(),object.value("quick").toBool(false));
      else if(type=="visor_progress")visor.setProgress(float(object.value("value").toDouble()));
      else if(type=="visor_status")visor.setStatus(object);
      else if(type=="visor_info")visor.setInfo(object);
      else if(type=="controller_input"){if(object.value("frame_session").toString()==monitorFrameSession)laserGate.physicalInput(object);}
      else if(type=="desktop_keyboard"){
        keyboardDock.cancel();
        showDesktopKeyboard(object.value("on").toBool());
      }else if(type=="capture_start"){
        HeadsetRecorder::Settings wanted;
        wanted.fps=object.value("fps").toInt(30);wanted.width=object.value("width").toInt(1920);
        wanted.height=object.value("height").toInt(1056);wanted.fifo=object.value("fifo").toString().toStdString();
        wanted.blank=object.value("blank").toBool(false);wanted.delay=object.value("delay").toInt(0);
        wanted.nv12=object.value("format").toString()=="nv12";
        const bool started=recorder.start(uploader.vulkanInstance(),uploader.vulkanPhysical(),wanted);
        recordingReported=-1;
        if(!started)sendLine(QJsonObject{{"type","capture_state"},{"running",false},{"frames",0},
                                         {"error",QString::fromStdString(recorder.error())}});
      }else if(type=="capture_stop"){
        recorder.stop();
      }else if(type=="capture_blank"){
        // Block Passthrough while the room still shows: black frames until it is gone.
        recorder.setBlank(object.value("on").toBool());
      }else if(type=="monitor_watch")monitorWatch=object.value("on").toBool();
      else if(type=="monitor_dock") {
        const bool requested=object.value("requested").toBool();
        const bool valid=object.value("frame_session").toString()==monitorFrameSession &&
            object.value("frame_revision").toDouble(-1)==double(monitorFrameRevision);
        const QJsonObject target=valid?object.value("target").toObject():QJsonObject{};
        const QJsonObject barTarget=valid?object.value("bar_target").toObject():QJsonObject{};
        panelPose.setMonitorCandidates(valid?object.value("targets").toArray():QJsonArray{});
        const auto selection=object.value("selection").toObject();
        const QString panelKey=selection.value("screen").toString()+"|"+selection.value("side").toString();
        const QString barChoice=selection.value("bar").toString();
        QString barId=selection.value("bar_screen").toString();
        if(barId.isEmpty() && (barChoice=="left" || barChoice=="center" || barChoice=="right" || barChoice=="across"))barId=selection.value("screen").toString();
        const QString barKey=barId+"|"+barChoice;
        const bool panelAck=pendingPanelDock.isEmpty() || pendingPanelDock==panelKey || sincePanelDrop.elapsed()>1500;
        const bool barAck=pendingBarDock.isEmpty() || pendingBarDock==barKey || sinceBarDrop.elapsed()>1500;
        if(panelAck)pendingPanelDock.clear();
        if(barAck)pendingBarDock.clear();
        if(panelAck && !panelPose.moving()) {
          panelPose.setMonitor(requested,target);
          if(requested)panelPose.setDockPosition(object.value("side").toString());
        }
        const QString bar=object.value("bar").toString();
        const bool barRequested=object.value("bar_requested").toBool();
        if(barAck && !stripPose.moving()) {
          barSteamOn=bar.startsWith("steam-");
          barMonitorOn=barRequested;barMonitorTarget=barTarget;barMonitorFollow.receive(barTarget,QDateTime::currentMSecsSinceEpoch());sinceBarMonitor.restart();
          if(bar=="free"){barBinding.detach();if(!stripNeedsPlace)stripPose.flatten();}
          if(barRequested || barSteamOn) {
            stripDetached=stripHandle!=vr::k_ulOverlayHandleInvalid;
            const QString place=barSteamOn?bar.mid(6):bar;
            const int next=place=="left"?0:place=="center"?1:place=="right"?2:3;
            stripNeedsPlace=false;
            stripDock=next;
          }else if(monitorWasOn && bar=="panel"){stripDetached=false;stripDock=-1;}
        }
        const bool anyRequested=requested||barRequested||barSteamOn;
        if(anyRequested!=monitorWasOn){previousImageHash.clear();previousStripHash.clear();applyPixels();pushPanelState();}
        monitorWasOn=anyRequested;
      }else if (type == "keyboard_corner") {
        keyboardDock.setCorner(object.value("corner").toArray());
      }else if (type == "state") {
        setTargetKeys(object.value("state").toObject().value("active_window_keys"));
        // The Keyboard system is on with Use FrameWork Keyboard: off, Steam places every keyboard.
        const bool keyboardOn=object.value("state").toObject().value("config").toObject().value("modules").toObject()
            .value("customization").toObject().value("keyboard").toObject().value("takeover").toBool(false);
        // Its size in the room: % of Steam's own width (Controls → Keyboard).
        const double size=object.value("state").toObject().value("config").toObject().value("modules").toObject()
            .value("customization").toObject().value("keyboard").toObject().value("size").toDouble(100);
        if(!keyboardDock.adjusting())keyboardDock.scale=float(std::clamp(std::isfinite(size)?size:100.0,50.0,200.0)/100.0);
        if(keyboardOn!=keyboardSystemOn){
          keyboardSystemOn=keyboardOn;keyboardDock.cancel();
          sendLine(QJsonObject{{"type","log"},{"text",keyboardOn?"Keyboard system on: FrameWork sizes the keyboard (Steam places it)":"Keyboard system off: Steam's keyboard as it comes"}});
        }
        const QJsonObject dockConfig = object.value("state").toObject().value("config").toObject()
            .value("modules").toObject().value("dock_folders").toObject();
        // Gaps are saved in centimetres.
        panelPose.setGaps(float(dockConfig.value("dock_gap").toDouble(3.0)) / 100.0f,
                          float(dockConfig.value("bar_gap").toDouble(3.0)) / 100.0f);
        visor.load(object.value("state").toObject().value("config").toObject()
            .value("modules").toObject().value("visor").toObject());
        const QString script = "window.FrameWorkUI&&FrameWorkUI.receiveState(" + jsValue(object.value("state")) + ");";
        lastStateScript = script;
        page->runJavaScript(script);
        for(auto &p:bracerPages)if(p.loaded)p.page->runJavaScript(script);
        if(visorBar.loaded)visorBar.page->runJavaScript(script);
        if(visorPanelPage.loaded)visorPanelPage.page->runJavaScript(script);
      } else if (type == "target") {
        setTargetKeys(object.value("keys"));
      } else if(type=="cue" && loaded){
        const auto kind=object.value("kind").toString();
        if(kind=="tab" || kind=="close" || kind=="tap")page->runJavaScript("window.FrameWorkUI&&FrameWorkUI.cue("+jsString(kind)+")");
      } else if(type=="reply" && object.value("id").toInt()==Visor::kRpcId){
        visor.replied(object.value("reply").toObject());  // a module dropped on the Visor
      } else if(type=="reply" && object.value("id").toInt()>kWristRpc){
        const int id=object.value("id").toInt(),slot=id/kWristRpc-1;
        // The Visor's pages: its bar below kVisorPanelRpc, its Panel from there.
        const int own=id-kWristRpc*3;
        if(slot==2 && own>=kVisorPanelRpc && visorPanelPage.loaded)
          visorPanelPage.page->runJavaScript("window.FrameWorkUI&&FrameWorkUI.receive("+
            QString::number(own-kVisorPanelRpc)+","+jsValue(object.value("reply"))+");");
        else if(slot==2 && own<kVisorPanelRpc && visorBar.loaded)
          visorBar.page->runJavaScript("window.FrameWorkUI&&FrameWorkUI.receive("+
            QString::number(own)+","+jsValue(object.value("reply"))+");");
        else if(slot>=0 && slot<2 && bracerPages[size_t(slot)].loaded)
          bracerPages[size_t(slot)].page->runJavaScript("window.FrameWorkUI&&FrameWorkUI.receive("+
            QString::number(id-kWristRpc*(slot+1))+","+jsValue(object.value("reply"))+");");
      } else if (type == "reply") {
        page->runJavaScript("window.FrameWorkUI&&FrameWorkUI.receive(" +
                            QString::number(object.value("id").toInt()) + "," +
                            jsValue(object.value("reply")) + ");");
      } else if (type == "placement") {
        const QJsonObject saved = object.value("placement").toObject();
        if (panelPose.placement.load(saved)) {
          panelPose.setSide(panelPose.placement.side);
          loadStrip(saved);
          if (saved.value("keyboard").isObject()) keyboardDock.places.load(saved.value("keyboard").toObject());
          if (saved.value("wrist").isObject()) {
            wrist.settings.load(saved.value("wrist").toObject()); wrist.apply();
            if(saved.value("wristSecondary").isObject()){secondaryWrist.settings.load(saved.value("wristSecondary").toObject());secondaryWrist.apply();}
            if(secondaryWrist.settings.on && secondaryWrist.settings.left==wrist.settings.left)secondaryWrist.settings.left=!wrist.settings.left;
            if (refreshWristRail) refreshWristRail();
          }
          if (loaded) pushPanelState();
          if (!open) panelPose.placeFromSaved();
        }
      } else if (type == "attach") {
        if (panelPose.setAttach(object.value("attached").toBool())) {
          savePlacement();
          pushPanelState();
        }
      } else if (type == "panel" && loaded) {
        // The PC companion's Settings: the same few actions as the panel's own Settings, applied
        // whether or not the panel is open. The saved placement is always reported back.
        const QJsonObject request = object.value("panel").toObject();
        const QString action = request.value("action").toString();
        if (action == "zoomTo" || action == "strip" || action == "stripPlace" || action == "reset" || action == "wrist" ||
            action == "wristTest") {
          panelAction(request);
          pushPanelState();
        }
        savePlacement();
      } else if (type == "covered") {
        const bool on = object.value("on").toBool();
        if (on != covered) { covered = on; coverLifted = false; }
      } else if (type == "toggle" && loaded && object.value("dashboard").toBool() && panelPose.summonDashboard()) {
        coverLifted=covered;
        savePlacement();
        if(open)setOpen(true);
        else page->runJavaScript("window.FrameWorkUI?FrameWorkUI.toggleMenu():false",
            [&](const QVariant &result) { setOpen(result.toBool()); });
      } else if (type == "toggle" && loaded && open && coverHides()) {
        // Put away over the PC's tabs: the FrameWork button brings it back there.
        coverLifted = true;
        setOpen(true);
      } else if (type == "toggle" && loaded && open && stowed) {
        // Put away with its window closed: the FrameWork button brings it back on the taskbar.
        panelPose.standOnTaskbar();
        savePlacement();setOpen(true);
      } else if (type == "toggle" && loaded) {
        page->runJavaScript("window.FrameWorkUI?FrameWorkUI.toggleMenu():false",
            [&](const QVariant &result) { setOpen(result.toBool()); });
      } else if (type == "page" && loaded) {
        // The performance suite's scenes (the service checks the page name).
        page->runJavaScript("window.FrameWorkUI&&FrameWorkUI.openPage(" + jsValue(object.value("page")) + ")");
      } else if (type == "hide") {
        if (open) page->runJavaScript("window.FrameWorkUI&&FrameWorkUI.toggleMenu()");
        setOpen(false);
      } else if (type == "test_click" && testMode()) {
        const vr::VREvent_Mouse_t mouse = {float(object.value("x").toDouble()),
            float(gMainMap.offsetY + gMainMap.h - 1 - object.value("y").toDouble()), vr::VRMouseButton_Left};
        mouseEvent(view, QEvent::MouseButtonPress, mouse, Qt::LeftButton, Qt::LeftButton);
        mouseEvent(view, QEvent::MouseButtonRelease, mouse, Qt::LeftButton, Qt::NoButton);
      } else if (type == "test_mouse" && testMode()) {
        // Drives the same path as controller events: down/move/up with OpenVR's bottom-left origin.
        const QString phase = object.value("phase").toString();
        const vr::VREvent_Mouse_t mouse = {float(object.value("x").toDouble()),
            float(gMainMap.offsetY + gMainMap.h - 1 - object.value("y").toDouble()), vr::VRMouseButton_Left};
        sinceInput.restart();
        lastMouse = viewPointOf(mouse, view.size());
        if (phase == "down") { leftDown = true;
          mouseEvent(view, QEvent::MouseButtonPress, mouse, Qt::LeftButton, Qt::LeftButton); }
        else if (phase == "move") mouseEvent(view, QEvent::MouseMove, mouse, Qt::NoButton,
                                             leftDown ? Qt::LeftButton : Qt::NoButton);
        else if (phase == "up") { leftDown = false;
          if (endGrabs()) savePlacement();
          mouseEvent(view, QEvent::MouseButtonRelease, mouse, Qt::LeftButton, Qt::NoButton); }
      } else if (type == "test_snapshot" && testMode()) {
        const QString path = object.value("path").toString();
        if (path.startsWith("/tmp/")) view.grab().save(path, "PNG");
      } else if (type == "test_eval" && testMode()) {
        page->runJavaScript(object.value("expression").toString(), [&](const QVariant &value) {
          sendLine(QJsonObject{{"type", "test_eval"}, {"value", QJsonValue::fromVariant(value)}});
        });
      } else if (type == "stop") {
        app.quit(); return;
      }
    }
  });

  imageTimer.setInterval(50);
  // Without Vulkan, SteamVR's raw upload takes RGBA bytes.
  auto rawUpload = [&](vr::VROverlayHandle_t surface, const QImage &bgra) {
    QImage rgba = bgra.convertToFormat(QImage::Format_RGBA8888_Premultiplied);
    return overlay->SetOverlayRaw(surface, rgba.bits(), uint32_t(rgba.width()), uint32_t(rgba.height()), 4) ==
           vr::VROverlayError_None;
  };
  // The bar's own page onto the bar's surface (barMode), copied only while it may be changing:
  // after a tap or the laser moving on it, or a change it reported; otherwise every 2 s.
  QImage panelCanvasImage, barCanvasImage;
  auto copyBar = [&](bool immediate) {
    if (!open || !barMode || barH <= 0 || (!shown && !independentBar()) || !barAvailable()) return;
    SlowLog slow("bar copy");
    const bool active = !stripShown || sinceBarInput.elapsed() < 200 || sinceBarDirty.elapsed() < 150 ||
        stripPose.grabbing() || stripPose.sizing() || barFollowing;
    if (!immediate && !active && sinceBarUpload.elapsed() < 2000) return;
    // Following the window, the canvas keeps the last whole picture until the page has drawn
    // itself at its new width.
    if (barFollowing && barTex.w > 0 && std::abs(barView->width() - barLaidW) > 8) return;
    sinceBarUpload.restart();
    const int bw = barView->width(), bh = std::min(barH, barView->height());
    if (bw <= 0 || bh <= 0) return;
    const QImage band = asTexture(barView->grab(QRect(0, 0, bw, bh)).toImage());
    if (band.width() != bw || band.height() != bh || band.bytesPerLine() != bw * 4) return;
    // At the panel page's density, so text is the same size on both surfaces.
    const float density = drawnDensity(view.width(), view.height());
    if (stripPose.sizing() && !stripPose.grabbing() && !pixelsPending &&
        std::abs(bw / density - stripPose.targetWidthMeters()) < 0.004f) stripPose.endSizing();
    // Docked (always, drawn by its own page), its size and place come from the window each frame.
    if (!barFollowing && stripDock < 0) placeBar(bw / density, bh / density);
    if (gStripMap.w != bw || gStripMap.h != bh) {
      const vr::HmdVector2_t scale = {{float(bw), float(bh)}};
      overlay->SetOverlayMouseScale(stripHandle, &scale);
    }
    gStripMap = {bw, bh, 0};
    // While its end is dragged the bar shows its last picture on a wider canvas, so nothing
    // stretches; it ends once the page is drawn for the width let go at.
    const bool canvas = stripPose.resizing() || stripPose.sizing() || barFollowing;
    if (!canvas && barTex.w > 0) {
      barTex = {}; previousStripHash.clear();
      const vr::VRTextureBounds_t full{0.0f, 0.0f, 1.0f, 1.0f};
      overlay->SetOverlayTextureBounds(stripHandle, &full);
    }
    const QByteArray hash = frameHash(band.constBits(), size_t(band.sizeInBytes())) +
                            QByteArray::number(bw) + "x" + QByteArray::number(bh);
    if (canvas && (hash != previousStripHash || barTex.w == 0)) {
      // As wide as the bar's page can be, so a growing window never runs past it.
      const int cw = std::max(bw, kBarPageW);
      fillCanvas(barCanvasImage, cw, bh, band.constBits(), bw, bh);
      if (!uploader.upload(overlay, stripHandle, barCanvasImage.constBits(), cw, bh, 1) &&
          !rawUpload(stripHandle, barCanvasImage)) return;
      previousStripHash = hash;
      barTex = {cw, bh, density};
      stripPose.setShowLimit(cw / density, 0.0f);
      applySizingBounds();
    } else if (!canvas && (hash != previousStripHash || !stripShown)) {
      if (!uploader.upload(overlay, stripHandle, band.constBits(), bw, bh, 1) && !rawUpload(stripHandle, band)) return;
      previousStripHash = hash;
    }
    if (!stripShown && overlay->ShowOverlay(stripHandle) == vr::VROverlayError_None) stripShown = true;
    splitActive = true;  // the bar has its own surface: it follows the window, and its grip moves it
    stripPose.reapply();
  };
  grabBarNow = [&]() { copyBar(true); };
  QElapsedTimer sinceResizeEnd; sinceResizeEnd.start();
  // The panel open beside its window but not on screen: what stopped the last frame, so a panel
  // that stays missing says why (2026-11-22: open, its window there, and nothing drawn until the
  // Command Bar was grabbed), and is drawn again.
  QString drawBlock; QElapsedTimer sinceUnshown, sinceUnshownFix; bool unshownReported = false;
  auto blocked = [&](const QString &why) { if (open && !stowed && !shown) drawBlock = why; };
  auto copyFrame = [&](bool immediate) {
    if (open && !stowed && !shown) {
      if (!sinceUnshown.isValid()) { sinceUnshown.start(); drawBlock.clear(); }
      else if (sinceUnshown.elapsed() > 1500 && (!sinceUnshownFix.isValid() || sinceUnshownFix.elapsed() > 3000)) {
        sinceUnshownFix.start();
        if (!unshownReported) {
          unshownReported = true;
          sendLine(QJsonObject{{"type", "log"}, {"text", "Panel open but not shown after 1.5 s (" +
              (!loaded ? QString("its page is still loading") : drawBlock.isEmpty() ? QString("no frame drawn") : drawBlock) +
              "): drawing it again"}});
        }
        // (The page may have closed its menu by itself: it opens it again to match.)
        previousImageHash.clear(); awaitLayout = false; sinceInput.restart();
        if (loaded) page->runJavaScript("window.FrameWorkUI&&FrameWorkUI.ensureOpen&&FrameWorkUI.ensureOpen()");
      }
    } else if (sinceUnshown.isValid()) {
      sinceUnshown.invalidate(); unshownReported = false;
    }
    if (!open || !loaded) return;
    SlowLog slow("panel copy");
    // Put away (its window closed), only a free bar is still drawn.
    if (stowed && !independentBar() && (coverHides() || !(stripDetached && stripDock < 0 && splitActive && !barMode))) return;
    copyBar(false);
    if (awaitLayout && sinceResize.elapsed() < 400) { blocked("waiting for the page's layout"); return; }
    awaitLayout = false;
    // ~20 fps while something may be changing; otherwise one check every 2 s for anything the
    // page did not report.
    if (!moving() && imageTimer.interval() != 50) imageTimer.setInterval(50);
    const bool active = moving() || (!shown && !stowed) || sinceInput.elapsed() < 200 || sinceDirty.elapsed() < 150 ||
        panelPose.sizing() || stripPose.sizing() || resizeHeld();
    if (!immediate && !active && sinceUpload.elapsed() < 2000) return;
    if (sinceUpload.elapsed() < (moving()?16:45)) return;
    sinceUpload.restart();
    const int pw = view.width(), ph = view.height();
    // Only the panel's own columns are copied (a bar across the window makes the page wider; the
    // bar's band is copied on its own below). Qt's premultiplied ARGB is BGRA in memory, which
    // the textures take as they are: no per-pixel conversion.
    const int panelW = pagePanelW > 0 && pagePanelW < pw ? pagePanelW : pw;
    QImage image;
    { SlowLog slowGrab("panel grab", 15); image = asTexture(view.grab(QRect(0, 0, panelW, ph)).toImage()); }
    if (image.width() != panelW || image.height() != ph || image.bytesPerLine() != panelW * 4) {
      blocked(QString("the page's picture was %1x%2, not %3x%4").arg(image.width()).arg(image.height()).arg(panelW).arg(ph));
      return;
    }
    // The rounded corners are transparent; require the centre to be fully painted before
    // showing a new frame so a partially rendered page cannot flash through the panel.
    // A page with a closed module is mostly empty on purpose; the gap between the Command Bar
    // and the panel is always transparent, so a few clear samples are expected.
    const uchar *pixels = image.constBits();
    if (!sparsePage) {
      int samples = 0, clear = 0;
      for (int y = std::min(32, ph / 4); y < ph - std::min(32, ph / 4); y += 79)
        for (int x = std::min(32, panelW / 4); x < panelW - std::min(32, panelW / 4); x += 73) {
          ++samples;
          if (pixels[(y * panelW + x) * 4 + 3] != 255) ++clear;
        }
      if (clear * 5 > samples) {
        blocked(QString("the page is not painted: %1 of %2 samples clear").arg(clear).arg(samples));
        return;
      }
    }
    layoutInFlight = false;  // the last layout is drawn: the next may be asked for
    // Resizing ends once the page is drawn for the final size: the surfaces go back to their
    // exact textures.
    if (panelPose.sizing() && !panelPose.grabbing()) {
      for (auto it = laidOut.rbegin(); it != laidOut.rend(); ++it)
        if (it->w == panelW && it->h == ph) {
          if (std::abs(it->wm - panelPose.targetWidthMeters()) < 0.002f &&
              std::abs(it->hm - panelPose.targetHeightMeters()) < 0.002f) panelPose.endSizing();
          break;
        }
    }
    if (!barMode && stripPose.sizing() && !stripPose.grabbing() && !pixelsPending) stripPose.endSizing();
    // On a canvas while a size is being changed, until a frame laid out for the size the surface
    // now has is up (a docked panel's width changes without `sizing`).
    auto drawnForNow = [&]() {
      for (auto it = laidOut.rbegin(); it != laidOut.rend(); ++it)
        if (it->w == panelW && it->h == ph)
          return std::abs(it->wm - panelPose.widthMeters()) < 0.002f && std::abs(it->hm - panelPose.heightMeters()) < 0.002f;
      return false;
    };
    if (panelPose.resizing() || panelPose.sizing()) sinceResizeEnd.restart();
    const bool panelCanvas = panelW < kPageW && ph <= kTexH && (panelPose.resizing() || panelPose.sizing() ||
        (panelTex.w > 0 && !drawnForNow() && sinceResizeEnd.elapsed() < 1500));
    const bool barCanvas = !barMode && splitActive && (stripPose.resizing() || stripPose.sizing());
    if (!panelCanvas && panelTex.w > 0) { panelTex = {}; previousImageHash.clear(); }
    if (!barMode && !barCanvas && barTex.w > 0) {
      barTex = {}; previousStripHash.clear(); previousImageHash.clear();
      const vr::VRTextureBounds_t full{0.0f, 0.0f, 1.0f, 1.0f};
      overlay->SetOverlayTextureBounds(stripHandle, &full);
    }
    const QByteArray hash = frameHash(pixels, size_t(image.sizeInBytes()));
    // The detached bar is the top `splitStrip` rows of the page: all its columns, or the bar's
    // own narrower width of them.
    const int barCols = stripPagePx > 0 && stripPagePx < pw ? stripPagePx : pw;
    const int bandRows = std::min(splitStrip, ph);
    QImage band;
    if (!barMode && splitActive && bandRows > 0) {
      // Within the panel's columns the band is already copied; wider, it is copied on its own.
      band = barCols <= panelW ? image.copy(0, 0, barCols, bandRows)
                               : asTexture(view.grab(QRect(0, 0, barCols, bandRows)).toImage());
    }
    const bool bandOk = !band.isNull() && band.width() == barCols && band.height() == bandRows &&
                        band.bytesPerLine() == barCols * 4;
    const QByteArray bandHash = bandOk ? frameHash(band.constBits(), size_t(band.sizeInBytes())) +
                                         QByteArray::number(barCols) : QByteArray();
    const bool bandSame = barMode || !splitActive || (bandOk && bandHash == previousStripHash && stripShown);
    const bool needCanvas = (panelCanvas && panelTex.w == 0) || (barCanvas && barTex.w == 0);
    if (hash == previousImageHash && bandSame && shown && !needCanvas) return;
    const float density = drawnDensity(panelW, ph);
    if (stowed) {
      // The panel stays hidden; the free bar below is still drawn.
    } else if (hash != previousImageHash || !shown || (panelCanvas && panelTex.w == 0)) {
      if (panelCanvas) {
        fillCanvas(panelCanvasImage, kPageW, kTexH, pixels, panelW, ph);
        if (!uploader.upload(overlay, handle, panelCanvasImage.constBits(), kPageW, kTexH) &&
            !rawUpload(handle, panelCanvasImage)) { blocked("its texture upload failed"); return; }
        panelTex = {kPageW, kTexH, density};
        panelPose.setShowLimit(kPageW / density, kTexH / density);
      } else if (!uploader.upload(overlay, handle, pixels, panelW, ph) && !rawUpload(handle, image)) {
        blocked("its texture upload failed");
        return;
      }
    }
    applySplit(pw, ph);  // the texture now on screen is exactly the page (or its canvas)
    if (barMode) {
      // The bar's surface is its own page's (copyBar).
    } else if (splitActive) {
      if (bandOk && barCanvas && (bandHash != previousStripHash || barTex.w == 0 || !stripShown)) {
        fillCanvas(barCanvasImage, kPageW, bandRows, band.constBits(), barCols, bandRows);
        if (uploader.upload(overlay, stripHandle, barCanvasImage.constBits(), kPageW, bandRows, 1) ||
            rawUpload(stripHandle, barCanvasImage)) {
          previousStripHash = bandHash;
          barTex = {kPageW, bandRows, density};
          stripPose.setShowLimit(kPageW / density, 0.0f);
        }
      } else if (bandOk && !barCanvas && (bandHash != previousStripHash || !stripShown)) {
        if (uploader.upload(overlay, stripHandle, band.constBits(), barCols, bandRows, 1) || rawUpload(stripHandle, band))
          previousStripHash = bandHash;
      }
      if (!stripShown && overlay->ShowOverlay(stripHandle) == vr::VROverlayError_None) stripShown = true;
      stripPose.reapply();
    } else {
      hideStrip();
    }
    applySizingBounds();
    previousImageHash = hash;
    vr::EVROverlayError shownError = vr::VROverlayError_None;
    if (!shown && !stowed && (shownError = overlay->ShowOverlay(handle)) != vr::VROverlayError_None)
      blocked(QString("SteamVR did not show it: ") + overlay->GetOverlayErrorNameFromEnum(shownError));
    if (!shown && !stowed && shownError == vr::VROverlayError_None) {
      shown = true;
      sendLine(QJsonObject{{"type", "shown"}, {"width", panelW}, {"height", ph},
                           {"texture", uploader.ready ? "vulkan" : "raw"}});
    }
  };
  QObject::connect(&imageTimer, &QTimer::timeout, [&]() { copyFrame(false); });
  grabNow = [&]() { copyFrame(true); };
  imageTimer.start();

  QTimer heartbeatTimer;
  heartbeatTimer.setInterval(4000);
  QObject::connect(&heartbeatTimer, &QTimer::timeout, [&]() {
    if (loaded) page->runJavaScript("window.FrameWorkUI&&FrameWorkUI.heartbeat()");
    for(auto &p:bracerPages)if(p.loaded)p.page->runJavaScript("window.FrameWorkUI&&FrameWorkUI.heartbeat()");
    if(visorBar.loaded)visorBar.page->runJavaScript("window.FrameWorkUI&&FrameWorkUI.heartbeat()");
    if(visorPanelPage.loaded)visorPanelPage.page->runJavaScript("window.FrameWorkUI&&FrameWorkUI.heartbeat()");
  });
  heartbeatTimer.start();

  QTimer eventTimer;
  eventTimer.setInterval(16);
  int closedTicks = 0;
  // Controller input arrives with every headset frame. The page sees laser movement at most
  // ~30 times a second and scrolling ~20 times a second (the deltas add up), the rate frames are
  // copied: each scroll step repaints the page in software.
  bool movePending = false; vr::VREvent_Mouse_t pendingMove{}; const MouseMap *moveMap = &gMainMap;
  QPoint wheelPending; QElapsedTimer sinceMoveSent, sinceWheelSent;
  sinceMoveSent.start(); sinceWheelSent.start();
  // The page under the laser: the bar's own page on the bar's surface in barMode, else the
  // panel's page (which holds the bar otherwise).
  auto pageView = [&](vr::VROverlayHandle_t surface) -> QWebEngineView & {
    return surface == stripHandle && barMode && barView ? *barView : view;
  };
  auto flushMove = [&]() {
    if (!movePending) return;
    movePending = false; sinceMoveSent.restart();
    // In the coordinates of the surface the move came from.
    const MouseMap *map = gMap;
    gMap = moveMap;
    mouseEvent(moveTarget ? *moveTarget : view, QEvent::MouseMove, pendingMove, Qt::NoButton,
               leftDown ? Qt::LeftButton : Qt::NoButton);
    gMap = map;
  };
  auto flushWheel = [&]() {
    if (wheelPending.isNull()) return;
    sinceWheelSent.restart();
    wheelAngle(wheelTarget ? *wheelTarget : view, lastMouse, wheelPending);
    wheelPending = {};
  };
  // ---- the wrist's module panel --------------------------------------------------------
  const QString panelHtml=QFileInfo(QString::fromLocal8Bit(argv[1])).absoluteFilePath();
  auto setupBracerPage=[&](WristMenu &menu,BracerPageState &state,int rpcBase){
    auto &wrist=menu;auto &wristView=state.view;auto &wristPage=state.page;auto &wristLoaded=state.loaded;
    auto &wristShowing=state.showing;auto &wristAwait=state.await;auto &wristKeyboardNoted=state.keyboardNoted;
    auto &wristZoom=state.zoom;auto &previousWristHash=state.previousHash;
    auto &sinceWristDirty=state.dirty;auto &sinceWristInput=state.input;auto &sinceWristUpload=state.upload;
    auto &sinceWristShow=state.show;auto &sinceWristUsed=state.used;auto &sinceWristScroll=state.scrollClock;
    for(auto *t:{&sinceWristDirty,&sinceWristInput,&sinceWristUpload,&sinceWristShow,&sinceWristUsed,&sinceWristScroll})t->start();
    auto &wristScroll=state.scroll;auto &wristScrollAt=state.scrollAt;auto &wristLaserDown=state.laserDown;auto &wristLaserAt=state.laserAt;
    auto &showWristModule=state.showModule;auto &ensureWristView=state.ensureView;auto &copyWrist=state.copy;
    auto &grabWristNow=state.grabNow;auto &flushWristScroll=state.flushScroll;auto &pollWristLaser=state.pollLaser;
    auto &refreshWristRail=state.refreshRail;auto &wristRailJson=state.railJson;
  showWristModule = [&]() {
    if (!wristLoaded) return;
    wristPage->runJavaScript("window.FrameWorkUI&&FrameWorkUI.wristShow&&FrameWorkUI.wristShow(" +
                             jsString(wristShowing) + ");window.frameworkPanel&&frameworkPanel.wristLayout&&frameworkPanel.wristLayout("+QString::number(state.layoutEpoch)+")");
    sinceWristShow.restart();
  };
  ensureWristView = [&,rpcBase]() {
    if (wristView) return;
    wristView = std::make_unique<QWebEngineView>();
    wristView->resize(640, 460);
    wristView->setAttribute(Qt::WA_TranslucentBackground);
    wristPage = new BridgePage(wristView.get());
    wristPage->setBackgroundColor(Qt::transparent);
    // Its tap sounds play although its taps are not the page's own (see the panel page).
    wristPage->settings()->setAttribute(QWebEngineSettings::PlaybackRequiresUserGesture, false);
    wristView->setPage(wristPage);
    wristPage->onConsole = [&,rpcBase](const QString &message) {
      if (message.startsWith("FW_RPC:")) {
        QJsonObject object = QJsonDocument::fromJson(message.mid(7).toUtf8()).object();
        const int id = object.value("id").toInt();
        if (id <= 0 || id >= kWristRpc) return;
        // Opening and closing the menu is the dashboard panel's own business.
        if (object.value("action").toString() == "menu_state") {
          wristPage->runJavaScript(QString("window.FrameWorkUI&&FrameWorkUI.receive(%1,{ok:true,value:null})").arg(id));
          return;
        }
        object.insert("id", rpcBase + id);
        sendLine(QJsonObject{{"type", "rpc"}, {"request", object}});
      } else if (message.startsWith("FW_PANEL:")) {
        const QJsonObject object = QJsonDocument::fromJson(message.mid(9).toUtf8()).object();
        const QString action = object.value("action").toString();
        if(action=="wristLayout"){
          const double width=object.value("width").toDouble(-1)*wristZoom,height=object.value("height").toDouble(-1)*wristZoom;
          if(object.value("epoch").toInt(-1)==state.layoutEpoch && wristView &&
              std::abs(width-wristView->width())<=3 && std::abs(height-wristView->height())<=3)state.viewportReady=true;
        }else if (action == "dirty") {
          sinceWristDirty.restart();
          if (!state.captureQueued) {
            state.captureQueued=true;
            QTimer::singleShot(int(std::max<qint64>(0,45-sinceWristUpload.elapsed())), [&]() {
              state.captureQueued=false;if (grabWristNow) grabWristNow();
            });
          }
        } else if (action == "wristClose") {
          wrist.closeModule();
        } else if (action == "wrist" || action == "zoomTo" || action == "attach" || action == "strip" ||
                   action == "stripPlace" || action == "reset") {
          // Settings in the wrist's window: the same settings as on the dashboard panel.
          auto command=object;if(action=="wrist" && !command.contains("bracer"))command["bracer"]=wrist.id;
          panelAction(command);
          pushPanelState();
          savePlacement();
        } else if (action == "keyboard") {
          // Typing on the Bracer panel: SteamVR's keyboard, as on the dashboard panel.
          if (!wristKeyboardNoted) {
            wristKeyboardNoted = true;
            sendLine(QJsonObject{{"type", "log"}, {"text", "Bracer panel: SteamVR keyboard opened for a text field"}});
          }
          sinceWristUsed.restart();
          openKeyboard(wrist.panelHandle(), wristPage, object);
        }
      }
    };
    QObject::connect(wristView.get(), &QWebEngineView::loadFinished, [&](bool ok) {
      if (!ok) { sendLine(QJsonObject{{"type", "log"}, {"text", "Bracer panel page failed to load"}}); return; }
      wristLoaded = true;
      wristView->setZoomFactor(wristZoom);
      pushPanelState();
      if (!lastStateScript.isEmpty()) wristPage->runJavaScript(lastStateScript);
      wristPage->runJavaScript("window.FrameWorkUI&&FrameWorkUI.heartbeat()");
      if (!wristShowing.isEmpty()) showWristModule();
    });
    QUrl url = QUrl::fromLocalFile(panelHtml);
    url.setQuery("view=wrist&bracer="+wrist.id);
    wristView->load(url);
    wristView->show();
  };
  // A module on the Bracer panel: its page sized for the panel (read at arm's length, so denser
  // than the dashboard panel), then drawn.
  wrist.openPage = [&](const QString &target, float widthM, float heightM) {
    wristShowing = target;
    sinceWristUsed.restart();
    if (target.isEmpty()) { wristAwait = false; showWristModule(); return; }
    ensureWristView();
    const float density = kDensity / 0.4f;
    const double pw = widthM * density, ph = heightM * density;
    const double fit = std::min({1.0, kTexW / pw, kTexH / ph});
    const QSize size(std::max(64, int(std::lround(pw * fit))), std::max(64, int(std::lround(ph * fit))));
    if (wristView->size() != size) wristView->resize(size);
    wristZoom = wrist.settings.panelZoom * fit;
    if (std::abs(wristView->zoomFactor() - wristZoom) > 0.001) wristView->setZoomFactor(wristZoom);
    wristAwait = true; previousWristHash.clear();
    state.viewportReady=false;++state.layoutEpoch;
    showWristModule();
  };
  copyWrist = [&](bool immediate) {
    if (!wristView || !wristLoaded || !wrist.panelWanted()) return;
    sinceWristUsed.restart();
    const bool active = wristAwait || sinceWristInput.elapsed() < 250 || sinceWristDirty.elapsed() < 150;
    if (!immediate && !active && sinceWristUpload.elapsed() < 2000) return;
    if (sinceWristUpload.elapsed() < 45) return;
    // A module just asked for: copied once it has had a moment to lay out.
    if (wristAwait && sinceWristShow.elapsed() < 180) return;
    if(wristAwait && !state.viewportReady)return;
    SlowLog slow("wrist copy");
    sinceWristUpload.restart();
    const int w = wristView->width(), h = wristView->height();
    const QImage image = asTexture(wristView->grab(QRect(0, 0, w, h)).toImage());
    if (image.width() != w || image.height() != h || image.bytesPerLine() != w * 4) return;
    const QByteArray hash = frameHash(image.constBits(), size_t(image.sizeInBytes())) + QByteArray::number(w);
    if (hash == previousWristHash && !wristAwait) return;
    if (!uploader.upload(overlay, wrist.panelHandle(), image.constBits(), w, h, wrist.id=="secondary"?4:2) &&
        !rawUpload(wrist.panelHandle(), image)) return;
    previousWristHash = hash;
    overlay->SetOverlayTexelAspect(wrist.panelHandle(),wrist.settings.panelWidth*h/(wrist.settings.panelHeight*w));
    // The laser's coordinates are the texture's pixels.
    const vr::HmdVector2_t scale = {{float(w), float(h)}};
    overlay->SetOverlayMouseScale(wrist.panelHandle(), &scale);
    if (wristAwait) { wristAwait = false; wrist.panelReady(); }
  };
  grabWristNow = [&]() { copyWrist(true); };
  // Touch scrolling: the page scrolls what is under the finger by as much as it moved.
  flushWristScroll = [&]() {
    if (wristScroll.isNull() || !wristLoaded) return;
    sinceWristScroll.restart();
    wristPage->runJavaScript(QString("window.frameworkPanel&&frameworkPanel.touchScroll&&"
                                     "frameworkPanel.touchScroll(%1,%2,%3,%4)")
                             .arg(wristScrollAt.x(), 0, 'f', 1).arg(wristScrollAt.y(), 0, 'f', 1)
                             .arg(wristScroll.x(), 0, 'f', 1).arg(wristScroll.y(), 0, 'f', 1));
    wristScroll = {};
  };
  wrist.pointer = [&](WristMenu::Pointer kind, QPointF uv, QPointF moved) {
    if (!wristView || !wristLoaded) return;
    sinceWristInput.restart();
    QWebEngineView &v = *wristView;
    const QPoint at(int(uv.x() * v.width()), int(uv.y() * v.height()));
    switch (kind) {
      case WristMenu::Hover: pageMouse(v, QEvent::MouseMove, at, Qt::NoButton, Qt::NoButton); break;
      case WristMenu::Leave: pageMouse(v, QEvent::MouseMove, QPoint(-50, -50), Qt::NoButton, Qt::NoButton); break;
      case WristMenu::Press:
        pageMouse(v, QEvent::MouseMove, at, Qt::NoButton, Qt::NoButton);
        pageMouse(v, QEvent::MouseButtonPress, at, Qt::LeftButton, Qt::LeftButton);
        break;
      case WristMenu::Drag: pageMouse(v, QEvent::MouseMove, at, Qt::NoButton, Qt::LeftButton); break;
      case WristMenu::Release: pageMouse(v, QEvent::MouseButtonRelease, at, Qt::LeftButton, Qt::NoButton); break;
      case WristMenu::Click:
        pageMouse(v, QEvent::MouseMove, at, Qt::NoButton, Qt::NoButton);
        pageMouse(v, QEvent::MouseButtonPress, at, Qt::LeftButton, Qt::LeftButton);
        pageMouse(v, QEvent::MouseButtonRelease, at, Qt::LeftButton, Qt::NoButton);
        break;
      case WristMenu::Scroll: {
        // In the page's own (CSS) pixels.
        const double zoom = std::max(0.1, v.zoomFactor());
        wristScroll += QPointF(moved.x() * v.width() / zoom, moved.y() * v.height() / zoom);
        wristScrollAt = QPointF(at.x() / zoom, at.y() / zoom);
        if (sinceWristScroll.elapsed() >= 33) flushWristScroll();
        break;
      }
    }
  };
  // A touch began on the Bracer panel: is what is under it dragged (else the touch scrolls)?
  wrist.touchStarted = [&](QPointF uv) {
    if (!wristView || !wristLoaded) { wrist.touchIsDrag(false); return; }
    const double zoom = std::max(0.1, wristView->zoomFactor());
    const QPointF at(uv.x() * wristView->width() / zoom, uv.y() * wristView->height() / zoom);
    wristPage->runJavaScript(QString("!!(window.frameworkPanel&&frameworkPanel.touchDrags&&frameworkPanel.touchDrags(%1,%2))")
                             .arg(at.x(), 0, 'f', 1).arg(at.y(), 0, 'f', 1),
                             [&](const QVariant &result) { wrist.touchIsDrag(result.toBool()); });
  };
  // The Bracer button's and arm buttons' sounds: the panel's own tap cues, played by its page.
  wrist.report = [&](const QJsonObject &now) { sendLine(QJsonObject{{"type", "bracer"}, {"bracer",wrist.id}, {"state", now}}); };
  wrist.cue = [&](const QString &kind) {
    if (loaded) page->runJavaScript("window.FrameWorkUI&&FrameWorkUI.cue&&FrameWorkUI.cue(" + jsString(kind) + ")");
  };
  // A Bracer's Keyboard button opens and closes FrameWork's keyboard (Steam places it): showing, it
  // closes it; otherwise it opens it, kept open if the arm says so. A resize ends first.
  wrist.showKeyboard=[&,arm=&menu](){
    keyboardDock.cancel();
    if(desktopKeyboard && keyboardShown){
      showDesktopKeyboard(false);
      sendLine(QJsonObject{{"type","log"},{"text","FrameWork keyboard closed by the Bracer's Keyboard button"}});
      return;
    }
    // The press itself closed it: SteamVR closes its keyboard at a click on anything else, the
    // Bracer included, just before the button acts. That was a press to close it, not to open it
    // again (it flashed off and on), and Keep Open doesn't bring it back.
    if(!keyboardShown && sinceKeyboardDown.isValid() && sinceKeyboardDown.elapsed()<180 && laserGate.sincePress()<180){
      showDesktopKeyboard(false);
      sendLine(QJsonObject{{"type","log"},{"text","FrameWork keyboard closed by the Bracer's Keyboard button"}});
      return;
    }
    showDesktopKeyboard(true);
    keyboardKept=keyboardShown && arm->settings.keyboardKeep;
  };
  // A Bracer button set to a Controls action: the service runs it (its reply is not waited for).
  wrist.runAction=[&](const QString &action){
    sendLine(QJsonObject{{"type","rpc"},{"request",QJsonObject{{"id",kBracerRunRpc},{"action","controls_bracer_run"},
      {"arg",QJsonObject{{"action",action}}}}}});
  };
  // Moved by hand, or locked from the panel's handle: kept, and Settings shows the new values.
  wrist.changed = [&]() { savePlacement(); pushPanelState(); };
  wrist.togglePanel=[&](){
    if(!loaded)return;
    const auto sound=[&](){page->runJavaScript("window.FrameWorkUI&&FrameWorkUI.cue("+jsString(open?"tab":"close")+")");};
    if(open && coverHides()){coverLifted=true;setOpen(true);sound();}
    else if(open && stowed){panelPose.standOnTaskbar();savePlacement();setOpen(true);sound();}
    else page->runJavaScript("window.FrameWorkUI?FrameWorkUI.toggleMenu():false",[&](const QVariant &result){
      setOpen(result.toBool());page->runJavaScript("window.FrameWorkUI&&FrameWorkUI.cue("+jsString(open?"tab":"close")+")");
    });
  };
  // SteamVR's laser on the Bracer panel (Panel Input: Laser or Both): its events go to the page.
  pollWristLaser = [&]() {
    const vr::VROverlayHandle_t surface = wrist.panelHandle();
    if (surface == vr::k_ulOverlayHandleInvalid) return;
    vr::VREvent_t event;
    QPointF wheel;
    bool moved = false;
    while (overlay->PollNextOverlayEvent(surface, &event, sizeof(event))) {
      laserGate.note(surface, event);
      if (event.eventType == vr::VREvent_KeyboardCharInput || event.eventType == vr::VREvent_KeyboardDone ||
          event.eventType == vr::VREvent_KeyboardClosed || event.eventType == vr::VREvent_KeyboardClosed_Global) {
        keyboardEvent(event, false);
        continue;
      }
      if (!wristView || !wristLoaded || !wrist.laserLive()) continue;
      QWebEngineView &v = *wristView;
      const bool mouse = event.eventType == vr::VREvent_MouseMove || event.eventType == vr::VREvent_MouseButtonDown ||
                         event.eventType == vr::VREvent_MouseButtonUp;
      if (mouse)
        wristLaserAt = QPoint(std::clamp(int(event.data.mouse.x), 0, v.width() - 1),
                              std::clamp(v.height() - 1 - int(event.data.mouse.y), 0, v.height() - 1));
      switch (event.eventType) {
        case vr::VREvent_MouseMove: moved = true; break;
        case vr::VREvent_MouseButtonDown:
          if (event.data.mouse.button != vr::VRMouseButton_Left) break;
          pageMouse(v, QEvent::MouseMove, wristLaserAt, Qt::NoButton, Qt::NoButton); moved = false;
          wristLaserDown = true; sinceWristInput.restart();
          pageMouse(v, QEvent::MouseButtonPress, wristLaserAt, Qt::LeftButton, Qt::LeftButton);
          break;
        case vr::VREvent_MouseButtonUp:
          if (event.data.mouse.button != vr::VRMouseButton_Left) break;
          if (moved) pageMouse(v, QEvent::MouseMove, wristLaserAt, Qt::NoButton, Qt::LeftButton);
          moved = false; wristLaserDown = false; sinceWristInput.restart();
          pageMouse(v, QEvent::MouseButtonRelease, wristLaserAt, Qt::LeftButton, Qt::NoButton);
          break;
        case vr::VREvent_ScrollSmooth:
          wheel += QPointF(event.data.scroll.xdelta * 240.0, event.data.scroll.ydelta * 240.0); break;
        case vr::VREvent_ScrollDiscrete:
          wheel += QPointF(event.data.scroll.xdelta * 120.0, event.data.scroll.ydelta * 120.0); break;
        case vr::VREvent_FocusLeave:
          if (wristLaserDown) pageMouse(v, QEvent::MouseButtonRelease, wristLaserAt, Qt::LeftButton, Qt::NoButton);
          wristLaserDown = false;
          pageMouse(v, QEvent::MouseMove, QPoint(-50, -50), Qt::NoButton, Qt::NoButton);
          break;
        default: break;
      }
    }
    if (!wristView || !wristLoaded) return;
    if (moved) pageMouse(*wristView, QEvent::MouseMove, wristLaserAt, Qt::NoButton,
                         wristLaserDown ? Qt::LeftButton : Qt::NoButton);
    if (!wheel.isNull()) {
      sinceWristInput.restart();
      wheelAngle(*wristView, wristLaserAt, QPoint(int(std::lround(wheel.x())), int(std::lround(wheel.y()))));
    }
  };
  state.timer=std::make_unique<QTimer>();
  state.timer->setInterval(50);
  QObject::connect(state.timer.get(), &QTimer::timeout, [&]() {
    if (sinceWristScroll.elapsed() >= 33) flushWristScroll();
    copyWrist(false);
  });
  state.timer->start();
  // The arm's module buttons: the rail's icons, from the panel page in the theme's colours.
  refreshWristRail = [&]() {
    if (!loaded) return;
    page->runJavaScript("window.FrameWorkUI&&FrameWorkUI.wristRail?FrameWorkUI.wristRail(" +
                        jsValue(QJsonArray::fromStringList(wrist.settings.rail)) + "):''",
        [&](const QVariant &result) {
      const QString text = result.toString();
      if (text.isEmpty() || text == wristRailJson) return;
      wristRailJson = text;
      wrist.setRail(QJsonDocument::fromJson(text.toUtf8()).array());
    });
  };
  };
  setupBracerPage(wrist,bracerPages[0],kWristRpc);
  setupBracerPage(secondaryWrist,bracerPages[1],2*kWristRpc);
  refreshWristRail=[&](){for(auto &p:bracerPages)if(p.refreshRail)p.refreshRail();};
  pollWristLaser=[&](){for(auto &p:bracerPages)if(p.pollLaser)p.pollLaser();};
  // ---- The Command Bar on the Visor ----
  // Made while the Visor has the bar mounted, and let go a minute after it stops being wanted.
  for(auto *t:{&visorBar.dirty,&visorBar.upload,&visorBar.input,&visorBar.wanted})t->start();
  syncVisorBar=[&](){
    if(!loaded || !visor.barMounted()){
      if(visorBar.view && visorBar.wanted.elapsed()>60000){
        visorBar.view.reset();visorBar.page=nullptr;visorBar.loaded=false;visorBar.hash.clear();
        visorBar.height=visorBar.texH=0;visorBar.place.clear();visor.setBarSize(0,0);
      }
      return;
    }
    visorBar.wanted.restart();
    if(!visorBar.view){
      visorBar.view=std::make_unique<QWebEngineView>();
      visorBar.view->resize(kVisorBarW,200);
      visorBar.view->setAttribute(Qt::WA_TranslucentBackground);
      visorBar.page=new BridgePage(visorBar.view.get());
      visorBar.page->setBackgroundColor(Qt::transparent);
      visorBar.page->settings()->setAttribute(QWebEngineSettings::PlaybackRequiresUserGesture,false);
      visorBar.view->setPage(visorBar.page);
      visorBar.page->onConsole=[&](const QString &message){
        if(message.startsWith("FW_RPC:")){
          QJsonObject object=QJsonDocument::fromJson(message.mid(7).toUtf8()).object();
          const int id=object.value("id").toInt();
          // Its replies come back as 3 x kWristRpc + id (see "reply"), which must stay an int.
          if(id<=0 || id>=kVisorPanelRpc)return;
          if(object.value("action").toString()=="menu_state"){
            visorBar.page->runJavaScript(QString("window.FrameWorkUI&&FrameWorkUI.receive(%1,{ok:true,value:null})").arg(id));
            return;
          }
          object.insert("id",3*kWristRpc+id);
          sendLine(QJsonObject{{"type","rpc"},{"request",object}});
        }else if(message.startsWith("FW_PANEL:")){
          const QJsonObject object=QJsonDocument::fromJson(message.mid(9).toUtf8()).object();
          const QString action=object.value("action").toString();
          if(action=="visorBarSize"){
            visorBar.height=std::clamp(object.value("height").toInt(),0,kTexH);
            if(visorBar.height>0 && visorBar.view && visorBar.view->height()!=visorBar.height)
              visorBar.view->resize(kVisorBarW,visorBar.height);
            if(visorBar.height<=0)visor.setBarSize(0,0);
          }else if(action=="dirty"){
            visorBar.dirty.restart();
            if(!visorBar.captureQueued){
              visorBar.captureQueued=true;
              QTimer::singleShot(int(std::max<qint64>(0,45-visorBar.upload.elapsed())),[&](){
                visorBar.captureQueued=false;if(copyVisorBar)copyVisorBar(true);
              });
            }
          }
        }
      };
      QObject::connect(visorBar.view.get(),&QWebEngineView::loadFinished,[&](bool ok){
        if(!ok){sendLine(QJsonObject{{"type","log"},{"text","Visor Command Bar page failed to load"}});return;}
        visorBar.loaded=true;
        if(!lastStateScript.isEmpty())visorBar.page->runJavaScript(lastStateScript);
        visorBar.page->runJavaScript("window.FrameWorkUI&&FrameWorkUI.heartbeat()");
        visorBar.place.clear();
      });
      QUrl url=QUrl::fromLocalFile(panelHtml);
      url.setQuery("view=visorbar");
      visorBar.view->load(url);
      visorBar.view->show();
      sendLine(QJsonObject{{"type","log"},{"text","Visor Command Bar page made"}});
    }
    if(visorBar.loaded && visorBar.place!=visor.bar.place){
      visorBar.place=visor.bar.place;
      visorBar.page->runJavaScript("window.FrameWorkUI&&FrameWorkUI.visorBar("+jsString(visorBar.place)+")");
    }
  };
  // Its picture onto the Visor's bar surface, while it may be changing (after a tap or a change
  // it reported), otherwise every 2 s; the Visor is told the bar's size in metres.
  copyVisorBar=[&](bool immediate){
    if(!visorBar.view || !visorBar.loaded || visorBar.height<=0 || !visor.barMounted())return;
    const bool active=visorBar.input.elapsed()<250 || visorBar.dirty.elapsed()<150;
    if(!immediate && !active && visorBar.upload.elapsed()<2000)return;
    if(visorBar.upload.elapsed()<45)return;
    SlowLog slow("visor bar copy");
    visorBar.upload.restart();
    const int w=visorBar.view->width(),h=std::min(visorBar.height,visorBar.view->height());
    if(w<1 || h<1)return;
    const QImage image=asTexture(visorBar.view->grab(QRect(0,0,w,h)).toImage());
    if(image.width()!=w || image.height()!=h || image.bytesPerLine()!=w*4)return;
    const QByteArray hash=frameHash(image.constBits(),size_t(image.sizeInBytes()))+QByteArray::number(h);
    if(hash==visorBar.hash)return;
    if(!uploader.upload(overlay,visor.barHandle(),image.constBits(),w,h,5) && !rawUpload(visor.barHandle(),image))return;
    visorBar.hash=hash;visorBar.texH=h;
    // The laser's coordinates are the texture's pixels.
    const vr::HmdVector2_t scale={{float(w),float(h)}};
    overlay->SetOverlayMouseScale(visor.barHandle(),&scale);
    visor.setBarSize(w/kVisorBarDensity,h/kVisorBarDensity);
  };
  // SteamVR's laser on the Visor's bar (only offered while interaction is on): to its page.
  pollVisorBar=[&](){
    const vr::VROverlayHandle_t surface=visor.barHandle();
    if(surface==vr::k_ulOverlayHandleInvalid)return;
    vr::VREvent_t event;bool moved=false;QPointF wheel;
    while(overlay->PollNextOverlayEvent(surface,&event,sizeof(event))){
      laserGate.note(surface,event);
      // Unlocked: a press takes the bar to move it, not to its page.
      if(visor.unlocked || visor.draggingNow()){
        if(event.eventType==vr::VREvent_MouseButtonDown && event.data.mouse.button==vr::VRMouseButton_Left)
          visor.beginDrag(visor.bar,event.trackedDeviceIndex);
        else if(event.eventType==vr::VREvent_MouseButtonUp && event.data.mouse.button==vr::VRMouseButton_Left)
          visor.released(visor.bar);
        continue;
      }
      if(!visorBar.view || !visorBar.loaded || !visor.armed)continue;
      visor.used();
      QWebEngineView &v=*visorBar.view;
      const int th=std::max(1,visorBar.texH);
      if(event.eventType==vr::VREvent_MouseMove || event.eventType==vr::VREvent_MouseButtonDown || event.eventType==vr::VREvent_MouseButtonUp)
        visorBar.at=QPoint(std::clamp(int(event.data.mouse.x),0,v.width()-1),std::clamp(th-1-int(event.data.mouse.y),0,th-1));
      switch(event.eventType){
        case vr::VREvent_MouseMove: moved=true; break;
        case vr::VREvent_MouseButtonDown:
          if(event.data.mouse.button!=vr::VRMouseButton_Left)break;
          pageMouse(v,QEvent::MouseMove,visorBar.at,Qt::NoButton,Qt::NoButton);moved=false;
          visorBar.down=true;visorBar.input.restart();
          pageMouse(v,QEvent::MouseButtonPress,visorBar.at,Qt::LeftButton,Qt::LeftButton);
          break;
        case vr::VREvent_MouseButtonUp:
          if(event.data.mouse.button!=vr::VRMouseButton_Left)break;
          if(moved)pageMouse(v,QEvent::MouseMove,visorBar.at,Qt::NoButton,Qt::LeftButton);
          moved=false;visorBar.down=false;visorBar.input.restart();
          pageMouse(v,QEvent::MouseButtonRelease,visorBar.at,Qt::LeftButton,Qt::NoButton);
          break;
        case vr::VREvent_ScrollSmooth: wheel+=QPointF(event.data.scroll.xdelta*240.0,event.data.scroll.ydelta*240.0); break;
        case vr::VREvent_ScrollDiscrete: wheel+=QPointF(event.data.scroll.xdelta*120.0,event.data.scroll.ydelta*120.0); break;
        case vr::VREvent_FocusLeave:
          if(visorBar.down)pageMouse(v,QEvent::MouseButtonRelease,visorBar.at,Qt::LeftButton,Qt::NoButton);
          visorBar.down=false;
          pageMouse(v,QEvent::MouseMove,QPoint(-50,-50),Qt::NoButton,Qt::NoButton);
          break;
        default: break;
      }
    }
    if(!visorBar.view || !visorBar.loaded)return;
    if(moved){visorBar.input.restart();pageMouse(*visorBar.view,QEvent::MouseMove,visorBar.at,Qt::NoButton,visorBar.down?Qt::LeftButton:Qt::NoButton);}
    if(!wheel.isNull()){visorBar.input.restart();wheelAngle(*visorBar.view,visorBar.at,QPoint(int(std::lround(wheel.x())),int(std::lround(wheel.y()))));}
  };
  // ---- The Visor's own Panel ----
  // Made when its button opens it, laid out at the dashboard panel's size and text size, and let
  // go a minute after it closes.
  for(auto *t:{&visorPanelPage.dirty,&visorPanelPage.upload,&visorPanelPage.input,&visorPanelPage.wanted})t->start();
  syncVisorPanel=[&](){
    auto &vp=visorPanelPage;
    const bool want=loaded && visor.panelOpen;
    if(!want){
      if(vp.shown && vp.loaded)vp.page->runJavaScript("window.FrameWorkUI&&FrameWorkUI.visorPanel(null)");
      vp.shown=false;
      if(vp.view && vp.wanted.elapsed()>60000){
        if(keyboardPage==vp.page){closeKeyboardIfGone();keyboardOwner=handle;keyboardPage=page;}
        vp.view.reset();vp.page=nullptr;vp.loaded=false;vp.hash.clear();vp.side.clear();
        visor.setPanelSize(0,0);
      }
      return;
    }
    vp.wanted.restart();
    const Pixels px=pixelsFor(panelPose.targetWidthMeters(),panelPose.targetHeightMeters(),panelPose.placement.zoom);
    if(!vp.view){
      vp.view=std::make_unique<QWebEngineView>();
      vp.view->setAttribute(Qt::WA_TranslucentBackground);
      vp.page=new BridgePage(vp.view.get());
      vp.page->setBackgroundColor(Qt::transparent);
      vp.page->settings()->setAttribute(QWebEngineSettings::PlaybackRequiresUserGesture,false);
      vp.view->setPage(vp.page);
      vp.page->onConsole=[&](const QString &message){
        if(message.startsWith("FW_RPC:")){
          QJsonObject object=QJsonDocument::fromJson(message.mid(7).toUtf8()).object();
          const int id=object.value("id").toInt();
          if(id<=0 || id>=40000000)return;
          // Opening and closing it is the Visor's business, not the dashboard menu's.
          if(object.value("action").toString()=="menu_state"){
            visorPanelPage.page->runJavaScript(QString("window.FrameWorkUI&&FrameWorkUI.receive(%1,{ok:true,value:null})").arg(id));
            return;
          }
          object.insert("id",3*kWristRpc+kVisorPanelRpc+id);
          sendLine(QJsonObject{{"type","rpc"},{"request",object}});
          return;
        }
        if(!message.startsWith("FW_PANEL:"))return;
        const QJsonObject object=QJsonDocument::fromJson(message.mid(9).toUtf8()).object();
        const QString action=object.value("action").toString();
        auto &vp=visorPanelPage;
        if(action=="dirty" || action=="motion"){
          vp.dirty.restart();
          if(action=="motion")vp.input.restart();
          if(!vp.captureQueued){
            vp.captureQueued=true;
            QTimer::singleShot(int(std::max<qint64>(0,45-vp.upload.elapsed())),[&](){
              visorPanelPage.captureQueued=false;if(copyVisorPanel)copyVisorPanel(true);
            });
          }
        }else if(action=="layout"){
          // Closed to its rail: the rail's column (CSS pixels from the page, in the view's pixels here).
          const QJsonObject rail=object.value("rail").toObject();
          const double zoom=vp.view?vp.view->zoomFactor():1.0;
          vp.rail=object.value("sparse").toBool() && !rail.isEmpty() && rail.value("width").toDouble()>0 ?
            QRect(int(std::lround(rail.value("left").toDouble()*zoom)),int(std::lround(rail.value("top").toDouble()*zoom)),
                  int(std::lround(rail.value("width").toDouble()*zoom)),int(std::lround(rail.value("height").toDouble(-1)*zoom))) : QRect();
          vp.hash.clear();
        }else if(action=="grab" && object.value("mode").toString()=="move"){
          // Its grip moves it on its own (its button stays), locked or not.
          if(vp.device!=vr::k_unTrackedDeviceIndexInvalid)visor.beginDrag(visor.panelBody,vp.device,true);
        }else if(action=="keyboard"){
          openKeyboard(visor.panelHandle(),vp.page,object);
        }else if(action=="wrist" || action=="zoomTo" || action=="attach" || action=="strip" ||
                 action=="stripPlace" || action=="reset"){
          // Settings here are the same settings as on the dashboard panel.
          panelAction(object);pushPanelState();savePlacement();
        }
      };
      QObject::connect(vp.view.get(),&QWebEngineView::loadFinished,[&](bool ok){
        if(!ok){sendLine(QJsonObject{{"type","log"},{"text","Visor Panel page failed to load"}});return;}
        visorPanelPage.loaded=true;
        if(!lastStateScript.isEmpty())visorPanelPage.page->runJavaScript(lastStateScript);
        visorPanelPage.page->runJavaScript("window.FrameWorkUI&&FrameWorkUI.heartbeat()");
        visorPanelPage.side.clear();visorPanelPage.shown=false;
        pushPanelState();
      });
      vp.view->resize(px.w,px.h);vp.view->setZoomFactor(px.zoom);
      QUrl url=QUrl::fromLocalFile(panelHtml);
      url.setQuery("view=visorpanel");
      vp.view->load(url);
      vp.view->show();
      sendLine(QJsonObject{{"type","log"},{"text","Visor Panel page made"}});
    }
    if(vp.view->width()!=px.w || vp.view->height()!=px.h){vp.view->resize(px.w,px.h);vp.hash.clear();}
    if(std::abs(vp.view->zoomFactor()-px.zoom)>0.001){vp.view->setZoomFactor(px.zoom);vp.hash.clear();}
    if(!vp.loaded)return;
    // Open, with its rail toward the button (the page never carries the Command Bar).
    const QString side=visor.panelSide();
    if(!vp.shown || vp.side!=side){
      vp.shown=true;vp.side=side;vp.hash.clear();
      vp.page->runJavaScript("window.FrameWorkUI&&FrameWorkUI.visorPanel("+jsString(side)+")");
    }
  };
  // Its picture (the rail's column alone while closed to it) onto the Visor's Panel surface, while
  // it may be changing, otherwise every 2 s; the Visor is told its size in metres.
  copyVisorPanel=[&](bool immediate){
    auto &vp=visorPanelPage;
    if(!vp.view || !vp.loaded || !vp.shown || !visor.panelOpen)return;
    const bool active=vp.input.elapsed()<250 || vp.dirty.elapsed()<150;
    if(!immediate && !active && vp.upload.elapsed()<2000)return;
    if(vp.upload.elapsed()<45)return;
    SlowLog slow("visor panel copy");
    vp.upload.restart();
    const QRect full(0,0,vp.view->width(),vp.view->height());
    QRect region=full;
    if(vp.rail.isValid()){
      region=QRect(vp.rail.left(),0,vp.rail.width(),full.height());
      if(vp.rail.height()>0)region.setBottom(std::min(full.height(),vp.rail.top()+vp.rail.height())-1);
      region=region.intersected(full);
    }
    if(region.width()<1 || region.height()<1)return;
    const QImage image=asTexture(vp.view->grab(region).toImage());
    const int w=image.width(),h=image.height();
    if(w<1 || h<1 || image.bytesPerLine()!=w*4)return;
    const QByteArray hash=frameHash(image.constBits(),size_t(image.sizeInBytes()))+QByteArray::number(w)+'x'+QByteArray::number(h);
    if(hash==vp.hash)return;
    if(!uploader.upload(overlay,visor.panelHandle(),image.constBits(),w,h,6) && !rawUpload(visor.panelHandle(),image))return;
    vp.hash=hash;vp.region=QRect(region.topLeft(),QSize(w,h));
    const vr::HmdVector2_t scale={{float(w),float(h)}};
    overlay->SetOverlayMouseScale(visor.panelHandle(),&scale);
    // As large in view as the dashboard panel is at a metre away.
    const float perMetre=panelPose.targetWidthMeters()>0?full.width()/panelPose.targetWidthMeters():kDensity;
    visor.setPanelSize(w/perMetre,h/perMetre);
  };
  // SteamVR's laser on the Visor's Panel: to its page; unlocked, a press moves the Panel (not its button).
  pollVisorPanel=[&](){
    const vr::VROverlayHandle_t surface=visor.panelHandle();
    if(surface==vr::k_ulOverlayHandleInvalid)return;
    auto &vp=visorPanelPage;
    vr::VREvent_t event;bool moved=false;QPointF wheel;
    while(overlay->PollNextOverlayEvent(surface,&event,sizeof(event))){
      laserGate.note(surface,event);
      keyboardEvent(event,false);
      if(event.trackedDeviceIndex!=vr::k_unTrackedDeviceIndexInvalid)vp.device=event.trackedDeviceIndex;
      if(visor.unlocked || visor.draggingNow()){
        if(event.eventType==vr::VREvent_MouseButtonDown && event.data.mouse.button==vr::VRMouseButton_Left)
          visor.beginDrag(visor.panelBody,event.trackedDeviceIndex);
        else if(event.eventType==vr::VREvent_MouseButtonUp && event.data.mouse.button==vr::VRMouseButton_Left)
          visor.released(visor.panelBody);
        continue;
      }
      if(!vp.view || !vp.loaded || !visor.armed)continue;
      visor.used();
      QWebEngineView &v=*vp.view;
      const QRect r=vp.region.isValid()?vp.region:QRect(0,0,v.width(),v.height());
      if(event.eventType==vr::VREvent_MouseMove || event.eventType==vr::VREvent_MouseButtonDown || event.eventType==vr::VREvent_MouseButtonUp)
        vp.at=QPoint(std::clamp(r.left()+int(event.data.mouse.x),0,v.width()-1),
                     std::clamp(r.top()+r.height()-1-int(event.data.mouse.y),0,v.height()-1));
      switch(event.eventType){
        case vr::VREvent_MouseMove: moved=true; break;
        case vr::VREvent_MouseButtonDown:
          if(event.data.mouse.button!=vr::VRMouseButton_Left)break;
          pageMouse(v,QEvent::MouseMove,vp.at,Qt::NoButton,Qt::NoButton);moved=false;
          vp.down=true;vp.input.restart();
          pageMouse(v,QEvent::MouseButtonPress,vp.at,Qt::LeftButton,Qt::LeftButton);
          break;
        case vr::VREvent_MouseButtonUp:
          if(event.data.mouse.button!=vr::VRMouseButton_Left)break;
          if(moved)pageMouse(v,QEvent::MouseMove,vp.at,Qt::NoButton,Qt::LeftButton);
          moved=false;vp.down=false;vp.input.restart();
          pageMouse(v,QEvent::MouseButtonRelease,vp.at,Qt::LeftButton,Qt::NoButton);
          // A grip held on the page lets go with the trigger.
          if(visor.draggingNow())visor.released(visor.panelBody);
          break;
        case vr::VREvent_ScrollSmooth: wheel+=QPointF(event.data.scroll.xdelta*240.0,event.data.scroll.ydelta*240.0); break;
        case vr::VREvent_ScrollDiscrete: wheel+=QPointF(event.data.scroll.xdelta*120.0,event.data.scroll.ydelta*120.0); break;
        case vr::VREvent_FocusLeave:
          if(vp.down)pageMouse(v,QEvent::MouseButtonRelease,vp.at,Qt::LeftButton,Qt::NoButton);
          vp.down=false;
          pageMouse(v,QEvent::MouseMove,QPoint(-50,-50),Qt::NoButton,Qt::NoButton);
          break;
        default: break;
      }
    }
    if(!vp.view || !vp.loaded)return;
    if(moved){vp.input.restart();pageMouse(*vp.view,QEvent::MouseMove,vp.at,Qt::NoButton,vp.down?Qt::LeftButton:Qt::NoButton);}
    if(!wheel.isNull()){vp.input.restart();wheelAngle(*vp.view,vp.at,QPoint(int(std::lround(wheel.x())),int(std::lround(wheel.y()))));}
  };
  QTimer visorBarTimer;visorBarTimer.setInterval(50);
  QObject::connect(&visorBarTimer,&QTimer::timeout,[&](){
    if(syncVisorBar)syncVisorBar();
    if(copyVisorBar)copyVisorBar(false);
    if(syncVisorPanel)syncVisorPanel();
    if(copyVisorPanel)copyVisorPanel(false);
  });
  visorBarTimer.start();
  QTimer themeTimer;themeTimer.setInterval(2000);
  QObject::connect(&themeTimer,&QTimer::timeout,[&](){
    if(!loaded)return;
    refreshWristRail();
    for(size_t i=0;i<bracerPages.size();++i){auto &p=bracerPages[i];auto &menu=i?secondaryWrist:wrist;
      if(p.view && !menu.panelWanted() && p.used.elapsed()>(menu.settings.on?300000:0)){
        if(keyboardPage==p.page){closeKeyboardIfGone();keyboardOwner=handle;keyboardPage=page;}
        p.view.reset();p.page=nullptr;p.loaded=false;p.previousHash.clear();
      }
    }
    page->runJavaScript("(() => { const host=document.getElementById('framework-main');if(!host)return '';const style=getComputedStyle(host);return ['--fw-surface','--fw-accent','--fw-accent-blue','--fw-accent-soft','--fw-surface-raised'].map(name=>style.getPropertyValue(name).trim()).join('|'); })()",[&](const QVariant &result){
      const auto parts=result.toString().split('|');if(parts.size()!=5)return;QColor c[5];for(int i=0;i<5;++i){c[i]=QColor::fromString(parts[i]);if(!c[i].isValid())return;}
      wrist.setColors(c[0],c[1],c[2],c[3],c[4]);secondaryWrist.setColors(c[0],c[1],c[2],c[3],c[4]);visor.setColors(c[0],c[1],c[2],c[3],c[4]);
      keyboardDock.setColors(c[0],c[1],c[2],c[3]);
    });
  });themeTimer.start();
  // Buffered SteamVR keyboards do not always send a character event for each edit. Polling
  // their current text also catches Delete while the keyboard is open.
  QTimer keyboardTimer;
  keyboardTimer.setInterval(100);
  QObject::connect(&keyboardTimer, &QTimer::timeout, [&]() {
    closeKeyboardIfGone();
    if (keyboardShown && !desktopKeyboard) keyboardText(false);
  });
  // Each timer runs only while what it serves is there: an idle helper wakes a few times a
  // second, not a couple of hundred.
  auto runWhile = [](QTimer &timer, bool wanted) {
    if (wanted && !timer.isActive()) timer.start();
    else if (!wanted && timer.isActive()) timer.stop();
  };
  // The headset resting: SteamVR puts it in standby a few seconds after it comes off. Nobody sees
  // anything then, so the helper checks in four times a second instead of every frame, the gaze
  // helper stops, and the service is told (it rests too). Checked twice a second.
  bool resting = false;
  QElapsedTimer restClock; restClock.start();
  qint64 restCheckedAt = -1000;
  auto syncTimers = [&]() {
    runWhile(imageTimer, open);
    runWhile(monitorTrackingTimer, monitorWatch);
    runWhile(keyboardTimer, keyboardShown);
    runWhile(visorBarTimer, visor.barMounted() || visor.panelOpen || visorBar.view || visorPanelPage.view);
    for (auto &p : bracerPages) if (p.timer) runWhile(*p.timer, p.view != nullptr);
    const int themeMs = resting ? 10000 : 2000;
    if (themeTimer.interval() != themeMs) themeTimer.setInterval(themeMs);
  };
  // SteamVR's keyboard (FrameWork's own and Steam's: Steam draws both) is placed by Steam, and its
  // own handle moves it. FrameWork only sizes it (Controls → Keyboard → Size, or the resize grip
  // on it: KeyboardDock), as a share of Steam's own width - learned when it opens at a width
  // FrameWork didn't give it, and saved so a size Steam kept from an earlier run isn't taken for it.
  vr::VROverlayHandle_t steamKeyboard=vr::k_ulOverlayHandleInvalid;
  QElapsedTimer sinceKeyboardLookup;
  bool keyboardWasVisible=false;int keyboardWidthSets=0;
  uint32_t keyboardTexture[2]={0,0};
  auto carryKeyboard=[&](){
    if(!sinceKeyboardLookup.isValid() || sinceKeyboardLookup.elapsed()>5000){
      sinceKeyboardLookup.start();
      char key[vr::k_unVROverlayMaxKeyLength]={};vr::EVROverlayError error=vr::VROverlayError_None;
      if(steamKeyboard==vr::k_ulOverlayHandleInvalid || !overlay->GetOverlayKey(steamKeyboard,key,sizeof key,&error) ||
          error!=vr::VROverlayError_None){
        steamKeyboard=vr::k_ulOverlayHandleInvalid;
        overlay->FindOverlay("valve.steam.gamepadui.keyboard",&steamKeyboard);
      }
    }
    if(steamKeyboard==vr::k_ulOverlayHandleInvalid)return;
    const bool visible=overlay->IsOverlayVisible(steamKeyboard);
    const bool opened=visible && !keyboardWasVisible;
    static bool previouslySizing = false;
    if (previouslySizing && !keyboardSystemOn && keyboardDock.places.steamWidth > 0)
      overlay->SetOverlayWidthInMeters(steamKeyboard, keyboardDock.places.steamWidth);
    previouslySizing = keyboardSystemOn;
    if(!visible && keyboardWasVisible && keyboardWidthSets>2)
      sendLine(QJsonObject{{"type","log"},{"text",QString("SteamVR keyboard closed: its size was set again %1 times while it showed").arg(keyboardWidthSets)}});
    keyboardWasVisible=visible;
    if(!visible || !keyboardSystemOn)return;
    // Its shape, read again whenever its texture changes size (a layout change while it shows).
    uint32_t tw=0,th=0;
    if(overlay->GetOverlayTextureSize(steamKeyboard,&tw,&th)==vr::VROverlayError_None && tw>0 && th>0 &&
        (opened || tw!=keyboardTexture[0] || th!=keyboardTexture[1])){
      keyboardTexture[0]=tw;keyboardTexture[1]=th;
      vr::VRTextureBounds_t b{0,0,1,1};overlay->GetOverlayTextureBounds(steamKeyboard,&b);
      const float aspect=float(th)*std::abs(b.vMax-b.vMin)/std::max(1.f,float(tw)*std::abs(b.uMax-b.uMin));
      wrist.setKeyboardAspect(aspect);secondaryWrist.setKeyboardAspect(aspect);
    }
    float now=0;overlay->GetOverlayWidthInMeters(steamKeyboard,&now);
    float &own=keyboardDock.places.steamWidth;
    if(opened || own<=0){
      keyboardWidthSets=0;
      // Steam's own width: what it opened at, unless that is the size FrameWork gave it.
      const bool ours=own>0 && std::abs(now-own*keyboardDock.scale)<1e-3f;
      if(now>0.1f && now<=3 && !ours && std::abs(now-own)>1e-3f){
        own=now;savePlacement();
        sendLine(QJsonObject{{"type","log"},{"text",QString("SteamVR keyboard: Steam's own width %1 m").arg(double(now),0,'f',3)}});
      }
    }
    if(own<=0)return;
    const float want=own*keyboardDock.scale;
    if(std::abs(now-want)>1e-4f){overlay->SetOverlayWidthInMeters(steamKeyboard,want);++keyboardWidthSets;}
  };
  // The resize grip held: the keyboard at that width now (its size is saved when it is let go).
  keyboardDock.resizeTo=[&](float width){
    if(steamKeyboard!=vr::k_ulOverlayHandleInvalid)overlay->SetOverlayWidthInMeters(steamKeyboard,width);
  };
  QElapsedTimer sinceTick; sinceTick.start();
  QElapsedTimer syntheticClock;syntheticClock.start();qint64 lastSynthetic=-1000;
  vr::TrackedDeviceIndex_t syntheticOwner=vr::k_unTrackedDeviceIndexInvalid;
  QObject::connect(&eventTimer, &QTimer::timeout, [&]() {
    if (restClock.elapsed() - restCheckedAt >= 500) {
      restCheckedAt = restClock.elapsed();
      vr::IVRSystem *system = vr::VRSystem();
      const bool now = system && system->GetTrackedDeviceActivityLevel(vr::k_unTrackedDeviceIndex_Hmd) == vr::k_EDeviceActivityLevel_Standby;
      if (now != resting) {
        resting = gazeResting = now;
        sendLine(QJsonObject{{"type", "activity"}, {"resting", resting}});
      }
    }
    // Something in use keeps every frame: the panel, the Visor's interaction or a drag on it, a
    // Bracer panel, the keyboard or the laser.
    const bool busy = open || visor.armed || visor.panelOpen || visor.draggingNow() || visor.calibrating() || keyboardShown || keyboardDock.busy() ||
                      wrist.panelWanted() || secondaryWrist.panelWanted() || laserGate.active() ||
                      panelPose.grabbing() || stripPose.grabbing();
    const bool still = resting && !busy;
    if (eventTimer.interval() != (still ? 250 : 16)) eventTimer.setInterval(still ? 250 : 16);
    syncTimers();
    wrist.keyboardUp = secondaryWrist.keyboardUp = keyboardShown || systemKeyboardUp || keyboardWasVisible;
    // The recording: reported when it starts or stops, with what it wrote; the Visor's card shows it.
    visor.setRecording(recorder.running());
    if (int(recorder.running()) != recordingReported) {
      recordingReported = int(recorder.running());
      sendLine(QJsonObject{{"type", "capture_state"}, {"running", recordingReported == 1}, {"frames", double(recorder.frames())},
                           {"repeated", double(recorder.repeated())}, {"error", QString::fromStdString(recorder.error())}});
    }
    // The FrameWork Keyboard sends desktop keys (F-keys, chords) only while the desktop keyboard is up.
    static int desktopKeyboardReported = -1;
    if (int(desktopKeyboard && keyboardShown) != desktopKeyboardReported) {
      desktopKeyboardReported = int(desktopKeyboard && keyboardShown);
      sendLine(QJsonObject{{"type", "desktop_keyboard_state"}, {"on", desktopKeyboardReported == 1}});
    }
    // Where monitors can dock on each arm, for the PC (sent when it changes, checked each second).
    static QElapsedTimer sinceSpots; static QJsonObject spotsReported;
    if (!sinceSpots.isValid() || sinceSpots.elapsed() > 1000) {
      sinceSpots.start();
      QJsonObject spots;
      for (WristMenu *arm : {&wrist, &secondaryWrist}) {
        const QJsonArray points = arm->monitorSpots();
        if (!points.isEmpty() && !spots.contains(arm->side())) spots[arm->side()] = points;
      }
      if (spots != spotsReported) { spotsReported = spots; sendLine(QJsonObject{{"type", "bracer_mounts"}, {"spots", spots}}); }
    }
    wrist.update(); secondaryWrist.update(); // both arms share the existing OpenVR connection
    carryKeyboard();
    keyboardDock.update(vr::VRSystem(),keyboardSystemOn?steamKeyboard:vr::k_ulOverlayHandleInvalid);
    if(!wrist.settings.keyboardKeep && !secondaryWrist.settings.keyboardKeep)keyboardKept=false;
    if (keyboardShown && desktopKeyboard) sinceKeyboardDown.restart();
    if (pollWristLaser) pollWristLaser();
    visor.update(vr::VRSystem());
    syncGaze();
    if (pollVisorBar) pollVisorBar();
    if (pollVisorPanel) pollVisorPanel();
    {
      // SteamVR's laser, only while it is aimed at a visible FrameWork surface or in use on one.
      std::vector<LaserGate::Surface> surfaces;
      if (open && shown) surfaces.push_back({handle, "the panel"});
      visor.laserSurfaces(surfaces);
      if (stripShown && stripHandle != vr::k_ulOverlayHandleInvalid) surfaces.push_back({stripHandle, "the Command Bar"});
      wrist.laserSurfaces(surfaces); secondaryWrist.laserSurfaces(surfaces); keyboardDock.laserSurfaces(surfaces);
      laserGate.update(surfaces, wrist.laserBusy() || secondaryWrist.laserBusy() || keyboardShown || systemKeyboardUp || keyboardWasVisible || keyboardDock.busy() || panelPose.grabbing() || stripPose.grabbing() || visor.draggingNow() || syntheticOwner!=vr::k_unTrackedDeviceIndexInvalid);
    }
    // Closed, nothing follows the window or the controller: check events ~10 times a second (each
    // tick while resting, already four times a second).
    if (!open && !still && ++closedTicks % 6) return;
    if (open && sinceTick.elapsed() >= 150)
      sendLine(QJsonObject{{"type", "log"}, {"text", QString("Slow step: %1 ms between frames").arg(sinceTick.elapsed())}});
    sinceTick.restart();
    SlowLog slow("frame");
    vr::VREvent_t event;
    if (vr::IVRSystem *system = vr::VRSystem()) {
      while (system->PollNextEvent(&event, sizeof(event))) {
        if(event.eventType==vr::VREvent_StandingZeroPoseReset || event.eventType==vr::VREvent_SeatedZeroPoseReset ||
            // OpenVR renamed RoomSetupFinished to RoomSetupCommitted; both are event 807.
            event.eventType==vr::VREvent_ChaperoneUniverseHasChanged || event.eventType==807) {
          ++monitorFrameRevision;panelPose.setMonitorCandidates({});panelPose.invalidateSteamCandidates();
          barMonitorTarget={};sinceBarMonitor.invalidate();
          if(panelPose.monitorRequested())panelPose.setMonitor(true,{});
        }
        if (event.eventType == vr::VREvent_Quit) {
          system->AcknowledgeQuit_Exiting();
          app.quit();
          return;
        }
        if (event.eventType == vr::VREvent_KeyboardOpened_Global) systemKeyboardUp = true;
        if (event.eventType == vr::VREvent_KeyboardClosed_Global) systemKeyboardUp = false;
        if (event.eventType == vr::VREvent_KeyboardOpened_Global) {
          std::fprintf(stderr, "FrameWork keyboard opened globally owner=%llu self=%llu shown=%d\n",
                       static_cast<unsigned long long>(event.data.keyboard.overlayHandle),
                       static_cast<unsigned long long>(handle), keyboardShown);
          if (event.data.keyboard.overlayHandle != keyboardOwner) keyboardKept = false;
          if (keyboardShown && event.data.keyboard.overlayHandle != keyboardOwner) {
            desktopKeyboard = false;
            keyboardShown = false;
            keyboardField.clear();
            keyboardPage->runJavaScript("window.fwKeyboard&&fwKeyboard.done()");
          }
        }
        // Keyboard events may be delivered globally, as overlay events, or both.
        keyboardEvent(event, true);
      }
    }
    const auto rays=laserGate.triggerRays(open && stripShown?stripHandle:0,gStripMap);
    for (const auto surface : {handle, stripHandle}) {
    if (surface == vr::k_ulOverlayHandleInvalid) continue;
    gMap = surface == handle ? &gMainMap : &gStripMap;
    QWebEngineView &target = pageView(surface);
    while (overlay->PollNextOverlayEvent(surface, &event, sizeof(event))) {
      laserGate.note(surface, event);
      if(event.eventType==vr::VREvent_KeyboardCharInput || event.eventType==vr::VREvent_KeyboardDone ||
          event.eventType==vr::VREvent_KeyboardClosed || event.eventType==vr::VREvent_KeyboardClosed_Global){
        keyboardEvent(event,false);continue;
      }
      if (!open) continue;  // Discard input queued while hidden.
      const bool mouse = event.eventType == vr::VREvent_MouseMove ||
          event.eventType == vr::VREvent_MouseButtonDown || event.eventType == vr::VREvent_MouseButtonUp;
      if (mouse) {
        if(surface==stripHandle || (surface==handle && panelPose.monitorRequested())){
          const auto hits=laserGate.hitPoints(surface,event.trackedDeviceIndex);vr::VRTextureBounds_t bounds{};
          if(hits.size()==1 && overlay->GetOverlayTextureBounds(surface,&bounds)==vr::VROverlayError_None)
            (surface==stripHandle?stripPose:panelPose).mousePoint(hits.front(),surface==stripHandle?gStripMap:gMainMap,bounds,event.data.mouse);
        }
        // (Hover changes from the laser moving are reported by the page itself.)
        if (event.eventType != vr::VREvent_MouseMove) (&target != &view ? sinceBarInput : sinceInput).restart();
        panelPose.touch(); stripPose.touch();
        lastMouse = viewPointOf(event.data.mouse, target.size());
      }
      switch (event.eventType) {
        case vr::VREvent_MouseMove:
          // Moving onto the other page: the last move on the page it left goes first.
          if (movePending && (moveTarget != &target || moveMap != gMap)) flushMove();
          pendingMove = event.data.mouse; movePending = true; moveTarget = &target; moveMap = gMap;
          break;
        case vr::VREvent_MouseButtonDown:
          if (event.data.mouse.button != vr::VRMouseButton_Left) break;
          if(surface==stripHandle && syntheticClock.elapsed()-lastSynthetic<250)break;
          flushMove();
          if (endGrabs()) savePlacement();  // A lost release ends a stuck grab.
          leftDown = true;pressedView=&target;
          lastPointer = event.trackedDeviceIndex;
          mouseEvent(target, QEvent::MouseButtonPress, event.data.mouse,
                     Qt::LeftButton, Qt::LeftButton);
          break;
        case vr::VREvent_MouseButtonUp:
          if (event.data.mouse.button != vr::VRMouseButton_Left) break;
          if(syntheticOwner!=vr::k_unTrackedDeviceIndexInvalid)break; // raw owner releases below
          flushMove();
          if((panelPose.grabbing() && event.trackedDeviceIndex!=panelPose.grabOwner()) ||
             (stripPose.grabbing() && event.trackedDeviceIndex!=stripPose.grabOwner()))break;
          leftDown = false;
          syntheticOwner=vr::k_unTrackedDeviceIndexInvalid;
          if (endGrabs()) savePlacement();
          mouseEvent(target, QEvent::MouseButtonRelease, event.data.mouse,
                     Qt::LeftButton, Qt::NoButton);
          break;
        case vr::VREvent_FocusLeave:
          // The laser crosses from one surface to the other while a grip is held (the panel's
          // grip sits right under a detached bar): the release, or four quiet seconds, ends it.
          if (!leftDown && endGrabs()) savePlacement();
          break;
        case vr::VREvent_ScrollSmooth:
          sinceInput.restart();
          if (panelPose.grabbing() || stripPose.grabbing()) {
            panelPose.touch(); stripPose.touch();
            panelPose.push(event.data.scroll.ydelta); stripPose.push(event.data.scroll.ydelta); break;
          }
          if (wheelTarget != &target) { flushWheel(); wheelTarget = &target; }
          wheelPending += QPoint(int(std::lround(event.data.scroll.xdelta * 240.0f)),
                                 int(std::lround(event.data.scroll.ydelta * 240.0f)));
          break;
        case vr::VREvent_ScrollDiscrete:
          sinceInput.restart();
          if (panelPose.grabbing() || stripPose.grabbing()) {
            panelPose.touch(); stripPose.touch();
            panelPose.push(event.data.scroll.ydelta); stripPose.push(event.data.scroll.ydelta); break;
          }
          if (wheelTarget != &target) { flushWheel(); wheelTarget = &target; }
          wheelPending += QPoint(int(std::lround(event.data.scroll.xdelta * 120.0f)),
                                 int(std::lround(event.data.scroll.ydelta * 120.0f)));
          break;
        default: break;
      }
    }
    }
    if(syntheticOwner!=vr::k_unTrackedDeviceIndexInvalid && std::none_of(rays.begin(),rays.end(),[&](const auto &r){return r.device==syntheticOwner && r.known && r.pressed;})){
      gMap=&gStripMap;leftDown=false;if(endGrabs())savePlacement();
      pageMouse(*pressedView,QEvent::MouseButtonRelease,lastMouse,Qt::LeftButton,Qt::NoButton);
      syntheticOwner=vr::k_unTrackedDeviceIndexInvalid;
    }
    for(auto ray:rays){
      if(ray.surface){vr::VRTextureBounds_t bounds{};if(overlay->GetOverlayTextureBounds(ray.surface,&bounds)==vr::VROverlayError_None)stripPose.mousePoint(ray.point,gStripMap,bounds,ray.mouse);}
      if(!ray.surface || !ray.known)continue;
      if(ray.rising && !leftDown){
        flushMove();gMap=&gStripMap;auto &target=pageView(stripHandle);
        lastMouse=viewPointOf(ray.mouse,target.size());lastPointer=ray.device;
        leftDown=true;pressedView=&target;syntheticOwner=ray.device;lastSynthetic=syntheticClock.elapsed();sinceBarInput.restart();
        mouseEvent(target,QEvent::MouseMove,ray.mouse,Qt::NoButton,Qt::NoButton);
        mouseEvent(target,QEvent::MouseButtonPress,ray.mouse,Qt::LeftButton,Qt::LeftButton);
      }else if(syntheticOwner==ray.device && ray.pressed){
        gMap=&gStripMap;auto &target=pageView(stripHandle);lastMouse=viewPointOf(ray.mouse,target.size());
        mouseEvent(target,QEvent::MouseMove,ray.mouse,Qt::NoButton,Qt::LeftButton);
      }
    }
    gMap = &gMainMap;
    if (movePending && (leftDown || sinceMoveSent.elapsed() >= 33)) flushMove();
    if (!wheelPending.isNull() && sinceWheelSent.elapsed() >= 50) flushWheel();
    // A release can occur over a PC monitor or Steam, where this process will
    // receive no overlay MouseButtonUp. Finalize through the same drop path.
    if(panelPose.grabReleased() || stripPose.grabReleased()) {
      if(endGrabs())savePlacement();
      if(leftDown){leftDown=false;pageMouse(*pressedView,QEvent::MouseButtonRelease,lastMouse,Qt::LeftButton,Qt::NoButton);}
    }
    panelPose.update(open);
    if (splitActive) stripPose.update(open);
    if(panelPose.moving())previewDrop(panelPose.findDrop(panelPose,false,true),false);
    else if(stripPose.moving())previewDrop(panelPose.findDrop(stripPose,true,true),true);
    else previewDrop({},false);
    // A docked panel whose window closed is put away, with a bar docked to the window; a free
    // bar stays. Both come back when the window does.
    if ((open && (panelPose.away() || coverHides())) != stowed) {
      stowed = !stowed;
      if (stowed) {
        if(!independentBar())endGrabs();
        if (shown) { overlay->HideOverlay(handle); shown = false; }
        if (!independentBar() && (stripDock >= 0 || !stripDetached || coverHides())) hideStrip();
        sendLine(QJsonObject{{"type", "log"}, {"text", coverHides() ? "Panel and Command Bar hidden over the PC's tabs" :
                                                                  "Docked panel hidden: its window closed"}});
      }
      previousImageHash.clear(); previousStripHash.clear();
      if (!stowed && grabNow) grabNow();
    }
    if(independentBar() && !barAvailable())hideStrip();
    if (panelTex.w > 0 || barTex.w > 0) applySizingBounds();
    updateBarMode();  // also while closed, so the bar's page is ready when the panel opens
    stripPose.maxWidth = barMaxWidth();
    stripPose.growth = stripDock == 1 ? 1 : stripDock == 2 ? -1 : 0;
    if (pushPanelStateLater) { pushPanelStateLater = false; pushPanelState(); }
    if(saveBarRelease){saveBarRelease=false;savePlacement();}
    // A docked bar with the window's width follows the window's size: at once on a canvas
    // (below), and its page is laid out again for the new width.
    const bool relayBar = open && barMode && barView && !stripPose.resizing() && !stripPose.sizing() &&
        std::abs(barPixels(panelPose.pixels().w) - barView->width()) > 8;
    const bool follow = relayBar || (open && barMode && barView && barFollowing &&
                                     std::abs(barView->width() - barLaidW) > 8 && sinceBarUpload.elapsed() < 1500);
    if (follow != barFollowing) { barFollowing = follow; if (grabBarNow) grabBarNow(); }
    if (relayBar && !pixelsPending) applyPixels();
    // A docked bar stays on the window's curve while its end is dragged, too.
    if (open && splitActive && stripDock >= 0 && !stripPose.moving()) {
      float w = stripPose.widthMeters(), h = stripPose.heightMeters();
      // Drawn by its own page, the bar takes its width from the window every frame (its page's
      // picture is the same as the window grows, so no new copy says so). Following a change
      // of shape, it takes the new width once its canvas is up.
      if (barMode && !stripPose.resizing() && !stripPose.sizing()) {
        const float want = dockedBarWidth();
        const int bw = barView ? barView->width() : 0, bh = barView ? std::min(barH, barView->height()) : 0;
        if (!barFollowing && want > 0 && bw > 0 && bh > 0) { w = want; h = bh * want / bw; }
        else if (barFollowing && want > 0 && barTex.w > 0 && want <= barTex.w / barTex.d + 0.002f) w = want;
      }
      vr::HmdMatrix34_t pose{}; float curvature = 0;
      const bool above=barMonitorOn?
          (barMonitorFresh() && panelPose.monitorAbove(barMonitorFollow.sample(QDateTime::currentMSecsSinceEpoch()),stripDock,w,h,pose,curvature)):
          barSteamOn?panelPose.steamAbove(stripDock,w,h,pose,curvature):panelPose.aboveWindow(stripDock,w,h,pose,curvature);
      if (above) {
        if(barMonitorOn && panelPose.monitorRequested() && panelPose.placement.top>=0 && panelPose.monitorId()==barMonitorTarget.value("id").toString()){
          for(int r=0;r<3;++r)pose.m[r][3]+=pose.m[r][1]*(panelPose.heightMeters()+0.03f);
        }
        stripPose.hold(pose, w, h, curvature);
        if (barTex.w > 0) applySizingBounds();
      }
    }
    if (pixelsPending && relayoutDue()) applyPixelsNow();
    // Keep Open applies to one dismissal immediately adjacent to a new FrameWork click.
    // A Steam-owned keyboard, or an explicit close without that click, ends the session.
    if (keyboardKept && !keyboardShown && sinceKeyboardDown.isValid() && sinceKeyboardDown.elapsed() >= 150) {
      const auto sinceClose = sinceKeyboardDown.elapsed();
      const bool clicked = laserGate.lastPress() > pressAtKeyboardOpen &&
          std::abs(laserGate.sincePress() - sinceClose) < 120;
      const bool steamVisible = steamKeyboard && overlay->IsOverlayVisible(steamKeyboard);
      keyboardKept = false;
      if (clicked && sinceClose < 400 && !systemKeyboardUp && !steamVisible) {
        showDesktopKeyboard(true);
        keyboardKept = keyboardShown;
      }
    }

  });
  eventTimer.start();

  const int result = app.exec();
  recorder.stop();  // finishes the recording file before SteamVR's client goes
  if (gaze.state() != QProcess::NotRunning) {
    gazeStopAskedAt = 0; gaze.closeWriteChannel();
    if (!gaze.waitForFinished(1500)) { gaze.kill(); gaze.waitForFinished(500); }
  }
  if(previewHandle!=vr::k_ulOverlayHandleInvalid)overlay->DestroyOverlay(previewHandle);
  if (shown) overlay->HideOverlay(handle);
  overlay->DestroyOverlay(handle);
  if (stripHandle != vr::k_ulOverlayHandleInvalid) overlay->DestroyOverlay(stripHandle);
  // SteamVR's client owns objects created on our Vulkan device; shut it down first.
  vr::VR_Shutdown();
  uploader.release();
  return result;
}
