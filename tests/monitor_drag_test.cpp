// Exercise the actual Frame placement class without initializing a VR runtime.
#define main framework_unused_main
#include "../native/frame_overlay.cpp"
#undef main
#include <cassert>
#include <iostream>
#include <thread>

namespace {
void *systemMethods[128],*overlayMethods[192];
struct Stub {void **methods;};
Stub systemStub{systemMethods},overlayStub{overlayMethods};
float controllerX=0;
bool trigger=true,steamVisible=false;float triggerAnalog=0;
void unexpected(){std::abort();}
int widthCalls=0,curveCalls=0,transformCalls=0;
vr::EVROverlayError width(void *,vr::VROverlayHandle_t,float){++widthCalls;return vr::VROverlayError_None;}
vr::EVROverlayError curve(void *,vr::VROverlayHandle_t,float){++curveCalls;return vr::VROverlayError_None;}
vr::EVROverlayError transform(void *,vr::VROverlayHandle_t,vr::ETrackingUniverseOrigin,const vr::HmdMatrix34_t *){++transformCalls;return vr::VROverlayError_None;}
vr::ETrackedDeviceClass deviceClass(void *,vr::TrackedDeviceIndex_t d){return d==1?vr::TrackedDeviceClass_Controller:vr::TrackedDeviceClass_HMD;}
bool controller(void *,vr::TrackedDeviceIndex_t,vr::VRControllerState_t *state,uint32_t){
  *state={};if(trigger)state->ulButtonPressed=vr::ButtonMaskFromId(vr::k_EButton_SteamVR_Trigger);state->rAxis[1].x=triggerAnalog;return true;
}
vr::TrackedDeviceIndex_t role(void *,vr::ETrackedControllerRole which){return which==vr::TrackedControllerRole_LeftHand?1:vr::k_unTrackedDeviceIndexInvalid;}
uint32_t model(void *,vr::TrackedDeviceIndex_t,vr::ETrackedDeviceProperty,char *out,uint32_t,vr::ETrackedPropertyError *){out[0]=0;return 0;}
int32_t axisType(void *,vr::TrackedDeviceIndex_t,vr::ETrackedDeviceProperty prop,vr::ETrackedPropertyError *){return prop==vr::Prop_Axis1Type_Int32?vr::k_eControllerAxis_Trigger:vr::k_eControllerAxis_None;}
vr::EVROverlayError flag(void *,vr::VROverlayHandle_t,vr::VROverlayFlags,bool){return vr::VROverlayError_None;}
vr::EVROverlayError find(void *,const char *key,vr::VROverlayHandle_t *out){
  if(steamVisible && !std::strcmp(key,"valve.steam.gamepadui.main")){*out=99;return vr::VROverlayError_None;}
  return vr::VROverlayError_UnknownOverlay;
}
bool visible(void *,vr::VROverlayHandle_t handle){return handle==99 && steamVisible;}
uint32_t key(void *,vr::VROverlayHandle_t,char *,uint32_t,vr::EVROverlayError *error){*error=vr::VROverlayError_UnknownOverlay;return 0;}
vr::EVROverlayError scale(void *,vr::VROverlayHandle_t,vr::HmdVector2_t *out){*out={{1000,800}};return vr::VROverlayError_None;}
vr::EVROverlayError coordinates(void *,vr::VROverlayHandle_t,vr::ETrackingUniverseOrigin,vr::HmdVector2_t uv,vr::HmdMatrix34_t *out){
  *out=fromAxes({1,0,0},{0,1,0},{0,0,1},{-3+(uv.v[0]/1000-0.5f)*2,1.4f+(uv.v[1]/800-0.5f)*1.2f,-1.5f});
  return vr::VROverlayError_None;
}
bool intersection(void *,vr::VROverlayHandle_t,const vr::VROverlayIntersectionParams_t *p,vr::VROverlayIntersectionResults_t *out){
  const float t=(-1.5f-p->vSource.v[2])/p->vDirection.v[2];
  const V3 hit{p->vSource.v[0]+p->vDirection.v[0]*t,p->vSource.v[1]+p->vDirection.v[1]*t,-1.5f};
  if(!steamVisible || t<0 || std::abs(hit.x+3)>1 || std::abs(hit.y-1.4f)>0.6f)return false;
  *out={};out->vPoint={{hit.x,hit.y,hit.z}};out->vNormal={{0,0,1}};out->vUVs={{(hit.x+4)/2,(hit.y-0.8f)/1.2f}};out->fDistance=t;return true;
}
void tracking(void *,vr::ETrackingUniverseOrigin,float,vr::TrackedDevicePose_t *out,uint32_t count){
  for(uint32_t i=0;i<count;++i){out[i]={};if(i>1)continue;
    out[i].bPoseIsValid=out[i].bDeviceIsConnected=true;
    out[i].mDeviceToAbsoluteTracking={{{1,0,0,i==1?controllerX:0},{0,1,0,i==1?1.0f:1.7f},{0,0,1,0}}};}
}
}
namespace vr {
extern "C" uint32_t VR_InitInternal2(EVRInitError *,EVRApplicationType,const char *){std::abort();}
extern "C" uint32_t VR_GetInitToken(){return 1;}
extern "C" void *VR_GetGenericInterface(const char *name,EVRInitError *error){
  *error=VRInitError_None;if(!std::strcmp(name,IVRSystem_Version))return &systemStub;
  if(!std::strcmp(name,IVRRenderModels_Version)){*error=VRInitError_Init_InterfaceNotFound;return nullptr;}std::abort();
}
}
int main(){
  std::fill(std::begin(systemMethods),std::end(systemMethods),reinterpret_cast<void *>(unexpected));
  std::fill(std::begin(overlayMethods),std::end(overlayMethods),reinterpret_cast<void *>(unexpected));
  systemMethods[SYSTEM_POSES]=reinterpret_cast<void *>(tracking);
  systemMethods[SYSTEM_CLASS]=reinterpret_cast<void *>(deviceClass);
  systemMethods[SYSTEM_STATE]=reinterpret_cast<void *>(controller);
  systemMethods[SYSTEM_ROLE]=reinterpret_cast<void *>(role);
  systemMethods[SYSTEM_MODEL]=reinterpret_cast<void *>(model);
  systemMethods[SYSTEM_AXIS]=reinterpret_cast<void *>(axisType);
  overlayMethods[OVERLAY_WIDTH]=reinterpret_cast<void *>(width);
  overlayMethods[OVERLAY_CURVE]=reinterpret_cast<void *>(curve);
  overlayMethods[OVERLAY_TRANSFORM]=reinterpret_cast<void *>(transform);
  overlayMethods[OVERLAY_FIND]=reinterpret_cast<void *>(find);
  overlayMethods[OVERLAY_VISIBLE]=reinterpret_cast<void *>(visible);
  overlayMethods[OVERLAY_KEY]=reinterpret_cast<void *>(key);
  overlayMethods[OVERLAY_SCALE]=reinterpret_cast<void *>(scale);
  overlayMethods[OVERLAY_COORDS]=reinterpret_cast<void *>(coordinates);
  overlayMethods[OVERLAY_HIT]=reinterpret_cast<void *>(intersection);
  overlayMethods[OVERLAY_FLAG]=reinterpret_cast<void *>(flag);
  auto *overlay=reinterpret_cast<vr::IVROverlay *>(&overlayStub);
  {
    // A surface made again (a detached Command Bar) must be given its size, curve and pose
    // even when they are unchanged from the surface it replaces.
    const auto at=fromAxes({1,0,0},{0,1,0},{0,0,1},{0.5f,1.5f,-1.5f});
    PanelPose bar(overlay,7);
    bar.hold(at,0.8f,0.1f,0.25f);
    widthCalls=curveCalls=transformCalls=0;
    bar.setHandle(8);
    bar.hold(at,0.8f,0.1f,0.25f);
    assert(widthCalls==1 && curveCalls==1 && transformCalls==1);
  }
  const QJsonArray matrix{QJsonArray{1,0,0,0},QJsonArray{0,1,0,1.4},QJsonArray{0,0,1,-1.5}};
  QJsonObject target{{"id","monitor-0"},{"pose",matrix},{"visible",true},{"width_m",2},{"height_m",1.125},{"curvature",0},{"external_controls",true}};
  for(int side:{-1,1}){
    PanelPose panel(overlay,1);panel.setGaps(0.03f,0.03f);
    panel.hold(fromAxes({1,0,0},{0,1,0},{0,0,1},{side*1.33f,1.4f,-1.5f}),0.6f,0.8f,0);
    panel.setMonitorCandidates(QJsonArray{target});QString picked,pickedSide;
    panel.monitorSnapped=[&](const QString &id,const QString &s){picked=id;pickedSide=s;};
    assert(panel.snapToWindow());assert(picked=="monitor-0" && pickedSide==(side<0?"left":"right"));
    assert(panel.attached() && panel.monitorRequested());
    assert(std::abs(panel.heightMeters()-1.125f)<0.0001f);
    const auto docked=panel.centre();panel.setMonitor(false,{});
    assert(!panel.attached() && length(panel.centre()-docked)<0.0001f);
    assert(panel.snapToWindow());
    // Dragging a docked panel is permitted and detaches in place.
    const auto center=panel.centre();
    assert(panel.beginGrab("move",1,QPoint(100,10)));
    assert(!panel.grabReleased());
    assert(!panel.monitorRequested() && panel.moving() && picked.isEmpty());
    assert(length(panel.centre()-center)<0.0001f);
    controllerX+=0.4f;panel.update(true);assert(length(panel.centre()-center)>0.2f);
    // No overlay MouseButtonUp: controller release still finalizes the drag.
    trigger=false;assert(panel.grabReleased());trigger=true;
    panel.snaps=false;assert(panel.endGrab());
  }
  PanelPose panel(overlay,1);panel.setGaps(0.03f,0.03f);
  for(int place:{0,1,2}){
    vr::HmdMatrix34_t pose{};float curve=0;
    assert(panel.monitorAbove(target,place,0.8f,0.1f,pose,curve));
    assert(std::abs(pose.m[0][3]-(-0.6f+0.6f*place))<0.0001f);
    assert(std::abs(pose.m[1][3]-(1.4f+1.125f/2+0.03f+0.05f))<0.0001f);
    assert(curve==0);
    // Both the full Panel and Bar can find this top region before menu docking.
    PanelPose moved(overlay,2);moved.hold(pose,0.8f,0.1f,0);
    panel.setMonitorCandidates(QJsonArray{target});
    auto barDrop=panel.findDrop(moved,true);assert(barDrop.valid && !barDrop.steam && barDrop.top==place);
    auto panelDrop=panel.findDrop(moved,false);assert(panelDrop.valid && panelDrop.top==place);
    assert(moved.applyDrop(panelDrop));assert(moved.placement.top==place && moved.monitorRequested());
  }
  PanelPose wideBar(overlay,3);
  wideBar.hold(fromAxes({1,0,0},{0,1,0},{0,0,1},{0,1.4f+1.125f/2+0.03f+0.05f,-1.5f}),2,0.1f,0);
  assert(panel.findDrop(wideBar,true).top==1); // full-width ties prefer centre
  // The Panel may remain on a monitor while the Bar returns to Steam. Steam
  // discovery must not depend on the Panel's currently selected dock system.
  steamVisible=true;panel.invalidateSteamCandidates();
  panel.setMonitor(true,target);panel.update(true);assert(panel.monitorRequested());
  for(int place:{0,1,2}){
    vr::HmdMatrix34_t steamPose{};float steamCurve=0;
    assert(panel.steamAbove(place,0.8f,0.1f,steamPose,steamCurve));
    PanelPose moved(overlay,3);moved.hold(steamPose,0.8f,0.1f,0);
    auto drop=panel.findDrop(moved,true);assert(drop.valid && drop.steam && drop.top==place);
    // The same release can transfer a full Panel to Steam, then back again.
    auto panelDrop=panel.findDrop(moved,false);assert(panelDrop.valid && panelDrop.steam);
    assert(moved.applyDrop(panelDrop));assert(!moved.monitorRequested() && moved.attached());
    assert(moved.placement.json().value("top").toInt(-1)==place);
    moved.hold(fromAxes({1,0,0},{0,1,0},{0,0,1},{1.33f,1.4f,-1.5f}),0.6f,0.8f,0);
    panelDrop=panel.findDrop(moved,false);assert(panelDrop.valid && !panelDrop.steam && panelDrop.side==1);
    assert(moved.applyDrop(panelDrop));assert(moved.monitorRequested() && moved.placement.top==-1);
  }
  // The Dashboard button returns an open Panel from a hidden monitor, clears
  // its persisted monitor selection, and a second press keeps normal toggle behavior.
  PanelPose summoned(overlay,8);QString summonedId="unset";
  summoned.monitorSnapped=[&](const QString &id,const QString &){summonedId=id;};
  summoned.setMonitor(true,target);summoned.update(true);assert(summoned.monitorRequested());
  target["visible"]=false;summoned.setMonitor(true,target);summoned.update(true);
  assert(summoned.summonDashboard());assert(!summoned.monitorRequested() && summoned.attached() && summonedId.isEmpty());
  assert(summoned.centre().x<-1.5f && !summoned.away());assert(!summoned.summonDashboard());
  target["visible"]=true;
  // An unrelated free Panel also returns; no monitor selection is needed.
  summoned.setAttach(false);assert(summoned.summonDashboard());
  // Off-centre side drops are accepted; unrelated depth or distant points are not.
  PanelPose moved(overlay,4);moved.hold(fromAxes({1,0,0},{0,1,0},{0,0,1},{1.38f,1.7f,-1.4f}),0.6f,0.8f,0);
  assert(panel.findDrop(moved,false).valid);
  moved.hold(fromAxes({1,0,0},{0,1,0},{0,0,1},{4,4,-4}),0.6f,0.8f,0);
  assert(!panel.findDrop(moved,false).valid);
  steamVisible=false;panel.invalidateSteamCandidates();
  target["curvature"]=0.2;
  vr::HmdMatrix34_t pose{};float curve=0;
  assert(panel.monitorAbove(target,0,0.8f,0.1f,pose,curve));assert(curve>0 && pose.m[2][3]>-1.5f);
  target["visible"]=false;assert(!panel.monitorAbove(target,0,0.8f,0.1f,pose,curve));
  panel.setMonitorCandidates(QJsonArray{target});assert(panel.freshMonitorCandidates().size()==1);
  std::this_thread::sleep_for(std::chrono::milliseconds(770));assert(panel.freshMonitorCandidates().isEmpty());
  // The real Frame trigger ray can activate a Bar without overlay mouse-down,
  // including analog pulls, while excluding held-trigger sweep-over clicks.
  LaserGate gate(overlay);steamVisible=true;controllerX=-3;trigger=false;
  std::this_thread::sleep_for(std::chrono::milliseconds(35));gate.update({{99,"bar"}},false);
  auto rays=gate.triggerRays(99,{1000,800,0});assert(rays[0].surface==99 && !rays[0].rising);
  assert(gate.hitPoints(99,vr::k_unTrackedDeviceIndexInvalid).size()==1); // one tracked hand, source omitted
  assert(std::abs(rays[0].mouse.x-500)<0.01f && std::abs(rays[0].mouse.y-133.333f)<0.01f);
  triggerAnalog=0.4f;rays=gate.triggerRays(99,{1000,800,0});assert(rays[0].rising && rays[0].pressed);
  rays=gate.triggerRays(99,{1000,800,0});assert(!rays[0].rising);
  triggerAnalog=0.2f;rays=gate.triggerRays(99,{1000,800,0});assert(rays[0].pressed);
  triggerAnalog=0;rays=gate.triggerRays(99,{1000,800,0});assert(!rays[0].pressed);
  trigger=true;gate.triggerRays(0,{1000,800,0});rays=gate.triggerRays(99,{1000,800,0});assert(!rays[0].rising);
  trigger=false;triggerAnalog=0;gate.triggerRays(99,{1000,800,0});
  const auto time=LaserGate::clockMs();
  auto physical=[&](int sequence,bool pressed){return QJsonObject{{"sample_id",sequence},{"frame_clock_ms",qint64(time)},
    {"hands",QJsonObject{{"left",QJsonObject{{"trigger_known",true},{"trigger",pressed}}},{"right",QJsonObject{{"trigger_known",false},{"trigger",false}}}}}};};
  gate.physicalInput(physical(1,false));gate.triggerRays(99,{1000,800,0});
  gate.physicalInput(physical(2,true));rays=gate.triggerRays(99,{1000,800,0});assert(rays[0].rising && rays[0].pressed && rays[0].surface==99);
  gate.physicalInput(physical(2,false));rays=gate.triggerRays(99,{1000,800,0});assert(rays[0].pressed); // no replay
  gate.physicalInput(physical(3,false));rays=gate.triggerRays(99,{1000,800,0});assert(!rays[0].pressed);
  auto stale=physical(4,true);stale["frame_clock_ms"]=qint64(time-501);gate.physicalInput(stale);rays=gate.triggerRays(99,{1000,800,0});assert(!rays[0].pressed);
  gate.update({},false);
  // Top-mounted Panel mouse mapping uses the actual curved visible surface,
  // including the right edge and the cropped portion of a larger GPU canvas.
  for(float curve:{0.f,0.15f,0.35f}){
    PanelPose top(overlay,1);const auto basis=fromAxes({1,0,0},{0,1,0},{0,0,1},{0,1.5f,-1.5f});
    top.hold(basis,0.6f,0.8f,curve);
    for(float u:{0.05f,0.5f,0.8f,0.95f})for(float v:{0.1f,0.5f,0.9f}){
      const float r=curve?0.6f/(2*kPi*curve):0,t=2*kPi*curve*(u-0.5f);
      const auto p=apply(basis,{r?r*std::sin(t):(u-0.5f)*0.6f,(v-0.5f)*0.8f,r?r*(1-std::cos(t)):0});
      const vr::HmdVector3_t hit{{p.x,p.y,p.z}};vr::VREvent_Mouse_t mouse{};
      const MouseMap canvas{2048,1024,0};const vr::VRTextureBounds_t bounds{0,0,600.f/2048,800.f/1024};
      assert(top.mousePoint(hit,canvas,bounds,mouse));gMap=&canvas;
      const auto pixel=viewPointOf(mouse,QSize(600,800));
      assert(std::abs(pixel.x()-u*600)<2 && std::abs(pixel.y()-(1-v)*800)<2);
    }
  }
  gMap=&gMainMap;
  // The actual Bar move path relinquishes either dock immediately, retaining
  // the same world pose/page after its old monitor tracking expires.
  for(bool fromSteam:{false,true}){
    PanelPose bar(overlay,3);bar.hold(fromAxes({1,0,0},{0,1,0},{0,0,1},{-3,1.8f,-1.5f}),0.8f,0.12f,0);
    BarDockBinding binding;binding.monitor=!fromSteam;binding.steam=fromSteam;binding.position=1;binding.target=target;
    const auto center=bar.centre();trigger=true;
    assert(binding.beginMove(bar,1,QPoint(100,10)));
    assert(!binding.monitor && !binding.steam && binding.position==-1 && binding.target.isEmpty());
    assert(length(bar.centre()-center)<0.0001f && bar.moving());
    assert(binding.available(false,false) && BarDockBinding::ownPage(true));
    controllerX+=0.2f;bar.update(true);assert(length(bar.centre()-center)>0.1f);
    trigger=false;assert(bar.grabReleased());bar.snaps=false;assert(bar.endGrab());
    assert(binding.available(false,false));
  }
  // Return-to-Panel followed by Detach always releases at the Panel. An old
  // off-screen pose and an arriving free-dock acknowledgement cannot restore it.
  for(bool attached:{false,true}){
    PanelPose owner(overlay,1),bar(overlay,3);
    owner.hold(fromAxes({1,0,0},{0,1,0},{0,0,1},{0.6f,1.4f,-1.5f}),0.8f,0.9f,0);
    if(attached){owner.setMonitor(true,target);owner.update(true);}
    bar.hold(fromAxes({1,0,0},{0,1,0},{0,0,1},{8,4,-8}),2.0f,0.1f,0.3f);
    BarPanelRelease release;release.begin(owner);const auto origin=owner.centre();
    BarDockBinding binding;binding.monitor=true;binding.position=2;binding.target=target;
    binding.detach();assert(release.pending && binding.available(false,false));
    release.apply(bar,0.8f,0.12f);assert(!release.pending);
    assert(std::abs(bar.centre().x-origin.x)<0.001f && std::abs(bar.centre().z-origin.z)<0.001f);
    assert(bar.centre().y>origin.y && bar.centre().y<origin.y+0.8f);
    // Returning once more and releasing beside a different Panel uses its new location.
    owner.hold(fromAxes({1,0,0},{0,1,0},{0,0,1},{-0.8f,1.1f,-1.0f}),0.8f,0.9f,0);
    release.begin(owner);release.apply(bar,0.8f,0.12f);assert(std::abs(bar.centre().x+0.8f)<0.001f);
  }
  std::cout<<"Panel edge drops, drag-away, independent bar anchors and target expiry passed\n";
}
