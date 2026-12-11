// FrameWork gaze helper: where the wearer is looking, for the Visor's "Look" items
// (native/overlay/visor.hpp). The native panel starts it while a Visor item is set to show when
// looked toward, and stops it otherwise.
//
// It is its own OpenVR client because reading gaze takes an action manifest, and an app with one
// gets no legacy controller input, which the panel relies on. Its manifest (native/gaze/) has one
// eye-tracking action and nothing else, so it takes no input from a game.
//
// argv[1]: the action manifest. No Qt, no network, no files written.
// Lines out on stdout:
//   ready                    connected, manifest set
//   gaze <yaw> <pitch>       degrees from straight ahead, relative to the headset (right, up
//                            positive), when it moves a quarter degree or more (at most ~30 a second)
//   none                     the eyes are not tracked now (headset off, eye tracking off...)
//   flags <a> <v> <t>        SteamVR's active, valid and tracked flags (0 or 1), when they change:
//                            for the log, to tell an unbound action from eyes not seen
//   lag <ms>                 how far ahead the head pose that placed the gaze was (see below), when
//                            first known and when it changes by 15 ms or more: for the log
//   error <text>             and exits
//
// Its binding (native/gaze/bindings_*.json) is /user/head/eyetracking: the Frame's driver makes
// its eye-tracking component on the headset as "/eyetracking". (/user/eyes_ext/input/gaze_ext,
// OpenXR's name for it, binds nothing in SteamVR Input.)
// Lines in on stdin: `rest` (the headset is in standby: read nothing, check in once a second) and
// `wake` (read again). Resting keeps the connection: a client leaving SteamVR wakes the headset
// from standby, so stopping this helper whenever the headset rests woke it again a moment later.
// It exits when stdin closes (the panel ended) or SteamVR quits.
//
// SteamVR places each gaze sample in the room with the head's pose as predicted about 100 ms
// ahead, not the head of now (measured on the Frame, 2026-11-22: the ray's origin is where the
// head is ~100 ms later, to 2 mm). Turned into the headset's axes with the head of now, the ray
// was off by however far the head turned in that time, 2 to 7 degrees whenever the head moved. So
// the ray is turned with the head as predicted that far ahead, and how far is found from the
// origin itself: the predicted pose whose position it is. While the head moves enough to tell,
// each sample is turned with its own (a sample read a poll late was placed with an older
// prediction: up to a few degrees apart in a quick turn); otherwise with the middle of the last
// few such readings.
//
// When the tracker finds no vergence it gives the fixation point at a fixed 25 m, and those
// samples read a couple of degrees to the side of the others for the same target (measured
// during a calibration). While it is also giving ordinary samples, these are left out (the last
// ordinary sample holds); when it gives only these for a while, they are used.
#include <openvr.h>

#include <poll.h>
#include <unistd.h>

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>

// IVRInput_011: SteamVR 2.15's input interface, as the Frame's runtime serves it. The Frame's
// SDK headers are older (IVRInput_010), so this declares 011 here: it is 010 with the two
// eye-tracking calls inserted after SetDominantHand. Only this leading part of it is declared,
// and nothing after it is called. (From ValveSoftware/openvr's headers, BSD-3-Clause.)
// Not in an anonymous namespace: there, nothing in this file implementing it, GCC concludes no
// such object exists and turns every call into a pure-virtual abort at -O2.
namespace framework_gaze {
struct EyeTrackingData {
  bool bActive;
  bool bValid;
  bool bTracked;
  vr::HmdVector3_t vGazeOrigin;  // ray origin
  vr::HmdVector3_t vGazeTarget;  // gaze target (fixation point)
};
class IVRInput011 {
 public:
  virtual vr::EVRInputError SetActionManifestPath(const char *path) = 0;
  virtual vr::EVRInputError GetActionSetHandle(const char *name, vr::VRActionSetHandle_t *handle) = 0;
  virtual vr::EVRInputError GetActionHandle(const char *name, vr::VRActionHandle_t *handle) = 0;
  virtual vr::EVRInputError GetInputSourceHandle(const char *path, vr::VRInputValueHandle_t *handle) = 0;
  virtual vr::EVRInputError UpdateActionState(vr::VRActiveActionSet_t *sets, uint32_t size, uint32_t count) = 0;
  virtual vr::EVRInputError GetDigitalActionData(vr::VRActionHandle_t, vr::InputDigitalActionData_t *, uint32_t,
                                                 vr::VRInputValueHandle_t) = 0;
  virtual vr::EVRInputError GetAnalogActionData(vr::VRActionHandle_t, vr::InputAnalogActionData_t *, uint32_t,
                                                vr::VRInputValueHandle_t) = 0;
  virtual vr::EVRInputError GetPoseActionDataRelativeToNow(vr::VRActionHandle_t, vr::ETrackingUniverseOrigin, float,
                                                           vr::InputPoseActionData_t *, uint32_t, vr::VRInputValueHandle_t) = 0;
  virtual vr::EVRInputError GetPoseActionDataForNextFrame(vr::VRActionHandle_t, vr::ETrackingUniverseOrigin,
                                                          vr::InputPoseActionData_t *, uint32_t, vr::VRInputValueHandle_t) = 0;
  virtual vr::EVRInputError GetSkeletalActionData(vr::VRActionHandle_t, vr::InputSkeletalActionData_t *, uint32_t) = 0;
  virtual vr::EVRInputError GetDominantHand(vr::ETrackedControllerRole *) = 0;
  virtual vr::EVRInputError SetDominantHand(vr::ETrackedControllerRole) = 0;
  virtual vr::EVRInputError GetEyeTrackingDataRelativeToNow(vr::VRActionHandle_t action, vr::ETrackingUniverseOrigin origin,
                                                            float secondsFromNow, EyeTrackingData *data, uint32_t size) = 0;
};

}  // namespace framework_gaze
using framework_gaze::EyeTrackingData;
using framework_gaze::IVRInput011;

