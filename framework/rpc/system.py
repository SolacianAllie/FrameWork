"""Devices, Settings and Tweaks, Cooling, Diagnostics, incidents, Controls and the connection log."""
import asyncio
import copy
import time
from .. import vrsettings
from .. import cooling as cooling_rules
from ..desktop_utilities import transfer_folder
from ..diagnostics import collect as diagnostic_collect
from ..fan_probe import hottest
from ..stream_indicator import SOURCE as STREAM_SOURCE
from .common import LOG, rpc_action


class SystemActions:
    """FrameWork.rpc actions; see framework/rpc/__init__.py."""
    @rpc_action('device_action', 'devices_scan', 'devices_status', 'set_bluetooth', which=('main',))
    async def _rpc_devices(self, action, arg, which):
        if not self.devices_enabled():
            raise ValueError('Devices is disabled')
        try:
            if action == 'device_action':
                await self.devices.act(arg.get('action'), arg.get('id'))
            elif action == 'devices_scan':
                await self.devices.scan(arg.get('enabled'))
            elif action == 'set_bluetooth':
                await self.devices.set_enabled(arg.get('enabled'))
            return await self.devices.state()
        except (OSError, ConnectionError, RuntimeError, TimeoutError) as exc:
            raise ValueError('Steam Bluetooth is not reachable') from exc

    @rpc_action('repair_pc_desktop', 'set_desktop_fix', 'set_pc_audio_mirror', 'set_vr_setting', 'settings_status',
                'stop_pc_game', 'tweaks_status', which=('main',))
    async def _rpc_settings_and_tweaks(self, action, arg, which):
        if action == 'set_pc_audio_mirror':
            # Settings → General → Mirror Audio: the switch ({'enabled'}) or the PC's Mirror Device ({'device'}).
            if 'device' in arg:
                await self.set_pc_audio_mirror_device(arg.get('device'))
            else:
                await self.set_pc_audio_mirror(arg.get('enabled'))
            await self.strip_changed()  # the Audio card shows them too
        elif action == 'set_desktop_fix':
            enabled = arg.get('enabled')
            if not isinstance(enabled, bool):
                raise ValueError('Invalid setting')
            await asyncio.to_thread(self.pc.call, 'POST', '/prevention', {'enabled': enabled})
        elif action == 'set_vr_setting':
            name, value = arg.get('name'), arg.get('value')
            # The PC app sets these at any time (`hold`): one that SteamVR cannot take yet is kept for when it can.
            hold = arg.get('hold') is True and name in vrsettings.FRAME_SETTINGS
            if name in vrsettings.STREAMING_SETTINGS and not hold and not (await self.streaming_active())['active']:
                raise ValueError('Start streaming from your PC to change this setting')
            if name in vrsettings.FRAME_SETTINGS:
                try:
                    await asyncio.to_thread(self.frame_vr_held.write if hold else self.frame_vr.write, name, value)
                    if not hold:
                        self.frame_vr_held.forget(name)
                except RuntimeError as exc:
                    raise ValueError(str(exc)) from exc
            elif name in vrsettings.PC_SETTING_NAMES:
                await asyncio.to_thread(self.pc.call, 'POST', '/vr-setting', {'name': name, 'value': value})
            else:
                raise ValueError('Unknown setting')
        elif action == 'repair_pc_desktop':
            if arg.get('confirm') is not True:
                raise ValueError('Restarting Steam on the PC needs confirmation')
            await asyncio.to_thread(self.pc.call, 'POST', '/repair', {'confirm': True})
        elif action == 'stop_pc_game':
            if arg.get('confirm') is not True:
                raise ValueError('Stopping a PC game needs confirmation')
            await asyncio.to_thread(self.pc.call, 'POST', '/stop-game', {
                'app_id': arg.get('app_id'), 'scope': arg.get('scope'), 'confirm': True})
        status = dict(await self.pc_status())
        status['frame_vr'] = await self.frame_vr_settings()
        if status['frame_vr']['values'] is None:
            saved, held = self.frame_vr_saved, self.frame_vr_held.values
            status['frame_vr_saved'] = {**saved, 'values': {**saved['values'], **held}} if saved else saved
        status['streaming'] = await self.streaming_active()
        values = ((status.get('status') or {}).get('vr') or {}).get('values')
        if isinstance(values, dict):
            self.remember_pc_vr(values)
        else:
            status['pc_vr_saved'] = self.pc_vr_saved
        return status

    @rpc_action('search_icons', which=('main',))
    async def _rpc_search_icons(self, action, arg, which):
        return {'results': await asyncio.to_thread(self.icons.search, arg.get('source'), arg.get('query', ''))}

    @rpc_action('cooling_status', which=('main',))
    async def _rpc_cooling_status(self, action, arg, which):
        return await self.cooling_status()

    @rpc_action('conflicts_status', which=('main',))
    async def _rpc_conflicts_status(self, action, arg, which):
        return await self.conflicts_status(fresh=True)

    @rpc_action('diagnostics_status', which=('main',))
    async def _rpc_diagnostics_status(self, action, arg, which):
        if not self.store.state['modules'].get('diagnostics', {}).get('enabled', True):
            raise ValueError('Diagnostics is disabled')
        snapshot, self._diagnostic_cpu = diagnostic_collect(self._diagnostic_cpu)
        wifi = (snapshot.get('connection') or {}).get('wifi')
        if isinstance(wifi, dict):
            self.health.observe_wifi(wifi)
            wifi.pop('access_point', None)
        links = await self.sample_stream_indicator()
        now = int(time.time())
        recent = self._stream_last if self._stream_last and \
            now - self._stream_last['observed_at'] <= 30 else None
        snapshot['connection']['stream_telemetry'] = {
            'state': 'live' if links else 'last_seen' if recent else 'unavailable',
            'links': links if links else recent['links'] if recent else [],
            'observed_at': recent['observed_at'] if recent else None,
            'source': STREAM_SOURCE}
        try:
            cooling = await self.cooling_status()
            snapshot['system']['fan'] = {
                'rpm': cooling['rpm_estimate'], 'output_percent':
                cooling_rules.fan_percent(cooling['pwm'], cooling['pwm_max']),
                'alarm': cooling['fan_alarm'], 'source': 'Frame fan hwmon'}
            snapshot['system']['temperature_c'] = cooling['hottest']['celsius'] if cooling['hottest'] else None
            temps = cooling['temperatures_c']
            snapshot['system']['cpu_temp_c'], snapshot['system']['gpu_temp_c'] = hottest(temps, 'cpu'), hottest(temps, 'gpu')
            snapshot['system']['temperature_source'] = cooling['hottest']['sensor'] if cooling['hottest'] else 'Frame thermal sensors'
        except (OSError, ValueError, KeyError, TimeoutError) as exc:
            LOG.debug('Diagnostics fan reading unavailable: %s', exc)
            snapshot['system']['fan'] = {'rpm': None, 'output_percent': None,
                                         'alarm': None, 'source': 'Frame fan hwmon'}
            snapshot['system']['temperature_c'] = None
            snapshot['system']['cpu_temp_c'] = snapshot['system']['gpu_temp_c'] = None
            snapshot['system']['temperature_source'] = 'Frame thermal sensors'
        snapshot['connection']['framework'] = {
            'dashboard': 'main' in self.sessions,
            'taskbar': 'bar' in self.sessions,
            'panel': self.overlay.process is not None and self.overlay.process.returncode is None}
        snapshot['conflicts'] = await self.conflicts_status()
        snapshot['health'] = self.health.public(limit=30)
        snapshot['incidents'] = await asyncio.to_thread(self.incidents.public)
        return snapshot

    @rpc_action('incident_delete', 'incident_export', 'incident_get', 'incidents_status', 'set_incident_capture',
                    which=('main',))
    async def _rpc_incidents(self, action, arg, which):
        if not self.store.state['modules'].get('diagnostics', {}).get('enabled', True):
            raise ValueError('Diagnostics is disabled')
        if action == 'set_incident_capture':
            enabled = arg.get('enabled')
            if not isinstance(enabled, bool):
                raise ValueError('enabled must be true or false')
            self.store.mutate(lambda conf: conf['modules'].setdefault('diagnostics', {'enabled': True})
                              .update(incident_capture=enabled))
            self.incidents.set_enabled(enabled)
            LOG.info('Incident capture %s', 'on' if enabled else 'off')
        elif action == 'incident_get':
            return await asyncio.to_thread(self.incidents.get, arg.get('id'))
        elif action == 'incident_delete':
            if arg.get('all') is True:
                if arg.get('confirm') is not True:
                    raise ValueError('Deleting every incident needs confirmation')
                await asyncio.to_thread(self.incidents.delete)
            else:
                await asyncio.to_thread(self.incidents.delete, arg.get('id'))
        elif action == 'incident_export':
            logs = self.store.state['modules'].get('customization', {}).get('logs_folder',
                                                                             '~/Documents/FrameWork/Logs')
            incident_id = arg.get('id')
            path = await asyncio.to_thread(self.incidents.export, transfer_folder(logs, create=True),
                                           incident_id if incident_id else None)
            return {**self.incidents.public(), 'exported': logs.rstrip('/') + '/' + path.name}
        return await asyncio.to_thread(self.incidents.public)

    @rpc_action('set_controls', which=None)
    async def _rpc_set_controls(self, action, arg, which):
        if which != 'main':
            raise ValueError('Invalid request')
        return await self.controls_rpc(action, arg)

    @rpc_action('connection_clear', which=('main',))
    async def _rpc_connection_clear(self, action, arg, which):
        if not self.store.state['modules'].get('diagnostics', {}).get('enabled', True):
            raise ValueError('Diagnostics is disabled')
        self.health.clear()
        self.health.save()
        return self.health.public(limit=30)

    # Cooling's changes are cooling.py's (the PC app makes the same ones while the Frame is away). Any
    # but Stock waits until no other fan control is running.
    async def _fan_safe(self):
        if not (await self.conflicts_status(fresh=True))['fan_safe']:
            raise ValueError('Custom Cooling is paused until the fan-control conflict is resolved')

    @rpc_action('set_cooling_profile', which=('main',), locked=True)
    async def _rpc_set_cooling_profile(self, action, arg, which):
        profile = arg.get('profile')
        cooling_rules.set_profile({}, profile)
        if profile != 'stock':
            await self._fan_safe()
        self.store.mutate(lambda c: cooling_rules.set_profile(c['modules']['cooling'], profile))

    @rpc_action('set_performance_profile', which=('main',), locked=True)
    async def _rpc_set_performance_profile(self, action, arg, which):
        name = arg.get('profile')
        self.store.mutate(lambda c: cooling_rules.set_performance(c['modules']['cooling'], name))
        LOG.info('Performance profile set to %s', name)

    @rpc_action('set_cooling_curve', which=('main',), locked=True)
    async def _rpc_set_cooling_curve(self, action, arg, which):
        cooling_rules.validate_curve(arg.get('points'))
        await self._fan_safe()
        self.store.mutate(lambda c: cooling_rules.set_curve(c['modules']['cooling'], arg.get('points')))

    @rpc_action('save_cooling_profile', which=('main',), locked=True)
    async def _rpc_save_cooling_profile(self, action, arg, which):
        def save(conf):
            cooling_rules.save_profile(conf['modules']['cooling'], arg.get('id'), arg.get('name'), arg.get('points'),
                                       arg.get('create_id'))
        save(copy.deepcopy(self.store.state))  # its own problems before the fan check's
        await self._fan_safe()
        self.store.mutate(save)

    @rpc_action('use_cooling_profile', which=('main',), locked=True)
    async def _rpc_use_cooling_profile(self, action, arg, which):
        cooling_rules.use_profile(copy.deepcopy(self.store.state['modules']['cooling']), arg.get('id'))
        await self._fan_safe()
        self.store.mutate(lambda c: cooling_rules.use_profile(c['modules']['cooling'], arg.get('id')))

    @rpc_action('delete_cooling_profile', which=('main',), locked=True)
    async def _rpc_delete_cooling_profile(self, action, arg, which):
        self.store.mutate(lambda c: cooling_rules.delete_profile(c['modules']['cooling'], arg.get('id')))
