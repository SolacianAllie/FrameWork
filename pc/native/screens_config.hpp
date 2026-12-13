#pragma once
#include <algorithm>
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QRegularExpression>
#include <QSaveFile>
#include "screens_space.hpp"
#include "../../native/monitor_controls.hpp"
#include <cmath>
#include <map>
#include <optional>
#include <set>
#include <stdexcept>
#include <vector>

constexpr size_t kMaxActiveScreens = 8, kMaxSavedScreens = 32;
// pc/hostos.py config_home(): XDG_CONFIG_HOME when set, else ~/.config, or %LOCALAPPDATA% on Windows.
inline QString stateDir() {
#ifdef _WIN32
  const QString fallback = qEnvironmentVariable("LOCALAPPDATA", QDir::homePath() + "/AppData/Local");
#else
  const QString fallback = QDir::homePath() + "/.config";
#endif
  const QString base = qEnvironmentVariable("XDG_CONFIG_HOME");
  return QDir::fromNativeSeparators(base.isEmpty() ? fallback : base) + "/framework-pc";
}
// The names of monitor_controls::LockPlace, in order (saved as "lock_place").
inline const QStringList kLockPlaces{"row","top-left","top-right","bottom-left","bottom-right"};
struct ScreenConfig {
  QString id = "monitor-0", sourceId;
  bool visible = true, locked = false;
  std::optional<bool> pinned;
  int fps = 0; // zero inherits the default; independent caps otherwise
  float width = 2, x = 0, y = 1.4f, z = -1.5f, yaw = 0, opacity = 1, curvature = 0, pitch=0, roll=0;
  // Carried with the wearer rather than standing in the room: "visor" (with the headset), "left"
  // or "right" (with that hand's controller, which wears the Bracer), and where on it: `mountAt`,
  // the Layout's x..roll in the headset's or controller's own space (m, degrees). None yet: it is
  // put in front of the headset, or above the wrist, when first carried. x..roll above stay the
  // room place it had, for when it is put back.
  QString mount;
  std::optional<screens::Layout> mountAt;
  // Remembered for going back: the room place (and size and bend) it had before it was docked,
  // and where (and how wide) it last was on each carrier ("visor", "left", "right").
  std::optional<screens::Layout> freeAt;
  std::map<QString,screens::Layout> mountPlaces;
  // Shown only to a viewer within this many degrees of straight in front of it (90: anywhere in
  // front); never from behind.
  float viewAngle=90;
  // Where its lock goes (monitor_controls::LockPlace): "row", or a corner.
  int lockPlace=monitor_controls::LockInRow;
};
// Docked somewhere else, or back in the room: where it was is remembered, and it goes back to
// where it last was there (else, docked, it is placed afresh; undocked, it stays where it is).
inline void remount(ScreenConfig &s,const QString &mount){
  if(mount==s.mount)return;
  if(s.mount.isEmpty())s.freeAt=screens::Layout{s.x,s.y,s.z,s.yaw,s.width,s.curvature,s.pitch,s.roll};
  else if(s.mountAt){auto place=*s.mountAt;place.width=s.width;place.curvature=0;s.mountPlaces[s.mount]=place;}
  s.mount=mount;s.mountAt.reset();
  if(mount.isEmpty()){
    if(s.freeAt){const auto &f=*s.freeAt;s.x=f.x;s.y=f.y;s.z=f.z;s.yaw=f.yaw;s.width=f.width;s.curvature=f.curvature;s.pitch=f.pitch;s.roll=f.roll;}
  }else if(const auto it=s.mountPlaces.find(mount);it!=s.mountPlaces.end()){s.mountAt=it->second;s.width=it->second.width;}
}
inline bool validMount(const QString &mount){return mount.isEmpty() || mount=="visor" || mount=="left" || mount=="right";}
struct Config {
  bool enabled = false, visible = true, pinned = true, arrange = false;
  float width = 2, x = 0, y = 1.4f, z = -1.5f, yaw = 0, opacity = 1, curvature = 0, pitch=0, roll=0;
  int fps = 30, selectionRevision = 0, virtualCount = 0;
  QString primaryScreen;int secondaryFps=30;double pixelBudget=1600;
  std::vector<ScreenConfig> screens;
};
inline bool configBool(const QJsonObject &o, const char *key, bool fallback) {
  if (!o.contains(key)) return fallback;
  if (!o.value(key).isBool()) throw std::runtime_error("invalid Screens boolean");
  return o.value(key).toBool();
}
inline double configNumber(const QJsonObject &o, const char *key, double fallback, double low, double high) {
  if (!o.contains(key)) return fallback;
  const auto value = o.value(key).toDouble(NAN);
  if (!std::isfinite(value) || value < low || value > high) throw std::runtime_error("Screens value out of range");
  return value;
}
template<class T> inline void readGeometry(const QJsonObject &o, T &c) {
  c.width = configNumber(o, "width", c.width, monitor_controls::minWidth, 8); c.x = configNumber(o, "x", c.x, -10, 10);
  c.y = configNumber(o, "y", c.y, 0, 5); c.z = configNumber(o, "z", c.z, -10, 10);
  c.yaw = configNumber(o, "yaw", c.yaw, -180, 180); c.opacity = configNumber(o, "opacity", c.opacity, 0.1, 1);
  c.curvature = configNumber(o,"curvature",c.curvature,0,0.35);
  c.pitch=configNumber(o,"pitch",c.pitch,-90,90);c.roll=configNumber(o,"roll",c.roll,-180,180);
}
template<class T> inline void putGeometry(QJsonObject &o, const T &c) {
  o["width"] = c.width; o["x"] = c.x; o["y"] = c.y; o["z"] = c.z; o["yaw"] = c.yaw; o["opacity"] = c.opacity;
  if(c.curvature>0)o["curvature"]=c.curvature;
  if(c.pitch!=0)o["pitch"]=c.pitch;
  if(c.roll!=0)o["roll"]=c.roll;
}
inline Config parseConfig(const QJsonObject &o) {
  Config c;
  const QStringList keys{"schema_version", "enabled", "visible", "pinned", "arrange", "width", "x", "y", "z", "yaw", "pitch", "roll", "opacity", "curvature", "fps", "screens", "selection_revision", "virtual_count", "primary_screen", "secondary_fps", "pixel_budget_mpps"};
  for (auto it=o.begin(); it!=o.end(); ++it) if (!keys.contains(it.key())) throw std::runtime_error("unknown screens.json setting");
  if (o.value("schema_version").toDouble(-1) != 1) throw std::runtime_error("unsupported Screens schema");
  c.enabled = configBool(o,"enabled",false); c.visible = configBool(o,"visible",true);
  c.pinned = configBool(o,"pinned",true); c.arrange = configBool(o,"arrange",false); readGeometry(o,c);
  const double fps = configNumber(o,"fps",30,1,144), revision = configNumber(o,"selection_revision",0,0,1000000);
  if (std::floor(fps)!=fps || std::floor(revision)!=revision) throw std::runtime_error("invalid Screens integer");
  c.fps = int(fps); c.selectionRevision = int(revision);
  c.primaryScreen=o.value("primary_screen").toString();
  if(o.contains("primary_screen") && (!o.value("primary_screen").isString() || (!c.primaryScreen.isEmpty() && !QRegularExpression("^monitor-([0-9]|[12][0-9]|3[01])$").match(c.primaryScreen).hasMatch())))throw std::runtime_error("invalid primary monitor");
  const double secondary=configNumber(o,"secondary_fps",30,1,144);if(std::floor(secondary)!=secondary)throw std::runtime_error("invalid secondary FPS");c.secondaryFps=int(secondary);
  c.pixelBudget=configNumber(o,"pixel_budget_mpps",1600,100,4000);
  const double virtualCount=configNumber(o,"virtual_count",0,0,8);
  if(std::floor(virtualCount)!=virtualCount)throw std::runtime_error("invalid virtual monitor count");
  c.virtualCount=int(virtualCount);
  if (o.contains("screens") && !o.value("screens").isArray()) throw std::runtime_error("Screens must be a list");
  std::set<QString> ids, sources;
  const auto array = o.value("screens").toArray();
  if (array.size() > int(kMaxSavedScreens)) throw std::runtime_error("too many saved screens");
  for (const auto &item : array) {
    if (!item.isObject()) throw std::runtime_error("invalid screen settings");
    const auto v = item.toObject();
    const QStringList allowed{"id","source_id","visible","locked","pinned","width","x","y","z","yaw","pitch","roll","opacity","curvature","fps","mount","mount_at","free_at","mount_places","view_angle","lock_place"};
    for (auto it=v.begin(); it!=v.end(); ++it) if (!allowed.contains(it.key())) throw std::runtime_error("unknown per-monitor setting");
    ScreenConfig s; s.id = v.value("id").toString(); s.sourceId = v.value("source_id").toString();
    if (!QRegularExpression("^monitor-([0-9]|[12][0-9]|3[01])$").match(s.id).hasMatch() || !ids.insert(s.id).second)
      throw std::runtime_error("invalid or duplicate monitor identity");
    if (s.sourceId.size()>256 || s.sourceId.contains(QChar(0)) || (!s.sourceId.isEmpty() && !sources.insert(s.sourceId).second))
      throw std::runtime_error("invalid or duplicate portal source identity");
    if (v.contains("source_id") && !v.value("source_id").isString()) throw std::runtime_error("invalid source identity");
    s.visible = configBool(v,"visible",true); s.locked = configBool(v,"locked",false);
    if (v.contains("pinned")) s.pinned = configBool(v,"pinned",false);
    const double fpsOverride=configNumber(v,"fps",0,0,144);
    if(std::floor(fpsOverride)!=fpsOverride)throw std::runtime_error("invalid per-monitor FPS");
    s.fps=int(fpsOverride);
    readGeometry(v,s);
    if(v.contains("mount")){
      if(!v.value("mount").isString() || !validMount(v.value("mount").toString()))throw std::runtime_error("invalid monitor mount");
      s.mount=v.value("mount").toString();
    }
    if(v.contains("mount_at")){
      const auto at=v.value("mount_at").toObject();
      if(!v.value("mount_at").isObject() || at.size()!=6)throw std::runtime_error("invalid monitor mount place");
      screens::Layout l;
      l.x=configNumber(at,"x",NAN,-3,3);l.y=configNumber(at,"y",NAN,-3,3);l.z=configNumber(at,"z",NAN,-3,3);
      l.yaw=configNumber(at,"yaw",NAN,-180,180);l.pitch=configNumber(at,"pitch",NAN,-90,90);l.roll=configNumber(at,"roll",NAN,-180,180);
      for(const float n:{l.x,l.y,l.z,l.yaw,l.pitch,l.roll})if(!std::isfinite(n))throw std::runtime_error("invalid monitor mount place");
      s.mountAt=l;
    }
    if(v.contains("free_at")){
      if(!v.value("free_at").isObject())throw std::runtime_error("invalid monitor room place");
      const auto at=v.value("free_at").toObject();
      const QStringList keys{"x","y","z","yaw","pitch","roll","width","curvature"};
      for(auto it=at.begin();it!=at.end();++it)if(!keys.contains(it.key()))throw std::runtime_error("invalid monitor room place");
      for(const char *key:{"x","y","z","yaw","width"})if(!at.contains(key))throw std::runtime_error("invalid monitor room place");
      screens::Layout l;
      l.width=configNumber(at,"width",l.width,monitor_controls::minWidth,8);l.x=configNumber(at,"x",l.x,-10,10);l.y=configNumber(at,"y",l.y,0,5);
      l.z=configNumber(at,"z",l.z,-10,10);l.yaw=configNumber(at,"yaw",l.yaw,-180,180);l.curvature=configNumber(at,"curvature",0,0,0.35);
      l.pitch=configNumber(at,"pitch",0,-90,90);l.roll=configNumber(at,"roll",0,-180,180);s.freeAt=l;
    }
    if(v.contains("mount_places")){
      if(!v.value("mount_places").isObject())throw std::runtime_error("invalid monitor dock places");
      const auto places=v.value("mount_places").toObject();
      for(auto it=places.begin();it!=places.end();++it){
        if(it.key().isEmpty() || !validMount(it.key()) || !it.value().isObject())throw std::runtime_error("invalid monitor dock places");
        const auto at=it.value().toObject();
        if(at.size()!=7)throw std::runtime_error("invalid monitor dock places");
        screens::Layout l;
        l.x=configNumber(at,"x",NAN,-3,3);l.y=configNumber(at,"y",NAN,-3,3);l.z=configNumber(at,"z",NAN,-3,3);
        l.yaw=configNumber(at,"yaw",NAN,-180,180);l.pitch=configNumber(at,"pitch",NAN,-90,90);l.roll=configNumber(at,"roll",NAN,-180,180);
        l.width=configNumber(at,"width",NAN,monitor_controls::minWidth,8);l.curvature=0;
        for(const float n:{l.x,l.y,l.z,l.yaw,l.pitch,l.roll,l.width})if(!std::isfinite(n))throw std::runtime_error("invalid monitor dock places");
        s.mountPlaces[it.key()]=l;
      }
    }
    s.viewAngle=float(configNumber(v,"view_angle",90,10,90));
    if(v.contains("lock_place")){
      const int place=int(kLockPlaces.indexOf(v.value("lock_place").toString()));
      if(place<0)throw std::runtime_error("invalid monitor lock place");
      s.lockPlace=place;
    }
    c.screens.push_back(s);
  }
  return c;
}
inline int effectiveFps(const Config &config,const ScreenConfig &screen,int refresh) {
  return std::clamp(screen.fps>0?screen.fps:config.fps,1,std::clamp(refresh,1,144));
}
inline Config readConfig() {
  QFile file(stateDir()+"/screens.json");
  if (QFileInfo(file).isSymLink()) throw std::runtime_error("screens.json must not be a symlink");
  if (!file.exists()) return {};
  if (!file.open(QIODevice::ReadOnly) || file.size()>65536) throw std::runtime_error("cannot read screens.json");
  QJsonParseError error;
  const auto doc=QJsonDocument::fromJson(file.readAll(),&error);
  if (error.error!=QJsonParseError::NoError || !doc.isObject()) throw std::runtime_error("invalid screens.json");
  return parseConfig(doc.object());
}
inline void writeConfig(const Config &c) {
  QJsonObject o{{"schema_version",1},{"enabled",c.enabled},{"visible",c.visible},{"pinned",c.pinned},{"fps",c.fps}};
  putGeometry(o,c);
  if(!c.primaryScreen.isEmpty())o["primary_screen"]=c.primaryScreen;
  if(c.secondaryFps!=30)o["secondary_fps"]=c.secondaryFps;
  if(c.pixelBudget!=1600)o["pixel_budget_mpps"]=c.pixelBudget;
  if (c.arrange) o["arrange"]=true;
  if (c.selectionRevision) o["selection_revision"]=c.selectionRevision;
  if(c.virtualCount)o["virtual_count"]=c.virtualCount;
  if (!c.screens.empty()) {
    QJsonArray array;
    for (const auto &s:c.screens) {
      QJsonObject v{{"id",s.id},{"source_id",s.sourceId},{"visible",s.visible},{"locked",s.locked}};
      putGeometry(v,s); if(s.fps)v["fps"]=s.fps; if (s.pinned) v["pinned"]=*s.pinned;
      if(!s.mount.isEmpty())v["mount"]=s.mount;
      if(s.mountAt)v["mount_at"]=QJsonObject{{"x",s.mountAt->x},{"y",s.mountAt->y},{"z",s.mountAt->z},
          {"yaw",s.mountAt->yaw},{"pitch",s.mountAt->pitch},{"roll",s.mountAt->roll}};
      if(s.freeAt){const auto &f=*s.freeAt;QJsonObject at{{"x",f.x},{"y",f.y},{"z",f.z},{"yaw",f.yaw},{"width",f.width}};
        if(f.curvature>0)at["curvature"]=f.curvature;
        if(f.pitch!=0)at["pitch"]=f.pitch;
        if(f.roll!=0)at["roll"]=f.roll;
        v["free_at"]=at;}
      if(!s.mountPlaces.empty()){QJsonObject places;
        for(const auto &[name,l]:s.mountPlaces)places[name]=QJsonObject{{"x",l.x},{"y",l.y},{"z",l.z},{"yaw",l.yaw},{"pitch",l.pitch},{"roll",l.roll},{"width",l.width}};
        v["mount_places"]=places;}
      if(s.viewAngle!=90)v["view_angle"]=s.viewAngle;
      if(s.lockPlace!=monitor_controls::LockInRow)v["lock_place"]=kLockPlaces.value(s.lockPlace);
      array.append(v);
    }
    o["screens"]=array;
  }
  parseConfig(o); // Validate before replacing the user's settings.
  QSaveFile file(stateDir()+"/screens.json"); const auto bytes=QJsonDocument(o).toJson(QJsonDocument::Indented);
  if (!file.open(QIODevice::WriteOnly) || !file.setPermissions(QFileDevice::ReadOwner|QFileDevice::WriteOwner) ||
      file.write(bytes)!=bytes.size() || !file.commit()) throw std::runtime_error("could not save monitor settings");
}
inline ScreenConfig &bindScreen(Config &c, const QString &sourceId) {
  for (auto &s:c.screens) if (s.sourceId==sourceId && !sourceId.isEmpty()) return s;
  for (auto &s:c.screens) if (s.sourceId.isEmpty()) { s.sourceId=sourceId; return s; }
  if (c.screens.size()>=kMaxSavedScreens) throw std::runtime_error("saved monitor limit reached");
  int slot=0;
  while (std::any_of(c.screens.begin(),c.screens.end(),[&](const auto &s){return s.id=="monitor-"+QString::number(slot);})) ++slot;
  ScreenConfig s; s.id="monitor-"+QString::number(slot); s.sourceId=sourceId;
  s.width=c.width; s.x=c.x; s.y=c.y; s.z=c.z; s.yaw=c.yaw; s.opacity=c.opacity;s.curvature=c.curvature;
  s.pitch=c.pitch;s.roll=c.roll;
  if (slot) {
    const int side=slot%2 ? 1 : -1, rank=(slot+1)/2;
    const float radians=c.yaw*float(M_PI/180.0), offset=side*std::min(rank*2.1f,8.0f);
    s.x=std::clamp(c.x+offset*std::cos(radians),-10.0f,10.0f);
    s.z=std::clamp(c.z-offset*std::sin(radians)+0.25f*rank,-10.0f,10.0f);
    s.yaw=std::remainder(c.yaw-side*std::min(30.0f*rank,75.0f),360.0f);
  }
  c.screens.push_back(s); return c.screens.back();
}
// screens_space.json: the playspace the monitors are placed in now and where the wearer stood when
// they last arranged them (see screens_space.hpp), then the playspaces left before, each with where
// the monitors were in it. Written only by the helper; a missing or unreadable file means "not known
// yet", which keeps the saved placement. Schema 1 (the current playspace alone) still reads.
struct SavedSpace {screens::Space space;std::optional<screens::Viewer> viewer;std::vector<screens::KnownSpace> others;};
namespace space_file {
inline float number(const QJsonValue &v,double limit,bool &good) {
  const double n=v.toDouble(NAN);good=good && std::isfinite(n) && std::abs(n)<=limit;return float(n);
}
inline std::optional<screens::KnownSpace> read(const QJsonObject &o) {
  const auto origin=o.value("origin").toArray(),viewer=o.value("viewer").toArray();
  bool ok=false;const auto universe=o.value("universe").toString().toULongLong(&ok);
  if(!ok || origin.size()!=3)return std::nullopt;
  bool good=true;
  screens::KnownSpace out{{universe,number(origin[0],1000,good),number(origin[1],1000,good),number(origin[2],360,good)},std::nullopt,{}};
  if(viewer.size()==4){
    bool seen=true;screens::Viewer v{number(viewer[0],10,seen),number(viewer[1],5,seen),number(viewer[2],10,seen),number(viewer[3],360,seen)};
    if(seen)out.viewer=v;
  }
  const auto placements=o.value("placements").toObject();
  for(auto it=placements.begin();it!=placements.end() && out.placements.size()<64;++it){
    const auto l=it.value().toArray();bool fine=l.size()==8;
    if(!fine)continue;
    const screens::Layout layout{number(l[0],10,fine),number(l[1],5,fine),number(l[2],10,fine),number(l[3],360,fine),
                                 number(l[4],20,fine),number(l[5],1,fine),number(l[6],90,fine),number(l[7],180,fine)};
    if(fine && it.key().size()<=64)out.placements.push_back({it.key().toStdString(),layout});
  }
  return good?std::optional<screens::KnownSpace>(out):std::nullopt;
}
inline QJsonObject write(const screens::KnownSpace &k) {
  QJsonObject o{{"universe",QString::number(k.space.universe)},{"origin",QJsonArray{k.space.x,k.space.z,k.space.yaw}}};
  if(k.viewer)o["viewer"]=QJsonArray{k.viewer->x,k.viewer->y,k.viewer->z,k.viewer->yaw};
  QJsonObject placements;
  for(const auto &p:k.placements){
    const auto &l=p.layout;placements[QString::fromStdString(p.id)]=QJsonArray{l.x,l.y,l.z,l.yaw,l.width,l.curvature,l.pitch,l.roll};
  }
  if(!placements.isEmpty())o["placements"]=placements;
  return o;
}
} // namespace space_file
inline std::optional<SavedSpace> readSpace() {
  QFile file(stateDir()+"/screens_space.json");
  if(QFileInfo(file).isSymLink() || !file.open(QIODevice::ReadOnly) || file.size()>256*1024)return std::nullopt;
  const auto o=QJsonDocument::fromJson(file.readAll()).object();
  const int schema=o.value("schema_version").toInt();
  if(schema==1){
    const auto current=space_file::read(o);
    return current?std::optional<SavedSpace>(SavedSpace{current->space,current->viewer,{}}):std::nullopt;
  }
  const auto spaces=o.value("spaces").toArray();
  if(schema!=2 || spaces.isEmpty())return std::nullopt;
  const auto current=space_file::read(spaces[0].toObject());
  if(!current)return std::nullopt;
  SavedSpace out{current->space,current->viewer,{}};
  for(int i=1;i<spaces.size() && out.others.size()<screens::kKnownSpaces;++i)
    if(const auto other=space_file::read(spaces[i].toObject()))out.others.push_back(*other);
  return out;
}
inline void writeSpace(const SavedSpace &saved) {
  QJsonArray spaces{space_file::write({saved.space,saved.viewer,{}})};
  for(const auto &other:saved.others)spaces.append(space_file::write(other));
  const QJsonObject o{{"schema_version",2},{"spaces",spaces}};
  QSaveFile file(stateDir()+"/screens_space.json");const auto bytes=QJsonDocument(o).toJson(QJsonDocument::Indented);
  if(!file.open(QIODevice::WriteOnly) || !file.setPermissions(QFileDevice::ReadOwner|QFileDevice::WriteOwner) ||
      file.write(bytes)!=bytes.size() || !file.commit())throw std::runtime_error("could not save the monitor playspace");
}
