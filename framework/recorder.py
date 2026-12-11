"""Capture → Recording: records what the wearer sees, with its sound, on the Frame.

The native panel reads SteamVR's composited view of the headset (native/overlay/capture.hpp),
converts it to NV12 on the GPU and writes the frames into a FIFO; ffmpeg passes them straight to the
Frame's hardware encoder (H.265 or H.264), with the Frame's sound (and the microphone, when chosen),
into a fragmented MP4 that stays playable even if the recording is cut off. Nothing converts frames on
the CPU, and every buffer on the way is bounded, so a long recording takes no more memory than a short
one; the file's pages are let go of as they reach the disk (`drop_written`), so the page cache does
not crowd out the memory SteamVR's video decoder needs while streaming. The file goes in the Recordings folder in FrameWork's
root folder (or the chosen one), and to the paired PC when Copy to PC is on
(framework/pc_copy.py).

SteamVR's view has every layer the wearer sees, so hiding a FrameWork surface from the recording
hides it from the wearer too while recording. Block Passthrough turns the room off for the length of
the recording and keeps it off: FrameWork's own passthrough actions are refused, SteamVR's are vetoed
(framework/steam_room_view.py RoomGuard), and should the room show anyway (SteamVR can force it), the
frames are black from the moment it appeared (the panel holds frames back briefly for that).
"""
import asyncio
import copy
import logging
import os
import shutil
import signal
import time
from pathlib import Path

from .steam_room_view import RoomGuard

LOG = logging.getLogger('framework')
WIDTH, HEIGHT = 1920, 1056  # the middle of SteamVR's view (~1925 × 1075 used); the encoder wants height % 32
QUALITIES = {'high': 30, 'medium': 18, 'low': 10}  # Mbit/s at 30 fps (60 fps gets half again)
CODECS = {'hevc': 'hevc_v4l2m2m', 'h264': 'h264_v4l2m2m'}
FRAME_RATES = (30, 60)
DEFAULTS = {'fps': 30, 'quality': 'high', 'codec': 'hevc', 'audio': True, 'microphone': False, 'to_pc': False,
            'block_passthrough': True, 'folder': ''}
# Hide while Recording (v1.1.3-beta.2 to beta.6) is gone: it hid the Panel, Bracers and Visor from the
# wearer too, and they are needed while recording. Saved settings with these keys still load; the
# keys are dropped (config.Store._load, change_recording).
RETIRED = ('hide_panel', 'hide_bracers', 'hide_visor')
MIN_FREE = 2 * 1024 ** 3      # to start
STOP_FREE = 1024 ** 3         # stops by itself below this
CHECK_SECONDS = 2
ROOM_SECONDS = 0.1   # Block Passthrough: how often it looks for the room
RETRY_OFF = 2        # and how often it asks SteamVR again to turn passthrough off
ROOM_SETTLE = 0.6    # the room fades out: the view goes in once it has been gone this long
HOLD_SECONDS = 0.4   # frames wait this long before the encoder, so a blank covers them too
TRIM_SECONDS = 1.0   # how often the recording's written pages leave the page cache
END_GRACE = 2.0      # ffmpeg ends by itself (-shortest) once the panel closes the FIFO; then it is asked


