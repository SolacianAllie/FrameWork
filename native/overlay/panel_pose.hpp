// PanelPose: where the panel is, docking, and moving it with a controller.
// Part of frame_overlay.cpp, included inside its anonymous namespace at this point: one translation unit,
// so it uses what the file defines above it. Not a standalone header.
#pragma once
// ---- panel placement and controller grabs ----------------------------------------------
class PanelPose {
 public:
  // `axis`/`radius` describe the vertical cylinder SteamVR renders the window on
  // (radius 0: flat). `edge` is the rendered edge on the docked side at the window's
  // mid-height, `x` points away from the window along its surface there, and `y` is the
  // window's own up (it tilts with the window). `side`: +1 docks on the right, -1 on the left.
  struct SteamRect {
    V3 edge, x{1, 0, 0}, y{0, 1, 0}, z{0, 0, 1}, axis;
    float height = 0, radius = 0;
    float minimumGap=0,minimumAboveGap=0;
    float span = 0;  // distance along the surface between the window's two rendered edges
    int side = 1;
    bool overBar = false;  // no window to measure: standing on Steam's taskbar instead
    vr::VROverlayHandle_t target = vr::k_ulOverlayHandleInvalid;
    vr::HmdVector2_t scale{};
    vr::HmdMatrix34_t reference{};
    // Steam reports neither a size nor a scale change while its window is resized (only its
    // centre moves), so a resize is noticed on the rendered surface itself: just inside the
    // measured edge and top must hit it, just outside must not. `look` is the direction the
    // measuring rays came from; `probe`: the checks held right after measuring.
    V3 look{0, 0, 1};
    bool probe = false;
  };
 public:
  PanelPose(vr::IVROverlay *overlay, vr::VROverlayHandle_t handle) : overlay(overlay), handle(handle) {
    sinceTrack.start(); sinceMotion.start();
  }
  Placement placement;
  // The widest a dragged edge may take the surface (a Command Bar docked above the window: the
  // window's width).
  float maxWidth = kMaxWidth;
  // Which end a dragged width moves: 0 the right end (the left end stays), 1 both ends evenly
  // (a Command Bar centred over the window), -1 the left end (a bar held at the window's right end).
  int growth = 0;
  std::function<void()> resized;  // pixel size or zoom may have changed
  std::function<void()> changed;  // attached state changed (for the page)

