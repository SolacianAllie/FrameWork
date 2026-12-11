"""Names shared by the service (framework/server.py) and its RPC actions."""
import logging
import re
from collections import namedtuple
from ..config import MODULE_PAGES
from ..panel_edits import PANEL  # noqa: F401 (imported from here)

LOG = logging.getLogger('framework')
LAUNCH_SECONDS = 30
TRAY_NAMES = ('room_view', 'playspace', 'streaming')  # SteamVR tray buttons the strip carries
SVG_PATH = re.compile(r'^[MmLlHhVvCcSsQqTtAaZz0-9.,\s-]{1,6000}$')
PANEL_PAGES = (*MODULE_PAGES, 'manage')  # the pages a Panel can be opened on


def clean_icon(paths):
    """A tray button's icon as SVG path data only; nothing else from the page is drawn."""
    if not isinstance(paths, list):
        return []
    return [{'d': p['d'], 'evenodd': p.get('evenodd') is True} for p in paths[:8]
            if isinstance(p, dict) and isinstance(p.get('d'), str) and SVG_PATH.match(p['d'])]


Route = namedtuple('Route', 'method which locked')


def rpc_action(*actions, which=('main',), locked=False):
    """Marks a FrameWork method as the handler of `actions`. `which`: the pages allowed to call
    it ('main' the panel, 'bar' Steam's bar), None for any. `locked`: it changes the Apps layout,
    so it runs under the service lock and is followed by the shared clean-up and publish."""
    def mark(method):
        method.rpc_routes = (actions, which, locked)
        return method
    return mark
