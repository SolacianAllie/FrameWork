"""SteamVR's playspace tools through its own system UI: Valve's Travel Mode, room setup, and how the
room's boundary looks. Each call opens SteamVR's systemui page over CDP (steam_room_view.systemui).

Travel Mode is the Frame tracking driver's vehicle mode (`/driver_cv/enableTravelMode`): it tracks
the cabin (points within 2.5 m), ignores the accelerometer and folds the vehicle's turning into gyro
bias, so a car, train or plane moving does not move the view. SteamVR switches it from
"VR Settings > Valve Internal > Travel Mode"; its TravelModeStore does the same as here.

Room setup runs SteamVR's own steps (ConstructStore.setRoomSetupStep): floor height for the playspace
there is, or the whole playspace (floor, then boundary). The user finishes them in SteamVR's UI."""
import json

from .steam_room_view import _evaluate, systemui

TRAVEL_STATE = '''(() => {
 const props=window.VRHTML?.VRPathProperties;
 if(typeof props?.GetBoolPathProperty!=='function')return null;
 return props.GetBoolPathProperty('/driver_cv/enableTravelMode')===true;
})()'''
# SteamVR's room-setup steps (systemui ConstructStore): 2 adjusts the floor of the playspace there
# is, 7 sets up a whole new one.
SETUP_STEPS = {'floor': 2, 'full': 7}


async def _run(expression):
    ws = await systemui()
    if ws is None:
        return None
    try:
        return await _evaluate(ws, expression)
    finally:
        await ws.close()


async def travel_mode():
    """Whether Travel Mode is on, or None while SteamVR's system UI is not there."""
    value = await _run(TRAVEL_STATE)
    return value if isinstance(value, bool) else None


async def set_travel_mode(enabled):
    if type(enabled) is not bool:
        raise ValueError('Invalid Travel Mode state')
    expression = '''(() => {
 const store=window.TravelModeStore, props=window.VRHTML?.VRPathProperties, on=%s;
 if(typeof store?.SetTravelModeByUser==='function')store.SetTravelModeByUser(on);
 else if(typeof props?.SetBoolPathProperty==='function')props.SetBoolPathProperty('/driver_cv/enableTravelMode',on);
 else return null;
 return props?.GetBoolPathProperty?.('/driver_cv/enableTravelMode')===true;
})()''' % ('true' if enabled else 'false')
    value = await _run(expression)
    if not isinstance(value, bool):
        raise ValueError("SteamVR's Travel Mode is not available")
    return value


async def room_setup(step):
    """Starts one of SteamVR's room-setup steps in the headset; False if SteamVR has no room setup."""
    number = SETUP_STEPS.get(step)
    if number is None:
        raise ValueError('Invalid room setup step')
    expression = '''(() => {
 const store=window.ConstructStore;
 if(typeof store?.setRoomSetupStep!=='function'||store.supportsInHmdRoomSetup===false)return false;
 if(store.inRoomSetup)return true;
 store.setRoomSetupStep(%d);
 return true;
})()''' % number
    return await _run(expression) is True


# How the room's boundary looks (SteamVR → Settings → Chaperone): its opacity (0-255), the outline on
# the floor, which the opacity does not reach, and its opacity drawn over Room View (the camera); and
# whether SteamVR's Chaperone System is off (Settings → Developer; unset reads as on). Off, there is no
# boundary and no Room View forced on outside it. Seated playspaces make the boundary invisible but
# leave the Chaperone System as it is (playspaces.HIDDEN; Playspaces.sync_bounds keeps the wearer's own).
LOOK = {'alpha': ('collisionBounds', 'CollisionBoundsColorGammaA'),
        'perimeter': ('collisionBounds', 'CollisionBoundsGroundPerimeterOn'),
        'room_view': ('camera', 'cameraBoundsColorGammaA'),
        'chaperone_off': ('steamvr', 'disableChaperone')}
_READ = '{%s}' % ','.join("%s:s.Get('%s','%s')" % (key, section, name) for key, (section, name) in LOOK.items())


def _look(value):
    if not isinstance(value, dict):
        return None
    look = {}
    for key, kept in value.items():
        if key == 'perimeter' and type(kept) is bool:
            look[key] = kept
        elif key == 'chaperone_off' and kept in (True, False, None):
            look[key] = kept is True
        elif key in ('alpha', 'room_view') and isinstance(kept, (int, float)) and type(kept) is not bool:
            look[key] = int(kept)
    return look


async def bounds_look():
    """{'alpha': int, 'perimeter': bool, 'room_view': int, 'chaperone_off': bool} now, or None while
    SteamVR's system UI is not there."""
    look = _look(await _run('''(() => { const s=window.VRHTML?.VRSettings;
 if(typeof s?.Get!=='function')return null; return %s; })()''' % _READ))
    return look if look is not None and set(look) == set(LOOK) else None


async def set_bounds_look(**look):
    """Sets the keys given (a look kept by an earlier FrameWork lacks the later ones)."""
    switches_ok = all(type(look.get(key, True)) is bool for key in ('perimeter', 'chaperone_off'))
    alphas_ok = all(type(look[key]) is int and 0 <= look[key] <= 255 for key in ('alpha', 'room_view') if key in look)
    if not look or set(look) - set(LOOK) or not switches_ok or not alphas_ok:
        raise ValueError('Invalid boundary look')
    sets = ';'.join("s.Set('%s','%s',%s)" % (*LOOK[key], json.dumps(value)) for key, value in look.items())
    value = _look(await _run('''(() => { const s=window.VRHTML?.VRSettings;
 if(typeof s?.Set!=='function')return null; %s; return %s; })()''' % (sets, _READ)))
    if value is None or any(value.get(key) != wanted for key, wanted in look.items()):
        raise ValueError("SteamVR's boundary settings are not available")
    return value

