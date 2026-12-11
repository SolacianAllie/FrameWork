// The Bracer's geometry helpers and WristSettings (its saved fit, layout and behaviour).
// Part of frame_overlay.cpp, included after its anonymous namespace at this point: one translation unit,
// so it uses what the file defines above it. Not a standalone header.
#pragma once
// ---- the Bracer -----------------------------------------------------------------------
// FrameWork's button on one controller, like a watch face. It shows only while its face is
// turned toward the wearer's head (within `angle` degrees) and is pressed by touching it with
// the other controller's tip: no laser, so it never takes a running game's input. A touch counts
// only while the button is showing, and only after the other controller has been away from it.
// Pressed, it extends a row of module buttons down the arm; a module opens in a panel rising
// from the arm, used by touch or (a setting) SteamVR's laser.
// Every motion comes from moving and cropping the surfaces here, not from the page.

// Modules the arm can hold, by the page's names (main_ui.js openPage), in the order offered.
const QStringList kQuickActions={"bracer_lock","bracer_home","panel_toggle"};
const QStringList kRailPages = QStringList{"home", "cooling", "diagnostics", "devices", "controls", "screens", "customization", "capture", "playspaces", "tweaks", "manage", "accessibility"}+kQuickActions;
// A button that runs one of Controls' actions (the user's commands too): `run:<action>`. Its press
// goes to the service (WristMenu::runAction); its artwork comes from the page like the others'.
bool runPage(const QString &key) {
  static const QRegularExpression pattern("^run:(command:)?[a-z0-9_-]{1,32}$");
  return pattern.match(key).hasMatch();
}
bool railPage(const QString &key) { return kRailPages.contains(key) || runPage(key); }
// The artwork's upright: every button is turned this much more than its rotation settings say,
// so that 0 stands it upright on the arm (before FrameWork 1.1.1, -180 did).
constexpr float kButtonUpright = 180.f;

vr::HmdMatrix34_t compose(const vr::HmdMatrix34_t &a, const vr::HmdMatrix34_t &b) {
  vr::HmdMatrix34_t r{};
  for (int i = 0; i < 3; ++i)
    for (int j = 0; j < 4; ++j)
      r.m[i][j] = a.m[i][0] * b.m[0][j] + a.m[i][1] * b.m[1][j] + a.m[i][2] * b.m[2][j] + (j == 3 ? a.m[i][3] : 0.0f);
  return r;
}
// Turns `a` towards `b` (and `b` away from `a`) by `degrees`: a rotation in their plane.
void turnAxes(V3 &a, V3 &b, float degrees) {
  const float r = degrees * kPi / 180.0f, c = std::cos(r), s = std::sin(r);
  const V3 na = a * c + b * s, nb = b * c - a * s;
  a = na; b = nb;
}
float smooth(float t) { t = std::clamp(t, 0.0f, 1.0f); return t * t * (3 - 2 * t); }
// The inverse of a rigid transform (unit axes): what `m` maps to, back into `m`'s own space.
vr::HmdMatrix34_t invertRigid(const vr::HmdMatrix34_t &m) {
  const V3 x = column(m, 0), y = column(m, 1), z = column(m, 2), t = column(m, 3);
  return {{{x.x, x.y, x.z, -dot(x, t)}, {y.x, y.y, y.z, -dot(y, t)}, {z.x, z.y, z.z, -dot(z, t)}}};
}
float wrapDegrees(float d) { while (d > 180.0f) d -= 360.0f; while (d <= -180.0f) d += 360.0f; return d; }
// The turns (degrees) that give axes `x, y, z` from base axes `bx, by, bz`, undoing
// turnAxes(y, z, a); turnAxes(z, x, b); turnAxes(x, y, c): `a` about x, then `b` about the new y,
// then `c` about the new z. `b` comes out within ±90°.
void axesToTurns(V3 x, V3 y, V3 z, V3 bx, V3 by, V3 bz, float &a, float &b, float &c) {
  const float deg = 180.0f / kPi;
  b = std::asin(std::clamp(dot(z, bx), -1.0f, 1.0f)) * deg;
  a = std::atan2(-dot(z, by), dot(z, bz)) * deg;
  c = std::atan2(-dot(y, bx), dot(x, bx)) * deg;
}