namespace {

void say(const char *line) { std::fputs(line, stdout); std::fputc('\n', stdout); std::fflush(stdout); }

// How far ahead (seconds) the pose that placed the gaze was predicted: measured on the Frame, used
// until it is read from the origin.
constexpr float kDefaultLag = 0.1f, kMaxLag = 0.2f, kLagStep = 0.005f;
// A fixation point this far out (m) is the tracker's no-vergence sample; ordinary ones within this
// long (s) keep it out.
constexpr float kFarTarget = 20.0f, kFarHold = 0.5f;
// The head must move at least this fast (m/s) for its past positions to tell the age apart.
constexpr float kLagSpeed = 0.04f;

vr::TrackedDevicePose_t headAt(float secondsFromNow) {
  vr::TrackedDevicePose_t pose{};
  vr::VRSystem()->GetDeviceToAbsoluteTrackingPose(vr::TrackingUniverseStanding, secondsFromNow, &pose, 1);
  return pose;
}

// How far ahead the pose that placed the sample with this origin was predicted: the predicted head
// pose (0 to kMaxLag ahead) nearest it, or -1 when none is within a centimetre or the nearest is
// not clearly nearer than now.
float aheadFromOrigin(const vr::HmdVector3_t &origin) {
  float best = -1, bestDistance = 1e9f, nowDistance = 0;
  for (float age = 0; age <= kMaxLag + 1e-4f; age += kLagStep) {
    const vr::TrackedDevicePose_t pose = headAt(age);
    if (!pose.bPoseIsValid) return -1;
    const auto &m = pose.mDeviceToAbsoluteTracking.m;
    const float distance = std::sqrt(std::pow(origin.v[0] - m[0][3], 2.0f) + std::pow(origin.v[1] - m[1][3], 2.0f) +
                                     std::pow(origin.v[2] - m[2][3], 2.0f));
    if (age == 0) nowDistance = distance;
    if (distance < bestDistance) { bestDistance = distance; best = age; }
  }
  return bestDistance < 0.01f && bestDistance < nowDistance * 0.5f ? best : -1;
}

}  // namespace