  // The page is laid out for the size being dragged to; the surface shows the size last drawn.
  // (Docked or free, at the same density: a resized window never lays the page out again.)
  Pixels pixels() const { return pixelsFor(targetWidthMeters(), targetHeightMeters(), placement.zoom); }
  float targetWidthMeters() const { return lagging ? targetW : width; }
  float targetHeightMeters() const { return lagging ? targetH : height; }
  // While a free edge is dragged (and until a frame drawn for the final size is up) the surface
  // follows the controller every frame, its top-left corner fixed; the owner shows the matching
  // part of a larger texture, so the content keeps its scale and nothing stretches or steps.
  bool sizing() const { return lagging; }
  // The largest size the texture now on the surface can show (0: no limit).
  void setShowLimit(float w, float h) {
    limitW = w; limitH = h; onCanvas = true;
    if (lagging) showSize(targetW, targetH);
  }
  void endSizing() {
    if (!lagging) return;
    limitW = limitH = 0; onCanvas = false;
    showSize(targetW, targetH);
    lagging = false;
  }
  bool attached() const { return attachedNow; }
  float widthMeters() const { return width; }
  // The docked window's width along its surface (0 when not docked beside a window).
  float windowSpan() const { return attachedNow && !last.overBar ? last.span : 0.0f; }
  // Steam's window is being resized (its size changed in the last quarter second). The panel's
  // picture then simply scales with it, as Steam's own does; its page is laid out again once
  // the window holds still (each new layout needs new textures, which can stall SteamVR).
  bool windowResizing() const { return sinceWindowSized.isValid() && sinceWindowSized.elapsed() < 250; }
  // Docked, but the window it docks to has closed (the Steam UI was closed, for a game or the
  // streamed desktop): the owner hides the panel and a docked bar until a window is back.
  bool away() const { return awayNow; }
  // The FrameWork button was pressed with the panel away: stand on Steam's taskbar.
  void standOnTaskbar() {
    if(monitorOn){setMonitor(false,{});if(monitorSnapped)monitorSnapped({},dockSide<0?"left":"right");}
    placement.attached=true;placement.top=-1;allowBar=true;awayNow=false;targetDirty=true;
  }
  // A Dashboard button press summons a panel left on a monitor or in free space.
  // A second press, once it is already beside this Steam window, still toggles it.
  bool summonDashboard() {
    if(moving())return false;
    SteamRect r;if(!localSteamRect(r,dockSide))return false;
    if(!monitorOn && attachedNow && !awayNow && last.target==r.target)return false;
    DockDrop drop;drop.valid=true;drop.steam=true;drop.side=dockSide;drop.rect=r;
    allowBar=true;return applyDrop(drop);
  }
  float heightMeters() const { return height; }
  V3 localPoint(V3 p) const { return apply(current, p); }
  const vr::HmdMatrix34_t &transform() const { return current; }
  bool mousePoint(const vr::HmdVector3_t &point,const MouseMap &map,const vr::VRTextureBounds_t &bounds,vr::VREvent_Mouse_t &mouse)const{
    auto shown=current;for(int r=0;r<3;++r)shown.m[r][3]-=shown.m[r][1]*cropTop/2;
    float u=0,v=0;
    if(!overlay_coordinates::uv(shown,width,height-cropTop,appliedCurvature,point.v[0],point.v[1],point.v[2],u,v))return false;
    overlay_coordinates::mouse(u,v,bounds,map.w,map.h,mouse.x,mouse.y);return true;
  }
  // Leaves the top `metres` of the page undrawn on this surface: a detached Command Bar is
  // shown on its own surface, and the rest of the panel must stay where it was.
  void setCrop(float metres) {
    if (std::abs(metres - cropTop) < 0.0002f) return;
    cropTop = metres;
    if (anchored) setTransform(current);
  }
  // Free placement at an explicit pose and size (a Command Bar that was just detached).
  void placeAt(const vr::HmdMatrix34_t &m, float w, float h) {
    captureGaze(); setAttached(false);
    width = w; height = h; placement.width = w; placement.height = h;
    overlay->SetOverlayWidthInMeters(handle, width);
    anchored = true;
    if (!setTransform(m)) std::fprintf(stderr, "Command Bar surface refused its position\n");
  }
  // Sends the current pose again. SteamVR can drop a pose given to a surface that has not
  // been shown yet, which left a freshly detached Command Bar at the room's origin.
  void reapply() { if (anchored) setTransform(current); }
  // New size around the same centre.
  void setDimensions(float w, float h) {
    if (std::abs(w - width) < 0.0002f && std::abs(h - height) < 0.0002f) return;
    keepRadius(width, w);
    width = w; height = h; placement.width = w; placement.height = h;
    overlay->SetOverlayWidthInMeters(handle, width);
  }
  // Where a Command Bar `w` x `h` metres sits just above the docked window: over its left end
  // (0), its middle (1) or its right end (2). False unless the panel is docked.
  bool aboveWindow(int place, float w, float h, vr::HmdMatrix34_t &pose, float &curvature) const {
    if(!attachedNow)return false;
    return aboveRect(last,place,w,h,pose,curvature);
  }
  bool aboveRect(const SteamRect &r,int place,float w,float h,vr::HmdMatrix34_t &pose,float &curvature)const {
    if(r.span < w*0.5f)return false;
    const float s = float(r.side);
    // Distance from the measured edge, inward along the surface, to the bar's centre.
    const float fromRight = place == 2 ? w / 2 : place == 0 ? r.span - w / 2 : r.span / 2;
    const float inward = std::clamp(s > 0 ? fromRight : r.span - fromRight, w / 2, std::max(w / 2, r.span - w / 2));
    const V3 lift = r.y * (r.height / 2 + std::max(barGap,r.minimumAboveGap) + h / 2);
    if (r.radius > 0) {
      const V3 fromAxis = r.edge - r.axis;
      const float along = dot(fromAxis, r.y);
      const V3 out = unit(fromAxis - r.y * along);
      const float angle = -inward / r.radius;
      const V3 normal = out * std::cos(angle) + r.x * std::sin(angle);
      const V3 x = unit(r.x * std::cos(angle) - out * std::sin(angle)) * s;
      pose = fromAxes(x, r.y, cross(x, r.y), r.axis + r.y * along + normal * r.radius + lift);
      curvature = std::clamp(w / (2 * kPi * r.radius), 0.0f, 1.0f);
    } else {
      const V3 x = r.x * s;
      pose = fromAxes(x, r.y, cross(x, r.y), r.edge - r.x * inward + lift);
      curvature = 0;
    }
    return true;
  }
  // Holds a surface at a computed pose (a Command Bar, or the panel, docked above the window).
  // The saved sizes are left alone: a window narrower than the panel only narrows it there.
  void hold(const vr::HmdMatrix34_t &pose, float w, float h, float curvature) {
    const bool sized = std::abs(w - width) > 0.0002f || std::abs(h - height) > 0.0002f;
    width = w; height = h;
    if (sized) overlay->SetOverlayWidthInMeters(handle, width);
    if (std::abs(curvature - appliedCurvature) > 0.001f) { overlay->SetOverlayCurvature(handle, curvature); appliedCurvature = curvature; }
    bool same = anchored;
    for (int row = 0; row < 3 && same; ++row) for (int col = 0; col < 4; ++col)
      if (std::abs(pose.m[row][col] - current.m[row][col]) > 0.0004f) { same = false; break; }
    anchored = true;
    if (!same) setTransform(pose);
  }
  void flatten() { if (appliedCurvature != 0.0f) { overlay->SetOverlayCurvature(handle, 0.0f); appliedCurvature = 0.0f; } }
  V3 centre() const { return column(current, 3); }
  // Space left between the window and the docked panel, and between it and a bar docked above.
  void setGaps(float panelGap, float aboveGap) {
    panelGap = std::clamp(panelGap, 0.0f, 0.15f); aboveGap = std::clamp(aboveGap, 0.0f, 0.15f);
    if (std::abs(panelGap - gap) > 0.0001f) { gap = panelGap; targetDirty = true; }
    barGap = aboveGap;
  }
  float sideGap()const{return gap;}
  float aboveGap()const{return barGap;}
  // Page rows above the part of the page this surface shows (a docked panel whose Command Bar
  // has its own surface shows the page from below the bar, at the window's full height).
  void setRowOffset(int rows) { rowOffset = rows; }
  // Which edge of the active window the panel docks to.
  void setSide(int side) {
    side = side < 0 ? -1 : 1;
    placement.side = side;
    if (side != dockSide) { dockSide = side; targetDirty = true; }
  }
  void setTargets(std::vector<std::string> keys) {
    if (targetKeys != keys) { targetKeys = std::move(keys); targetDirty = true;for(auto &cache:localCache)cache.timer.invalidate(); }
  }
  std::function<void(const QString &,const QString &)> monitorSnapped;
  void setMonitorCandidates(const QJsonArray &targets){monitorCandidates=targets;sinceCandidates.restart();}
  bool monitorRequested()const{return monitorOn;}
  QString monitorId()const{return monitorTarget.value("id").toString();}
  static bool targetRect(const QJsonObject &target,int side,SteamRect &r) {
    MonitorSurface surface;if(!monitorSurface(target,side,surface))return false;
    const auto vec=[](const vr::HmdVector3_t &v){return V3{v.v[0],v.v[1],v.v[2]};};
    r.minimumGap=target.value("external_controls").toBool()?0:0.14f;
    r.minimumAboveGap=target.value("external_controls").toBool()?0:0.19f;
    r.side=side;r.span=surface.width;r.height=surface.height;r.reference=surface.pose;
    r.radius=surface.radius;r.axis=vec(surface.axis);r.edge=vec(surface.edge);
    r.x=vec(surface.outward);r.y=vec(surface.up);r.z=cross(r.x*float(side),r.y);return true;
  }
  bool monitorAbove(const QJsonObject &target,int place,float w,float h,vr::HmdMatrix34_t &pose,float &curve)const {
    SteamRect r;if(!targetRect(target,1,r))return false;
    return aboveRect(r,place,w,h,pose,curve);
  }
  struct DockDrop {
    bool valid=false,steam=false;int side=1,top=-1;
    float score=1,width=0,height=0,curvature=0;
    QJsonObject monitor;SteamRect rect;vr::HmdMatrix34_t pose{};
    QString position()const{return top<0?(side<0?"left":"right"):top==0?"top-left":top==1?"top-center":"top-right";}
    QString caption(bool bar)const {
      const QString at=top<0?(side<0?"Left":"Right"):top==0?"Above Left":top==1?"Above Center":"Above Right";
      return QString(bar?"Command Bar · %1 · %2":"Panel · %1 · %2").arg(steam?"Steam Dashboard":"Monitor",at);
    }
  };
  static vr::HmdMatrix34_t beside(const SteamRect &r,float w,float h,float gap,float &curve) {
    const V3 lift=r.y*(r.height/2-h/2);const float s=float(r.side);
    if(r.radius>0) {
      const V3 fromAxis=r.edge-r.axis;const float along=dot(fromAxis,r.y);
      const V3 out=unit(fromAxis-r.y*along);const float angle=(gap+w/2)/r.radius;
      const V3 normal=out*std::cos(angle)+r.x*std::sin(angle);
      const V3 x=unit(r.x*std::cos(angle)-out*std::sin(angle))*s;
      curve=std::clamp(w/(2*kPi*r.radius),0.0f,1.0f);
      return fromAxes(x,r.y,cross(x,r.y),r.axis+r.y*along+normal*r.radius+lift);
    }
    curve=0;const V3 x=r.x*s;
    return fromAxes(x,r.y,cross(x,r.y),r.edge+r.x*(gap+w/2)+lift);
  }
  DockDrop findDrop(const PanelPose &surface,bool bar,bool fromGrab=false) {
    DockDrop best;
    auto offer=[&](const SteamRect &r,const QJsonObject &monitor,bool steam) {
      auto score=[&](V3 point,V3 anchor,float upAllowance,float xTolerance,float yTolerance) {
        const auto d=point-anchor;
        const float x=dot(d,r.x)/xTolerance,z=dot(d,r.z)/0.35f;
        const float y=std::max(0.0f,std::abs(dot(d,r.y))-upAllowance)/yTolerance;
        return std::sqrt(x*x+y*y+z*z);
      };
      if(!bar) {
        // Any overlapping part of the side is a target, not one exact centre.
        const V3 inner=apply(surface.current,{-r.side*surface.width/2,0,0});
        const V3 edge=r.edge+r.x*std::max(gap,r.minimumGap);
        float distance=score(inner,edge,std::max(0.0f,(r.height+surface.height)/2-0.08f),0.30f,0.25f);
        if(fromGrab)distance=std::min(distance,0.06f+score(apply(surface.current,surface.hitLocal),edge,r.height/2,0.25f,0.2f));
        if(distance<best.score) {
          DockDrop next;next.valid=true;next.steam=steam;next.side=r.side;next.score=distance;next.rect=r;next.monitor=monitor;
          const auto size=surface.besideSize(!steam,r.height);
          next.width=size.width;next.height=size.height;
          next.pose=beside(r,next.width,next.height,std::max(gap,r.minimumGap),next.curvature);best=next;
        }
      }
      if(r.side<0 || r.span<=0)return;
      for(int top:{1,0,2}) {
        const auto above=!bar && surface.placement.above.set()?surface.placement.above:Placement::Size{surface.width,surface.height};
        DockDrop next;next.width=std::min(above.width,std::max(kMinWidth,r.span));next.height=above.height;
        if(!aboveRect(r,top,next.width,next.height,next.pose,next.curvature))continue;
        // The bottom edge (or held grip) meets the window's top. Broad thirds
        // choose left/centre/right; the preview shows the exact resulting pose.
        const V3 bottom=apply(surface.current,{0,-surface.height/2,0});
        const V3 edge=column(next.pose,3)-r.y*(next.height/2);
        float distance=score(bottom,edge,0,std::max(0.32f,r.span/3),0.28f);
        if(fromGrab)distance=std::min(distance,0.06f+score(apply(surface.current,surface.hitLocal),edge,0,std::max(0.32f,r.span/3),0.25f));
        if(distance<best.score) {
          next.valid=true;next.steam=steam;next.score=distance;next.rect=r;next.monitor=monitor;next.top=top;best=next;
        }
      }
    };
    for(const auto &value:freshMonitorCandidates())for(int side:{1,-1}) {
      SteamRect r;const auto monitor=value.toObject();if(targetRect(monitor,side,r))offer(r,monitor,false);
    }
    for(int side:{1,-1}){SteamRect r;if(localSteamRect(r,side))offer(r,{},true);}
    return best;
  }
  bool applyDrop(const DockDrop &drop) {
    if(!drop.valid)return false;
    if(drop.steam){monitorOn=false;monitorTarget={};}
    else setMonitor(true,drop.monitor);
    setDockPosition(drop.position());placement.attached=true;awayNow=false;
    if(!layoutAttached(drop.rect))return false;
    sendLine(QJsonObject{{"type","log"},{"text",QString("Docked %1").arg(drop.caption(false))}});
    if(monitorSnapped)monitorSnapped(drop.steam?QString{}:drop.monitor.value("id").toString(),drop.position());
    return true;
  }
  const QJsonArray &freshMonitorCandidates()const {
    static const QJsonArray empty;
    return sinceCandidates.isValid() && sinceCandidates.elapsed()<750?monitorCandidates:empty;
  }
  Placement savedPlacement()const {
    auto saved=placement;
    if(monitorOn){saved.attached=monitorSavedAttach;saved.side=monitorSavedSide;saved.top=monitorSavedTop;}
    return saved;
  }
  void setMonitor(bool requested,const QJsonObject &target) {
    if(moving())return;
    if(requested && !monitorOn){monitorSavedAttach=placement.attached;monitorSavedSide=placement.side;monitorSavedTop=placement.top;placement.attached=true;}
    const bool ended=monitorOn && !requested;
    targetDirty=targetDirty || monitorOn!=requested || monitorTarget!=target;
    monitorOn=requested;monitorTarget=target;monitorFollow.receive(target,QDateTime::currentMSecsSinceEpoch());sinceMonitor.restart();
    if(ended){placement.attached=false;awayNow=false;becomeFree();remember();}
  }
  // The size beside a window: the one last set there. The first time, a monitor takes Steam's,
  // and Steam's comes from the window's height and the panel's old proportions (`ratio`), as it
  // looked docked before sizes were kept.
  Placement::Size besideSize(bool monitor,float windowHeight)const {
    auto size=monitor?placement.monitorSide:placement.steamSide;
    if(!size.set() && monitor)size=placement.steamSide;
    if(!size.set()){
      size.height=std::clamp(windowHeight,kMinHeight,kMaxHeight);
      size.width=std::clamp(placement.ratio*size.height,kMinWidth,kMaxWidth);
    }
    return size;
  }
  // The saved size for where the panel is docked now.
  Placement::Size &dockedSize() {
    return placement.top>=0?placement.above:monitorOn?placement.monitorSide:placement.steamSide;
  }

