"""Monitors: the PC monitor service, docking and controls; typing across (the desktop keyboard, Keyboard to Frame)."""

import asyncio
from ..screen_docking import SCREEN_ACTIONS, validate_dock, validate_snapshot as validate_screen_docking
from .common import rpc_action


class ScreensActions:
    """FrameWork.rpc actions; see framework/rpc/__init__.py."""

    @rpc_action('screens_service_enabled', 'screens_service_status', which=('main',))
    async def _rpc_screens_service(self, action, arg, which):
        if action == 'screens_service_enabled':
            if set(arg) != {'enabled'} or type(arg['enabled']) is not bool:
                raise ValueError('Invalid monitor service toggle')
            return await asyncio.to_thread(self.pc.call, 'POST', '/screens/service', arg)
        return await asyncio.to_thread(self.pc.call, 'GET', '/screens/service')

    @rpc_action('desktop_keyboard', which=('main',))
    async def _rpc_desktop_keyboard(self, action, arg, which):
        if not isinstance(arg, dict) or set(arg) != {'on'} or type(arg['on']) is not bool:
            raise ValueError('Invalid keyboard request')
        if arg['on']:
            live = await asyncio.to_thread(self.pc.call, 'GET', '/screens')
            if not live.get('input', {}).get('desktop_keyboard'):
                raise ValueError('Restart SteamVR and approve desktop keyboard access in the sharing dialog')
            self.framework_keyboard.want_target('pc')
            if self.framework_keyboard.mode == 'desktop':
                return None  # already open: it types on the PC now
        await self.overlay.send({'type': 'desktop_keyboard', 'on': arg['on']})
        return None

    @rpc_action('pc_keyboard_status', 'pc_keyboard_switch', 'pc_keyboard_keep', which=('main',))
    async def _rpc_pc_keyboard(self, action, arg, which):
        """The Keyboard page's Your PC group; each answers with pc_keyboards_status()."""
        if action == 'pc_keyboard_switch':
            if not isinstance(arg, dict) or set(arg) != {'on'} or type(arg['on']) is not bool:
                raise ValueError('Invalid keyboard switch')
            await self.set_pc_keyboard_passthrough(arg['on'])
        elif action == 'pc_keyboard_keep':
            if not isinstance(arg, dict) or set(arg) != {'keep'} or type(arg['keep']) is not bool:
                raise ValueError('Invalid keyboard setting')
            if not self.pc.paired():
                raise ValueError('Pair your PC first')
            try:
                self.keep_pc_keyboard(await asyncio.to_thread(self.pc.call, 'POST', '/keyboard/settings', arg))
            except (ConnectionError, LookupError) as exc:
                raise ValueError('The PC is not reachable') from exc
        return await self.pc_keyboards_status()

    @rpc_action('desktop_key', which=('main',))
    async def _rpc_desktop_key(self, action, arg, which):
        return await asyncio.to_thread(self.pc.call, 'POST', '/screens/keyboard', arg)

    @rpc_action('screens_docking', which=('main',))
    async def _rpc_screens_docking(self, action, arg, which):
        # Keep PC-world geometry out of the Frame's native target-key list:
        # its standing universe and OpenVR handles belong to another runtime.
        reply = await asyncio.to_thread(self.pc.call, 'GET', '/screens/docking')
        if not isinstance(reply, dict) or type(reply.get('available')) is not bool:
            raise ValueError('Invalid PC monitor docking response')
        snapshot = validate_screen_docking(reply['snapshot']) if reply.get('snapshot') is not None else None
        if reply['available'] and (snapshot is None or not snapshot['targets']):
            raise ValueError('Available PC monitors require valid geometry')
        return {
            'available': reply['available'],
            'snapshot': snapshot,
            'frame_attachment_ready': False,
            'reason': 'Choose a target in Monitors to establish a PC-to-Frame mapping.',
        }

    @rpc_action('screens_action', 'screens_status', which=('main',))
    async def _rpc_screens(self, action, arg, which):
        if not self.store.state['modules'].get('screens', {'enabled': True})['enabled']:
            raise ValueError('Monitors is turned off')
        if action == 'screens_status':
            reply = await asyncio.to_thread(self.pc.call, 'GET', '/screens/controls')
            grip = getattr(self, 'monitor_grip', None)
            return {
                **reply,
                'dock': validate_dock(self.store.state['modules'].get('screens', {}).get('dock', {})),
                'dock_status': self.monitor_dock_status,
                'headset_input': grip.status(self.overlay.monitor_tracking or {}) if grip else None,
            }
        if (
            not isinstance(arg, dict)
            or set(arg) - {'action', 'screen', 'value', 'settings'}
            or arg.get('action') not in SCREEN_ACTIONS
        ):
            raise ValueError('Invalid monitor control')
        return await asyncio.to_thread(self.pc.call, 'POST', '/screens/control', arg)

    @rpc_action('screens_snap', which=('main',))
    async def _rpc_screens_snap(self, action, arg, which):
        dock = validate_dock(self.store.state['modules'].get('screens', {}).get('dock', {}))
        if arg.get('component') == 'panel':
            if dock['bar_screen'] is None and dock['screen'] and dock['bar'] in ('left', 'center', 'right', 'across'):
                dock['bar_screen'] = dock['screen']
            elif dock['screen'] is None and dock['bar_screen'] is None and not dock['bar'].startswith('steam-'):
                dock['bar'] = 'free'
            dock.update(screen=arg.get('screen'), side=arg.get('side', dock['side']))
        elif arg.get('component') == 'bar':
            dock.update(bar_screen=arg.get('screen'), bar=arg.get('bar', 'free'))
        else:
            raise ValueError('Invalid monitor attachment component')
        return await self.rpc('main', {'action': 'screens_dock', 'arg': dock})

    @rpc_action('screens_dock', which=('main',))
    async def _rpc_screens_dock(self, action, arg, which):
        if not self.store.state['modules'].get('screens', {'enabled': True})['enabled']:
            raise ValueError('Monitors is turned off')
        dock = validate_dock(arg)
        self.store.mutate(lambda conf: conf['modules'].setdefault('screens', {'enabled': True}).update(dock=dock))
        # A drag changes selection without invalidating the session's measured alignment.
        self.monitor_dock_status = {'ready': False, 'reason': 'Aligning monitors…' if dock['screen'] else ''}
        # The watcher sends fresh, calibrated targets without blanking an existing attachment.
        if dock['screen']:
            await self.overlay.scene(opened=True)
        await self.publish()
        return {'dock': dock, 'dock_status': self.monitor_dock_status}