int main(int argc, char **argv) {
  if (argc < 2) { say("error usage: framework_gaze <action manifest>"); return 2; }
  vr::EVRInitError initError = vr::VRInitError_None;
  vr::VR_Init(&initError, vr::VRApplication_Overlay);
  if (initError != vr::VRInitError_None) {
    std::printf("error SteamVR: %s\n", vr::VR_GetVRInitErrorAsEnglishDescription(initError));
    return 1;
  }
  vr::EVRInitError interfaceError = vr::VRInitError_None;
  auto *input = static_cast<IVRInput011 *>(vr::VR_GetGenericInterface("IVRInput_011", &interfaceError));
  vr::VRActionSetHandle_t set = vr::k_ulInvalidActionSetHandle;
  vr::VRActionHandle_t gaze = vr::k_ulInvalidActionHandle;
  if (!input || interfaceError != vr::VRInitError_None) {
    say("error this SteamVR has no eye-tracking input");
    vr::VR_Shutdown();
    return 1;
  }
  if (input->SetActionManifestPath(argv[1]) != vr::VRInputError_None ||
      input->GetActionSetHandle("/actions/visor", &set) != vr::VRInputError_None ||
      input->GetActionHandle("/actions/visor/in/gaze", &gaze) != vr::VRInputError_None) {
    say("error the gaze action manifest was not accepted");
    vr::VR_Shutdown();
    return 1;
  }
  say("ready");
  vr::VRActiveActionSet_t active{};
  active.ulActionSet = set;
  bool tracked = false, said = false, resting = false;
  int lastFlags = -1;
  float lastYaw = 0, lastPitch = 0;
  float lag = kDefaultLag, saidLag = -1;
  std::vector<float> ages;  // the last few read from the origin
  int tick = 0;
  int nearTicks = 1 << 20;  // ticks since an ordinary (not 25 m) sample
  std::string pending;
  for (;;) {
    // ~30 a second (once a second resting); stdin closing (the panel ended) ends it.
    pollfd in{STDIN_FILENO, POLLIN, 0};
    if (::poll(&in, 1, resting ? 1000 : 33) > 0) {
      char buffer[256];
      const ssize_t got = (in.revents & POLLIN) ? ::read(STDIN_FILENO, buffer, sizeof buffer) : 0;
      if (got <= 0) break;
      pending.append(buffer, size_t(got));
      for (size_t end; (end = pending.find('\n')) != std::string::npos; pending.erase(0, end + 1)) {
        const std::string line = pending.substr(0, end);
        if (line == "rest" || line == "wake") resting = line == "rest";
      }
      if (pending.size() > 1024) pending.clear();
    }
    vr::VREvent_t event;
    bool quit = false;
    while (vr::VRSystem()->PollNextEvent(&event, sizeof event)) quit = quit || event.eventType == vr::VREvent_Quit;
    if (quit) break;
    if (resting) {
      if (tracked || !said) say("none");
      tracked = false; said = true;
      continue;
    }
    EyeTrackingData data{};
    const bool read = input->UpdateActionState(&active, sizeof active, 1) == vr::VRInputError_None &&
        input->GetEyeTrackingDataRelativeToNow(gaze, vr::TrackingUniverseStanding, 0, &data, sizeof data) == vr::VRInputError_None;
    // How far ahead its pose was, from its origin, for each sample while the head moves.
    const vr::TrackedDevicePose_t current = headAt(0);
    const auto &v = current.vVelocity.v;
    float own = -1;  // this sample's own, when it can be told
    if (read && data.bValid && data.bTracked && current.bPoseIsValid &&
        std::sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]) >= kLagSpeed) {
      const float age = own = aheadFromOrigin(data.vGazeOrigin);
      if (age >= 0 && ++tick % 3 == 0) {
        ages.push_back(age);
        if (ages.size() > 15) ages.erase(ages.begin());
        if (ages.size() >= 5) {
          std::vector<float> sorted = ages;
          std::nth_element(sorted.begin(), sorted.begin() + long(sorted.size() / 2), sorted.end());
          lag = sorted[sorted.size() / 2];
          if (saidLag < 0 || std::fabs(lag - saidLag) >= 0.015f) {
            std::printf("lag %d\n", int(std::lround(lag * 1000)));
            std::fflush(stdout);
            saidLag = lag;
          }
        }
      }
    }
    // The head as SteamVR predicted it when it placed the gaze.
    const float ahead = own >= 0 ? own : lag;
    const vr::TrackedDevicePose_t head = ahead > 0.001f ? headAt(ahead) : current;
    // The gaze ray in the room, turned into the headset's own axes (x right, y up, -z ahead).
    const float d[3] = {data.vGazeTarget.v[0] - data.vGazeOrigin.v[0], data.vGazeTarget.v[1] - data.vGazeOrigin.v[1],
                        data.vGazeTarget.v[2] - data.vGazeOrigin.v[2]};
    const float length = std::sqrt(d[0] * d[0] + d[1] * d[1] + d[2] * d[2]);
    // The tracker's no-vergence samples, while it is also giving ordinary ones: the last holds.
    if (read && data.bValid && data.bTracked) {
      if (length < kFarTarget) nearTicks = 0;
      else if (++nearTicks * 0.033f < kFarHold && tracked) continue;
    }
    const int flags = read ? (data.bActive ? 4 : 0) | (data.bValid ? 2 : 0) | (data.bTracked ? 1 : 0) : 8;
    if (flags != lastFlags) {
      if (read) std::printf("flags %d %d %d\n", int(data.bActive), int(data.bValid), int(data.bTracked));
      else std::printf("flags read failed\n");
      std::fflush(stdout);
      lastFlags = flags;
    }
    // Valid and tracked is a gaze; "active" is not required (it reports the action set's focus,
    // which an overlay may not have while a game does).
    const bool now = read && data.bValid && data.bTracked && head.bPoseIsValid && length > 1e-4f;
    if (!now) {
      if (tracked || !said) say("none");
      tracked = false; said = true;
      continue;
    }
    const auto &m = head.mDeviceToAbsoluteTracking.m;
    float local[3];
    for (int c = 0; c < 3; ++c) local[c] = (m[0][c] * d[0] + m[1][c] * d[1] + m[2][c] * d[2]) / length;
    const float yaw = std::atan2(local[0], -local[2]) * 57.29578f;
    const float pitch = std::atan2(local[1], std::sqrt(local[0] * local[0] + local[2] * local[2])) * 57.29578f;
    if (!tracked || std::fabs(yaw - lastYaw) >= 0.25f || std::fabs(pitch - lastPitch) >= 0.25f) {
      std::printf("gaze %.2f %.2f\n", yaw, pitch);
      std::fflush(stdout);
      lastYaw = yaw; lastPitch = pitch;
    }
    tracked = true; said = true;
  }
  vr::VR_Shutdown();
  return 0;
}