  // Opens beside Steam's window when attached, else in front of the wearer's current gaze.
  bool placeFromSaved() {
    // Gaze reference for this open: free placement uses it, and a later detach saves the
    // panel's position relative to it.
    const bool gaze = captureGaze();
    allowBar = true; awayNow = false;  // opened without a window: Steam's taskbar will do
    if (placement.attached && attachToSteam()) return true;
    setAttached(false);
    width = placement.width; height = placement.height;
    applySize();
    if (gaze) {
      anchored = true;
      const V3 center = anchorOrigin + anchorRight * placement.right + V3{0, placement.up, 0} +
                        anchorForward * placement.ahead;
      return setTransform(facing(center, anchorOrigin));
    }
    anchored = false;
    vr::HmdMatrix34_t relative = {{{1, 0, 0, placement.right}, {0, 1, 0, placement.up},
                                   {0, 0, 1, -placement.ahead}}};
    return overlay->SetOverlayTransformTrackedDeviceRelative(handle, vr::k_unTrackedDeviceIndex_Hmd, &relative)
        == vr::VROverlayError_None;
  }
  // Snaps to the visible right edge of the selected Steam window, top-aligned and
  // as tall as its displayed body.
  bool attachToSteam() {
    SteamRect r;
    if (!steamRect(r)) return false;
    return layoutAttached(r);
  }
  bool layoutAttached(const SteamRect &r) {
    if(placement.top>=0) {
      vr::HmdMatrix34_t pose{};float curve=0;
      // The first time above a window: the free size.
      if(!placement.above.set())placement.above={placement.width,placement.height};
      const float w=std::clamp(placement.above.width,kMinWidth,std::min(kMaxWidth,std::max(kMinWidth,r.span)));
      const float h=std::clamp(placement.above.height,kMinHeight,kMaxHeight);
      if(!aboveRect(r,placement.top,w,h,pose,curve))return false;
      const bool sized=!attachedNow || std::abs(width-w)>0.0005f || std::abs(height-h)>0.0005f;
      if(sized && attachedNow && mode==None)sinceWindowSized.restart();
      hold(pose,w,h,curve);last=r;targetDirty=false;setAttached(true);
      if(sized)applySize();
      return true;
    }
    return layoutSide(r);
  }
  bool layoutSide(const SteamRect &r) {
    const float panelGap=std::max(gap,r.minimumGap);
    // The place's own size, whatever the window's: a resized window moves the panel but never
    // resizes it, so nothing is laid out again (handing SteamVR a new texture can stall).
    auto &size=dockedSize();
    if(!size.set())size=besideSize(monitorOn,r.height);
    const float h = std::clamp(size.height, kMinHeight, kMaxHeight);
    const float w = std::clamp(size.width, kMinWidth, kMaxWidth);
    const V3 lift = r.y * (r.height / 2 - h / 2);  // top-aligned
    const bool sizeChanged = !attachedNow || std::abs(width - w) > 0.0005f || std::abs(height - h) > 0.0005f;
    if (sizeChanged && attachedNow && mode == None) sinceWindowSized.restart();
    width = w; height = h;
    const float s = float(r.side);
    if (r.radius > 0) {
      // Continue Steam's cylinder: same axis and radius, starting one gap past its
      // rendered edge, curved like it so the top and bottom edges stay one arc.
      const V3 fromAxis = r.edge - r.axis;
      const float along = dot(fromAxis, r.y);
      const V3 out = unit(fromAxis - r.y * along);
      const float angle = (panelGap + w / 2) / r.radius;
      const V3 normal = out * std::cos(angle) + r.x * std::sin(angle);
      const V3 x = unit(r.x * std::cos(angle) - out * std::sin(angle)) * s;
      const V3 center = r.axis + r.y * along + normal * r.radius;
      current = fromAxes(x, r.y, cross(x, r.y), center + lift);
      const float curvature = std::clamp(w / (2 * kPi * r.radius), 0.0f, 1.0f);
      if (std::abs(curvature - appliedCurvature) > 0.001f) {
        overlay->SetOverlayCurvature(handle, curvature); appliedCurvature = curvature;
      }
    } else {
      // The measured edge is on the rendered surface, not SteamVR's flat reported plane.
      const V3 center = r.edge + r.x * (panelGap + w / 2);
      const V3 x = r.x * s;
      current = fromAxes(x, r.y, cross(x, r.y), center + lift);
      if (appliedCurvature != 0.0f) { overlay->SetOverlayCurvature(handle, 0.0f); appliedCurvature = 0.0f; }
    }
    setTransform(current);
    anchored = true;
    last = r;
    targetDirty = false;
    setAttached(true);
    if (sizeChanged) applySize();
    return true;
  }
  // Page "Attach"/"Detach". Detaching leaves the panel where it is, at the free size.
  bool setAttach(bool on) {
    if(!on && monitorOn){
      monitorOn=false;monitorTarget={};awayNow=false;
      if(monitorSnapped)monitorSnapped({},dockSide<0?"left":"right");
    }
    if (on) {
      placement.attached = true;
      if (attachToSteam()) return true;
      placement.attached = false;
      return false;
    }
    placement.attached = false;
    becomeFree();
    return true;
  }
  // Starts following the controller that pressed a mark at view pixel `point`.
  // `kind`: "move" (top bar), "resize" (corner: both directions when free, width when attached)
  // or "resizeX" (an end: the width only, the left end staying put).
  bool beginGrab(const QString &kind, vr::TrackedDeviceIndex_t device, QPoint point) {
    if (!anchored) return false;
    Mode next = kind == "move" ? Move : kind == "resizeX" ? ResizeX : Resize;
    // Above a window the panel stands on the window's top, so its corner changes only the width.
    if (attachedNow && placement.top >= 0 && next == Resize) next = ResizeX;
    device = pointerDevice(device);
    vr::TrackedDevicePose_t controller{};
    if (device == vr::k_unTrackedDeviceIndexInvalid || !pose(device, controller)) return false;
    if(next==Move && monitorOn){
      monitorOn=false;monitorTarget={};placement.attached=false;awayNow=false;
      if(monitorSnapped)monitorSnapped({},dockSide<0?"left":"right");
    }
    if (next == Move && attachedNow) setAttach(false);  // moving it away detaches
    if(next==Move)placement.top=-1;
    const Pixels px = pixels();
    hitLocal = {(point.x() + 0.5f) / px.w * width - width / 2,
                height / 2 - (point.y() - rowOffset + 0.5f) / px.h * height, 0};
    const V3 hitWorld = apply(current, hitLocal);
    hitInController = applyInverse(controller.mDeviceToAbsoluteTracking, hitWorld);
    grabDevice = device;
    mode = next;
    startWidth = targetWidthMeters(); startHeight = targetHeightMeters();
    topLeft = apply(current, {-width / 2, height / 2, 0});
    axisX = column(current, 0); axisY = column(current, 1);
    gripFromCorner = {hitLocal.x + width / 2, height / 2 - hitLocal.y, 0};
    triggerSeen=false;
    vr::VRControllerState_t state{};
    if(auto *system=vr::VRSystem();system && system->GetControllerState(device,&state,sizeof(state)))
      triggerSeen=(state.ulButtonPressed&vr::ButtonMaskFromId(vr::k_EButton_SteamVR_Trigger));
    sinceGrabEvent.start();
    return true;
  }
  bool grabReleased() {
    if(!grabbing())return false;
    vr::TrackedDevicePose_t tracked{};if(!pose(grabDevice,tracked))return true;
    vr::VRControllerState_t state{};
    if(auto *system=vr::VRSystem();system && system->GetControllerState(grabDevice,&state,sizeof(state))) {
      const bool pressed=(state.ulButtonPressed&vr::ButtonMaskFromId(vr::k_EButton_SteamVR_Trigger));
      if(pressed){triggerSeen=true;sinceGrabEvent.restart();}
      else if(triggerSeen)return true;
    }
    return sinceGrabEvent.elapsed()>4000;
  }
  vr::TrackedDeviceIndex_t grabOwner()const{return grabDevice;}
  bool grabbing() const { return mode != None; }
  bool moving() const { return mode == Move; }
  bool resizing() const { return mode == Resize || mode == ResizeX; }
  void touch() { sinceGrabEvent.restart(); }
  // Mouse-wheel while moving pushes the panel away or pulls it closer along the laser.
  void push(float ydelta) {
    const float distance = length(hitInController);
    if (mode != Move || distance < 0.01f) return;
    const float next = std::clamp(distance * (1.0f + ydelta * 0.08f), 0.3f, 3.0f);
    hitInController = hitInController * (next / distance);
  }
  void update(bool open) {
    // A frame for the final size never came (the page did not lay out again): take it anyway.
    if (mode == None && lagging && sinceGrabEvent.elapsed() > 2500) endSizing();
    if (mode == None) {
      if(monitorOn) {
        SteamRect r;
        if(!monitorRect(r)){awayNow=true;return;}
        awayNow=false;
        if(open && (targetDirty || !attachedNow || length(r.edge-last.edge)>0.0005f ||
            length(r.x-last.x)>0.001f || length(r.y-last.y)>0.001f || std::abs(r.height-last.height)>0.0005f ||
            std::abs(r.span-last.span)>0.0005f || std::abs(r.radius-last.radius)>0.001f))layoutAttached(r);
        return;
      }
      // Reproject the measured edge from Steam's current pose every event frame. Full surface
      // scans are expensive and wait until movement settles or the source size changes.
      if (open && placement.attached) {
        bool needMeasure = !attachedNow || targetDirty;
        if (attachedNow && !targetDirty && !awayNow) {
          const int fast = followFast();
          if (fast == -1) needMeasure = true;
          // The window is being resized: measured again every frame while it changes (a
          // measure is about 150 rays, under 2 ms).
          if (fast == -2) { sinceMotion.restart(); needMeasure = true; }
          if (fast > 0) sinceMotion.restart();
        }
        if (!needMeasure && sinceMotion.elapsed() > 500 && sinceTrack.elapsed() > 1000)
          needMeasure = true;
        // Away, the window is looked for five times a second.
        if (awayNow && !targetDirty && sinceTrack.elapsed() < 200) needMeasure = false;
        if (!needMeasure) return;
        sinceTrack.restart();
        SteamRect r;
        if (!steamRect(r)) {
          // Its window closed while docked: hidden until one is back (opened with none, it
          // stays where it was put).
          if (attachedNow && !awayNow) awayNow = true;
          return;
        }
        if (!r.overBar) allowBar = false;  // docked to a window again: its closing hides the panel
        r.probe = !r.overBar && fits(r);
        if (awayNow || !attachedNow || targetDirty || length(r.edge - last.edge) > 0.003f ||
            std::abs(r.height - last.height) > 0.003f || std::abs(r.radius - last.radius) > 0.01f ||
            std::abs(r.span - last.span) > 0.003f || length(r.x - last.x) > 0.01f ||
            length(r.y - last.y) > 0.01f || length(r.z - last.z) > 0.01f) {
          awayNow = false;
          layoutAttached(r);
        } else {
          // Placement unchanged: keep the new readings so the change is not seen again.
          last.scale = r.scale; last.reference = r.reference; last.target = r.target; last.span = r.span;
          last.look = r.look; last.probe = r.probe;
        }
      }
      return;
    }
    // Release and timeout handling runs through the owner so Bar drops use the
    // same finalization path even after the laser leaves Framework.
    vr::TrackedDevicePose_t controller{}, hmd{};
    if (!pose(grabDevice, controller)) return;
    const V3 hit = apply(controller.mDeviceToAbsoluteTracking, hitInController);
    if (mode == Move) {
      if (!pose(vr::k_unTrackedDeviceIndex_Hmd, hmd)) return;
      // Keep the grabbed point under the laser while the panel turns to face the wearer.
      const vr::HmdMatrix34_t orientation = facing(hit, column(hmd.mDeviceToAbsoluteTracking, 3));
      const V3 center = hit - column(orientation, 0) * hitLocal.x - column(orientation, 1) * hitLocal.y;
      setTransform(facing(center, column(hmd.mDeviceToAbsoluteTracking, 3)));
      return;
    }
    // The top-left corner stays fixed; each dragged edge follows the controller on its own.
    const V3 v = hit - topLeft;
    float w = startWidth, h = startHeight;
    // Docked on the left, the panel grows away from the window: leftwards.
    if ((attachedNow && last.side < 0) || growth < 0) w = startWidth - (dot(v, axisX) - gripFromCorner.x);
    else w = dot(v, axisX) + (startWidth - gripFromCorner.x);
    // Centred, both ends move: the held end stays under the controller.
    if (growth > 0) w = startWidth + 2 * (w - startWidth);
    w = std::clamp(w, kMinWidth, std::max(kMinWidth, maxWidth));
    if (mode != ResizeX) h = std::clamp(-dot(v, axisY) + (startHeight - gripFromCorner.y), kMinHeight, kMaxHeight);
    if (attachedNow) {
      // Recompute the attached pose on every drag frame. Moving a free panel's
      // top-left corner here makes the panel snap back to Steam's edge on release.
      dockedSize()={w,h};
      layoutAttached(last);
      return;
    }
    // Free: the surface follows the controller now; the page is laid out again for it.
    if (!lagging || std::abs(w - targetW) > 0.0002f || std::abs(h - targetH) > 0.0002f) {
      targetW = w; targetH = h; lagging = true;
      // (Until the page is on its larger texture the surface keeps its size: the texture it
      // has would stretch.)
      if (onCanvas) showSize(w, h);
      if (resized) resized();
    }
  }
  bool endGrab() {
    if (mode == None) return false;
    if (lagging) sinceGrabEvent.restart();  // the last size's frame is still to come
    const bool moved = mode == Move;
    mode = None;
    if (moved && snaps) applyDrop(findDrop(*this,false,true));
    return true;
  }
  // Released beside the active window, a moved panel docks to that side of it.
  bool snaps = false;
  bool snapToWindow() {
    return applyDrop(findDrop(*this,false,moving()));
  }

