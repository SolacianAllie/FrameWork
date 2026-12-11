// Playspace: which room SteamVR is in, for the Playspaces module, and SteamVR's own recenter.
// Part of frame_overlay.cpp, included after its anonymous namespace: one translation unit, so it
// uses what the file defines above it. Not a standalone header.
#pragma once
// Read only, apart from Recenter. The Frame's tracking driver keeps each room's home and boundary
// itself (chaperone_info.vrchap, one "universe" per mapped room) and does not take a playspace
// committed through IVRChaperoneSetup as written (seen 2026-12-09: the home moved and turned, and
// the room got a new id), so nothing here writes one. Recenter is IVRChaperone::ResetZeroPose,
// the call SteamVR's own Recenter makes.
namespace playspace {

// What SteamVR has now: the room it recognises (universe), whether the headset is awake and
// tracking, and the size of that room's boundary.
inline QJsonObject read() {
  QJsonObject out;
  auto *system = vr::VRSystem();
  auto *chaperone = vr::VRChaperone();
  if (!system || !chaperone) { out.insert("error", "SteamVR is not available"); return out; }
  vr::ETrackedPropertyError error = vr::TrackedProp_Success;
  const uint64_t universe = system->GetUint64TrackedDeviceProperty(vr::k_unTrackedDeviceIndex_Hmd,
                                                                    vr::Prop_CurrentUniverseId_Uint64, &error);
  // A uint64 does not fit a JSON number: the room's id travels as text.
  out.insert("universe", error == vr::TrackedProp_Success && universe ? QString::number(qulonglong(universe)) : QString());
  out.insert("activity", int(system->GetTrackedDeviceActivityLevel(vr::k_unTrackedDeviceIndex_Hmd)));
  out.insert("calibration", int(chaperone->GetCalibrationState()));
  float width = 0, depth = 0;
  if (chaperone->GetPlayAreaSize(&width, &depth)) out.insert("play_area", QJsonArray{double(width), double(depth)});
  uint32_t walls = 0;
  if (auto *setup = vr::VRChaperoneSetup()) setup->GetLiveCollisionBoundsInfo(nullptr, &walls);
  out.insert("walls", int(std::min<uint32_t>(walls, 100000)));
  vr::TrackedDevicePose_t head{};
  system->GetDeviceToAbsoluteTrackingPose(vr::TrackingUniverseRawAndUncalibrated, 0, &head, 1);
  out.insert("tracking", head.bPoseIsValid && head.eTrackingResult == vr::TrackingResult_Running_OK);
  return out;
}

// SteamVR's Recenter: home (and the seated pose) where the wearer is, facing where they face.
// `standing` false leaves the room's home alone and moves only the seated pose (what seated games use):
// the Frame's driver saves a standing reset into the room itself ("save standing"), so a Seated playspace
// chosen inside a saved room must not carry the room's home off to the chair.
inline QJsonObject recenter(bool standing) {
  static qint64 last = 0;
  auto *system = vr::VRSystem();
  auto *chaperone = vr::VRChaperone();
  if (!system || !chaperone) return QJsonObject{{"error", "SteamVR is not available"}};
  const auto activity = system->GetTrackedDeviceActivityLevel(vr::k_unTrackedDeviceIndex_Hmd);
  if (activity != vr::k_EDeviceActivityLevel_UserInteraction && activity != vr::k_EDeviceActivityLevel_UserInteraction_Timeout)
    return QJsonObject{{"error", "Put the headset on first"}};
  vr::TrackedDevicePose_t head{};
  system->GetDeviceToAbsoluteTrackingPose(vr::TrackingUniverseStanding, 0, &head, 1);
  if (!head.bPoseIsValid || head.eTrackingResult != vr::TrackingResult_Running_OK)
    return QJsonObject{{"error", "The headset is not tracking"}};
  const qint64 now = QDateTime::currentMSecsSinceEpoch();
  if (now - last >= 1000) {  // never twice by accident
    if (standing) chaperone->ResetZeroPose(vr::TrackingUniverseStanding);
    chaperone->ResetZeroPose(vr::TrackingUniverseSeated);
    last = now;
  }
  return read();
}

// One request from the service: {"type":"playspace","id":N,"op":"read"|"recenter"[,"standing":false]}.
inline void handle(const QJsonObject &message) {
  const QString op = message.value("op").toString();
  QJsonObject value = op == "read" ? read() : op == "recenter" ? recenter(message.value("standing").toBool(true)) : QJsonObject{{"error", "Unknown playspace request"}};
  QJsonObject reply{{"type", "playspace"}, {"id", message.value("id")}};
  if (value.contains("error")) { reply.insert("ok", false); reply.insert("error", value.value("error")); }
  else { reply.insert("ok", true); reply.insert("value", value); }
  sendLine(reply);
}

}  // namespace playspace
