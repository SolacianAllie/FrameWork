"""The Frame theme on the PC: colours, the icon and state sync."""
import json
import os
import time
from pathlib import Path
from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication, QComboBox
import hostos
from .common import (BACKGROUND_POLL_SECONDS, ICON_TEMPLATE,
                     frame_state_serial, parse_frame_status, parse_frame_theme)
from .frame_link import frame_link
from .offline import offline_frame, offline_sync
from .saved_theme import install_icon, save_theme
from .widgets import (ACCENT_ICONS, ICON_COLOURS, OctagonButton, SeparatedTabBar, StatusPill, action_icon,
                      render_icon, themed_svg)


def theme_palette(colors, palette):
    """`palette` with the system accent replaced by the theme's. KDE's Breeze style draws keyboard
    focus (a line under a focused tab's name), text selection and links in the desktop's accent
    colour, which no stylesheet rule covers: a purple or blue line under tabs on most desktops."""
    palette = QPalette(palette)
    accent = QColor(colors.get('accent') or '#ff9f43')
    # Dark text on a light accent, white on a dark one.
    on_accent = QColor('#000000' if accent.lightnessF() >= .55 else '#ffffff')
    for group in (QPalette.ColorGroup.Active, QPalette.ColorGroup.Inactive):
        palette.setColor(group, QPalette.ColorRole.Highlight, accent)
        palette.setColor(group, QPalette.ColorRole.HighlightedText, on_accent)
        palette.setColor(group, QPalette.ColorRole.Link, accent)
        palette.setColor(group, QPalette.ColorRole.Accent, accent)
    return palette


CHEVRON = ('<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">'
           '<path d="M6 9.5l6 6 6-6" fill="none" stroke="%s" stroke-width="2.6" stroke-linecap="round" '
           'stroke-linejoin="round"%s/></svg>')


def chevrons(color, folder=None):
    """A down and an up chevron in `color`, as files for the stylesheet (it takes no inline SVG)."""
    folder = Path(folder or os.environ.get('XDG_CACHE_HOME') or hostos.cache_dir().parent) / 'framework-pc'
    folder.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, turn in (('down', ''), ('up', ' transform="rotate(180 12 12)"')):
        path = folder / f'chevron-{name}-{color.lstrip("#").lower()}.svg'
        if not path.exists():
            path.write_text(CHEVRON % (color, turn), encoding='utf-8')
        paths.append(path.as_posix())
    return paths


class ComboListGap(QObject):
    """Watches one dropdown's list window: it opens a few pixels below its button, never over it."""
    GAP = 4

    def __init__(self, combo):
        super().__init__(combo)
        self.combo = combo

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Type.Show:
            below = self.combo.mapToGlobal(self.combo.rect().bottomLeft()).y()
            if watched.y() >= below - 1:
                watched.move(watched.x(), below + self.GAP)
        return False


def polish_popup(widget):
    """A dropdown's list or a menu with rounded corners: its window is made frameless and
    see-through, so the stylesheet's radius is what shows (else a square window shows behind it).
    Called on each dropdown and menu as it is made (an application-wide event filter would see
    objects half made, which crashes PySide); a second call does nothing."""
    if widget.property('fwPolished'):
        return widget
    widget.setProperty('fwPolished', True)
    window = widget.view().parentWidget() if isinstance(widget, QComboBox) else widget
    if window is None:
        return widget
    window.setWindowFlags(window.windowFlags() | Qt.WindowType.FramelessWindowHint |
                          Qt.WindowType.NoDropShadowWindowHint)
    window.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    if isinstance(widget, QComboBox):
        window.installEventFilter(ComboListGap(widget))
    return widget


