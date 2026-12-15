// WristMenu: the Bracer itself (button, arm buttons, module panel, touch and laser).
// Part of frame_overlay.cpp, included after its anonymous namespace at this point: one translation unit,
// so it uses what the file defines above it. Not a standalone header.
#pragma once
class WristMenu {
 public:
  // What a touch on the module panel does to its page (`uv`: where, 0-1 from its top left).
  enum Pointer { Hover, Leave, Press, Drag, Release, Click, Scroll };
  WristMenu(vr::IVROverlay *overlay, const QString &iconPath, const QString &instance="primary") : overlay(overlay) {
    id=instance;
    if(id=="secondary"){settings.on=false;settings.left=false;settings.frameworkButton=false;settings.rail={"home","manage"};settings.screensKnown=true;}
    QFile file(iconPath);
    if (file.open(QIODevice::ReadOnly)) icon = QString::fromUtf8(file.readAll());
    // The surfaces are made when they are first wanted (see ensure...), and let go when the Bracer
    // is off or closed, so a Bracer nobody is looking at costs no overlay slots.
    sinceDevices.start(); sincePress.start(); sinceMissLog.start(); clock.start(); touchSince.start(); sinceHover.start();
    sinceActive.start(); sinceViewed.start();
    uptime.start();
  }
  QString id;
  WristSettings settings;
  // A module to show on the panel (its size in metres), or none ("") once the panel has gone.
  std::function<void(const QString &page, float widthM, float heightM)> openPage;
  // A sound for a press: "tab" opening, "close" closing (the panel's own cues).
  std::function<void(const QString &kind)> cue;
  // The panel takes SteamVR's laser: its mouse events go to the page.
  bool laserLive() const { return laserOn; }
  // Asks for SteamVR's laser while it is aimed at the wrist's surfaces (see LaserGate).
  LaserGate *gate = nullptr;
  // The wrist's visible surfaces that take the laser now.
  void laserSurfaces(std::vector<LaserGate::Surface> &out) const {
    if (buttonLaser && shown) out.push_back({handle, "the Bracer button"});
    for (const Item &item : items)
      if (item.laser && item.shown && item.handle != vr::k_ulOverlayHandleInvalid) out.push_back({item.handle, "an arm button"});
    if (laserOn && panelShown) out.push_back({panel, "the Bracer panel"});
    if(bodyShown)out.push_back({bodyGrip,"the Bracer body handle"});
    if (gripLaser && gripShown) out.push_back({grip, "the Bracer panel's handle"});
    if (lockLaser && lockShown) out.push_back({lockButton, "the Bracer lock"});
  }
  // Something is being carried by the laser.
  bool laserBusy() const { return grab != Grab::None && grabByLaser; }
  std::function<void(Pointer, QPointF uv, QPointF moved)> pointer;
  // A touch began on the panel at `uv`: the owner asks the page whether what is there is dragged
  // (a slider, a colour, something being rearranged) and answers with touchIsDrag.
  std::function<void(QPointF uv)> touchStarted;
  void touchIsDrag(bool drag) { if (touch == Touch::Touching && touchDrag < 0) touchDrag = drag ? 1 : 0; }
  vr::VROverlayHandle_t panelHandle() const { return panel; }
  // The page needs drawing: a module is (or is about to be) on the panel.
  bool panelWanted() const { return !module.isEmpty(); }
  // The page for the module asked for is on the panel's texture: it may rise.
  void panelReady() { ready = !module.isEmpty(); }
  // The page's own close button.
  void closeModule() { wanted.clear(); activePage.clear(); }
  // From the PC's Bracer preview, as if pressed: `open` extends or retracts the arm, `page` shows
  // a module on the panel (none: closes the module; the arm stays out, as when its button is
  // pressed again), and `buzz` buzzes the hand it is on so the wearer can find it. It all shows
  // once the wrist turns up.
  void test(const QJsonObject &request) {
    if (!settings.on) return;
    if (request.contains("open")) {
      expanded = request.value("open").toBool();
      if (!expanded) { wanted.clear(); activePage.clear(); }
    }
    if (request.contains("page")) {
      const QString page = request.value("page").toString();
      if (page.isEmpty()) { wanted.clear(); activePage.clear(); }
      else if (settings.rail.contains(page)) {
        if(kQuickActions.contains(page) || page=="accessibility" || runPage(page)){
          for(size_t i=0;i<items.size();++i)if(items[i].page==page){pressItem(vr::VRSystem(),i,vr::k_unTrackedDeviceIndexInvalid,"preview");break;}
        }else{
          expanded = true; wanted = page;
          // A `run:` button can open a page of its own (the Bracer's Audio action): the page
          // is still `tweaks`, but its own button is the one that lights up while it is open.
          activePage = request.value("active").toString();
          if (!settings.rail.contains(activePage)) activePage.clear();
        }
      }
      log(page.isEmpty() ? QString("Bracer module closed from the PC") : QString("Bracer test from the PC: %1").arg(page));
    }
    if (request.value("buzz").toBool()) buzzPending = true;
  }
  // What the Bracer is doing now, for the PC's Bracer panel (sent when it changes).
  std::function<void(const QJsonObject &)> report;
  // Settings changed here (something was moved, or the handle locked them): save them.
  std::function<void()> changed;
  std::function<void()> togglePanel;
  // A `run:` button pressed: its Controls action, run by the service.
  std::function<void(const QString &)> runAction;
  std::function<void()> showKeyboard;
  // SteamVR's keyboard is up (set by the owner each frame). SteamVR keeps the controllers' places
  // from other apps while it is (its typing privacy), so the Bracer works from where the arm and
  // head last were (SteamVR still carries it on the hand): it stays as it was instead of
  // retracting, touch waits (the other hand cannot be seen) and its buttons take the laser.
  bool keyboardUp = false;
  bool handsHidden() const { return hidden; }
  // A keyboard on this arm: the hand it is placed on, and where, in that hand's space.
  vr::TrackedDeviceIndex_t keyboardHand() const { return hand; }
  vr::HmdMatrix34_t keyboardOffset() const { return armKeyboard(panelFrame()); }
  // Moving it (keyboard_dock.hpp): whether the arm is seen this frame (not remembered while
  // SteamVR's keyboard hides it), where it is, and a keyboard put down at `world` near it, kept as
  // its place here (within the Fit → Keyboard limits).
  bool armSeen() const { return settings.on && liveNow && placedDevice == hand; }
  // How far a point in the room is from this arm: from the Bracer's cuff along the forearm (its
  // length, and as far again towards the elbow), so anywhere along the forearm counts, not only
  // near the hand.
  float armDistance(V3 p) const {
    const Frame f = cuffFrame();
    const V3 a = ::apply(lastWrist, f.origin);
    const V3 d = unit(::apply(lastWrist, f.origin + f.down) - a);
    const float len = settings.bracerLength * settings.bracerScale * 2.0f;
    const float t = std::clamp(dot(p - a, d), -0.05f, len);
    return length(p - (a + d * t));
  }
  void placeKeyboard(const vr::HmdMatrix34_t &world) {
    const KeyboardPlace p = keyboardPlace(compose(invertRigid(lastWrist), world));
    settings.keyboardX = p.x; settings.keyboardY = p.y; settings.keyboardZ = p.z;
    settings.keyboardTilt = p.tilt; settings.keyboardTurn = p.turn; settings.keyboardRoll = p.roll;
    log(QString("Bracer: keyboard moved (tilt %1°, turn %2°, roll %3°)").arg(p.tilt, 0, 'f', 0).arg(p.turn, 0, 'f', 0).arg(p.roll, 0, 'f', 0));
    if (changed) changed();
  }
  // Where a monitor can dock on this arm, in the hand's space, for the PC's Monitors helper
  // (`bracers` in its controls): standing at the panel's place (`base`: the point is the middle of
  // its bottom edge), or lying along the arm on its Outer (back of the hand) or Inner (palm) face.
  QJsonArray monitorSpots() const {
    QJsonArray out;
    if (!settings.on) return out;
    auto put = [&](const char *name, bool base, const vr::HmdMatrix34_t &m) {
      QJsonArray pose;
      for (int r = 0; r < 3; ++r) for (int c = 0; c < 4; ++c) pose.append(std::round(double(m.m[r][c]) * 1e4) / 1e4);
      out.append(QJsonObject{{"spot", name}, {"base", base}, {"pose", pose}});
    };
    put("panel", true, armPanel(panelFrame(), 0));
    for (const auto &[name, order] : {std::pair<const char *, int>{"outer", 2}, {"inner", 6}}) {
      const Frame f = spotFrame({settings.railFace(order), settings.bracerLength * .5f, 0});
      // Its width along the arm, read from the wrist toward the elbow as the arm crosses the body.
      const V3 x = settings.left ? f.down * -1.f : f.down, z = f.face, y = cross(z, x);
      put(name, false, fromAxes(x, y, z, f.origin + f.face * .02f));
    }
    return out;
  }
  QString side() const { return settings.left ? "left" : "right"; }
  void keepKeyboard(bool on) { if (settings.keyboardKeep == on) return; settings.keyboardKeep = on; if (changed) changed(); }
  float keyboardShape() const { return keyboardAspect; }
  // The keyboard's height over its width, as last seen (its place's middle depends on it).
  void setKeyboardAspect(float aspect) {
    if (std::isfinite(aspect) && aspect > 0.1f && aspect < 1.5f && std::abs(aspect - keyboardAspect) > 0.005f) {
      keyboardAspect = aspect;
    }
  }
  // Theme colours: the button's face, its edge (gradient from `blue` to `accent`), and the
  // face when touched or open.
  void setColors(QColor face, QColor accent, QColor blue, QColor soft, QColor background) {
    if (face == colors[0] && accent == colors[1] && blue == colors[2] && soft == colors[3] && background == iconBackground) return;
    colors[0] = face; colors[1] = accent; colors[2] = blue; colors[3] = soft;
    iconBackground = background;
    drawn = -1; gripDrawn = -1; lockDrawn = -1; hintDrawn = -1; tipMarkDrawn = -1;
    shellDirty=true;
    for (Item &item : items) item.drawn = -1;
  }
  // The arm's modules from the page: [{page, enabled, svg, sound}] in the order chosen.
  void setRail(const QJsonArray &list) {
    const QString carried=grab==Grab::Rail && grabItem<items.size()?items[grabItem].page:QString();
    const QString held=holding==Hold::Item && holdItem<items.size()?items[holdItem].page:QString();
    std::vector<Item> next;
    for (const QJsonValue &value : list) {
      const QJsonObject o = value.toObject();
      if (!o.value("enabled").toBool() || !railPage(o.value("page").toString())) continue;
      Item item;
      item.page = o.value("page").toString();
      item.svg = o.value("svg").toString();
      item.sound = o.value("sound").toString() == "tab" ? "tab" : "tap";
      for (Item &old : items)
        if (old.page == item.page) {
          item.handle = old.handle; old.handle = vr::k_ulOverlayHandleInvalid;
          item.shown = old.shown; item.armed = old.armed; item.laser = old.laser;
          item.hover=old.hover;item.pressedAt=old.pressedAt;
          if (old.svg == item.svg) item.drawn = old.drawn;
        }
      next.push_back(item);
    }
    for (Item &old : items) drop(old.handle);
    items = std::move(next);
    const auto index=[&](const QString &key){for(size_t i=0;i<items.size();++i)if(items[i].page==key)return int(i);return -1;};
    if(!carried.isEmpty()){const int i=index(carried);if(i>=0)grabItem=size_t(i);else{grab=Grab::None;dropSpot.reset();dropAllowed=false;}}
    if(!held.isEmpty()){const int i=index(held);if(i>=0)holdItem=size_t(i);else holding=Hold::None;}
    if (!wanted.isEmpty() && std::none_of(items.begin(), items.end(), [&](const Item &i) { return i.page == wanted; }))
      wanted.clear();
    if (!activePage.isEmpty() && std::none_of(items.begin(), items.end(), [&](const Item &i) { return i.page == activePage; }))
      activePage.clear();
  }
  // Settings changed: placed and sized again (the open module's page too).
  void apply() {
    cancelGrab();
    placedDevice = vr::k_unTrackedDeviceIndexInvalid; drawn = -1; shellDirty=true;
    if (!module.isEmpty()) resizePage = true;
  }
  void update() {
    if (!settings.on) { releaseAll(); return; }
    if (settings.frameworkButton) ensureButton();
    else { drop(handle); shown = false; buttonLaser = false; }
    if (handle == vr::k_ulOverlayHandleInvalid && settings.frameworkButton) return;
    if (!settings.locked) { ensureLock(); ensureHint(); ensureBodyGrip(); }
    else {
      // Locked, the Lock button, the hint and the body's handle are not wanted. They are made
      // again when the Bracer is unlocked.
      drop(lockButton); drop(hint); drop(bodyGrip);
      lockShown = lockLaser = lockHover = lockPlaced = false;
      hintShown = hintPlaced = false;
      bodyShown = bodyLaser = bodyArmed = false; bodyDrawn = false;
      lockDrawn = hintDrawn = -1;
    }
    vr::IVRSystem *system = vr::VRSystem();
    if (!system) return;
    const float dt = float(std::clamp<qint64>(clock.restart(), 0, 100));
    if (sinceDevices.elapsed() > 1000 || hand == vr::k_unTrackedDeviceIndexInvalid) {
      sinceDevices.restart();
      hand = system->GetTrackedDeviceIndexForControllerRole(settings.left ? vr::TrackedControllerRole_LeftHand
                                                                          : vr::TrackedControllerRole_RightHand);
      const auto next = system->GetTrackedDeviceIndexForControllerRole(settings.left ? vr::TrackedControllerRole_RightHand
                                                                                     : vr::TrackedControllerRole_LeftHand);
      if (next != other) { other = next; findTip(system); }
    }
    if (!settings.on) { expanded = false; wanted.clear(); activePage.clear(); }
    else if(!settings.frameworkButton)expanded=true;
    if (buzzPending && hand < vr::k_unMaxTrackedDeviceCount) {
      buzzPending = false;
      for (int pulse = 0; pulse < 3; ++pulse) system->TriggerHapticPulse(hand, 0, 3999);
    }
    bool show = false, auxShow = false, menuShow = false, hover = false, poseOk = false;
    vr::TrackedDevicePose_t poses[vr::k_unMaxTrackedDeviceCount]{};
    vr::HmdMatrix34_t wristPose{}, headPose{};
    V3 point;
    bool havePoint = false;touchTarget=-99;nearestTouchDistance=1e9f;liveNow=false;
    const vr::HmdMatrix34_t offset = buttonPose("framework");
    if (settings.on && hand < vr::k_unMaxTrackedDeviceCount) {
      // Placed again when the hand or the place changes (every frame while it is carried).
      if (placedDevice != hand || std::memcmp(&offset, &placedOffset, sizeof offset) != 0) {
        if (overlay->SetOverlayTransformTrackedDeviceRelative(handle, hand, &offset) == vr::VROverlayError_None) {
          if (placedDevice != hand) {
            for (Item &item : items) item.placed = false;
            panelPlaced = false;
          }
          placedDevice = hand; placedOffset = offset;
          overlay->SetOverlayWidthInMeters(handle, settings.size*settings.bracerScale);
        }
      }
      system->GetDeviceToAbsoluteTrackingPose(vr::TrackingUniverseStanding, 0, poses, vr::k_unMaxTrackedDeviceCount);
      const auto &wrist = poses[hand], &head = poses[vr::k_unTrackedDeviceIndex_Hmd];
      poseOk = placedDevice == hand && wrist.bPoseIsValid && wrist.bDeviceIsConnected && head.bPoseIsValid;
      // SteamVR's keyboard hiding the hands: the last places they were seen at.
      hidden = !poseOk && keyboardUp && lastSeen && placedDevice == hand;
      if (hidden != hiddenLogged) {
        hiddenLogged = hidden;
        log(hidden ? "Bracer: SteamVR's keyboard hides the hands; the Bracer stays as it was and takes the laser"
                   : "Bracer: the hands are seen again");
      }
      if (poseOk) { lastWrist = wrist.mDeviceToAbsoluteTracking; lastHead = head.mDeviceToAbsoluteTracking; lastSeen = true; }
      liveNow = poseOk;
      if (poseOk || hidden) {
        poseOk = true;
        wristPose = lastWrist; headPose = head.bPoseIsValid ? head.mDeviceToAbsoluteTracking : lastHead;
        const V3 centre = ::apply(wristPose, column(offset, 3));
        const V3 face = unit(::apply(wristPose, column(offset, 3) + column(offset, 2)) - centre);
        const float facing = dot(face, unit(column(headPose, 3) - centre));
        show = facing >= std::cos((settings.angle + (shown ? 4.0f : 0.0f)) * kPi / 180.0f);
        // Open, the panel stays up over a wider turn of the wrist, for reading.
        menuShow = (expanded || railT > 0) && facing >= std::cos(std::min(85.0f, settings.angle + 25.0f) * kPi / 180.0f);
        const Frame auxiliary=frame(true);
        const V3 auxFace=unit(::apply(wristPose,auxiliary.origin+auxiliary.face)-::apply(wristPose,auxiliary.origin));
        float auxFacing=dot(auxFace,unit(column(headPose,3)-centre));
        if(auxFacing<0){auxRailSign=-auxRailSign;auxFacing=-auxFacing;}
        auxShow=auxFacing>=std::cos((settings.angle+(auxShown?4.f:0.f))*kPi/180.f) && auxFacing>facing;
        auxShown=auxShow;
        menuShow=menuShow || ((expanded || railT>0) && auxFacing>=std::cos(std::min(85.f,settings.angle+25.f)*kPi/180.f));
        if (!hidden && other < vr::k_unMaxTrackedDeviceCount && poses[other].bPoseIsValid) {
          const auto &o = poses[other].mDeviceToAbsoluteTracking;
          // The other controller's tip (from SteamVR's model of it), else nearest its front 15 cm.
          if (haveTip) point = ::apply(o, tip);
          else {
            const V3 start = column(o, 3), forward = unit(column(o, 2) * -1.0f);
            point = start + forward * std::clamp(dot(centre - start, forward), 0.0f, 0.15f);
          }
          havePoint = true;
        }
        if(!havePoint)watchGrabTracking(false,uptime.elapsed());
        if(havePoint)pickTouch(wristPose,headPose,point);
        float depth = 1.0f, distance = 1.0f;
        if (show && settings.frameworkButton && havePoint) distance = discDistance(point, centre, face, settings.size*settings.bracerScale / 2, depth);
        const bool inReach = settings.frameworkButton && touchTarget==kTargetButton && depth > -0.03f && distance <= settings.touch;
        hover = depth > -0.03f && distance <= settings.touch + 0.03f;
        if (distance < 0.08f) closest = std::min(closest, distance);
        // Locked, a touch presses at once; unlocked, letting go presses and holding picks it up.
        // Picking up (unlocked) is by touch whatever Button Input is; pressing by touch needs it.
        if (grab != Grab::None || (settings.locked && !touchButtons())) armed = false;
        else if (armed && inReach && holding==Hold::None && sincePress.elapsed() > 400) {
          armed = false;
          if (settings.locked) pressButton(system, other, wristPose, headPose, tipText(distance));
          else { holding = Hold::Button; holdSince = uptime.elapsed(); }
        }
        if (holding == Hold::Button) {
          if (distance > settings.touch + 0.01f) {
            holding = Hold::None;
            if (touchButtons()) pressButton(system, other, wristPose, headPose, "tap");
          }
          else if (uptime.elapsed() - holdSince > 500) {
            holding = Hold::None; startGrab(system, Grab::Button, other, false, poses, wristPose, point);
          }
        }
        // A touch counts only once the other controller has been away from the showing button.
        if (!show) armed = false;
        else if (distance > settings.touch + 0.025f) {
          if (armed && !expanded && touchButtons() && closest < 0.08f && sinceMissLog.elapsed() > 1000) {
            sinceMissLog.restart();
            log(QString("Bracer button not pressed: the tip came within %1 cm (a press is within %2 cm)")
                .arg(closest * 100, 0, 'f', 1).arg(settings.touch * 100, 0, 'f', 1));
          }
          armed = true; closest = 1.0f;
        }
      }
    }
    // SteamVR's laser on the Bracer button, arm buttons and the panel's handle.
    std::vector<LaserHit> hits = drainLaser();
    if (poseOk) {
      if(expanded || railT>0)for(const auto &item:items)
        menuShow=menuShow || faceViewed(buttonFrame(item.page),wristPose,headPose,std::min(85.f,settings.angle+25.f));
      for (const LaserHit &hit : hits) laserHit(system, hit, poses, wristPose, headPose, point);

      // Carried, the button keeps showing whichever way it turns, and the menu with it.
      if (grab == Grab::Button || holding == Hold::Button) show = true;
      if (grab != Grab::None && (expanded || railT > 0)) menuShow = true;
    } else {
      dropSpot.reset();dropAllowed=false;
      // Tracking lost: a laser carry still ends when the trigger is let go.
      for (const LaserHit &hit : hits) if (hit.type == vr::VREvent_MouseButtonUp && grabByLaser) drop(system);
    }
    if (!poseOk) { show = false; menuShow = false; dropSpot.reset();dropAllowed=false;watchGrabTracking(false,uptime.elapsed()); }
    // Retracting by itself, if chosen in Settings → Bracer: out of view (past the panel's reading
    // angle, or untracked) for 1.5 s; or, with no module open, nothing touched or pressed for
    // `retractAfter` seconds.
    // A keyboard up counts as use: the Bracer never retracts (and takes the keyboard with it) under it.
    if (!expanded || grab != Grab::None || holding != Hold::None || !wanted.isEmpty() || railNear || keyboardUp) sinceActive.restart();
    if (!expanded || menuShow || keyboardUp) sinceViewed.restart();
    const bool canRetract=settings.frameworkButton && settings.locked && grab==Grab::None && holding==Hold::None;
    if(canRetract)retractIfIdle(sinceViewed.elapsed(),sinceActive.elapsed());
    // The rail follows the button out; it goes back in once the panel is down.
    step(railT, expanded || panelT > 0, dt);
    // A new module: the panel goes down first, then rises with the new page once it is drawn.
    if (!wanted.isEmpty() || !module.isEmpty() || panelT > 0) ensurePanel();
    if (wanted != module) {
      endTouch();
      if (panelT <= 0) {
        module = wanted; ready = false; resizePage = false;
        if (!module.isEmpty()) log("Bracer: " + module);
        if (openPage) openPage(module, settings.panelWidth, settings.panelHeight);
      }
    } else if (resizePage && !module.isEmpty()) {
      resizePage = false;
      if (openPage) openPage(module, settings.panelWidth, settings.panelHeight);
    }
    step(panelT, wanted == module && !module.isEmpty() && ready && railT >= 1, dt);
    const float railE = smooth(railT), panelE = smooth(panelT);
    // The arm's buttons, along the route down the arm.
    const Frame f = panelFrame();
    const bool railShow = poseOk && railT > 0.001f && settings.on;
    if (railShow) ensureRail();
    railNear = false;
    for (size_t i = 0; i < items.size(); ++i) {
      Item &item = items[i];
      if (item.handle == vr::k_ulOverlayHandleInvalid) continue;
      // The arm's buttons follow the Bracer button's own viewing angle (the panel, for reading,
      // stays up over a wider turn: `menuShow`).
      const Frame f=buttonFrame(item.page,railE);
      const V3 worldCentre=poseOk?::apply(wristPose,f.origin):V3{};
      const V3 worldFace=poseOk?unit(::apply(wristPose,f.origin+f.face)-worldCentre):V3{};
      const bool facing=poseOk && dot(worldFace,unit(column(headPose,3)-worldCentre))>=std::cos(std::min(85.f,settings.angle+10.f)*kPi/180.f);
      const bool visible = railShow && facing;
      if (visible) {
        // Out from under the button, all together, the farthest moving fastest.
        const V3 c = f.origin + f.face * (kLift*settings.bracerScale);
        const vr::HmdMatrix34_t m = fromAxes(f.across, f.up, f.face, c);
        const float width = settings.railSize * settings.bracerScale * (0.4f + 0.6f * railE);
        if (!item.placed || std::memcmp(&m, &item.pose, sizeof m) != 0 || width != item.width) {
          overlay->SetOverlayTransformTrackedDeviceRelative(item.handle, hand, &m);
          overlay->SetOverlayWidthInMeters(item.handle, width);
          item.pose = m; item.width = width; item.placed = true;
        }
        // Pressed: its module opens (or, open, goes down).
        float depth = 1.0f, distance = 1.0f;
        const bool live = railT >= 1 && havePoint;
        if (live) {
          const V3 centre = ::apply(wristPose, c);
          const V3 face = unit(::apply(wristPose, c + f.face) - centre);
          distance = discDistance(point, centre, face, settings.railSize*settings.bracerScale / 2, depth);
        }
        const bool reach = live && touchTarget==int(i) && depth > -0.03f && distance <= settings.touch;
        item.hover = live && depth > -0.03f && distance <= settings.touch + 0.03f;
        if (live && depth > -0.03f && touchButtons()) railClosest = std::min(railClosest, distance);
        if (grab != Grab::None || (settings.locked && !touchButtons())) item.armed = false;
        else if (item.armed && reach && holding==Hold::None && uptime.elapsed() - item.pressedAt > 400) {
          item.armed = false;
          if (settings.locked) pressItem(system, i, other, tipText(distance));
          else { holding = Hold::Item; holdItem = i; holdSince = uptime.elapsed(); }
        }
        if (holding == Hold::Item && holdItem == i) {
          // Unlocked: letting go presses; holding swings the arm's buttons round the button.
          if (!live || distance > settings.touch + 0.01f) {
            holding = Hold::None;
            if (touchButtons()) pressItem(system, i, other, "tap");
          }
          else if (uptime.elapsed() - holdSince > 500) {
            holding = Hold::None; grabItem = i; startGrab(system, Grab::Rail, other, false, poses, wristPose, point);
          }
        }
        if (!live) item.armed = false;
        else if (distance > settings.touch + 0.025f) item.armed = true;
        else railNear = true;
      } else {
        item.armed = false; item.hover = false;
        if(holding==Hold::Item && holdItem==i)holding=Hold::None;
      }
      const QString active = activePage.isEmpty() ? wanted : activePage;
      const bool isActive = item.page=="bracer_lock"?!settings.locked:item.page == active && !wanted.isEmpty();
      const int look = (!item.armed && uptime.elapsed() - item.pressedAt < 300) ? 3
                       : item.hover ? 1 : isActive ? 2 : 0;
      if (visible && look != item.drawn) drawItem(item, look);
      if (visible != item.shown) {
        if (visible) overlay->ShowOverlay(item.handle); else overlay->HideOverlay(item.handle);
        item.shown = visible;
      }
    }
    // A touch on the arm's buttons that came close without pressing, once the tip is away again.
    if (!railNear) {
      if (!railPressed && railClosest < 0.06f && uptime.elapsed() - railMissLogged > 1000) {
        railMissLogged = uptime.elapsed();
        log(QString("Arm button not pressed: the tip came within %1 cm (a press is within %2 cm)")
            .arg(railClosest * 100, 0, 'f', 1).arg(settings.touch * 100, 0, 'f', 1));
      }
      railClosest = 1.0f; railPressed = false;
    }
    // The module panel: up out of the arm.
    const bool panelShow = panel != vr::k_ulOverlayHandleInvalid && !module.isEmpty() && ready && panelT > 0.001f &&
                           railShow && poseOk && faceViewed(f,wristPose,headPose,85.f);
    if (panelShow) {
      const float w = settings.panelWidth, h = settings.panelHeight * panelE;
      const vr::HmdMatrix34_t m = armPanel(f, h);
      const vr::VRTextureBounds_t bounds{0.0f, 0.0f, 1.0f, std::max(0.001f, panelE)};
      if (!panelPlaced || std::memcmp(&m, &panelPose, sizeof m) != 0 || panelBound != panelE) {
        overlay->SetOverlayTransformTrackedDeviceRelative(panel, hand, &m);
        overlay->SetOverlayWidthInMeters(panel, w);
        overlay->SetOverlayTextureBounds(panel, &bounds);
        panelPose = m; panelBound = panelE; panelPlaced = true;
      }
      // Touch, once it is all the way up (not while something is being moved).
      if (panelT >= 1 && havePoint && nearestTouchDistance>settings.touch && settings.panelInput != WristSettings::Laser && grab == Grab::None &&
          holding != Hold::Grip)
        touchPanel(system, compose(wristPose, m), w, h, point);
      else endTouch();
    } else {
      endTouch();
    }
    // Unlocked, a tab on top of the panel with the panels' usual handle: hold it to move the panel.
    if (panelShow && (!settings.locked || grab == Grab::Panel)) ensureGrip();
    const bool gripShow = grip != vr::k_ulOverlayHandleInvalid && panelShow && panelT >= 1 &&
                          (!settings.locked || grab == Grab::Panel);
    if (gripShow) {
      const vr::HmdMatrix34_t pm = armPanel(f, settings.panelHeight);
      const V3 x = column(pm, 0), y = column(pm, 1), z = column(pm, 2);
      const vr::HmdMatrix34_t gm = fromAxes(x, y, z, column(pm, 3) + y * (settings.panelHeight / 2 + kGripH / 2 - 0.0005f));
      if (!gripPlaced || std::memcmp(&gm, &gripPose, sizeof gm) != 0) {
        overlay->SetOverlayTransformTrackedDeviceRelative(grip, hand, &gm);
        gripPose = gm; gripPlaced = true;
      }
      gripHover = false;
      if (havePoint && grab == Grab::None) {
        const vr::HmdMatrix34_t world = compose(wristPose, gm);
        const V3 rel = point - column(world, 3);
        const float lx = dot(rel, column(world, 0)), ly = dot(rel, column(world, 1)), lz = dot(rel, column(world, 2));
        const bool inside = std::abs(lx) <= kGripW / 2 + 0.012f && std::abs(ly) <= kGripH / 2 + 0.012f;
        const bool contact = inside && lz >= -0.03f && lz <= settings.touch;
        const bool held = inside && lz >= -0.05f && lz <= settings.touch + 0.01f;
        gripHover = inside && lz >= -0.03f && lz <= settings.touch + 0.03f;
        if (holding == Hold::Grip) {
          if (!held) holding = Hold::None;
          else if (uptime.elapsed() - holdSince > 500) {
            holding = Hold::None; startGrab(system, Grab::Panel, other, false, poses, wristPose, point);
          }
        } else if (gripArmed && contact && holding == Hold::None) {
          gripArmed = false; holding = Hold::Grip; holdSince = uptime.elapsed();
          system->TriggerHapticPulse(other, 0, 1000);
        } else if (!gripHover) {
          gripArmed = true;
        }
      }
      const int look = grab == Grab::Panel || holding == Hold::Grip ? 2 : gripHover ? 1 : 0;
      if (look != gripDrawn) drawGrip(look);
    } else {
      if (holding == Hold::Grip) holding = Hold::None;
      gripArmed = false;
    }
    if (gripShow != gripShown) {
      if (gripShow) overlay->ShowOverlay(grip); else overlay->HideOverlay(grip);
      gripShown = gripShow;
    }
    // Unlocked: a Lock button beside the Bracer button, and a card under the arm saying how to
    // move things; the button and arm buttons wear a dashed ring (see picture).
    if (settings.locked != drawnLocked) {
      drawnLocked = settings.locked; drawn = -1; shellDirty = true;
      for (Item &item : items) item.drawn = -1;
    }
    const bool arranging = settings.on && !settings.locked && poseOk;
    const Frame g = handleFrame();
    const bool lockShow = arranging && lockButton != vr::k_ulOverlayHandleInvalid;
    lockHover = false;
    if (lockShow) {
      const V3 c = g.origin + g.up*(.014f*settings.bracerScale+.012f+kLockH/2);
      const vr::HmdMatrix34_t lm = fromAxes(g.across, g.up, g.face, c);
      if (!lockPlaced || std::memcmp(&lm, &lockPose, sizeof lm) != 0) {
        overlay->SetOverlayTransformTrackedDeviceRelative(lockButton, hand, &lm);
        lockPose = lm; lockPlaced = true;
      }
      if (havePoint && holding == Hold::None) {
        const vr::HmdMatrix34_t world = compose(wristPose, lm);
        const V3 rel = point - column(world, 3);
        const float lx = dot(rel, column(world, 0)), ly = dot(rel, column(world, 1)), lz = dot(rel, column(world, 2));
        const bool inside = std::abs(lx) <= kLockW / 2 + 0.008f && std::abs(ly) <= kLockH / 2 + 0.008f;
        lockHover = inside && lz >= -0.03f && lz <= settings.touch + 0.03f;
        if (lockArmed && inside && lz >= -0.03f && lz <= settings.touch) { lockArmed = false; lock(system, other); }
        else if (!lockHover) lockArmed = true;
      }
      if ((lockHover ? 1 : 0) != lockDrawn) drawLock(lockHover ? 1 : 0);
    } else {
      lockArmed = false;
    }
    if (lockShow != lockShown) {
      if (lockShow) overlay->ShowOverlay(lockButton); else overlay->HideOverlay(lockButton);
      lockShown = lockShow;
    }
    const bool hintShow = arranging && settings.handleGuide && hint != vr::k_ulOverlayHandleInvalid;
    if (hintShow) {
      const float below=.014f*settings.bracerScale+.015f+kHintW*kHintRows/1280.f;
      const vr::HmdMatrix34_t hm = fromAxes(g.across, g.up, g.face, g.origin-g.up*below);
      if (!hintPlaced || std::memcmp(&hm, &hintPose, sizeof hm) != 0) {
        overlay->SetOverlayTransformTrackedDeviceRelative(hint, hand, &hm);
        hintPose = hm; hintPlaced = true;
      }
      const int look = settings.buttonInput != WristSettings::Touch ? 1 : 0;
      if (look != hintDrawn) drawHint(look);
    }
    if (hintShow != hintShown) {
      if (hintShow) overlay->ShowOverlay(hint); else overlay->HideOverlay(hint);
      hintShown = hintShow;
    }
    // Something carried follows the hand that holds it.
    if (poseOk && grab != Grab::None) carry(system, poses, wristPose, point);
    syncLaser();
    // SteamVR's laser on the panel (a setting), once it is all the way up. The laser itself comes
    // on only while it is aimed at (LaserGate), so the game keeps its input otherwise.
    const bool laser = panelShow && panelT >= 1 && (settings.panelInput != WristSettings::Touch || hidden);
    if (laser != laserOn) {
      overlay->SetOverlayInputMethod(panel, laser ? vr::VROverlayInputMethod_Mouse : vr::VROverlayInputMethod_None);
      laserOn = laser;
    }
    if (panelShow != panelShown) {
      if (panelShow) overlay->ShowOverlay(panel); else overlay->HideOverlay(panel);
      panelShown = panelShow;
    }
    show=show && settings.frameworkButton;
    updateCuff(poseOk,wristPose,headPose,havePoint,point,poses,system);
    const int look = !show ? 0 : (!armed && sincePress.elapsed() < 300) ? 3 : hover ? 2 : expanded ? 4 : 1;
    if (show && look != drawn) draw(look);
    if (show != shown) {
      if (show) overlay->ShowOverlay(handle); else overlay->HideOverlay(handle);
      shown = show;
    }
    // Closed for a while: its surfaces go, freeing their overlay slots. Opening the Bracer makes
    // them again.
    if (wanted.isEmpty() && module.isEmpty() && panelT <= 0.001f &&
        grab == Grab::None && holding == Hold::None) {
      if (!panelHidden.isValid()) panelHidden.start();
      else if (panelHidden.elapsed() > 10000) releasePanel();
    } else panelHidden.invalidate();
    if (!expanded && railT <= 0.001f && panelT <= 0.001f &&
        grab == Grab::None && holding == Hold::None) {
      if (!railHidden.isValid()) railHidden.start();
      else if (railHidden.elapsed() > 10000) releaseRail();
    } else railHidden.invalidate();
    if (report) {
      // `module`: the one asked for (shown on the panel once the wrist turns up: `panel`).
      const QJsonObject now{{"on", settings.on}, {"tracked", poseOk}, {"shown", shown}, {"open", expanded},
                            {"module", wanted}, {"panel", panelShown}};
      if (now != reported) { reported = now; report(now); }
    }
  }