  // Settings "Smaller"/"Larger": the panel's size, keeping its top-left corner.
  void scale(float factor) {
    const V3 corner = apply(current, {-width / 2, height / 2, 0});
    const float w = std::clamp(width * factor, kMinWidth, kMaxWidth);
    const float h = std::clamp(height * factor, kMinHeight, kMaxHeight);
    if (attachedNow) { dockedSize() = {w, h}; layoutAttached(last); return; }
    setSize(w, h, corner + column(current, 0) * (w / 2) - column(current, 1) * (h / 2));
  }
  // Settings "Text smaller"/"Text larger": content magnification only.
  void zoom(float factor) { zoomTo(placement.zoom * factor); }
  // Settings "Text Size" S/M/L: a set magnification.
  void zoomTo(float value) {
    placement.zoom = std::clamp(value, kMinZoom, kMaxZoom);
    if (resized) resized();
  }
  float zoomLevel() const { return placement.zoom; }
  // Converts the current panel into saved values for the next open.
  void remember() {
    if (attachedNow) return;  // (its size is kept as it changes)
    placement.width = targetWidthMeters(); placement.height = targetHeightMeters();
    if (!anchored) return;
    const V3 d = column(current, 3) - anchorOrigin;
    placement.right = std::clamp(dot(d, anchorRight), -2.0f, 2.0f);
    placement.up = std::clamp(d.y, -2.0f, 2.0f);
    placement.ahead = std::clamp(dot(d, anchorForward), 0.3f, 3.0f);
  }

