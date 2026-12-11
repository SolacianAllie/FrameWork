"""The Systems tab (once Frame Controls): the shared Frame UI in its web views and the VR preview."""
import json
import sys
import time
from PySide6.QtCore import QEasingCurve, QPoint, QRect, QTimer, QUrl, QVariantAnimation, Qt
from PySide6.QtGui import QColor
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget
from .bridge import FrameBridge
from .widgets import SeparatedTabBar, action_icon
from .common import HERE, SETTINGS_FRAMEWORK, TAB_FRAME, TAB_MODULES, TAB_SETTINGS


class FrameViewMixin:
    """Part of the PC app's Window (framework_gui.py)."""

    # Frame Controls' tabs: the shared page's view name (FrameWorkUI.setView), its tab and tooltip.
    FRAME_VIEWS = {'panel': ('Panel', 'The FrameWork Panel and its modules'),
                   'bar': ('Bar', 'The Command Bar: its items, sizes and docking'),
                   'bracer': ('Bracers', 'The FrameWork Bracers: their look, a preview, and tests in the headset'),
                   'visor': ('Visor', 'The Visor: its edges, modules, eye tracking and button chord, and a map of the view'),
                   'screens': ('Monitors', 'PC capture, monitor placement and Frame integration')}
    # The Frame's modules, each its Panel page (the Modules tab; Monitors is a system, above).
    MODULE_VIEWS = {'home': ('Apps', 'Your apps and folders on the Panel'),
                    'cooling': ('Cooling', 'Fan and performance profiles'),
                    'diagnostics': ('Diagnostics', 'Temperatures, load, network and incidents'),
                    'devices': ('Devices', 'Controllers, trackers and Bluetooth'),
                    'controls': ('Controls', 'Aux button, controller knocks and headset taps'),
                    'customization': ('Customization', 'Themes, keyboard settings, the room and startup'),
                    'capture': ('Capture', 'Recording what you see, and screenshots'),
                    'playspaces': ('Playspaces', 'Named playspaces, Room-scale or Seated, and Travel Mode')}

    def _modules_page(self):
        """The Modules tab: its sub-tabs are on the navigation rail's second row; the page is the
        shared Frame view, as on Systems and Settings."""
        self.module_switch = SeparatedTabBar(objectName='moduleSwitch')
        self.module_switch.setDrawBase(False)
        self.module_switch.setExpanding(False)
        for name, tip in self.MODULE_VIEWS.values():
            self.module_switch.setTabToolTip(self.module_switch.addTab(name), tip)
        self.module_switch.currentChanged.connect(lambda _index: self._activate_shared_page())
        self.modules_surface = QWidget(objectName='frameSurface')
        self.modules_surface.setMinimumHeight(360)
        return self.modules_surface

    def _module_view_name(self):
        return list(self.MODULE_VIEWS)[max(0, self.module_switch.currentIndex())]

    def _frame_panel(self):
        page = QWidget(objectName='framePage')
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        self.frame_view = None
        self.frame_bridge = None
        # The Frame's parts set up from here: the FrameWork Panel, its Command Bar, the Bracer and the
        # Visor. Their tabs are on the navigation rail's second row (Window._navigation_rail).
        self.frame_switch = SeparatedTabBar(objectName='frameSwitch')
        self.frame_switch.setDrawBase(False)
        self.frame_switch.setExpanding(False)
        for name, tip in self.FRAME_VIEWS.values():
            self.frame_switch.setTabToolTip(self.frame_switch.addTab(name), tip)
        self.frame_switch.currentChanged.connect(self._frame_view_switched)
        self.frame_surface = QWidget(objectName='frameSurface')
        self.frame_surface.setMinimumHeight(360)
        surface_layout = QVBoxLayout(self.frame_surface)
        self.frame_placeholder = QLabel('Select this tab to configure the Frame.', objectName='muted')
        self.frame_placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        surface_layout.addWidget(self.frame_placeholder, 1)
        layout.addWidget(self.frame_surface, 1)
        return page

    def _frame_view_name(self):
        return list(self.FRAME_VIEWS)[max(0, self.frame_switch.currentIndex())]

    def _frame_view_switched(self, _index):
        self._activate_shared_page()

    def _shared_surface(self):
        tab = self._current_tab()
        if tab == TAB_FRAME:
            return self.frame_surface
        if tab == TAB_SETTINGS and self.settings_tabs.currentIndex() == SETTINGS_FRAMEWORK:
            return self.settings_surface
        if tab == TAB_MODULES:
            return self.modules_surface
        return None

    def _position_frame_view(self):
        if self.frame_view:
            surface = self._shared_surface()
            if surface is not None:
                self.frame_view.setGeometry(QRect(surface.mapTo(self.tabs, QPoint()), surface.size()))
            else:
                self.frame_view.setGeometry(0, 0, 1, 1)
        if self.preview_view:
            self.preview_view.resize(self.preview_surface.size())
        self._place_preview_handle()

    def _sync_preview_page(self):
        if not self.preview_view:
            return
        shown = self._current_tab() == TAB_FRAME and not self.preview_collapsed
        command = 'window.FrameWorkUI?.desktopVisibility?.(' + json.dumps(shown) + ')'
        if shown:
            command += ';window.FrameWorkUI?.setView?.(' + json.dumps(self._frame_view_name()) + ')'
        self.preview_view.page().runJavaScript(command)

    def _activate_shared_page(self):
        tab = self._current_tab()
        # Monitors' settings sit beside the PC's display arrangement (12-monitors.js), as the other
        # parts sit beside their VR Preview.
        preview = tab == TAB_FRAME and not self.preview_collapsed
        if self._preview_slide is None:
            self.preview_area.setVisible(preview)
        if preview:
            self._create_preview_view()
        self._sync_preview_page()
        if self.frame_view:
            self.frame_view.page().runJavaScript('window.FrameWorkUI?.desktopVisibility?.(' +
                json.dumps(self._shared_surface() is not None) + ')')
        if self._shared_surface() is None:
            if self.frame_view:
                self.frame_view.lower()
            self._position_frame_view()
            return
        self._create_frame_view()
        if tab == TAB_FRAME:
            view = self._frame_view_name()
            command = 'window.FrameWorkUI?.setView?.(' + json.dumps(view) + ')'
            self.preview_lock.hide()   # until this view's page says what its lock is
            self.preview_title.setText('Monitors · Display Arrangement' if view == 'screens' else
                                       self.FRAME_VIEWS[view][0] + ' · VR Preview')
        else:
            page = 'manage' if tab == TAB_SETTINGS else self._module_view_name()
            command = 'window.FrameWorkUI?.openPage?.(' + json.dumps(page) + ')'
        if self._frame_view_ready:
            self.frame_view.page().runJavaScript(command)
        self._position_frame_view()
        self.frame_view.raise_()
        QTimer.singleShot(0, self._position_frame_view)

    # ---- Folding the VR Preview away: the handle on its left edge, half-way down, slides it to the
    # window's right edge and stays there at the same height (folded, the settings pane has the
    # window's width); pressed again, it slides the preview back out. Remembered in gui.json. ----
    _preview_slide = None
    PREVIEW_SLIDE_MS = 220

    def toggle_preview(self):
        self.expand_preview() if self.preview_collapsed else self.collapse_preview()

    def collapse_preview(self):
        if self.preview_collapsed or self._preview_slide is not None:
            return
        self._set_preview_collapsed(True)
        self._preview_width = self.preview_area.width()
        self._slide_preview(self._preview_width, 0, lambda: (self.preview_area.hide(), self._activate_shared_page()))

    def expand_preview(self):
        if not self.preview_collapsed or self._preview_slide is not None:
            return
        self._set_preview_collapsed(False)
        sizes = self.workspace_splitter.sizes()
        target = getattr(self, '_preview_width', 0) or max(380, sum(sizes) * 2 // 5)
        self.preview_area.setMaximumWidth(0)
        self.preview_area.show()
        self._activate_shared_page()
        self._slide_preview(0, target, None)

    def _place_preview_handle(self):
        """On Systems, the handle straddles the line between the settings pane and the preview (or,
        folded, the pane's right edge), half-way down; it rides that line while the preview slides."""
        handle = getattr(self, 'preview_handle', None)
        if handle is None:
            return
        if self._current_tab() != TAB_FRAME:
            handle.hide()
            return
        host = handle.parentWidget()
        pane = self.workspace_splitter.widget(0)
        left = pane.mapTo(host, QPoint()).x() + pane.width()
        if self.preview_area.isVisible() and self.preview_area.width() > 0:
            left = (left + self.preview_area.mapTo(host, QPoint()).x()) // 2
        top = self.workspace_splitter.mapTo(host, QPoint()).y()
        x = min(left - handle.width() // 2, host.width() - handle.width() - 2)
        handle.move(x, top + (self.workspace_splitter.height() - handle.height()) // 2)
        handle.show()
        handle.raise_()

    def _set_preview_collapsed(self, collapsed):
        self.preview_collapsed = collapsed
        self._paint_preview_handle()
        try:
            self._save_settings()
        except OSError:
            pass

    def _paint_preview_handle(self):
        """> slides the preview away to the right; < brings it back."""
        collapsed = self.preview_collapsed
        kind = 'chevron_left' if collapsed else 'chevron_right'
        tip = 'Show the VR Preview' if collapsed else 'Hide the VR Preview'
        self.preview_handle.setToolTip(tip)
        self.preview_handle.setAccessibleName(tip)
        self.preview_handle.setIcon(action_icon(kind, self.colors['accent']))
        self._symbol_buttons = [(button, kind if button is self.preview_handle else old)
                                for button, old in self._symbol_buttons]

    def _slide_preview(self, start, end, done):
        """Narrows or widens the preview between `start` and `end` pixels (its minimum is lifted
        meanwhile), the settings pane taking the rest, then puts its normal limits back."""
        self.preview_surface.setMinimumWidth(0)
        self.preview_area.setMinimumWidth(0)
        slide = QVariantAnimation(self)
        slide.setStartValue(int(start))
        slide.setEndValue(int(end))
        slide.setDuration(self.PREVIEW_SLIDE_MS)
        slide.setEasingCurve(QEasingCurve.Type.OutCubic)
        total = sum(self.workspace_splitter.sizes())

        def step(width):
            # Its maximum bounds the preview's own minimum size; the sizes move the split.
            self.preview_area.setMaximumWidth(int(width))
            self.workspace_splitter.setSizes([max(0, total - int(width)), int(width)])
            self._position_frame_view()
        slide.valueChanged.connect(step)

        def finished():
            self._preview_slide = None
            self.preview_area.setMaximumWidth(16777215)
            self.preview_surface.setMinimumWidth(360)
            if done:
                done()
            else:
                whole = sum(self.workspace_splitter.sizes())
                self.workspace_splitter.setSizes([max(0, whole - int(end)), int(end)])
            QTimer.singleShot(0, self._position_frame_view)
        slide.finished.connect(finished)
        self._preview_slide = slide
        slide.start()

    def _edit_lock(self, view, unlocked, label):
        """The preview page's lock for `view` (None: it has none): shown in the preview's header."""
        if view is None or view != self._frame_view_name():
            self.preview_lock.hide()
            return
        kind = 'unlock' if unlocked else 'lock'
        tip = ('Lock ' if unlocked else 'Unlock ') + label
        self.preview_lock.setToolTip(tip)
        self.preview_lock.setAccessibleName(tip)
        self.preview_lock.setIcon(action_icon(kind, self.colors['text' if unlocked else 'accent']))
        self._symbol_buttons = [(button, kind if button is self.preview_lock else old)
                                for button, old in self._symbol_buttons]
        self.preview_lock.show()

    def _toggle_edit_lock(self):
        if self.preview_view:
            self.preview_view.page().runJavaScript('window.FrameWorkUI?.toggleEditLock?.()')

    def _create_preview_view(self):
        if self.preview_view:
            return
        self.preview_view = QWebEngineView(self.preview_surface)
        # Laid out in its surface, so it is always exactly the surface's size: resized only with the
        # window, it kept an older, taller size when the tab rows changed, and the surface cut off
        # its bottom (the rail's Settings button).
        fill = self.preview_surface.layout() or QVBoxLayout(self.preview_surface)
        fill.setContentsMargins(0, 0, 0, 0)
        fill.addWidget(self.preview_view)
        self.preview_view.page().setBackgroundColor(QColor(self.colors['surface']))
        channel = QWebChannel(self.preview_view.page())
        self.preview_bridge = FrameBridge(self, self.preview_view)
        channel.registerObject('frameBridge', self.preview_bridge)
        self.preview_view.page().setWebChannel(channel)
        self.preview_channel = channel
        self._watch_web_view(self.preview_view, 'preview')
        html = self._frame_html('preview')
        self.preview_view.setHtml(html, QUrl.fromLocalFile(str(HERE / 'frame_panel.html')))
        self.preview_view.show()

    def _frame_html(self, role):
        script = HERE / 'main_ui.js' if (HERE / 'main_ui.js').exists() else HERE.parent / 'modules/dock_folders/main_ui.js'
        return (HERE / 'frame_panel.html').read_text('utf-8').replace('__FRAMEWORK_SCRIPT__',
            QUrl.fromLocalFile(str(script)).toString()).replace('__FRAMEWORK_ROLE__', role).replace(
                '__FRAMEWORK_VIEW__', self._frame_view_name())

    def _create_frame_view(self):
        if self.frame_view:
            return
        self.frame_placeholder.setText('Loading Frame controls…')
        # A sibling of the tab pages stays mapped behind them. WebEngine's first
        # visible native surface no longer forces a Wayland top-level remap.
        self.frame_view = QWebEngineView(self.tabs)
        self.frame_view.page().setBackgroundColor(QColor(self.colors['surface']))
        self.frame_channel = QWebChannel(self.frame_view.page())
        self.frame_bridge = FrameBridge(self, self.frame_view)
        self.frame_channel.registerObject('frameBridge', self.frame_bridge)
        self.frame_view.page().setWebChannel(self.frame_channel)
        html = self._frame_html('controls')
        self._position_frame_view()
        self.frame_view.show()
        self.frame_view.lower()
        view = self.frame_view
        self._watch_web_view(view, 'controls')
        view.loadFinished.connect(lambda ok: self._frame_view_loaded(view, ok))
        view.setHtml(html, QUrl.fromLocalFile(str(HERE / 'frame_panel.html')))

    # Chromium draws each web view in a render process (and a GPU process). They can end under the
    # window, for example when SteamVR takes the GPU as it starts, which left Frame Controls and the
    # VR Preview blank until the window was closed. An ended view is loaded again, and the reason
    # goes to the journal. Four ends within a minute stop that, and Refresh tries again.
    WEB_VIEW_RETRIES = 4

    def _watch_web_view(self, view, role):
        view.page().renderProcessTerminated.connect(
            lambda status, code, view=view, role=role: self._web_view_ended(view, role, status, code))

    def _web_view_ended(self, view, role, status, code):
        if view not in (self.frame_view, self.preview_view):
            return  # closed on purpose (dispose)
        now = time.monotonic()
        ends = [t for t in getattr(self, '_web_view_ends', {}).get(role, []) if now - t < 60] + [now]
        self._web_view_ends = {**getattr(self, '_web_view_ends', {}), role: ends}
        reason = getattr(status, 'name', str(status))
        print(f'FrameWork PC: the {role} view\'s render process ended ({reason}, exit {code})', file=sys.stderr, flush=True)
        if view is self.frame_view:
            self._frame_view_ready = False
        if len(ends) > self.WEB_VIEW_RETRIES:
            self.message.setText('Systems stopped drawing. Select Refresh to try again.')
            return
        QTimer.singleShot(1000, lambda: self._reload_web_view(view, role))

    def _reload_web_view(self, view, role):
        if view not in (self.frame_view, self.preview_view):
            return
        view.setHtml(self._frame_html(role), QUrl.fromLocalFile(str(HERE / 'frame_panel.html')))

    def _frame_view_loaded(self, view, ok):
        if view is not self.frame_view:
            return
        self._frame_view_ready = ok
        if ok:
            self.frame_placeholder.hide()
            QTimer.singleShot(500, self._activate_shared_page)
        else:
            self.frame_placeholder.setText('Frame controls could not load. Select Refresh to try again.')
        if self._waiting_to_show:
            self._waiting_to_show = False
            # Realize the WebEngine surface in its tab before the top-level
            # Wayland window is mapped. First activation otherwise remaps it.
            if ok:
                selected = self.tabs.currentIndex()
                self._select_tab(TAB_FRAME)
                QApplication.processEvents()
                self.tabs.setCurrentIndex(selected)
            QTimer.singleShot(100, self._show_window)

    def open_frame_controls(self):
        self._activate_shared_page()
        if self._frame_view_ready and self.frame_bridge:
            self.frame_bridge.refresh()

    def refresh_frame(self):
        self._create_frame_view()
        # Views whose drawing ended start again (see _web_view_ended).
        restarted = False
        for role, view in (('controls', self.frame_view), ('preview', self.preview_view)):
            if view is not None and getattr(self, '_web_view_ends', {}).get(role):
                self._web_view_ends[role] = []
                self._reload_web_view(view, role)
                restarted = restarted or view is self.frame_view
        if not self._frame_view_ready and not restarted:
            self.frame_view.reload()
        self.frame_bridge.refresh()
        if self.preview_bridge:
            self.preview_bridge.refresh()