 private:
  void retractIfIdle(qint64 unseen,qint64 idle){
    if(!expanded || !settings.frameworkButton || !settings.locked || grab!=Grab::None || holding!=Hold::None)return;
    if((settings.retractAway && unseen>1500) || (settings.retractAfter>0 && idle>qint64(settings.retractAfter*1000.f))){
      expanded=false;wanted.clear();activePage.clear();endTouch();log("Bracer retracted (out of view or idle)");
    }
  }
  QJsonObject reported;
  bool buzzPending = false;
  struct Item {
    QString page, svg, sound = "tap";
    vr::VROverlayHandle_t handle = vr::k_ulOverlayHandleInvalid;
    vr::HmdMatrix34_t pose{};
    float width = 0;
    bool placed = false, shown = false, armed = false, hover = false, laser = false;
    int drawn = -1;
    qint64 pressedAt = -100000;  // on the menu's `uptime` (ms)
  };
  // The arm's layout in the controller's space: from the button (`origin`, `face`), `down` the
  // arm; `up` and `across` keep the module buttons and panel upright for reading.
  struct Frame {
    V3 origin, face, down, up, across;
    float first = 0, spacing = 0;
    int count = 0;
    float slot(size_t i) const { return first + spacing * float(i); }
  };
  Frame frame(bool auxiliary=false) const {
    const vr::HmdMatrix34_t b = settings.offset();
    Frame f;
    f.origin = column(b, 3); f.face = column(b, 2); f.down = settings.railDirection();
    if(auxiliary)f.face=unit(cross(f.down,f.face))*(settings.mirror()*auxRailSign);
    f.up = unit(cross(f.face, f.down));
    f.across = cross(f.up, f.face);
    f.spacing = std::max(settings.railStep, settings.railSize * 1.05f);
    f.first = settings.size / 2 + f.spacing - settings.railSize / 2;
    f.count = auxiliary?1:int(std::count_if(items.begin(),items.end(),[](const Item &item){return item.page!="accessibility";}));
    return f;
  }
  std::string key(const QString &suffix) const {return (QString("com.framework.wrist")+(id=="secondary"?".secondary":"")+suffix+(testMode()?".test":"")).toStdString();}
  Frame cuffFrame() const {
    Frame f=frame();const float scale=settings.bracerScale;
    f.origin=column(settings.offset(),3)-f.face*(settings.bracerRadius*scale)-f.down*(settings.size*.5f*scale);
    return f;
  }
  V3 fromCuff(bracer::Vec p) const {const auto f=cuffFrame();const V3 circum=unit(cross(f.face,f.down));return f.origin+circum*float(p.x)+f.down*float(p.y)+f.face*float(p.z);}
  bracer::Vec toCuff(V3 p) const {const auto f=cuffFrame();const auto d=p-f.origin;return {dot(d,unit(cross(f.face,f.down))),dot(d,f.down),dot(d,f.face)};}
  Frame spotFrame(bracer::Spot spot) const {
    Frame f=frame();const auto n=bracer::normal(spot.face);const V3 circum=unit(cross(f.face,f.down));
    f.origin=fromCuff(bracer::position(spot,settings.shape()));const V3 radial=unit(circum*float(n.x)+f.face*float(n.z));
    const float slope=settings.bracerFlare/settings.bracerLength;
    f.face=unit(radial-f.down*slope);f.down=unit(f.down+radial*slope);
    f.up=unit(cross(f.face,f.down));f.across=cross(f.up,f.face);return f;
  }
  Frame buttonFrame(const QString &name,float reveal=1) const {
    auto spot=settings.spot(name);spot.along*=std::clamp(reveal,0.f,1.f);
    auto f=spotFrame(spot);turnAxes(f.across,f.up,settings.rotation(name));return f;
  }
  // Every module opens in the same place: from the FrameWork button, wherever the wearer has put
  // the panel (panelX..panelRoll), not beside whichever arm button opened it.
  Frame panelFrame()const{return spotFrame(settings.spot("framework"));}
  // The four-arrow handle: standing out from its rail and fixed to it, so it looks the same from
  // every view and turns only as the arm does. Its Lock button and guide go with it.
  Frame handleFrame()const{
    auto f=spotFrame({settings.handleRail(),settings.handleAlong*settings.bracerLength,0});
    f.origin=f.origin+f.face*(settings.handleOffset*settings.bracerScale);
    turnAxes(f.across,f.up,settings.handleRotation);return f;
  }
  // Just off the cuff's face (as the arm's buttons are): in the face's own plane, the two fight
  // over which is in front and the button shows the cuff through it in dark bars.
  vr::HmdMatrix34_t buttonPose(const QString &name) const {
    const auto f=buttonFrame(name);return fromAxes(f.across,f.up,f.face,f.origin+f.face*(kLift*settings.bracerScale));
  }
  static constexpr float kLift=.002f;
  static bool faceViewed(const Frame &f,const vr::HmdMatrix34_t &wrist,const vr::HmdMatrix34_t &head,float angle){
    const auto at=::apply(wrist,f.origin),normal=unit(::apply(wrist,f.origin+f.face)-at);
    return dot(normal,unit(column(head,3)-at))>=std::cos(angle*kPi/180.f);
  }
  std::vector<bracer::Button> occupied(const QString &except) const {
    std::vector<bracer::Button> out;
    if(settings.frameworkButton && except!="framework")out.push_back({settings.spot("framework"),settings.size});
    for(const auto &page:settings.rail)if(page!=except)out.push_back({settings.spot(page),settings.railSize});
    return out;
  }
  int touchTarget=-99;float nearestTouchDistance=1e9f;
  void pickTouch(const vr::HmdMatrix34_t &wrist,const vr::HmdMatrix34_t &head,V3 point){
    auto test=[&](const Frame &f,float radius,int target){
      if(!faceViewed(f,wrist,head,std::min(85.f,settings.angle+10.f)))return;
      const V3 centre=::apply(wrist,f.origin),normal=unit(::apply(wrist,f.origin+f.face)-centre);
      float depth=1;const float distance=discDistance(point,centre,normal,radius,depth);
      if(depth>-.03f && distance<nearestTouchDistance){nearestTouchDistance=distance;touchTarget=target;}
    };
    if(settings.frameworkButton)test(buttonFrame("framework"),settings.size*settings.bracerScale/2,kTargetButton);
    if(railT>=1)for(size_t i=0;i<items.size();++i)test(buttonFrame(items[i].page),settings.railSize*settings.bracerScale/2,int(i));
    if(!settings.locked)test(handleFrame(),.014f*settings.bracerScale,kTargetBody);
  }
  std::array<vr::VROverlayHandle_t,8> shell{};
  struct ShellPlacement{vr::HmdMatrix34_t pose{};vr::TrackedDeviceIndex_t device=vr::k_unTrackedDeviceIndexInvalid;float width=0;bool placed=false,shown=false;};
  std::array<ShellPlacement,8> shellPlacement{};
  void showShell(int side,bool visible){
    auto &state=shellPlacement[side];if(!shell[side] || state.shown==visible)return;
    if(visible)overlay->ShowOverlay(shell[side]);else overlay->HideOverlay(shell[side]);state.shown=visible;
  }
  vr::VROverlayHandle_t landing=0,bodyGrip=0;
  bool shellDirty=true,bodyShown=false,bodyLaser=false,bodyArmed=false,bodyDrawn=false;
  int landingLook=-1;
  std::optional<bracer::Spot> dropSpot;
  bool dropAllowed=false;
  QElapsedTimer shellHidden, panelHidden, railHidden;
  void releaseShells(){
    for(auto &h:shell)drop(h);
    for(auto &state:shellPlacement){state.shown=false;state.placed=false;}
    drop(bodyGrip);drop(landing);
    bodyShown=false;bodyLaser=false;bodyDrawn=false;landingLook=-1;
    shellDirty=true;shellHidden.invalidate();
  }
  void releasePanel(){
    drop(panel);drop(grip);drop(tipMark);
    panelShown=laserOn=panelPlaced=false;
    gripShown=gripLaser=gripArmed=gripHover=gripPlaced=false;
    tipMarkShown=false;gripDrawn=tipMarkDrawn=-1;panelHidden.invalidate();
  }
  void releaseRail(){
    for(Item &item:items){
      drop(item.handle);
      item.shown=false;item.laser=false;item.armed=false;
      item.placed=false;item.hover=false;item.drawn=-1;
    }
    railHidden.invalidate();
  }
  void updateCuff(bool valid,const vr::HmdMatrix34_t &wrist,const vr::HmdMatrix34_t &head,bool havePoint,V3 point,
                  const vr::TrackedDevicePose_t *poses,vr::IVRSystem *system){
    if(!settings.on || !valid){
      for(int side=0;side<8;++side)showShell(side,false);
      if(landing)overlay->HideOverlay(landing);
      if(bodyGrip)overlay->HideOverlay(bodyGrip);
      bodyShown=false;
      if(!settings.on) releaseShells();
      else if(!shellHidden.isValid()) shellHidden.start();
      else if(shellHidden.elapsed()>10000) releaseShells();
      return;
    }
    const bool wantShell=expanded || !settings.locked || panelT>0;
    if(!wantShell){
      for(int side=0;side<8;++side)showShell(side,false);
      if(landing)overlay->HideOverlay(landing);
      if(bodyGrip)overlay->HideOverlay(bodyGrip);
      bodyShown=false;
      if(!shellHidden.isValid()) shellHidden.start();
      else if(shellHidden.elapsed()>10000) releaseShells();
      return;
    }
    shellHidden.invalidate();
    const auto shape=settings.shape();
    const float w=float(2*bracer::radiusAt(shape,shape.length)*std::tan(bracer::pi/8)*shape.scale);
    const float h=std::hypot(settings.bracerLength,settings.bracerFlare)*settings.bracerScale;
    for(int side=0;side<8;++side){
      if(!shell[side]){shell[side]=make(key(".cuff."+QString::number(side)).c_str(),"FrameWork octagonal cuff",7);shellDirty=true;}
      if(!shell[side])continue;
      if(shellDirty){
        QImage image(128,std::max(16,int(std::lround(128*h/w))),QImage::Format_RGBA8888_Premultiplied);image.fill(Qt::transparent);
        QPainter painter(&image);painter.setRenderHint(QPainter::Antialiasing);QColor fill=colors[1];fill.setAlphaF(settings.shellOpacity);
        QColor edge=colors[1];edge.setAlphaF(std::min(.65f,settings.locked?settings.shellOpacity*3:settings.shellOpacity+.35f));
        const double inset=64*(1-settings.bracerRadius/(settings.bracerRadius+settings.bracerFlare));
        painter.setBrush(fill);painter.setPen(QPen(edge,2));
        painter.drawPolygon(QPolygonF{QPointF(inset+1,1),QPointF(127-inset,1),QPointF(127,image.height()-1),QPointF(1,image.height()-1)});
        painter.end();upload(shell[side],image,w);
      }
      const Frame f=spotFrame({side,settings.bracerLength/2,0});
      const auto pose=fromAxes(unit(cross(f.face,f.down)),f.down*-1.f,f.face,f.origin);
      auto &state=shellPlacement[side];
      // These transforms are relative to the tracked controller. SteamVR moves
      // them with the arm; unchanged geometry needs no per-frame IPC updates.
      if(!state.placed || state.device!=hand || std::memcmp(&state.pose,&pose,sizeof(pose))){
        overlay->SetOverlayTransformTrackedDeviceRelative(shell[side],hand,&pose);state.pose=pose;state.device=hand;
      }
      if(!state.placed || state.width!=w){overlay->SetOverlayWidthInMeters(shell[side],w);state.width=w;}
      state.placed=true;showShell(side,true);
    }
    if(!settings.locked){ensureBodyGrip();bodyShown=bodyGrip!=vr::k_ulOverlayHandleInvalid;}
    else bodyShown=false;
    if(bodyShown){
      const Frame f=handleFrame();
      const auto pose=fromAxes(f.across,f.up,f.face,f.origin);
      if(shellDirty || !bodyDrawn)drawBodyGrip();
      overlay->SetOverlayTransformTrackedDeviceRelative(bodyGrip,hand,&pose);
      float depth=1,distance=1;if(havePoint)distance=discDistance(point,::apply(wrist,f.origin),unit(::apply(wrist,f.origin+f.face)-::apply(wrist,f.origin)),.014f*settings.bracerScale,depth);
      const bool near=touchTarget==kTargetBody && depth>-.03f && distance<=settings.touch;
      if(!near)bodyArmed=true;
      if(bodyArmed && near && holding==Hold::None && grab==Grab::None){bodyArmed=false;holding=Hold::Body;holdSince=uptime.elapsed();}
      if(holding==Hold::Body){if(!near)holding=Hold::None;else if(uptime.elapsed()-holdSince>500){holding=Hold::None;startGrab(system, Grab::Apparatus,other,false,poses,wrist,point);}}
      overlay->ShowOverlay(bodyGrip);
    }else if(bodyGrip)overlay->HideOverlay(bodyGrip);
    shellDirty=false;
    if((grab==Grab::Rail || grab==Grab::Button) && dropSpot){
      if(!landing)landing=make(key(".landing").c_str(),"Bracer button landing",11);
      const int look=dropAllowed?1:0;
      if(landing && landingLook!=look){landingLook=look;QImage image(128,128,QImage::Format_RGBA8888_Premultiplied);image.fill(Qt::transparent);QPainter p(&image);const QColor color=look?QColor("#5aeba4"):QColor("#ff7878");QColor fill=color;fill.setAlpha(35);p.setBrush(fill);p.setPen(QPen(color,7));p.drawRoundedRect(5,5,118,118,20,20);p.end();upload(landing,image,.03f);}
      const Frame f=spotFrame(*dropSpot);const auto pose=fromAxes(f.across,f.up,f.face,f.origin+f.face*.003f);
      overlay->SetOverlayTransformTrackedDeviceRelative(landing,hand,&pose);overlay->SetOverlayWidthInMeters(landing,(grab==Grab::Button?settings.size:settings.railSize)*settings.bracerScale);overlay->ShowOverlay(landing);
    }else if(landing){overlay->HideOverlay(landing);drop(landing);landingLook=-1;}
  }
  // The panel standing on the arm's buttons, `h` metres of it showing.
  // Where the panel's foot is measured from: beside the middle of the arm's buttons.
  V3 panelBase(const Frame &f) const {
    return f.origin + f.up*(settings.railSize*settings.bracerScale/2);
  }
  // The handle's picture: four arrows on a tile. Drawn whenever it is about to show without one.
  void drawBodyGrip(){
    QImage image(128,128,QImage::Format_RGBA8888_Premultiplied);image.fill(Qt::transparent);
    QPainter p(&image);p.setRenderHint(QPainter::Antialiasing);p.scale(128/96.,128/96.);
    p.setPen(QPen(colors[1],5,Qt::SolidLine,Qt::RoundCap,Qt::RoundJoin));p.setBrush(colors[0]);p.drawRoundedRect(3,3,90,90,15,15);
    p.drawLine(22,48,74,48);p.drawLine(48,22,48,74);p.drawLine(22,48,32,38);p.drawLine(22,48,32,58);p.drawLine(74,48,64,38);
    p.drawLine(74,48,64,58);p.drawLine(48,22,38,32);p.drawLine(48,22,58,32);p.drawLine(48,74,38,64);p.drawLine(48,74,58,64);p.end();
    upload(bodyGrip,image,.028f*settings.bracerScale);bodyDrawn=true;
  }
  vr::HmdMatrix34_t armPanel(const Frame &f, float h) const {
    const V3 foot = panelBase(f) + f.across * settings.panelX + f.up * settings.panelY + f.face * settings.panelZ;
    V3 x = f.across, y = f.up, z = f.face;
    turnAxes(y, z, settings.panelTilt);   // about its foot: leans towards or away from the wearer
    turnAxes(z, x, settings.panelTurn);   // about its upright: turns left or right
    turnAxes(x, y, settings.panelRoll);   // about its face
    return fromAxes(x, y, z, foot + y * (h / 2));
  }
  // SteamVR's keyboard on the arm: placed as the panel is, from the same spot, with its own offsets.
  struct KeyboardPlace { float x = 0, y = 0, z = 0, tilt = 0, turn = 0, roll = 0; };
  vr::HmdMatrix34_t armKeyboard(const Frame &f) const {
    return armKeyboardAt(f, {settings.keyboardX, settings.keyboardY, settings.keyboardZ,
                             settings.keyboardTilt, settings.keyboardTurn, settings.keyboardRoll});
  }
  vr::HmdMatrix34_t armKeyboardAt(const Frame &f, const KeyboardPlace &p) const {
    const V3 foot = panelBase(f) + f.across * p.x + f.up * p.y + f.face * p.z;
    V3 x = f.across, y = f.up, z = f.face;
    turnAxes(y, z, p.tilt);
    turnAxes(z, x, p.turn);
    turnAxes(x, y, p.roll);
    return fromAxes(x, y, z, foot + y * (settings.keyboardWidth * keyboardAspect / 2));
  }
  // The keyboard's place on the arm for a pose `local` to the hand, within its limits.
  KeyboardPlace keyboardPlace(const vr::HmdMatrix34_t &local) const {
    const Frame f = panelFrame();
    const V3 y = column(local, 1);
    float a, b, c;
    axesToTurns(column(local, 0), y, column(local, 2), f.across, f.up, f.face, a, b, c);
    KeyboardPlace p;
    // Any turn (axesToTurns gives turn within ±90°, tilt and roll all the way round).
    p.tilt = wrapDegrees(a); p.turn = std::clamp(b, -90.0f, 90.0f); p.roll = wrapDegrees(c);
    const V3 foot = column(local, 3) - y * (settings.keyboardWidth * keyboardAspect / 2) - panelBase(f);
    p.x = std::clamp(dot(foot, f.across), -0.60f, 0.60f);
    p.y = std::clamp(dot(foot, f.up), -0.60f, 0.60f);
    p.z = std::clamp(dot(foot, f.face), -0.40f, 0.50f);
    return p;
  }
  void step(float &t, bool up, float dt) const {
    if (settings.anim <= 0) { t = up ? 1.0f : 0.0f; return; }
    t = std::clamp(t + (up ? dt : -dt) / settings.anim, 0.0f, 1.0f);
  }
  // Distance from `point` to a disc (its nearest point); `depth`: how far in front of its face.
  static float discDistance(V3 point, V3 centre, V3 face, float radius, float &depth) {
    const V3 rel = point - centre;
    depth = dot(rel, face);
    const float across = std::max(0.0f, length(rel - face * depth) - radius);
    return std::sqrt(depth * depth + across * across);
  }
  // Touching the panel: a short touch is a tap and moving while touching scrolls the page under
  // it, unless what was touched is dragged (a slider, a colour, something being rearranged: the
  // page says, touchIsDrag), which is pressed and dragged. Nearby, the tip hovers, and a mark on
  // the panel shows where the tip is (in a game the panel is drawn over the game's controllers,
  // so the tip cannot be seen once it is at the panel). The tip may go well through the panel and
  // still be touching: it cannot be seen there either.
  void touchPanel(vr::IVRSystem *system, const vr::HmdMatrix34_t &world, float w, float h, V3 point) {
    if (!pointer || h <= 0) return;
    const V3 x = unit(column(world, 0)), y = unit(column(world, 1)), z = unit(column(world, 2));
    const V3 rel = point - column(world, 3);
    const float lx = dot(rel, x), ly = dot(rel, y), lz = dot(rel, z);
    const bool inside = std::abs(lx) <= w / 2 && std::abs(ly) <= h / 2;
    const QPointF uv(lx / w + 0.5, 0.5 - ly / h);
    const bool contact = inside && lz >= -0.03f && lz <= settings.touch;
    const bool held = inside && lz >= -kThrough && lz <= settings.touch + 0.008f;  // let go a little farther out
    const bool near = inside && lz >= -0.03f && lz <= settings.touch + 0.04f;
    placeTipMark(world, lx, ly, lz, near || (touch != Touch::None && held));
    switch (touch) {
      case Touch::None:
        if (contact) {
          touch = Touch::Touching; touchStart = touchLast = uv; touchSince.restart(); touchDrag = -1;
          pointer(Hover, uv, {}); hovering = true;
          if (touchStarted) touchStarted(uv);
          system->TriggerHapticPulse(other, 0, 1000);
        } else if (near) {
          if (sinceHover.elapsed() >= 33) { sinceHover.restart(); pointer(Hover, uv, {}); hovering = true; }
        } else if (hovering) {
          pointer(Leave, uv, {}); hovering = false;
        }
        break;
      case Touch::Touching: {
        const QPointF moved = uv - touchStart;
        if (!held) {
          pointer(Click, touchStart, {}); touch = Touch::None;
          system->TriggerHapticPulse(other, 0, 2500);
        } else if (touchDrag == 1 || (touchDrag < 0 && touchSince.elapsed() > 500)) {
          // Something dragged (or no answer from the page): pressed where it was touched, then dragged.
          touch = Touch::Pressed; pointer(Press, touchStart, {}); touchLast = touchStart;
          system->TriggerHapticPulse(other, 0, 2500);
        } else if (std::hypot(moved.x() * w, moved.y() * h) > 0.006) {
          touch = Touch::Scrolling; pointer(Scroll, uv, uv - touchStart); touchLast = uv;
        }
        break;
      }
      case Touch::Scrolling:
        if (!held) { touch = Touch::None; break; }
        if (uv != touchLast) { pointer(Scroll, uv, uv - touchLast); touchLast = uv; }
        break;
      case Touch::Pressed:
        if (!held) { pointer(Release, touchLast, {}); touch = Touch::None; break; }
        if (uv != touchLast && sinceHover.elapsed() >= 33) { sinceHover.restart(); pointer(Drag, uv, {}); touchLast = uv; }
        break;
    }
  }
  void endTouch() {
    showTipMark(false);
    if (!pointer) return;
    if (touch == Touch::Pressed) pointer(Release, touchLast, {});
    if (touch != Touch::None || hovering) pointer(Leave, touchLast, {});
    touch = Touch::None; hovering = false;
  }
  vr::VROverlayHandle_t make(const char *key, const std::string &name, uint32_t order) {
    vr::VROverlayHandle_t h = vr::k_ulOverlayHandleInvalid;
    if (overlay->CreateOverlay(key, name.c_str(), &h) != vr::VROverlayError_None) return vr::k_ulOverlayHandleInvalid;
    overlay->SetOverlayFlag(h, vr::VROverlayFlags_IsPremultiplied, true);
    overlay->SetOverlayFlag(h, vr::VROverlayFlags_VisibleInDashboard, true);
    overlay->SetOverlaySortOrder(h, order);
    return h;
  }
  // A surface is made when it is first wanted, and let go when it is not: a hidden overlay still
  // takes one of SteamVR's overlay slots.
  void drop(vr::VROverlayHandle_t &h) {
    if (h == vr::k_ulOverlayHandleInvalid) return;
    overlay->HideOverlay(h);
    overlay->DestroyOverlay(h);
    h = vr::k_ulOverlayHandleInvalid;
  }
  void ensureButton() {
    if (handle == vr::k_ulOverlayHandleInvalid) handle = make(key("").c_str(), "FrameWork Bracer Button", 10);
  }
  void ensurePanel() {
    if (panel == vr::k_ulOverlayHandleInvalid) {
      panel = make(key(".panel").c_str(), "FrameWork Bracer Panel", 8);
      if (panel != vr::k_ulOverlayHandleInvalid)
        overlay->SetOverlayFlag(panel, vr::VROverlayFlags_SendVRSmoothScrollEvents, true);
    }
    if (panel != vr::k_ulOverlayHandleInvalid) ensureTip();
  }
  void ensureGrip() {
    if (grip == vr::k_ulOverlayHandleInvalid) grip = make(key(".grip").c_str(), "FrameWork Bracer Panel Handle", 8);
  }
  void ensureLock() {
    if (lockButton == vr::k_ulOverlayHandleInvalid) lockButton = make(key(".lock").c_str(), "FrameWork Bracer Lock", 10);
  }
  void ensureHint() {
    if (hint == vr::k_ulOverlayHandleInvalid) hint = make(key(".hint").c_str(), "FrameWork Bracer Hint", 9);
  }
  void ensureTip() {
    if (tipMark == vr::k_ulOverlayHandleInvalid) {
      tipMark = make(key(".tip").c_str(), "FrameWork Bracer Touch Point", 9);
      tipMarkDrawn = -1;
      if (tipMark != vr::k_ulOverlayHandleInvalid) drawTipMark(0);
    }
  }
  void ensureBodyGrip() {
    if (bodyGrip != vr::k_ulOverlayHandleInvalid) return;
    bodyGrip = make(key(".body-grip").c_str(), "Move Bracer body", 10);
    shellDirty = true;
  }
  void ensureRail() {
    for (Item &item : items) {
      if (item.handle != vr::k_ulOverlayHandleInvalid) continue;
      item.handle = make(key("." + item.page).c_str(), "FrameWork Bracer " + item.page.toStdString(), 9);
      item.shown = false; item.laser = false; item.armed = false;
      item.placed = false; item.drawn = -1;
    }
  }
  void releaseAll() {
    if (!module.isEmpty()) {
      module.clear(); ready = false;
      if (openPage) openPage("", settings.panelWidth, settings.panelHeight);
    }
    wanted.clear(); activePage.clear(); expanded = false; railT = 0; panelT = 0;
    grab = Grab::None; holding = Hold::None; dropSpot.reset(); dropAllowed = false; grabByLaser = false;
    drop(handle); drop(panel); drop(grip); drop(lockButton); drop(hint); drop(tipMark);
    drop(bodyGrip); drop(landing);
    for (auto &h : shell) drop(h);
    for (Item &item : items) drop(item.handle);
    for (ShellPlacement &state : shellPlacement) { state.shown = false; state.placed = false; }
    for (Item &item : items) {
      item.shown = false; item.laser = false; item.armed = false;
      item.placed = false; item.hover = false; item.drawn = -1;
    }
    for (ShellPlacement &state : shellPlacement) { state.shown = false; state.placed = false; }
    shown = buttonLaser = false; panelShown = laserOn = panelPlaced = false;
    gripShown = gripLaser = gripArmed = gripHover = gripPlaced = false;
    lockShown = lockLaser = lockHover = lockPlaced = false;
    hintShown = hintPlaced = false; tipMarkShown = false;
    bodyShown = bodyLaser = bodyArmed = false; bodyDrawn = false;
    landingLook = -1; drawn = -1; gripDrawn = lockDrawn = hintDrawn = tipMarkDrawn = -1;
    shellDirty = true;
    panelHidden.invalidate(); railHidden.invalidate(); shellHidden.invalidate();
    if (report) {
      const QJsonObject now{{"on", false}, {"tracked", false}, {"shown", false}, {"open", false},
                            {"module", ""}, {"panel", false}};
      if (now != reported) { reported = now; report(now); }
    }
  }
  static void log(const QString &text) { sendLine(QJsonObject{{"type", "log"}, {"text", text}}); }
  // The pressing controller's tip, in its own space, from SteamVR's model of the controller.
  void findTip(vr::IVRSystem *system) {
    haveTip = false;
    laserTip={};laserForward={0,0,-1};
    vr::IVRRenderModels *models = vr::VRRenderModels();
    if (!models || other >= vr::k_unMaxTrackedDeviceCount) return;
    char model[vr::k_unMaxPropertyStringSize] = {};
    system->GetStringTrackedDeviceProperty(other, vr::Prop_RenderModelName_String, model, sizeof(model));
    QStringList names;
    for (uint32_t i = 0, n = models->GetComponentCount(model); i < n && i < 64; ++i) {
      char name[128] = {};
      if (models->GetComponentName(model, i, name, sizeof(name))) names << name;
    }
    vr::VRControllerState_t state{};
    vr::RenderModel_ControllerMode_State_t mode{};
    vr::RenderModel_ComponentState_t component{};
    if (models->GetComponentState(model, "tip", &state, &mode, &component)) {
      tip = column(component.mTrackingToComponentLocal, 3);
      haveTip = true;
      const auto forward=column(component.mTrackingToComponentLocal,2)*-1.f;
      if(length(forward)>.5f){laserTip=tip;laserForward=unit(forward);}
    }
    log(QString("Bracer button: pressing controller model '%1'; %2").arg(model,
        haveTip ? QString("its tip is at %1, %2, %3 cm").arg(tip.x * 100, 0, 'f', 1).arg(tip.y * 100, 0, 'f', 1).arg(tip.z * 100, 0, 'f', 1)
                : "no tip in its model (parts: " + names.join(", ") + "), using its front 15 cm"));
  }
  // A picture onto a small surface (`width` m), from SVG text.
  // Unlocked, a dashed ring round it says it can be picked up.
  void picture(vr::VROverlayHandle_t surface, const QString &svg, int pixels, float width) {
    QSvgRenderer renderer(svg.toUtf8());
    QImage image(pixels, pixels, QImage::Format_RGBA8888_Premultiplied);
    image.fill(Qt::transparent);
    QPainter painter(&image);
    painter.setRenderHint(QPainter::Antialiasing);
    const qreal pad = pixels / 32.0;
    renderer.render(&painter, QRectF(pad, pad, pixels - 2 * pad, pixels - 2 * pad));
    if (!settings.locked) {
      QPen ring(colors[1], pixels / 28.0);
      ring.setStyle(Qt::DashLine);
      painter.setPen(ring); painter.setBrush(Qt::NoBrush);
      const qreal inset = pixels / 50.0;
      painter.drawEllipse(QRectF(inset, inset, pixels - 2 * inset, pixels - 2 * inset));
    }
    painter.end();
    overlay->SetOverlayRaw(surface, image.bits(), uint32_t(image.width()), uint32_t(image.height()), 4);
    overlay->SetOverlayWidthInMeters(surface, width);
  }
  // Looks: 1 at rest, 2 the tip near, 3 just pressed, 4 open (its arm buttons out).
  void draw(int look) {
    drawn = look;
    if (icon.isEmpty()) return;
    const QColor face = look >= 3 ? colors[3] : look == 2 ? colors[0].lighter(160) : colors[0];
    const QString svg = themedIcon(icon, face, colors[2], colors[1], iconBackground);
    picture(handle, svg, 192, settings.size*settings.bracerScale);
  }
  // Looks: 0 at rest, 1 the tip near, 2 its module open, 3 just pressed.
  void drawItem(Item &item, int look) {
    item.drawn = look;
    if (item.svg.isEmpty()) return;
    const QColor face = look == 3 ? colors[3].lighter(130) : look == 2 ? colors[3] : look == 1 ? colors[0].lighter(160) : colors[0];
    QString svg = item.svg;
    svg.replace("FWSURFACE", face.name());
    picture(item.handle, svg, 128, item.width > 0 ? item.width : settings.railSize*settings.bracerScale);
  }
  // ---- pressing, and (unlocked) picking things up -------------------------------------
  // Picked up: the button (and the arm's buttons and panel with it), the arm's buttons (they
  // swing round the button towards the hand), or the panel (by its handle). By touch: hold the
  // tip on it for half a second, move it, then hold still for most of a second to let go. By
  // laser: press on it, move, release.
  enum class Grab { None, Button, Rail, Panel, Apparatus };
  // Touching, unlocked: letting go soon is a press (on the handle, nothing); held, it picks up.
  enum class Hold { None, Button, Item, Grip, Body };
  // The panel's tab (as the panels' own grips: a pill on a tab), the Lock button, and the hint
  // card (`kHintRows` of its 640 pixels' width tall, in pixels at 640 wide).
  static constexpr float kGripW = 0.07f, kGripH = kGripW * 96.0f / 528.0f;
  static constexpr float kLockW = 0.05f, kLockH = kLockW * 96.0f / 260.0f;
  static constexpr float kHintW = 0.16f;
  static constexpr int kHintRows = 300;
  static constexpr int kTargetButton = -1, kTargetGrip = -2, kTargetLock = -3, kTargetBody=-4;
  struct LaserHit { int target; uint32_t type; vr::TrackedDeviceIndex_t device; };
  bool touchButtons() const { return settings.buttonInput != WristSettings::Laser; }
  static QString tipText(float distance) { return QString("tip %1 cm from it").arg(distance * 100, 0, 'f', 1); }
  void pressButton(vr::IVRSystem *system, vr::TrackedDeviceIndex_t by, const vr::HmdMatrix34_t &wristPose,
                   const vr::HmdMatrix34_t &headPose, const QString &how) {
    sincePress.restart(); closest = 1.0f;
    if (by < vr::k_unMaxTrackedDeviceCount) system->TriggerHapticPulse(by, 0, 3000);
    log("Bracer button pressed (" + how + ")");
    // Open, the arm's buttons extend; pressed again, everything goes back into the button.
    expanded = !expanded;
    if (cue) cue(expanded ? "tab" : "close");
    if (!expanded) { wanted.clear(); activePage.clear(); }
  }
  void pressItem(vr::IVRSystem *system, size_t i, vr::TrackedDeviceIndex_t by, const QString &how) {
    if (i >= items.size()) return;
    Item &item = items[i];
    item.armed = false; item.pressedAt = uptime.elapsed();
    if (by < vr::k_unMaxTrackedDeviceCount) system->TriggerHapticPulse(by, 0, 3000);
    log(QString("Arm button %1 pressed (%2)").arg(item.page, how));
    railClosest = 1.0f; railPressed = true;
    if(item.page=="accessibility"){
      if(showKeyboard)showKeyboard();
      if(cue)cue("tap");
      return;
    }
    if(runPage(item.page)){
      if(runAction)runAction(item.page.mid(4));
      // A run action that opens a page uses the page button's tab; while its page owns the
      // rail, pressing it again closes it, with the page button's closing cue.
      if(cue)cue(activePage == item.page ? "close" : item.sound);
      return;
    }
    if(kQuickActions.contains(item.page)){
      if(item.page=="bracer_lock")settings.locked=!settings.locked;
      else if(item.page=="bracer_home"){
        const auto home=settings.homes.value(settings.watch?"watch":"inner").toObject();
        WristSettings defaults;if(settings.watch){defaults.side=-.08f;defaults.roll=-65.f;}const auto start=defaults.json();
        QJsonObject position;for(const auto &key:WristSettings::placeKeys())position[key]=home.contains(key)?home.value(key):start.value(key);
        settings.load(position);apply();
      }else if(item.page=="panel_toggle" && togglePanel){togglePanel();return;}
      if(cue)cue(item.page=="bracer_lock" && settings.locked?"close":"tab");
      if(changed)changed();
      return;
    }
    wanted = wanted == item.page ? QString() : item.page;
    activePage.clear();
    if (cue) cue(wanted.isEmpty() ? "close" : "tab");
  }
  void startGrab(vr::IVRSystem *system, Grab what, vr::TrackedDeviceIndex_t by, bool laser, const vr::TrackedDevicePose_t *poses,
                 const vr::HmdMatrix34_t &wristPose, V3 tipAt) {
    if (by >= vr::k_unMaxTrackedDeviceCount || !poses[by].bPoseIsValid) return;
    const vr::HmdMatrix34_t dev = poses[by].mDeviceToAbsoluteTracking;
    grab = what; grabDevice = by; grabByLaser = laser; grabMoved = false; focusLost = false; triggerSeen = false;
    grabSince = uptime.elapsed(); grabUndo = settings; dropSpot.reset();dropAllowed=false;
    grabStartAt = column(dev, 3);stillAt=applyInverse(wristPose,tipAt);
    stillAxis=unit(column(compose(invertRigid(wristPose),dev),2));
    stillSince=settleSince=lastGrabTracked=uptime.elapsed();settledSpot.reset();settledValid=false;
    if (what == Grab::Apparatus) grabRel = compose(invertRigid(dev), compose(wristPose, settings.offset()));
    if (what == Grab::Panel) grabRel = compose(invertRigid(dev), compose(wristPose, armPanel(panelFrame(), settings.panelHeight)));
    system->TriggerHapticPulse(by, 0, 2000);
    endTouch();
  }
  void drop(vr::IVRSystem *system) {
    if (grab == Grab::None) return;
    const char *what = grab == Grab::Button ? "the button" : grab == Grab::Rail ? "the arm buttons" : "the panel";
    if(grab==Grab::Button || grab==Grab::Rail){
      if(dropAllowed && dropSpot)settings.placements[grab==Grab::Button?"framework":items[grabItem].page]=*dropSpot;
      else settings=grabUndo;
    }
    const auto by=grabDevice;cancelGrab();
    if (by < vr::k_unMaxTrackedDeviceCount) system->TriggerHapticPulse(by, 0, 3000);
    log(QString("Bracer: moved %1").arg(what));
    if (changed) changed();
  }
  void cancelGrab(bool restore=false){
    if(restore && grab!=Grab::None)settings=grabUndo;
    grab=Grab::None;holding=Hold::None;grabDevice=vr::k_unTrackedDeviceIndexInvalid;
    dropSpot.reset();dropAllowed=false;settledSpot.reset();settledValid=false;
    armed=false;bodyArmed=false;gripArmed=false;for(auto &item:items)item.armed=false;
    endTouch();
  }
  void watchGrabTracking(bool tracked,qint64 now){
    if(!tracked){holding=Hold::None;endTouch();}
    if(grab==Grab::None)return;
    if(tracked)lastGrabTracked=now;else if(now-lastGrabTracked>=500)cancelGrab(true);
  }
  void settleTouch(vr::IVRSystem *system,qint64 now,V3 localTip,V3 axis){
    if(grab==Grab::None || grabByLaser)return;
    const qint64 age=now-grabSince;
    if(grab==Grab::Button || grab==Grab::Rail){
      if(dropAllowed && dropSpot){
        if(!settledValid || !settledSpot || settledSpot->face!=dropSpot->face || std::abs(settledSpot->along-dropSpot->along)>1e-5){
          settledSpot=dropSpot;settleSince=now;settledValid=true;
        }
        if((now-settleSince>=800 && (grabMoved || age>=1500)) || age>=14000)drop(system);
      }else{
        if(settledValid){settledValid=false;settledSpot.reset();settleSince=now;}
        if(now-settleSince>=1200 || age>=14000)cancelGrab(true);
      }
    }else{
      if(length(localTip-stillAt)>.012f || dot(axis,stillAxis)<std::cos(8*kPi/180.f)){stillAt=localTip;stillAxis=axis;stillSince=now;}
      if((now-stillSince>=800 && (grabMoved || age>=1500)) || age>=20000)drop(system);
    }
  }
  void projectDrop(const vr::HmdMatrix34_t &dev,const vr::HmdMatrix34_t &wristPose,V3 tipAt){
    if(grab!=Grab::Rail && grab!=Grab::Button)return;
    if(grab==Grab::Rail && grabItem>=items.size()){dropSpot.reset();dropAllowed=false;return;}
    const QString name=grab==Grab::Button?"framework":items[grabItem].page;
    const double size=grab==Grab::Button?settings.size:settings.railSize;
    if(grabByLaser){
      const auto from=toCuff(applyInverse(wristPose,::apply(dev,laserTip)));
      const auto end=toCuff(applyInverse(wristPose,::apply(dev,laserTip+laserForward)));
      dropSpot=bracer::intersect(from,end-from,settings.shape(),size);
    }else dropSpot=bracer::project(toCuff(applyInverse(wristPose,tipAt)),settings.shape(),size);
    if(dropSpot){
      const auto before=grabUndo.spot(name);
      if(dropSpot->face!=before.face || std::hypot(dropSpot->along-before.along,dropSpot->across-before.across)>.01)grabMoved=true;
    }
    dropAllowed=dropSpot && bracer::free(*dropSpot,size,settings.shape(),occupied(name));
    if(!grabByLaser && bracer::surfaceDistance(toCuff(applyInverse(wristPose,tipAt)),settings.shape())>settings.touch+.035)dropAllowed=false;
  }
  // Each frame while carried: the thing follows the hand, and its settings with it.
  void carry(vr::IVRSystem *system, const vr::TrackedDevicePose_t *poses, const vr::HmdMatrix34_t &wristPose, V3 tipAt) {
    const bool tracked=grabDevice<vr::k_unMaxTrackedDeviceCount && poses[grabDevice].bPoseIsValid;
    watchGrabTracking(tracked,uptime.elapsed());if(!tracked || grab==Grab::None)return;
    const vr::HmdMatrix34_t dev = poses[grabDevice].mDeviceToAbsoluteTracking;
    if (length(column(dev, 3) - grabStartAt) > 0.015f) grabMoved = true;
    const vr::HmdMatrix34_t toWrist = invertRigid(wristPose);
    if (grab == Grab::Apparatus) {
      const vr::HmdMatrix34_t local = compose(toWrist, compose(dev, grabRel));
      const float m = settings.mirror();
      float a, b, c;
      axesToTurns(column(local, 0), column(local, 1), column(local, 2), {1, 0, 0}, {0, 0, -1}, {0, 1, 0}, a, b, c);
      // Tipped past upright: the same turn, the other way round.
      if (std::abs(a) > 90.0f) { a = wrapDegrees(a + 180.0f); b = wrapDegrees(180.0f - b); c = wrapDegrees(c + 180.0f); }
      const V3 t = column(local, 3);
      settings.tilt = std::clamp(a, -90.0f, 90.0f); settings.roll = wrapDegrees(b * m); settings.spin = wrapDegrees(c * m);
      settings.side = std::clamp(t.x * m, -0.30f, 0.30f);
      settings.lift = std::clamp(t.y, -0.20f, 0.30f);
      settings.along = std::clamp(t.z, -0.15f, 0.60f);
    } else if (grab == Grab::Panel) {
      const vr::HmdMatrix34_t local = compose(toWrist, compose(dev, grabRel));
      const Frame f = panelFrame();
      const V3 y = column(local, 1);
      float a, b, c;
      axesToTurns(column(local, 0), y, column(local, 2), f.across, f.up, f.face, a, b, c);
      settings.panelTilt = std::clamp(a, -90.0f, 90.0f); settings.panelTurn = std::clamp(b, -90.0f, 90.0f);
      settings.panelRoll = wrapDegrees(c);
      const V3 foot = column(local, 3) - y * (settings.panelHeight / 2) - panelBase(f);
      settings.panelX = std::clamp(dot(foot, f.across), -0.30f, 0.30f);
      settings.panelY = std::clamp(dot(foot, f.up), -0.20f, 0.30f);
      settings.panelZ = std::clamp(dot(foot, f.face), -0.10f, 0.20f);
    } else projectDrop(dev,wristPose,tipAt);

    // By laser, letting go of the trigger lets go: told by the release on the overlay, or by the
    // controller's trigger where SteamVR reports it; without either, 5 s after the laser left it.
    if (grabByLaser) {
      vr::VRControllerState_t state{};
      const auto physical=gate?gate->physicalTrigger(grabDevice):std::optional<bool>{};
      if (physical || system->GetControllerState(grabDevice, &state, sizeof state)) {
        const bool held = physical?*physical:(state.ulButtonPressed & vr::ButtonMaskFromId(vr::k_EButton_SteamVR_Trigger)) != 0 ||
                          state.rAxis[1].x > 0.5f;
        if (held && !triggerSeen) { triggerSeen = true; log("Bracer: carrying by laser (trigger state available)"); }
        else if (!held && triggerSeen) { drop(system); return; }
      }
      if (focusLost && !triggerSeen && uptime.elapsed() - focusLostAt > 5000) { drop(system); return; }
    }
    // Touch lands when its snapped slot settles, ignoring hand jitter. Body and
    // panel movement settle relative to the wrist, with a finite release bound.
    if (!grabByLaser) {
      settleTouch(system,uptime.elapsed(),applyInverse(wristPose,tipAt),unit(column(compose(toWrist,dev),2)));
    }
  }
  std::vector<LaserHit> drainLaser() {
    std::vector<LaserHit> hits;
    auto drain = [&](vr::VROverlayHandle_t h, int target) {
      if (h == vr::k_ulOverlayHandleInvalid) return;
      vr::VREvent_t e;
      while (overlay->PollNextOverlayEvent(h, &e, sizeof e)) {
        if (gate) gate->note(h, e);
        const bool button = (e.eventType == vr::VREvent_MouseButtonDown || e.eventType == vr::VREvent_MouseButtonUp) &&
                            e.data.mouse.button == vr::VRMouseButton_Left;
        if (button || e.eventType == vr::VREvent_FocusLeave) hits.push_back({target, e.eventType, e.trackedDeviceIndex});
      }
    };
    drain(handle, kTargetButton);
    for (size_t i = 0; i < items.size(); ++i) drain(items[i].handle, int(i));
    drain(grip, kTargetGrip);
    drain(lockButton, kTargetLock);
    drain(bodyGrip,kTargetBody);
    return hits;
  }
  // Locked, the laser presses; unlocked, pressing picks up, and a quick click still presses.
  void laserHit(vr::IVRSystem *system, LaserHit hit, const vr::TrackedDevicePose_t *poses,
                const vr::HmdMatrix34_t &wristPose, const vr::HmdMatrix34_t &headPose, V3 tipAt) {
    // VR Link can omit a source device. On an arm, the opposite controller is
    // the only editing hand; once picked up it stays the owner across facets.
    if(hit.device==hand)return;
    if(hit.device>=vr::k_unMaxTrackedDeviceCount || hit.device==vr::k_unTrackedDeviceIndex_Hmd)
      hit.device=grab!=Grab::None && grabByLaser?grabDevice:other;
    if(hit.device>=vr::k_unMaxTrackedDeviceCount || !poses[hit.device].bPoseIsValid)return;
    if (hit.type == vr::VREvent_MouseButtonDown) {
      if(hit.target==kTargetLock && lockShown){lock(system,hit.device);return;}
      if (grab != Grab::None || holding != Hold::None) return;
      if(hit.target==kTargetBody){if(bodyShown)startGrab(system, Grab::Apparatus,hit.device,true,poses,wristPose,tipAt);return;}
      if (hit.target == kTargetGrip) {
        if (gripShown) startGrab(system, Grab::Panel, hit.device, true, poses, wristPose, tipAt);
        return;
      }
      if (hit.target == kTargetLock) {
        if (lockShown) lock(system, hit.device);
        return;
      }
      if (settings.locked && settings.buttonInput == WristSettings::Touch && !hidden) return;
      if (hit.target == kTargetButton) {
        if (!shown) return;
        if (settings.locked) pressButton(system, hit.device, wristPose, headPose, "laser");
        else startGrab(system, Grab::Button, hit.device, true, poses, wristPose, tipAt);
      } else if (hit.target >= 0 && size_t(hit.target) < items.size() && items[size_t(hit.target)].shown && railT >= 1) {
        if (settings.locked) pressItem(system, size_t(hit.target), hit.device, "laser");
        else { grabItem = size_t(hit.target); startGrab(system, Grab::Rail, hit.device, true, poses, wristPose, tipAt); }
      }
      return;
    }
    if (grab == Grab::None || !grabByLaser) return;
    if(hit.device!=grabDevice)return;
    // The laser slipping off what it carries (the arm's buttons swing away from it) doesn't let go.
    if (hit.type == vr::VREvent_FocusLeave) {
      if (!focusLost) { focusLost = true; focusLostAt = uptime.elapsed(); }
      return;
    }
    if(hit.type!=vr::VREvent_MouseButtonUp)return;
    // Use the release ray, not the last frame's landing, when crossing a seam.
    projectDrop(poses[grabDevice].mDeviceToAbsoluteTracking,wristPose,tipAt);
    // Released: a quick click without moving is a press.
    const Grab was = grab;
    if (hit.type == vr::VREvent_MouseButtonUp && !grabMoved && uptime.elapsed() - grabSince < 400 &&
        (settings.buttonInput != WristSettings::Touch || (was==Grab::Rail && (kQuickActions.contains(items[grabItem].page) || runPage(items[grabItem].page))))) {
      settings = grabUndo; grab = Grab::None;
      if (was == Grab::Button) pressButton(system, grabDevice, wristPose, headPose, "laser");
      else if (was == Grab::Rail) pressItem(system, grabItem, grabDevice, "laser");
      return;
    }
    drop(system);
  }
  // The laser is offered on the wrist and arm buttons as Button Input says, and on the panel's
  // handle whenever either input uses it. Offered, it still comes on only while aimed at (LaserGate).
  void setLaser(vr::VROverlayHandle_t h, bool on, bool &state) {
    if (h == vr::k_ulOverlayHandleInvalid || on == state) return;
    overlay->SetOverlayInputMethod(h, on ? vr::VROverlayInputMethod_Mouse : vr::VROverlayInputMethod_None);
    state = on;
  }
  void syncLaser() {
    const bool buttons = settings.on && (!settings.locked || settings.buttonInput != WristSettings::Touch || hidden);
    setLaser(handle, buttons && settings.frameworkButton, buttonLaser);
    setLaser(bodyGrip,settings.on && !settings.locked,bodyLaser);
    for (Item &item : items) setLaser(item.handle, buttons, item.laser);
    const bool anyLaser = settings.on && (buttons || settings.panelInput != WristSettings::Touch);
    setLaser(grip, anyLaser, gripLaser);
    setLaser(lockButton, anyLaser, lockLaser);
  }
  void lock(vr::IVRSystem *system, vr::TrackedDeviceIndex_t by) {
    if(grab!=Grab::None)drop(system);
    holding=Hold::None;endTouch();
    settings.locked = true;
    if (by < vr::k_unMaxTrackedDeviceCount) system->TriggerHapticPulse(by, 0, 3000);
    if (cue) cue("close");
    log("Bracer locked");
    if (changed) changed();
  }
  void upload(vr::VROverlayHandle_t surface, const QImage &image, float width) {
    overlay->SetOverlayRaw(surface, const_cast<uchar *>(image.constBits()), uint32_t(image.width()),
                           uint32_t(image.height()), 4);
    overlay->SetOverlayWidthInMeters(surface, width);
  }
  // The panel's tab: rounded on top, with the pill the panels' grips have (the accent, and
  // wider, when touched or held). Looks: 0 at rest, 1 the tip near, 2 held.
  void drawGrip(int look) {
    gripDrawn = look;
    QImage image(528, 96, QImage::Format_RGBA8888_Premultiplied);
    image.fill(Qt::transparent);
    QPainter painter(&image);
    painter.setRenderHint(QPainter::Antialiasing);
    QPainterPath tab;
    tab.moveTo(0, 96); tab.lineTo(0, 30); tab.quadTo(0, 0, 30, 0); tab.lineTo(498, 0); tab.quadTo(528, 0, 528, 30);
    tab.lineTo(528, 96); tab.closeSubpath();
    painter.fillPath(tab, colors[0]);
    const float pill = look ? 240.0f : 192.0f;
    painter.setPen(Qt::NoPen);
    painter.setBrush(look ? colors[1] : QColor(150, 156, 168));
    painter.drawRoundedRect(QRectF(264 - pill / 2, 36, pill, 24), 12, 12);
    painter.end();
    upload(grip, image, kGripW);
  }
  // Looks: 0 at rest, 1 the tip near.
  void drawLock(int look) {
    lockDrawn = look;
    QImage image(260, 96, QImage::Format_RGBA8888_Premultiplied);
    image.fill(Qt::transparent);
    QPainter painter(&image);
    painter.setRenderHint(QPainter::Antialiasing);
    painter.setBrush(look ? colors[3] : colors[0]);
    painter.setPen(QPen(colors[1], 5));
    painter.drawRoundedRect(QRectF(3, 3, 254, 90), 45, 45);
    // A padlock, then the word.
    painter.setPen(QPen(Qt::white, 7));
    painter.setBrush(Qt::NoBrush);
    painter.drawArc(QRectF(38, 18, 30, 34), 0, 180 * 16);
    painter.drawLine(QPointF(38, 35), QPointF(38, 44)); painter.drawLine(QPointF(68, 35), QPointF(68, 44));
    painter.setPen(Qt::NoPen); painter.setBrush(Qt::white);
    painter.drawRoundedRect(QRectF(28, 42, 50, 36), 6, 6);
    QFont font; font.setPixelSize(44); font.setBold(true);
    painter.setFont(font); painter.setPen(Qt::white);
    painter.drawText(QRectF(92, 0, 150, 96), Qt::AlignVCenter | Qt::AlignLeft, "Lock");
    painter.end();
    upload(lockButton, image, kLockW);
  }
  // How to arrange things by hand. Looks: 1 the laser is offered on the buttons too.
  void drawHint(int look) {
    hintDrawn = look;
    QImage image(640, kHintRows, QImage::Format_RGBA8888_Premultiplied);
    image.fill(Qt::transparent);
    QPainter painter(&image);
    painter.setRenderHint(QPainter::Antialiasing);
    QColor back = colors[0]; back.setAlpha(235);
    painter.setBrush(back); painter.setPen(QPen(colors[1], 4));
    painter.drawRoundedRect(QRectF(2, 2, 636, kHintRows - 4), 26, 26);
    QFont title; title.setPixelSize(34); title.setBold(true);
    QFont body; body.setPixelSize(29);
    painter.setPen(Qt::white); painter.setFont(title);
    painter.drawText(QRectF(28, 16, 584, 46), Qt::AlignVCenter | Qt::AlignLeft, "Arrange by hand");
    painter.setFont(body); painter.setPen(QColor(225, 228, 236));
    const QStringList lines{
        "Unlocked: use the four-arrow handle",
        "Hold a button; pause on a free slot",
        "Hold the tab on the panel: move the panel",
        look ? "Laser: drag and release the trigger" : "Pull away from the cuff to cancel",
        "Touch Lock when finished"};
    for (int i = 0; i < lines.size(); ++i)
      painter.drawText(QRectF(28, 70 + i * 44, 584, 42), Qt::AlignVCenter | Qt::AlignLeft, lines[i]);
    painter.end();
    upload(hint, image, kHintW);
  }
  enum class Touch { None, Touching, Scrolling, Pressed };
  // How far behind the panel the tip may go and still be touching it (metres).
  static constexpr float kThrough = 0.15f;
  // Whether the touched thing is dragged: -1 not known yet, 0 no (it scrolls), 1 yes.
  int touchDrag = -1;
  // The touch point's mark: a ring on the panel under the tip, filled in while touching.
  vr::VROverlayHandle_t tipMark = vr::k_ulOverlayHandleInvalid;
  bool tipMarkShown = false; int tipMarkDrawn = -1;
  void drawTipMark(int filled) {
    if (tipMark == vr::k_ulOverlayHandleInvalid || filled == tipMarkDrawn) return;
    tipMarkDrawn = filled;
    QImage image(64, 64, QImage::Format_RGBA8888_Premultiplied);
    image.fill(Qt::transparent);
    QPainter p(&image);
    p.setRenderHint(QPainter::Antialiasing);
    QColor ring = colors[1]; ring.setAlphaF(0.95f);
    p.setPen(QPen(QColor(0, 0, 0, 150), 9)); p.setBrush(Qt::NoBrush); p.drawEllipse(QRectF(9, 9, 46, 46));
    p.setPen(QPen(ring, 5)); p.setBrush(filled ? QBrush(ring) : QBrush(Qt::NoBrush)); p.drawEllipse(QRectF(9, 9, 46, 46));
    p.end();
    overlay->SetOverlayRaw(tipMark, image.bits(), 64, 64, 4);
  }
  void showTipMark(bool on) {
    if (tipMark == vr::k_ulOverlayHandleInvalid || on == tipMarkShown) return;
    if (on) overlay->ShowOverlay(tipMark); else overlay->HideOverlay(tipMark);
    tipMarkShown = on;
  }
  // On the panel's face under the tip (`lx`, `ly` across and up on the panel, `lz` out from it):
  // larger the farther out the tip is, filled in once it touches.
  void placeTipMark(const vr::HmdMatrix34_t &world, float lx, float ly, float lz, bool on) {
    if (tipMark == vr::k_ulOverlayHandleInvalid) return;
    if (!on) { showTipMark(false); return; }
    drawTipMark(lz <= settings.touch ? 1 : 0);
    const V3 x = unit(column(world, 0)), y = unit(column(world, 1)), z = unit(column(world, 2));
    const V3 at = column(world, 3) + x * lx + y * ly + z * 0.002f;
    const vr::HmdMatrix34_t m = fromAxes(x, y, z, at);
    overlay->SetOverlayTransformAbsolute(tipMark, vr::TrackingUniverseStanding, &m);
    overlay->SetOverlayWidthInMeters(tipMark, std::clamp(0.008f + std::max(0.0f, lz) * 0.25f, 0.008f, 0.02f));
    showTipMark(true);
  }
  vr::IVROverlay *overlay;
  vr::VROverlayHandle_t handle = vr::k_ulOverlayHandleInvalid, panel = vr::k_ulOverlayHandleInvalid;
  QString icon;
  QColor colors[4] = {QColor("#17283b"), QColor("#9d66ff"), QColor("#30b9ff"), QColor("#7050b8")};
  QColor iconBackground{"#101c2b"};
  vr::TrackedDeviceIndex_t hand = vr::k_unTrackedDeviceIndexInvalid, other = vr::k_unTrackedDeviceIndexInvalid,
                           placedDevice = vr::k_unTrackedDeviceIndexInvalid;
  vr::HmdMatrix34_t placedOffset{};
  // The panel's handle (unlocked), and what is held or carried.
  vr::VROverlayHandle_t grip = vr::k_ulOverlayHandleInvalid;
  vr::HmdMatrix34_t gripPose{};
  bool gripPlaced = false, gripShown = false, gripHover = false, gripArmed = false, gripLaser = false, buttonLaser = false;
  int gripDrawn = -1;
  vr::VROverlayHandle_t lockButton = vr::k_ulOverlayHandleInvalid, hint = vr::k_ulOverlayHandleInvalid;
  vr::HmdMatrix34_t lockPose{}, hintPose{};
  bool lockPlaced = false, lockShown = false, lockHover = false, lockArmed = false, lockLaser = false;
  bool hintPlaced = false, hintShown = false, drawnLocked = true;
  int lockDrawn = -1, hintDrawn = -1;
  Hold holding = Hold::None;
  size_t holdItem = 0, grabItem = 0;
  qint64 holdSince = 0;
  Grab grab = Grab::None;
  vr::TrackedDeviceIndex_t grabDevice = vr::k_unTrackedDeviceIndexInvalid;
  bool grabByLaser = false, grabMoved = false, focusLost = false, triggerSeen = false;
  qint64 focusLostAt = 0;
  vr::HmdMatrix34_t grabRel{};
  WristSettings grabUndo;
  V3 grabStartAt, stillAt,stillAxis;
  qint64 grabSince = 0, stillSince = 0,settleSince=0,lastGrabTracked=0;
  std::optional<bracer::Spot> settledSpot;
  bool settledValid=false;
  V3 tip,laserTip{},laserForward{0,0,-1};
  bool haveTip = false, shown = false, armed = false, expanded = false;
  float closest = 1.0f, railClosest = 1.0f;
  bool railNear = false, railPressed = false;
  qint64 railMissLogged = -100000;
  QElapsedTimer uptime;
  int drawn = -1;
  std::vector<Item> items;
  // `module`: on the panel (or going down); `wanted`: asked for. `ready`: its page is drawn.
  // `activePage`: a `run:` button that owns the open page (Audio), so it lights up instead of
  // the page button whose page key it shares (`tweaks`).
  QString module, wanted, activePage;
  bool ready = false, resizePage = false, laserOn = false;
  // The arm and head where they were last seen, and whether SteamVR's keyboard hides them now.
  vr::HmdMatrix34_t lastWrist{}, lastHead{};
  bool lastSeen = false, hidden = false, hiddenLogged = false, liveNow = false;
  float auxRailSign=1;bool auxShown=false;
  float railT = 0.0f, panelT = 0.0f;
  vr::HmdMatrix34_t panelPose{};
  float panelBound = -1.0f;
  bool panelPlaced = false, panelShown = false;
  float keyboardAspect = 0.42f;
  Touch touch = Touch::None;
  bool hovering = false;
  QPointF touchStart, touchLast;
  QElapsedTimer sinceDevices, sincePress, sinceMissLog, clock, touchSince, sinceHover, sinceActive, sinceViewed;
};
