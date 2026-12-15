// KeyboardDock: the resize grip on SteamVR's keyboard.
// Part of frame_overlay.cpp, included after its anonymous namespace at this point: one translation unit,
// so it uses what the file defines above it. Not a standalone header.
#pragma once
// Steam places its keyboard (FrameWork's own and Steam's: Steam draws both), and its own handle
// moves it. FrameWork placing it was retired in beta.17: Steam takes its keyboard back at any click
// elsewhere (and for its own text boxes), and SteamVR hides the controllers from every other app
// while its keyboard shows.
//
// The visible grip follows the key panel. Its laser surface stays fixed from press to release.
// Only the exposed edge of the grip accepts a press. Dragging opens the intersection mask
// without changing the coordinate system of any mouse events already in SteamVR's queue.

// The keyboard's saved values: Steam's own keyboard width (what Size is a percentage of), kept so
// a size Steam kept from an earlier run isn't taken for its own. Saved with the panel placement as
// {steamWidth} (older saves' room places and openers are ignored).
struct KeyboardPlaces {
  float steamWidth = 0;
  QJsonObject json() const { QJsonObject o; if (steamWidth > 0) o["steamWidth"] = double(steamWidth); return o; }
  void load(const QJsonObject &o) {
    const double w = o.value("steamWidth").toDouble(0);
    if (std::isfinite(w) && w >= 0.1 && w <= 3) steamWidth = float(w);
  }
};

class KeyboardDock {
 public:
  explicit KeyboardDock(vr::IVROverlay *overlay) : overlay(overlay) {
    // The grip and its input plane are made when SteamVR's keyboard first shows a grip, and let
    // go when it goes: a hidden overlay still takes one of SteamVR's overlay slots.
    clock.start();
  }
  std::function<void(float)> resizeTo;
  std::function<void(int)> resizeDone;
  LaserGate *gate = nullptr;
  KeyboardPlaces places;
  float scale = 1.0f;
  // Fractions of the keyboard page, measured at the rendered panel's bottom right.
  void setCorner(const QJsonArray &point) {
    const double x = point.at(0).toDouble(), y = point.at(1).toDouble();
    cornerX = x > .5 && x <= 1 ? float(x) : 0;
    cornerY = y >= 0 && y < .5 ? float(y) : 0;
  }
  void setColors(QColor face, QColor accent, QColor blue, QColor soft) {
    if (face == colors[0] && accent == colors[1] && blue == colors[2] && soft == colors[3]) return;
    colors[0] = face; colors[1] = accent; colors[2] = blue; colors[3] = soft; gripDrawn = -1;
  }
  bool busy() const { return resizing; }
  bool adjusting() const { return resizing || scrolled; }
  void laserSurfaces(std::vector<LaserGate::Surface> &out) const {
    if (gripShown) out.push_back({pointer, "the keyboard's resize grip"});
  }
  void cancel() {
    if (resizing || scrolled) finish();
  }
  void update(vr::IVRSystem *system, vr::VROverlayHandle_t keyboardNow) {
    if (!system) return;
    keyboard = keyboardNow;
    float width = 0;
    if (keyboard && cornerX > 0 && places.steamWidth > 0 && overlay->IsOverlayVisible(keyboard) && read(width)) {
      hidden.invalidate();
      if (ensure()) placeGrip(width);
    } else {
      if (gripShown) { cancel(); showGrip(false); }
      if (!hidden.isValid()) hidden.start();
      else if (hidden.elapsed() > 5000) release();
    }
    pollGrip(system);
    if (scrolled && clock.elapsed() - lastInput > 450) finish();
    if (resizing && clock.elapsed() - lastInput > 3000) finish();
  }