class ThemeMixin:
    """Part of the PC app's Window (framework_gui.py)."""

    def _apply_icon(self, colors, persist):
        palette = tuple(colors[key] for key in ICON_COLOURS)
        if palette != self._icon_palette:
            icon = render_icon(themed_svg(ICON_TEMPLATE.read_text('utf-8'), colors))
            self.setWindowIcon(icon)
            QApplication.instance().setWindowIcon(icon)
            self.logo.setPixmap(icon.pixmap(48, 48))
            self._icon_palette = palette
        if persist and palette != self._persisted_palette:
            install_icon(colors)
            self._persisted_palette = palette

    def _save_theme(self, name, colors):
        """The theme and the icon in its colours, kept for when the Frame is away."""
        try:
            save_theme(name, colors)
        except OSError as exc:
            self.message.setText('Could not save the theme on this PC: ' + str(exc))
        try:
            self._apply_icon(colors, True)
        except (OSError, ValueError) as exc:
            self.message.setText('Could not update the FrameWork icon: ' + str(exc))

    def apply_theme(self, name, colors, save=False):
        # Called on every Frame state reply (every few seconds; more on the Bracer view). Restyling
        # repolishes every widget, which cost up to 16% of a core with nothing changing.
        applied = (name, tuple(sorted(colors.items())))
        if applied == getattr(self, '_applied_theme', None):
            # The first Frame reply saves it even if the window already shows it.
            if save and applied != getattr(self, '_saved_theme', None):
                self._saved_theme = applied
                self._save_theme(name, colors)
            return
        self._applied_theme = applied
        self.theme_name, self.colors = name, dict(colors)
        c = colors
        if self.frame_view:
            self.frame_view.page().setBackgroundColor(QColor(colors['surface']))
        if self.preview_view:
            self.preview_view.page().setBackgroundColor(QColor(colors['surface']))
        if getattr(self, 'overview_board', None):
            self.overview_board.setProperty('marker_color', colors['selected'])
            self.overview_board.setProperty('marker_edge', colors['focus'])
        app = QApplication.instance()
        if app is not None:
            app.setPalette(theme_palette(colors, app.palette()))
        for combo in self.findChildren(QComboBox):
            polish_popup(combo)
        try:
            c = dict(c, **dict(zip(('chevron-down', 'chevron-up'), chevrons(colors['text']))))
        except OSError:
            c = dict(c, **{'chevron-down': '', 'chevron-up': ''})
        self.setStyleSheet('''
            QWidget#root, QWidget#framePage, QWidget#scrollPage, QScrollArea {
                background: %(surface)s; color: %(text)s; }
            QWidget { color: %(text)s; font-size: 13px; }
            QLabel#appTitle { font-size: 25px; font-weight: 700; }
            QFrame#gripMark { background: %(inactive)s; border-radius: 3px; }
            QLabel#cardGrip:hover QFrame#gripMark { background: %(accent)s; }
            QFrame#dropMarker { background: %(selected)s; border: 2px solid %(focus)s;
                                border-radius: 7px; }
            QLabel#dropMarkerLabel { color: %(text)s; font-weight: 700; font-size: 11px; }
            QFrame#headerStatus { background: %(surface-raised)s; border: 1px solid %(border)s;
                                  border-radius: 12px; }
            QFrame#navigationShell { background: %(surface)s; border: 1px solid %(border)s;
                                     border-radius: 12px; }
            QFrame#updateBanner { background: %(selected)s; border: 1px solid %(accent)s;
                                  border-radius: 10px; }
            QLabel#updateText { color: %(text)s; font-weight: 700; }
            QLabel#dialogHeading { color: %(text)s; font-size: 18px; font-weight: 700; }
            QDialog, QMessageBox, QInputDialog, QFileDialog { background: %(surface)s; color: %(text)s; }
            QProgressBar { background: %(control)s; color: %(text)s; border: 1px solid %(border)s;
                           border-radius: 8px; min-height: 22px; text-align: center; }
            QProgressBar::chunk { background: %(accent)s; border-radius: 7px; }
            QDialog QLabel, QMessageBox QLabel, QInputDialog QLabel, QFileDialog QLabel,
            QCheckBox { color: %(text)s; }
            QFileDialog QTreeView, QFileDialog QListView, QFileDialog QTableView {
                background: %(control)s; color: %(text)s; alternate-background-color: %(surface-raised)s;
                border: 1px solid %(border)s; selection-background-color: %(selected)s;
                selection-color: %(text)s; }
            QComboBox { combobox-popup: 0; background: %(control)s; color: %(text)s;
                border: 1px solid %(border)s; border-radius: 8px; padding: 6px 34px 6px 11px; min-height: 22px; }
            QComboBox:hover { background: %(control-hover)s; }
            QComboBox:focus, QComboBox:on { border-color: %(accent)s; }
            QComboBox:disabled { color: %(inactive)s; }
            QComboBox::drop-down { subcontrol-origin: padding; subcontrol-position: center right;
                width: 30px; border: 0; background: transparent; }
            QComboBox::down-arrow { image: url(%(chevron-down)s); width: 13px; height: 13px; }
            QComboBox::down-arrow:on { image: url(%(chevron-up)s); }
            QComboBox QAbstractItemView { background: %(surface-raised)s; color: %(text)s;
                border: 1px solid %(accent)s; border-radius: 10px; padding: 5px; outline: 0; }
            QComboBox QAbstractItemView::item { min-height: 30px; padding: 2px 10px; border-radius: 7px; }
            QComboBox QAbstractItemView::item:hover { background: %(control-hover)s; }
            QComboBox QAbstractItemView::item:selected { background: %(selected)s; color: %(text)s; }
            QFileDialog QToolButton { background: %(control)s; color: %(text)s;
                border: 1px solid %(border)s; border-radius: 7px; padding: 5px; }
            QFileDialog QToolButton:hover { background: %(control-hover)s; }
            QFileDialog QSplitter::handle { background: %(border)s; }
            QPlainTextEdit, QTextBrowser { background: %(control)s; color: %(text)s; border: 1px solid %(border)s;
                             border-radius: 8px; padding: 8px; }
            QLabel#filePaneTitle { font-weight: 700; color: %(text)s; }
            QFrame#fileTreeFrame, QTreeWidget#transferQueue, QListWidget#dashboardFiles {
                background: %(control)s; color: %(text)s; border: 1px solid %(border)s;
                border-radius: 8px; alternate-background-color: %(surface-raised)s; }
            QTreeWidget#fileTree { background: %(control)s; color: %(text)s; border: 0;
                alternate-background-color: %(surface-raised)s; }
            QTreeWidget::item:selected, QListWidget#dashboardFiles::item:selected {
                background: %(selected)s; color: %(text)s; }
            QListWidget#dashboardFiles::item { padding: 4px 6px; }
            QHeaderView::section { background: %(surface-raised)s; color: %(text)s;
                                   border: 0; border-bottom: 1px solid %(border)s; padding: 6px; }
            QLabel#batteryPercent { font-weight: 700; }
            QLabel#metric { font-size: 21px; font-weight: 700; color: %(accent)s; }
            QLabel#reading { font-weight: 600; }
            QProgressBar#readingMeter { border: 0; border-radius: 4px; background: %(control)s;
                min-height: 8px; max-height: 8px; }
            QPushButton#choice { padding: 6px 4px; }
            QProgressBar#readingMeter::chunk { background: %(accent)s; border-radius: 4px; }
            QPushButton[active="true"] { background: %(selected)s; border: 1px solid %(accent)s; }
            QLabel#muted { color: %(inactive)s; }
            QLabel#settingsLabel { color: %(text)s; font-weight: 600; }
            QLabel#conflictsStatus { color: %(text)s; background: %(control)s; border: 1px solid %(border)s;
                                     border-radius: 8px; padding: 10px 12px; }
            QFrame#card { background: %(surface-raised)s; border: 1px solid %(border)s; border-radius: 12px; }
            QFrame#dashboardDevice { background: %(surface)s; border: 1px solid %(border)s; border-radius: 8px; }
            QLabel#cardHeading { color: %(text)s; font-size: 16px; font-weight: 700; }
            QFrame#cardDivider { background: %(border)s; border: 0; }
            QPushButton { background: %(control)s; color: %(text)s; border: 1px solid %(border)s;
                          border-radius: 8px; padding: 9px 15px; font-weight: 600; }
            QPushButton:hover { background: %(control-hover)s; }
            QPushButton:disabled { color: %(inactive)s; }
            QPushButton#danger { border-color: %(accent)s; }
            QPushButton#symbolAction { padding: 0; }
            QPushButton#previewHandle { padding: 0; background: %(surface-raised)s; border: 1px solid %(accent)s;
                                        border-radius: 9px; }
            QPushButton#previewHandle:hover { background: %(control-hover)s; }
            QPushButton#cardChevron { padding: 0; border: 0; border-radius: 7px; background: transparent; }
            QPushButton#cardChevron:hover { background: %(control-hover)s; }
            QPushButton#transferArrow { font-size: 22px; font-weight: 700; color: %(accent)s;
                                        padding: 0; border-color: %(accent)s; }
            QPushButton:focus, QLineEdit:focus, QDoubleSpinBox:focus { border: 2px solid %(focus)s; }
            QLineEdit, QDoubleSpinBox { background: %(control)s; border: 1px solid %(border)s;
                        border-radius: 7px; padding: 7px; }
            QTabWidget::pane { background: %(surface)s; border: 0; }
            QTabWidget::tab-bar { alignment: center; }
            QTabBar::tab { background: %(surface-raised)s; color: %(inactive)s; padding: 8px 14px;
                           margin: 0 5px 6px 5px; border: 1px solid %(accent-soft)s;
                           border-radius: 9px; font-size: 14px; font-weight: 650; }
            QTabBar::tab:selected { color: %(text)s; background: %(selected)s; border: 1px solid %(accent)s;
                                    border-bottom: 3px solid %(accent)s; }
            QTabBar::tab:hover:!selected { color: %(text)s; border-color: %(accent)s; }
            QTabBar QToolButton { background: %(control)s; border: 1px solid %(accent-soft)s; border-radius: 7px;
                                  margin: 2px 1px 8px 1px; }
            QTabBar QToolButton:hover { background: %(control-hover)s; }
            QTabBar QToolButton:disabled { background: %(surface)s; border-color: %(border)s; }
            QWidget#settingsGroup, QWidget#groupBlock { background: transparent; }
            QLabel#groupTitle { color: %(inactive)s; font-size: 11px; font-weight: 750; letter-spacing: 1px; }
            QLabel#groupAside { color: %(inactive)s; font-size: 12px; }
            QFrame#groupBody { background: %(surface-raised)s; border: 1px solid %(border)s; border-radius: 12px; }
            QFrame#groupLine { background: %(control)s; border: 0; margin: 0 1px; }
            QWidget#settingRow { background: transparent; }
            QLabel#rowLabel { color: %(text)s; font-size: 14px; font-weight: 650; }
            QLabel#rowHint { color: %(inactive)s; font-size: 12px; }
            QLabel#folderPath { color: %(text)s; font-size: 12px; }
            QLabel#pill { background: %(surface)s; border: 1px solid %(border)s; border-radius: 11px;
                          padding: 3px 11px; font-size: 12px; }
            QPushButton#primary { background: %(selected)s; border-color: %(accent)s; }
            QScrollBar:vertical { background: %(surface)s; width: 10px; }
            QScrollBar::handle:vertical { background: %(scroll-thumb)s; border-radius: 5px; }
            QScrollBar:horizontal { background: %(surface)s; height: 10px; }
            QScrollBar::handle:horizontal { background: %(scroll-thumb)s; border-radius: 5px; }
            QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; border: 0; }
            QScrollBar::add-page, QScrollBar::sub-page { background: none; }
            QAbstractScrollArea::corner { background: %(surface)s; border: 0; }
            QMenu { background: %(surface-raised)s; border: 1px solid %(border)s; border-radius: 10px;
                padding: 5px; }
            QMenu::item { padding: 7px 18px 7px 12px; border-radius: 7px; }
            QMenu::item:selected { background: %(selected)s; }
            QMenu::separator { height: 1px; background: %(border)s; margin: 4px 8px; }
            QMenu::item:disabled { color: %(inactive)s; background: transparent; font-style: italic; }
        ''' % c)
        QApplication.instance().setStyleSheet(self.styleSheet())
        self.overview_board.setProperty('marker_color', colors['selected'])
        self.overview_board.setProperty('marker_edge', colors['focus'])
        for item in self.overview_board.cards:
            item.resize_handle.update()
            item.set_chevron_color(colors['accent'])
            if getattr(item, 'icon', None) is not None:
                item.icon.set_colors(colors)
        for bar in self.findChildren(SeparatedTabBar):
            bar.set_separator_color(colors['accent-soft'])
        for status in self.findChildren(StatusPill):
            status.set_accent(colors['accent'])
        for button, kind in self._symbol_buttons:
            if isinstance(button, OctagonButton):
                button.set_colors(colors)
            else:
                button.setIcon(action_icon(kind, colors['accent'] if kind in ACCENT_ICONS else colors['text']))
        self.power_mark.set_state(*self.power_mark.state, colors)
        if save:
            self._saved_theme = applied
            self._save_theme(name, colors)
        else:
            try:
                self._apply_icon(colors, False)
            except (OSError, ValueError) as exc:
                self.message.setText('Could not update the FrameWork icon: ' + str(exc))
        self._set_frame_status(self.connection_label.text() == 'Connected', self._battery)
        self._update_dashboard_widgets()

    def _apply_config_theme(self, config):
        try:
            name, colors = parse_frame_theme(json.dumps(config).encode())
        except (ValueError, KeyError, TypeError):
            return
        self.apply_theme(name, colors, save=True)

    def _theme_from_state(self, state):
        self._apply_config_theme(state['config'])
        try:
            custom = state['config']['modules']['customization']
            folders_changed = False
            for kind, field in (('transfer', 'transfer_folder'), ('logs', 'logs_folder'),
                                ('boot_videos', 'movie_folder'), ('splash_images', 'splash_folder')):
                value = custom.get(field)
                if isinstance(value, str) and self._valid_frame_folder(value):
                    folders_changed |= self.frame_content_folders[kind] != value
                    self.frame_content_folders[kind] = value
                    edit = self.content_folder_edits['frame'][kind]
                    if not edit.hasFocus():
                        edit.setText(value)
            if not self._frame_folder_pending:
                self._frame_home_default()
            self._sync_pc_folder(state['config'])
            if folders_changed:
                self._save_settings()
            self._update_dashboard_widgets()
            if self.isVisible() and time.monotonic() - self._last_conflict_check > 60:
                self.check_conflicts()
        except (ValueError, KeyError, TypeError):
            pass

    def refresh_theme(self):
        if self.theme_request is not None:
            return
        # In the tray nothing is on screen to keep fresh; check far less often.
        now = time.monotonic()
        if not self.isVisible() and now - getattr(self, '_theme_polled', -1e9) < BACKGROUND_POLL_SECONDS:
            return
        self._theme_polled = now
        host = self.frame_host
        revision = offline_frame(self).revision
        self.theme_request = frame_link(self).call(host, {'id': 1, 'action': 'desktop_status', 'arg': {}},
                                                   lambda code, reply: self._theme_finished(code, reply, host, revision), 5000)

    def _theme_finished(self, code, reply, host, revision):
        self.theme_request = None
        store = offline_frame(self)
        if host != self.frame_host or (code == 0 and revision != store.revision):
            QTimer.singleShot(0, self.refresh_theme)
            return
        try:
            if code != 0:
                raise RuntimeError('Frame connection or control service unavailable')
            config, name, colors, battery, version = parse_frame_status(reply)
            self._frame_state_changed(frame_state_serial(reply))
            first = self.frame_config is None
            if store.host != host or store.state is None:
                store.remember(host, {'config': config, 'version': version})
            else:
                store.remember_config(host, config)
            if version != self.frame_version:
                frame_link(self).updated(host)
            store.remember_version(host, version)
            self.frame_version = store.known_version(host)
            self._refresh_update_offer()
            self.frame_config = config
            if store.has_pending(host):
                self.frame_config = store.shown(host, {'config': config})['config']
                name, colors = parse_frame_theme(json.dumps(self.frame_config).encode())
            self.apply_theme(name, colors, save=True)
            self._set_frame_status(True, battery)
            if not self._frame_folder_pending:
                self._frame_home_default()
            self._sync_pc_folder(self.frame_config)
            if first:
                # The widgets' readings need the Frame's settings: fetch them as soon as they
                # arrive, not at the next 15-second refresh.
                self.refresh_dashboard_widgets()
        except (ValueError, KeyError, TypeError, RuntimeError):
            self._set_frame_status(False)
            self._frame_state_changed(None, online=False)
            self._refresh_update_offer()

    def _frame_state_changed(self, serial, online=True):
        """Keeps the embedded Frame Controls page in step with the headset: a changed state
        serial (or the Frame answering again) refreshes it; going quiet marks it offline."""
        was_online = getattr(self, '_frame_online', None)
        self._frame_online = online
        if online and getattr(self, '_pairing_checked', None) != self.frame_host:
            self._refresh_pairing()
        # Panel and Bracer changes made while the Frame was away go to it now.
        if online and offline_frame(self).has_pending(self.frame_host):
            offline_sync(self).start()
        if not self.frame_view or not self._frame_view_ready:
            self._frame_serial = serial if online else None
            return
        if was_online != online:
            self.frame_view.page().runJavaScript('window.FrameWorkUI?.connection?.(' + json.dumps(online) + ')')
            if self.preview_view:
                self.preview_view.page().runJavaScript('window.FrameWorkUI?.connection?.(' + json.dumps(online) + ')')
        if not online:
            return
        previous = getattr(self, '_frame_serial', None)
        self._frame_serial = serial
        if (was_online is False or (serial is not None and previous is not None and serial != previous) or
                not getattr(self.frame_bridge, '_state_loaded', True)) and self.frame_bridge:
            self.frame_bridge.refresh()
