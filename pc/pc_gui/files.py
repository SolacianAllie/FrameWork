"""The Utilities tab: clipboard, content folders, the file browser and transfers."""
import io
import os
import posixpath
import subprocess
import zipfile
import hostos
from PySide6.QtCore import QTimer, QUrl, Qt
from PySide6.QtGui import QDesktopServices, QPainterPath, QRegion
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QDialog, QFileDialog, QFrame, QHBoxLayout,
                               QInputDialog, QLabel, QLineEdit, QMenu, QMessageBox, QPushButton, QTreeWidget,
                               QTreeWidgetItem, QVBoxLayout, QWidget)
from datetime import datetime
from pathlib import Path
from desktop_utilities import DEFAULT_CONTENT_ROOT, DEFAULT_TRANSFER_FOLDER, content_folders, create_directory, delete_entries
from .common import (FRAME_UTILITY_COMMAND, INCIDENT_FILE, MAX_TRANSFER_FILE, PARTIAL_DIR, STREAM_RATE,
                     TRANSFER_STALL_MS, free_name, pc_display, pc_timeline, streaming_from_this_pc)
from .transfer import Transfer, TransferTask
from .widgets import SettingsGroup, setting_row

# The Frame's home folder (its user is steamos): `~` in the Files pane's path bar.
FRAME_HOME = '/home/steamos'


def frame_display(path):
    """A Frame folder as the path bar shows it: under home as ~/…."""
    return '~' + path[len(FRAME_HOME):] if path == FRAME_HOME or path.startswith(FRAME_HOME + '/') else path


def frame_absolute(text):
    """What was typed in the Frame's path bar as an absolute folder, or None."""
    text = (text or '').strip()
    if text == '~' or text.startswith('~/'):
        text = FRAME_HOME + text[1:]
    if not text.startswith('/') or len(text) > 1024 or any(ord(c) < 32 or ord(c) == 127 for c in text):
        return None
    return posixpath.normpath(text)


class FileTree(QTreeWidget):
    """Clip the native header, rows and scrollbar inside the surrounding rounded frame."""
    def resizeEvent(self, event):
        super().resizeEvent(event)
        inner = QPainterPath()
        # The surrounding frame's 8 px radius, inside its 1 px border.
        inner.addRoundedRect(0, 0, self.width(), self.height(), 7, 7)
        self.setMask(QRegion(inner.toFillPolygon().toPolygon()))


