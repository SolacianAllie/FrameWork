from pathlib import Path
import json,re,shlex,subprocess
import os,tempfile
root=Path(__file__).resolve().parents[1]
workspace=tempfile.TemporaryDirectory(prefix='framework-bracer-native-');dest=Path(workspace.name)
headers=Path(os.environ.get('FRAMEWORK_OPENVR_HEADERS','/tmp/framework-openvr-sdk'))
lib=Path(os.environ.get('FRAMEWORK_OPENVR_LIB',str(Path.home()/'.local/share/Steam/steamapps/common/SteamVR/bin/linux64')))
import sys;sys.path.insert(0,str(root/'tests'));from native_source import overlay_source
source=overlay_source();a=source.index('class WristMenu {');b=source.index('\n};',a)+4
source=source[:a]+source[a:b].replace(' private:',' public:')+source[b:]
(dest/'overlay_fixture.cpp').write_text(source)
header=(headers/'openvr.h').read_text();a=header.index('class IVROverlay\n');b=header.index('\n};',a)
methods=re.findall(r'virtual\s+(.+?)=\s*0;',header[a:b],re.S)
names=[re.search(r'(\w+)\s*\(',m).group(1) for m in methods];create=names.index('CreateOverlay')
fixture=r'''
#define main framework_unused_main
#include "overlay_fixture.cpp"
#undef main
#include <cassert>
#include <iostream>
#include <set>
#include <algorithm>
#include <QThread>
static std::set<std::string> created;
static std::map<vr::VROverlayHandle_t,std::string> handles;
static int transforms=0,shows=0,widths=0;
static std::map<vr::VROverlayHandle_t,int> pictures;
static uintptr_t noop(){return 0;}
static vr::EVROverlayError transform(void*,vr::VROverlayHandle_t,vr::TrackedDeviceIndex_t,const vr::HmdMatrix34_t*){++transforms;return vr::VROverlayError_None;}
static vr::EVROverlayError show(void*,vr::VROverlayHandle_t){++shows;return vr::VROverlayError_None;}
static vr::EVROverlayError width(void*,vr::VROverlayHandle_t,float){++widths;return vr::VROverlayError_None;}
static vr::EVROverlayError raw(void*,vr::VROverlayHandle_t handle,void*,uint32_t,uint32_t,uint32_t){++pictures[handle];return vr::VROverlayError_None;}
static vr::EVROverlayError create(void*,const char *key,const char*,vr::VROverlayHandle_t *out){static uint64_t next=0;assert(created.insert(key).second);*out=++next;handles[*out]=key;return vr::VROverlayError_None;}
static vr::EVROverlayError destroy(void*,vr::VROverlayHandle_t handle){assert(handles.count(handle));created.erase(handles[handle]);handles.erase(handle);return vr::VROverlayError_None;}
int main(){
  QJsonArray previewGeometry;
  void *table[256];for(auto &p:table)p=reinterpret_cast<void*>(noop);table[CREATE_SLOT]=reinterpret_cast<void*>(create);table[RAW_SLOT]=reinterpret_cast<void*>(raw);
  table[TRANSFORM_SLOT]=reinterpret_cast<void*>(transform);table[SHOW_SLOT]=reinterpret_cast<void*>(show);table[WIDTH_SLOT]=reinterpret_cast<void*>(width);
  table[DESTROY_SLOT]=reinterpret_cast<void*>(destroy);
  struct Fake{void **table;} fake{table};auto *overlay=reinterpret_cast<vr::IVROverlay*>(&fake);
  WristMenu left(overlay,ICON_PATH),right(overlay,ICON_PATH,"secondary");
  assert(left.settings.on && left.settings.left && !right.settings.on && !right.settings.left);
  left.setRail(QJsonArray{QJsonObject{{"page","home"},{"enabled",true}}});right.setRail(QJsonArray{QJsonObject{{"page","home"},{"enabled",true}}});
  left.ensureButton();left.ensureRail();
  left.settings.load(QJsonObject{{"placements",QJsonObject{{"home",QJsonObject{{"face",5},{"along",.18},{"across",.003}}}}}});
  WristSettings restored;restored.load(left.settings.json());assert(restored.spot("home").face==5);
  assert(right.settings.placements.empty());
  // Unplaced, the FrameWork button and the first buttons sit on the Top rail (framework/overlay.py's
  // bracer_spots and the page's cuffSpot agree): face 7 on the left arm at rest, 1 on the right.
  assert(right.settings.spot("framework").face==right.settings.railFace(0)&&right.settings.railFace(0)==1);
  assert(right.settings.spot("home").face==right.settings.railFace(0));
  {WristSettings fresh;assert(fresh.spot("framework").face==7&&fresh.railFace(0)==7);}
  for(auto *menu:{&left,&right})for(double scale:{.5,1.,2.})for(float tilt:{-80.f,0.f,80.f}){
    menu->settings.bracerScale=scale;
    menu->settings.tilt=tilt;menu->settings.roll=35;menu->settings.spin=-30;
    menu->settings.side=.08;menu->settings.lift=-.04;menu->settings.along=.16;
    for(int face=0;face<8;++face){
      const bracer::Spot spot{face,.2,.002};const auto expected=bracer::position(spot,menu->settings.shape());
      const auto actual=menu->toCuff(menu->fromCuff(expected));assert(std::abs(actual.x-expected.x)<1e-6 && std::abs(actual.y-expected.y)<1e-6 && std::abs(actual.z-expected.z)<1e-6);
      const auto f=menu->spotFrame(spot);float depth=1;assert(menu->discDistance(f.origin,f.origin,f.face,menu->settings.railSize*scale/2,depth)==0);
      menu->settings.bracerFlare=face%2?.055f:0.f;
      menu->settings.placements["home"]=spot;menu->settings.buttonRotation=30;menu->settings.buttonRotations["home"]=-75;
      const auto actualFrame=menu->buttonFrame("home");
      const auto vec=[](V3 p){return QJsonArray{p.x,p.y,p.z};};
      previewGeometry.append(QJsonObject{{"wrist",menu->settings.json()},{"origin",vec(actualFrame.origin)},
        {"face",vec(actualFrame.face)},{"up",vec(actualFrame.up)},{"across",vec(actualFrame.across)},
        {"handleRail",menu->settings.handleRail()}});
    }
  }
  left.settings.frameworkButton=false;assert(right.settings.frameworkButton==false);
  right.settings.frameworkButton=true;assert(!left.settings.frameworkButton && right.settings.frameworkButton);
  // Editing exposes the laser even when normal button activation is touch-only.
  left.settings.frameworkButton=true;left.settings.buttonInput=WristSettings::Touch;
  left.settings.locked=true;left.syncLaser();assert(!left.buttonLaser);
  left.settings.locked=false;left.syncLaser();assert(left.buttonLaser && left.items[0].laser);
  left.settings.locked=true;left.syncLaser();assert(!left.buttonLaser);
  // Controller-relative shell geometry is sent once, then follows the tracked
  // device without repeating 24 OpenVR calls every frame.
  left.settings=WristSettings{};left.hand=1;left.expanded=true;
  vr::HmdMatrix34_t identity{};for(int i=0;i<3;++i)identity.m[i][i]=1;
  left.updateCuff(true,identity,identity,false,{},nullptr,nullptr);
  const int firstTransforms=transforms,firstShows=shows,firstWidths=widths;
  assert(firstTransforms==8 && firstShows==8);
  left.updateCuff(true,identity,identity,false,{},nullptr,nullptr);
  assert(transforms==firstTransforms && shows==firstShows && widths==firstWidths);
  left.settings.bracerScale=1.5;left.shellDirty=true;
  left.updateCuff(true,identity,identity,false,{},nullptr,nullptr);assert(transforms==firstTransforms+8);
  left.updateCuff(false,identity,identity,false,{},nullptr,nullptr);
  left.updateCuff(true,identity,identity,false,{},nullptr,nullptr);assert(shows==firstShows+8);
  // Unlocked by the Bracer's own Edit / Lock button (no apply()), the handle still gets its picture.
  {
    auto &menu=right;menu.settings=WristSettings{};menu.settings.left=false;menu.hand=2;
    menu.updateCuff(true,identity,identity,false,{},nullptr,nullptr);assert(!menu.bodyGrip);
    menu.settings.locked=false;menu.updateCuff(true,identity,identity,false,{},nullptr,nullptr);
    assert(menu.bodyGrip && pictures[menu.bodyGrip]==1);
    menu.updateCuff(true,identity,identity,false,{},nullptr,nullptr);assert(pictures[menu.bodyGrip]==1);
  }
  // The handle starts on the Bottom Inner rail and stays in that rail's plane as the wrist turns.
  {
    WristSettings first,second;second.left=false;
    assert(first.handleFace==-1 && first.handleRail()==2 && second.handleRail()==6);
    second.load(QJsonObject{{"handleFace",3}});assert(second.handleRail()==3);
    second.load(QJsonObject{{"handleFace",-1}});assert(second.handleRail()==6);
    second.load(QJsonObject{{"handleFace",8}});assert(second.handleFace==-1);
    assert(first.json().value("handleKnown").toBool() && first.json().value("handleFace").toInt()==-1);
    auto &menu=left;
    const auto &s=menu.settings;
    const auto rail=menu.spotFrame({s.handleRail(),s.handleAlong*s.bracerLength,0});
    const auto handle=menu.handleFrame();
    assert(length(handle.origin-(rail.origin+rail.face*(s.handleOffset*s.bracerScale)))<1e-6);
    assert(length(handle.face-rail.face)<1e-6);
    assert(length(cross(handle.across,handle.up)-handle.face)<1e-5);
    right.settings=WristSettings{};right.settings.on=false;right.settings.left=false;
  }
  // A tilted controller-model tip ray must land on all eight faces. Using the
  // controller's raw -Z axis would miss these targets.
  void *systemTable[256];for(auto &p:systemTable)p=reinterpret_cast<void*>(noop);
  Fake systemFake{systemTable};auto *system=reinterpret_cast<vr::IVRSystem*>(&systemFake);
  vr::TrackedDevicePose_t poses[vr::k_unMaxTrackedDeviceCount]{};
  left.settings=WristSettings{};left.settings.frameworkButton=false;left.settings.rail={"home"};left.settings.locked=false;
  for(float flare:{0.f,.06f})for(int face=0;face<8;++face){
    left.settings.bracerFlare=flare;
    const auto spot=bracer::clamp({face,.2,.003},left.settings.shape(),.03);const auto f=left.spotFrame(spot);
    assert(std::abs(dot(f.face,f.down))<1e-6 && std::abs(length(f.face)-1)<1e-6);
    left.laserTip={.01f,.02f,-.015f};left.laserForward=f.face*-1.f;
    auto dev=identity;const auto at=f.origin+f.face*.2f-left.laserTip;
    dev.m[0][3]=at.x;dev.m[1][3]=at.y;dev.m[2][3]=at.z;
    poses[2].bPoseIsValid=true;poses[2].mDeviceToAbsoluteTracking=dev;
    left.grab=WristMenu::Grab::Rail;left.grabItem=0;left.grabDevice=2;left.grabByLaser=true;
    left.carry(system,poses,identity,{});
    assert(left.dropAllowed && left.dropSpot->face==face && std::abs(left.dropSpot->along-spot.along)<1e-5 && left.dropSpot->across==0);
  }
  left.grab=WristMenu::Grab::None;left.settings=WristSettings{};
  left.settings.load(QJsonObject{{"size",.06},{"railSize",.04},{"placements",QJsonObject{{"home",QJsonObject{{"face",0},{"along",.04},{"across",.01}}}}}});
  assert(left.settings.layoutFree() && std::abs(left.settings.size-.06)<1e-6 && left.settings.spot("home").across==0);
  QJsonArray actions;for(const auto &key:kQuickActions)actions.append(QJsonObject{{"page",key},{"enabled",true}});left.setRail(actions);
  int toggles=0;left.togglePanel=[&](){++toggles;};left.settings.side=.2;
  left.pressItem(system,0,vr::k_unTrackedDeviceIndexInvalid,"test");assert(!left.settings.locked && left.wanted.isEmpty());
  left.pressItem(system,0,vr::k_unTrackedDeviceIndexInvalid,"test");assert(left.settings.locked);
  left.pressItem(system,1,vr::k_unTrackedDeviceIndexInvalid,"test");assert(std::abs(left.settings.side+.035)<1e-6);
  left.pressItem(system,2,vr::k_unTrackedDeviceIndexInvalid,"test");assert(toggles==1 && left.wanted.isEmpty());
  left.settings=WristSettings{};left.settings.on=true;left.settings.rail=QStringList{"tweaks","run:audio_slider"};
  QString cueKind;left.runAction=[&](const QString &){};left.cue=[&](const QString &kind){{cueKind=kind;}};
  left.setRail(QJsonArray{QJsonObject{{"page","tweaks"},{"enabled",true}},QJsonObject{{"page","run:audio_slider"},{"enabled",true},{"sound","tab"}}});
  left.pressItem(system,1,vr::k_unTrackedDeviceIndexInvalid,"test");assert(cueKind=="tab");
  left.test(QJsonObject{{"page","tweaks"},{"active","run:audio_slider"}});
  assert(left.wanted=="tweaks" && left.activePage=="run:audio_slider");
  left.test(QJsonObject{{"page","tweaks"}});assert(left.wanted=="tweaks" && left.activePage.isEmpty());
  left.test(QJsonObject{{"page","tweaks"},{"active","run:audio_slider"}});
  left.pressItem(system,1,vr::k_unTrackedDeviceIndexInvalid,"test");assert(cueKind=="close");
  left.pressItem(system,0,vr::k_unTrackedDeviceIndexInvalid,"test");
  assert(left.wanted.isEmpty() && left.activePage.isEmpty());
  left.test(QJsonObject{{"page","tweaks"},{"active","run:audio_slider"}});
  left.test(QJsonObject{{"page",""}});assert(left.wanted.isEmpty() && left.activePage.isEmpty());
  left.settings.load(QJsonObject{{"rail",QJsonArray{"home","bracer_move","bracer_lock"}}});
  assert(!left.settings.rail.contains("bracer_move") && left.settings.rail.contains("bracer_lock"));
  // Both real press paths resolve omitted controller ids, keep drag ownership
  // across facets, and commit the *release* ray rather than an older landing.
  for(auto *menu:{&left,&right}){
    menu->settings=WristSettings{};menu->settings.left=menu==&left;menu->settings.frameworkButton=false;
    menu->settings.rail={"home","manage"};menu->settings.locked=false;menu->settings.bracerFlare=.055;
    menu->hand=menu==&left?1:2;menu->other=menu==&left?2:1;menu->railT=1;
    menu->setRail(QJsonArray{QJsonObject{{"page","home"},{"enabled",true}},QJsonObject{{"page","manage"},{"enabled",true}}});
    menu->items[0].shown=true;menu->laserTip={};
    const auto pointRay=[&](int face,int slot){const auto f=menu->spotFrame({face,bracer::slotAlong(menu->settings.shape(),slot),0});
      menu->laserForward=f.face*-1.f;auto dev=identity;const auto at=f.origin+f.face*.2f;
      dev.m[0][3]=at.x;dev.m[1][3]=at.y;dev.m[2][3]=at.z;
      poses[menu->other].bPoseIsValid=true;poses[menu->other].mDeviceToAbsoluteTracking=dev;poses[menu->hand].bPoseIsValid=true;
    };
    pointRay(0,1);menu->grab=WristMenu::Grab::None;menu->holding=WristMenu::Hold::None;
    menu->laserHit(system,{0,vr::VREvent_MouseButtonDown,vr::k_unTrackedDeviceIndexInvalid},poses,identity,identity,{});
    assert(menu->grab==WristMenu::Grab::Rail && menu->grabDevice==menu->other);
    pointRay(2,3);menu->carry(system,poses,identity,{});assert(menu->dropAllowed && menu->dropSpot->face==2);
    menu->laserHit(system,{0,vr::VREvent_MouseButtonUp,menu->hand},poses,identity,identity,{});assert(menu->grab==WristMenu::Grab::Rail);
    // A theme/rail refresh keeps the carried page even if another item moves.
    menu->setRail(QJsonArray{QJsonObject{{"page","manage"},{"enabled",true}},QJsonObject{{"page","home"},{"enabled",true}}});
    assert(menu->grabItem==1);
    pointRay(5,4);menu->laserHit(system,{0,vr::VREvent_MouseButtonUp,menu->other},poses,identity,identity,{});
    assert(menu->grab==WristMenu::Grab::None && menu->settings.spot("home").face==5);
    assert(std::abs(menu->settings.spot("home").along-bracer::slotAlong(menu->settings.shape(),4))<1e-5);
    // Touch uses the same slots and can cross rails on the right arm as well.
    menu->grabItem=1;menu->startGrab(system,WristMenu::Grab::Rail,menu->other,false,poses,identity,{});
    const auto touchAt=menu->fromCuff(bracer::position({7,bracer::slotAlong(menu->settings.shape(),3),0},menu->settings.shape()));
    menu->carry(system,poses,identity,touchAt);assert(menu->dropAllowed && menu->dropSpot->face==7);menu->drop(system);
    assert(menu->settings.spot("home").face==7);
    // Snapped-slot stability, not world-space hand jitter, ends touch carries.
    const auto beginTouch=[&](){menu->settings.locked=false;menu->grabItem=1;menu->startGrab(system,WristMenu::Grab::Rail,menu->other,false,poses,identity,touchAt);};
    beginTouch();auto started=menu->grabSince;menu->grabMoved=true;
    const auto target=menu->fromCuff(bracer::position({6,bracer::slotAlong(menu->settings.shape(),4),0},menu->settings.shape()));
    for(int tick=0;tick<=800;tick+=20){const V3 jitter=target+V3{tick%40?.003f:-.003f,0,0};
      menu->projectDrop(poses[menu->other].mDeviceToAbsoluteTracking,identity,jitter);
      menu->settleTouch(system,started+tick,jitter,{0,0,1});
    }
    assert(menu->grab==WristMenu::Grab::None && menu->settings.spot("home").face==6 && !menu->items[1].armed);
    const auto saved=menu->settings.spot("home");beginTouch();started=menu->grabSince;
    menu->projectDrop(poses[menu->other].mDeviceToAbsoluteTracking,identity,{5,5,5});assert(!menu->dropAllowed);
    menu->settleTouch(system,started+1200,{5,5,5},{0,0,1});assert(menu->grab==WristMenu::Grab::None && menu->settings.spot("home").face==saved.face);
    beginTouch();started=menu->grabSince;menu->watchGrabTracking(false,started+499);assert(menu->grab!=WristMenu::Grab::None);
    menu->watchGrabTracking(false,started+500);assert(menu->grab==WristMenu::Grab::None);
    menu->holding=WristMenu::Hold::Item;menu->watchGrabTracking(false,started+501);
    assert(menu->holding==WristMenu::Hold::None);
    beginTouch();menu->projectDrop(poses[menu->other].mDeviceToAbsoluteTracking,identity,touchAt);
    menu->lock(system,menu->other);assert(menu->settings.locked && menu->grab==WristMenu::Grab::None);
    beginTouch();menu->settings.locked=true;menu->apply();assert(menu->settings.locked && menu->grab==WristMenu::Grab::None);
    beginTouch();started=menu->grabSince;menu->grabMoved=true;
    // Even seam jitter that never settles has a finite end.
    for(int tick=0;tick<=14000;tick+=100){
      menu->dropSpot=bracer::Spot{tick%200?3:4,bracer::slotAlong(menu->settings.shape(),4),0};menu->dropAllowed=true;
      menu->settleTouch(system,started+tick,{}, {0,0,1});
    }
    assert(menu->grab==WristMenu::Grab::None);
    menu->settings.locked=false;
    for(int face=0;face<8;++face){
      menu->settings.handleFace=face;menu->settings.handleAlong=.75;menu->settings.handleOffset=.04;menu->settings.handleRotation=0;
      const auto base=menu->spotFrame({face,menu->settings.bracerLength*.75,0}),handle=menu->handleFrame();
      assert(std::abs(dot(handle.origin-base.origin,base.face)-.04*menu->settings.bracerScale)<1e-6);
      menu->settings.handleRotation=90;const auto rotated=menu->handleFrame();
      assert(length(rotated.origin-handle.origin)<1e-6 && std::abs(dot(rotated.up,handle.up))<1e-6);
    }
    // No-launcher Bracers cannot fight their own mandatory expanded state.
    menu->expanded=true;menu->settings.retractAway=true;menu->settings.retractAfter=10;
    menu->settings.locked=true;menu->retractIfIdle(2000,11000);assert(menu->expanded);
    menu->settings.frameworkButton=true;menu->settings.locked=false;menu->retractIfIdle(2000,11000);assert(menu->expanded);
    menu->settings.locked=true;menu->retractIfIdle(2000,11000);assert(!menu->expanded);
    menu->setRail(QJsonArray{QJsonObject{{"page","accessibility"},{"enabled",true}}});
    int keyboards=0;menu->showKeyboard=[&](){++keyboards;};menu->wanted="manage";
    menu->pressItem(system,0,vr::k_unTrackedDeviceIndexInvalid,"test");assert(keyboards==1 && menu->wanted=="manage");
  }
  // Artwork rotates independently of body geometry, panel orientation and
  // the away-from-wrist expansion axis, including extreme body rotations.
  for(auto *menu:{&left,&right})for(float spin:{-180.f,-90.f,0.f,90.f,180.f})for(float tilt:{-80.f,0.f,80.f}){
    menu->settings=WristSettings{};menu->settings.left=menu==&left;menu->settings.spin=spin;menu->settings.tilt=tilt;
    const auto body=menu->settings.railDirection();assert(body.z>=-1e-6);
    const auto before=menu->buttonFrame("home"),panel=menu->panelFrame();
    menu->settings.buttonRotation=90;menu->settings.buttonRotations["home"]=90;
    const auto after=menu->buttonFrame("home"),panelAfter=menu->panelFrame();
    assert(length(before.origin-after.origin)<1e-6 && dot(before.up,after.up)<-.999);
    assert(length(panel.up-panelAfter.up)<1e-6 && length(menu->settings.railDirection()-body)<1e-6);
    V3 previous=menu->buttonFrame("home",0).origin;
    for(float reveal:{.2f,.5f,.8f,1.f}){const auto now=menu->buttonFrame("home",reveal).origin;assert(dot(now-previous,body)>=-1e-6);previous=now;}
    const auto shownBefore=menu->buttonPose("framework");menu->expanded=false;
    auto head=identity;head.m[1][1]=-1;menu->pressButton(system,vr::k_unTrackedDeviceIndexInvalid,identity,head,"test");
    const auto shownAfter=menu->buttonPose("framework");assert(menu->expanded && !std::memcmp(&shownBefore,&shownAfter,sizeof(shownBefore)));
  }
  // Touching the panel: a page that is not dragged scrolls as the tip moves; a slider (the page
  // says it is dragged) is pressed and dragged; a tip well through the panel (where it cannot be
  // seen, the game's controllers drawn under it) still touches; out again, a tap is a click.
  {
    auto &menu=left;std::vector<int> kinds;QPointF lastMoved;
    menu.pointer=[&](WristMenu::Pointer kind,QPointF,QPointF moved){kinds.push_back(int(kind));lastMoved=moved;};
    int asked=0;menu.touchStarted=[&](QPointF){++asked;};
    const float w=.2f,h=.1f;const auto at=[&](float x,float y,float z){return V3{x,y,z};};
    const auto count=[&](WristMenu::Pointer kind){return int(std::count(kinds.begin(),kinds.end(),int(kind)));};
    menu.endTouch();kinds.clear();
    menu.touchPanel(system,identity,w,h,at(0,0,.002f));assert(asked==1);
    menu.touchIsDrag(false);
    menu.touchPanel(system,identity,w,h,at(0,.012f,-.08f));
    menu.touchPanel(system,identity,w,h,at(0,.03f,-.12f));
    assert(count(WristMenu::Scroll)==2 && count(WristMenu::Press)==0 && lastMoved.y()<0);
    menu.touchPanel(system,identity,w,h,at(0,.03f,.2f));assert(count(WristMenu::Click)==0);
    kinds.clear();
    menu.touchPanel(system,identity,w,h,at(0,0,.002f));menu.touchIsDrag(true);
    menu.touchPanel(system,identity,w,h,at(.001f,0,0));assert(count(WristMenu::Press)==1);
    QThread::msleep(40);menu.touchPanel(system,identity,w,h,at(.05f,0,-.05f));assert(count(WristMenu::Drag)==1);
    menu.touchPanel(system,identity,w,h,at(.05f,0,.2f));assert(count(WristMenu::Release)==1 && count(WristMenu::Scroll)==0);
    kinds.clear();
    menu.touchPanel(system,identity,w,h,at(0,0,.002f));menu.touchIsDrag(false);
    menu.touchPanel(system,identity,w,h,at(0,0,.2f));assert(count(WristMenu::Click)==1);
    menu.endTouch();menu.pointer=nullptr;menu.touchStarted=nullptr;
  }
  // Switching a Bracer off lets go of every surface it made, cuffs included.
  left.releaseAll();right.releaseAll();assert(created.empty());
  QFile geometry(qEnvironmentVariable("FRAMEWORK_TEST_BRACER_PREVIEW_DUMP"));assert(geometry.open(QIODevice::WriteOnly));
  geometry.write(QJsonDocument(previewGeometry).toJson(QJsonDocument::Compact));geometry.close();
  std::cout<<"native dual Bracer settings, namespaces and transformed touch geometry passed\n";
}
'''.replace('ICON_PATH',json.dumps(str(root/'native/framework.svg'))).replace('CREATE_SLOT',str(create)).replace('DESTROY_SLOT',str(names.index('DestroyOverlay'))).replace('TRANSFORM_SLOT',str(names.index('SetOverlayTransformTrackedDeviceRelative'))).replace('SHOW_SLOT',str(names.index('ShowOverlay'))).replace('WIDTH_SLOT',str(names.index('SetOverlayWidthInMeters'))).replace('RAW_SLOT',str(names.index('SetOverlayRaw'))).replace('/mnt/Data/FrameWork/native/framework.svg',str(root/'native/framework.svg'))
(dest/'main.cpp').write_text(fixture)
flags=shlex.split(subprocess.check_output(['pkg-config','--cflags','--libs','Qt6WebEngineWidgets','Qt6Svg','vulkan'],text=True))
subprocess.run(['g++','-std=c++17','-O0','-Wno-subobject-linkage','-fPIC','-pthread','-I'+str(headers),'-I'+str(root/'native'),str(dest/'main.cpp'),*flags,
 '-L'+str(lib),'-lopenvr_api','-Wl,-rpath,'+str(lib),'-o',str(dest/'test')],check=True)
geometry=dest/'geometry.json'
subprocess.run([str(dest/'test')],check=True,env={**os.environ,'FRAMEWORK_TEST_BRACER_PREVIEW_DUMP':str(geometry)})
subprocess.run(['node',str(root/'tests/fixtures/bracer_preview_geometry.mjs'),str(geometry)],check=True)
