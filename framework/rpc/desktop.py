"""The PC app: its status, dashboard, file transfer, content folders and backups."""
import asyncio
import copy
import itertools
from .. import __version__ as VERSION, backup, setup_preset, splash, storage
from ..config import validate as validate_config
from ..customization import save_movie_folder
from ..desktop_utilities import CONTENT_SUBFOLDERS, content_folders, create_directory, delete_entries, list_files as list_transfer_files, list_path, transfer_folder, validate_pc_folder, writable_path
from ..diagnostics import collect as diagnostic_collect, _battery as frame_battery
from ..cooling import fan_percent
from ..fan_probe import hottest
from ..overlay import DEFAULT_PLACEMENT, check_bracer_layout, valid_placement
from pathlib import Path
from .common import LOG, rpc_action


def _modified(path):
    try:
        return Path(path).stat().st_mtime
    except OSError:
        return 0


class DesktopActions:
    """FrameWork.rpc actions; see framework/rpc/__init__.py."""
    @rpc_action('desktop_status', which=('main',))
    async def _rpc_desktop_status(self, action, arg, which):
        # One small read-only reply for the PC header and theme sync. Avoid the
        # broader state refresh and Control Strip's radio/device probes.
        battery = frame_battery(Path('/sys'))
        return {'version': VERSION, 'config': self.store.snapshot(), 'state_serial': self.state_serial,
                'battery': {key: battery[key] for key in ('percent', 'state', 'charging', 'plugged')}}

    @rpc_action('dashboard_status', which=('main',))
    async def _rpc_dashboard_status(self, action, arg, which):
        requested = arg.get('widgets', [])
        allowed = {'cooling', 'diagnostics', 'devices', 'files', 'customization', 'controls', 'capture', 'playspaces'}
        if not isinstance(requested, list) or len(requested) > len(allowed) or any(
                not isinstance(name, str) or name not in allowed for name in requested):
            raise ValueError('Invalid dashboard widgets')
        result = {}
        if 'playspaces' in requested:
            result['playspaces'] = await self.playspaces.status()
        if 'cooling' in requested:
            result['cooling'] = await self.cooling_status()
        if 'diagnostics' in requested:
            sample, self._diagnostic_cpu = await asyncio.to_thread(diagnostic_collect, self._diagnostic_cpu)
            system = sample['system']
            result['diagnostics'] = {'battery': system['battery'], 'cpu_percent': system['cpu_percent'],
                                     'gpu_percent': system['gpu']['percent'], 'memory': system['memory'],
                                     'storage': system['storage'], 'system_storage': system['system_storage']}
            # Temperatures and fan output from the same readings Cooling shows (one read when both ask).
            try:
                cooling = result.get('cooling') or await self.cooling_status()
                temps = cooling['temperatures_c']
                result['diagnostics'].update(
                    cpu_temp_c=hottest(temps, 'cpu'), gpu_temp_c=hottest(temps, 'gpu'),
                    fan_percent=fan_percent(cooling['pwm'], cooling['pwm_max']))
            except (OSError, ValueError, KeyError, TimeoutError) as exc:
                LOG.debug('Dashboard temperatures unavailable: %s', exc)
        if 'devices' in requested:
            result['devices'] = dict((await self.strip_status()).get('bluetooth') or {'available': False})
            # The Devices widget lists them: the headset and controllers, then paired Bluetooth devices.
            try:
                state = await self.devices.state() if self.devices_enabled() else {}
            except (OSError, ConnectionError, RuntimeError, TimeoutError, ValueError) as exc:
                LOG.debug('Dashboard devices unavailable: %s', exc)
                state = {}
            listed = []
            for item in [*(state.get('vr') or []), *(state.get('paired') or [])][:24]:
                if isinstance(item, dict) and isinstance(item.get('name'), str):
                    battery = item.get('battery')
                    side = item.get('side')
                    listed.append({'name': item['name'][:60], 'kind': str(item.get('kind') or '')[:24],
                                   'side': side if side in ('left', 'right') else None,
                                   'connected': item.get('connected') is True,
                                   'battery': battery if type(battery) is int and 0 <= battery <= 100 else None,
                                   'charging': item.get('charging') is True})
            result['devices']['list'] = listed
        if 'controls' in requested:
            live = self.controls.public()
            conf = self.controls_conf()
            last = live['events'][0] if live['events'] else None
            result['controls'] = {
                'running': live['running'], 'available': live['available'],
                'aux': conf['aux']['enabled'], 'aux_conflict': live['aux']['conflict'],
                'head_pointer': live['aux']['head_pointer'],
                'knocks': conf['knocks']['enabled'], 'taps': conf['taps']['enabled'],
                'calibrated': sorted(conf['knocks']['calibration']),
                'last': {'text': last['text'], 'ok': last['ok'], 'at': last['at']} if last else None}
        if 'files' in requested:
            folder = self.store.state['modules']['customization'].get('transfer_folder')
            try:
                listing = await asyncio.to_thread(list_transfer_files, folder)
                # The Files widget offers the newest few to bring to the PC.
                newest = sorted(listing['files'], key=lambda item: _modified(item['path']), reverse=True)[:30]
                # Every name there, so a file sent from the widget never replaces one without asking.
                names = [item['name'] for item in listing['files'] + listing['directories']]
                result['files'] = {'files': len(listing['files']), 'folders': len(listing['directories']),
                                   'path': str(transfer_folder(folder, create=False)), 'newest': newest,
                                   'names': names}
            except (OSError, ValueError):
                result['files'] = {'unavailable': True}
        if 'customization' in requested:
            conf = self.store.state['modules']['customization']
            try:
                movie_dir = transfer_folder(conf.get('movie_folder'), create=False)
                movie_count = sum(1 for item in itertools.islice(movie_dir.iterdir(), 300)
                                  if item.is_file() and not item.is_symlink() and item.suffix.lower() == '.webm')
            except (OSError, ValueError):
                movie_count = 0
            try:
                splash_count = len(splash.image_list(conf.get('splash_folder', splash.DEFAULT_SPLASH_FOLDER)))
            except (OSError, ValueError):
                splash_count = 0
            result['customization'] = {'boot_videos': movie_count, 'splash_images': splash_count}
        if 'capture' in requested:
            result['capture'] = self.capture_status()
        return result

    @rpc_action('list_transfer_files', which=('main',))
    async def _rpc_list_transfer_files(self, action, arg, which):
        # `path`: any folder on the Frame (the PC's Files pane); else a folder in the transfer folder.
        if 'path' in arg:
            return await asyncio.to_thread(list_path, arg['path'])
        folder = self.store.state['modules']['customization'].get('transfer_folder')
        return list_transfer_files(folder, arg.get('relative', ''))

    @rpc_action('create_transfer_directory', 'delete_transfer_entries', which=('main',))
    async def _rpc_transfer_entries(self, action, arg, which):
        if 'path' in arg:
            root = await asyncio.to_thread(writable_path, arg['path'])
            if action == 'create_transfer_directory':
                await asyncio.to_thread(create_directory, root, '', arg.get('name'))
            else:
                await asyncio.to_thread(delete_entries, root, '', arg.get('names'))
            return await asyncio.to_thread(list_path, str(root))
        folder = self.store.state['modules']['customization'].get('transfer_folder')
        root = transfer_folder(folder, create=True)
        relative = arg.get('relative', '')
        if action == 'create_transfer_directory':
            create_directory(root, relative, arg.get('name'))
        else:
            delete_entries(root, relative, arg.get('names'))
        return list_transfer_files(folder, relative)

    @rpc_action('set_transfer_folder', which=('main',))
    async def _rpc_set_transfer_folder(self, action, arg, which):
        path = arg.get('path')
        await asyncio.to_thread(transfer_folder, path, True)
        async with self.lock:
            self.store.mutate(lambda c: c['modules']['customization'].update(transfer_folder=path))
        await self.publish()
        return self.state()

    @rpc_action('set_pc_transfer_folder', which=('main',))
    async def _rpc_set_pc_transfer_folder(self, action, arg, which):
        path = arg.get('path')
        validate_pc_folder(path)  # the PC creates its own destination
        async with self.lock:
            self.store.mutate(lambda c: c['modules']['customization'].update(pc_transfer_folder=path))
        await self.publish()
        return self.state()

    @rpc_action('set_content_folders', which=('main',))
    async def _rpc_set_content_folders(self, action, arg, which):
        if not self.module_enabled('customization'):
            raise ValueError('Customization is disabled')
        requested = arg.get('frame_folders')
        if requested is None:
            root = arg.get('frame_root')
            transfer_folder(root)
            requested = content_folders(root)
        # (Apps from before the Screenshots folder send the other four: it follows the same root.)
        # (and before the Recordings folder, the other five).
        if isinstance(requested, dict) and isinstance(requested.get('logs'), str) and requested['logs'].endswith('/Logs'):
            root = requested['logs'][:-len('/Logs')]
            requested = {**{kind: root + '/' + name for kind, name in (('screenshots', 'Screenshots'),
                                                                     ('recordings', 'Recordings'))}, **requested}
        if not isinstance(requested, dict) or set(requested) != set(CONTENT_SUBFOLDERS):
            raise ValueError('Provide every Frame content folder')
        pc_transfer = validate_pc_folder(arg.get('pc_transfer_folder'))
        paths = {kind: requested[kind] for kind in CONTENT_SUBFOLDERS}
        logs = paths['logs'] if isinstance(paths['logs'], str) else ''
        if not logs.endswith('/Logs') or paths != content_folders(logs[:-len('/Logs')]):
            raise ValueError('Frame content folders must share one root')
        for folder in paths.values():
            transfer_folder(folder)  # validate every path before creating any directories
        for folder in paths.values():
            await asyncio.to_thread(transfer_folder, folder, True)
        await asyncio.to_thread(save_movie_folder, paths['boot_videos'])
        await asyncio.to_thread(splash.save_folder, paths['splash_images'])
        async with self.lock:
            self.store.mutate(lambda c: c['modules']['customization'].update(
                transfer_folder=paths['transfer'], movie_folder=paths['boot_videos'],
                splash_folder=paths['splash_images'], logs_folder=paths['logs'],
                pc_transfer_folder=pc_transfer))
        await self.publish()
        return self.state()

    @rpc_action('setup_preset', which=('main',), locked=True)
    async def _rpc_setup_preset(self, action, arg, which):
        if arg != {'preset': 'zoli'}:
            raise ValueError('Choose a known Setup Guide preset')
        directory = self.store.path.parent
        logs = self.store.state['modules']['customization'].get('logs_folder', '~/Documents/FrameWork/Logs')
        root = logs[:-len('/Logs')] if logs.endswith('/Logs') else '~/Documents/FrameWork'
        bundle = await asyncio.to_thread(backup.collect, directory, VERSION)
        if bundle['files']:
            folder = await asyncio.to_thread(transfer_folder, root + '/Backups', True)
            await asyncio.to_thread(backup.save, folder, bundle)

        config = self.store.snapshot()
        modules = config['modules']
        modules['dock_folders'].update(copy.deepcopy(setup_preset.PANEL_OPTIONS))
        modules['control_strip'].update(copy.deepcopy(setup_preset.BAR_OPTIONS))
        # Gaze calibration belongs to the wearer; the preset supplies timing and layout.
        calibration = modules.get('visor', {}).get('look', {}).get('calibration')
        modules['visor'] = copy.deepcopy(setup_preset.VISOR_OPTIONS)
        if calibration is not None:
            modules['visor'].setdefault('look', {})['calibration'] = calibration
        modules['screens']['enabled'] = setup_preset.MONITORS_ENABLED
        validate_config(config)

        previous = self.overlay.load_placement()
        placement = valid_placement({**(previous or DEFAULT_PLACEMENT), **setup_preset.PLACEMENT})
        if placement is None:
            raise ValueError('The setup preset has an invalid panel placement')
        for arm in ('wrist', 'wristSecondary'):
            check_bracer_layout(placement[arm])

        if not self.overlay.save_placement(placement):
            raise ValueError('Could not save the Frame panel placement')
        try:
            self.store.write(config)
        except (OSError, ValueError):
            if previous is None:
                self.overlay.placement_path().unlink(missing_ok=True)
            else:
                self.overlay.save_placement(previous)
            raise
        self.update_visor()
        await self.overlay.send({'type': 'placement', 'placement': placement})

    @rpc_action('backup_export', 'backup_restore', 'backup_save', 'backup_status', which=('main',))
    async def _rpc_backup(self, action, arg, which):
        directory = self.store.path.parent
        logs = self.store.state['modules'].get('customization', {}).get('logs_folder', '~/Documents/FrameWork/Logs')
        root = logs[:-len('/Logs')] if logs.endswith('/Logs') else '~/Documents/FrameWork'
        folder = transfer_folder(root + '/Backups')

        def status():
            files = backup.saved(folder)
            return {'folder': root + '/Backups', 'count': len(files),
                    'latest': files[0].name if files else ''}
        if action == 'backup_status':
            return await asyncio.to_thread(status)
        if action == 'backup_export':
            return await asyncio.to_thread(backup.collect, directory, VERSION)
        if action == 'backup_save':
            bundle = await asyncio.to_thread(backup.collect, directory, VERSION)
            await asyncio.to_thread(transfer_folder, root + '/Backups', True)
            await asyncio.to_thread(backup.save, folder, bundle)
            return await asyncio.to_thread(status)
        if arg.get('confirm') is not True:
            raise ValueError('Restoring a backup replaces current settings and needs confirmation')
        bundle = arg.get('bundle')
        if bundle is None:
            files = await asyncio.to_thread(backup.saved, folder)
            if not files:
                raise ValueError('No backup has been saved on the Frame yet')
            bundle = await asyncio.to_thread(backup.load, files[0])
        files = backup.checked(bundle)
        # Validate what can be validated before anything is replaced.
        if 'layout.json' in files:
            validate_config(files['layout.json'])
        if 'native_panel.json' in files and not valid_placement(files['native_panel.json']):
            raise ValueError('The backup holds an invalid panel placement')
        # Keep what is being replaced, so a restore can itself be undone.
        await asyncio.to_thread(transfer_folder, root + '/Backups', True)
        await asyncio.to_thread(backup.save, folder, backup.collect(directory, VERSION))
        async with self.lock:
            if 'layout.json' in files:
                self.store.write(files['layout.json'])
            for name, value in files.items():
                if name == 'native_panel.json':
                    self.overlay.save_placement(value)
                    await self.overlay.send({'type': 'placement', 'placement': valid_placement(value)})
                elif name != 'layout.json':
                    await asyncio.to_thread(storage.write_json, directory / name, value, 1)
        self.update_system_theme()
        await self.publish()
        return {**self.state(), 'restored': sorted(files)}
