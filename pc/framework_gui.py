"""FrameWork PC: the desktop app (window and tabs). Its parts are in pc_gui/.

Started without --window this is the tray (pc_gui/tray.py), which loads no web engine and starts
the window as `framework_gui.py --window` when asked."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pc_gui  # noqa: E402,F401  (sets the import path for the Frame's shared modules)
from pc_gui import tray  # noqa: E402

if __name__ == '__main__' and '--window' not in sys.argv[1:]:
    sys.exit(tray.run(sys.argv[1:]))

import argparse  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import uuid  # noqa: E402
from PySide6.QtCore import QByteArray, QEvent, QSize, QTimer, Qt  # noqa: E402
from PySide6.QtGui import QCloseEvent, QIcon  # noqa: E402
from PySide6.QtNetwork import QLocalServer, QNetworkAccessManager  # noqa: E402
from PySide6.QtWidgets import (QApplication, QFrame, QGridLayout, QHBoxLayout, QLabel, QMainWindow, QMenu,  # noqa: E402
                               QPushButton, QScrollArea, QSizePolicy, QSplitter, QStackedWidget,
                               QVBoxLayout, QWidget)
from customization import CLASSIC_COLORS
from frame_install import SOURCE_VERSION
from pc_gui import common  # noqa: E402
from pc_gui.common import (SHARED_PAGE_TABS, TAB_ABOUT, TAB_DASHBOARD, TAB_FRAME, TAB_NAMES, TAB_SETTINGS,  # noqa: E402
                           TAB_MODULES, TAB_UPDATES, TAB_UTILITIES)
from pc_gui.common import (BACKGROUND_POLL_SECONDS, DASHBOARD_DEFAULTS, DASHBOARD_GRID_PITCH, DASHBOARD_MODULES,
                           DASHBOARD_READINGS, DASHBOARD_VERSION, DEFAULT_HOST,
                           FRAME_UTILITY_COMMAND, GUI_FILE, HERE, HOST, ICON, ICON_TEMPLATE, INCIDENT_FILE,
                           INSTALL_BUNDLE, MAX_TRANSFER_FILE, PARTIAL_DIR, PC_BACKUP_FILES, PC_LOG_LINE,
                           PORT, SPLASH_NAME, SSH_SHARED, STATE_DIR, STREAM_RATE, TOKEN_FILE,
                           TRANSFER_STALL_MS, auto_repair_summary, frame_state_serial,
                           free_name, pairing_summary, parse_frame_status, parse_frame_theme, pc_timeline,
                           read_backup, read_settings, replace_pc_files, ssh_shared_options,
                           streaming_from_this_pc, write_backup)  # noqa: F401
from pc_gui.widgets import (ACCENT_ICONS, NavigationPages, OctagonButton, SYMBOL_BUTTON_SIZE, SYMBOL_ICON_SIZE, ACTION_PATHS, FRAME_GLYPHS, GRID_COLUMNS, GRID_GAP,
                            GRID_MIN_HEIGHT, GRID_MIN_WIDTH, GRID_PITCH, MovableCard,
                            OverviewBoard, PowerMark, ResizeGrip, STATE_COLORS, SegmentedBattery,
                            SeparatedTabBar, SettingsGroup, ThemedSwitch, action_icon, battery_fill_levels, card,
                            controls_widget, frame_glyph, grid_overlap, pill, render_icon, row, set_color,
                            set_pill, setting_row, settle_grid, themed_svg)  # noqa: F401
from pc_gui.bridge import FrameBridge  # noqa: F401
from pc_gui.install_dialog import FrameInstallDialog  # noqa: F401
from pc_gui.offline import THEME_ACTIONS, offline_frame
from pc_gui.saved_theme import saved_theme
from pc_gui.placement import ensure_window_rule
from pc_gui.dashboard import DashboardMixin
from pc_gui.files import FilesMixin
from pc_gui.frame_link import frame_link
from pc_gui.frame_view import FrameViewMixin
from pc_gui.companion import CompanionMixin
from pc_gui.updates import UPDATE_RECHECK_MS, UpdatesMixin
from pc_gui.theme import ThemeMixin
from pc_gui.service import ServiceMixin
from pc_gui.setup_guide import SetupGuide


# The VR Preview's fold handle (Window.preview_handle): a slim tab on the preview's edge.
PREVIEW_HANDLE_SIZE = QSize(22, 76)


class Window(DashboardMixin, FilesMixin, FrameViewMixin, CompanionMixin, UpdatesMixin, ThemeMixin, ServiceMixin, QMainWindow):
    def __init__(self, in_tray=False, start_polling=True, start_minimized=False):
        super().__init__()
        # Started by the tray (pc_gui/tray.py), which keeps running after this window closes.
        self.in_tray = in_tray
        self.setWindowTitle('FrameWork · PC App')
        self.setWindowIcon(QIcon(str(ICON)))
        self.resize(1080, 780)
        self.setMinimumSize(780, 580)
        # The Frame's theme as this PC last saw it, until the Frame answers.
        saved = saved_theme()
        self.theme_name, self.colors = saved or ('Classic', dict(CLASSIC_COLORS))
        settings = read_settings()
        self.frame_host = settings['frame_host']
        self.pc_folder = settings['pc_folder']
        self.pc_content_root = settings['pc_content_root']
        self.frame_content_root = settings['frame_content_root']
        self.pc_content_folders = settings['pc_content_folders']
        self.frame_content_folders = settings['frame_content_folders']
        # This PC's content folders are there from the start (Recordings, Screenshots and the rest),
        # not only once something is first saved into them.
        for folder in self.pc_content_folders.values():
            try:
                Path(folder).expanduser().mkdir(mode=0o700, parents=True, exist_ok=True)
            except OSError:
                pass
        self.card_order = settings['card_order']
        self.card_sizes = settings['card_sizes']
        self.card_rows = settings['card_rows']
        self.card_grid = settings['card_grid']
        self.collapsed_cards = settings['collapsed_cards']
        self.dashboard_widgets = settings['dashboard_widgets']
        self.close_to_tray = settings['close_to_tray']
        self.start_minimized = settings['start_minimized']
        self.preview_collapsed = settings['preview_collapsed']
        self.update_channel = settings['update_channel']
        self.window_geometry = settings['window_geometry']
        self.tab_order = settings['tab_order']
        self.latest_release_notes = ''
        self.dashboard_widget_cards = {}
        self.dashboard_live = {}
        self.dashboard_refreshing = False
        self.dashboard_refresh_again = False
        self.dismissed_update = settings['dismissed_update']
        if not isinstance(self.dismissed_update, dict):
            self.dismissed_update = {'frame': '', 'pc': ''}
        self.latest_release = None
        self.latest_release_versions = None
        self.update_targets = frozenset()
        self.offered_targets = frozenset()
        self.frame_version = offline_frame(self).known_version(self.frame_host)
        self.pc_version = SOURCE_VERSION
        self.connect_dialog = None
        self.setup_step = settings['setup_step']
        self.update_process = None
        self.install_dialog = None
        self._startup_install_checked = False
        self._last_conflict_check = 0
        self.network = QNetworkAccessManager(self)
        self.request_busy = False
        self.theme_request = None
        self._icon_palette = None
        self._persisted_palette = None
        self.status = None
        self.frame_config = None
        self._battery = None
        self._symbol_buttons = []
        self._frame_view_ready = False
        self._waiting_to_show = False
        self.utility_processes = set()
        # The folders the Files panes show: the transfer folders until another is opened.
        # Files opens in this PC's FrameWork folder (Documents/FrameWork, or the Root Folder chosen).
        self.pc_browse = str(Path(self.pc_content_root).expanduser())
        try:
            Path(self.pc_browse).mkdir(mode=0o700, parents=True, exist_ok=True)
        except OSError:
            self.pc_browse = self.pc_folder
        self.frame_browse = None
        self._pc_folder_pending = None
        self._frame_folder_pending = None
        self.frame_listing = None
        self._build()
        self._refresh_update_offer()
        self._refresh_pc_files()
        self.apply_theme(self.theme_name, self.colors, save=saved is not None)
        store = offline_frame(self)
        if store.has_pending(self.frame_host) and any(item['action'] in THEME_ACTIONS for item in store.pending):
            self._apply_config_theme(store.shown(self.frame_host, offline=True)['config'])
        self.status_timer = QTimer(self)
        self.status_timer.timeout.connect(self.refresh_status)
        self.status_timer.start(5000)
        self.dashboard_timer = QTimer(self)
        self.dashboard_timer.timeout.connect(self.refresh_dashboard_widgets)
        self.dashboard_timer.start(15000)
        self.theme_timer = QTimer(self)
        self.theme_timer.timeout.connect(self.refresh_theme)
        self.theme_timer.start(5000)
        self.update_timer = QTimer(self)
        self.update_timer.timeout.connect(lambda: self.check_for_updates(background=True))
        self.update_timer.start(UPDATE_RECHECK_MS)
        if start_polling:
            self.refresh_status()
        self.refresh_theme()
        if self.window_geometry:
            self.restoreGeometry(QByteArray.fromBase64(self.window_geometry.encode('ascii')))
        self.open_window(minimized=start_minimized)
        QApplication.instance().aboutToQuit.connect(self._shutdown)

    def _build(self):
        root = QWidget(objectName='root')
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(26, 22, 26, 20)
        outer.setSpacing(20)
        header = QHBoxLayout()
        self.logo = QLabel()
        self.logo.setPixmap(QIcon(str(ICON)).pixmap(48, 48))
        header.addWidget(self.logo)
        heading = QVBoxLayout()
        heading.setContentsMargins(0, 0, 0, 0)
        heading.setSpacing(0)
        title = QLabel('FrameWork', objectName='appTitle')
        heading.addWidget(title)
        heading.addWidget(QLabel('PC App', objectName='muted'))
        header.addLayout(heading)
        header.addStretch()
        status = QFrame(objectName='headerStatus')
        status.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        status_row = QHBoxLayout(status)
        status_row.setContentsMargins(14, 7, 14, 7)
        status_row.setSpacing(4)
        self.connection_dot = QLabel('●', objectName='connectionDot')
        self.connection_dot.setFixedWidth(12)
        self.connection_label = QLabel('Disconnected')
        self.connection_label.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.connection_label.setToolTip('Checking FrameWork on the Frame')
        self.power_mark = PowerMark()
        self.battery_bar = SegmentedBattery()
        self.battery_label = QLabel('—', objectName='batteryPercent')
        self.battery_label.setMinimumWidth(40)
        self.battery_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.battery_label.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        status_row.addWidget(self.connection_dot)
        status_row.addWidget(self.connection_label)
        status_row.addSpacing(13)
        status_row.addWidget(self.power_mark)
        status_row.addSpacing(3)
        status_row.addWidget(self.battery_bar)
        status_row.addWidget(self.battery_label)
        header.addWidget(status)
        outer.addLayout(header)

        self.update_banner = QWidget()
        banner_layout = QVBoxLayout(self.update_banner)
        banner_layout.setContentsMargins(0, 0, 0, 0)
        banner_layout.setSpacing(6)
        self.update_rows = {}
        for target, label in (('both', 'Both'), ('frame', 'Frame'), ('pc', 'PC App')):
            notice = QFrame(objectName='updateBanner')
            banner_row = QHBoxLayout(notice)
            notice_text = QLabel('', objectName='updateText')
            banner_row.addWidget(notice_text, 1)
            notes = QPushButton("What's New")
            notes.clicked.connect(self.show_release_notes)
            banner_row.addWidget(notes)
            update = QPushButton('Update ' + label)
            update.clicked.connect(lambda _checked=False, name=target: self.show_updates(name))
            banner_row.addWidget(update)
            dismiss = QPushButton('Dismiss')
            dismiss.clicked.connect(lambda _checked=False, name=target: self.dismiss_update(name))
            banner_row.addWidget(dismiss)
            banner_layout.addWidget(notice)
            notice.hide()
            self.update_rows[target] = (notice, notice_text)
        self.update_banner.hide()
        outer.addWidget(self.update_banner)
        self.setup_guide = SetupGuide(self)
        outer.addWidget(self.setup_guide)

        # The pages; their tabs are on the navigation rail above (_navigation_rail).
        self.tabs = NavigationPages()
        self.tabs.setObjectName('navigation')
        self.tabs.installEventFilter(self)
        navigation_shell = QFrame(objectName='navigationShell')
        shell_layout = QVBoxLayout(navigation_shell)
        shell_layout.setContentsMargins(8, 8, 8, 8)
        shell_layout.addWidget(self.tabs, 1)
        self.workspace_splitter = QSplitter(Qt.Orientation.Horizontal)
        self.workspace_splitter.setChildrenCollapsible(False)
        self.workspace_splitter.addWidget(navigation_shell)
        self.preview_area = QFrame(objectName='navigationShell')
        preview_layout = QVBoxLayout(self.preview_area)
        self.preview_title = QLabel('VR Preview', objectName='cardHeading')
        # Every Systems part that can be moved or rearranged has its lock here, in the same place
        # (frame_view.py _edit_lock): the preview page says whether it has one and its state.
        self.preview_lock = self._symbol_button('lock', 'Unlock', self._toggle_edit_lock)
        self.preview_lock.hide()
        preview_head = QHBoxLayout()
        preview_head.setSpacing(8)
        preview_head.addWidget(self.preview_title, 1)
        preview_head.addWidget(self.preview_lock)
        preview_layout.addLayout(preview_head)
        self.preview_surface = QWidget()
        self.preview_surface.setMinimumSize(360, 360)
        preview_layout.addWidget(self.preview_surface, 1)
        self.preview_view = None
        self.preview_bridge = None
        self.workspace_splitter.addWidget(self.preview_area)
        self.workspace_splitter.setStretchFactor(0, 3)
        self.workspace_splitter.setStretchFactor(1, 2)
        self.workspace_splitter.setSizes([720, 480])
        self.preview_area.hide()
        outer.addWidget(self.workspace_splitter, 1)
        # Folds the VR Preview away and back: a handle on its left edge, half-way down (frame_view.py).
        self.preview_handle = self._symbol_button('chevron_right', 'Hide the VR Preview', self.toggle_preview)
        self.preview_handle.setObjectName('previewHandle')
        self.preview_handle.setFixedSize(PREVIEW_HANDLE_SIZE)
        self.preview_handle.setIconSize(QSize(16, 16))
        self.preview_handle.setParent(root)
        self.preview_handle.hide()
        self._paint_preview_handle()
        self.workspace_splitter.splitterMoved.connect(lambda *_args: self._position_frame_view())
        pages = {TAB_DASHBOARD: self._overview(), TAB_UTILITIES: self._utilities(), TAB_FRAME: self._frame_panel(),
                 TAB_MODULES: self._modules_page(), TAB_SETTINGS: self._settings(), TAB_UPDATES: self._updates_page(),
                 TAB_ABOUT: self._about_page()}
        # In the user's order; dragging a tab moves it, and the order is kept for the next start.
        self.tab_pages = {}
        for key in self.tab_order:
            pages[key].setProperty('frameworkTab', key)
            self.tab_pages[key] = pages[key]
            self.tabs.addTab(pages[key], TAB_NAMES[key])
        # Rearranged only with the rail's lock open: a click between tabs never drags one.
        self.tabs.tabBar().setMovable(False)
        self.tabs.tabBar().tabMoved.connect(self._tab_moved)
        # Right-click on the tabs: the same as their lock.
        self.tabs.tabBar().setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tabs.tabBar().customContextMenuRequested.connect(
            lambda point: self._tabs_menu().exec(self.tabs.tabBar().mapToGlobal(point)))
        self.tabs_lock = self._symbol_button('lock', 'Unlock the tabs to rearrange them', self._toggle_tabs_lock)
        self.add_widget_button = QPushButton('Add Widget')
        self.add_widget_button.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.add_widget_button.clicked.connect(self.show_widget_menu)
        self.frame_refresh_button = self._symbol_button('refresh', 'Refresh the Frame’s settings', self.refresh_frame)
        outer.insertWidget(outer.indexOf(self.workspace_splitter), self._navigation_rail())
        self.tabs.currentChanged.connect(self._tab_changed)
        self._tab_changed(self.tabs.currentIndex())
        self.message = QLabel('', objectName='muted')
        self.message.setWordWrap(True)
        outer.addWidget(self.message)

    def _symbol_button(self, kind, label, callback, octagon=False):
        if octagon:  # the shared UI's octagon symbol button (the Dashboard's card buttons)
            button = OctagonButton(kind, self.colors)
        else:
            button = QPushButton(objectName='symbolAction')
            button.setFixedSize(SYMBOL_BUTTON_SIZE, SYMBOL_BUTTON_SIZE)
            button.setIconSize(QSize(SYMBOL_ICON_SIZE, SYMBOL_ICON_SIZE))
            button.setIcon(action_icon(kind, self.colors['accent'] if kind in ACCENT_ICONS else self.colors['text']))
        button.setToolTip(label)
        button.setAccessibleName(label)
        button.clicked.connect(callback)
        self._symbol_buttons.append((button, kind))
        # A removed Dashboard card's buttons go with it, and leave the theme's list.
        button.destroyed.connect(lambda _object=None, gone=button: setattr(
            self, '_symbol_buttons', [entry for entry in self._symbol_buttons if entry[0] is not gone]))
        return button

    def _scroll_page(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        page = QWidget(objectName='scrollPage')
        layout = QVBoxLayout(page)
        layout.setContentsMargins(10, 18, 10, 12)
        layout.setSpacing(16)
        scroll.setWidget(page)
        return scroll, layout

    def _save_settings(self):
        if getattr(self, '_settings_restored', False):
            return
        common.STATE_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
        temp = GUI_FILE.with_name(GUI_FILE.name + '.' + uuid.uuid4().hex + '.tmp')
        temp.write_text(json.dumps({'frame_host': self.frame_host, 'pc_folder': self.pc_folder,
                                    'pc_content_root': self.pc_content_root,
                                    'frame_content_root': self.frame_content_root,
                                    'pc_content_folders': self.pc_content_folders,
                                    'frame_content_folders': self.frame_content_folders,
                                    'card_order': self.card_order, 'card_sizes': self.card_sizes,
                                    'card_rows': self.card_rows, 'card_grid': self.card_grid,
                                    'card_grid_pitch': DASHBOARD_GRID_PITCH,
                                    'collapsed_cards': self.collapsed_cards,
                                    'dashboard_widgets': self.dashboard_widgets,
                                    'dashboard_version': DASHBOARD_VERSION,
                                    'close_to_tray': self.close_to_tray,
                                    'start_minimized': self.start_minimized,
                                    'update_channel': self.update_channel,
                                    'window_geometry': self.window_geometry,
                                    'tab_order': self.tab_order,
                                    'preview_collapsed': self.preview_collapsed,
                                    'setup_step': self.setup_step, 'dismissed_update': self.dismissed_update}) + '\n', encoding='utf-8')
        os.chmod(temp, 0o600)
        os.replace(temp, GUI_FILE)

    def eventFilter(self, watched, event):
        if watched is self.tabs and event.type() == QEvent.Type.Resize and self.frame_view:
            QTimer.singleShot(0, self._position_frame_view)
        return super().eventFilter(watched, event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, 'frame_view'):
            QTimer.singleShot(0, self._position_frame_view)
        if hasattr(self, 'preview_handle'):
            QTimer.singleShot(0, self._place_preview_handle)

    def _current_tab(self):
        """The selected tab's name (TAB_*), wherever the user has moved it."""
        page = self.tabs.currentWidget()
        return page.property('frameworkTab') if page is not None else None

    def _select_tab(self, key):
        self.tabs.setCurrentWidget(self.tab_pages[key])

    def _tab_moved(self, _from, _to):
        order = [self.tabs.widget(i).property('frameworkTab') for i in range(self.tabs.count())]
        if order != self.tab_order:
            self.tab_order = order
            try:
                self._save_settings()
            except OSError:
                pass

    def _navigation_rail(self):
        """The tabs on their own band across the window, above the pages and the VR Preview, so they
        keep their place whichever tab is open. Row one: the tabs, then the open tab's own buttons and
        the tabs' lock at the right end. Row two: the open tab's sub-tabs (Systems' parts, Settings'
        two). Each place is as big as the largest thing it shows, so nothing moves or resizes between tabs."""
        rail = self.navigation_rail = QFrame(objectName='navigationShell')
        grid = QGridLayout(rail)
        grid.setContentsMargins(10, 8, 10, 2)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(0)
        # Equal sides: the tabs are centred on the window.
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(2, 1)

        def stack(*widgets, align=Qt.AlignmentFlag.AlignCenter):
            pages = QStackedWidget()
            for widget in widgets:
                page = QWidget()
                line = QHBoxLayout(page)
                line.setContentsMargins(0, 0, 0, 0)
                if widget is not None:
                    line.addWidget(widget, 0, align)
                pages.addWidget(page)
            return pages

        right = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        grid.addWidget(self.tabs.tabBar(), 0, 1, Qt.AlignmentFlag.AlignCenter)
        self.tab_actions = stack(None, self.add_widget_button, self.frame_refresh_button, align=right)
        end = QWidget()
        line = QHBoxLayout(end)
        line.setContentsMargins(0, 0, 0, 0)
        line.setSpacing(10)
        line.addWidget(self.tab_actions, 1)
        line.addWidget(self.tabs_lock, 0, right)
        # Both sides the same to the layout (an empty one on the left), so the tabs stay centred.
        start = QWidget()
        for side in (start, end):
            side.setMinimumWidth(end.minimumSizeHint().width())
            side.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        grid.addWidget(start, 0, 0)
        grid.addWidget(end, 0, 2)
        self.subtabs = stack(None, self.frame_switch, self.settings_tabs.tabBar(), self.module_switch)
        grid.addWidget(self.subtabs, 1, 1)
        return rail

    def _tabs_menu(self):
        menu = QMenu(self)
        menu.addAction('Lock Tabs' if self.tabs.tabBar().isMovable() else 'Unlock Tabs to Rearrange', self._toggle_tabs_lock)
        return menu

    def _toggle_tabs_lock(self):
        bar = self.tabs.tabBar()
        unlocked = not bar.isMovable()
        bar.setMovable(unlocked)
        kind = 'unlock' if unlocked else 'lock'
        tip = 'Lock the tabs in place' if unlocked else 'Unlock the tabs to rearrange them'
        self.tabs_lock.setToolTip(tip)
        self.tabs_lock.setAccessibleName(tip)
        self.tabs_lock.setIcon(action_icon(kind, self.colors['text' if unlocked else 'accent']))
        self._symbol_buttons = [(button, kind if button is self.tabs_lock else old)
                                for button, old in self._symbol_buttons]

    def _tab_changed(self, _index):
        tab = self._current_tab()
        self.tab_actions.setCurrentIndex(1 if tab == TAB_DASHBOARD else 2 if tab in SHARED_PAGE_TABS else 0)
        self.subtabs.setCurrentIndex({TAB_FRAME: 1, TAB_SETTINGS: 2, TAB_MODULES: 3}.get(tab, 0))
        self._place_preview_handle()
        self._place_files_panel()
        if tab == TAB_DASHBOARD and self.isVisible():
            self._update_dashboard_widgets()
            self.refresh_dashboard_widgets()
        if self.isVisible() and (tab == TAB_UTILITIES or tab == TAB_DASHBOARD and 'files' in self.dashboard_widgets):
            self._refresh_pc_files()
            self._refresh_frame_files()
        QTimer.singleShot(0, self._activate_shared_page)

    def closeEvent(self, event: QCloseEvent):
        # The window is its own process: closing it ends the process, which gives back the web
        # views' memory, and the tray stays. With Settings → PC App → Keep Running in the Tray
        # off, or no tray, it ends FrameWork PC (the companion service keeps running either way).
        event.accept()
        QApplication.instance().exit(0 if self.close_to_tray and self.in_tray else tray.QUIT_ALL)

    def open_window(self, minimized=False):
        self._start_minimized = minimized
        if not self.isVisible() and not self._frame_view_ready:
            # Chromium recreates a visible Wayland parent when its view first loads.
            # Prepare it while hidden, then show the already-rendered window once.
            self._waiting_to_show = True
            self._create_frame_view()
            return
        self._show_window()

    def _show_window(self):
        if self._start_minimized:
            self.showMinimized()
            return
        if self.isMinimized():
            self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized)
        self.show()
        self.refresh_theme()
        if self._current_tab() == TAB_FRAME:
            self.open_frame_controls()
        self.raise_()
        self.activateWindow()
        self._run_startup_checks()

    def _run_startup_checks(self):
        # Each time the window is brought forward; the Setup Guide and install check once per window.
        if not self._startup_install_checked:
            self._startup_install_checked = True
            self.setup_guide.resume()
            QTimer.singleShot(1000, self._check_frame_installation)
        QTimer.singleShot(2000, self.check_for_updates)
        QTimer.singleShot(1800, self.check_conflicts)

    def changeEvent(self, event):
        super().changeEvent(event)
        # A window started minimized (no tray) runs its startup checks when it is first restored. Wayland
        # does not report minimizing, so being restored is: in front (active) and not known to be minimized.
        if (getattr(self, '_start_minimized', False)
                and event.type() in (QEvent.Type.WindowStateChange, QEvent.Type.ActivationChange)
                and self.isVisible() and self.isActiveWindow() and not self.isMinimized()):
            self._start_minimized = False
            self._run_startup_checks()

    def _remember_geometry(self):
        geometry = bytes(self.saveGeometry().toBase64()).decode('ascii')
        if geometry != self.window_geometry:
            self.window_geometry = geometry
            try:
                self._save_settings()
            except OSError:
                pass

    def _shutdown(self):
        # Every way the window process ends passes here (closing, Quit in the tray, an update).
        self._remember_geometry()
        self.status_timer.stop()
        self.theme_timer.stop()
        self.update_timer.stop()
        self.dashboard_timer.stop()
        frame_link(self).stop()
        if self.update_process:
            self.update_process.blockSignals(True)
            self.update_process.kill()
            self.update_process = None
        for job in getattr(self, 'transfer_jobs', ()):
            if job.get('task'):
                job['task'].stop()
        if self.frame_bridge:
            self.frame_bridge.stop()
        if self.preview_bridge:
            self.preview_bridge.stop()
        for process in tuple(self.utility_processes):
            process.blockSignals(True)
            process.kill()
            process.waitForFinished(500)