class FilesMixin:
    """Part of the PC app's Window (framework_gui.py)."""

    def _utilities(self):
        page, layout = self._scroll_page()
        layout.setSpacing(20)
        group = SettingsGroup('Clipboard')
        send = QPushButton('Send to Frame')
        send.setAccessibleName('Send PC clipboard to Frame')
        send.clicked.connect(self.send_clipboard_to_frame)
        receive = QPushButton('Get from Frame')
        receive.setAccessibleName('Send Frame clipboard to PC')
        receive.clicked.connect(self.receive_clipboard_from_frame)
        group.add(setting_row('Text', 'Copies text between this PC and the Frame.', send, receive))
        layout.addWidget(group)
        group = SettingsGroup('Diagnostics')
        pull = QPushButton('Pull Logs')
        pull.setAccessibleName('Pull diagnostic logs')
        pull.clicked.connect(self.pull_diagnostics)
        open_logs = QPushButton('Open Folder')
        open_logs.setAccessibleName('Open Log Folder')
        open_logs.clicked.connect(self.open_log_folder)
        group.add(setting_row('Logs', 'Frame and PC logs, in one zip in the Logs folder.', pull, open_logs))
        layout.addWidget(group)

        files = SettingsGroup('Files', 'Double-click a folder to open it')
        col = QVBoxLayout()
        col.setSpacing(10)
        paths = QHBoxLayout()
        paths.setSpacing(14)
        for side in ('pc', 'frame'):
            pane = QVBoxLayout()
            pane.setSpacing(7)
            pane.addWidget(QLabel('This PC' if side == 'pc' else 'Frame', objectName='filePaneTitle'))
            # The folder shown below, always: type another and press Go (or Enter) to open it.
            # Files opens in each side's FrameWork folder (its Root Folder: Documents/FrameWork unless moved).
            folder_edit = QLineEdit(pc_display(self.pc_browse) if side == 'pc' else self.frame_content_root)
            folder_edit.setPlaceholderText(pc_display(self.pc_content_root) if side == 'pc' else self.frame_content_root)
            folder_edit.setAccessibleName(('PC' if side == 'pc' else 'Frame') + ' folder')
            folder_edit.returnPressed.connect(self.go_pc_folder if side == 'pc' else self.go_frame_folder)
            setattr(self, side + '_folder_edit', folder_edit)
            folder_controls = QHBoxLayout()
            home = self._symbol_button('home', 'FrameWork folder' + (' on this PC' if side == 'pc' else ' on the Frame'),
                                       lambda _checked=False, target=side: self._file_home(target))
            up = self._symbol_button('up', 'Up one folder',
                                     lambda _checked=False, target=side: self._file_up(target))
            folder_controls.addWidget(home)
            folder_controls.addWidget(up)
            folder_controls.addWidget(folder_edit, 1)
            if side == 'pc':
                browse = self._symbol_button('search', 'Browse PC folders', self.browse_pc_folder)
                folder_controls.addWidget(browse)
            apply_folder = QPushButton('Go')
            apply_folder.setToolTip('Open this folder')
            apply_folder.clicked.connect(self.go_pc_folder if side == 'pc' else self.go_frame_folder)
            folder_controls.addWidget(apply_folder)
            pane.addLayout(folder_controls)
            location = QLabel('', objectName='muted')
            location.setWordWrap(False)
            location.setMinimumWidth(0)
            location.setMaximumHeight(38)
            location.hide()
            setattr(self, side + '_file_location', location)
            controls = QHBoxLayout()
            refresh = self._symbol_button('refresh', 'Refresh files',
                                          lambda _checked=False, target=side: self._refresh_files(target))
            create = self._symbol_button('folder_add', 'New folder',
                                         lambda _checked=False, target=side: self._new_file_folder(target))
            remove = self._symbol_button('trash', 'Delete selected files',
                                         lambda _checked=False, target=side: self._delete_file_items(target))
            controls.addWidget(refresh)
            controls.addWidget(create)
            controls.addWidget(remove)
            controls.addWidget(location, 1)
            controls.addStretch(0)
            pane.addLayout(controls)
            listing = FileTree(objectName='fileTree')
            listing.setHeaderLabels(['Name', 'Size', 'Type'])
            listing.setSelectionMode(QTreeWidget.SelectionMode.ExtendedSelection)
            listing.setMinimumHeight(250)
            listing.setColumnWidth(0, 190)
            listing.setColumnWidth(1, 80)
            listing.itemDoubleClicked.connect(lambda item, _column, target=side: self._file_open(target, item))
            listing.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            listing.customContextMenuRequested.connect(
                lambda point, target=side: self._file_menu(target, point).exec(
                    getattr(self, target + '_file_tree').viewport().mapToGlobal(point)))
            setattr(self, side + '_file_tree', listing)
            outline = QFrame(objectName='fileTreeFrame')
            inset = QVBoxLayout(outline)
            inset.setContentsMargins(0, 0, 0, 0)  # The styled frame supplies the 1 px inset.
            inset.addWidget(listing)
            pane.addWidget(outline)
            paths.addLayout(pane, 1)
            if side == 'pc':
                arrows = QVBoxLayout()
                arrows.setSpacing(10)
                arrows.addStretch()
                to_frame = QPushButton('→', objectName='transferArrow')
                to_frame.setFixedSize(46, 46)
                to_frame.setToolTip('Send selected PC files to the current Frame folder')
                to_frame.setAccessibleName('Send selected files to Frame')
                to_frame.clicked.connect(self._send_selected_to_frame)
                to_pc = QPushButton('←', objectName='transferArrow')
                to_pc.setFixedSize(46, 46)
                to_pc.setToolTip('Send selected Frame files to the current PC folder')
                to_pc.setAccessibleName('Send selected files to PC')
                to_pc.clicked.connect(self._send_selected_to_pc)
                arrows.addWidget(to_frame)
                arrows.addWidget(to_pc)
                arrows.addStretch()
                paths.addLayout(arrows)
        col.addLayout(paths)
        self.transfer_queue = QTreeWidget(objectName='transferQueue')
        self.transfer_queue.setHeaderLabels(['Transfer', 'Destination', 'Status'])
        self.transfer_queue.setMaximumHeight(140)
        self.transfer_queue.setColumnWidth(0, 230)
        self.transfer_queue.setColumnWidth(1, 130)
        self.transfer_queue.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.transfer_queue.hide()
        col.addWidget(self.transfer_queue)
        queue_actions = QHBoxLayout()
        self.transfer_buttons = (QPushButton('Cancel'), QPushButton('Resume'), QPushButton('Clear Finished'))
        for button, action, tip in zip(self.transfer_buttons,
                                       (self.cancel_transfers, self.resume_transfers, self.clear_finished_transfers),
                                       ('Stop the selected transfers (or all); what arrived is kept for a resume',
                                        'Continue cancelled or failed transfers from where they stopped',
                                        'Remove finished, cancelled and failed transfers from the list')):
            button.setToolTip(tip)
            button.clicked.connect(action)
            button.hide()
            queue_actions.addWidget(button)
        queue_actions.addStretch()
        col.addLayout(queue_actions)
        # One panel, shown here or on the Dashboard's Files card (DashboardMixin._place_files_panel).
        self.files_panel = QWidget(objectName='filesPanel')
        col.setContentsMargins(0, 0, 0, 0)
        self.files_panel.setLayout(col)
        self.files_home = QVBoxLayout()
        self.files_home.addWidget(self.files_panel)
        files.add_block(self.files_home, 1)
        layout.addWidget(files, 1)
        return page

    def send_clipboard_to_frame(self):
        data = QApplication.clipboard().text().encode('utf-8')
        if not data:
            self.message.setText('The PC text clipboard is empty.')
            return
        if len(data) > 256 * 1024:
            self.message.setText('Clipboard text must be 256 KB or less.')
            return
        self.message.setText('Sending clipboard to Frame…')
        self._ssh(FRAME_UTILITY_COMMAND + 'clipboard-set',
                  lambda raw: self.message.setText(raw.decode('utf-8', errors='replace').strip()), data)

    def receive_clipboard_from_frame(self):
        self.message.setText('Reading Frame clipboard…')

        def done(raw):
            if len(raw) > 256 * 1024:
                raise ValueError('Frame clipboard text is too large')
            QApplication.clipboard().setText(raw.decode('utf-8'))
            self.message.setText('Frame clipboard copied to PC.')
        self._ssh(FRAME_UTILITY_COMMAND + 'clipboard-get', done)

    def browse_pc_folder(self):
        dialog = QFileDialog(self, 'Open a PC folder', self.pc_browse)
        dialog.setOption(QFileDialog.Option.DontUseNativeDialog, True)
        dialog.setOption(QFileDialog.Option.ShowDirsOnly, True)
        dialog.setFileMode(QFileDialog.FileMode.Directory)
        dialog.setStyleSheet(self.styleSheet())
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.selectedFiles():
            self.pc_folder_edit.setText(dialog.selectedFiles()[0])
            self.go_pc_folder()

    def go_pc_folder(self):
        """Opens the folder typed in the PC's path bar (anywhere on this PC)."""
        path = Path(self.pc_folder_edit.text().strip()).expanduser()
        if not path.is_absolute() or len(str(path)) > 1024:
            self.message.setText('Enter an absolute PC path or a folder starting with ~/.')
            return
        if not path.is_dir():
            self.message.setText('That PC folder does not exist.')
            return
        self.pc_browse = str(path.resolve())
        self.pc_folder_edit.setText(pc_display(self.pc_browse))
        self._refresh_pc_files()

    def go_frame_folder(self):
        """Opens the folder typed in the Frame's path bar (anywhere on the Frame)."""
        path = frame_absolute(self.frame_folder_edit.text())
        if not path:
            self.message.setText('Type a Frame folder starting with / or ~/.')
            return
        self.frame_browse = path
        self._refresh_frame_files()

    def _pc_content_path(self, kind):
        return Path(self.pc_content_folders[kind]).expanduser()

    def open_log_folder(self):
        folder = self._pc_content_path('logs')
        try:
            folder.mkdir(mode=0o700, parents=True, exist_ok=True)
            if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder))):
                raise OSError('No file manager could open the folder')
        except OSError as exc:
            self.message.setText('Could not open log folder: ' + str(exc)[:180])

    def save_content_folders(self):
        pc_edit = self.content_folder_edits['pc']['root']
        pc_text = pc_edit.text()
        pc_root = Path(pc_text.strip()).expanduser()
        frame_root = self.content_folder_edits['frame']['root'].text().strip().rstrip('/')
        if (not pc_root.is_absolute() or pc_root == Path('/') or '..' in pc_root.parts or
                len(str(pc_root)) > 480 or pc_root.is_symlink()):
            self.message.setText('Choose an absolute PC root without .. or a symbolic link.')
            return
        if not self._valid_frame_folder(frame_root) or len(frame_root) > 480:
            self.message.setText('Use a Frame root under home, starting with ~/ and without ..')
            return
        pc_folders = content_folders(str(pc_root))
        frame_folders = content_folders(frame_root)
        try:
            for folder in pc_folders.values():
                Path(folder).mkdir(mode=0o700, parents=True, exist_ok=True)
        except OSError as exc:
            self.message.setText('Could not create PC content folders: ' + str(exc)[:180])
            return
        self.message.setText('Updating content folders on the Frame…')
        frame_transfer = frame_folders['transfer']
        pc_transfer = pc_folders['transfer']
        self._pc_folder_pending = pc_transfer
        self._frame_folder_pending = frame_transfer

        def finished(state):
            self.pc_content_root = str(pc_root)
            self.frame_content_root = frame_root
            self.pc_content_folders = pc_folders
            self.frame_content_folders = frame_folders
            self.pc_folder = pc_transfer
            if pc_edit.text() == pc_text:
                pc_edit.setText(pc_display(pc_root))
            self.frame_config = state['config']
            self._pc_folder_pending = None
            self._frame_folder_pending = None
            self.pc_browse = str(Path(pc_root).expanduser())
            self.frame_browse = frame_absolute(frame_root)
            self._save_settings()
            self._refresh_pc_files()
            self._refresh_frame_files()
            self.message.setText('Content folders saved on both devices.')

        def failed(_exc):
            self._pc_folder_pending = None
            self._frame_folder_pending = None
        self._frame_rpc('set_content_folders', {'frame_root': frame_root,
                                                'pc_transfer_folder': pc_display(pc_transfer)}, finished, failed)

    def _update_content_folder_fields(self, side, root):
        folders = content_folders(root.strip())
        for kind, field in self.content_folder_edits[side].items():
            if kind != 'root':
                field.setText(pc_display(folders[kind]) if side == 'pc' else folders[kind])

    def _sync_pc_folder(self, config):
        if self._pc_folder_pending:
            return
        raw = config.get('modules', {}).get('customization', {}).get('pc_transfer_folder')
        if not isinstance(raw, str) or len(raw) > 512 or not (raw.startswith('~/') or raw.startswith('/')):
            return
        path = Path(raw).expanduser()
        if not path.is_absolute() or path.is_symlink() or '..' in path.parts:
            return
        if str(path) != self.pc_folder:
            # Showing the old transfer folder: the new one is shown instead.
            if self.pc_browse == self.pc_folder:
                self.pc_browse = str(path)
            self.pc_folder = str(path)
            self.pc_content_folders['transfer'] = self.pc_folder
            if not self.content_folder_edits['pc']['transfer'].hasFocus():
                self.content_folder_edits['pc']['transfer'].setText(pc_display(self.pc_folder))
            if not self.pc_folder_edit.hasFocus():
                self.pc_folder_edit.setText(pc_display(self.pc_folder))
            self._save_settings()
            self._refresh_pc_files()

    @staticmethod
    def _valid_frame_folder(folder):
        return (isinstance(folder, str) and folder.startswith('~/') and len(folder) <= 512 and
                all(part not in ('', '.', '..') for part in folder[2:].split('/')))

    def _frame_transfer_folder(self):
        conf = (self.frame_config or {}).get('modules', {}).get('customization', {})
        folder = conf.get('transfer_folder', DEFAULT_TRANSFER_FOLDER)
        if not self._valid_frame_folder(folder):
            raise ValueError('Frame transfer folder is invalid')
        return folder

    @staticmethod
    def _file_name_ok(name):
        return (isinstance(name, str) and 0 < len(name) <= 255 and name not in ('.', '..') and
                '/' not in name and '\\' not in name and
                not any(ord(char) < 32 or ord(char) == 127 for char in name))

    def _file_directory(self, side):
        """The PC folder shown (`side` 'pc'); the Frame's is `frame_browse`."""
        return Path(self.pc_browse)

    def _frame_home_default(self):
        """Until a Frame folder is opened, its FrameWork folder (Root Folder) is shown."""
        if not getattr(self, 'frame_browse', None):
            self.frame_browse = (frame_absolute(self.frame_content_root) or frame_absolute(DEFAULT_CONTENT_ROOT))
        if not self.frame_folder_edit.hasFocus():
            self.frame_folder_edit.setText(frame_display(self.frame_browse))

    def _frame_relative(self):
        """The shown Frame folder inside the transfer folder (for a Frame from before 1.1.1, which
        lists only there), or None outside it."""
        try:
            root = frame_absolute(self._frame_transfer_folder())
        except ValueError:
            return None
        path = self.frame_browse or root
        return '' if path == root else path[len(root) + 1:] if path.startswith(root + '/') else None

    def _frame_target(self):
        """The Frame folder shown, as the requests name it (old Frames: within the transfer folder)."""
        relative = self._frame_relative()
        return {'path': self.frame_browse, **({'relative': relative} if relative is not None else {})}

    def _refresh_files(self, side):
        self._refresh_pc_files() if side == 'pc' else self._refresh_frame_files()

    def _fill_file_tree(self, tree, directories, files):
        tree.clear()
        for directory in directories:
            name = directory.get('name') if isinstance(directory, dict) else None
            if self._file_name_ok(name):
                item = QTreeWidgetItem([name, '—', 'Folder'])
                item.setData(0, Qt.ItemDataRole.UserRole, {'kind': 'directory', 'name': name})
                tree.addTopLevelItem(item)
        for file in files:
            name = file.get('name') if isinstance(file, dict) else None
            size = file.get('size') if isinstance(file, dict) else None
            if self._file_name_ok(name) and isinstance(size, int) and not isinstance(size, bool) and 0 <= size <= MAX_TRANSFER_FILE:
                item = QTreeWidgetItem([name, f'{size / 1048576:.1f} MB' if size >= 1048576 else f'{size:,} B', 'File'])
                item.setData(0, Qt.ItemDataRole.UserRole, {'kind': 'file', 'name': name,
                                                           'path': file.get('path'), 'size': size})
                tree.addTopLevelItem(item)

    def _refresh_pc_files(self):
        try:
            directory = self._file_directory('pc')
            if str(directory) == self.pc_folder:
                directory.mkdir(mode=0o700, parents=True, exist_ok=True)
            directories, files = [], []
            for path in sorted(directory.iterdir(), key=lambda entry: entry.name.casefold()):
                if len(directories) + len(files) >= 300:
                    break
                if path.is_symlink() or not self._file_name_ok(path.name) or path.name == PARTIAL_DIR:
                    continue
                if path.is_dir():
                    directories.append({'name': path.name})
                elif path.is_file():
                    size = path.stat().st_size
                    if size <= MAX_TRANSFER_FILE:
                        files.append({'name': path.name, 'path': str(path), 'size': size})
            self._fill_file_tree(self.pc_file_tree, directories, files)
            if not self.pc_folder_edit.hasFocus():
                self.pc_folder_edit.setText(pc_display(directory))
            self.pc_file_location.hide()
        except (OSError, ValueError) as exc:
            self.pc_file_tree.clear()
            if not self.pc_folder_edit.hasFocus():
                self.pc_folder_edit.setText(pc_display(self.pc_browse))
            self.pc_file_location.setText('PC folder unavailable')
            self.pc_file_location.show()
            self.message.setText(str(exc)[:200])

    def _refresh_frame_files(self):
        self._frame_home_default()
        asked = self.frame_browse
        self.frame_file_location.setText('Loading…')
        self.frame_file_location.show()
        self.frame_file_tree.clear()
        self.frame_listing = None

        def failed(_exc):
            if asked == self.frame_browse:
                self.frame_file_location.setText('Frame folder unavailable')
        self._frame_rpc('list_transfer_files', self._frame_target(),
                        lambda listing: self._fill_frame_listing(listing, asked), failed)

    def _fill_frame_listing(self, listing, asked=None):
        if not isinstance(listing, dict) or (asked or self.frame_browse) != self.frame_browse:
            return
        if 'path' in listing:
            # (The Frame's own name for it: symbolic links followed.)
            if isinstance(listing['path'], str) and listing['path'].startswith('/'):
                self.frame_browse = listing['path']
        elif listing.get('relative') != self._frame_relative():
            # A Frame from before 1.1.1 lists only inside its transfer folder.
            self.frame_file_location.setText('Update FrameWork on the Frame to open this folder')
            self.frame_file_location.show()
            return
        self.frame_listing = listing
        self._fill_file_tree(self.frame_file_tree, listing.get('directories', []), listing.get('files', []))
        if not self.frame_folder_edit.hasFocus():
            self.frame_folder_edit.setText(frame_display(self.frame_browse))
        self.frame_file_location.hide()

    def _file_open(self, side, item):
        data = item.data(0, Qt.ItemDataRole.UserRole)
        if not isinstance(data, dict) or data.get('kind') != 'directory' or not self._file_name_ok(data.get('name')):
            return
        if side == 'pc':
            self.pc_browse = str(Path(self.pc_browse) / data['name'])
        else:
            self.frame_browse = posixpath.join(self.frame_browse, data['name'])
        self._refresh_files(side)

    def _file_menu(self, side, point):
        """Right-click in a file list: what can be done with what is under the pointer (selected
        first, if it was not), then New Folder and Refresh."""
        tree = getattr(self, side + '_file_tree')
        item = tree.itemAt(point)
        if item is not None and not item.isSelected():
            tree.clearSelection()
            item.setSelected(True)
            tree.setCurrentItem(item)
        chosen = [entry for entry in tree.selectedItems()
                  if isinstance(entry.data(0, Qt.ItemDataRole.UserRole), dict)]
        data = [entry.data(0, Qt.ItemDataRole.UserRole) for entry in chosen]
        menu = QMenu(tree)
        if len(chosen) == 1 and data[0].get('kind') == 'directory':
            menu.addAction('Open', lambda: self._file_open(side, chosen[0]))
        if any(entry.get('kind') == 'file' for entry in data):
            menu.addAction(*(('Send to Frame', self._send_selected_to_frame) if side == 'pc' else
                             ('Send to PC', self._send_selected_to_pc)))
        if len(chosen) == 1:
            menu.addAction('Copy Path', lambda: QApplication.clipboard().setText(self._file_item_path(side, data[0])))
        if chosen:
            menu.addAction('Delete', lambda: self._delete_file_items(side))
            menu.addSeparator()
        menu.addAction('New Folder', lambda: self._new_file_folder(side))
        menu.addAction('Refresh', lambda: self._refresh_files(side))
        return menu

    def _file_item_path(self, side, data):
        if side == 'pc':
            return str(Path(self.pc_browse) / data['name'])
        return frame_display(posixpath.join(self.frame_browse or '', data['name']))

    def _file_home(self, side):
        """Back to that side's FrameWork root folder (Settings → General / PC App: Root Folder)."""
        if side == 'pc':
            root = Path(self.pc_content_root).expanduser()
            try:
                root.mkdir(mode=0o700, parents=True, exist_ok=True)
            except OSError as exc:
                self.message.setText(f'The FrameWork folder on this PC is unavailable: {exc}'[:200])
                return
            self.pc_browse = str(root.resolve())
        else:
            root = frame_absolute(self.frame_content_root)
            if not root:
                self.message.setText('The FrameWork folder on the Frame is not set.')
                return
            self.frame_browse = root
        self._refresh_files(side)

    def _file_up(self, side):
        """One folder up, as far as the top of the drive."""
        if side == 'pc':
            current = Path(self.pc_browse)
            if current.parent == current:
                return
            self.pc_browse = str(current.parent)
        else:
            current = self.frame_browse or ''
            parent = posixpath.dirname(current.rstrip('/')) or '/'
            if not current or parent == current:
                return
            self.frame_browse = parent
        self._refresh_files(side)

    def _new_file_folder(self, side):
        name, accepted = QInputDialog.getText(self, 'New folder',
                                               'Folder name on ' + ('this PC' if side == 'pc' else 'the Frame') + ':')
        if not accepted or not name.strip():
            return
        name = name.strip()
        if not self._file_name_ok(name):
            self.message.setText('Use a folder name without slashes or control characters.')
            return
        if side == 'pc':
            try:
                create_directory(Path(self.pc_browse), '', name)
                self._refresh_pc_files()
                self.message.setText('Created PC folder ' + name + '.')
            except (OSError, ValueError) as exc:
                self.message.setText(str(exc)[:200])
        else:
            self._frame_rpc('create_transfer_directory', {**self._frame_target(), 'name': name},
                            lambda listing: (self._fill_frame_listing(listing),
                                             self.message.setText('Created Frame folder ' + name + '.')))

    def _delete_file_items(self, side):
        entries = [item.data(0, Qt.ItemDataRole.UserRole)
                   for item in getattr(self, side + '_file_tree').selectedItems()]
        names = [item.get('name') for item in entries if isinstance(item, dict)]
        if not names or len(names) > 20 or not all(self._file_name_ok(name) for name in names):
            self.message.setText('Select 1–20 files or folders to delete.')
            return
        device = 'this PC' if side == 'pc' else 'the Frame'
        answer = QMessageBox.question(self, 'Delete selected items?',
                                      f'Delete {len(names)} selected item(s) from {device}? '
                                      'Folders and their contents will be permanently deleted.',
                                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                      QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        if side == 'pc':
            try:
                delete_entries(Path(self.pc_browse), '', names)
                self._refresh_pc_files()
                self.message.setText(f'Deleted {len(names)} item(s) from this PC.')
            except (OSError, ValueError) as exc:
                self.message.setText(str(exc)[:200])
        else:
            self._frame_rpc('delete_transfer_entries', {**self._frame_target(), 'names': names},
                            lambda listing: (self._fill_frame_listing(listing),
                                             self.message.setText(f'Deleted {len(names)} item(s) from the Frame.')))

    def _selected_files(self, side):
        items = getattr(self, side + '_file_tree').selectedItems()
        files = [item.data(0, Qt.ItemDataRole.UserRole) for item in items]
        files = [item for item in files if isinstance(item, dict) and item.get('kind') == 'file']
        if not files:
            self.message.setText('Select one or more files to transfer.')
            return []
        if len(files) > 20:
            self.message.setText('Select up to 20 files at a time.')
            return []
        return files

    def _transfer_row(self, name, destination):
        row = QTreeWidgetItem([name, destination, 'Queued'])
        self.transfer_queue.addTopLevelItem(row)
        self.transfer_queue.show()
        return row

    def _collision_choice(self, names, device):
        """What to do with files whose names already exist: 'replace', 'keep' (both) or 'skip'."""
        box = QMessageBox(self)
        box.setWindowTitle('Files already exist')
        shown = ', '.join(names[:5]) + (f' and {len(names) - 5} more' if len(names) > 5 else '')
        box.setText(f'{len(names)} file(s) already exist on {device}: {shown}.')
        replace = box.addButton('Replace', QMessageBox.ButtonRole.DestructiveRole)
        keep = box.addButton('Keep Both', QMessageBox.ButtonRole.AcceptRole)
        skip = box.addButton('Skip', QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(keep)
        box.exec()
        clicked = box.clickedButton()
        return 'replace' if clicked is replace else 'skip' if clicked is skip or clicked is None else 'keep'

    def _plan_transfers(self, names, existing, device):
        """[(name, destination name)] after asking about any names already taken; None if all skipped."""
        clashes = [name for name in names if name in existing]
        choice = self._collision_choice(clashes, device) if clashes else 'keep'
        plan, taken = [], set(existing)
        for name in names:
            if name in existing and choice == 'skip':
                continue
            target = name if choice == 'replace' or name not in taken else free_name(name, taken)
            taken.add(target)
            plan.append((name, target))
        return plan

    def _frame_destination(self):
        """The Frame folder shown, once it has been listed: files are sent only into home."""
        if not self.frame_listing or not self.frame_browse:
            raise ValueError('Wait for the Frame folder to load')
        return self.frame_browse

    def _send_selected_to_frame(self):
        files = self._selected_files('pc')
        if not files:
            return
        try:
            root = self._file_directory('pc').resolve()
            remote = self._frame_destination()
            sources = {}
            for file in files:
                source = Path(file['path'])
                if (source.is_symlink() or not source.is_file() or source.parent.resolve() != root or
                        not 0 <= source.stat().st_size <= MAX_TRANSFER_FILE):
                    raise ValueError('Selected PC file is unavailable')
                sources[source.name] = source
            listing = self.frame_listing or {}
            existing = {item['name'] for item in listing.get('files', [])} | \
                       {item['name'] for item in listing.get('directories', [])}
            if remote != FRAME_HOME and not remote.startswith(FRAME_HOME + '/'):
                raise ValueError('Send files to a folder in your home folder on the Frame (~/…)')
            for name, target in self._plan_transfers(list(sources), existing, 'the Frame'):
                self._queue_transfer({'label': name, 'side': 'Frame', 'local': str(sources[name]),
                                      'remote': remote + '/' + target})
        except (OSError, ValueError) as exc:
            self.message.setText(str(exc)[:200])

    def _send_selected_to_pc(self):
        files = self._selected_files('frame')
        if not files:
            return
        try:
            remote = self._frame_destination()
            target = self._file_directory('pc')
            paths = {}
            for file in files:
                name = file['name']
                if (not self._file_name_ok(name) or file.get('path') != remote + '/' + name or
                        not isinstance(file.get('size'), int) or not 0 <= file['size'] <= MAX_TRANSFER_FILE):
                    raise ValueError('Frame returned an invalid file path')
                paths[name] = file['path']
            existing = {entry.name for entry in target.iterdir()}
            for name, output in self._plan_transfers(list(paths), existing, 'this PC'):
                self._queue_transfer({'label': name, 'side': 'PC', 'local': str(target / output),
                                      'remote': paths[name]})
        except (OSError, ValueError) as exc:
            self.message.setText(str(exc)[:200])

    # ---- Transfer queue: one file at a time, with progress, cancel/resume and a checksum check ----

    def _queue_transfer(self, job):
        job.update(state='queued', row=self._transfer_row(job['label'], job['side']))
        job['row'].setData(0, Qt.ItemDataRole.UserRole, id(job))
        self.transfer_jobs = getattr(self, 'transfer_jobs', [])
        self.transfer_jobs.append(job)
        self._update_transfer_buttons()
        self._next_transfer()

    def _transfer_status(self, job, text):
        job['row'].setText(2, text)

    def _next_transfer(self):
        jobs = getattr(self, 'transfer_jobs', [])
        if any(job['state'] in ('running', 'cancelling') for job in jobs):
            return
        job = next((job for job in jobs if job['state'] == 'queued'), None)
        if job is None:
            self._update_transfer_buttons()
            return
        limited = streaming_from_this_pc()
        task = TransferTask(Transfer(self.frame_host, job['side'] == 'Frame', job['local'], job['remote'],
                                     STREAM_RATE if limited else 0, max_size=MAX_TRANSFER_FILE), self)
        job.update(state='running', task=task)
        stall = QTimer(task)
        stall.setSingleShot(True)
        stall.timeout.connect(lambda: task.stop('stalled'))

        def progress(done, size, rate):
            percent = 100 * done // size if size else 100
            self._transfer_status(job, 'Verifying checksum…' if done == size else
                                  f'{percent}% · {rate / 1e6:.1f} MB/s' + (' (limited while streaming)' if limited else ''))
            stall.start(TRANSFER_STALL_MS)
        task.progressed.connect(progress)
        task.ended.connect(lambda problem: self._transfer_done(job, problem))
        self._transfer_status(job, 'Starting' + (' (limited while streaming)' if limited else ''))
        self.message.setText('Transferring ' + job['label'] + ' to ' + job['side'] + '…')
        task.start()
        stall.start(TRANSFER_STALL_MS)
        self._update_transfer_buttons()

    def _transfer_done(self, job, problem):
        task = job.pop('task', None)
        if task is None:
            return
        task.deleteLater()
        if not problem:
            job['state'] = 'complete'
            self._transfer_status(job, 'Complete · checksum verified')
            self.message.setText('Sent ' + job['label'] + ' to ' + job['side'] + ' (checksum verified).')
            self._refresh_files('frame' if job['side'] == 'Frame' else 'pc')
        elif job['state'] == 'cancelling':
            job['state'] = 'cancelled'
            self._transfer_status(job, 'Cancelled: Resume continues it')
        else:
            job['state'] = 'failed'
            self._transfer_status(job, 'Failed (' + problem[:80] + '): Resume retries it')
            self.message.setText('Could not transfer ' + job['label'] + ': ' + problem[:200])
        self._update_transfer_buttons()
        self._next_transfer()

    def _selected_jobs(self):
        ids = {item.data(0, Qt.ItemDataRole.UserRole) for item in self.transfer_queue.selectedItems()}
        return [job for job in getattr(self, 'transfer_jobs', []) if id(job) in ids]

    def cancel_transfers(self):
        jobs = self._selected_jobs() or [job for job in getattr(self, 'transfer_jobs', [])
                                         if job['state'] in ('running', 'queued')]
        for job in jobs:
            if job['state'] == 'queued':
                job['state'] = 'cancelled'
                self._transfer_status(job, 'Cancelled: Resume starts it')
            elif job['state'] == 'running':
                job['state'] = 'cancelling'
                self._transfer_status(job, 'Cancelling…')
                job['task'].stop()  # what arrived stays for a resume
        self._update_transfer_buttons()

    def resume_transfers(self):
        jobs = self._selected_jobs() or getattr(self, 'transfer_jobs', [])
        for job in jobs:
            if job['state'] in ('cancelled', 'failed'):
                job['state'] = 'queued'
                self._transfer_status(job, 'Queued')
        self._next_transfer()
        self._update_transfer_buttons()

    def clear_finished_transfers(self):
        keep = []
        for job in getattr(self, 'transfer_jobs', []):
            if job['state'] in ('complete', 'cancelled', 'failed'):
                index = self.transfer_queue.indexOfTopLevelItem(job['row'])
                if index >= 0:
                    self.transfer_queue.takeTopLevelItem(index)
            else:
                keep.append(job)
        self.transfer_jobs = keep
        if not keep:
            self.transfer_queue.hide()
        self._update_transfer_buttons()

    def _update_transfer_buttons(self):
        jobs = getattr(self, 'transfer_jobs', [])
        buttons = getattr(self, 'transfer_buttons', None)
        if not buttons:
            return
        cancel, resume, clear = buttons
        cancel.setEnabled(any(job['state'] in ('running', 'queued') for job in jobs))
        resume.setEnabled(any(job['state'] in ('cancelled', 'failed') for job in jobs))
        clear.setEnabled(any(job['state'] in ('complete', 'cancelled', 'failed') for job in jobs))
        for button in buttons:
            button.setVisible(bool(jobs))

    def pull_diagnostics(self):
        self.message.setText('Collecting Frame diagnostic logs…')

        def done(raw):
            if not zipfile.is_zipfile(io.BytesIO(raw)):
                raise ValueError('Frame returned an invalid diagnostic archive')
            folder = self._pc_content_path('logs')
            folder.mkdir(mode=0o700, parents=True, exist_ok=True)
            target = folder / ('FrameWork_Diagnostics_' + datetime.now().strftime('%Y%m%d_%H%M%S') + '.zip')
            with zipfile.ZipFile(io.BytesIO(raw)) as source, zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as out:
                timeline = []
                for name in source.namelist():
                    if name in ('manifest.json', 'framework.service.log', 'framey.service.log', 'steam-console-tail.log') \
                            or INCIDENT_FILE.fullmatch(name):
                        out.writestr('Frame/' + name, source.read(name))
                    if name == 'incidents/timeline.txt':
                        timeline += source.read(name).decode('utf-8', errors='replace').splitlines()
                for unit in () if hostos.WINDOWS else ('framework-pc.service', 'framework-pc-gui.service'):
                    result = subprocess.run(['journalctl', '--user', '-u', unit, '-n', '1200', '--no-pager',
                                             '--output=short-iso'], capture_output=True, timeout=10, check=False)
                    out.writestr('PC/' + unit + '.log', result.stdout[-2 * 1024 * 1024:])
                    timeline += pc_timeline(result.stdout.decode('utf-8', errors='replace'))
                if any('  Frame  ' in line for line in timeline):
                    # Frame incidents and the PC's service logs on one clock, for lining them up.
                    out.writestr('timeline.txt', '\n'.join(sorted(line for line in timeline if line.strip())) + '\n')
            os.chmod(target, 0o600)
            self.message.setText('Diagnostic logs saved to ' + str(target))
        self._ssh(FRAME_UTILITY_COMMAND + 'diagnostics', done, timeout=60000)