def drop_written(path):
    """Starts writing the recording's new pages to disk and drops the ones already written from the
    page cache: a recording writes gigabytes, and left cached they push free memory down until
    SteamVR's video decoder cannot get the buffers it needs (streams from the PC then fail)."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC)
    except OSError:
        return
    try:
        os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
    except OSError:
        pass
    finally:
        os.close(fd)


def recording_settings(capture):
    """modules.capture.recording with defaults filled in."""
    saved = (capture or {}).get('recording')
    return {**DEFAULTS, **(saved if isinstance(saved, dict) else {})}


# Capture's two parts, each with its own switch and tab: Recording and Screenshots. The module is on
# while either is.
PARTS = ('record', 'screenshots')


def capture_parts(capture):
    """{'record': bool, 'screenshots': bool}: which parts are on (both off with the module off)."""
    capture = capture if isinstance(capture, dict) else {}
    on = capture.get('enabled', True) is not False
    return {part: on and capture.get(part, True) is not False for part in PARTS}


def change_parts(capture, changes):
    """`capture` with parts switched (validated); the module is on while either part is."""
    if not isinstance(changes, dict) or not changes or set(changes) - set(PARTS) or \
            any(type(value) is not bool for value in changes.values()):
        raise ValueError('Choose Recording or Screenshots')
    out = copy.deepcopy(capture if isinstance(capture, dict) else {'enabled': True})
    parts = {**capture_parts(out), **changes} if out.get('enabled', True) is not False else \
        {**{part: False for part in PARTS}, **changes}
    out.update(parts)
    out['enabled'] = any(parts.values())
    validate_capture(out)
    return out


def validate_capture(capture):
    """Raises ValueError unless `capture` is a valid modules.capture value."""
    if not isinstance(capture, dict) or set(capture) - {'enabled', 'recording', *PARTS} or \
            any(type(capture.get(key, True)) is not bool for key in ('enabled', *PARTS)):
        raise ValueError('Invalid Capture settings')
    recording = capture.get('recording', {})
    if isinstance(recording, dict):
        recording = {key: value for key, value in recording.items() if key not in RETIRED}
    if not isinstance(recording, dict) or set(recording) - set(DEFAULTS):
        raise ValueError('Invalid recording settings')
    merged = {**DEFAULTS, **recording}
    if merged['fps'] not in FRAME_RATES or type(merged['fps']) is not int:
        raise ValueError('Choose 30 or 60 frames a second')
    if merged['quality'] not in QUALITIES:
        raise ValueError('Choose a recording quality')
    if merged['codec'] not in CODECS:
        raise ValueError('Choose H.265 or H.264')
    for name in ('audio', 'microphone', 'to_pc', 'block_passthrough'):
        if type(merged[name]) is not bool:
            raise ValueError('Invalid recording switch')
    folder = merged['folder']
    if (not isinstance(folder, str) or len(folder) > 512 or
            folder and (not folder.startswith(('~/', '/')) or any(part in ('.', '..') for part in folder.split('/')))):
        raise ValueError('Invalid recording folder')


def change_recording(capture, changes):
    """`capture` with `changes` made to its recording settings (validated; nothing changes when invalid)."""
    if not isinstance(changes, dict) or not changes or set(changes) - set(DEFAULTS):
        raise ValueError('Choose a recording setting to change')
    out = copy.deepcopy(capture if isinstance(capture, dict) else {'enabled': True})
    out['recording'] = {key: value for key, value in {**(out.get('recording') or {}), **changes}.items()
                        if key not in RETIRED}
    if isinstance(out['recording'].get('folder'), str):
        out['recording']['folder'] = out['recording']['folder'].strip().rstrip('/')
    validate_capture(out)
    return out


# BT.709, limited range: what the native panel's NV12 holds (capture_nv12.comp), and what players
# assume for HD video anyway.
COLOUR = ['-color_range', 'tv', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709']


def encoder_command(settings, fifo, target, ffmpeg='ffmpeg', source='nv12'):
    """ffmpeg's arguments: raw frames from `fifo` (and the sound) into `target`.

    `source`: the frames' format, 'nv12' (the encoder's own; nothing converts it) or 'rgba' (a native
    panel from before NV12, converted by ffmpeg on the CPU)."""
    fps = settings['fps']
    rate = QUALITIES[settings['quality']] * (1.5 if fps == 60 else 1)
    # Up to 8 frames wait inside ffmpeg (24 MB): should it fall behind, the native panel holds the
    # rest in its fixed ring, so memory never grows with the length of the recording.
    command = [ffmpeg, '-hide_banner', '-loglevel', 'warning', '-nostdin',
               '-f', 'rawvideo', '-pix_fmt', source, '-video_size', f'{WIDTH}x{HEIGHT}', '-framerate', str(fps),
               *(COLOUR if source == 'nv12' else []), '-thread_queue_size', '8', '-i', str(fifo)]
    sounds = []
    if settings['audio']:
        sounds.append('@DEFAULT_MONITOR@')  # what the Frame plays (the game's sound when streaming)
    if settings['microphone']:
        sounds.append('@DEFAULT_SOURCE@')
    for sound in sounds:
        command += ['-f', 'pulse', '-thread_queue_size', '1024', '-i', sound]
    command += ['-map', '0:v']
    if len(sounds) == 2:
        command += ['-filter_complex', '[1:a][2:a]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[a]',
                    '-map', '[a]']
    elif sounds:
        command += ['-map', '1:a']
    if source != 'nv12':
        command += ['-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=nv12']
    # The encoder's buffers are DMA memory, shared with the video decoder that streams from the PC:
    # 6 frames in and 8 packets out keep up at 60 fps (16 in by default, 48 MB).
    command += [*COLOUR, '-c:v', CODECS[settings['codec']], '-num_output_buffers', '6', '-num_capture_buffers', '8',
                '-b:v', f'{rate:g}M', '-g', str(fps * 2)]
    if settings['codec'] == 'hevc':
        command += ['-tag:v', 'hvc1']
    if sounds:
        # The sound (PulseAudio) never ends by itself: the file ends with the video, when the panel
        # closes the FIFO, and ffmpeg with it.
        command += ['-c:a', 'aac', '-b:a', '160k', '-shortest']
    # Fragmented: a recording cut off (power, a crash) still plays up to where it stopped. Not
    # empty_moov: the Frame's encoder gives its parameter sets (hvcC/avcC) only with the first frame,
    # and a header written before then leaves the file unreadable.
    command += ['-movflags', '+frag_keyframe+default_base_moof+write_colr', '-y', str(target)]
    return command


class Recorder:
    """One recording at a time; `app` is the FrameWork service."""

    def __init__(self, app):
        self.app = app
        self.process = None
        self.target = None
        self.fifo = None
        self.started = 0.0
        self.since = 0.0        # when the recording started (wall clock), for the pages' timers
        self.error = ''
        self.last = ''          # the last finished recording's name
        self.lock = asyncio.Lock()
        self.watcher = None
        self.blocked_room = None  # passthrough was on when recording started (and is put back)
        self.blanked = False      # black frames go in while the room may still show
        self.asked_off = 0.0
        self.room_gone = 0.0      # when the room was last seen gone (monotonic), 0 while it shows
        self.room_guard = None    # while the room is kept out (Block Passthrough)
        self.native_error = ''
        self.stopping = False   # Stop pressed: the file is being finished
        self.stopper = None

    def settings(self):
        return recording_settings(self.app.store.state['modules'].get('capture'))

    def folder(self):
        """Where recordings are saved (~/ form): the chosen folder, or Recordings in FrameWork's root."""
        chosen = self.settings()['folder']
        return chosen or self.app.content_root() + '/Recordings'

    def recording(self):
        return self.process is not None

    def status(self):
        # Stopping already reads as stopped, so the buttons change the moment Stop is pressed.
        return {'recording': self.recording() and not self.stopping, 'stopping': self.stopping,
                'seconds': int(time.monotonic() - self.started) if self.recording() else 0,
                'since': self.since if self.recording() else 0,
                'file': self.target.name if self.target and self.recording() else '', 'last': self.last,
                'error': self.error, 'folder': self.folder()}

    async def toggle(self):
        if self.stopping:  # already finishing this one
            return self.target.name
        return self.request_stop() if self.recording() else await self.start()

    async def start(self):
        async with self.lock:
            if self.recording():
                return self.target.name
            if not capture_parts(self.app.store.state['modules'].get('capture'))['record']:
                raise ValueError('Recording is switched off in Capture')
            ffmpeg = shutil.which('ffmpeg')
            if not ffmpeg:
                raise ValueError('ffmpeg is missing on the Frame')
            settings = self.settings()
            folder = Path(os.path.expanduser(self.folder()))
            await asyncio.to_thread(folder.mkdir, 0o755, True, True)
            if (await asyncio.to_thread(shutil.disk_usage, folder)).free < MIN_FREE:
                raise ValueError('Less than 2 GB free on the Frame')
            self.target = folder / time.strftime('FrameWork_%Y%m%d_%H%M%S.mp4')
            runtime = Path(os.environ.get('XDG_RUNTIME_DIR') or '/tmp')
            self.fifo = runtime / f'framework-capture-{os.getpid()}.rgba'
            try:
                self.fifo.unlink()
            except FileNotFoundError:
                pass
            os.mkfifo(self.fifo, 0o600)
            self.error = self.native_error = ''
            source = 'nv12' if 'nv12' in getattr(self.app.overlay, 'capture_formats', ()) else 'rgba'
            self.process = await asyncio.create_subprocess_exec(
                *encoder_command(settings, self.fifo, self.target, ffmpeg, source), stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE)
            self.started, self.since = time.monotonic(), time.time()
            try:
                await self._cover(settings)
                await self.app.overlay.send({'type': 'capture_start', 'fifo': str(self.fifo), 'fps': settings['fps'],
                                             'width': WIDTH, 'height': HEIGHT, 'blank': self.blanked, 'format': source,
                                             'delay': round(settings['fps'] * HOLD_SECONDS) if self.room_guard else 0})
            except Exception:
                await self._finish('FrameWork could not start recording')
                raise
            self.watcher = asyncio.create_task(self._watch(settings))
            LOG.info('Recording to %s', self.target)
            self.app.recording_changed()
            return self.target.name

    def blocks_room(self):
        """Whether passthrough is kept off now (a recording with Block Passthrough on)."""
        return self.room_guard is not None

    async def _cover(self, settings):
        """Keeps the room out of the recording when Block Passthrough is on."""
        self.blocked_room = None
        self.blanked = False
        if settings['block_passthrough']:
            await self._guard_room(running=False)

    async def _guard_room(self, running):
        """SteamVR's "on" vetoed, the room turned off, and black frames until it has gone (none when
        it was not there to begin with). `running`: the panel is recording already."""
        self.room_guard = RoomGuard()
        self.room_gone, self.asked_off = 0.0, 0.0
        if await self._room_shows() is False:
            self.room_gone = time.monotonic() - ROOM_SETTLE
            return
        if running:
            await self._blank(True)
        else:
            self.blanked = True
            LOG.info('Recording: the room shows, black frames until it is gone')
        await self._keep_room_out()

    async def _unguard_room(self):
        guard, self.room_guard = self.room_guard, None
        if guard is not None:
            await guard.release()

    async def _blank(self, on):
        if on == self.blanked:
            return
        self.blanked = on
        await self.app.overlay.send({'type': 'capture_blank', 'on': on})
        LOG.info('Recording: %s', 'the room shows, black frames go in' if on else 'the room is gone, the view goes in')

    async def _room_shows(self):
        """True, False, or None when neither SteamVR's UI nor Controls can say."""
        state = await self.room_guard.look() if self.room_guard else None
        if state is not None:
            return state['showing']
        try:
            return await self.app.controls.room_view_now()
        except (OSError, ConnectionError, TimeoutError, ValueError):
            return None

    async def _keep_room_out(self):
        """Black frames whenever the room shows (or nothing can say), passthrough asked off again, and
        the view back only once the room has been gone a moment (it fades out)."""
        room = await self._room_shows()
        now = time.monotonic()
        if room is False:
            self.room_gone = self.room_gone or now
            if now - self.room_gone >= ROOM_SETTLE:
                await self._blank(False)
            return
        self.room_gone = 0.0
        await self._blank(True)
        if room and now - self.asked_off >= RETRY_OFF:
            self.blocked_room = True
            self.asked_off = now
            try:
                await self.app.controls.passthrough(False)
            except (OSError, ConnectionError, TimeoutError, ValueError) as exc:
                LOG.debug('Recording: passthrough off: %s', exc)

    async def _uncover(self):
        self.blanked = False
        await self._unguard_room()
        if self.blocked_room:
            self.blocked_room = None
            try:
                await self.app.controls.passthrough(True)
            except (OSError, ConnectionError, TimeoutError, ValueError) as exc:
                LOG.warning('Recording: passthrough not put back: %s', exc)

    async def _watch(self, settings):
        """Keeps the room out (Block Passthrough, switched on or off as it runs) and stops when the
        disk fills or the encoder ends by itself."""
        process = self.process
        checked = trimmed = time.monotonic()
        while self.process is process:
            try:
                await asyncio.wait_for(asyncio.shield(process.wait()),
                                       ROOM_SECONDS if self.room_guard else CHECK_SECONDS / 4)
            except TimeoutError:
                pass
            if self.process is not process or self.stopping:
                return
            if process.returncode is not None:
                await self.stop(self.native_error or 'The recording stopped by itself')
                return
            try:
                block = self.settings()['block_passthrough']
                if block and not self.room_guard:
                    await self._guard_room(running=True)
                elif not block and self.room_guard:
                    await self._unguard_room()
                    await self._blank(False)
                elif block:
                    await self._keep_room_out()
                if time.monotonic() - trimmed >= TRIM_SECONDS:
                    trimmed = time.monotonic()
                    await asyncio.to_thread(drop_written, self.target)
                if time.monotonic() - checked < CHECK_SECONDS:
                    continue
                checked = time.monotonic()
                if (await asyncio.to_thread(shutil.disk_usage, self.target.parent)).free < STOP_FREE:
                    await self.stop('Stopped: the Frame is almost full')
                    return
            except (OSError, ConnectionError, TimeoutError, ValueError, RuntimeError) as exc:
                LOG.debug('Recording check: %s', exc)

    def native_state(self, message):
        """The native panel's report (capture_state): an error ends the recording."""
        if not message.get('running') and self.recording():
            self.native_error = str(message.get('error') or '')[:160]
            if self.native_error:
                LOG.warning('Recording: %s', self.native_error)

    async def stop(self, reason=''):
        if not self.recording():
            return self.last
        # Reads as stopped straight away (status()); the file is finished under the lock.
        if not self.stopping:
            self.stopping = True
            self.app.recording_changed()
        async with self.lock:
            try:
                if self.recording():
                    await self._finish(reason)
            finally:
                self.stopping = False
        self.app.recording_changed()
        return self.last

    def request_stop(self):
        """Stop pressed (a button, the Bracer, a binding): answers at once, finishes in the background."""
        if self.recording() and not self.stopping:
            self.stopping = True
            self.app.recording_changed()
            self.stopper = asyncio.get_running_loop().create_task(self.stop())
        return self.target.name if self.target else self.last

    async def _finish(self, reason=''):
        process, target = self.process, self.target
        try:
            await self.app.overlay.send({'type': 'capture_stop'})
        except (OSError, ConnectionError, RuntimeError) as exc:
            LOG.debug('Recording: stop not sent: %s', exc)
        # The panel closing its end of the FIFO ends the video, and ffmpeg (-shortest) with it; should
        # it not, it is asked to finish (SIGINT writes the file's end), and at last stopped.
        stderr = b''
        communicate = asyncio.ensure_future(process.communicate())
        try:
            _out, stderr = await asyncio.wait_for(asyncio.shield(communicate), END_GRACE)
        except TimeoutError:
            if process.returncode is None:
                process.send_signal(signal.SIGINT)
            try:
                _out, stderr = await asyncio.wait_for(asyncio.shield(communicate), 10)
            except TimeoutError:
                process.kill()
                _out, stderr = await communicate
        self.process = None
        if self.watcher and self.watcher is not asyncio.current_task():
            self.watcher.cancel()
        self.watcher = None
        try:
            self.fifo.unlink()
        except (FileNotFoundError, AttributeError):
            pass
        await self._uncover()
        if target:
            await asyncio.to_thread(drop_written, target)
        size = target.stat().st_size if target and target.exists() else 0
        if size > 0:
            self.last = target.name
            self.app.recording_saved(target)
        elif target and target.exists():
            target.unlink()
        detail = (stderr or b'').decode('utf-8', 'replace').strip().splitlines()[-1:] if process.returncode else []
        self.error = reason if reason and not size else reason or (detail[0][:160] if detail and not size else '')
        LOG.info('Recording stopped (%s, %d MB)%s', target.name if target else '-', size // 1024 ** 2,
                 ': ' + self.error if self.error else '')
        self.app.recording_changed()