def main(argv=None):
    """The window process (--window, started by the tray); anything else runs the tray."""
    argv = sys.argv[1:] if argv is None else argv
    if '--window' not in argv:
        return tray.run(argv)
    parser = argparse.ArgumentParser(description='FrameWork PC companion window')
    parser.add_argument('--window', action='store_true')
    parser.add_argument('--in-tray', action='store_true', help='the tray keeps running after it closes')
    parser.add_argument('--reopened', action='store_true', help='reopened after a PC companion update')
    parser.add_argument('--minimized', action='store_true', help='start with the window minimized')
    args = parser.parse_args(argv)
    # The embedded Frame Controls page is a local file. Keep Chromium from probing the
    # network on its own (device discovery multicast, background requests).
    os.environ.setdefault('QTWEBENGINE_CHROMIUM_FLAGS',
                          '--disable-features=MediaRouter,DialMediaRouteProvider --disable-background-networking')
    app = tray.application()
    # Before the window first appears, so KWin applies the remembered place to it.
    ensure_window_rule()
    # The tray brings this window forward, or asks it to quit, through this socket.
    server = QLocalServer(app)
    name = tray.window_socket_name()
    if not server.listen(name):
        QLocalServer.removeServer(name)
        server.listen(name)
    window = Window(in_tray=args.in_tray, start_minimized=args.minimized)
    if args.reopened:
        window.message.setText(f'FrameWork PC {SOURCE_VERSION} is installed and running.')
    server.newConnection.connect(lambda: _activate(server, window))
    return app.exec()


def _activate(server, window):
    while server.hasPendingConnections():
        client = server.nextPendingConnection()
        def received(socket=client):
            message = bytes(socket.readAll())
            if message == b'quit':
                QApplication.instance().quit()
            else:
                window.open_window()
            socket.disconnectFromServer()
        if client.bytesAvailable():
            received()
        else:
            client.readyRead.connect(received)


if __name__ == '__main__':
    sys.exit(main())