 private:
  enum Mode { None, Move, Resize, ResizeX };
  // The dragged size, within what the texture can show, around a fixed top-left corner.
  void showSize(float w, float h) {
    if (limitW > 0) w = std::min(w, limitW);
    if (limitH > 0) h = std::min(h, limitH);
    if (std::abs(w - width) < 0.0002f && std::abs(h - height) < 0.0002f) return;
    vr::TrackedDevicePose_t head{};
    if (appliedCurvature > 0.001f && width > 0.0f && pose(vr::k_unTrackedDeviceIndex_Hmd, head)) {
      // Curved: the surface lies on a cylinder whose axis is on the wearer's side. Its left edge
      // stays where it is on that cylinder and the centre moves along the arc (not the straight
      // line, which took the surface off the curve it shares with the window).
      const float radius = width / (2 * kPi * appliedCurvature);
      const V3 x = unit(column(current, 0)), y = unit(column(current, 1)), c = column(current, 3);
      V3 toward = unit(column(current, 2));
      if (dot(toward, column(head.mDeviceToAbsoluteTracking, 3) - c) < 0) toward = toward * -1.0f;
      const V3 axis = c + toward * radius, out = toward * -1.0f;
      const float turn = (dot(axisX, x) >= 0 ? 1.0f : -1.0f) * (w - width) / 2 / radius;
      const V3 nextOut = out * std::cos(turn) + x * std::sin(turn);
      const V3 nextX = unit(x * std::cos(turn) - out * std::sin(turn));
      current = fromAxes(nextX, y, cross(nextX, y), axis + nextOut * radius - y * ((h - height) / 2));
    } else {
      const V3 c = topLeft + axisX * (w / 2) - axisY * (h / 2);
      current.m[0][3] = c.x; current.m[1][3] = c.y; current.m[2][3] = c.z;
    }
    keepRadius(width, w);
    width = w; height = h;
    if (anchored) setTransform(current);
    overlay->SetOverlayWidthInMeters(handle, width);
  }
  // SteamVR's curvature is a share of a full circle across the surface's width: a surface that
  // changes width keeps the same bend (radius) only if the share changes with it.
  void keepRadius(float from, float to) {
    if (appliedCurvature <= 0.0f || from <= 0.0f) return;
    appliedCurvature = std::clamp(appliedCurvature * to / from, 0.0f, 1.0f);
    overlay->SetOverlayCurvature(handle, appliedCurvature);
  }
  // SteamVR reports a flat transform for Dashboard surfaces even when it draws them
  // curved and changes their visible width. `edge` is the rendered right edge, not
  // the transform's nominal right-hand coordinate.
  bool captureGaze() {
    vr::TrackedDevicePose_t hmd{};
    if (!pose(vr::k_unTrackedDeviceIndex_Hmd, hmd)) return false;
    const auto &m = hmd.mDeviceToAbsoluteTracking;
    V3 forward{-m.m[0][2], 0, -m.m[2][2]};
    const float l = length(forward);
    if (l <= 0.1f) return false;
    forward = forward * (1.0f / l);
    anchorOrigin = column(m, 3); anchorForward = forward; anchorRight = {-forward.z, 0, forward.x};
    return true;
  }
  // Steam's selected dashboard frame may be Steam, Desktop, or another app. Use
  // the first visible surface belonging to that frame, then measure its edge.
  // -1: source changed or unavailable; 0: unchanged; 1: panel moved this frame.
  int followFast() {
    if (last.target == vr::k_ulOverlayHandleInvalid || !overlay->IsOverlayVisible(last.target)) return -1;
    if (last.overBar) {
      // Steam re-places (and re-tilts) its taskbar each time it is summoned: measure afresh.
      vr::HmdVector2_t barScale{};
      vr::HmdMatrix34_t barReference{};
      vr::VROverlayHandle_t bar = vr::k_ulOverlayHandleInvalid;
      if (!taskbar(bar, barScale, barReference) || bar != last.target) return -1;
      for (int row = 0; row < 3; ++row) for (int col = 0; col < 4; ++col)
        if (std::abs(barReference.m[row][col] - last.reference.m[row][col]) > 0.0005f) return -1;
      return 0;
    }
    vr::HmdVector2_t scale{};
    if (overlay->GetOverlayMouseScale(last.target, &scale) != vr::VROverlayError_None) return -1;
    vr::HmdMatrix34_t reference{};
    if (overlay->GetTransformForOverlayCoordinates(last.target, vr::TrackingUniverseStanding,
          {{0.5f * scale.v[0], 0.5f * scale.v[1]}}, &reference) != vr::VROverlayError_None) return -1;
    if (std::abs(scale.v[0] - last.scale.v[0]) > 0.5f || std::abs(scale.v[1] - last.scale.v[1]) > 0.5f) return -2;
    // Moved: carried along at once.
    const SteamRect r = moved(last, last.reference, reference);
    const bool changed = length(r.edge - last.edge) > 0.0005f ||
                         length(r.x - last.x) > 0.0005f || length(r.y - last.y) > 0.0005f;
    if (changed) layoutAttached(r);
    if (last.probe && !fits(last)) return -2;
    return changed ? 1 : 0;
  }
  // The rendered window still ends where `r` says: four rays, about 10 µs each.
  bool fits(const SteamRect &r) const {
    auto hits = [&](V3 p) {
      vr::VROverlayIntersectionParams_t params{};
      params.eOrigin = vr::TrackingUniverseStanding;
      const V3 from = p + r.look * 1.0f;
      params.vSource = {{from.x, from.y, from.z}};
      params.vDirection = {{-r.look.x, -r.look.y, -r.look.z}};
      vr::VROverlayIntersectionResults_t result{};
      return overlay->ComputeOverlayIntersection(r.target, &params, &result);
    };
    const float d = 0.008f;
    const V3 top = r.edge - r.x * 0.03f + r.y * (r.height / 2);
    return hits(r.edge - r.x * d) && !hits(r.edge + r.x * d) && hits(top - r.y * d) && !hits(top + r.y * d);
  }
  // `from`, measured while its window's reference pose was `was`, carried to the pose `now`.
  static SteamRect moved(const SteamRect &from, const vr::HmdMatrix34_t &was, const vr::HmdMatrix34_t &now) {
    auto point = [&](V3 p) { return apply(now, applyInverse(was, p)); };
    auto axis = [&](V3 a) { return unit(apply(now, applyInverse(was, column(was, 3) + a)) - column(now, 3)); };
    SteamRect r = from;
    r.edge = point(from.edge); r.axis = point(from.axis);
    r.x = axis(from.x); r.y = axis(from.y); r.z = axis(from.z);
    r.look = axis(from.look);
    r.reference = now;
    return r;
  }
  // Steam's taskbar, which stays in place under whatever the Frame is showing.
  bool taskbar(vr::VROverlayHandle_t &bar, vr::HmdVector2_t &scale, vr::HmdMatrix34_t &reference) {
    if (overlay->FindOverlay("valve.steam.gamepadui.bar", &bar) != vr::VROverlayError_None ||
        !overlay->IsOverlayVisible(bar)) return false;
    return overlay->GetOverlayMouseScale(bar, &scale) == vr::VROverlayError_None && scale.v[0] >= 1 && scale.v[1] >= 1 &&
        overlay->GetTransformForOverlayCoordinates(bar, vr::TrackingUniverseStanding,
            {{0.5f * scale.v[0], 0.5f * scale.v[1]}}, &reference) == vr::VROverlayError_None;
  }
  // The window to dock beside. During a PC stream there is no window on this Frame to measure,
  // only Steam's taskbar, which Steam re-places in front of the wearer each time it is summoned.
  // The panel then stands on the taskbar's end. (Docking beside where Steam's window last was
  // put the panel far off to the side, further each time the taskbar was summoned again.)
 public:
  struct LocalCache {SteamRect rect;QElapsedTimer timer;bool valid=false;};
  LocalCache localCache[2];
  bool localSteamRect(SteamRect &r,int side=1) {
    auto &cache=localCache[side<0?0:1];
    if(cache.timer.isValid() && cache.timer.elapsed()<160) {
      if(cache.valid && overlay->IsOverlayVisible(cache.rect.target)) {
        vr::HmdMatrix34_t pose{};
        if(overlay->GetTransformForOverlayCoordinates(cache.rect.target,vr::TrackingUniverseStanding,
            {{cache.rect.scale.v[0]/2,cache.rect.scale.v[1]/2}},&pose)!=vr::VROverlayError_None)return false;
        r=moved(cache.rect,cache.rect.reference,pose);return true;
      }
      return false;
    }
    const int saved=dockSide;dockSide=side;
    cache.valid=measureWindow(r,false);dockSide=saved;cache.timer.restart();
    if(cache.valid)cache.rect=r;
    return cache.valid;
  }
  bool steamAbove(int place,float w,float h,vr::HmdMatrix34_t &pose,float &curve) {
    SteamRect r;return localSteamRect(r) && aboveRect(r,place,w,h,pose,curve);
  }
  float steamSpan(){SteamRect r;return localSteamRect(r)?r.span:0;}
  void invalidateSteamCandidates(){for(auto &cache:localCache){cache.valid=false;cache.timer.invalidate();}}
  void setDockPosition(const QString &position) {
    const int top=position=="top-left"?0:position=="top-center"?1:position=="top-right"?2:-1;
    if(placement.top!=top){placement.top=top;targetDirty=true;}
    setSide(position=="left"?-1:1);
  }
 private:
  bool steamRect(SteamRect &r) {
    if(monitorOn)return monitorRect(r);
    if (measureWindow(r)) {
      reportTarget(measuredKey);
      return true;
    }
    vr::VROverlayHandle_t bar = vr::k_ulOverlayHandleInvalid;
    vr::HmdVector2_t barScale{};
    vr::HmdMatrix34_t barReference{};
    if (allowBar && taskbar(bar, barScale, barReference) && overTaskbar(bar, barScale, barReference, r)) {
      reportTarget("valve.steam.gamepadui.bar (standing on the taskbar)");
      return true;
    }
    reportTarget("");
    return false;
  }
  // Upright, facing the way the taskbar faces, its bottom one gap above the taskbar's top edge
  // and its outer edge over the taskbar's end on the docked side; at the free panel's height.
  bool overTaskbar(vr::VROverlayHandle_t bar, vr::HmdVector2_t scale, const vr::HmdMatrix34_t &reference, SteamRect &r) {
    auto at = [&](float u, float v, V3 &p) {
      vr::HmdMatrix34_t m{};
      if (overlay->GetTransformForOverlayCoordinates(bar, vr::TrackingUniverseStanding,
            {{u * scale.v[0], v * scale.v[1]}}, &m) != vr::VROverlayError_None) return false;
      p = column(m, 3);
      return true;
    };
    const float s = float(dockSide);
    V3 left, right, topEnd;
    if (!at(0, 0.5f, left) || !at(1, 0.5f, right) || !at(s > 0 ? 1.0f : 0.0f, 1, topEnd)) return false;
    if (length(right - left) < 0.05f) return false;
    const V3 across = unit(right - left);
    V3 up = V3{0, 1, 0} - across * across.y;  // world up, square to the taskbar
    if (length(up) < 0.5f) return false;
    up = unit(up);
    const auto size = besideSize(false, placement.height);
    const float h = size.height, w = size.width;
    r = SteamRect{};
    r.overBar = true; r.side = dockSide; r.height = h; r.radius = 0; r.span = 0;
    r.y = up; r.x = across * s; r.z = cross(across, up);
    // layoutAttached centres the panel at edge + x * (gap + w / 2).
    r.edge = topEnd - r.x * (gap + w) + up * (gap + h / 2);
    r.target = bar; r.scale = scale; r.reference = reference;
    return true;
  }
  bool measureWindow(SteamRect &r,bool scan=true) {
    vr::VROverlayHandle_t target = vr::k_ulOverlayHandleInvalid;
    std::string key;
    for (const auto &candidate : targetKeys) {
      vr::VROverlayHandle_t handle = vr::k_ulOverlayHandleInvalid;
      if (overlay->FindOverlay(candidate.c_str(), &handle) == vr::VROverlayError_None &&
          overlay->IsOverlayVisible(handle)) { target = handle; key = candidate; break; }
    }
    if (target == vr::k_ulOverlayHandleInvalid) {
      key = "valve.steam.gamepadui.main";
      if (overlay->FindOverlay(key.c_str(), &target) != vr::VROverlayError_None ||
          !overlay->IsOverlayVisible(target)) {
        // Streamed and desktop frames are not Steam pages, and Steam's key for them is not
        // an OpenVR surface. Dock beside the largest window-like surface on screen instead.
        if(!scan)return false;
        target = largestVisibleWindow(key);
        if (target == vr::k_ulOverlayHandleInvalid) return false;
      }
    }
    measuredKey = key;
    vr::HmdVector2_t scale{};
    if (overlay->GetOverlayMouseScale(target, &scale) != vr::VROverlayError_None ||
        scale.v[0] < 1 || scale.v[1] < 1) return false;
    r.target = target; r.scale = scale;
    auto flat = [&](float u, float v, vr::HmdMatrix34_t &m) {
      return overlay->GetTransformForOverlayCoordinates(target, vr::TrackingUniverseStanding,
          {{u * scale.v[0], v * scale.v[1]}}, &m) == vr::VROverlayError_None;
    };
    vr::HmdMatrix34_t top{}, bottom{}, left{}, right{};
    if (!flat(0.5f, 0.5f, r.reference)) return false;
    if (!flat(1, 1, top) || !flat(1, 0, bottom) || !flat(0, 0.5f, left) || !flat(1, 0.5f, right)) return false;
    // Everything below is measured in the window's own frame, so a window tilted up or down
    // (or rolled) gets a panel tilted the same way.
    V3 vertical = column(top, 3) - column(bottom, 3);
    if (vertical.y < 0) vertical = vertical * -1.0f;  // the panel never hangs upside down
    r.height = length(vertical);
    const float windowWidth = length(column(right, 3) - column(left, 3));
    if (!(r.height > 0.05f && r.height < 5.0f && windowWidth > 0.05f)) return false;
    r.y = unit(vertical);
    auto level = [&](V3 v) { return v - r.y * dot(v, r.y); };  // the part of v across the window's up
    const V3 flatZ = unit(level(column(top, 2)));
    const V3 flatX = unit(cross(r.y, flatZ));
    if (!(length(flatX) > 0.5f && length(flatZ) > 0.5f)) return false;
    const float s = float(dockSide);
    r.side = dockSide;
    r.edge = column(s > 0 ? right : left, 3); r.x = flatX * s; r.z = flatZ;
    // GetTransformForOverlayCoordinates describes Steam's nominal flat plane. At a
    // small Dashboard size its edge coordinate can be well past the visible edge;
    // at a large size it can be inside the visible Dashboard. Find the last ray
    // which intersects the rendered surface instead of assuming u=0 or u=1 is the edge.
    const V3 flatLeft = column(left, 3), flatSpan = column(right, 3) - flatLeft;
    r.look = flatZ;
    auto intersectFrom = [&](V3 from, vr::VROverlayIntersectionResults_t &result) {
      vr::VROverlayIntersectionParams_t params{};
      params.eOrigin = vr::TrackingUniverseStanding;
      from = from + flatZ * 1.0f;
      params.vSource = {{from.x, from.y, from.z}};
      params.vDirection = {{-flatZ.x, -flatZ.y, -flatZ.z}};
      return overlay->ComputeOverlayIntersection(target, &params, &result);
    };
    auto intersect = [&](float u, vr::VROverlayIntersectionResults_t &result) {
      return intersectFrom(flatLeft + flatSpan * u, result);
    };
    vr::VROverlayIntersectionResults_t edgeHit{}, middleHit{};
    if (!intersect(0.5f, middleHit)) return true;  // nominal plane only
    edgeHit = middleHit;
    float inside = 0.5f, outside = 0.5f;
    for (int i = 1; i <= 20; ++i) {
      const float u = 0.5f + s * i * 0.1f;
      vr::VROverlayIntersectionResults_t hit{};
      if (!intersect(u, hit)) { outside = u; break; }
      inside = u;
      edgeHit = hit;
    }
    if (outside != inside) {
      for (int i = 0; i < 12; ++i) {
        const float middle = (inside + outside) * 0.5f;
        vr::VROverlayIntersectionResults_t hit{};
        if (intersect(middle, hit)) { inside = middle; edgeHit = hit; }
        else outside = middle;
      }
    }
    auto point = [](const vr::VROverlayIntersectionResults_t &hit) {
      return V3{hit.vPoint.v[0], hit.vPoint.v[1], hit.vPoint.v[2]};
    };
    r.edge = point(edgeHit);
    // The opposite rendered edge, for the window's width along its surface.
    V3 otherEdge = column(s > 0 ? left : right, 3);
    {
      float in = 0.5f, out = 0.5f;
      vr::VROverlayIntersectionResults_t otherHit = middleHit;
      for (int i = 1; i <= 20; ++i) {
        const float u = 0.5f - s * i * 0.1f;
        vr::VROverlayIntersectionResults_t hit{};
        if (!intersect(u, hit)) { out = u; break; }
        in = u; otherHit = hit;
      }
      if (out != in) for (int i = 0; i < 10; ++i) {
        const float middle = (in + out) * 0.5f;
        vr::VROverlayIntersectionResults_t hit{};
        if (intersect(middle, hit)) { in = middle; otherHit = hit; } else out = middle;
      }
      otherEdge = point(otherHit);
    }
    r.span = length(level(otherEdge - r.edge));
    // Rendered top and bottom, just inside the edge. The flat transform understates
    // the rendered height, and Steam's floating footer sits below the window.
    {
      const float inward = s > 0 ? std::max(0.5f, inside - 0.01f) : std::min(0.5f, inside + 0.01f);
      const V3 base = flatLeft + flatSpan * inward;
      auto hitsAt = [&](float offset) {
        vr::VROverlayIntersectionResults_t result{};
        return intersectFrom(base + r.y * offset, result);
      };
      float bounds[2] = {0, 0};
      bool measured = true;
      for (int side = 0; side < 2; ++side) {
        const float sign = side == 0 ? 1.0f : -1.0f;
        float in = 0, out = 0;
        for (int i = 1; i <= 80; ++i) {
          const float offset = sign * i * 0.025f;
          if (!hitsAt(offset)) { out = offset; break; }
          in = offset;
        }
        if (out == 0) { measured = false; break; }  // never left the surface: keep nominal height
        for (int i = 0; i < 12; ++i) {
          const float middle = (in + out) * 0.5f;
          if (hitsAt(middle)) in = middle; else out = middle;
        }
        bounds[side] = in;
      }
      const float rendered = bounds[0] - bounds[1];
      if (measured && rendered > 0.05f && rendered < 5.0f) {
        r.height = rendered;
        // Move the edge point to the rendered mid-height.
        r.edge = r.edge + r.y * ((bounds[0] + bounds[1]) / 2 - dot(r.edge - base, r.y));
      }
    }
    // Fit the cylinder (its axis along the window's up) through the middle, three-quarter
    // and edge hits, working in the plane across that axis.
    vr::VROverlayIntersectionResults_t quarterHit{};
    if (std::abs(inside - 0.5f) > 0.1f && intersect((0.5f + inside) / 2, quarterHit)) {
      const V3 a = point(middleHit), b = point(quarterHit), c = r.edge;
      const float ax = dot(a, flatX), az = dot(a, flatZ), bx = dot(b, flatX), bz = dot(b, flatZ),
                  cx = dot(c, flatX), cz = dot(c, flatZ);
      const float d = 2 * (ax * (bz - cz) + bx * (cz - az) + cx * (az - bz));
      if (std::abs(d) > 1e-6f) {
        const float a2 = ax * ax + az * az, b2 = bx * bx + bz * bz, c2 = cx * cx + cz * cz;
        const float centreX = (a2 * (bz - cz) + b2 * (cz - az) + c2 * (az - bz)) / d;
        const float centreZ = (a2 * (cx - bx) + b2 * (ax - cx) + c2 * (bx - ax)) / d;
        const V3 axis = flatX * centreX + flatZ * centreZ + r.y * dot(c, r.y);
        const V3 out = c - axis;
        const float radius = length(out);
        const V3 tangent = unit(cross(r.y, unit(out)));
        // Concave toward the viewer, and curved enough to matter (< 20 m radius).
        if (radius > 0.3f && radius < 20.0f && dot(unit(out), flatZ) < 0) {
          r.axis = axis;
          r.radius = radius;
          r.x = dot(tangent, flatX * s) > 0 ? tangent : tangent * -1.0f;
          r.z = cross(r.x * s, r.y);
          const float between = std::clamp(dot(unit(out), unit(level(otherEdge - axis))), -1.0f, 1.0f);
          r.span = std::acos(between) * radius;
          return true;
        }
      }
    }
    // Flat (or unmeasurable) surface: face the same way as Steam's plane.
    const V3 surfaceZ = unit(level(V3{edgeHit.vNormal.v[0], edgeHit.vNormal.v[1], edgeHit.vNormal.v[2]}));
    if (dot(surfaceZ, flatZ) > 0.3f) {
      r.x = unit(cross(r.y, surfaceZ)) * s;
      r.z = cross(r.x * s, r.y);
    }
    return true;
  }
  // OpenVR has no call that lists surfaces, but handles are an index plus a small counter,
  // so nearby handles can be asked for their keys. Scanned at most every two seconds.
  vr::VROverlayHandle_t largestVisibleWindow(std::string &key) {
    if (sinceScan.isValid() && sinceScan.elapsed() < 2000) {
      if (scanned != vr::k_ulOverlayHandleInvalid && overlay->IsOverlayVisible(scanned)) { key = scannedKey; return scanned; }
      return vr::k_ulOverlayHandleInvalid;
    }
    sinceScan.start();
    scanned = vr::k_ulOverlayHandleInvalid; scannedKey.clear(); visibleKeys.clear();
    static const char *accessories[] = {"com.framework.", ".thumb", ".layer", "gamepadui.bar", "floatingfooter",
      "tooltip", "keyboard", "notifications", "volumelevel", "frame.menu", "system.pointer", "cursor", "toast",
      "XRService", "HeadsetView", "system."};
    float best = 0;
    for (uint64_t index = 0; index < 192; ++index)
      for (uint64_t counter = index; counter < index + 48; ++counter) {
        const vr::VROverlayHandle_t candidate = (counter << 32) | index;
        char name[vr::k_unVROverlayMaxKeyLength] = {};
        vr::EVROverlayError error = vr::VROverlayError_None;
        if (!overlay->GetOverlayKey(candidate, name, sizeof(name), &error) || error != vr::VROverlayError_None) continue;
        if (!overlay->IsOverlayVisible(candidate)) break;
        const std::string found(name);
        if (visibleKeys.size() < 600) visibleKeys += (visibleKeys.empty() ? "" : ", ") + found;
        if (std::any_of(std::begin(accessories), std::end(accessories),
                        [&](const char *part) { return found.find(part) != std::string::npos; })) break;
        float metres = 0;
        overlay->GetOverlayWidthInMeters(candidate, &metres);
        if (metres > best && metres >= 0.5f) { best = metres; scanned = candidate; scannedKey = found; }
        break;
      }
    key = scannedKey;
    return scanned;
  }
  // One line in the service log whenever the dock target changes, with what was on screen.
  void reportTarget(const std::string &key) {
    if (key == reportedKey) return;
    reportedKey = key;
    sendLine(QJsonObject{{"type", "log"}, {"text", QString::fromStdString(
        (key.empty() ? std::string("Dock found no window to attach to") : "Dock target: " + key) +
        (visibleKeys.empty() ? "" : " (visible: " + visibleKeys + ")"))}});
  }
  bool monitorRect(SteamRect &r) {
    if(!monitorOn || !sinceMonitor.isValid() || sinceMonitor.elapsed()>750)return false;
    return targetRect(monitorFollow.sample(QDateTime::currentMSecsSinceEpoch()),dockSide,r);
  }
  QJsonArray monitorCandidates;QElapsedTimer sinceCandidates;
  bool monitorOn=false,monitorSavedAttach=false;
  int monitorSavedSide=1,monitorSavedTop=-1;
  QJsonObject monitorTarget;QElapsedTimer sinceMonitor;
  MonitorFollow monitorFollow;
  void setAttached(bool on) {
    if (!on && appliedCurvature != 0.0f) {
      overlay->SetOverlayCurvature(handle, 0.0f); appliedCurvature = 0.0f;
    }
    if (on == attachedNow) return;
    attachedNow = on;
    if (changed) changed();
  }
  // Leaves a dock at the free size, the edge that was by the window (or on its top) staying put.
  void becomeFree() {
    const bool was = attachedNow;
    setAttached(false);
    if (!was || !anchored) return;
    const float w = placement.width, h = placement.height;
    if (std::abs(w - width) < 0.0005f && std::abs(h - height) < 0.0005f) return;
    const V3 x = column(current, 0), y = column(current, 1), c = column(current, 3);
    const V3 centre = placement.top >= 0 ? c + y * ((h - height) / 2)
                                         : c + x * (float(last.side > 0 ? 1 : -1) * (w - width) / 2) + y * ((height - h) / 2);
    setSize(w, h, centre);
  }
  void applySize() {
    overlay->SetOverlayWidthInMeters(handle, width);
    if (resized) resized();
  }
  static bool pose(vr::TrackedDeviceIndex_t device, vr::TrackedDevicePose_t &out) {
    vr::IVRSystem *system = vr::VRSystem();
    if (!system || device >= vr::k_unMaxTrackedDeviceCount) return false;
    vr::TrackedDevicePose_t poses[vr::k_unMaxTrackedDeviceCount];
    system->GetDeviceToAbsoluteTrackingPose(vr::TrackingUniverseStanding, 0, poses, vr::k_unMaxTrackedDeviceCount);
    out = poses[device];
    return out.bPoseIsValid;
  }
  vr::TrackedDeviceIndex_t pointerDevice(vr::TrackedDeviceIndex_t device) const {
    vr::IVRSystem *system = vr::VRSystem();
    if (!system) return vr::k_unTrackedDeviceIndexInvalid;
    auto controller = [&](vr::TrackedDeviceIndex_t d) {
      return d < vr::k_unMaxTrackedDeviceCount &&
             system->GetTrackedDeviceClass(d) == vr::TrackedDeviceClass_Controller;
    };
    if (controller(device)) return device;
    if (controller(overlay->GetPrimaryDashboardDevice())) return overlay->GetPrimaryDashboardDevice();
    for (auto role : {vr::TrackedControllerRole_RightHand, vr::TrackedControllerRole_LeftHand}) {
      const auto d = system->GetTrackedDeviceIndexForControllerRole(role);
      if (controller(d)) return d;
    }
    return vr::k_unTrackedDeviceIndexInvalid;
  }
  bool setTransform(const vr::HmdMatrix34_t &transform) {
    current = transform;
    vr::HmdMatrix34_t shown = current;
    if (cropTop > 0) {
      const V3 centre = column(current, 3) - column(current, 1) * (cropTop / 2);
      shown.m[0][3] = centre.x; shown.m[1][3] = centre.y; shown.m[2][3] = centre.z;
    }
    return overlay->SetOverlayTransformAbsolute(handle, vr::TrackingUniverseStanding, &shown)
        == vr::VROverlayError_None;
  }
  void setSize(float w, float h, V3 center) {
    width = w; height = h;
    current.m[0][3] = center.x; current.m[1][3] = center.y; current.m[2][3] = center.z;
    if (anchored) setTransform(current);
    applySize();
  }

