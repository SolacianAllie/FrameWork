"""The panel: native panel actions, attachment, menu, scene and panel-wide settings."""
import asyncio
import json
import time
from pathlib import Path
from .. import app_icon
from .. import controls as controls_settings
from .. import playspaces as playspaces_settings
from ..config import validate_bracer_rail_order, validate_module_order
from ..modules import BUILT_IN as BUILT_IN_MODULES
from ..recorder import PARTS
from .common import LOG, PANEL_PAGES, rpc_action


ICON = Path(__file__).resolve().parents[2] / 'native' / 'framework.svg'
# About's licence and third-party notices: the copies install.sh puts beside FrameWork (in a source
# tree the notices are in docs/).
_ROOT = Path(__file__).resolve().parents[2]
LEGAL = {'license': (_ROOT / 'LICENSE',),
         'notices': (_ROOT / 'THIRD_PARTY_NOTICES.md', _ROOT / 'docs' / 'THIRD_PARTY_NOTICES.md')}


def _legal_text(paths):
    for path in paths:
        try:
            return path.read_text('utf-8')
        except (OSError, UnicodeDecodeError):
            continue
    raise ValueError('The license files are missing from this install')


class PanelActions:
    """FrameWork.rpc actions; see framework/rpc/__init__.py."""
    @rpc_action('framework_icon', which=('main', 'bar'))
    async def _rpc_framework_icon(self, action, arg, which):
        # FrameWork's icon for Steam's bar and the pages to draw: native/framework.svg, checked
        # (framework/app_icon.py). An unusable file is an error; the pages then draw no mark.
        return await asyncio.to_thread(app_icon.cached, ICON)

    @rpc_action('panel_action', which=('main',))
    async def _rpc_panel_action(self, action, arg, which):
        # The PC companion's equivalents of the headset panel's own Settings: text size,
        # Command Bar detach/return and width, and Reset Panel. Validated here and again by
        # the helper; applied to the saved placement when the helper is not running.
        if not self.overlay.native_available():
            raise ValueError('The Frame panel settings are unavailable without the native panel')
        await self.overlay.panel_action(arg)
        await self.publish()
        return self.state()

    @rpc_action('set_panel_attachment', which=('main',))
    async def _rpc_set_panel_attachment(self, action, arg, which):
        attached = arg.get('attached')
        if not isinstance(attached, bool):
            raise ValueError('Choose whether to dock the Frame panel')
        if not self.overlay.native_available():
            raise ValueError('Native panel docking is unavailable on the Frame')
        placement = self.overlay.load_placement() or {
            'width': 0.48, 'height': 0.576, 'zoom': 0.81,
            'right': 0.0, 'up': -0.10, 'ahead': 0.85, 'ratio': 0.55}
        placement['attached'] = attached
        if not self.overlay.save_placement(placement):
            raise ValueError('Could not save Frame panel placement')
        await self.overlay.send({'type': 'attach', 'attached': attached})
        return self.state()

    @rpc_action('toggle_menu', which=('bar',))
    async def _rpc_toggle_menu(self, action, arg, which):
        started = time.monotonic()
        if not self.overlay.open:
            await self.refresh_active_frame()
        native_open = await self.overlay.toggle(dashboard=True)
        LOG.info('Panel toggle answered in %.0f ms (open=%s)', (time.monotonic() - started) * 1000, native_open)
        if native_open is not None:
            # Never leave the dashboard fallback panel open beside the native one.
            await self.send_js('main', 'window.FrameWorkUI&&FrameWorkUI.close&&FrameWorkUI.close()')
            return {'ok': True, 'open': native_open}
        session = self.sessions.get('main')
        if not session:
            return {'ok': False, 'open': False}
        try:
            opened = await session.evaluate('window.FrameWorkUI ? FrameWorkUI.toggleMenu() : null')
        except (OSError, ConnectionError, RuntimeError, TimeoutError, ValueError) as err:
            LOG.warning('main toggle failed: %s', err)
            return {'ok': False, 'open': False}
        return {'ok': isinstance(opened, bool), 'open': opened if isinstance(opened, bool) else False}

    @rpc_action('panel_scene', which=('main',))
    async def _rpc_panel_scene(self, action, arg, which):
        # tools/perf_suite.py drives the panel through its scenes over the user-only control
        # socket: a known page, open or closed. Nothing is saved.
        opened, page = arg.get('open'), arg.get('page')
        if opened is not None and not isinstance(opened, bool):
            raise ValueError('Invalid panel scene')
        if page is not None and page not in PANEL_PAGES:
            raise ValueError('Unknown panel page')
        if opened and not self.overlay.open:
            await self.refresh_active_frame()
        return await self.overlay.scene(opened, page)

    @rpc_action('menu_state', which=('main',))
    async def _rpc_menu_state(self, action, arg, which):
        opened = arg.get('open')
        if not isinstance(opened, bool):
            raise ValueError('Invalid menu state')
        await self.send_js('bar', 'window.FrameWorkBar&&FrameWorkBar.setMenuOpen(' + json.dumps(opened) + ')')
        return {'ok': True}

    @rpc_action('license_text', which=('main',))
    async def _rpc_license_text(self, action, arg, which):
        paths = LEGAL.get(arg.get('which'))
        if paths is None:
            raise ValueError('Choose the license or the third-party notices')
        return {'text': await asyncio.to_thread(_legal_text, paths)}

    @rpc_action('exit_framework', which=('main',))
    async def _rpc_exit_framework(self, action, arg, which):
        # Let the native bridge receive its acknowledgement before shutdown
        # removes the panel and taskbar injection.
        asyncio.get_running_loop().call_later(0.15, self.stop.set)
        return {'ok': True}

    @rpc_action('set_hide_over_pc_tabs', which=('main',), locked=True)
    async def _rpc_set_hide_over_pc_tabs(self, action, arg, which):
        enabled = arg.get('enabled')
        if not isinstance(enabled, bool):
            raise ValueError('Invalid toggle')
        self.store.mutate(lambda c: c['modules']['dock_folders'].update(hide_over_pc_tabs=enabled))

    @rpc_action('set_consolidation', which=('main',), locked=True)
    async def _rpc_set_consolidation(self, action, arg, which):
        enabled = arg.get('enabled')
        if not isinstance(enabled, bool):
            raise ValueError('Invalid toggle')
        self.store.mutate(lambda c: c['modules']['dock_folders'].update(hide_grouped_icons=enabled))

    @rpc_action('set_strip_collapsed', which=('main',), locked=True)
    async def _rpc_set_strip_collapsed(self, action, arg, which):
        collapsed = arg.get('collapsed')
        if not isinstance(collapsed, bool):
            raise ValueError('Invalid Control Strip setting')

        def collapse(conf):
            conf['modules'].setdefault('control_strip', {'enabled': True, 'collapsed': False})
            conf['modules']['control_strip']['collapsed'] = collapsed
        self.store.mutate(collapse)

    @rpc_action('set_sounds', which=('main',), locked=True)
    async def _rpc_set_sounds(self, action, arg, which):
        enabled = arg.get('enabled')
        if not isinstance(enabled, bool):
            raise ValueError('Invalid sound toggle')
        self.store.mutate(lambda c: c['modules']['dock_folders'].update(sound_enabled=enabled))

    @rpc_action('set_icon_size', which=('main',), locked=True)
    async def _rpc_set_icon_size(self, action, arg, which):
        size = arg.get('size')
        if size not in ('small', 'medium', 'large') or not isinstance(size, str):
            raise ValueError('Invalid icon size')
        self.store.mutate(lambda c: c['modules']['dock_folders'].update(icon_size=size))

    @rpc_action('set_module_enabled', which=('main',), locked=True)
    async def _rpc_set_module_enabled(self, action, arg, which):
        module_id, enabled = arg.get('module_id'), arg.get('enabled')
        if module_id not in BUILT_IN_MODULES or not isinstance(enabled, bool):
            raise ValueError('Invalid module toggle')

        def toggle_module(conf):
            conf['modules'].setdefault('diagnostics', {'enabled': True})
            conf['modules'].setdefault('tweaks', {'enabled': True})
            conf['modules'].setdefault('devices', {'enabled': True})
            conf['modules'].setdefault('screens', {'enabled': True})
            conf['modules'].setdefault('capture', {'enabled': True})
            conf['modules']['playspaces'] = playspaces_settings.merged(conf['modules'].get('playspaces'))
            conf['modules'].setdefault('control_strip', {'enabled': True, 'collapsed': False})
            conf['modules'].setdefault('customization', {'enabled': True, 'theme': 'classic'})
            conf['modules']['controls'] = controls_settings.merged(conf['modules'].get('controls'))
            conf['modules'][module_id]['enabled'] = enabled
            if module_id == 'capture' and enabled and not any(conf['modules']['capture'].get(p, True) for p in PARTS):
                conf['modules']['capture'].update({p: True for p in PARTS})   # back on: both parts
            if module_id == 'cooling' and not enabled:
                conf['modules']['cooling']['profile'] = 'stock'
                conf['modules']['cooling']['performance'] = 'stock'
        self.store.mutate(toggle_module)
        self.update_system_theme()
        if module_id == 'capture' and not enabled and self.recorder.recording():
            await self.recorder.stop()

    @rpc_action('set_module_order', which=('main',), locked=True)
    async def _rpc_set_module_order(self, action, arg, which):
        order = validate_module_order(arg.get('order'))
        self.store.mutate(lambda c: c['modules']['dock_folders'].update(module_order=list(order)))

    @rpc_action('set_bracer_rail_order', which=('main',), locked=True)
    async def _rpc_set_bracer_rail_order(self, action, arg, which):
        order = validate_bracer_rail_order(arg.get('order'))
        self.store.mutate(lambda c: c['modules']['dock_folders'].update(bracer_rail_order=list(order)))

    @rpc_action('set_primary_bracer', which=('main',), locked=True)
    async def _rpc_set_primary_bracer(self, action, arg, which):
        hand = arg.get('hand')
        if hand not in ('left', 'right'):
            raise ValueError('Choose the Left or Right Bracer as primary')
        self.store.mutate(lambda c: c['modules']['dock_folders'].update(primary_bracer=hand))

    @rpc_action('set_panel_sides', which=('main',), locked=True)
    async def _rpc_set_panel_sides(self, action, arg, which):
        sides = {key: arg[key] for key in ('dock_side', 'nav_side') if key in arg}
        if not sides or any(value not in ('left', 'right') or not isinstance(value, str)
                            for value in sides.values()):
            raise ValueError('Choose left or right')
        self.store.mutate(lambda c: c['modules']['dock_folders'].update(sides))

    @rpc_action('set_panel_gaps', which=('main',), locked=True)
    async def _rpc_set_panel_gaps(self, action, arg, which):
        gaps = {key: arg[key] for key in ('dock_gap', 'bar_gap') if key in arg}
        if not gaps or any(type(value) not in (int, float) or not 0 <= value <= 15 for value in gaps.values()):
            raise ValueError('Choose a gap from 0 to 15 cm')
        self.store.mutate(lambda c: c['modules']['dock_folders'].update(
            {key: round(float(value), 1) for key, value in gaps.items()}))
