"""Playspaces: named rooms and seated setups (framework/playspaces.py), and the backup of the
Frame's rooms themselves (framework/room_backup.py), which the PC App keeps."""
import asyncio

from .. import __version__ as VERSION, room_backup
from .common import rpc_action


class PlayspacesActions:
    """FrameWork.rpc actions; see framework/rpc/__init__.py."""
    @rpc_action('playspace_status', 'playspace_save', 'playspace_room', 'playspace_use', 'playspace_edit',
                'playspace_remove', 'playspace_reorder', 'playspace_recenter', 'playspace_travel',
                'playspace_setup', 'playspace_options', which=('main',))
    async def _rpc_playspaces(self, action, arg, which):
        arg = arg if isinstance(arg, dict) else {}
        spaces = self.playspaces
        # Recenter, Travel Mode and SteamVR's room setup are the Command Bar's too, so they work with
        # the module off; the saved playspaces need it on.
        if action in ('playspace_save', 'playspace_room', 'playspace_use', 'playspace_edit', 'playspace_remove',
                      'playspace_reorder', 'playspace_options') and not spaces.enabled():
            raise ValueError('Playspaces is turned off')
        if action == 'playspace_status':
            return await spaces.status()
        if action == 'playspace_save':
            result = await spaces.save_new(arg.get('name'), arg.get('kind', 'room'), arg.get('travel'), arg.get('create_id'))
        elif action == 'playspace_room':
            result = await spaces.set_room(arg.get('id'))
        elif action == 'playspace_use':
            result = await spaces.use(arg.get('id'))
        elif action == 'playspace_recenter':
            result = await spaces.recenter()
        elif action == 'playspace_travel':
            if type(arg.get('enabled')) is not bool:
                raise ValueError('Invalid Travel Mode choice')
            await spaces.set_travel(arg['enabled'])
            result = await spaces.status()
        elif action == 'playspace_setup':
            result = await spaces.room_setup(arg.get('step'))
        else:
            # Settings only: these also work from the PC App while the Frame is away (pc_gui/offline.py).
            if action == 'playspace_edit':
                # The one in use takes a new Travel Mode at once.
                await spaces.edit_live(arg.get('id'), arg.get('changes'))
            elif action == 'playspace_remove':
                spaces.remove(arg.get('id'))
            elif action == 'playspace_options':
                spaces.set_options(arg.get('changes'))
            else:
                spaces.reorder(arg.get('ids'))
            result = await spaces.status()
        if action not in ('playspace_status', 'playspace_recenter', 'playspace_setup'):
            await self.sync_seated_bounds()  # a Seated playspace in use hides the boundary at once
        await self.publish()
        return result

    @rpc_action('rooms_status', 'rooms_export', 'rooms_export_done', 'rooms_restore', 'rooms_restore_cancel',
                which=('main',))
    async def _rpc_rooms(self, action, arg, which):
        """The PC App's room backup: export a tar it copies over SSH (then export_done), or restore one it
        copied into `incoming`, put in place on the next SteamVR restart."""
        arg = arg if isinstance(arg, dict) else {}
        if action == 'rooms_export':
            return await asyncio.to_thread(room_backup.export, VERSION)
        if action == 'rooms_export_done':
            await asyncio.to_thread(room_backup.remove_export, str(arg.get('path', '')))
        elif action == 'rooms_restore':
            if arg.get('confirm') is not True:
                raise ValueError('Restoring rooms replaces the Frame’s and needs confirmation')
            await asyncio.to_thread(room_backup.restore_from, arg.get('name'))
            await self.publish()
        elif action == 'rooms_restore_cancel':
            await asyncio.to_thread(room_backup.cancel)
            await self.publish()
        return await asyncio.to_thread(rooms_status)


def rooms_status():
    waiting = room_backup.pending()
    return {**room_backup.summary(), 'incoming': str(room_backup.incoming()),
            'pending': {'rooms': waiting.get('rooms', []), 'created_at': waiting.get('created_at')} if waiting else None,
            'last': room_backup.last()}
