"""Settings → PC App: pairing, startup, folders and backups; and Monitors' PC setup."""
import desktop_layout
import hostos
import screensctl
import threading
from datetime import datetime
from PySide6.QtCore import QObject, QSignalBlocker, Qt, Signal
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (QFileDialog, QKeySequenceEdit, QGridLayout, QLabel, QLineEdit,
                               QMessageBox, QPushButton, QVBoxLayout, QWidget)
from pathlib import Path
from . import common
from .common import (MAX_ROOMS_BYTES, SETTINGS_FRAMEWORK, SETTINGS_PC, STREAM_RATE, backup_has_rooms, backup_rooms,
                     pairing_summary, pc_display, read_backup, streaming_from_this_pc, write_backup)
from .transfer import Transfer, TransferTask
from .widgets import NavigationPages, SettingsGroup, ThemedSwitch, row, setting_row


class Results(QObject):
    """A blocking step run in a thread; `done(value, error)` back in the window's thread."""
    landed = Signal(object, object, object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.landed.connect(lambda done, value, error: done(value, error), Qt.ConnectionType.QueuedConnection)

    def run(self, step, done):
        def work():
            try:
                value, error = step(), None
            except (OSError, ValueError) as exc:
                value, error = None, str(exc)[:250] or type(exc).__name__
            try:
                self.landed.emit(done, value, error)
            except RuntimeError:
                pass  # the window is gone
        threading.Thread(target=work, daemon=True).start()


class CompanionMixin:
    def _set_keyboard_enabled(self, enabled):
        self.keyboard_switch.begin_change(enabled)
        def done(data, error):
            self.keyboard_switch.finish_change(not enabled if error else enabled)
            if error:
                self._service_error(error)
            else:
                self.show_keyboard(data)
        self.companion('POST', '/keyboard/settings', {'enabled': enabled}, done)

    def _set_keyboard_keep(self, keep):
        self.keyboard_keep.begin_change(keep)
        def done(data, error):
            self.keyboard_keep.finish_change(not keep if error else keep)
            if error:
                self._service_error(error)
            else:
                self.show_keyboard(data)
        self.companion('POST', '/keyboard/settings', {'keep': keep}, done)

    def _set_keyboard_hotkey(self):
        text = self.keyboard_hotkey.keySequence().toString(QKeySequence.SequenceFormat.PortableText)
        if not text or text == self.keyboard_hotkey.property('saved'):
            return
        def done(data, error):
            if error:
                self._service_error(error)
                self.keyboard_hotkey.setKeySequence(QKeySequence(self.keyboard_hotkey.property('saved') or ''))
            else:
                self.show_keyboard(data)
        self.companion('POST', '/keyboard/settings', {'hotkey': text}, done)

    def show_keyboard(self, keyboard):
        """The Keyboard to Frame settings as the companion reports them."""
        if not isinstance(keyboard, dict) or not hasattr(self, 'keyboard_switch'):
            return
        available = keyboard.get('available') is True
        self.keyboard_switch.setEnabled(available)
        self.keyboard_hotkey.setEnabled(available and keyboard.get('enabled') is True)
        self.keyboard_keep.setEnabled(available and keyboard.get('enabled') is True)
        for switch, name in ((self.keyboard_switch, 'enabled'), (self.keyboard_keep, 'keep')):
            if not switch.change_pending:
                with QSignalBlocker(switch):
                    switch.setChecked(keyboard.get(name) is True)
        hotkey = str(keyboard.get('hotkey') or '')
        self.keyboard_hotkey.setProperty('saved', hotkey)
        if not self.keyboard_hotkey.hasFocus():
            with QSignalBlocker(self.keyboard_hotkey):
                self.keyboard_hotkey.setKeySequence(QKeySequence(hotkey))
        if not available or not keyboard.get('enabled'):
            note = keyboard.get('reason') or 'Off: the Frame cannot take this keyboard.'
        elif keyboard.get('on') and not keyboard.get('listening'):
            note = f'This keyboard is kept for the Frame while it is away. Press {hotkey} to take it back.'
        elif keyboard.get('on'):
            note = f'This keyboard is typing on the Frame. Press {hotkey} to take it back.'
        else:
            note = ('While the Frame streams from this PC, the PC Keyboard action (Controls: an aux press or a '
                    'button combination, or a Bracer button) lets this keyboard type on the Frame.' +
                    (f" ({keyboard['reason']})" if keyboard.get('reason') and keyboard.get('listening') else ''))
        self.keyboard_note.setText(note)

    """Part of the PC app's Window (framework_gui.py)."""

    def _set_close_to_tray(self, on):
        self.close_to_tray = bool(on)
        self._save_settings()

    def _refresh_login_start(self):
        enabled = hostos.pc_gui_login_enabled()
        with QSignalBlocker(self.start_on_login_switch):
            self.start_on_login_switch.setChecked(enabled is True)
        self.start_on_login_switch.setEnabled(enabled is not None)

    def _set_start_on_login(self, enabled):
        switch = self.start_on_login_switch
        switch.begin_change(enabled)

        def done(_output):
            switch.finish_change(enabled)
            self.login_start_note.setText('Start the app when you sign in to this PC.')

        def failed(_error):
            switch.finish_change(not enabled)
            self._refresh_login_start()
            self.login_start_note.setText('Could not change startup.' + ('' if hostos.WINDOWS else
                                          ' Check that the desktop user service is available.'))
            return True

        if hostos.WINDOWS:
            try:
                hostos.set_login_start(enabled)
            except (OSError, RuntimeError):
                failed(None)
            else:
                done('')
            return
        self._run_utility('systemctl', ['--user', 'enable' if enabled else 'disable', hostos.PC_GUI_UNIT],
                          done, timeout=5000, on_error=failed)

    def _set_start_minimized(self, enabled):
        self.start_minimized = enabled
        self._save_settings()

    def _settings(self):
        # Its two tabs are on the navigation rail's second row (Window._navigation_rail).
        self.settings_tabs = NavigationPages()
        self.settings_surface = QWidget()
        if (self.settings_tabs.addTab(self.settings_surface, 'General') != SETTINGS_FRAMEWORK or
                self.settings_tabs.addTab(self._pc_settings(), 'PC App') != SETTINGS_PC):
            raise RuntimeError('Settings tabs are out of order')
        self.settings_tabs.currentChanged.connect(lambda _index: self._activate_shared_page())
        return self.settings_tabs

    def _settings_column(self):
        """A scroll page of cards that fill its width, as Tweaks' and Settings → General's do."""
        page, outer = self._scroll_page()
        column = QWidget()
        layout = QVBoxLayout(column)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(20)
        outer.addWidget(column)
        # The spare height goes below the cards (stretch 1), never into their rows: Qt otherwise
        # gives it to the column, whose word-wrapped hints ask for more than they need.
        outer.addStretch(1)
        return page, layout

    def _pc_settings(self):
        page, layout = self._settings_column()
        group = SettingsGroup('Frame Connection')
        self.host_edit = QLineEdit(self.frame_host)
        self.host_edit.setPlaceholderText('steamos@frame')
        self.host_edit.setFixedWidth(240)
        self.host_edit.setAccessibleName('Frame address')
        save = QPushButton('Save')
        save.setToolTip('Save the Frame address')
        save.setAccessibleName('Save Frame address')
        save.clicked.connect(self.save_host)
        connect = QPushButton('Connect…')
        connect.setToolTip('Find a Frame and connect this PC to it')
        connect.clicked.connect(self.show_connect)
        group.add(setting_row('Frame Address', 'The SSH address this PC reaches the Frame at.', self.host_edit, save, connect))
        renew = QPushButton('Pair Again')
        renew.setToolTip('Make a new pairing token and certificate; the old pairing stops working')
        renew.clicked.connect(self.renew_pairing)
        self.pairing_label = QLabel(pairing_summary(), objectName='rowHint')
        self.pairing_label.setWordWrap(True)
        group.add(setting_row('Pairing', self.pairing_label, renew))
        setup = QPushButton('Open Setup Guide')
        setup.clicked.connect(self.setup_guide.open)
        group.add(setting_row('Setup Guide', 'Walk through the Panel, Command Bar, Bracers, Visor and Monitors.', setup))
        layout.addWidget(group)

        group = SettingsGroup('This App')
        if not hostos.WINDOWS or hostos.login_start_available():
            self.start_on_login_switch = ThemedSwitch('', progress=True)
            self.start_on_login_switch.setAccessibleName('Start on Login')
            self.start_on_login_switch.toggled.connect(self._set_start_on_login)
            self.login_start_note = QLabel('Start the app when you sign in to this PC.', objectName='rowHint')
            self.login_start_note.setWordWrap(True)
            group.add(setting_row('Start on Login', self.login_start_note, self.start_on_login_switch))
            self._refresh_login_start()
            self.start_minimized_switch = ThemedSwitch('')
            self.start_minimized_switch.setAccessibleName('Start Minimized')
            self.start_minimized_switch.setChecked(self.start_minimized)
            self.start_minimized_switch.toggled.connect(self._set_start_minimized)
            group.add(setting_row('Start Minimized', 'Start in the tray at login, or minimize the window if there is no tray.',
                                  self.start_minimized_switch))
        self.close_to_tray_switch = ThemedSwitch('')  # the row already names it
        self.close_to_tray_switch.setAccessibleName('Keep running in the tray')
        self.close_to_tray_switch.setChecked(self.close_to_tray)
        self.close_to_tray_switch.toggled.connect(self._set_close_to_tray)
        group.add(setting_row('Keep Running in the Tray',
                              'Closing the window leaves FrameWork PC in the system tray. Off: closing the window '
                              'quits it (the PC companion service keeps running).', self.close_to_tray_switch))
        layout.addWidget(group)

        # Keyboard to Frame: switched from the headset (Controls or a Bracer button) while it streams from here;
        # the hotkey on this keyboard gives it back.
        group = SettingsGroup('Keyboard to Frame')
        self.keyboard_switch = ThemedSwitch('', progress=True)
        self.keyboard_switch.setAccessibleName('Keyboard to Frame')
        self.keyboard_switch.toggled.connect(self._set_keyboard_enabled)
        self.keyboard_note = QLabel('', objectName='rowHint')
        self.keyboard_note.setWordWrap(True)
        group.add(setting_row('Keyboard to Frame', self.keyboard_note, self.keyboard_switch))
        self.keyboard_keep = ThemedSwitch('', progress=True)
        self.keyboard_keep.setAccessibleName('Keep on Frame')
        self.keyboard_keep.toggled.connect(self._set_keyboard_keep)
        group.add(setting_row('Keep on Frame', 'Stays with the Frame when the headset sleeps or the stream pauses, '
                              'until you give it back. Off: it comes back to the PC after a few seconds.',
                              self.keyboard_keep))
        self.keyboard_hotkey = QKeySequenceEdit()
        self.keyboard_hotkey.setAccessibleName('Keyboard to Frame hotkey')
        self.keyboard_hotkey.setMaximumSequenceLength(1)
        self.keyboard_hotkey.editingFinished.connect(self._set_keyboard_hotkey)
        group.add(setting_row('Give-Back Hotkey', 'Takes the keyboard back from the Frame: Ctrl, Alt or Meta with a '
                              'letter, digit or F-key.', self.keyboard_hotkey))
        self.keyboard_group = group
        layout.addWidget(group)

        group = SettingsGroup('Folders', 'Applied to both devices')
        self.content_folder_edits = {'pc': {}, 'frame': {}}
        for side, heading, folders in (('pc', 'This PC', self.pc_content_folders),
                                       ('frame', 'Frame', self.frame_content_folders)):
            root = QLineEdit(pc_display(self.pc_content_root) if side == 'pc' else self.frame_content_root)
            root.setAccessibleName(heading + ' root folder')
            root.setMinimumWidth(340)
            root.returnPressed.connect(self.save_content_folders)
            self.content_folder_edits[side]['root'] = root
            group.add(setting_row(heading + ' Root', 'Transfer, Logs, Boot Videos, Splash Images, Screenshots and Recordings are kept inside it.'
                                  if side == 'pc' else 'On the Frame, under its home folder (~/).', root))
            # Where each kind of content goes, read from the root (the transfer folder can differ).
            grid = QGridLayout()
            grid.setHorizontalSpacing(14)
            grid.setVerticalSpacing(4)
            grid.setColumnStretch(1, 1)
            for number, (kind, label) in enumerate((('transfer', 'Transfer'), ('logs', 'Logs'),
                                                     ('boot_videos', 'Boot Videos'),
                                                     ('splash_images', 'Splash Images'),
                                                     ('screenshots', 'Screenshots'),
                                                     ('recordings', 'Recordings'))):
                path = QLabel(pc_display(folders[kind]) if side == 'pc' else folders[kind], objectName='folderPath')
                path.setAccessibleName(heading + ' ' + label + ' folder')
                path.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                self.content_folder_edits[side][kind] = path
                grid.addWidget(QLabel(label, objectName='rowHint'), number, 0)
                grid.addWidget(path, number, 1)
            grid.setContentsMargins(16, 0, 16, 12)
            group.rows.addLayout(grid)
            root.textChanged.connect(lambda value, target=side: self._update_content_folder_fields(target, value))
        save_folders = self._symbol_button('save', 'Save folders', self.save_content_folders, octagon=True)
        actions = row()
        actions.addStretch()
        actions.addWidget(save_folders)
        group.add_block(actions)
        layout.addWidget(group)

        group = SettingsGroup('Backup')
        save_backup = QPushButton('Back Up Configuration')
        save_backup.setObjectName('primary')
        save_backup.clicked.connect(self.backup_configuration)
        restore_backup = QPushButton('Restore Backup…')
        restore_backup.clicked.connect(self.restore_configuration)
        group.add(setting_row('Configuration', 'The Frame app and PC App settings and the Frame’s rooms in one file '
                              'under Backups in the PC root. Pairing tokens are not included.', save_backup, restore_backup))
        layout.addWidget(group)

        group = SettingsGroup('Compatibility')
        conflicts = QPushButton('Check Conflicts')
        conflicts.clicked.connect(self.check_conflicts)
        # Other Frame tools that would fight FrameWork over the dashboard or the fan.
        self.conflicts_label = QLabel('Checking for conflicts…', objectName='rowHint')
        self.conflicts_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        group.add(setting_row('Conflicting Tools', self.conflicts_label, conflicts))
        layout.addWidget(group)
        return page

    # Systems → Monitors' setup group, on the shared page (12-monitors.js) through FrameBridge:
    # this PC's capture service, SteamVR startup and default frame rate. Answered here, so they
    # work while the Frame is away or not streaming.
    MONITOR_RATES = (15, 30, 45, 60, 72, 90, 120, 144)

    def monitor_setup(self, action, arg, reply):
        """`pc_monitors_status`, or `pc_monitors_set` with one of service, autostart or default_fps."""
        def status(note=''):
            def done(service, error):
                startup = (service or {}).get('autostart') or self._monitor_autostart(note)
                reply({'service': {'error': error} if error else service, 'autostart': startup,
                       'default_fps': screensctl.read_config()['fps']}, None)
            self.companion('GET', '/screens/service', None, done)

        try:
            if action == 'pc_monitors_status':
                return status()
            if not isinstance(arg, dict) or len(arg) != 1:
                raise ValueError('Invalid monitor setup change')
            (name, value), = arg.items()
            if name in ('service', 'autostart') and type(value) is bool:
                path = '/screens/service' if name == 'service' else '/screens/startup'
                body = {'enabled': value}
            elif name == 'default_fps' and value in self.MONITOR_RATES and type(value) is int:
                path, body = '/screens/control', {'action': 'set', 'settings': {'fps': value}}
            else:
                raise ValueError('Invalid monitor setup change')
            self.companion('POST', path, body, lambda _data, error: reply(None, error) if error else status())
        except (OSError, ValueError) as exc:
            reply(None, str(exc)[:250])

    def desktop_arrangement(self, action, arg, reply):
        """`pc_desktop_layout`, or `pc_desktop_arrange` with {'displays': [{id, x, y}, …]}: the PC's
        display arrangement (desktop_layout.py), read and changed off the window's thread."""
        if not hasattr(self, '_layout_steps'):
            self._layout_steps = Results(self)
        step = desktop_layout.read if action == 'pc_desktop_layout' else lambda: desktop_layout.arrange(arg)
        self._layout_steps.run(step, reply)

    def _monitor_autostart(self, note=''):
        """Whether SteamVR starts Monitors: {available, enabled, note}."""
        installed = screensctl.helper_binary(common.HERE).is_file()
        try:
            enabled = installed and screensctl.autostart_enabled(common.HERE, screensctl.steam_config())
        except (OSError, ValueError):
            enabled, note = False, note or 'Could not read SteamVR’s Monitors startup setting.'
        return {'available': installed, 'enabled': enabled, 'note': note or (
            'Launch Monitors with SteamVR. Close SteamVR before changing this.' if installed else
            'Install the Monitors helper to use this setting.')}

    def backup_configuration(self):
        """One zip with the Frame's settings and rooms (when reachable) and this app's settings. The
        rooms (tracking map, homes, boundaries: framework/room_backup.py) come over SSH as a tar the
        Frame makes for it; a Frame without them (or an older FrameWork) is backed up without."""
        folder = Path(self.pc_content_root) / 'Backups'
        steps = self._results('_backup_steps')

        def write(frame_bundle, rooms=None, note=''):
            def done(target, error):
                if rooms is not None:
                    Path(rooms).unlink(missing_ok=True)
                if error:
                    self.message.setText('Could not save the backup: ' + error[:160])
                    return
                self.message.setText('Backup saved: ' + str(target) + (
                    note if frame_bundle is not None else ' (PC settings only; the Frame was unreachable)'))
            self.message.setText('Saving the backup…')
            steps.run(lambda: write_backup(folder, frame_bundle, rooms=rooms), done)

        def with_rooms(frame_bundle):
            if frame_bundle is None:
                return write(None)

            def copy(value):
                remote = value.get('path') if isinstance(value, dict) else None
                if not isinstance(remote, str) or not remote.startswith('/'):
                    return write(frame_bundle, note=' (without the rooms)')
                count = len(value.get('rooms') or [])
                try:
                    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
                except OSError as exc:
                    self.message.setText('Could not save the backup: ' + str(exc)[:160])
                    return
                local = folder / ('.incoming-' + Path(remote).name)
                self.message.setText('Copying the Frame’s rooms…')

                def ended(problem):
                    self._frame_rpc('rooms_export_done', {'path': remote}, None, lambda _exc: None)
                    if problem:
                        local.unlink(missing_ok=True)
                        write(frame_bundle, note=' (without the rooms: ' + problem[:80] + ')')
                    else:
                        write(frame_bundle, local, f' (with {count} room{"" if count == 1 else "s"})')
                self._transfer(False, local, remote, ended)
            self.message.setText('Collecting the Frame’s rooms…')
            self._frame_rpc('rooms_export', {}, copy, lambda exc: write(frame_bundle, note=(
                ' (without the rooms: ' + str(exc)[:80] + ')')))

        self._save_settings()
        self.message.setText('Collecting settings…')
        self._frame_rpc('backup_export', {}, lambda value: with_rooms(value if isinstance(value, dict) else None),
                        lambda _exc: with_rooms(None))

    def _results(self, name):
        if not hasattr(self, name):
            setattr(self, name, Results(self))
        return getattr(self, name)

    def _transfer(self, to_frame, local, remote, ended):
        """One copy to or from the Frame over SSH (pc_gui/transfer.py); `ended(problem)`, '' once in place."""
        rate = STREAM_RATE if streaming_from_this_pc() else 0
        task = TransferTask(Transfer(self.frame_host, to_frame, local, remote, rate, max_size=MAX_ROOMS_BYTES), self)

        def finished(problem):
            task.deleteLater()
            ended(problem)
        task.ended.connect(finished)
        task.start()

    def _restore_rooms(self, chosen, done):
        """Sends a backup's rooms to the Frame, staged there until SteamVR next stops; `done(note)`."""
        folder = Path(self.pc_content_root) / 'Backups'
        local = folder / '.outgoing-rooms.tar'

        def upload(status, _error=None):
            incoming = status.get('incoming') if isinstance(status, dict) else None
            if not isinstance(incoming, str) or not incoming.startswith('/'):
                return done(' The rooms were not restored: the Frame did not say where to put them.')
            name = datetime.now().strftime('FrameWork-rooms-%Y%m%d-%H%M%S.tar')

            def sent(problem):
                local.unlink(missing_ok=True)
                if problem:
                    return done(' The rooms were not restored (' + problem[:80] + ').')
                self._frame_rpc('rooms_restore', {'name': name, 'confirm': True},
                                lambda _value: done(' The rooms come back the next time SteamVR restarts on the Frame.'),
                                lambda exc: done(' The rooms were not restored (' + str(exc)[:80] + ').'))
            self._transfer(True, local, incoming + '/' + name, sent)

        def extracted(found, error):
            if error or not found:
                local.unlink(missing_ok=True)
                return done(' The rooms were not restored (' + (error or 'none in the backup')[:80] + ').')
            self._frame_rpc('rooms_status', {}, upload,
                            lambda exc: (local.unlink(missing_ok=True),
                                         done(' The rooms were not restored (' + str(exc)[:80] + ').')))
        self._results('_backup_steps').run(lambda: backup_rooms(chosen, local), extracted)

    def restore_configuration(self):
        start = Path(self.pc_content_root) / 'Backups'
        chosen, _filter = QFileDialog.getOpenFileName(self, 'Restore FrameWork Backup',
                                                      str(start if start.is_dir() else Path.home()),
                                                      'FrameWork backups (FrameWork-backup-*.zip)')
        if chosen:
            self._restore_from(chosen)

    def _ask(self, title, text):
        return QMessageBox.question(self, title, text) == QMessageBox.StandardButton.Yes

    def _restore_from(self, chosen):
        """Restores a backup in steps that can be undone: the current settings of both devices are
        saved first (a "before-restore" backup), the Frame is restored, and only then the PC's files.
        If the PC's files can't be written, the Frame gets its earlier settings back. The Frame's rooms go
        last, once the settings are in place; the Frame keeps the rooms they replace itself."""
        try:
            frame_bundle, pc_files = read_backup(chosen)
        except (OSError, ValueError) as exc:
            self.message.setText('Could not read the backup: ' + str(exc)[:160])
            return
        rooms = backup_has_rooms(chosen)
        parts = (['PC App settings'] if pc_files else []) + (['Frame settings'] if frame_bundle else []) + \
            (['Frame’s rooms (tracking map, homes and boundaries)'] if rooms else [])
        if not parts:
            self.message.setText('The backup holds no settings.')
            return
        if not self._ask('Restore Backup', 'Replace the current ' + ' and '.join(parts) + ' with this backup?\n\n' +
                         Path(chosen).name + '\n\nThe current settings are saved to Backups first.' +
                         ('\nThe Frame keeps the rooms it replaces, and puts these in place the next time SteamVR '
                          'restarts.' if rooms else '')):
            return
        self._save_settings()
        restart = ' Restart FrameWork PC to apply the PC settings.' if pc_files else ''

        def finish(text):
            """The settings are restored: the rooms go last, staged on the Frame."""
            if not rooms:
                self.message.setText(text)
                return
            self.message.setText((text + ' Sending the rooms…').strip())
            self._restore_rooms(chosen, lambda note: self.message.setText((text + note).strip()))

        def apply_pc():
            if not pc_files:
                return None
            try:
                common.replace_pc_files(pc_files)
            except OSError as exc:
                return exc
            # Keep the restored file: this window must not write its own layout over it on exit.
            self._settings_restored = True
            return None

        def saved_first(current_frame):
            try:
                saved = write_backup(Path(self.pc_content_root) / 'Backups', current_frame, '-before-restore')
            except OSError as exc:
                self.message.setText('Nothing was restored: the current settings could not be saved first: ' +
                                     str(exc)[:140])
                return
            kept = ' The settings replaced are in ' + saved.name + '.'
            if not frame_bundle:
                failed = apply_pc()
                if failed:
                    self.message.setText('Could not restore PC settings: ' + str(failed)[:140])
                else:
                    finish('PC settings restored.' + restart + kept if pc_files else '')
                return

            def frame_restored(value):
                if isinstance(value, dict) and 'config' in value:
                    self.frame_config = value['config']
                    self._theme_from_state(value)
                failed = apply_pc()
                if failed is None:
                    finish('Frame settings restored.' + (' PC settings restored.' if pc_files else '') + restart + kept)
                    return
                note = 'Could not write the PC settings (' + str(failed)[:100] + ')'
                if current_frame is None:
                    self.message.setText(note + '; the Frame settings were restored.' + kept)
                    return
                def put_back(value):
                    if isinstance(value, dict) and 'config' in value:
                        self.frame_config = value['config']
                        self._theme_from_state(value)
                    self.message.setText(note + ', so the Frame settings were put back. Nothing changed.')
                self._frame_rpc('backup_restore', {'bundle': current_frame, 'confirm': True}, put_back,
                                lambda exc: self.message.setText(note + ', and putting the Frame settings back failed: ' +
                                                                 str(exc)[:80] + '.' + kept))

            def frame_failed(exc):
                reason = str(exc)[:120]
                if pc_files and self._ask('Restore Backup', 'The Frame settings could not be restored (' + reason +
                                          ').\n\nRestore the PC App settings only?'):
                    failed = apply_pc()
                    self.message.setText('Could not restore PC settings: ' + str(failed)[:140] if failed else
                                         'PC settings restored; the Frame settings were not.' + restart + kept)
                else:
                    self.message.setText('Nothing was restored: the Frame settings could not be restored (' +
                                         reason + ').')

            self._frame_rpc('backup_restore', {'bundle': frame_bundle, 'confirm': True}, frame_restored, frame_failed)

        self.message.setText('Saving the current settings first…')
        self._frame_rpc('backup_export', {}, lambda value: saved_first(value if isinstance(value, dict) else None),
                        lambda _exc: saved_first(None))