 private:
  vr::VROverlayHandle_t make(const char *key, const char *name, uint32_t order) {
    vr::VROverlayHandle_t h = vr::k_ulOverlayHandleInvalid;
    if (overlay->CreateOverlay(key, name, &h) != vr::VROverlayError_None) return vr::k_ulOverlayHandleInvalid;
    overlay->SetOverlayFlag(h, vr::VROverlayFlags_IsPremultiplied, true);
    overlay->SetOverlayFlag(h, vr::VROverlayFlags_VisibleInDashboard, true);
    overlay->SetOverlaySortOrder(h, order);
    return h;
  }
  void drop(vr::VROverlayHandle_t &h) {
    if (h == vr::k_ulOverlayHandleInvalid) return;
    overlay->HideOverlay(h);
    overlay->DestroyOverlay(h);
    h = vr::k_ulOverlayHandleInvalid;
  }
  bool ensure() {
    if (grip == vr::k_ulOverlayHandleInvalid) {
      grip = make("framework.keyboard.grip", "FrameWork Keyboard Resize", 31);
      if (grip != vr::k_ulOverlayHandleInvalid) overlay->SetOverlayInputMethod(grip, vr::VROverlayInputMethod_None);
    }
    if (pointer == vr::k_ulOverlayHandleInvalid) {
      pointer = make("framework.keyboard.sizing", "FrameWork Keyboard Resize Input", 32);
      if (pointer != vr::k_ulOverlayHandleInvalid) {
        // A transparent plane with a fixed mouse scale in millimetres. Its intersection mask
        // defines the target independently of the drawn grip and of texture alpha.
        uint32_t clear = 0;
        const vr::HmdVector2_t mouseScale{{kPlaneMm, kPlaneMm}};
        inputReady = !overlay->SetOverlayRaw(pointer, &clear, 1, 1, 4) &&
                     !overlay->SetOverlayWidthInMeters(pointer, kPlaneMm / 1000.f) &&
                     !overlay->SetOverlayMouseScale(pointer, &mouseScale);
        overlay->SetOverlayInputMethod(pointer, vr::VROverlayInputMethod_Mouse);
        overlay->SetOverlayFlag(pointer, vr::VROverlayFlags_SendVRSmoothScrollEvents, true);
      }
    }
    return grip != vr::k_ulOverlayHandleInvalid && pointer != vr::k_ulOverlayHandleInvalid && inputReady;
  }
  void release() {
    if (gripShown) showGrip(false);
    drop(grip); drop(pointer);
    inputReady = false; gripDrawn = -1; hidden.invalidate();
  }
  V3 corner{}, axisX{}, axisY{}, axisZ{};
  float cornerX = 0, cornerY = 0, slopeX = 0, slopeY = 0;
  bool read(float &width) {
    vr::HmdVector2_t scale{{1, 1}};
    if (overlay->GetOverlayMouseScale(keyboard, &scale) != vr::VROverlayError_None || scale.v[0] <= 0 || scale.v[1] <= 0)
      scale = {{1, 1}};
    vr::HmdMatrix34_t m00{}, m10{}, m01{};
    const auto e1 = overlay->GetTransformForOverlayCoordinates(keyboard, vr::TrackingUniverseStanding, {{0, 0}}, &m00);
    const auto e2 = overlay->GetTransformForOverlayCoordinates(keyboard, vr::TrackingUniverseStanding, {{scale.v[0], 0}}, &m10);
    const auto e3 = overlay->GetTransformForOverlayCoordinates(keyboard, vr::TrackingUniverseStanding, {{0, scale.v[1]}}, &m01);
    if (e1 || e2 || e3 || overlay->GetOverlayWidthInMeters(keyboard, &width) || !(width > 0)) return false;
    const V3 lowerLeft = column(m00, 3);
    const V3 right = column(m10, 3) - lowerLeft, up = column(m01, 3) - lowerLeft;
    if (!(length(right) > .01f && length(up) > .01f)) return false;
    axisX = unit(right); axisY = unit(up); axisZ = unit(cross(axisX, axisY));
    corner = lowerLeft + right * cornerX + up * cornerY;
    // World displacement of this corner per metre of reported width, about Steam's centre.
    slopeX = length(right) * (cornerX - .5f) / width;
    slopeY = length(up) * (cornerY - .5f) / width;
    return slopeX * slopeX + slopeY * slopeY > .001f;
  }

