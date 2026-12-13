// M2 physical monitors: one capture session, one overlay per source. Only this process connects to OpenVR, once per session.
// Capture, upload and the desktop's input differ by platform (screens_capture_portal.hpp with
// screens_texture.hpp on Linux, screens_capture_windows.hpp with screens_texture_d3d11.hpp on
// Windows); everything else here is shared.
#include "screens_session.hpp"
#ifdef _WIN32
#include "screens_texture_d3d11.hpp"
#include "screens_capture_windows.hpp"
#else
#include "screens_texture.hpp"
#include "screens_capture_portal.hpp"
#endif
#include "screens_arrange_vr.hpp"
#include "screens_dock_points.hpp"
#include "screens_config.hpp"
#include "screens_budget.hpp"
#include "screens_network_budget.hpp"
#include "screens_state.hpp"
#include "screens_attachments.hpp"
#include "screens_source.hpp"
#include "screens_chrome.hpp"
#include "screens_icon.hpp"
#include "screens_desktop.hpp"
#include "screens_cursor.hpp"
#include "screens_compositor_guard.hpp"
#include "../../native/monitor_tracking.hpp"
#include <QCoreApplication>
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QJsonDocument>
#include <QJsonArray>
#include <QJsonObject>
#include <QLocalServer>
#include <QLocalSocket>
#include <QLockFile>
#include <QSaveFile>
#include <QTimer>
#include <QUuid>
#include <atomic>
#include <chrono>
#include <cmath>
#include <condition_variable>
#include <mutex>
#include <memory>
#include <stdexcept>
#include <thread>

struct ExtraCapture {
  explicit ExtraCapture(Session &root):group(&root.quit){}
  Session group;bool retired=false;
  std::unique_ptr<Capture> capture;
  std::thread worker;
};

static void render(Shared &s, vr::IVROverlay *overlay, vr::VROverlayHandle_t handle, ScreensUploader &uploader) noexcept {
  // Allocations, GPU waits and uploads never block the thread that polls VREvent_Quit.
  // All monitors share an uploader that outlives these threads: its Vulkan device must stay
  // alive until the overlay is destroyed and OpenVR is shut down (SteamVR's client still holds
  // its copy of the last image on that device; destroying the device first aborted every Quit).
  std::vector<uint8_t> frame;int frameWidth=0,frameHeight=0;
  try {
    while (!s.quit && !s.retired) {
      {
        std::unique_lock<std::mutex> lock(s.mutex);
        s.cv.wait_for(lock, std::chrono::milliseconds(200), [&] { return s.quit || s.retired || (s.pending && s.wanted); });
        if (s.quit || s.retired) break;
        if (!s.pending || !s.wanted) continue;
        frame.swap(s.latest);frameWidth=s.width;frameHeight=s.height; s.pending = false;
      }
      {
        std::unique_lock<std::mutex> once(uploader.mutex);
        uploader.vrLock=&vrLock;
        if (!uploader.attempted) {
          std::lock_guard<std::mutex> guard(vrLock);
          if(s.quit)break;
          if(!s.wanted)continue;
          uploader.init(screens::maxWidth,screens::maxHeight,screens::maxPixels);
        }
      }
      // Each monitor uploads on its own thread at once: the uploader locks only what is shared.
      bool deferred=false;
      const bool ok=uploader.ready && uploader.upload(overlay,handle,frame.data(),frameWidth,frameHeight,&s.quit,&s.wanted,deferred);
      if (!ok) {
        if(s.quit)break;
        if(deferred)continue;
        if(!s.wanted)continue;
        s.fail("Monitor GPU upload unavailable. Quit and start SteamVR normally to retry.");break;
      }
      {std::lock_guard<std::mutex> lock(s.mutex);s.texture=ScreensUploader::kind;}
      ++s.submitted; s.frameReady = true;
    }
  } catch (...) { s.fail("texture worker failed"); }
  // Graphics resources and the connection are held through errors; main releases them after Quit.
  while (!s.quit && !s.retired) std::this_thread::sleep_for(std::chrono::milliseconds(200));
  s.rendererStopped=true;
}

// Rigid 3x4 transforms (rotation and translation), for monitors carried on a device.
static screens::Matrix composeRigid(const screens::Matrix &a,const screens::Matrix &b) {
  screens::Matrix out;
  for(int r=0;r<3;++r){
    for(int c=0;c<4;++c){out.m[r][c]=0;for(int k=0;k<3;++k)out.m[r][c]+=a.m[r][k]*b.m[k][c];}
    out.m[r][3]+=a.m[r][3];
  }
  return out;
}
static screens::Matrix invertRigid(const screens::Matrix &m) {
  screens::Matrix out;
  for(int r=0;r<3;++r){for(int c=0;c<3;++c)out.m[r][c]=m.m[c][r];
    out.m[r][3]=-(m.m[0][r]*m.m[0][3]+m.m[1][r]*m.m[1][3]+m.m[2][r]*m.m[2][3]);}
  return out;
}
// Where a monitor first goes when carried: in front of the eyes on the Visor; above the wrist,
// facing back along the arm, on a Bracer's hand.
static screens::Layout firstMountPlace(const QString &mount) {
  screens::Layout l;l.x=0;l.yaw=0;l.pitch=0;l.roll=0;
  if(mount=="visor"){l.y=-0.05f;l.z=-1.0f;}else{l.y=0.20f;l.z=0.06f;l.pitch=-20;}
  return l;
}
struct Monitor {
  monitor_input::Pointer pointer;
  std::shared_ptr<Shared> state;
  ScreenConfig settings;
  vr::VROverlayHandle_t handle = vr::k_ulOverlayHandleInvalid;
  std::unique_ptr<ScreensArrange> arranger;
  ScreensChrome chrome;
  std::thread renderer;
  bool shown=false, geometryValid=false, dirty=false, dockHint=false, inView=true;
  QString dockSpot;  // the Bracer dock point ("left/panel") it will dock on if let go now
  float appliedCurvature=0;
  int64_t lastChange=0;
  vr::HmdMatrix34_t pose{};
  // Carried with the wearer (settings.mount): the device it rides on this frame, and that device's
  // place in the room. Its overlays are placed on that device, so they move with it at once.
  vr::TrackedDeviceIndex_t anchor=vr::k_unTrackedDeviceIndexInvalid;
  screens::Matrix anchorPose;
  // Docked and its carrier tracked; carried: placed on the carrier, which it isn't while held
  // (`loose`: free in the room, so turning the carrier doesn't turn it, until it is let go).
  bool loose=false;
  bool docked() const {return anchor!=vr::k_unTrackedDeviceIndexInvalid && settings.mountAt.has_value();}
  bool carried() const {return docked() && !loose;}
  // Where it is on the carrier, from where it is in the room.
  void rebase() {
    const auto local=composeRigid(invertRigid(anchorPose),screens::frame({settings.x,settings.y,settings.z,settings.yaw,settings.width,settings.curvature,settings.pitch,settings.roll}));
    screens::Layout l;screens::angles(local,l);
    l.x=std::clamp(local.m[0][3],-3.f,3.f);l.y=std::clamp(local.m[1][3],-3.f,3.f);l.z=std::clamp(local.m[2][3],-3.f,3.f);
    l.yaw=std::remainder(l.yaw,360.f);l.pitch=std::clamp(l.pitch,-90.f,90.f);l.roll=std::remainder(l.roll,360.f);
    settings.mountAt=l;
  }
  // Its room place, from where it is on the device (each frame while carried; not saved).
  void follow() {
    const auto world=composeRigid(anchorPose,screens::frame(*settings.mountAt));
    settings.x=std::clamp(world.m[0][3],-10.f,10.f);settings.y=std::clamp(world.m[1][3],0.f,5.f);settings.z=std::clamp(world.m[2][3],-10.f,10.f);
    screens::Layout l;screens::angles(world,l);
    settings.yaw=std::remainder(l.yaw,360.f);settings.pitch=std::clamp(l.pitch,-90.f,90.f);settings.roll=std::remainder(l.roll,360.f);
    std::memcpy(pose.m,world.m,sizeof(pose.m));
  }
  // Moved in the room while carried (dragged): where it is on the device follows.
  void moved(vr::IVROverlay *overlay) {
    if(carried())rebase();
    apply(overlay);
  }
  void apply(vr::IVROverlay *overlay) {
    auto matrix=screens::frame({settings.x,settings.y,settings.z,settings.yaw,settings.width,settings.curvature,settings.pitch,settings.roll});
    vr::EVROverlayError placed=vr::VROverlayError_None;
    if(carried()){
      const auto local=screens::frame(*settings.mountAt);
      vr::HmdMatrix34_t relative{};std::memcpy(relative.m,local.m,sizeof(relative.m));
      placed=overlay->SetOverlayTransformTrackedDeviceRelative(handle,anchor,&relative);
      matrix=composeRigid(anchorPose,local);
    }
    vr::HmdMatrix34_t next{};std::memcpy(next.m,matrix.m,sizeof(next.m));
    if(!carried())placed=overlay->SetOverlayTransformAbsolute(handle,vr::TrackingUniverseStanding,&next);
    if (placed!=vr::VROverlayError_None ||
        overlay->SetOverlayWidthInMeters(handle,settings.width)!=vr::VROverlayError_None ||
        overlay->SetOverlayAlpha(handle,settings.opacity)!=vr::VROverlayError_None) {
      geometryValid=false; throw std::runtime_error("monitor geometry update failed");
    }
    if(settings.curvature!=appliedCurvature) {
      if(overlay->SetOverlayCurvature(handle,settings.curvature)!=vr::VROverlayError_None)
        {geometryValid=false;throw std::runtime_error("monitor curvature update failed");}
      appliedCurvature=settings.curvature;
    }
    pose=next; geometryValid=true;
  }
  QJsonObject target() const {
    QJsonArray matrix; for (const auto &row:pose.m) matrix.append(QJsonArray{row[0],row[1],row[2],row[3]});
    const auto key="com.framework.screen."+settings.id.mid(8);
    return {{"id",settings.id},{"overlay_key",key},{"kind",state->kind},{"visible",shown},
        {"attachment_support",settings.curvature>0 ? "cylinder-v1" : "flat-v1"},{"curvature",settings.curvature},{"width_m",settings.width},
        {"height_m",settings.width*state->height.load()/state->width.load()},
        {"pixels",QJsonArray{state->width.load(),state->height.load()}},{"pose",matrix}};
  }
};
// Only the curvature differs: a bend, which keeps the middle where it is (screens::recurve).
static bool onlyCurvature(const screens::Layout &a,const screens::Layout &b) {
  return a.curvature!=b.curvature && a.x==b.x && a.y==b.y && a.z==b.z && a.yaw==b.yaw && a.width==b.width && a.pitch==b.pitch && a.roll==b.roll;
}
template<class A,class B> static void copyGeometry(A &to,const B &from) {
  to.x=from.x; to.y=from.y; to.z=from.z; to.yaw=from.yaw; to.width=from.width; to.opacity=from.opacity;to.curvature=from.curvature;
  to.pitch=from.pitch;to.roll=from.roll;
}

int main(int argc,char **argv) {
#ifdef _WIN32
  // Desktop pixels for capture, the cursor and SendInput, on every display whatever its scale.
  SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);
#endif
  QCoreApplication app(argc,argv);
#ifdef _WIN32
  // Uninstall: FrameWork's own virtual monitors off the desktop. The installer, after adding the
  // driver, takes off the monitor Windows attaches for it a few seconds later (--detach-virtual-all).
  if(app.arguments().contains("--detach-virtual"))return windows_capture::detachVirtual(false)?0:1;
  if(app.arguments().contains("--detach-virtual-all"))return windows_capture::detachNewDriverMonitor()?0:1;
