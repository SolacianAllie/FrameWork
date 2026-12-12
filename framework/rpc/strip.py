"""The Control Strip (Command Bar) and the SteamVR tray buttons it carries."""
import asyncio
import json
from .. import audio, notifications
from ..config import CLOCK_SIZES, STRIP_ITEMS, STRIP_ORDERS, validate_strip_order
from ..stream_indicator import press_stop, start_stream
from .common import LOG, TRAY_NAMES, clean_icon, rpc_action


class StripActions:
    """FrameWork.rpc actions; see framework/rpc/__init__.py."""
    @rpc_action('tray', which=('bar',))
    async def _rpc_tray(self, action, arg, which):
        tray = {}
        for name in TRAY_NAMES:
            item = arg.get(name) if isinstance(arg, dict) else None
            if isinstance(item, dict):
                label = item.get('label') if isinstance(item.get('label'), str) else ''
                tray[name] = {'present': item.get('present') is True, 'active': item.get('active') is True,
                              'label': label[:80], 'icon': clean_icon(item.get('icon'))}
        # Steam's clock format, so the Command Bar's clock reads the same.
        clock = arg.get('clock') if isinstance(arg, dict) else None
        hour24 = clock.get('hour24') if isinstance(clock, dict) and isinstance(clock.get('hour24'), bool) else None
        if tray != self.tray or hour24 != self.clock_hour24:
            self.tray, self.clock_hour24, self._strip = tray, hour24, None
        return {'ok': True}

    @rpc_action('tray_drift', which=('bar',))
    async def _rpc_tray_drift(self, action, arg, which):
        """Steam's bar reports status icons it could not consolidate, or found only by elimination
        (modules/dock_folders/bar.js reportDrift): logged once per change, for the next release."""
        def clean(values, most):
            values = values if isinstance(values, list) else []
            return [''.join(c for c in v[:40] if c.isprintable()) for v in values[:most] if isinstance(v, str)]
        left = clean(arg.get('left') if isinstance(arg, dict) else None, 8)
        inferred = clean(arg.get('inferred') if isinstance(arg, dict) else None, 4)
        if left:
            LOG.warning("Steam's Quick Access still shows items the Command Bar carries: %s", '; '.join(left))
        if inferred:
            LOG.info("Steam's Quick Access icons found by elimination: %s", '; '.join(inferred))
        return {'ok': True}

    @rpc_action('strip_action', which=('main',))
    async def _rpc_strip_action(self, action, arg, which):
        if not self.module_enabled('control_strip'):
            raise ValueError('Control Strip is disabled')
        name = arg.get('name')
        try:
            if name in ('wifi', 'airplane'):
                await self.radios.set(name, arg.get('enabled'))
            elif name == 'stop_streaming':
                if arg.get('confirm') is not True:
                    raise ValueError('Confirm before stopping the stream')

                async def open_popup():
                    await self.send_js('bar', 'window.FrameWorkBar&&FrameWorkBar.pressTray("streaming")')
                if not await press_stop(open_popup):
                    raise ValueError("Steam's Stop Streaming button is not available right now")
            elif name == 'start_streaming':
                if self.health.streaming is True:
                    raise ValueError('Already streaming')
                await start_stream(arg.get('host'))
                self._hosts = None
            elif name in ('volume', 'mic_volume', 'mirror_volume', 'mute', 'mic_mute', 'mirror_mute'):
                channel = 'microphone' if name.startswith('mic_') else 'mirror' if name.startswith('mirror_') else 'main'
                is_volume = name.endswith('volume')
                if is_volume:
                    handled = await self.steam_audio.change(channel, volume=arg.get('value'))
                else:
                    handled = await self.steam_audio.change(channel, muted=arg.get('enabled'))
                if not handled:
                    if channel == 'mirror':
                        raise ValueError('Audio mirroring is unavailable on this Steam build')
                    target = audio.SOURCE if channel == 'microphone' else audio.SINK
                    if is_volume:
                        await asyncio.to_thread(audio.set_volume, arg.get('value'), **({'target': target} if channel == 'microphone' else {}))
                    else:
                        await asyncio.to_thread(audio.set_muted, arg.get('enabled'), **({'target': target} if channel == 'microphone' else {}))
                if is_volume and arg.get('live') is True:
                    return {'volume': round(arg['value'])}
            elif name == 'pc_audio_mirror':
                await self.set_pc_audio_mirror(arg.get('enabled'))
            elif name == 'pc_audio_mirror_device':
                await self.set_pc_audio_mirror_device(arg.get('device'))
            elif name == 'notification':
                # Open one (its page in Steam), mark one read, dismiss it, mark all read, or mark the list viewed.
                await notifications.act(arg.get('do'), arg.get('id'))
                self._notes = None
            elif name in TRAY_NAMES:
                recorder = getattr(self, 'recorder', None)
                if name == 'room_view' and recorder is not None and recorder.blocks_room():
                    raise ValueError('Passthrough stays off while recording (Block Passthrough)')
                if not await self.send_js('bar', 'window.FrameWorkBar&&FrameWorkBar.pressTray(%s)' % json.dumps(name),
                                          require_truthy=True):
                    raise ValueError('That SteamVR button is not available right now')
            else:
                raise ValueError('Invalid Control Strip action')
        except (OSError, ConnectionError, RuntimeError, TimeoutError) as exc:
            raise ValueError('Steam is not reachable') from exc
        return await self.strip_status(fresh=True)

    @rpc_action('set_strip_hide_tray', which=('main',))
    async def _rpc_set_strip_hide_tray(self, action, arg, which):
        hide = arg.get('enabled')
        if not isinstance(hide, bool):
            raise ValueError('Invalid Control Strip setting')

        def set_hide(conf):
            conf['modules'].setdefault('control_strip', {'enabled': True, 'collapsed': False})
            conf['modules']['control_strip']['hide_tray'] = hide
        self.store.mutate(set_hide)
        await self.publish()
        return self.state()

    @rpc_action('set_strip_order', which=('main',))
    async def _rpc_set_strip_order(self, action, arg, which):
        # Cards (along the bar's top edge) or buttons, in the order the bar shows them.
        key = {'cards': 'card_order', 'buttons': 'button_order'}.get(arg.get('kind'))
        if key is None:
            raise ValueError('Invalid Command Bar list')
        order = list(validate_strip_order(arg.get('order'), STRIP_ORDERS[key]))
        self.store.mutate(lambda conf: conf['modules'].setdefault(
            'control_strip', {'enabled': True, 'collapsed': False}).__setitem__(key, order))
        await self.publish()
        return self.state()

    @rpc_action('set_battery_size', 'set_clock_size', which=('main',))
    async def _rpc_strip_sizes(self, action, arg, which):
        # The Command Bar's clock and battery tabs: Small, Medium or Large.
        size, key = arg.get('size'), action[4:]
        if not isinstance(size, str) or size not in CLOCK_SIZES:
            raise ValueError('Invalid clock size' if key == 'clock_size' else 'Invalid battery size')
        self.store.mutate(lambda conf: conf['modules'].setdefault(
            'control_strip', {'enabled': True, 'collapsed': False}).__setitem__(key, size))
        await self.publish()
        return self.state()

    @rpc_action('set_strip_item', which=('main',))
    async def _rpc_set_strip_item(self, action, arg, which):
        item, shown = arg.get('item'), arg.get('enabled')
        if item not in STRIP_ITEMS or not isinstance(item, str) or not isinstance(shown, bool):
            raise ValueError('Invalid Command Bar item')

        def set_item(conf):
            strip = conf['modules'].setdefault('control_strip', {'enabled': True, 'collapsed': False})
            strip.setdefault('items', {})[item] = shown
        self.store.mutate(set_item)
        self._strip = None
        await self.publish()
        return self.state()

    @rpc_action('streaming_status', which=('main',))
    async def _rpc_streaming_status(self, action, arg, which):
        # Read-only; the desktop's VR Link page uses it to lock settings outside a stream.
        return await self.streaming_active()

    @rpc_action('strip_status', which=('main',))
    async def _rpc_strip_status(self, action, arg, which):
        if not self.module_enabled('control_strip'):
            raise ValueError('Control Strip is disabled')
        return await self.strip_status(fresh=arg.get('fresh') is True)
