"""FrameWork's RPC actions, by area. Each module holds one mixin of FrameWork's methods, each
marked with @rpc_action; ROUTES maps every action name to its method (see FrameWork.rpc)."""
from .apps import AppsActions
from .capture import CaptureActions
from .appearance import AppearanceActions
from .common import Route
from .desktop import DesktopActions
from .panel import PanelActions
from .playspaces import PlayspacesActions
from .screens import ScreensActions
from .strip import StripActions
from .system import SystemActions
from .updates import UpdatesActions
from .visor import VisorActions

MIXINS = (AppsActions, AppearanceActions, CaptureActions, DesktopActions, PanelActions, PlayspacesActions, ScreensActions,
          StripActions, SystemActions,
          UpdatesActions, VisorActions)
ROUTES = {}
for _mixin in MIXINS:
    for _method in vars(_mixin).values():
        _actions, _which, _locked = getattr(_method, 'rpc_routes', ((), None, False))
        for _action in _actions:
            if _action in ROUTES:
                raise RuntimeError('Two handlers for ' + _action)
            ROUTES[_action] = Route(_method, _which, _locked)