#endif
  Config config;
  try { config=readConfig(); } catch(const std::exception &e) { std::fprintf(stderr,"%s\n",e.what()); return 2; }
  if (!config.enabled) return 0;
  // FrameWork's icon for the header: this PC's copy, beside the helper's folder. Its 64-unit
  // viewBox at about 60 pixels: an octagon framed as in the icon is as wide as the marks beside it.
  loadFrameworkIcon(QCoreApplication::applicationDirPath()+"/../framework-template.svg",64.f*27.f/29.f);
  if (!app.arguments().contains("--steamvr")) {
    std::fprintf(stderr,"Enable Screens while SteamVR is stopped, then let SteamVR launch it.\n"); return 2;
  }
  using namespace screens_platform;
  if (!privateDir(stateDir()) || !privateDir(runtimeDir())) return 2;
  QLockFile lock(runtimeDir()+"/screens.lock"); lock.setStaleLockTime(0);
  if (!lock.tryLock(0)) return 2;
  QLocalServer server; server.setSocketOptions(QLocalServer::UserAccessOption);
  const QString socket=controlServerName();
  QLocalServer::removeServer(socket); if (!server.listen(socket)) return 2;
  catchStopSignals();
  vr::EVRInitError error=vr::VRInitError_None;
  auto *system=vr::VR_Init(&error,vr::VRApplication_Overlay);
  if (error!=vr::VRInitError_None || !system) {
    std::fprintf(stderr,"Screens OpenVR initialization failed (%d); no retry.\n",int(error)); return 2;
  }
  Session session;
  auto *overlay=vr::VROverlay();
  vr::VROverlayHandle_t placeholder=vr::k_ulOverlayHandleInvalid;
  std::unique_ptr<Capture> capture; std::thread captureThread;
  std::vector<std::unique_ptr<ExtraCapture>> extraCaptures;
  ScreensUploader uploader;
  std::vector<std::unique_ptr<Monitor>> monitors;
  std::set<Shared *> adopted;
  screens::Links links;ScreensTheme theme;theme.read();
  ControlAttachments controlAttachments;DockOutlines dockOutlines;
  try{links=readLinks();}catch(const std::exception &e){std::fprintf(stderr,"%s; links ignored\n",e.what());}
  int sessionFps=144;
  const int selectionRevision=config.selectionRevision;
  const QString runtimeSession=QUuid::createUuid().toString(QUuid::Id128);
  qint64 sequence=0, spaceRevision=0;bool capturePaused=false;
  // The playspace is checked once the headset is tracked: at start, and after SteamVR reports a
  // reset or a changed universe (screens_space.hpp).
  bool spacePending=true;qint64 placementCarries=0,placementRestores=0;
  QJsonObject tracking;int64_t trackingAt=0;
  auto passive=[&](vr::VROverlayHandle_t h) {
    if (overlay->SetOverlayInputMethod(h,vr::VROverlayInputMethod_None)!=vr::VROverlayError_None ||
        overlay->SetOverlayFlag(h,vr::VROverlayFlags_MakeOverlaysInteractiveIfVisible,false)!=vr::VROverlayError_None)
      throw std::runtime_error("could not enforce passive monitor input");
  };
  ScreensLaser laser(overlay);
  ScreensInput controllerInput;
  monitor_input::Arbiter desktopArbiter;monitor_input::LaserOwner desktopLaser;ScreensCursor desktopCursor;ScreensCompositorGuard compositorGuard;
  Monitor *desktopMotionTarget=nullptr;
  // Quit, failures: hand the controllers back without letting an OpenVR error stop the release.
  auto releaseInput=[&](vr::VROverlayHandle_t h) {
    if (!h) return;
    overlay->SetOverlayFlag(h,vr::VROverlayFlags_MakeOverlaysInteractiveIfVisible,false);
    overlay->SetOverlayInputMethod(h,vr::VROverlayInputMethod_None);
  };
  // Reserve the legacy key before capture. Startup errors still retain the one connection.
  try {
    monitors.reserve(kMaxActiveScreens);
    extraCaptures.reserve(8);
    vr::VRApplications()->IdentifyApplication(uint32_t(QCoreApplication::applicationPid()),"com.framework.screens");
    if (!overlay || overlay->CreateOverlay("com.framework.screen.0","FrameWork Monitor",&placeholder)!=vr::VROverlayError_None)
      throw std::runtime_error("could not create monitor overlay");
    passive(placeholder);
    if(!compositorGuard.apply(vr::VRSettings()))throw std::runtime_error("SteamVR floor-reflection crash protection failed; disable floor reflections before sharing monitors");
    const auto manifest=QCoreApplication::applicationDirPath()+"/input-r18/actions.json";
    if(QFileInfo::exists(manifest) && !controllerInput.initialize(vr::VRInput(),manifest.toUtf8().constData()))
      std::fprintf(stderr,"Monitor action input unavailable (%d)\n",controllerInput.lastError());
    const float refresh=system->GetFloatTrackedDeviceProperty(vr::k_unTrackedDeviceIndex_Hmd,vr::Prop_DisplayFrequency_Float);
    if (std::isfinite(refresh) && refresh>=1) sessionFps=std::min(sessionFps,int(refresh));
    capture=std::make_unique<Capture>(session,sessionFps,selectionRevision);
    captureThread=std::thread([&]{capture->run();});
  } catch(const std::exception &e) {session.fail(QString::fromUtf8(e.what()));}
  catch(...) {session.fail("Screens startup failed; waiting for SteamVR quit");}
  QString frameworkScreen;quint64 frameworkRequest=0;int64_t frameworkAt=0;
  auto allStreams=[&] {
    auto states=session.list();
    for(auto &extra:extraCaptures){auto added=extra->group.list();states.insert(states.end(),added.begin(),added.end());}
    return states;
  };
  auto failAll=[&](const QString &message){session.fail(message);for(auto &extra:extraCaptures)extra->group.fail(message);};
  auto addVirtuals=[&] {
    if(capturePaused)return;
    {std::lock_guard<std::mutex> guard(session.mutex);if(session.phase!="capturing" || !session.error.isEmpty())return;}
    const auto primary=session.list();int initial=0;for(const auto &state:primary)if(state->kind=="virtual")++initial;
    const int wanted=std::max(0,config.virtualCount-initial);
    const int active=std::count_if(extraCaptures.begin(),extraCaptures.end(),[](const auto &extra){return !extra->retired;});
    if(active>=wanted || allStreams().size()>=kMaxActiveScreens)return;
    for(const auto &extra:extraCaptures)if(!extra->retired){std::lock_guard<std::mutex> guard(extra->group.mutex);
      if(extra->group.phase!="capturing" && extra->group.phase!="error")return;}
    size_t index=extraCaptures.size();
    for(size_t i=0;i<extraCaptures.size();++i)if(extraCaptures[i]->retired){if(!extraCaptures[i]->group.finished)return;index=i;break;}
    auto extra=std::make_unique<ExtraCapture>(session);const QString slot=QString::number(index+1);
    extra->capture=std::make_unique<Capture>(extra->group,sessionFps,0,slot);
    auto *item=extra.get();
    if(index<extraCaptures.size()){if(extraCaptures[index]->worker.joinable())extraCaptures[index]->worker.join();extraCaptures[index]=std::move(extra);}
    else extraCaptures.push_back(std::move(extra));
    try{item->worker=std::thread([item]{item->capture->run();});}
    catch(...){item->group.fail("could not start this virtual monitor capture");}
  };
  auto persist=[&](Monitor &m) {
    Config fresh=readConfig();
    auto found=std::find_if(fresh.screens.begin(),fresh.screens.end(),[&](const auto &v){return v.id==m.settings.id;});
    if (found==fresh.screens.end()) throw std::runtime_error("saved monitor identity disappeared during movement");
    copyGeometry(*found,m.settings);
    if(found->mount==m.settings.mount)found->mountAt=m.settings.mountAt;
    if (found->id=="monitor-0") copyGeometry(fresh,*found);
    writeConfig(fresh); config=fresh;
    const auto anchor=m.anchor;m.settings=*found; m.dirty=false;
    if(anchor!=vr::k_unTrackedDeviceIndexInvalid && m.settings.mountAt)m.follow();
  };
  auto linkedNodes=[&]{std::vector<screens::LinkedScreen> nodes;
    for(const auto &m:monitors){if(m->state->retired)continue;const auto &s=m->settings;
      nodes.push_back({s.id.toStdString(),{s.x,s.y,s.z,s.yaw,s.width,s.curvature,s.pitch,s.roll},
          m->state->width>0?float(m->state->height.load())/m->state->width.load():0.5625f,m->shown,!config.arrange||s.locked});}
    return nodes;};
  auto groupLocked=[&](const std::string &id){const auto group=screens::component(links,id);
    return !config.arrange || std::any_of(monitors.begin(),monitors.end(),[&](const auto &other){return !other->state->retired && group.count(other->settings.id.toStdString()) && other->settings.locked;});};
  auto headerFor=[&](const Monitor &m){
    const auto id=m.settings.id.toStdString();
    const auto placement=screens::groupHeader(linkedNodes(),links,id);
    monitor_controls::Header<screens::Matrix> header;
    header.pose=screens::frame(placement.layout);header.width=placement.layout.width;header.height=placement.height;header.curvature=placement.layout.curvature;
    header.enabled=placement.owner==id;
    header.lock=m.settings.lockPlace;
    // Docked: controls in step with the monitor's size; on a Bracer, over it, clear of the hand.
    if(m.docked()){header.carried=true;header.scale=monitor_controls::carriedScale(m.settings.width);header.above=m.settings.mount!="visor";}
    return header;
  };
  // Docked on the Visor or a Bracer ("left"/"right"), or back in the room (""): saved at once. It
  // goes back to where (and how big) it last was there (screens_config remount), else docked it
  // takes its first place on its new carrier, or `at` (a Bracer's dock point) when given.
  auto setMount=[&](Monitor &m,const QString &mount,int64_t now,std::optional<screens::Layout> at={}){
    if(m.dirty)persist(m);
    Config fresh=readConfig();
    auto found=std::find_if(fresh.screens.begin(),fresh.screens.end(),[&](const auto &v){return v.id==m.settings.id;});
    if(found==fresh.screens.end())return;
    copyGeometry(*found,m.settings);
    if(found->mount==m.settings.mount)found->mountAt=m.settings.mountAt;
    remount(*found,mount);
    if(at){found->mountAt=*at;found->width=at->width;}
    if(found->id=="monitor-0")copyGeometry(fresh,*found);
    writeConfig(fresh);config=fresh;m.settings=*found;m.dirty=false;m.lastChange=now;
    m.anchor=vr::k_unTrackedDeviceIndexInvalid;m.loose=false;m.apply(overlay);
    std::fprintf(stderr,"Monitor %s %s\n",qPrintable(m.settings.id),mount.isEmpty()?"undocked":qPrintable("docked on the "+mount));
  };
  auto applyLinked=[&](const std::vector<screens::LinkedScreen> &nodes,int64_t now){
    for(auto &m:monitors){const int i=screens::index(nodes,m->settings.id.toStdString());if(i<0)continue;
      const auto &l=nodes[i].layout;const auto &s=m->settings;
      if(l.x==s.x && l.y==s.y && l.z==s.z && l.yaw==s.yaw && l.width==s.width && l.curvature==s.curvature && l.pitch==s.pitch && l.roll==s.roll)continue;
      m->settings.x=l.x;m->settings.y=l.y;m->settings.z=l.z;m->settings.yaw=l.yaw;m->settings.width=l.width;
      m->settings.curvature=l.curvature;m->settings.pitch=l.pitch;m->settings.roll=l.roll;
      m->moved(overlay);m->dirty=true;m->lastChange=now;
    }};
  // The wearer's eyes and heading, while the headset is tracked.
  auto headNow=[&]()->std::optional<screens::Viewer>{
    vr::TrackedDevicePose_t head{};system->GetDeviceToAbsoluteTrackingPose(vr::TrackingUniverseStanding,0,&head,1);
    if(!head.bPoseIsValid || !head.bDeviceIsConnected)return std::nullopt;
    screens::Matrix m;std::memcpy(m.m,head.mDeviceToAbsoluteTracking.m,sizeof(m.m));return screens::viewer(m);
  };
  auto spaceNow=[&]{
    const auto raw=system->GetRawZeroPoseToStandingAbsoluteTrackingPose();screens::Matrix m;std::memcpy(m.m,raw.m,sizeof(m.m));
    return screens::space(m,system->GetUint64TrackedDeviceProperty(vr::k_unTrackedDeviceIndex_Hmd,vr::Prop_CurrentUniverseId_Uint64));
  };
  // What an arrangement is built around: the primary monitor (else monitor-0, else the first), or
  // the middle of its linked row.
  auto referenceLayout=[&](const Config &c)->std::optional<screens::Layout>{
    if(c.screens.empty())return std::nullopt;
    auto found=std::find_if(c.screens.begin(),c.screens.end(),[&](const auto &s){return !c.primaryScreen.isEmpty() && s.id==c.primaryScreen;});
    if(found==c.screens.end())found=std::find_if(c.screens.begin(),c.screens.end(),[](const auto &s){return s.id=="monitor-0";});
    if(found==c.screens.end())found=c.screens.begin();
    std::vector<screens::LinkedScreen> nodes;
    for(const auto &s:c.screens)nodes.push_back({s.id.toStdString(),{s.x,s.y,s.z,s.yaw,s.width,s.curvature,s.pitch,s.roll}});
    screens::Layout out{found->x,found->y,found->z,found->yaw,found->width,found->curvature,found->pitch,found->roll};
    screens::Matrix middle;
    if(screens::rowMiddle(nodes,links,found->id.toStdString(),middle)){screens::angles(middle,out);out.x=middle.m[0][3];out.y=middle.m[1][3];out.z=middle.m[2][3];}
    return out;
  };
  // Move every saved monitor (and the defaults new ones start from) from where the wearer stood to
  // where they stand now, keeping the arrangement's own shape.
  auto carryAll=[&](const screens::Viewer &from,const screens::Viewer &to){
    auto fresh=readConfig();
    for(auto &m:monitors)if(!m->state->retired && m->dirty)for(auto &s:fresh.screens)if(s.id==m->settings.id)copyGeometry(s,m->settings);
    auto carry=[&](auto &s){const auto l=screens::carry({s.x,s.y,s.z,s.yaw,s.width,s.curvature,s.pitch,s.roll},from,to);s.x=l.x;s.y=l.y;s.z=l.z;s.yaw=l.yaw;};
    carry(fresh);for(auto &s:fresh.screens)carry(s);
    writeConfig(fresh);config=fresh;++placementCarries;
    for(auto &m:monitors){
      if(m->arranger)m->arranger->cancel();
      for(const auto &s:fresh.screens)if(s.id==m->settings.id){copyGeometry(m->settings,s);m->dirty=false;}
      if(!m->state->retired)m->apply(overlay);
    }
  };
  auto rememberViewer=[&](const screens::Viewer &head){
    auto saved=readSpace();if(!saved)return;saved->viewer=head;writeSpace(*saved);
  };
  auto layoutOf=[](const auto &s){return screens::Layout{s.x,s.y,s.z,s.yaw,s.width,s.curvature,s.pitch,s.roll};};
  auto setLayout=[](auto &s,const screens::Layout &l){s.x=l.x;s.y=l.y;s.z=l.z;s.yaw=l.yaw;s.pitch=l.pitch;s.roll=l.roll;};
  // Where every monitor (and the defaults new ones start from, id "") is now: unsaved moves included.
  auto placementsNow=[&]{
    auto fresh=readConfig();
    for(auto &m:monitors)if(!m->state->retired && m->dirty)for(auto &s:fresh.screens)if(s.id==m->settings.id)copyGeometry(s,m->settings);
    std::vector<screens::Placement> out{{"",layoutOf(fresh)}};
    for(const auto &s:fresh.screens)out.push_back({s.id.toStdString(),layoutOf(s)});
    return out;
  };
  // Back in a playspace the monitors were in before: each goes back to its place there. One added
  // since is carried from where the wearer stood to where they stand, as in a new playspace.
  auto placeBack=[&](const std::vector<screens::Placement> &kept,const std::optional<screens::Viewer> &from,const screens::Viewer &to){
    auto fresh=readConfig();
    for(auto &m:monitors)if(!m->state->retired && m->dirty)for(auto &s:fresh.screens)if(s.id==m->settings.id)copyGeometry(s,m->settings);
    auto put=[&](auto &s,const std::string &id){
      if(const auto *p=screens::placementFor(kept,id))setLayout(s,screens::placedBack(layoutOf(s),p->layout));
      else if(from)setLayout(s,screens::carry(layoutOf(s),*from,to));
    };
    put(fresh,"");for(auto &s:fresh.screens)put(s,s.id.toStdString());
    writeConfig(fresh);config=fresh;++placementRestores;
    for(auto &m:monitors){
      if(m->arranger)m->arranger->cancel();
      for(const auto &s:fresh.screens)if(s.id==m->settings.id){copyGeometry(m->settings,s);m->dirty=false;}
      if(!m->state->retired)m->apply(overlay);
    }
  };
  // Same playspace: the saved placement stands. Another one (or a reset): the one left keeps where
  // the monitors were in it; a playspace they were in before gets its own placement back, any other
  // the arrangement carried from where the wearer last arranged it (or from in front of its main
  // monitor) into view.
  auto checkSpace=[&]{
    if(!spacePending)return;
    const auto head=headNow();if(!head)return;
    const auto current=spaceNow();if(!current)return;
    spacePending=false;
    try{
      const auto saved=readSpace();
      SavedSpace next{*current,saved?saved->viewer:std::nullopt,saved?saved->others:std::vector<screens::KnownSpace>{}};
      if(saved && !screens::sameSpace(saved->space,*current)){
        const screens::KnownSpace left{saved->space,saved->viewer,placementsNow()};
        const int known=screens::findSpace(next.others,*current);
        if(known>=0){
          const auto back=next.others[known];next.others.erase(next.others.begin()+known);
          const std::optional<screens::Viewer> from=saved->viewer;
          placeBack(back.placements,from,*head);next.viewer=back.viewer?back.viewer:std::optional<screens::Viewer>(*head);
          std::fprintf(stderr,"Monitor playspace: back in one seen before, its placement restored\n");
        }else{
          const auto reference=referenceLayout(config);
          if(saved->viewer || reference){carryAll(saved->viewer?*saved->viewer:screens::facing(*reference),*head);next.viewer=*head;}
        }
        screens::remember(next.others,left);
      }
      writeSpace(next);
    }catch(const std::exception &e){std::fprintf(stderr,"Monitor playspace: %s\n",e.what());}
  };
  // A new monitor starts in front of the wearer, beside the monitors already there.
  auto placeInView=[&](ScreenConfig &added,const Shared &state){
    const auto head=headNow();if(!head)return false;
    std::vector<std::pair<screens::Layout,float>> shown;
    for(const auto &other:monitors)if(!other->state->retired && other->settings.visible){const auto &s=other->settings;
      shown.push_back({{s.x,s.y,s.z,s.yaw,s.width,s.curvature,s.pitch,s.roll},other->state->width>0?float(other->state->height.load())/other->state->width.load():0.5625f});}
    const auto l=screens::inView(*head,{added.x,added.y,added.z,added.yaw,added.width,added.curvature,added.pitch,added.roll},
        state.width>0?float(state.height.load())/state.width.load():0.5625f,shown);
    added.x=l.x;added.y=l.y;added.z=l.z;added.yaw=l.yaw;added.pitch=l.pitch;added.roll=l.roll;return true;
  };
  auto linkAction=[&](Monitor &m,bool unlink,int64_t now,bool wholeGroup=false){
    auto next=links;const auto id=m.settings.id.toStdString();auto nodes=linkedNodes();
    if(unlink){const auto group=screens::component(links,id);next.erase(std::remove_if(next.begin(),next.end(),[&](const auto &e){return wholeGroup?group.count(e.first)&&group.count(e.second):e.first==id || e.second==id;}),next.end());}
    else {
      const auto candidate=screens::nearest(nodes,links,id);if(candidate.target<0)throw std::runtime_error("Move an unlocked monitor edge close to another monitor to link them");
      const auto target=nodes[candidate.target].id;
      next.emplace_back(candidate.side>0?id:target,candidate.side>0?target:id,std::abs(candidate.side));
      if(!screens::validLinks(next) || !screens::reflow(nodes,next,target))throw std::runtime_error("This monitor link would exceed the placement limits");
    }
    writeLinks(next);links=std::move(next);applyLinked(nodes,now);
    for(auto &item:monitors)if(item->dirty)persist(*item);
  };
  auto removeMonitor=[&](Monitor &monitor){
    if(monitor.state->retired)return;
    const auto previous=readConfig();auto fresh=previous;
    fresh.screens.erase(std::remove_if(fresh.screens.begin(),fresh.screens.end(),[&](const auto &screen){return screen.id==monitor.settings.id;}),fresh.screens.end());
    const auto oldSources=readRemovedSources();auto sources=oldSources;
    if(!monitor.state->sourceId.startsWith("managed-virtual:")){sources.insert(monitor.state->sourceId);if(fresh.selectionRevision<1000000)++fresh.selectionRevision;}
    int virtuals=0;for(const auto &state:allStreams())if(state.get()!=monitor.state.get() && state->kind=="virtual")++virtuals;
    fresh.virtualCount=virtuals;
    auto next=links;const auto id=monitor.settings.id.toStdString();next.erase(std::remove_if(next.begin(),next.end(),[&](const auto &e){return e.first==id || e.second==id;}),next.end());
    for(auto &other:monitors)if(other.get()!=&monitor && !other->state->retired && other->dirty)
      for(auto &screen:fresh.screens)if(screen.id==other->settings.id)copyGeometry(screen,other->settings);
    try{writeRemovedSources(sources);writeLinks(next);writeConfig(fresh);}
    catch(...){try{writeRemovedSources(oldSources);writeLinks(links);writeConfig(previous);}catch(...){}throw;}
    links=std::move(next);config=fresh;
    monitor.pointer.release();if(monitor.arranger)monitor.arranger->cancel();monitor.chrome.hide(overlay);
    overlay->HideOverlay(monitor.handle);releaseInput(monitor.handle);monitor.shown=false;monitor.dirty=false;
    monitor.state->wanted=false;monitor.state->retired=true;monitor.state->frameReady=false;monitor.state->closeInput();monitor.state->cv.notify_all();
    if(monitor.state->sourceId.startsWith("managed-virtual:")){
      bool ok=false;const int slot=monitor.state->sourceId.mid(16).toInt(&ok);
      if(ok && slot>0 && slot<=int(extraCaptures.size())){auto &extra=extraCaptures[size_t(slot-1)];extra->retired=true;extra->group.quit=true;}
#ifndef _WIN32
      std::fprintf(stderr,"Monitor %s removed; its virtual display stays until SteamVR closes\n",qPrintable(monitor.settings.id));
#endif
    }
  };
  auto adopt=[&] {
    for (auto &state:allStreams()) {
      if(adopted.count(state.get()))continue;
      Config fresh=readConfig();const size_t saved=fresh.screens.size();auto bound=bindScreen(fresh,state->sourceId);
      if(fresh.screens.size()>saved && placeInView(fresh.screens.back(),*state))bound=fresh.screens.back();
      auto retired=std::find_if(monitors.begin(),monitors.end(),[&](const auto &m){return m->state->retired && m->settings.id==bound.id;});
      if(retired!=monitors.end() && (*retired)->renderer.joinable() && !(*retired)->state->rendererStopped)continue;
      std::unique_ptr<Monitor> m;
      const bool reused=retired!=monitors.end();
      if(reused){m=std::move(*retired);monitors.erase(retired);if(m->renderer.joinable())m->renderer.join();adopted.erase(m->state.get());m->arranger.reset();m->shown=false;m->dirty=false;}
      else m=std::make_unique<Monitor>();
      adopted.insert(state.get());m->state=state;m->settings=bound;
      try {
        writeConfig(fresh); config=fresh;
        const QByteArray key=("com.framework.screen."+m->settings.id.mid(8)).toUtf8();
        if(!reused){
          if(m->settings.id=="monitor-0" && placeholder){m->handle=placeholder;placeholder=vr::k_ulOverlayHandleInvalid;}
          else if(overlay->CreateOverlay(key.constData(),m->settings.id.toUtf8().constData(),&m->handle)!=vr::VROverlayError_None)throw std::runtime_error("could not create this monitor overlay");
        }
        // The picture always takes the laser's mouse input (it shows the laser); ScreensLaser
        // alone decides when SteamVR offers the laser, so a game keeps its controllers otherwise.
        if (overlay->SetOverlayFlag(m->handle,vr::VROverlayFlags_MakeOverlaysInteractiveIfVisible,false)!=vr::VROverlayError_None ||
            overlay->SetOverlayFlag(m->handle,vr::VROverlayFlags_VisibleInDashboard,true)!=vr::VROverlayError_None ||
            overlay->SetOverlayInputMethod(m->handle,vr::VROverlayInputMethod_Mouse)!=vr::VROverlayError_None)
          throw std::runtime_error("could not prepare monitor laser input");
        const vr::HmdVector2_t mouseScale{{1,1}};
        overlay->SetOverlayMouseScale(m->handle,&mouseScale);
        m->chrome.setTheme(theme.rest,theme.active,theme.blue);if(!reused)m->chrome.create(overlay,key.constData());
        m->arranger=std::make_unique<ScreensArrange>(system,overlay,m->handle,m->chrome.handles,&controllerInput);
        m->pointer.input=&controllerInput;
        auto *monitor=m.get();m->pointer.send=[state,monitor,&desktopArbiter,&desktopCursor,&desktopLaser](const auto &event){
          const auto now=std::chrono::duration_cast<std::chrono::milliseconds>(Clock::now().time_since_epoch()).count();
          desktopCursor.poll(now);
          if(event.kind==monitor_input::Kind::Motion){
            int x,y;bool known;{std::lock_guard<std::mutex> guard(state->mutex);x=state->originX;y=state->originY;known=state->originKnown;}
            if(!desktopCursor.allow(event.x,event.y,x,y,known,event.pressed,now))return;
          }
          if(event.kind==monitor_input::Kind::Axis && !desktopCursor.allow(0,0,0,0,false,true,now))return;
          if(desktopArbiter.accept(monitor,event)){if(event.kind==monitor_input::Kind::Button){desktopCursor.button(event.pressed);desktopLaser.button(monitor->pointer.device(),event.button,event.pressed);}state->input(event);}
        };
        m->arranger->desktopEvent=[monitor,&desktopArbiter,&desktopLaser,&monitors](const auto &event,bool /*aimed*/){
          if(std::any_of(monitors.begin(),monitors.end(),[](const auto &m){return m->arranger && m->arranger->dragging();})){monitor->pointer.release();return;}
          if(desktopArbiter.holder()){
            // SteamVR delivers release to the picture currently under the ray,
            // which may be different from the session that pressed the button.
            if(event.eventType==vr::VREvent_MouseButtonUp){
              for(auto &owner:monitors)if(owner.get()==desktopArbiter.holder()){
                auto release=event;
                if(release.trackedDeviceIndex==vr::k_unTrackedDeviceIndexInvalid)release.trackedDeviceIndex=desktopLaser.device();
                owner->pointer.event(release,false,std::chrono::duration_cast<std::chrono::milliseconds>(Clock::now().time_since_epoch()).count());break;
              }
              return;
            }
            // A single pass after all surfaces update routes drag motion. The
            // original picture must not clamp the cursor back to its own edge.
            if(event.eventType==vr::VREvent_MouseMove)return;
          }
          if(!desktopArbiter.allows(monitor))return;
          auto input=event;
          auto device=monitor->pointer.held()?monitor->pointer.device():input.trackedDeviceIndex;
          if(device==vr::k_unTrackedDeviceIndexInvalid)device=desktopLaser.device();
          if(device==vr::k_unTrackedDeviceIndexInvalid)device=monitor->arranger->surfaceDevice();
          if(!monitor->arranger->controllerTracked(device))return;
          const bool press=input.eventType==vr::VREvent_MouseButtonDown;
          if(!desktopLaser.accept(device,press))return;
          const bool aimed=monitor->arranger->surfaceAimedBy(device);
          if(input.eventType==vr::VREvent_MouseMove || press){
            if(!monitor->arranger->surfacePoint(device,input.data.mouse,monitor->pointer.held()))return;
          }
          if(input.eventType==vr::VREvent_ScrollSmooth || input.eventType==vr::VREvent_ScrollDiscrete){
            vr::VREvent_t hover{};hover.eventType=vr::VREvent_MouseMove;hover.trackedDeviceIndex=device;
            if(monitor->arranger->surfacePoint(device,hover.data.mouse))monitor->pointer.event(hover,aimed,std::chrono::duration_cast<std::chrono::milliseconds>(Clock::now().time_since_epoch()).count());
          }
          input.trackedDeviceIndex=device;
          monitor->pointer.event(input,aimed,std::chrono::duration_cast<std::chrono::milliseconds>(Clock::now().time_since_epoch()).count());
        };
        overlay->SetOverlayFlag(m->handle,vr::VROverlayFlags_SendVRSmoothScrollEvents,true);
        m->apply(overlay);
        // Resolve the cached compositor interface once on the event thread before
        // render workers ask for Vulkan extensions on this same OpenVR connection.
        vr::VRCompositor();
        m->renderer=std::thread(render,std::ref(*state),overlay,m->handle,std::ref(uploader));
      } catch(const std::exception &e) {state->fail(QString::fromUtf8(e.what()));}
      catch(...) {state->fail("could not prepare this monitor");}
      monitors.push_back(std::move(m));
    }
  };
  ScreensNetworkBudget networkBudget;
  bool networkBudgetReady=true;
  screens::RateBudget ratePolicy;
  QJsonObject transportBudget;
  std::map<std::string,int> allocatedFps;
  auto report=[&] {
    const auto reportNow=std::chrono::duration_cast<std::chrono::milliseconds>(Clock::now().time_since_epoch()).count();
    QString sessionError,phase; QJsonArray captureSources;
    {std::lock_guard<std::mutex> guard(session.mutex); sessionError=session.error; phase=session.phase;captureSources=session.captureSources;}
    QJsonArray screens,targets; qint64 received=0,submitted=0,dropped=0;
    QJsonArray virtualSessions;
    for(size_t i=0;i<extraCaptures.size();++i){if(extraCaptures[i]->retired)continue;auto &group=extraCaptures[i]->group;std::lock_guard<std::mutex> guard(group.mutex);
      virtualSessions.append(QJsonObject{{"slot",int(i+1)},{"phase",group.phase},{"error",group.error}});}
    bool anyWanted=false,anyReady=false,anyDragging=false;
    int width=0,height=0; QString texture="none";
    for (const auto &m:monitors) {
      if(m->state->retired)continue;
      auto r=m->state->status(config.enabled);
      const bool locked=groupLocked(m->settings.id.toStdString());
      r["fps_requested"]=m->settings.fps>0?m->settings.fps:config.fps;
      if(allocatedFps.count(m->settings.id.toStdString()))r["fps_cap"]=allocatedFps[m->settings.id.toStdString()];
      r["id"]=m->settings.id; r["visible"]=m->shown; r["shown_setting"]=m->settings.visible;
      r["locked"]=locked; r["width_m"]=m->settings.width;
      r["curvature"]=m->settings.curvature;
      r["pitch"]=m->settings.pitch;r["roll"]=m->settings.roll;
      r["mount"]=m->settings.mount;r["carried"]=m->docked();r["in_view"]=m->inView;
      const auto outside=controlAttachments.insets(m->settings.id,reportNow);
      r["controls"]=QJsonObject{{"left_extent",outside.left},{"right_extent",outside.right},{"top_extent",outside.top}};
      r["group_header"]=headerFor(*m).enabled;
      r["linked_below"]=QString::fromStdString(screens::neighbor(links,m->settings.id.toStdString(),-2));
      r["linked_above"]=QString::fromStdString(screens::neighbor(links,m->settings.id.toStdString(),2));
      const auto linkedGroup=screens::component(links,m->settings.id.toStdString());
      bool verticalLinked=false;float verticalBend=0;for(const auto &e:links)if(e.axis==2 && linkedGroup.count(e.first)){verticalLinked=true;verticalBend=e.bend;}
      r["vertical_linked"]=verticalLinked;r["vertical_bend"]=verticalBend;
      r["linked_left"]=QString::fromStdString(screens::neighbor(links,m->settings.id.toStdString(),-1));
      r["linked_right"]=QString::fromStdString(screens::neighbor(links,m->settings.id.toStdString(),1));
      const auto candidate=screens::nearest(linkedNodes(),links,m->settings.id.toStdString());
      r["link_candidate"]=candidate.target>=0?monitors[candidate.target]->settings.id:QString{};
      const bool aimed=m->arranger && m->arranger->aimed();
      r["input"]=QJsonObject{{"requested_mode",laser.active() && aimed?"laser":"none"},
          {"header_clicks",qint64(m->arranger?m->arranger->headerClickCount():0)},{"header_moves",qint64(m->arranger?m->arranger->headerMoveCount():0)},
          {"link_clicks",qint64(m->arranger?m->arranger->linkClickCount():0)},
          {"grip_frames",qint64(m->arranger?m->arranger->gripFrameCount():0)},
          {"aimed",aimed},{"laser_requested",laser.active() && aimed},
          {"dragging",m->arranger && m->arranger->dragging()},
          {"lock_clicks",qint64(m->arranger?m->arranger->lockClicks():0)},
          {"trigger_lock_clicks",qint64(m->arranger?m->arranger->triggerLockClicks():0)}};
      screens.append(r);
      received+=m->state->received; submitted+=m->state->submitted; dropped+=m->state->dropped;
      anyWanted=anyWanted||m->state->wanted; anyReady=anyReady||m->state->frameReady;
      if (m->arranger) anyDragging|=m->arranger->dragging();
      if (!width) {width=m->state->width; height=m->state->height; std::lock_guard<std::mutex> guard(m->state->mutex); texture=m->state->texture;}
      if (m->geometryValid && m->state->frameReady && m->state->width>0 && m->state->height>0 && !m->docked()){
        auto target=m->target();const auto group=screens::component(links,m->settings.id.toStdString());
        target["linked_above"]=r["linked_above"];target["linked_below"]=r["linked_below"];
        target["linked_left"]=QString::fromStdString(screens::neighbor(links,m->settings.id.toStdString(),-1));
        target["linked_right"]=QString::fromStdString(screens::neighbor(links,m->settings.id.toStdString(),1));
        target["dragging"]=std::any_of(monitors.begin(),monitors.end(),[&](const auto &other){return group.count(other->settings.id.toStdString()) && other->arranger && other->arranger->dragging();});targets.append(target);
      }
    }
    if(phase=="capturing" && screens.isEmpty())phase="empty";
    else if(phase=="capturing" && !anyWanted)phase="paused";
    QJsonArray screenIds;for(const auto &screen:config.screens)screenIds.append(screen.id);
    auto trackingReport=tracking;
    trackingReport["age_ms"]=qint64(reportNow-trackingAt);
    QJsonArray inputHands;for(const auto &hand:controllerInput.hands)inputHands.append(QJsonObject{{"device",int(hand.device)},{"active",hand.active},{"grip",hand.grip},{"bumper",hand.bumper},{"squeeze",hand.state.rAxis[2].x},
        {"headset_trigger_known",hand.physical.triggerKnown},{"headset_stick",hand.physical.stickKnown?QJsonValue(QJsonArray{hand.physical.stickX,hand.physical.stickY}):QJsonValue()},{"headset_known",hand.headsetKnown},{"headset_grip",hand.headsetGrip},{"rotate_click",hand.rotateClick},{"rotate_active",hand.rotateActive},{"squeeze_active",hand.squeezeActive},{"bumper_active",hand.bumperActive},
        {"trigger_pressed",bool(hand.state.ulButtonPressed&vr::ButtonMaskFromId(vr::k_EButton_SteamVR_Trigger))}});
    return QJsonObject{{"compositor_guard",QJsonObject{{"active",compositorGuard.active},{"changed",compositorGuard.changed},{"error",compositorGuard.error},{"floor_reflections_disabled",compositorGuard.active}}},{"screen_ids",screenIds},{"framework_request",QJsonObject{{"id",qint64(frameworkRequest)},{"screen",frameworkScreen},{"at_ms",qint64(frameworkAt)}}},{"controller_input",QJsonObject{{"clock_ms",qint64(reportNow)},{"mode",controllerInput.modern()?"actions":"legacy"},{"error",controllerInput.lastError()},{"hands",inputHands}}},{"ok",true},{"milestone","M2-physical"},{"helper_revision",28},{"platform",platformName},{"pid",int(QCoreApplication::applicationPid())},{"tracking",trackingReport},
        {"connected",true},{"enabled",config.enabled},{"streaming",config.enabled&&!capturePaused},{"phase",phase},{"error",sessionError},
        {"wanted",anyWanted},{"frame_ready",anyReady},{"capture",captureKind},{"texture",texture},
        {"width",width},{"height",height},{"fps_cap",std::min(config.fps,sessionFps)},{"headset_refresh_cap",sessionFps},
        {"frames_received",received},{"frames_submitted",submitted},{"frames_dropped",dropped},{"screens",screens},
        {"capture_sources",captureSources},
        {"virtual_sessions",virtualSessions},{"virtual_count",config.virtualCount},
        {"selection_pending",config.selectionRevision!=selectionRevision},
        {"rate_budget",QJsonObject{{"stream_limit_mbps",networkBudget.limit()},{"network_guard_ready",networkBudgetReady},{"primary",config.primaryScreen},{"pixel_budget_mpps",config.pixelBudget},{"secondary_fps_cap",ratePolicy.degraded?std::min(30,config.secondaryFps):config.secondaryFps},{"transport",transportBudget}}},
        {"features",QJsonObject{{"framework_feedback",true},{"workspace_visibility",true},{"monitor_budget",true},{"per_monitor_fps",true},{"max_monitor_fps",144},{"headset_grip",true},{"headset_pointer",true},{"headset_occlusion",true},{"resolution",true},{"external_controls",true},{"stream_pause",true},{"monitor_linking",true},{"vertical_linking",true},{"chrome_theme",true},{"chrome_palette",true},{"quick_hide",true},{"monitor_remove",true},{"multi_monitor",true},{"per_monitor_controls",true},{"scaling",true},{"placement_lock",true},{"portal_virtual_capture",true},{"curvature",true},{"grab_handles",true},{"bend_handles",true},{"multiple_virtual",true},{"shared_vulkan_device",true},{"ray_pointer",true},{"orientation",true},{"persistent_visibility",true},{"center_view",true},{"bottom_controls",true},{"mounting",true},{"view_angle",true},{"lock_place",true},{"secondary_fps_max",144},{"min_width",double(monitor_controls::minWidth)},{"opacity_button",true},{"bracer_mounts",true}}},
        {"placement",QJsonObject{{"playspace_checked",!spacePending},{"carried",placementCarries},{"restored",placementRestores}}},
        {"input",QJsonObject{{"controller_arrangement",true},{"arrange_enabled",config.arrange},
            {"requested_mode",laser.active()?"laser":"none"},{"laser_requested",laser.active()},{"dragging",anyDragging},
            {"laser_mode_changes",qint64(laser.modeChanges())},{"laser_flag_failures",qint64(laser.flagFailures())},
            {"desktop_keyboard",std::any_of(monitors.begin(),monitors.end(),[](const auto &m){return m->state->keyboardReady.load();})},{"laser_device",int(desktopLaser.device())},{"joystick_scrolling",true},{"desktop_control",std::any_of(monitors.begin(),monitors.end(),[](const auto &m){return m->state->inputReady.load();})}}},
        {"docking",QJsonObject{{"schema_version",1},{"coordinate_space","steamvr.pc.standing"},
            {"runtime_session_id",runtimeSession},{"space_revision",spaceRevision},{"sample_id",++sequence},{"targets",targets}}}};
  };
  QObject::connect(&server,&QLocalServer::newConnection,[&]{
    while (auto *client=server.nextPendingConnection()) {
      auto *expiry=new QTimer(client); expiry->setSingleShot(true); expiry->start(2000);
      QObject::connect(expiry,&QTimer::timeout,client,&QLocalSocket::abort);
      QObject::connect(client,&QLocalSocket::disconnected,client,&QObject::deleteLater); client->setReadBufferSize(8192);
      QObject::connect(client,&QLocalSocket::readyRead,[&,client]{
        if (!client->canReadLine()) {if(client->bytesAvailable()>=8192)client->abort();return;}
        std::lock_guard<std::mutex> vrGuard(vrLock);
        const auto doc=QJsonDocument::fromJson(client->readLine(8193));
        QJsonObject reply;
        const auto request=doc.object();const auto action=request.value("action").toString();
        if(doc.isObject() && action=="attachments"){
          try{controlAttachments.update(request,runtimeSession,spaceRevision,std::chrono::duration_cast<std::chrono::milliseconds>(Clock::now().time_since_epoch()).count());reply=report();}
          catch(const std::exception &e){reply={{"ok",false},{"error",QString::fromUtf8(e.what())}};}
        }else if(doc.isObject() && (action=="pause" || action=="resume")){
          if(action=="resume" && !compositorGuard.apply(vr::VRSettings())){reply={{"ok",false},{"error","SteamVR floor-reflection crash protection failed"}};}
          else {
          capturePaused=action=="pause";
          if(capturePaused){for(auto &m:monitors){m->state->wanted=false;m->pointer.release();if(m->arranger)m->arranger->cancel();}laser.release();}
          reply=report();}
        }else if(doc.isObject() && action=="remove"){
          try{const auto id=request.value("screen").toString();
            if(!request.value("confirm").isBool() || !request.value("confirm").toBool())throw std::runtime_error("Confirm monitor removal first");
            const auto found=std::find_if(monitors.begin(),monitors.end(),[&](const auto &m){return !m->state->retired && m->settings.id==id;});
            if(found==monitors.end())throw std::runtime_error("Monitor is unavailable");
            removeMonitor(**found);reply=report();
          }catch(const std::exception &e){reply={{"ok",false},{"error",QString::fromUtf8(e.what())}};}
        }else if(doc.isObject() && action=="keyboard"){
          try{const auto text=request.value("text").toString(),key=request.value("key").toString();
            auto target=std::find_if(monitors.begin(),monitors.end(),[](const auto &m){return m->state->keyboardReady.load();});
            if(target==monitors.end())throw std::runtime_error("Approve desktop keyboard access in the sharing dialog");
            // `key`: a named key (the FrameWork keyboard's F-keys, navigation and numpad keys too)
            // or one character, pressed with the `mods` held (a chord such as Ctrl+C).
            QList<uint> symbols;static const QMap<QString,uint> special{{"Backspace",0xff08},{"Tab",0xff09},{"Enter",0xff0d},{"Escape",0xff1b},
              {"Left",0xff51},{"Up",0xff52},{"Right",0xff53},{"Down",0xff54},{"Home",0xff50},{"End",0xff57},{"PageUp",0xff55},{"PageDown",0xff56},
              {"Insert",0xff63},{"Delete",0xffff},{"PrintScreen",0xff61},{"Pause",0xff13},{"ScrollLock",0xff14},{"CapsLock",0xffe5},{"NumLock",0xff7f},
              {"Menu",0xff67},{"F1",0xffbe},{"F2",0xffbf},{"F3",0xffc0},{"F4",0xffc1},{"F5",0xffc2},{"F6",0xffc3},{"F7",0xffc4},{"F8",0xffc5},
              {"F9",0xffc6},{"F10",0xffc7},{"F11",0xffc8},{"F12",0xffc9},{"KP_Enter",0xff8d},{"KP_0",0xffb0},{"KP_1",0xffb1},{"KP_2",0xffb2},
              {"KP_3",0xffb3},{"KP_4",0xffb4},{"KP_5",0xffb5},{"KP_6",0xffb6},{"KP_7",0xffb7},{"KP_8",0xffb8},{"KP_9",0xffb9},{"KP_Decimal",0xffae},
              {"KP_Add",0xffab},{"KP_Subtract",0xffad},{"KP_Multiply",0xffaa},{"KP_Divide",0xffaf}};
            static const QMap<QString,uint> modifier{{"shift",0xffe1},{"ctrl",0xffe3},{"alt",0xffe9},{"super",0xffeb}};
            QList<uint> held;for(const auto &value:request.value("mods").toArray()){const auto name=value.toString();
              if(!modifier.contains(name))throw std::runtime_error("Unsupported desktop modifier");
              if(!held.contains(modifier[name]))held.append(modifier[name]);}
            const auto symbolOf=[](uint code){return code==8?0xff08u:code==9?0xff09u:(code==10 || code==13)?0xff0du:code==27?0xff1bu:code<256?code:0x01000000u|code;};
            if(!key.isEmpty()){if(special.contains(key))symbols.append(special[key]);
              else if(key.toUcs4().size()==1 && key.toUcs4()[0]>=32)symbols.append(symbolOf(key.toUcs4()[0]));
              else throw std::runtime_error("Unsupported desktop key");}
            else if(text.isEmpty() && !held.isEmpty()){}
            else {if(text.isEmpty() || text.size()>32)throw std::runtime_error("Invalid desktop text");for(auto code:text.toUcs4())symbols.append(symbolOf(code));}
            auto press=[&](uint symbol,bool down){(*target)->state->input({monitor_input::Kind::Key,0,0,int(symbol),down});};
            for(uint m:held)press(m,true);
            for(uint symbol:symbols){press(symbol,true);press(symbol,false);}
            for(auto m=held.rbegin();m!=held.rend();++m)press(*m,false);
            reply={{"ok",true}};
          }catch(const std::exception &e){reply={{"ok",false},{"error",QString::fromUtf8(e.what())}};}
        }else if(doc.isObject() && action=="center_view"){
          // Bring the arrangement in front of the wearer, as after a playspace change.
          try{const auto head=headNow();if(!head)throw std::runtime_error("Put the headset on to bring the monitors in front of you");
            const auto reference=referenceLayout(config);if(!reference)throw std::runtime_error("There are no monitors to bring into view");
            carryAll(screens::facing(*reference),*head);
            if(spacePending){
              if(const auto current=spaceNow()){
                spacePending=false;const auto saved=readSpace();
                writeSpace({*current,*head,saved?saved->others:std::vector<screens::KnownSpace>{}});  // the playspaces left before stay known
              }
            }else rememberViewer(*head);
            reply=report();
          }catch(const std::exception &e){reply={{"ok",false},{"error",QString::fromUtf8(e.what())}};}
        }else if(doc.isObject() && action=="vertical_curve"){
          try{const auto id=request.value("screen").toString().toStdString();const double value=request.value("value").toDouble(NAN);
            const auto group=screens::component(links,id);auto next=links;bool found=false;
            auto oldNodes=linkedNodes();screens::Matrix center;if(!screens::reflow(oldNodes,links,id,nullptr,&center))throw std::runtime_error("The monitor stack cannot be centered");
            if(!std::isfinite(value) || value<0 || value>60)throw std::runtime_error("Vertical bend must be between 0 and 60 degrees");
            for(auto &e:next)if(e.axis==2 && group.count(e.first)){e.bend=value;found=true;}
            if(!found)throw std::runtime_error("Link a monitor above or below before bending rows");
            auto nodes=linkedNodes();if(!screens::reflow(nodes,next,id,&center))throw std::runtime_error("This bend exceeds the placement limits");
            writeLinks(next);links=next;const auto now=std::chrono::duration_cast<std::chrono::milliseconds>(Clock::now().time_since_epoch()).count();applyLinked(nodes,now);
            for(auto &m:monitors)if(m->dirty)persist(*m);
            reply=report();
          }catch(const std::exception &e){reply={{"ok",false},{"error",QString::fromUtf8(e.what())}};}
        }else if(doc.isObject() && action=="resolution"){
          try{const auto id=request.value("screen").toString();const auto size=request.value("size").toArray();
            auto found=std::find_if(monitors.begin(),monitors.end(),[&](const auto &m){return m->settings.id==id;});
            if(found==monitors.end() || size.size()!=2)throw std::runtime_error("Monitor is unavailable");
            const int w=size[0].toInt(),h=size[1].toInt();
            if(w<640 || h<480 || w>int(screens::maxWidth) || h>int(screens::maxHeight) || uint64_t(w)*h>screens::maxPixels)throw std::runtime_error("Unsupported monitor dimensions");
            const bool physical=(*found)->state->kind!="virtual";
#ifdef _WIN32
            // A PC display's own mode, which Windows keeps for it (on Linux, screensctl asks KDE).
            // Duplication restarts after the change and reads the display's modes again.
            if(physical){
              QString display;bool offered=false;
              {std::lock_guard<std::mutex> guard((*found)->state->mutex);display=(*found)->state->displayName;offered=(*found)->state->displayModes.contains(QJsonArray{w,h});}
              if(display.isEmpty() || !offered || !windows_display::setMode(display,w,h))throw std::runtime_error("Windows rejected this resolution; refresh the list");
            }else{
#endif
            if(physical)throw std::runtime_error("Virtual monitor is unavailable");
            QFile saved(stateDir()+"/screens_resolutions.json");QJsonObject modes;
            if(QFileInfo(saved).isSymLink())throw std::runtime_error("Invalid saved resolutions");
            if(saved.open(QIODevice::ReadOnly)){if(saved.size()>16384)throw std::runtime_error("Invalid saved resolutions");modes=QJsonDocument::fromJson(saved.readAll()).object();saved.close();}
            modes[(*found)->state->sourceId]=QJsonArray{w,h};QSaveFile output(saved.fileName());const auto bytes=QJsonDocument(modes).toJson();
            if(!output.open(QIODevice::WriteOnly) || !output.setPermissions(QFileDevice::ReadOwner|QFileDevice::WriteOwner) || output.write(bytes)!=bytes.size() || !output.commit())throw std::runtime_error("Could not save monitor resolution");
            (*found)->pointer.release();(*found)->state->requestedHeight=h;(*found)->state->requestedWidth=w;
#ifdef _WIN32
            }
#endif
            reply=report();
          }catch(const std::exception &e){reply={{"ok",false},{"error",QString::fromUtf8(e.what())}};}
        }else if(doc.isObject() && (action=="link" || action=="unlink")){
          try{const auto id=request.value("screen").toString();
            const auto found=std::find_if(monitors.begin(),monitors.end(),[&](const auto &m){return m->settings.id==id;});
            if(found==monitors.end())throw std::runtime_error("Monitor is unavailable");
            linkAction(**found,action=="unlink",std::chrono::duration_cast<std::chrono::milliseconds>(Clock::now().time_since_epoch()).count());reply=report();
          }catch(const std::exception &e){reply={{"ok",false},{"error",QString::fromUtf8(e.what())}};}
        }else if (!doc.isObject() || action!="status")
          reply={{"ok",false},{"error","only status is supported; use screensctl for validated settings"}};
        else reply=report();
        client->write(QJsonDocument(reply).toJson(QJsonDocument::Compact)+'\n'); client->disconnectFromServer();
      });
    }
  });
  auto allocateMonitorRates=[&](){
    std::vector<screens::RateRequest> requests;
    for(const auto &m:monitors){if(m->state->retired)continue;const auto &st=*m->state;
      requests.push_back({m->settings.id.toStdString(),uint32_t(st.width>0?st.width.load():st.preferredWidth),uint32_t(st.height>0?st.height.load():st.preferredHeight),
        m->settings.fps>0?m->settings.fps:config.fps,config.visible && m->settings.visible});}
    ratePolicy.primary=config.primaryScreen.toStdString();ratePolicy.megapixels=config.pixelBudget;ratePolicy.secondary=config.secondaryFps;
    const auto rates=screens::allocateRates(requests,ratePolicy,sessionFps);allocatedFps.clear();
    for(size_t i=0;i<requests.size();++i)allocatedFps[requests[i].id]=rates[i];
  };
  QTimer poll;
  QObject::connect(&poll,&QTimer::timeout,[&]{
    std::lock_guard<std::mutex> vrGuard(vrLock);
    try {
      vr::VREvent_t event{};
      while (system->PollNextEvent(&event,sizeof(event))) {
        if (event.eventType==vr::VREvent_Quit) {
          for (auto &m:monitors) {
            m->pointer.release();
            if(m->arranger)m->arranger->cancel();
            try {if(m->dirty)persist(*m);}catch(...){} // A failed input release must not lose the placement.
          }
          // Controllers back, then everything hidden, before acknowledging. OpenVR errors here
          // (an overlay already gone) never stop the acknowledgement.
          laser.release();
          for(auto &m:monitors){releaseInput(m->handle);for(auto h:m->chrome.handles)releaseInput(h);}
          releaseInput(placeholder);
          for(auto &m:monitors){m->chrome.hide(overlay);if(m->handle)overlay->HideOverlay(m->handle);}
          networkBudget.restore(vr::VRSettings());
          system->AcknowledgeQuit_Exiting(); session.quit=true;
          for(auto &extra:extraCaptures)extra->group.quit=true;
          for(auto &state:allStreams()){state->wanted=false;state->cv.notify_all();}
          app.quit();return;
        }
        if (event.eventType==vr::VREvent_StandingZeroPoseReset || event.eventType==vr::VREvent_SeatedZeroPoseReset ||
            event.eventType==vr::VREvent_ChaperoneUniverseHasChanged || event.eventType==vr::VREvent_ChaperoneRoomSetupCommitted) {
          ++spaceRevision;spacePending=true;controlAttachments.clear();for(auto &m:monitors){m->pointer.release();if(m->arranger)m->arranger->cancel();}
        }
      }
      const auto now=std::chrono::duration_cast<std::chrono::milliseconds>(Clock::now().time_since_epoch()).count();
      desktopCursor.poll(now);
      controllerInput.update(system,&controlAttachments.grip,now);
      if(config.enabled){checkSpace();addVirtuals();adopt();}
      allocateMonitorRates();
      // Dashboard visibility includes passthrough and streamed Frame UI. Visible
      // monitors remain interactive; the aim/dwell gate still owns laser focus.
      const bool dashboardVisible=overlay->IsDashboardVisible();
      if(now-trackingAt>=(capturePaused?100:20)){tracking=monitorTracking(system,runtimeSession,spaceRevision);trackingAt=now;}
      auto primary=overlay->GetPrimaryDashboardDevice();bool primaryTracked=false;
      for(int i=0;i<2;++i)if(controllerInput.hands[i].device==primary && tracking.contains(i?"right":"left"))primaryTracked=true;
      desktopLaser.primary(primaryTracked?primary:vr::k_unTrackedDeviceIndexInvalid);
      bool ownerTracked=false;for(int i=0;i<2;++i)if(controllerInput.hands[i].device==desktopLaser.device() && tracking.contains(i?"right":"left"))ownerTracked=true;
      if(!ownerTracked)desktopLaser.lost(desktopLaser.device());
      std::vector<vr::VROverlayHandle_t> surfaces; bool anyAimed=false,anyBusy=false;
      vr::TrackedDevicePose_t devicePoses[vr::k_unMaxTrackedDeviceCount]{};
      system->GetDeviceToAbsoluteTrackingPose(vr::TrackingUniverseStanding,0,devicePoses,vr::k_unMaxTrackedDeviceCount);
      // Carried monitors ride on the headset (Visor) or a Bracer's hand. Linked monitors stay in the
      // room with their group; untracked, a carried one waits where it was last seen.
      // The arm ("left"/"right") whose controller the holding one is touching (within 15 cm).
      auto bracerBeside=[&](vr::TrackedDeviceIndex_t by,const vr::TrackedDevicePose_t *poses)->QString{
        const auto left=system->GetTrackedDeviceIndexForControllerRole(vr::TrackedControllerRole_LeftHand);
        const auto right=system->GetTrackedDeviceIndexForControllerRole(vr::TrackedControllerRole_RightHand);
        if(by>=vr::k_unMaxTrackedDeviceCount || (by!=left && by!=right))return {};
        const auto other=by==left?right:left;
        if(other>=vr::k_unMaxTrackedDeviceCount || !poses[by].bPoseIsValid || !poses[other].bPoseIsValid)return {};
        const auto &a=poses[by].mDeviceToAbsoluteTracking.m,&b=poses[other].mDeviceToAbsoluteTracking.m;
        const float d=std::hypot(a[0][3]-b[0][3],a[1][3]-b[1][3],a[2][3]-b[2][3]);
        return d<=0.15f?QString(other==left?"left":"right"):QString();
      };
      auto carry=[&](Monitor &m){
        vr::TrackedDeviceIndex_t device=vr::k_unTrackedDeviceIndexInvalid;
        if(!m.settings.mount.isEmpty() && screens::component(links,m.settings.id.toStdString()).size()<=1)
          device=m.settings.mount=="visor"?vr::k_unTrackedDeviceIndex_Hmd:system->GetTrackedDeviceIndexForControllerRole(
              m.settings.mount=="left"?vr::TrackedControllerRole_LeftHand:vr::TrackedControllerRole_RightHand);
        const bool tracked=device<vr::k_unMaxTrackedDeviceCount && devicePoses[device].bPoseIsValid && devicePoses[device].bDeviceIsConnected;
        if(!tracked){if(m.anchor!=vr::k_unTrackedDeviceIndexInvalid){m.anchor=vr::k_unTrackedDeviceIndexInvalid;m.apply(overlay);}return;}
        bool fresh=m.anchor!=device;
        m.anchor=device;std::memcpy(m.anchorPose.m,devicePoses[device].mDeviceToAbsoluteTracking.m,sizeof(m.anchorPose.m));
        if(!m.settings.mountAt){
          m.settings.mountAt=firstMountPlace(m.settings.mount);
          m.settings.width=m.settings.mount=="visor"?std::min(m.settings.width,1.2f):0.35f;
          m.dirty=true;m.lastChange=now;fresh=true;
          std::fprintf(stderr,"Monitor %s carried on the %s\n",qPrintable(m.settings.id),qPrintable(m.settings.mount));
        }
        if(!m.loose)m.follow();
        if(fresh)m.apply(overlay);
      };
      // A Bracer's dock points (from the Frame) on its hand now, for a monitor `m` held by `holder`
      // (not on the holding hand's own Bracer): where it would sit there and how big.
      struct DockTarget{QString side,key;screens::Layout at;screens::Matrix world;float width,height;};
      auto dockTargets=[&](const Monitor &m,vr::TrackedDeviceIndex_t holder){
        std::vector<DockTarget> out;
        const float aspect=m.state->width>0?float(m.state->height.load())/m.state->width.load():0.5625f;
        for(const auto &spot:controlAttachments.spots){
          const auto device=system->GetTrackedDeviceIndexForControllerRole(spot.side=="left"?vr::TrackedControllerRole_LeftHand:vr::TrackedControllerRole_RightHand);
          if(device>=vr::k_unMaxTrackedDeviceCount || device==holder || !devicePoses[device].bPoseIsValid || !devicePoses[device].bDeviceIsConnected)continue;
          const auto place=m.settings.mountPlaces.find(spot.side);
          const float width=place!=m.settings.mountPlaces.end()?place->second.width:0.35f,height=width*aspect;
          auto local=spot.pose;
          if(spot.base)for(int r=0;r<3;++r)local.m[r][3]+=local.m[r][1]*height/2;
          screens::Layout at;screens::angles(local,at);
          at.x=local.m[0][3];at.y=local.m[1][3];at.z=local.m[2][3];at.width=width;at.curvature=0;
          at.yaw=std::remainder(at.yaw,360.f);at.pitch=std::clamp(at.pitch,-90.f,90.f);at.roll=std::remainder(at.roll,360.f);
          screens::Matrix hand;std::memcpy(hand.m,devicePoses[device].mDeviceToAbsoluteTracking.m,sizeof(hand.m));
          out.push_back({spot.side,spot.side+"/"+spot.spot,at,composeRigid(hand,local),width,height});
        }
        return out;
      };
      bool dockShown=false;dockOutlines.colors(theme.blue,theme.active);
      for(auto &m:monitors) {
        if(m->state->retired)continue;
        auto &state=*m->state;
        try{carry(*m);}catch(const std::exception &e){state.fail(QString::fromUtf8(e.what()));continue;}
        if(desktopCursor.hardwareActive())m->pointer.release();
        try {
          bool healthy; {std::lock_guard<std::mutex> guard(state.mutex);healthy=state.error.isEmpty();}
          const int rate=allocatedFps.count(m->settings.id.toStdString())?allocatedFps[m->settings.id.toStdString()]:effectiveFps(config,m->settings,sessionFps);
          const bool wanted=rate>0 && config.enabled && !capturePaused && config.visible && m->settings.visible && !pauseRequested.load() && healthy;
          state.wanted=wanted; state.fps=std::max(1,rate);
          // Seen only from in front, within its viewing angle (4 degrees more to stay shown); the
          // capture keeps running, so it is back at once. Never hidden while held.
          if(devicePoses[vr::k_unTrackedDeviceIndex_Hmd].bPoseIsValid && !(m->arranger && m->arranger->dragging())){
            const auto &head=devicePoses[vr::k_unTrackedDeviceIndex_Hmd].mDeviceToAbsoluteTracking.m;
            const float dx=head[0][3]-m->pose.m[0][3],dy=head[1][3]-m->pose.m[1][3],dz=head[2][3]-m->pose.m[2][3];
            const float distance=std::hypot(dx,dy,dz);
            if(distance>0.05f){
              const float facing=(dx*m->pose.m[0][2]+dy*m->pose.m[1][2]+dz*m->pose.m[2][2])/distance;
              const float limit=std::min(m->settings.viewAngle+(m->inView?4.f:0.f),94.f);
              m->inView=facing>=std::cos(limit*3.14159265f/180.f);
            }
          }
          const bool visible=wanted && state.frameReady && m->geometryValid && m->inView && (m->settings.pinned.value_or(config.pinned) || dashboardVisible);
          if(m->handle && (visible!=m->shown || (visible && !overlay->IsOverlayVisible(m->handle)))) {
            const auto rc=visible?overlay->ShowOverlay(m->handle):overlay->HideOverlay(m->handle);
            if(rc!=vr::VROverlayError_None)throw std::runtime_error("monitor visibility update failed");
            m->shown=visible;
          }
          if(m->arranger) {
            m->arranger->controlInsets(controlAttachments.insets(m->settings.id,now));
            m->arranger->controlHeader(headerFor(*m));
            screens::Layout layout{m->settings.x,m->settings.y,m->settings.z,m->settings.yaw,m->settings.width,m->settings.curvature,m->settings.pitch,m->settings.roll};
            const auto id=m->settings.id.toStdString();const auto group=screens::component(links,id);
            const bool locked=groupLocked(id);
            const bool leftLinked=!screens::neighbor(links,id,-1).empty(),rightLinked=!screens::neighbor(links,id,1).empty();
            m->arranger->settings(locked,state.width>0 ? float(state.height.load())/state.width.load() : 0.5625f,m->settings.curvature,leftLinked,rightLinked);
            const bool eligible=visible;
            std::vector<float> snapWidths;
            const float aspect=state.width>0?float(state.height.load())/state.width.load():0.5625f;
            for(const auto &other:monitors)if(other.get()!=m.get() && other->shown && other->state->width>0) {
              const auto &b=other->settings;
              const screens::Layout neighbor{b.x,b.y,b.z,b.yaw,b.width,b.curvature,b.pitch,b.roll};
              const float ratio=float(other->state->height.load())/other->state->width.load();
              if(screens::adjacent(layout,aspect,neighbor,ratio))snapWidths.push_back(b.width*ratio/aspect);
            }
            m->arranger->resizeTargets(snapWidths);
            {std::lock_guard<std::mutex> guard(state.mutex);m->pointer.geometry(state.logicalWidth>0?state.logicalWidth:state.width.load(),state.logicalHeight>0?state.logicalHeight:state.height.load());}
            const bool moving=m->arranger->moving();
            if(m->arranger->update(eligible,layout,now)) {
              auto nodes=linkedNodes();const int driven=screens::index(nodes,id);const float scale=layout.width/m->settings.width;
              // A bend changes only the curvature: bend around the group's middle, not the held end.
              if(onlyCurvature(nodes[driven].layout,layout)){if(screens::recurve(nodes,links,id,layout.curvature))applyLinked(nodes,now);}
              else {
                for(auto &node:nodes)if(group.count(node.id) && node.id!=id)node.layout.width*=scale;
                nodes[driven].layout=layout;
                const bool widthsValid=std::all_of(nodes.begin(),nodes.end(),[](const auto &n){return n.layout.width>=monitor_controls::minWidth && n.layout.width<=8;});
                if(widthsValid && screens::reflow(nodes,links,id))applyLinked(nodes,now);
              }
            }
            if(moving && m->arranger->released()){auto nodes=linkedNodes();if(screens::snapEdges(nodes,links,id))applyLinked(nodes,now);}
            // Docking on a Bracer: while a monitor is held, outlines show where it can dock on each
            // arm (the Frame's dock points); the one it is near, or the holding laser points at,
            // lights up (with a buzz), and letting go docks it there. Linked monitors stay in the room.
            const auto holding=m->arranger->holder();
            const auto by=holding!=vr::k_unTrackedDeviceIndexInvalid?holding:m->arranger->releasedBy();
            const auto targets=moving && group.size()<=1?dockTargets(*m,by):std::vector<DockTarget>{};
            if(!targets.empty()){
              QString best;float bestScore=1;
              if(holding!=vr::k_unTrackedDeviceIndexInvalid){
                screens::Point from,direction;const bool ray=m->arranger->holderRay(from,direction);
                for(const auto &t:targets){
                  const auto &w=t.world.m;
                  const float dx=m->settings.x-w[0][3],dy=m->settings.y-w[1][3],dz=m->settings.z-w[2][3];
                  float score=std::hypot(dx,dy,dz)/std::max(0.15f,t.width*0.6f);
                  if(ray){
                    const float facing=direction.x*w[0][2]+direction.y*w[1][2]+direction.z*w[2][2];
                    if(std::abs(facing)>1e-3f){
                      const float along=((w[0][3]-from.x)*w[0][2]+(w[1][3]-from.y)*w[1][2]+(w[2][3]-from.z)*w[2][2])/facing;
                      const float hx=from.x+direction.x*along-w[0][3],hy=from.y+direction.y*along-w[1][3],hz=from.z+direction.z*along-w[2][3];
                      const float lx=hx*w[0][0]+hy*w[1][0]+hz*w[2][0],ly=hx*w[0][1]+hy*w[1][1]+hz*w[2][1];
                      if(along>0 && std::abs(lx)<=t.width/2+0.03f && std::abs(ly)<=t.height/2+0.03f)score=std::min(score,0.5f);
                    }
                  }
                  if(score<bestScore){bestScore=score;best=t.key;}
                }
                if(best!=m->dockSpot && !best.isEmpty())system->TriggerHapticPulse(holding,0,3000);
                m->dockSpot=best;
              }
              std::vector<DockOutlines::Outline> outlines;
              for(const auto &t:targets){DockOutlines::Outline o;std::memcpy(o.pose.m,t.world.m,sizeof(o.pose.m));
                o.width=t.width;o.height=t.height;o.lit=t.key==m->dockSpot;outlines.push_back(o);}
              dockOutlines.show(overlay,outlines);dockShown=true;
              if(m->arranger->released()){
                const auto chosen=std::find_if(targets.begin(),targets.end(),[&](const auto &t){return t.key==m->dockSpot;});
                if(chosen!=targets.end()){
                  if(by<vr::k_unMaxTrackedDeviceCount)system->TriggerHapticPulse(by,0,3999);
                  setMount(*m,chosen->side,now,chosen->at);
                  std::fprintf(stderr,"Monitor %s docked at %s\n",qPrintable(m->settings.id),qPrintable(chosen->key));
                }
                m->dockSpot.clear();
              }
            }else{
              m->dockSpot.clear();
              // No dock points from the Frame: let go with the holding hand at the other wrist, and
              // it docks on that arm's Bracer (a buzz says it will).
              const bool atWrist=moving && group.size()<=1 && !bracerBeside(holding,devicePoses).isEmpty();
              if(atWrist && !m->dockHint)system->TriggerHapticPulse(holding,0,2500);
              m->dockHint=atWrist;
              if(moving && m->arranger->released() && group.size()<=1){
                const QString arm=bracerBeside(m->arranger->releasedBy(),devicePoses);
                if(!arm.isEmpty() && m->settings.mount!=arm)setMount(*m,arm,now);
              }
            }
            // Held, a docked monitor is free in the room; let go, it rides its carrier from there.
            const bool held=m->arranger->dragging();
            if(held && m->docked() && !m->loose){m->loose=true;m->apply(overlay);}
            else if(!held && m->loose){
              m->loose=false;
              if(m->docked()){m->rebase();m->dirty=true;m->lastChange=now;}
              m->apply(overlay);
            }
            if(m->arranger->released() && !spacePending)if(const auto head=headNow()){
              try{rememberViewer(*head);}catch(const std::exception &e){std::fprintf(stderr,"Monitor playspace: %s\n",e.what());}}
            if(m->dirty && !m->arranger->dragging() && (m->arranger->released() || !eligible || now-m->lastChange>250))persist(*m);
            if(m->arranger->takeAddRequest() && allStreams().size()<kMaxActiveScreens){auto fresh=readConfig();int current=0;for(const auto &state:allStreams())if(state->kind=="virtual")++current;fresh.virtualCount=std::min(8,std::max(fresh.virtualCount,current)+1);writeConfig(fresh);config=fresh;}
            if(m->arranger->takeRemoveRequest()){removeMonitor(*m);continue;}
            if(m->arranger->takeFrameworkRequest()){frameworkScreen=m->settings.id;frameworkAt=now;++frameworkRequest;}
            if(m->arranger->takeUndockRequest() && !m->settings.mount.isEmpty())setMount(*m,"",now);
            if(m->arranger->takeLockRequest()) {
              if(m->dirty)persist(*m);
              auto fresh=readConfig();
              if(locked && !fresh.arrange){for(auto &screen:fresh.screens)screen.locked=true;fresh.arrange=true;}
              for(auto &screen:fresh.screens)if(group.count(screen.id.toStdString())){screen.locked=!locked;if(screen.id==m->settings.id)m->settings=screen;}
              writeConfig(fresh);config=fresh;
              for(auto &other:monitors)for(const auto &screen:fresh.screens)if(screen.id==other->settings.id) {
                auto next=screen;if(other->dirty)copyGeometry(next,other->settings);
                other->settings=next;
                if(other->arranger && other->arranger->dragging() && (!fresh.arrange || next.locked))other->arranger->cancel();
              }
            }
            // The header's opacity button: the next step down (100, 80, 60, 40%), then back to full.
            if(m->arranger->takeOpacityRequest()){
              float next=1;for(const float step:{0.8f,0.6f,0.4f})if(step<m->settings.opacity-0.01f){next=step;break;}
              if(m->dirty)persist(*m);
              auto fresh=readConfig();for(auto &s:fresh.screens)if(group.count(s.id.toStdString()))s.opacity=next;
              writeConfig(fresh);config=fresh;
              for(auto &other:monitors)if(group.count(other->settings.id.toStdString())){other->settings.opacity=next;other->apply(overlay);}
              std::fprintf(stderr,"Monitor %s opacity %d%%\n",qPrintable(m->settings.id),int(std::lround(next*100)));
            }
            if(m->arranger->takeHideRequest()){
              auto fresh=readConfig();for(auto &s:fresh.screens)if(group.count(s.id.toStdString()))s.visible=false;
              writeConfig(fresh);config=fresh;
              for(auto &other:monitors)if(group.count(other->settings.id.toStdString())){other->settings.visible=false;other->state->wanted=false;other->pointer.release();}
            }
            if(m->arranger->takeLinkRequest() && (group.size()>1||screens::nearest(linkedNodes(),links,id).target>=0)){try{linkAction(*m,group.size()>1,now,true);}catch(const std::exception &e){std::fprintf(stderr,"Monitor link: %s\n",e.what());}}
          }
          const auto controlHeader=headerFor(*m);monitor_controls::Header<vr::HmdMatrix34_t> chromeHeader;
          std::memcpy(chromeHeader.pose.m,controlHeader.pose.m,sizeof(chromeHeader.pose.m));
          chromeHeader.width=controlHeader.width;chromeHeader.height=controlHeader.height;chromeHeader.curvature=controlHeader.curvature;chromeHeader.enabled=controlHeader.enabled;
          chromeHeader.scale=controlHeader.scale;chromeHeader.above=controlHeader.above;chromeHeader.carried=controlHeader.carried;chromeHeader.lock=controlHeader.lock;
          m->chrome.carriedBy(m->carried()?m->anchor:vr::k_unTrackedDeviceIndexInvalid,invertRigid(m->anchorPose));
          m->chrome.update(overlay,m->pose,m->settings.width,
              state.width>0 ? m->settings.width*state.height.load()/state.width.load() : m->settings.width*0.5625f,
              m->settings.curvature,visible,groupLocked(m->settings.id.toStdString()),m->arranger ? m->arranger->highlighted() : -1,
              !screens::neighbor(links,m->settings.id.toStdString(),-1).empty(),!screens::neighbor(links,m->settings.id.toStdString(),1).empty(),
              screens::component(links,m->settings.id.toStdString()).size()>1,controlAttachments.insets(m->settings.id,now),&chromeHeader,m->arranger && m->arranger->removeArmed(now),
              !controlAttachments.openPanel(now).isEmpty() && screens::component(links,controlAttachments.openPanel(now).toStdString()).count(m->settings.id.toStdString()));
          if(visible && m->arranger) {
            surfaces.push_back(m->handle);
          for(int i=0;i<7;++i)if(ScreensChrome::inputSurface(i) && m->chrome.visible(i))surfaces.push_back(m->chrome.handles[i]);
            anyAimed|=m->arranger->aimed(); anyBusy|=m->arranger->busy();
          }
        } catch(const std::exception &e) {
          try{if(m->arranger)m->arranger->cancel();}catch(...){}
          m->chrome.hide(overlay);
          state.fail(QString::fromUtf8(e.what()));
        } catch(...) {
          try{if(m->arranger)m->arranger->cancel();}catch(...){}
          m->chrome.hide(overlay);
          state.fail("monitor update failed; connection retained");
        }
      }
      if(!dockShown)dockOutlines.hide(overlay);
      const bool desktopBusy=std::any_of(monitors.begin(),monitors.end(),[](const auto &m){return m->arranger && m->arranger->dragging();});
      auto active=desktopLaser.device();
      if(active==vr::k_unTrackedDeviceIndexInvalid)for(auto &m:monitors)if(m->shown && m->arranger && m->arranger->surfaceAimed()){
        const auto candidate=m->arranger->surfaceDevice();if(desktopLaser.accept(candidate)){active=candidate;break;}
      }
      // Keep the button in its original session, including release on tracking
      // loss or hide. Only the held controller may move the cursor across screens.
      Monitor *owner=nullptr;
      for(auto &m:monitors)if(m->arranger){
        const bool eligible=m->shown && m->state->inputReady && !desktopBusy;
        const bool aimed=m->arranger->surfaceAimedBy(active);
        m->pointer.update(eligible && desktopArbiter.allows(m.get()) &&
            (!m->pointer.held() || m->arranger->controllerTracked(m->pointer.device())),
            aimed && laser.active() && desktopArbiter.allows(m.get()),now,system,active);
        if(m->pointer.held())owner=m.get();
      }
      if(owner)active=owner->pointer.device();
      Monitor *target=nullptr;float nearest=8;
      if(!desktopBusy && laser.active())for(auto &m:monitors)if(m->shown && m->state->inputReady && m->arranger){
        const float distance=m->arranger->surfaceDistance(active);
        if(distance>0 && distance<nearest){nearest=distance;target=m.get();}
      }
      if(!target && owner && laser.active())target=owner; // Clamp only across a gap with no other picture hit.
      if(target!=desktopMotionTarget){if(target)target->pointer.forgetPoint();desktopMotionTarget=target;}
      if(owner)desktopArbiter.routeMotion(owner,target);
      if(target){
        vr::VREvent_t motion{};motion.eventType=vr::VREvent_MouseMove;motion.trackedDeviceIndex=active;
        if(target->arranger->surfacePoint(active,motion.data.mouse,target==owner))target->pointer.event(motion,true,now);
      }
      laser.update(surfaces,anyAimed,anyBusy || owner,now);
    } catch(...) {laser.release();failAll("Screens event processing failed; connection retained");}
  });
  QTimer settings;
  QObject::connect(&settings,&QTimer::timeout,[&]{
    std::lock_guard<std::mutex> vrGuard(vrLock);
    try {
      Config fresh=readConfig();
      const float currentRefresh=system->GetFloatTrackedDeviceProperty(vr::k_unTrackedDeviceIndex_Hmd,vr::Prop_DisplayFrequency_Float);
      if(std::isfinite(currentRefresh) && currentRefresh>=1)sessionFps=std::clamp(int(currentRefresh),1,144);
      QFile info(stateDir()+"/screens_transport.json");transportBudget={};
      if(!QFileInfo(info).isSymLink() && info.open(QIODevice::ReadOnly) && info.size()<=8192){transportBudget=QJsonDocument::fromJson(info.readAll()).object();}
      const double stamp=transportBudget.value("sampled_at").toDouble(),now=QDateTime::currentMSecsSinceEpoch()/1000.;
      const bool freshTransport=stamp>0 && now>=stamp && now-stamp<=15;
      ratePolicy.measured=freshTransport && transportBudget.value("measured").toBool();
      ratePolicy.degraded=freshTransport && transportBudget.value("degraded").toBool();
      const float safeMbps=float(transportBudget.value("usable_mbps").toDouble());
      const bool protecting=fresh.enabled && fresh.visible && !capturePaused && freshTransport && transportBudget.value("active_links").toInt()>0 && std::any_of(monitors.begin(),monitors.end(),[&](const auto &m){return !m->state->retired && std::any_of(fresh.screens.begin(),fresh.screens.end(),[&](const auto &v){return v.id==m->settings.id && v.visible;});});
      networkBudgetReady=ratePolicy.measured?networkBudget.apply(vr::VRSettings(),safeMbps*(ratePolicy.degraded?.7f:1.f),protecting):networkBudget.automatic(vr::VRSettings(),protecting);
      if(!networkBudgetReady)ratePolicy.degraded=true;
      theme.read();
      const auto beforeNodes=linkedNodes();std::string changedId;
      for(auto &m:monitors) {
        if(m->state->retired)continue;
        const auto found=std::find_if(fresh.screens.begin(),fresh.screens.end(),[&](const auto &v){return v.id==m->settings.id;});
        if(found==fresh.screens.end()){m->state->fail("saved monitor settings unavailable");continue;}
        ScreenConfig next=*found;
        if(m->dirty)copyGeometry(next,m->settings);
        if(m->dirty && next.mount==m->settings.mount)next.mountAt=m->settings.mountAt;
        if(next.mount!=m->settings.mount)m->anchor=vr::k_unTrackedDeviceIndexInvalid;  // carried anew below
        if(!next.mount.isEmpty())next.x=m->settings.x,next.y=m->settings.y,next.z=m->settings.z,
            next.yaw=m->settings.yaw,next.pitch=m->settings.pitch,next.roll=m->settings.roll;
        else if(next.width!=m->settings.width || next.curvature!=m->settings.curvature || next.x!=m->settings.x || next.y!=m->settings.y || next.z!=m->settings.z || next.yaw!=m->settings.yaw || next.pitch!=m->settings.pitch || next.roll!=m->settings.roll)changedId=next.id.toStdString();
        m->settings=next;
        m->chrome.setTheme(theme.rest,theme.active,theme.blue);
        try{m->apply(overlay);}catch(const std::exception &e){m->state->fail(QString::fromUtf8(e.what()));}
      }
      config=fresh;
      if(!changedId.empty()){
        auto nodes=linkedNodes();const int current=screens::index(nodes,changedId),previous=screens::index(beforeNodes,changedId);
        const auto group=screens::component(links,changedId);
        if(current>=0 && previous>=0 && group.size()>1 && onlyCurvature(beforeNodes[previous].layout,nodes[current].layout)){
          // The Curvature setting bends a linked group around its middle, as the bend handles do.
          auto bent=beforeNodes;
          if(screens::recurve(bent,links,changedId,nodes[current].layout.curvature)){
            const auto now=std::chrono::duration_cast<std::chrono::milliseconds>(Clock::now().time_since_epoch()).count();
            applyLinked(bent,now);for(auto &m:monitors)if(m->dirty)persist(*m);
          }
        }else if(current>=0 && previous>=0 && group.size()>1){
          const float scale=nodes[current].layout.width/beforeNodes[previous].layout.width;
          for(auto &n:nodes)if(n.id!=changedId && group.count(n.id))n.layout.width*=scale;
          if(std::all_of(nodes.begin(),nodes.end(),[](const auto &n){return n.layout.width>=monitor_controls::minWidth && n.layout.width<=8;}) && screens::reflow(nodes,links,changedId)){
            const auto now=std::chrono::duration_cast<std::chrono::milliseconds>(Clock::now().time_since_epoch()).count();
            applyLinked(nodes,now);for(auto &m:monitors)if(m->dirty)persist(*m);
          }
        }
      }
    }catch(...){failAll("invalid settings; monitors hidden, connection retained");}
  });
  settings.start(500);poll.start(20);app.exec();
  networkBudget.restore(vr::VRSettings());
#ifndef _WIN32
  // SteamVR is closing: the virtual displays kept since their monitors were removed go now, and
  // every capture below closes its own session (screens_capture_portal.hpp PortalParking).
  PortalParking::get().finish();
#endif
  session.quit=true;for(auto &extra:extraCaptures)extra->group.quit=true;
  for(auto &state:allStreams())state->cv.notify_all();
  if(captureThread.joinable())captureThread.join();
  for(auto &extra:extraCaptures)if(extra->worker.joinable())extra->worker.join();
  for(auto &m:monitors)if(m->renderer.joinable())m->renderer.join();
  // Overlays first, then OpenVR, and only then the Vulkan devices their images live on.
  laser.release();
  dockOutlines.destroy(overlay);
  for(auto &m:monitors){m->chrome.destroy(overlay);if(m->handle){overlay->ClearOverlayTexture(m->handle);overlay->DestroyOverlay(m->handle);}}
  if(placeholder)overlay->DestroyOverlay(placeholder);
  vr::VR_Shutdown();
  uploader.release();
  capture.reset();return 0;
}