struct WristSettings {
  bool on = true, left = true, frameworkButton = true;
  float bracerRadius=.065f,bracerLength=.36f,bracerScale=1.f,bracerFlare=0.f,shellOpacity=.045f;
  std::map<QString,bracer::Spot> placements;
  float buttonRotation=0;
  std::map<QString,float> buttonRotations;
  // The four-arrow handle's rail: a face (0-7), or -1 for the Bottom Inner rail of this fit.
  int handleFace=-1;bool handleGuide=true;
  float handleAlong=.5f,handleOffset=.025f,handleRotation=0;
  float rotation(const QString &key)const{const auto found=buttonRotations.find(key);return kButtonUpright+buttonRotation+(found==buttonRotations.end()?0:found->second);}
  bracer::Shape shape() const {return {bracerRadius,bracerLength,bracerScale,bracerFlare,std::max(double(railStep),std::max(double(size),double(railSize))*1.08)};}
  bracer::Spot spot(const QString &page) const {
    const double size=page=="framework"?this->size:railSize;
    const auto found=placements.find(page);
    if(found!=placements.end())return bracer::clamp(found->second,shape(),size);
    return defaultSpot(page=="framework"?0:std::max(0,int(rail.indexOf(page)))+1);
  }
  // Where a button with no place of its own goes: the FrameWork button first on the Top rail, then
  // the rail's buttons in order along it, then on round the rails as the settings list them (Top,
  // Top Inner, Inner, Bottom Inner, Bottom, Bottom Outer, Outer, Top Outer). The page's cuffSpot
  // does the same.
  bracer::Spot defaultSpot(int index) const {
    static constexpr int kRailSequence[8]={0,7,6,5,4,3,2,1};
    const auto s=shape();const int n=bracer::slotCount(s);
    return {railFace(kRailSequence[(index/n)%8]),bracer::slotAlong(s,index%n),0};
  }
  bool packSlots(){
    auto keys=rail;if(frameworkButton)keys.prepend("framework");
    std::vector<bracer::Button> buttons;for(const auto &key:keys)buttons.push_back({spot(key),key=="framework"?size:railSize});
    const auto fitted=bracer::pack(buttons,shape());if(!fitted)return false;
    for(int i=0;i<keys.size();++i)placements[keys[i]]=(*fitted)[i];
    return true;
  }
  bool layoutFree() const {
    std::vector<bracer::Button> previous;
    auto keys=rail;if(frameworkButton)keys.prepend("framework");
    for(const auto &key:keys){const double width=key=="framework"?size:railSize;
      if(!bracer::free(spot(key),width,shape(),previous))return false;
      previous.push_back({spot(key),width});}
    return true;
  }
  // The button: size (m) and viewing angle (degrees); its place on the controller (m: `side`
  // towards the thumb of a left hand, `lift` up from the controller, `along` back towards the
  // wrist) and turn (degrees: `tilt` about its left-right line, `roll` about its length,
  // `spin` about its face); `touch`: how near (m) the other controller's tip must come.
  // The defaults put it on the inner wrist (the settings' "Inner Wrist" starting place).
  float size = 0.045f, angle = 45.0f, side = -0.035f, lift = 0.055f, along = 0.19f;
  float tilt = 0.0f, roll = 65.0f, spin = 60.0f, touch = 0.015f;
  // Which side of the wrist it is on (the inner wrist, or the back like a watch), and the other
  // side's own placement (`placeKeys`), kept for switching back. Settings does the switching.
  bool watch = false;
  QJsonObject otherSide, homes;
  // The arm's buttons: which modules, in order; their size and spacing (m); and `railTurn`,
  // degrees turning their route from straight down the arm.
  QStringList rail{"home", "cooling", "diagnostics", "screens", "manage", "accessibility"};
  bool screensKnown = false;
  float railSize = 0.045f, railStep = 0.04f, railTurn = 0.0f;
  // The module panel: size (m) and text size; where it stands from the arm's buttons (m: along
  // them, up from them, out of the arm) and its turn (degrees about each of those lines).
  float panelWidth = 0.22f, panelHeight = 0.16f, panelZoom = 1.0f;
  float panelX = 0.0f, panelY = 0.01f, panelZ = 0.0f, panelTilt = 0.0f, panelTurn = 0.0f, panelRoll = 0.0f;
  // FrameWork's keyboard opened by this arm's Keyboard button opens on this arm, placed as the
  // panel is (m along, up from and out of the FrameWork button's spot; degrees about those lines),
  // `keyboardWidth` wide. `keyboardKeep`: FrameWork's keyboard stays open (it opens again when a
  // click on FrameWork's own things closes it) until its hide key or the Keyboard button.
  bool keyboardKeep = false;
  float keyboardWidth = 0.40f, keyboardX = 0.0f, keyboardY = -0.06f, keyboardZ = 0.04f;
  float keyboardTilt = 0.0f, keyboardTurn = 0.0f, keyboardRoll = 0.0f;
  // `anim`: how long each motion takes (ms; 0 for none). `panelInput`: how the module panel is
  // used: touch with the other controller's tip, SteamVR's laser, or both.
  float anim = 220.0f;
  enum Input { Touch, Laser, Both };
  Input panelInput = Both;
  // How the Bracer button and arm buttons are pressed (touch by default: with the laser on them,
  // it points at them whenever the button shows). `locked`: unlocked, the button, the arm's
  // buttons and the panel can be picked up and moved (see WristMenu's Grab).
  Input buttonInput = Touch;
  bool locked = true;
  // Retracting by itself (otherwise only the Bracer button retracts the arm): `retractAway`, once
  // the wrist has been turned away for a moment; `retractAfter`, seconds with no module open and
  // nothing pressed (0: never).
  bool retractAway = false;
  float retractAfter = 0.0f;
  static Input inputFrom(const QString &text, Input fallback) {
    return text == "touch" ? Touch : text == "laser" ? Laser : text == "both" ? Both : fallback;
  }
  static QString inputName(Input input) { return input == Touch ? "touch" : input == Laser ? "laser" : "both"; }
  // Kept for the left hand; on the right hand the button is placed as its mirror image.
  struct Field { const char *key; float WristSettings::*value; double lo, hi; };
  static const std::vector<Field> &fields() {
    static const std::vector<Field> all = {
      {"size", &WristSettings::size, 0.025, 0.08}, {"angle", &WristSettings::angle, 15, 80},
      {"side", &WristSettings::side, -0.30, 0.30}, {"lift", &WristSettings::lift, -0.20, 0.30},
      {"along", &WristSettings::along, -0.15, 0.60}, {"tilt", &WristSettings::tilt, -90, 90},
      {"roll", &WristSettings::roll, -180, 180}, {"spin", &WristSettings::spin, -180, 180},
      {"touch", &WristSettings::touch, 0.005, 0.06},
      {"railSize", &WristSettings::railSize, 0.02, 0.06}, {"railStep", &WristSettings::railStep, 0.025, 0.10},
      {"railTurn", &WristSettings::railTurn, -180, 180},
      {"panelWidth", &WristSettings::panelWidth, 0.10, 0.50}, {"panelHeight", &WristSettings::panelHeight, 0.08, 0.40},
      {"panelZoom", &WristSettings::panelZoom, 0.5, 2.0}, {"panelX", &WristSettings::panelX, -0.30, 0.30},
      {"panelY", &WristSettings::panelY, -0.20, 0.30}, {"panelZ", &WristSettings::panelZ, -0.10, 0.20},
      {"panelTilt", &WristSettings::panelTilt, -90, 90}, {"panelTurn", &WristSettings::panelTurn, -90, 90},
      {"panelRoll", &WristSettings::panelRoll, -180, 180},
      {"keyboardWidth", &WristSettings::keyboardWidth, .15, .80}, {"keyboardX", &WristSettings::keyboardX, -.60, .60},
      {"keyboardY", &WristSettings::keyboardY, -.60, .60}, {"keyboardZ", &WristSettings::keyboardZ, -.40, .50},
      {"keyboardTilt", &WristSettings::keyboardTilt, -180, 180}, {"keyboardTurn", &WristSettings::keyboardTurn, -90, 90},
      {"keyboardRoll", &WristSettings::keyboardRoll, -180, 180},
      {"bracerRadius", &WristSettings::bracerRadius, .03, .12}, {"bracerLength", &WristSettings::bracerLength, .12, .60},
      {"bracerScale", &WristSettings::bracerScale, .5, 2}, {"shellOpacity", &WristSettings::shellOpacity, 0, .35},
      {"bracerFlare", &WristSettings::bracerFlare, 0, .10},
      {"buttonRotation", &WristSettings::buttonRotation, -180, 180},
      {"handleAlong", &WristSettings::handleAlong, 0, 1},{"handleOffset", &WristSettings::handleOffset, 0, .15},
      {"handleRotation", &WristSettings::handleRotation, -180, 180},
      {"anim", &WristSettings::anim, 0, 800}, {"retractAfter", &WristSettings::retractAfter, 0, 600}};
    return all;
  }
  // The settings that place the button, its arm buttons and panel on one side of the wrist.
  static const QStringList &placeKeys() {
    static const QStringList keys{"side", "lift", "along", "tilt", "roll", "spin", "railTurn", "panelX", "panelY",
                                  "panelZ", "panelTilt", "panelTurn", "panelRoll"};
    return keys;
  }
  // A placement for one side: only `placeKeys`, each within its limits.
  static bool validPlace(const QJsonObject &place) {
    for (auto it = place.begin(); it != place.end(); ++it) {
      bool valid = false;
      for (const Field &f : fields())
        valid = valid || (it.key() == f.key && placeKeys().contains(it.key()) && it.value().isDouble() &&
                          std::isfinite(it.value().toDouble()) && it.value().toDouble() >= f.lo && it.value().toDouble() <= f.hi);
      if (!valid) return false;
    }
    return true;
  }
  // Fields present and valid in `o` replace the current ones.
  void load(const QJsonObject &o) {
    const double handleRail=o.value("handleFace").toDouble(-2);
    if(std::isfinite(handleRail) && handleRail==std::floor(handleRail) && handleRail>=-1 && handleRail<8)handleFace=int(handleRail);
    if(o.value("handleGuide").isBool())handleGuide=o.value("handleGuide").toBool();
    if(o.value("buttonRotations").isObject()){
      std::map<QString,float> next;bool valid=true;const auto rotations=o.value("buttonRotations").toObject();
      for(auto it=rotations.begin();it!=rotations.end();++it){const double angle=it.value().toDouble(NAN);
        if(it.key()=="bracer_move")continue;
        if((it.key()!="framework" && !railPage(it.key())) || !std::isfinite(angle) || std::abs(angle)>180){valid=false;break;}
        next[it.key()]=float(angle);
      }if(valid)buttonRotations=next;
    }
    if (o.value("on").isBool()) on = o.value("on").toBool();
    if(o.value("frameworkButton").isBool())frameworkButton=o.value("frameworkButton").toBool();
    if(o.value("placements").isObject()){
      std::map<QString,bracer::Spot> next;bool valid=true;
      const auto spots=o.value("placements").toObject();
      for(auto it=spots.begin();it!=spots.end();++it){
        if(it.key()=="bracer_move")continue;
        const auto v=it.value().toObject();const double face=v.value("face").toDouble(-1),along=v.value("along").toDouble(-1),across=v.value("across").toDouble(NAN);
        if((it.key()!="framework" && !railPage(it.key())) || v.size()!=3 || !std::isfinite(face) || face!=std::floor(face) || face<0 || face>7 ||
           !std::isfinite(along) || along<0 || along>.6 || !std::isfinite(across) || std::abs(across)>.12){valid=false;break;}
        next[it.key()]={int(face),along,across};
      }
      if(valid)placements=next;
    }
    if (o.value("place").toString() == "inner") watch = false;
    else if (o.value("place").toString() == "watch") watch = true;
    if (o.value("otherSide").isObject() && validPlace(o.value("otherSide").toObject())) otherSide = o.value("otherSide").toObject();
    // `homes`: each side's Default Location, as the user set it.
    if (o.value("homes").isObject()) {
      const QJsonObject list = o.value("homes").toObject();
      bool valid = true;
      for (auto it = list.begin(); it != list.end(); ++it)
        valid = valid && (it.key() == "inner" || it.key() == "watch") && it.value().isObject() &&
                validPlace(it.value().toObject());
      if (valid) homes = list;
    }
    if (o.value("hand").toString() == "left") left = true;
    else if (o.value("hand").toString() == "right") left = false;
    for (const Field &f : fields()) {
      const QJsonValue v = o.value(f.key);
      if (v.isDouble() && std::isfinite(v.toDouble()) && v.toDouble() >= f.lo && v.toDouble() <= f.hi)
        this->*f.value = float(v.toDouble());
    }
    panelInput = inputFrom(o.value("panelInput").toString(), panelInput);
    buttonInput = inputFrom(o.value("buttonInput").toString(), buttonInput);
    if (o.value("locked").isBool()) locked = o.value("locked").toBool();
    if (o.value("keyboardKeep").isBool()) keyboardKeep = o.value("keyboardKeep").toBool();
    if (o.value("retractAway").isBool()) retractAway = o.value("retractAway").toBool();
    if (o.value("rail").isArray()) {
      QStringList pages;
      for (const QJsonValue &v : o.value("rail").toArray()) {
        const QString page = v.toString();
        if(page=="bracer_move")continue;
        if (!railPage(page) || pages.contains(page)) return;
        pages << page;
      }
      rail = pages;
    }
    if(o.contains("rail") && o.contains("size") && !o.value("buttonSizingKnown").toBool()){
      for(const auto &[before,after]:std::array<std::pair<float,float>,3>{{{.025f,.035f},{.03f,.045f},{.04f,.06f}}})
        if(std::abs(railSize-before)<1e-5f){railSize=after;break;}
    }
    // Offer the new Screens module once without rearranging existing arm buttons.
    // Later explicit removal is respected by the persisted migration marker.
    if(o.value("screensKnown").toBool())screensKnown=true;
    if(!o.contains("bracerRadius") && !rail.contains("accessibility"))rail<<"accessibility";
    if(!screensKnown) {
      if(!rail.contains("screens")){const int at=rail.indexOf("manage");rail.insert(at<0?rail.size():at,"screens");}
      screensKnown=true;
    }
    // Saved free positions migrate to centered slots. Body/button-size changes
    // safely re-slot conflicting buttons rather than rejecting the Large preset.
    bool refit=false;for(const auto &key:{"bracerRadius","bracerLength","bracerFlare","size","railSize","railStep","rail","frameworkButton"})refit|=o.contains(key);
    if(refit)packSlots();
  }
  QJsonObject json() const {
    QJsonObject o{{"on", on}, {"frameworkButton",frameworkButton}, {"hand", left ? "left" : "right"}, {"rail", QJsonArray::fromStringList(rail)}, {"screensKnown",true},
                  {"panelInput", inputName(panelInput)}, {"buttonInput", inputName(buttonInput)}, {"locked", locked},
                  {"retractAway", retractAway}, {"keyboardKeep", keyboardKeep},
                  {"place", watch ? "watch" : "inner"}};
    QJsonObject spots;for(const auto &[key,p]:placements)spots[key]=QJsonObject{{"face",p.face},{"along",p.along},{"across",p.across}};
    o["placements"]=spots;
    o["handleFace"]=handleFace;o["handleGuide"]=handleGuide;o["buttonSizingKnown"]=true;o["handleKnown"]=true;o["rotationKnown"]=true;
    QJsonObject rotations;for(const auto &[key,angle]:buttonRotations)rotations[key]=angle;o["buttonRotations"]=rotations;
    if (!otherSide.isEmpty()) o.insert("otherSide", otherSide);
    if (!homes.isEmpty()) o.insert("homes", homes);
    for (const Field &f : fields()) o.insert(f.key, std::round(double(this->*f.value) * 10000.0) / 10000.0);
    return o;
  }
  float mirror() const { return left ? 1.0f : -1.0f; }
  // Where the button sits in the controller's own space: x across its face, y towards the
  // top of its picture, z out of its face.
  vr::HmdMatrix34_t offset() const {
    // At rest: face up out of the controller (+y), its top towards the fingers (-z).
    V3 x{1, 0, 0}, y{0, 0, -1}, z{0, 1, 0};
    turnAxes(y, z, tilt);               // about its left-right line: the top tips up or down
    turnAxes(z, x, roll * mirror());    // about its length: the face tips sideways
    turnAxes(x, y, spin * mirror());    // about its face: the picture turns
    return fromAxes(x, y, z, {side * mirror(), lift, along});
  }
  // The arm buttons' route across the button's face, in the controller's space: straight down
  // the arm (the controller's back, +z, laid onto the face), whatever way the picture is
  // turned, then turned by `railTurn`.
  V3 railDirection() const {
    const vr::HmdMatrix34_t b = offset();
    const V3 face = column(b, 2);
    // The cuff's longitudinal axis follows its complete rigid pose. The fixed
    // 60-degree picture offset preserves the old default forearm alignment.
    V3 d=column(b,0)*(-std::sin(kPi/3)*mirror())-column(b,1)*std::cos(kPi/3);
    d = unit(d);
    const float r = railTurn * mirror() * kPi / 180.0f;
    d=unit(d * std::cos(r) + cross(face, d) * std::sin(r));
    // +Z is the controller's back, toward the elbow. Icon orientation never
    // chooses which end of the cuff extends away from the wrist.
    if(d.z < -1e-6f || (std::abs(d.z)<=1e-6f && d.y<0))d=d*-1.f;
    return d;
  }
  // The face of the rail named by `order` for this fit: 0 Top (thumb side), then toward the outside
  // of the arm: 2 Outer (back of the hand), 4 Bottom (little-finger side), 6 Inner (palm side).
  // The same naming as the page's cuffRails, so the settings and the headset agree.
  int railFace(int order) const {
    const vr::HmdMatrix34_t b=offset();
    const V3 face=column(b,2),down=railDirection(),circum=unit(cross(face,down));
    // Up and outward, laid flat across the arm.
    V3 up=V3{0,1,0}-down*down.y;
    if(length(up)<.2f)up=V3{0,0,-1}+down*down.z;
    up=unit(up);
    // Across the arm, on the side away from the body; when the arm points straight across (no such
    // side), always the same one, as the page picks it (cuffRails).
    const V3 away{left?-1.f:1.f,0,0},side=unit(cross(up,down)),outer=dot(side,away)<-1e-4f?side*-1.f:side;
    float angle[2];
    for(int f=0;f<2;++f){const float t=float(f)*kPi/4;const V3 r=circum*std::sin(t)+face*std::cos(t);
      angle[f]=std::atan2(dot(r,outer),dot(r,up));}
    const int turn=std::sin(angle[1]-angle[0])<0?-1:1,first=int(std::lround(angle[0]/(kPi/4)));
    return (((order-first)*turn)%8+8)%8;
  }
  // The handle's rail: as chosen, or Bottom Inner.
  int handleRail() const {return handleFace>=0?handleFace:railFace(5);}
};