  vr::IVROverlay *overlay;
  vr::VROverlayHandle_t handle;
  std::vector<std::string> targetKeys;
  bool targetDirty = false;
  int dockSide = 1, rowOffset = 0;
  float gap = 0.03f, barGap = 0.03f;
  std::string measuredKey;
  vr::HmdMatrix34_t current = fromAxes({1, 0, 0}, {0, 1, 0}, {0, 0, 1}, {});
  float width = 0.48f, height = 0.576f, startWidth = 0.48f, startHeight = 0.576f;
  // `lagging`: a free edge is (or was just) dragged and the surface still shows an earlier size;
  // `target*`: the size dragged to.
  bool lagging = false;
  float targetW = 0.48f, targetH = 0.576f, limitW = 0.0f, limitH = 0.0f;
  bool anchored = false, attachedNow = false;
  // `awayNow`: see away(). `allowBar`: with no window, the panel may stand on Steam's taskbar
  // (true from opening until it docks to a window).
  bool awayNow = false, allowBar = true;
  float appliedCurvature = -1.0f, cropTop = 0.0f;
  bool onCanvas = false;
  SteamRect last;
  V3 anchorOrigin, anchorForward{0, 0, -1}, anchorRight{1, 0, 0};
  bool triggerSeen=false;
  Mode mode = None;
  vr::TrackedDeviceIndex_t grabDevice = vr::k_unTrackedDeviceIndexInvalid;
  V3 hitLocal, hitInController, topLeft, axisX, axisY, gripFromCorner;
  QElapsedTimer sinceGrabEvent, sinceTrack, sinceMotion, sinceScan, sinceWindowSized;
  vr::VROverlayHandle_t scanned = vr::k_ulOverlayHandleInvalid;
  std::string scannedKey, visibleKeys, reportedKey;
};