  static vr::IntersectionMaskRectangle_t idleRect(float g) {
    // Pointer X runs diagonally outwards from the panel corner. Every point on a
    // key is on the negative side of that line, including the double-height Enter.
    const float gripMm = g * 1000.f;
    return {kPlaneMm / 2, (kPlaneMm - gripMm) / 2, .5f * gripMm, gripMm};
  }
  bool maskInput(bool held, float g) {
    vr::VROverlayIntersectionMaskPrimitive_t mask{};
    mask.m_nPrimitiveType = vr::OverlayIntersectionPrimitiveType_Rectangle;
    mask.m_Primitive.m_Rectangle = held ? vr::IntersectionMaskRectangle_t{0, 0, kPlaneMm, kPlaneMm} : idleRect(g);
    return overlay->SetOverlayIntersectionMask(pointer, &mask, 1) == vr::VROverlayError_None;
  }
  void placeGrip(float width) {
    if (!grip || !pointer || !inputReady) return;
    const float g = std::clamp(width * .065f, .035f, .065f);
    const auto pose = fromAxes(axisX, axisY, axisZ, corner + (axisY - axisX) * (.22f * g) + axisZ * .005f);
    if (!gripShown || std::memcmp(&pose, &gripPose, sizeof pose)) {
      overlay->SetOverlayTransformAbsolute(grip, vr::TrackingUniverseStanding, &pose);
      gripPose = pose;
    }
    if (!resizing) {
      if ((!gripShown || gripWidth != g) && !maskInput(false, g)) { showGrip(false); return; }
      // Steam's transparent page extends past the painted panel. Tilt the target
      // about its corner so the keys are in front on the inside, and the exposed
      // grip is in front of the empty page on the outside.
      const V3 outward = unit(unit(axisX - axisY) + axisZ * .125f);
      const V3 along = unit(axisX + axisY);
      const auto behind = fromAxes(outward, along, unit(cross(outward, along)), corner);
      if (!gripShown || std::memcmp(&behind, &pointerPose, sizeof behind)) {
        if (overlay->SetOverlayTransformAbsolute(pointer, vr::TrackingUniverseStanding, &behind)) {
          showGrip(false); return;
        }
        pointerPose = behind;
      }
    }
    if (gripWidth != g) { gripWidth = g; overlay->SetOverlayWidthInMeters(grip, g); }
    const int look = gripHover || resizing ? 1 : 0;
    if (look != gripDrawn) drawGrip(look);
    showGrip(true);
  }
  void showGrip(bool want) {
    if (want == gripShown) return;
    if (want) {
      overlay->ShowOverlay(grip); overlay->ShowOverlay(pointer);
      sendLine(QJsonObject{{"type","log"}, {"text",QString("Keyboard grip on panel corner (%1, %2)")
               .arg(cornerX, 0, 'f', 3).arg(cornerY, 0, 'f', 3)}});
    }
    else { overlay->HideOverlay(pointer); overlay->HideOverlay(grip); gripHover = false; }
    gripShown = want;
  }
  void upload(vr::VROverlayHandle_t surface, const QImage &image, float width) {
    overlay->SetOverlayRaw(surface, const_cast<uchar *>(image.constBits()), uint32_t(image.width()), uint32_t(image.height()), 4);
    overlay->SetOverlayWidthInMeters(surface, width);
    const vr::HmdVector2_t scale{{float(image.width()), float(image.height())}};
    overlay->SetOverlayMouseScale(surface, &scale);
  }
  // Two diagonal lines in the square's lower right, as the Panel's corner (panel.html #fw-resize):
  // the inactive grey at 55%, or the accent with a glow while pointed at or held.
  void drawGrip(int look) {
    gripDrawn = look;
    QImage image(128, 128, QImage::Format_RGBA8888_Premultiplied);
    image.fill(Qt::transparent);
    QPainter painter(&image);
    painter.setRenderHint(QPainter::Antialiasing);
    const auto lines = [&](QColor color, float width) {
      painter.setPen(QPen(color, width, Qt::SolidLine, Qt::RoundCap));
      painter.drawLine(QPointF(53, 112), QPointF(112, 53));
      painter.drawLine(QPointF(79, 112), QPointF(112, 79));
    };
    if (look) { QColor glow = colors[1]; glow.setAlphaF(0.35); lines(glow, 18); lines(colors[1], 8); }
    else { QColor grey(170, 176, 188); grey.setAlphaF(0.55); lines(grey, 8); }
    painter.end();
    upload(grip, image, gripWidth);
  }
  void pollGrip(vr::IVRSystem *system) {
    vr::VREvent_t e;
    while (pointer && overlay->PollNextOverlayEvent(pointer, &e, sizeof e)) {
      if (!gripShown || (resizing && device != e.trackedDeviceIndex &&
          device != vr::k_unTrackedDeviceIndexInvalid && e.trackedDeviceIndex != vr::k_unTrackedDeviceIndexInvalid)) continue;
      if (gate) gate->note(pointer, e);
      const auto &mouse = e.data.mouse;
      switch (e.eventType) {
        case vr::VREvent_MouseButtonDown: {
          if (mouse.button != vr::VRMouseButton_Left || resizing) break;
          // Also reject a stale press that Steam queued before the idle mask was restored.
          const auto target = idleRect(gripWidth);
          if (!(mouse.x >= target.m_flTopLeftX && mouse.x <= target.m_flTopLeftX + target.m_flWidth &&
                mouse.y >= target.m_flTopLeftY && mouse.y <= target.m_flTopLeftY + target.m_flHeight) ||
              !maskInput(true, gripWidth)) break;
          resizing = true; lastInput = clock.elapsed(); device = e.trackedDeviceIndex;
          startX = mouse.x; startY = mouse.y;
          startWidth = places.steamWidth * scale;
          // Project the corner's slope into the rotated pointer axes, frozen at press.
          dragX = (slopeX - slopeY) * kInvSqrt2 / dot(column(pointerPose, 0), unit(axisX - axisY));
          dragY = (slopeX + slopeY) * kInvSqrt2;
          if (device < vr::k_unMaxTrackedDeviceCount) system->TriggerHapticPulse(device, 0, 1200);
          break;
        }
        case vr::VREvent_MouseMove:
          gripHover = true;
          if (resizing) {
            lastInput = clock.elapsed();
            const float projection = ((mouse.x - startX) * dragX + (mouse.y - startY) * dragY) / 1000.f;
            if (!changed && std::abs(projection) < .002f * std::hypot(dragX, dragY)) break;
            resize(startWidth + projection / (dragX*dragX + dragY*dragY));
          }
          break;
        case vr::VREvent_MouseButtonUp:
          if (resizing && mouse.button == vr::VRMouseButton_Left) finish();
          break;
        case vr::VREvent_FocusLeave: gripHover = false; break;
        case vr::VREvent_ScrollSmooth:
          if (!resizing && std::isfinite(e.data.scroll.ydelta) && e.data.scroll.ydelta != 0) {
            scrolled = true; lastInput = clock.elapsed();
            resize(places.steamWidth * (scale + .1f * e.data.scroll.ydelta));
          }
          break;
        default: break;
      }
    }
  }
  void resize(float width) {
    if (!std::isfinite(width)) return;
    float next = std::clamp(width / places.steamWidth, .5f, 2.f);
    if (std::abs(next - scale) < .001f) return;
    changed = true;
    scale = next;
    if (resizeTo) resizeTo(next * places.steamWidth);
  }
  void finish() {
    const bool dragged = resizing;
    resizing = scrolled = false;
    // Re-arm at the new corner before accepting another press in this event batch.
    if (dragged) {
      if (!maskInput(false, gripWidth)) showGrip(false);
      else placeGrip(places.steamWidth * scale);
    }
    if (!changed) return;
    changed = false;
    const int percent = int(std::lround(100 * scale));
    scale = percent / 100.f;
    sendLine(QJsonObject{{"type","log"}, {"text",QString("Keyboard %1 finished at %2%")
             .arg(dragged ? "drag" : "scroll").arg(percent)}});
    if (resizeDone) resizeDone(percent);
  }

  static constexpr float kPlaneMm = 2000.f, kInvSqrt2 = .70710678f;
  vr::IVROverlay *overlay;
  vr::VROverlayHandle_t grip = 0, pointer = 0, keyboard = 0;
  vr::TrackedDeviceIndex_t device = vr::k_unTrackedDeviceIndexInvalid;
  QColor colors[4] = {QColor(28, 31, 38), QColor(166, 117, 255), QColor(48, 185, 255), QColor(70, 76, 90)};
  bool inputReady = false, changed = false;
  bool gripShown = false, gripHover = false, resizing = false, scrolled = false;
  int gripDrawn = -1;
  float gripWidth = 0;
  float startX = 0, startY = 0, startWidth = 0, dragX = 0, dragY = 0;
  vr::HmdMatrix34_t gripPose{}, pointerPose{};
  QElapsedTimer clock, hidden;
  qint64 lastInput = 0;
};
