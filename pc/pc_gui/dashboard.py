"""The Dashboard tab: its cards, their readings and the widget menu. Each widget is a quick way in
to its part of FrameWork: what it is doing now, and its everyday switches and choices."""
import time
from PySide6.QtCore import QPoint, QSignalBlocker, QTimer, Qt
from PySide6.QtWidgets import (QApplication, QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QMenu, QProgressBar,
                               QPushButton, QVBoxLayout)
from cooling import fan_percent
from customization import theme_catalog
from . import terminal
from .common import (DASHBOARD_BREAKS, DASHBOARD_GRID_PITCH, DASHBOARD_ICONS, DASHBOARD_MODULES, DASHBOARD_READINGS, MODULE_ICON_DIR,
                     SSH_SHARED, TAB_DASHBOARD)
from .widgets import card, ModuleIcon, OverviewBoard, ThemedSwitch, controls_widget, pill, row
from .theme import polish_popup

# Widgets whose readings come from the Frame (dashboard_status), and those that are a Frame module's.
LIVE_WIDGETS = ('cooling', 'diagnostics', 'devices', 'controls', 'capture', 'playspaces')
FRAME_WIDGETS = ('cooling', 'diagnostics', 'devices', 'customization', 'controls', 'capture', 'playspaces')
# Widgets an older Frame cannot answer for (its dashboard_status refuses them): asked again without.
NEWER_WIDGETS = ('capture', 'playspaces')
PERFORMANCE = (('Stock', 'stock'), ('Responsive', 'responsive'), ('Balanced Battery', 'balanced_battery'),
               ('Battery Saver', 'battery_saver'))


def switch_row(col, label, switch):
    """A switch with its name on the left and the switch at the right, as the headset's rows are."""
    switch.setAccessibleName(label)
    line = QHBoxLayout()
    line.setContentsMargins(0, 0, 0, 0)
    caption = QLabel(label)
    caption.setWordWrap(True)
    line.addWidget(caption, 1)
    line.addWidget(switch, 0, Qt.AlignmentFlag.AlignVCenter)
    switch.setFixedWidth(72 + (switch.fontMetrics().horizontalAdvance('Disabling…') + 10 if switch._has_progress else 0))
    col.addLayout(line)
    return switch


class ClipboardHeadline(QLabel):
    """Read the clipboard when its visible preview needs new text. On Wayland a read may
    wait for another application to transfer its selection on the GUI thread."""
    def __init__(self):
        super().__init__('—', objectName='metric')
        self.preview = QLabel('', objectName='reading')
        self.preview.setWordWrap(True)
        self.preview.setTextFormat(Qt.TextFormat.PlainText)
        self.dirty = True
        QApplication.clipboard().dataChanged.connect(self._changed)

    def _changed(self):
        self.dirty = True
        if self.isVisible():
            self._refresh()

    def showEvent(self, event):
        super().showEvent(event)
        self._refresh()

    def _refresh(self):
        if not self.dirty:
            return
        self.dirty = False
        text = QApplication.clipboard().text()
        self.setText(f'{len(text):,} characters' if text else 'Clipboard empty')
        shown = ' '.join(text.split())
        self.preview.setText(shown[:400] + ('…' if len(shown) > 400 else ''))
        self.preview.setVisible(bool(shown))


class DashboardMixin:
    """Part of the PC app's Window (framework_gui.py)."""

    def _save_overview_layout(self):
        board = self.overview_board
        self.card_order['overview'] = [item.card_id for item in board.cards]
        self.card_grid['overview'] = board.grid()
        self.collapsed_cards['overview'] = {item.card_id: item.collapsed for item in board.cards}
        self._save_settings()

    def _save_collapsed(self, section, card):
        self.collapsed_cards.setdefault(section, {})[card.card_id] = card.collapsed
        self._save_settings()

    def apply_dashboard_layout(self, layout):
        self.dashboard_widgets = [name for name, _rect, _collapsed in layout]
        board = self.overview_board
        for name in list(self.dashboard_widget_cards):
            if name not in self.dashboard_widgets:
                self._detach_dashboard_widget(name)
        positions = {}
        for name, rect, collapsed in layout:
            item = self.dashboard_widget_cards.get(name)
            if item is None:
                item = self._new_dashboard_widget(name)
                board.add_card(item, reflow=False)
            if item.collapsed != collapsed:
                item.set_collapsed(collapsed, save=False)
            positions[item.card_id] = rect
        board.set_grid(positions)
        self._place_files_panel()
        self._update_dashboard_widgets()
        self.refresh_dashboard_widgets()
        self._save_overview_layout()

    def _overview(self):
        page, layout = self._scroll_page()
        box, col = card('Connections')
        # One line each, with the same status pills the Frame's Tweaks page uses.
        self.service_label, self.frame_label = pill('off', 'Connecting'), pill('off', 'Connecting')
        self.steam_label, self.steamvr_label = pill(), pill()
        # The Frame's SSH address (Settings → PC App changes it); selectable, to copy.
        self.address_label = QLabel(self.frame_host)
        self.address_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(9)
        grid.setColumnStretch(2, 1)
        for index, (caption, label) in enumerate((('Address', self.address_label), ('PC service', self.service_label),
                                                  ('Frame', self.frame_label), ('Steam', self.steam_label),
                                                  ('SteamVR', self.steamvr_label))):
            grid.addWidget(QLabel(caption, objectName='muted'), index, 0)
            grid.addWidget(label, index, 1)
        col.addLayout(grid)
        # A shell on the Frame, in this PC's own terminal app, with the app's key: beside Refresh.
        self.terminal_button = self._symbol_button('terminal', 'Open a terminal on the Frame', self.open_frame_terminal,
                                                   octagon=True)
        self.terminal_button.setToolTip('Open Terminal: a terminal on this PC, signed in to the Frame over SSH as the PC App is.')
        self.terminal_label = QLabel('', objectName='muted')
        self.terminal_label.setWordWrap(True)
        self.terminal_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.terminal_label.hide()
        col.addWidget(self.terminal_label)
        self.refresh_button = self._symbol_button('refresh', 'Refresh connections', self.refresh_all, octagon=True)
        box.set_header_action(self.terminal_button)
        box.set_header_action(self.refresh_button)
        self.fixed_cards = {'connections': box}

        box, col = card('Desktop Capture')
        box.card_id = 'desktop_capture'
        # Its switches first, right under the header, as on every card.
        self.protection_switch = ThemedSwitch('', progress=True)
        self.protection_switch.setToolTip('Keeps SteamVR Status from taking focus, which hangs the PC desktop capture.')
        self.protection_switch.setEnabled(False)  # until the PC service reports whether it is installed
        self.protection_switch.toggled.connect(self.set_prevention)
        switch_row(col, 'Capture Protection', self.protection_switch)
        self.auto_repair_switch = ThemedSwitch('', progress=True)
        self.auto_repair_switch.setToolTip('Restarts Steam and SteamVR when desktop capture stays stuck, never while a '
                                           'game is running, at most 3 times a day and 30 minutes apart.')
        self.auto_repair_switch.toggled.connect(self.set_auto_repair)
        switch_row(col, 'Auto-Restart When Stuck', self.auto_repair_switch)
        self.capture_label = QLabel('Checking', objectName='metric')
        self.capture_label.setMinimumHeight(32)
        self.capture_reason = QLabel('', objectName='muted')
        self.capture_reason.setWordWrap(True)
        self.hangs_label = QLabel('Stuck captures: —', objectName='muted')
        self.hangs_label.setWordWrap(True)
        col.addWidget(self.capture_label)
        col.addWidget(self.capture_reason)
        col.addWidget(self.hangs_label)
        self.repair_button = QPushButton('Restart Steam and SteamVR', objectName='danger')
        self.repair_button.setToolTip('Closes Steam and SteamVR, then starts both again. Running PC games may be interrupted.')
        self.repair_button.clicked.connect(self.confirm_repair)
        self.repair_label = QLabel('', objectName='muted')
        self.repair_label.setWordWrap(True)
        col.addWidget(self.repair_label)
        self.auto_repair_label = QLabel('', objectName='muted')
        self.auto_repair_label.setWordWrap(True)
        self.auto_repair_label.hide()
        col.addWidget(self.auto_repair_label)
        col.addStretch(1)
        repair_row = row(self.repair_button)
        repair_row.addStretch()
        col.addLayout(repair_row)
        box._finished = True  # the stretch above keeps the button on the bottom edge
        self.fixed_cards['desktop_capture'] = box
        # Their readings keep updating while removed, so they are built once and only hidden.
        for name, item in self.fixed_cards.items():
            self._card_icon(name, item)
            item.set_header_action(self._remove_widget_button(name))
            item.hide()
        cards = [self._new_dashboard_widget(name) for name in self.dashboard_widgets]
        for item in cards:
            item.set_collapsed(bool(self.collapsed_cards.get('overview', {}).get(item.card_id)), save=False)
        self.overview_board = OverviewBoard(cards, self._save_overview_layout,
                                            self.card_grid.get('overview'), default_span=4)
        layout.addWidget(self.overview_board)
        layout.addStretch()
        return page

    def open_frame_terminal(self):
        try:
            terminal.launch(self.frame_host, SSH_SHARED)
        except (RuntimeError, ValueError, OSError) as exc:
            self.terminal_label.setText(str(exc))
            self.terminal_label.show()
            return
        self.terminal_label.hide()

    def _with_card_menu(self, name, box):
        """Right-click on a card: Refresh, Collapse/Expand, Remove from Dashboard."""
        if not getattr(box, 'menu_ready', False):
            box.menu_ready = True
            box.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            box.customContextMenuRequested.connect(
                lambda point, kind=name, target=box: self._card_menu(kind, target).exec(target.mapToGlobal(point)))
        return box

    def _card_menu(self, name, box):
        menu = QMenu(box)
        menu.addAction('Refresh', self.refresh_all if name == 'connections' else self.refresh_dashboard_widgets)
        menu.addAction('Expand' if box.collapsed else 'Collapse', box.toggle_collapse)
        menu.addSeparator()
        menu.addAction('Remove from Dashboard', lambda: self.remove_dashboard_widget(name))
        return menu

    def _remove_widget_button(self, name):
        remove = self._symbol_button('close', 'Remove ' + DASHBOARD_MODULES[name][0] + ' from Dashboard',
                                     lambda _checked=False, kind=name: self.remove_dashboard_widget(kind), octagon=True)
        remove.setToolTip('Remove widget from Dashboard')
        return remove

    def _card_icon(self, name, box):
        source = DASHBOARD_ICONS.get(name)
        if source and isinstance(getattr(self, 'colors', None), dict):
            box.set_icon(ModuleIcon(source if source.startswith('@') else str(MODULE_ICON_DIR / source), self.colors))

    def _dashboard_card(self, name):
        """A widget: its switches and choices first, right under the header, then what it shows, then its
        buttons. Everything is shown and done here: the Dashboard never sends you to another page."""
        if name in self.fixed_cards:
            self.dashboard_widget_cards[name] = self.fixed_cards[name]
            return self._with_card_menu(name, self.fixed_cards[name])
        title, _target = DASHBOARD_MODULES[name]
        box, col = card(title)
        self._with_card_menu(name, box)
        if isinstance(getattr(self, 'colors', None), dict):
            box.set_chevron_color(self.colors['accent'])
        self._card_icon(name, box)
        box.card_id = 'widget_' + name
        buttons, box.switches, box.controls, box.holding = [], {}, [], {}

        def button(label, callback, tip=''):
            item = QPushButton(label)
            item.setToolTip(tip)
            item.clicked.connect(lambda _checked=False: callback())
            buttons.append(item)
            box.controls.append(item)
            return item

        def switch(key, label, action, arg, tip=''):
            # Something that is on or off is a switch, as on the Frame. Only a click acts: the readings
            # set its position without sending anything back, and a click's place holds until a reading
            # newer than the change arrives (never on, off, then on again).
            item = ThemedSwitch('')
            item.setToolTip(tip)

            def clicked(checked, key=key):
                box.holding[key] = {'value': checked, 'after': None}
                self._widget_rpc(action, arg(checked), hold=(box, key))
            item.clicked.connect(clicked)
            switch_row(col, label, item)
            box.switches[key] = item
            box.controls.append(item)
            return item

        def picker(pickers, row_index, caption, chosen):
            item = polish_popup(QComboBox())
            item.setAccessibleName(caption)
            item.setMinimumContentsLength(12)
            item.activated.connect(lambda index, target=item: chosen(target, index))
            pickers.addWidget(QLabel(caption, objectName='muted'), row_index, 0)
            pickers.addWidget(item, row_index, 1)
            box.controls.append(item)
            return item

        def picker_grid():
            pickers = QGridLayout()
            pickers.setHorizontalSpacing(12)
            pickers.setVerticalSpacing(8)
            pickers.setColumnStretch(1, 1)
            col.addLayout(pickers)
            return pickers

        controls_change = lambda path: lambda on: {'changes': [[path, on]]}
        # The top: switches and choices.
        if name == 'devices':
            switch('bluetooth', 'Bluetooth', 'set_bluetooth', lambda on: {'enabled': on})
        elif name == 'controls':
            switch('aux', 'Use the aux button', 'set_controls', controls_change(['aux', 'enabled']))
            switch('knocks', 'Knocks', 'set_controls', controls_change(['knocks', 'enabled']),
                   'Knock a controller on something, twice or three times')
            switch('taps', 'Headset taps', 'set_controls', controls_change(['taps', 'enabled']),
                   'Tap the side of the headset with a finger')
        elif name == 'capture':
            switch('record', 'Recording Capture', 'set_capture_parts', lambda on: {'parts': {'record': on}})
            switch('screenshots', 'Screenshot Capture', 'set_capture_parts', lambda on: {'parts': {'screenshots': on}})
            switch('block_passthrough', 'Block Passthrough while Recording', 'set_recording',
                   lambda on: {'changes': {'block_passthrough': on}})
            switch('to_pc', 'Copy Recordings to PC', 'set_recording', lambda on: {'changes': {'to_pc': on}})
        elif name == 'customization':
            # The theme and what follows it, then the keyboard.
            pickers = picker_grid()
            box.theme_picker = picker(pickers, 0, 'Theme', lambda target, index: self._choose_theme(target, index))
            switch('system_wide', 'Apply System-Wide', 'set_system_theme', lambda on: {'enabled': on})
            switch('passthrough_theme', 'Match Tint to Theme', 'set_theme_tint', lambda on: {'enabled': on})
            switch('takeover', 'Use FrameWork Keyboard', 'set_keyboard_theme', lambda on: {'changes': {'takeover': on}})
        elif name == 'playspaces':
            # The playspace in use (those usable where the Frame is), then Travel Mode.
            pickers = picker_grid()
            box.playspace_picker = picker(pickers, 0, 'Playspace', lambda target, index: self._choose_playspace(target, index))
            switch('travel', 'Travel Mode', 'playspace_travel', lambda on: {'enabled': on}, 'For a moving car, train or plane only. Switching restarts tracking')
        elif name == 'cooling':
            # Temperature | fan speed meter and percent, then the two profiles.
            line = QHBoxLayout()
            line.setSpacing(12)
            box.temperature = QLabel('—', objectName='metric')
            box.fan_meter = QProgressBar(objectName='readingMeter')
            box.fan_meter.setRange(0, 100)
            box.fan_meter.setTextVisible(False)
            box.fan_meter.setFixedHeight(8)
            box.fan_meter.setAccessibleName('Fan speed')
            box.fan_percent = QLabel('—', objectName='reading')
            box.fan_percent.setMinimumWidth(44)
            box.fan_percent.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            line.addWidget(box.temperature)
            line.addWidget(box.fan_meter, 1)
            line.addWidget(box.fan_percent)
            col.addLayout(line)
            pickers = picker_grid()
            box.profile_picker = picker(pickers, 0, 'Cooling Profile',
                                        lambda _target, index: self._choose_fan_profile(box, index))
            box.performance_picker = picker(pickers, 1, 'Performance Profile',
                                            lambda target, index: self._choose_performance(target, index))
            for label, ident in PERFORMANCE:
                box.performance_picker.addItem(label, ident)
        # Then what it shows.
        box.headline = ClipboardHeadline() if name == 'clipboard' else QLabel('—', objectName='metric')
        box.headline.setMinimumHeight(32)
        col.addWidget(box.headline)
        if name in ('diagnostics', 'devices', 'customization', 'cooling', 'files'):
            box.headline.hide()  # their rows, list or pickers say it all
        box.readings = {}
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(6)
        grid.setColumnStretch(2, 1)
        index = 0
        for key, label, meter in DASHBOARD_READINGS.get(name, ()):
            if key in DASHBOARD_BREAKS.get(name, ()):
                divider = QFrame(objectName='cardDivider')
                divider.setFixedHeight(1)
                grid.addWidget(divider, index, 0, 1, 3)
                index += 1
            caption = QLabel(label, objectName='muted')
            value = QLabel('—', objectName='reading')
            value.setWordWrap(True)
            grid.addWidget(caption, index, 0)
            grid.addWidget(value, index, 1, 1, 1 if meter else 2)
            bar = None
            if meter:
                bar = QProgressBar(objectName='readingMeter')
                bar.setRange(0, 100)
                bar.setTextVisible(False)
                bar.setFixedHeight(8)
                grid.addWidget(bar, index, 2)
            box.readings[key] = (value, bar)
            index += 1
        col.addLayout(grid)
        if name == 'devices':
            # Each device: its name, whether it is connected, and its battery.
            box.device_list = QVBoxLayout()
            box.device_list.setSpacing(6)
            box.devices_shown = None
            col.addLayout(box.device_list)
        elif name == 'clipboard':
            # The PC's clipboard text, wrapped inside the card.
            box.preview = box.headline.preview
            col.addWidget(box.preview)
        elif name == 'files':
            # Utilities' own Files: the same panel, shown here while the Dashboard is (_place_files_panel).
            box.default_span, box.default_units = 12, (656 + 16) // DASHBOARD_GRID_PITCH
            box.card_id = 'widget_files_panel'  # (not where the old, smaller Files card was kept)
            box.files_slot = QVBoxLayout()
            box.files_slot.setContentsMargins(0, 0, 0, 0)
            col.addLayout(box.files_slot, 1)
        box.summary = QLabel('', objectName='muted')
        box.summary.setWordWrap(True)
        box.summary.hide()
        col.addWidget(box.summary)
        col.addStretch(1)
        if name == 'clipboard':
            button('To Frame', self.send_clipboard_to_frame, "Send this PC's clipboard text to the Frame")
            button('From Frame', self.receive_clipboard_from_frame, "Copy the Frame's clipboard text to this PC")
        elif name == 'compatibility':
            button('Check Conflicts', self.check_conflicts)
        elif name == 'playspaces':
            button('Recenter', lambda: self._widget_rpc('playspace_recenter', {}), 'Home where the headset is now')
        elif name == 'capture':
            box.record_button = button('Record', lambda: self._widget_rpc('capture_toggle', {}), 'Start or stop a recording')
            # While recording, its time counts up between readings.
            box.recording_from = None
            box.clock = QTimer(box)
            box.clock.setInterval(1000)
            box.clock.timeout.connect(lambda: self._show_recording_time(box))
        if buttons or name in ('cooling', 'customization'):
            col.addSpacing(4)
        box.buttons = buttons
        actions = row(*buttons)
        actions.setSpacing(8)
        actions.addStretch()
        col.addLayout(actions)
        if not buttons:
            col.addSpacing(12)  # (clear of the card's resize grip at its corner)
        box._finished = True  # the stretch above already keeps the actions on the bottom edge
        box.set_header_action(self._remove_widget_button(name))
        self.dashboard_widget_cards[name] = box
        return box

    def _choose_fan_profile(self, box, index):
        selected = box.profile_picker.itemData(index)
        if not isinstance(selected, str):
            return
        if selected.startswith('saved:'):
            self._widget_rpc('use_cooling_profile', {'id': selected[6:]})
        else:
            self._widget_rpc('set_cooling_profile', {'profile': selected})

    def _choose_performance(self, picker, index):
        selected = picker.itemData(index)
        if isinstance(selected, str):
            self._widget_rpc('set_performance_profile', {'profile': selected})

    def _choose_playspace(self, picker, index):
        selected = picker.itemData(index)
        if isinstance(selected, str) and selected:
            self._widget_rpc('playspace_use', {'id': selected})

    def _choose_theme(self, picker, index):
        selected = picker.itemData(index)
        if isinstance(selected, str):
            self._widget_rpc('set_theme', {'theme': selected})

    def _show_recording_time(self, box):
        if box.recording_from is None:
            box.clock.stop()
            return
        seconds = max(0, int(time.monotonic() - box.recording_from))
        hours, minutes = divmod(seconds // 60, 60)
        clock = (f'{hours}:{minutes:02}' if hours else str(minutes)) + f':{seconds % 60:02}'
        box.headline.setText('Recording · ' + clock)

    def _place_files_panel(self):
        """Utilities' Files panel lives on the Dashboard's Files card while the Dashboard shows (with the
        card on it), and in Utilities the rest of the time: one panel, so both show the same folders
        and transfers."""
        panel, home = getattr(self, 'files_panel', None), getattr(self, 'files_home', None)
        if panel is None or home is None:
            return
        box = self.dashboard_widget_cards.get('files')
        on_dashboard = box is not None and self._current_tab() == TAB_DASHBOARD
        target = box.files_slot if on_dashboard else home
        if target.indexOf(panel) < 0:
            target.addWidget(panel)
            panel.show()

    def _widget_rpc(self, action, arg, hold=None):
        """Run a Frame action from a widget, then show the new readings. `hold`: (card, switch key) of the
        switch clicked, which keeps its new place until a reading taken after the change arrives."""
        def done(value):
            if isinstance(value, dict) and 'config' in value:
                self.frame_config = value['config']
            self.message.setText('')
            if hold:
                held = hold[0].holding.get(hold[1])
                if held is not None:
                    held['after'] = getattr(self, 'dashboard_requests', 0)
            self.refresh_dashboard_widgets()  # (after any reading already on its way)

        def failed(exc):
            self.message.setText('Frame: ' + str(exc)[:160])
            if hold:
                hold[0].holding.pop(hold[1], None)
            self._update_dashboard_widgets()  # a switch that was refused goes back
        self._frame_rpc(action, arg, done, failed)

    def show_widget_menu(self):
        menu = polish_popup(QMenu(self))
        for name, (title, _target) in DASHBOARD_MODULES.items():
            present = name in self.dashboard_widgets
            action = menu.addAction(title + ('  ·  on Dashboard' if present else ''))
            action.setEnabled(not present)
            action.triggered.connect(lambda _checked=False, kind=name: self.add_dashboard_widget(kind))
        menu.exec(self.add_widget_button.mapToGlobal(QPoint(0, self.add_widget_button.height())))

    def add_dashboard_widget(self, name):
        if name not in DASHBOARD_MODULES or name in self.dashboard_widgets:
            return
        self.dashboard_widgets.append(name)
        self.overview_board.add_card(self._new_dashboard_widget(name))
        self._place_files_panel()
        self._update_dashboard_widgets()
        self.refresh_dashboard_widgets()
        self._save_overview_layout()

    def remove_dashboard_widget(self, name):
        if name not in self.dashboard_widgets:
            return
        self.dashboard_widgets.remove(name)
        self._detach_dashboard_widget(name)
        self._save_overview_layout()

    def _new_dashboard_widget(self, name):
        item = self._dashboard_card(name)
        item.collapse_changed = lambda: self._save_collapsed('overview', item)
        return item

    def _detach_dashboard_widget(self, name):
        item = self.dashboard_widget_cards.pop(name)
        self._place_files_panel()  # (Utilities' Files goes home before its card goes)
        self.overview_board.remove_card(item)
        item.hide()
        if name not in self.fixed_cards:
            item.deleteLater()

    def _update_dashboard_widgets(self):
        if not self.overview_board.isVisible():
            return
        modules = (self.frame_config or {}).get('modules', {})
        live = self.dashboard_live or {}
        online = bool(modules) and getattr(self, '_frame_online', True)
        seen = getattr(self, 'dashboard_seen', 0)
        for name, item in self.dashboard_widget_cards.items():
            if name in self.fixed_cards or name == 'clipboard':
                continue  # These widgets have their own update signals.

            def show(key, text, percent=None, card=item, tip=''):
                value, bar = card.readings[key]
                value.setText(text)
                value.setToolTip(tip)
                if bar is not None:
                    bar.setVisible(percent is not None)
                    if percent is not None:
                        bar.setValue(max(0, min(100, round(percent))))

            def turn(key, on, enabled=True, card=item):
                held = card.holding.get(key)
                if held is not None and held['after'] is not None and seen > held['after']:
                    card.holding.pop(key)  # a reading from after the change: it says where the switch is
                    held = None
                with QSignalBlocker(card.switches[key]):
                    card.switches[key].setChecked(held['value'] if held is not None else on is True)
                card.switches[key].setEnabled(enabled)

            def choose(picker, choices, selected):
                with QSignalBlocker(picker):
                    current = [(picker.itemText(i), picker.itemData(i)) for i in range(picker.count())]
                    if current != choices:
                        picker.clear()
                        for label, ident in choices:
                            picker.addItem(label, ident)
                    picker.setCurrentIndex(picker.findData(selected))
            note = ''
            headline = ''
            config = modules.get(name, {})
            frame_module = name in FRAME_WIDGETS
            # Capture's own switches turn it on, so it is never "turned off" here.
            module_on = name == 'capture' or (bool(config) and config.get('enabled') is not False)
            if frame_module:
                for control in item.controls:
                    control.setEnabled(online and module_on)
                if not (online and module_on):
                    for key in item.readings:
                        show(key, '—')
                    if name == 'capture':
                        item.recording_from = None  # its clock stops with the readings
            if frame_module and not online:
                headline, note = 'Frame unavailable', 'Readings appear when the Frame is reachable.'
            elif frame_module and not module_on:
                headline, note = 'Disabled', 'This module is turned off in the Modules tab.'
            elif name == 'files':
                pass  # Utilities' Files panel, with its own readings
            elif name == 'compatibility':
                text = self.conflicts_label.text()
                headline = 'No conflicts' if 'none' in text.lower() or 'no conflict' in text.lower() else 'Review'
                note = text
            elif name == 'cooling':
                data = live.get('cooling', {})
                temp = (data.get('hottest') or {}).get('celsius')
                rpm, pwm, pwm_max = data.get('rpm_estimate'), data.get('pwm'), data.get('pwm_max')
                profile = str(config.get('profile', 'stock'))
                speed = fan_percent(pwm, pwm_max) if isinstance(pwm, (int, float)) and pwm_max else None
                item.temperature.setText(f'{temp:.0f} °C' if isinstance(temp, (int, float)) else '—')
                item.temperature.setToolTip('Hottest sampled CPU/GPU')
                item.fan_meter.setValue(max(0, min(100, speed)) if speed is not None else 0)
                item.fan_percent.setText(f'{speed}%' if speed is not None else '—')
                item.fan_meter.setToolTip(f'Fan {rpm:,} RPM' if isinstance(rpm, int) else 'Fan speed')
                saved = [entry for entry in config.get('saved_profiles', [])
                         if isinstance(entry, dict) and isinstance(entry.get('id'), str)]
                active_saved = config.get('active_profile', '') if profile == 'custom' else ''
                ids = [(entry['id'], str(entry.get('name', ''))[:40]) for entry in saved]
                choices = [('Stock', 'stock'), ('Quiet', 'quiet'), ('Balanced', 'balanced'),
                           ('Performance', 'performance'), ('Full', 'full')]
                # As the Cooling module lists them: a custom curve not saved under a name is a
                # choice only while it is the one in use (10-cooling.js).
                if profile == 'custom' and not any(ident == active_saved for ident, _label in ids):
                    choices.append(('Custom', 'custom'))
                choices += [(label or 'Custom', 'saved:' + ident) for ident, label in ids]
                choose(item.profile_picker, choices, 'saved:' + active_saved if active_saved else profile)
                choose(item.performance_picker, list(PERFORMANCE), config.get('performance', 'stock'))
            elif name == 'customization':
                themes = [(str(theme.get('name') or theme['id'])[:40], theme['id']) for theme in theme_catalog(config)
                          if isinstance(theme, dict) and isinstance(theme.get('id'), str)]
                choose(item.theme_picker, themes, config.get('theme', 'classic'))
                keyboard = config.get('keyboard') if isinstance(config.get('keyboard'), dict) else {}
                turn('system_wide', config.get('system_wide') is True)
                turn('passthrough_theme', config.get('passthrough_theme'))
                turn('takeover', keyboard.get('takeover'))
            elif name == 'capture':
                data = live.get('capture') or {}
                capture = config if isinstance(config, dict) else {}
                parts = {part: capture.get('enabled', True) is not False and capture.get(part, True) is not False
                         for part in ('record', 'screenshots')}
                recording = {'block_passthrough': True, 'to_pc': False,
                             **(capture.get('recording') if isinstance(capture.get('recording'), dict) else {})}
                turn('record', parts['record'])
                turn('screenshots', parts['screenshots'])
                turn('block_passthrough', recording['block_passthrough'], parts['record'])
                turn('to_pc', recording['to_pc'], parts['record'])
                running = data.get('recording') is True
                item.record_button.setText('Stop' if running or data.get('stopping') else 'Record')
                item.record_button.setEnabled(parts['record'] and bool(data) and not data.get('stopping'))
                seconds = data.get('seconds')
                item.recording_from = (time.monotonic() - seconds if running and isinstance(seconds, int) else None)
                last = data.get('last')
                show('last', str(last)[:60] if isinstance(last, str) and last else '—')
                if data.get('error'):
                    note = str(data['error'])[:160]
                if item.recording_from is not None:
                    item.clock.start()
                    self._show_recording_time(item)
                    headline = item.headline.text()
                else:
                    item.clock.stop()
                    headline = ('Stopping…' if data.get('stopping') else 'Ready to record' if parts['record']
                                else 'Screenshots only' if parts['screenshots'] else 'Capture is off')
            elif name == 'playspaces':
                data = live.get('playspaces') or {}
                settings = data.get('settings') if isinstance(data.get('settings'), dict) else config
                here = ((data.get('live') or {}).get('universe') or '') if isinstance(data.get('live'), dict) else ''
                usable = [entry for entry in (settings.get('items') or []) if isinstance(entry, dict) and
                          isinstance(entry.get('id'), str) and (entry.get('kind') == 'seated' or
                                                                (here and entry.get('universe') == here))]
                active = data.get('active') or ''
                choices = ([] if active else [('No playspace chosen', '')]) + \
                    [(str(entry.get('name', ''))[:40], entry['id']) for entry in usable]
                choose(item.playspace_picker, choices, active)
                awake = isinstance(data.get('live'), dict) and data['live'].get('awake') is True
                item.playspace_picker.setEnabled(online and awake and len(choices) > 1)
                travel = data.get('travel')
                turn('travel', travel is True, online and isinstance(travel, bool) and not data.get('travel_wait'))
                if data.get('error'):
                    headline, note = 'Unavailable', str(data['error'])[:160]
                elif not awake:
                    headline = 'Headset asleep'
                else:
                    chosen = next((entry for entry in usable if entry['id'] == active), None)
                    room = next((entry for entry in usable if entry['id'] == data.get('room')), None)
                    headline = (str(chosen.get('name', ''))[:40] if chosen else
                                'New room' if here and not room else 'No playspace chosen')
                    if chosen:
                        note = 'Seated' if chosen.get('kind') == 'seated' else 'Room-scale'
                        if room and room is not chosen:
                            note += ' · in ' + str(room.get('name', ''))[:40]
            elif name == 'diagnostics':
                data = live.get('diagnostics', {})
                number = lambda value: isinstance(value, (int, float)) and not isinstance(value, bool)
                battery = (data.get('battery') or {}).get('percent')
                if not number(battery) and isinstance(self._battery, dict):
                    battery = self._battery.get('percent')
                show('battery', f'{battery}%' if number(battery) else '—', battery if number(battery) else None)
                for key, field in (('cpu', 'cpu_percent'), ('gpu', 'gpu_percent')):
                    value = data.get(field)
                    show(key, f'{value:.0f}%' if number(value) else '—', value if number(value) else None)
                memory = data.get('memory') or {}
                used, total = memory.get('used_mib'), memory.get('total_mib')
                show('memory', f'{used / 1024:.1f} GiB used' if number(used) and total else '—',
                     100 * used / total if number(used) and total else None,
                     tip=f'{used / 1024:.1f} GiB used of {total / 1024:.1f} GiB' if number(used) and total else '')
                for key, field in (('system_disk', 'system_storage'), ('user_disk', 'storage')):
                    disk = data.get(field) or {}
                    free, size = disk.get('free_gib'), disk.get('total_gib')
                    # The meter fills with free space.
                    show(key, f'{free:.0f} GiB free' if number(free) and free >= 10 else
                         f'{free:.1f} GiB free' if number(free) and size else '—',
                         100 * free / size if number(free) and size else None,
                         tip=f'{free:.1f} GiB free of {size:.0f} GiB' if number(free) and size else '')
                for key, field in (('cpu_temp', 'cpu_temp_c'), ('gpu_temp', 'gpu_temp_c')):
                    value = data.get(field)  # the meter runs to 100 °C
                    show(key, f'{value:.1f}°' if number(value) else '—', value if number(value) else None)
                fan = data.get('fan_percent')
                show('fan', f'{fan}%' if number(fan) else '—', fan if number(fan) else None)
            elif name == 'devices':
                bt = live.get('devices', {})
                turn('bluetooth', bt.get('enabled'), bool(bt.get('available')))
                self._update_device_list(item, bt.get('list') if isinstance(bt.get('list'), list) else None,
                                         'Checking' if not bt else '')
            elif name == 'controls':
                data = live.get('controls', {})
                headline, note = controls_widget(data)
                ready = bool(data) and data.get('available') is not False
                turn('aux', data.get('aux'), ready and not data.get('aux_conflict'))
                item.switches['aux'].setToolTip('Frame Aux Shortcuts has the aux button' if data.get('aux_conflict') else '')
                turn('knocks', data.get('knocks'), ready)
                turn('taps', data.get('taps'), ready)
                show('calibrated', f"{len(data.get('calibrated', []))} knock types" if data else '—')
                last = data.get('last') or {}
                show('last', (('' if last.get('ok') else 'Failed: ') + str(last.get('text', ''))[:60]) if last else '—')
            else:
                headline = '—'
            item.headline.setText(headline)
            item.summary.setText(note)
            item.summary.setVisible(bool(note))

    def _update_device_list(self, item, devices, waiting):
        """The Devices widget's list, rebuilt only when it changes."""
        rows = []
        for device in devices or []:
            if not isinstance(device, dict):
                continue
            label = str(device.get('name', ''))[:60]
            side = device.get('side')
            if device.get('kind') == 'vr_controller' and side in ('left', 'right'):
                label = f'{side.title()} Controller'
            battery = device.get('battery')
            rows.append((label, device.get('connected') is True, battery if type(battery) is int else None,
                         device.get('charging') is True))
        shown = (tuple(rows), waiting)
        if shown == item.devices_shown:
            return
        item.devices_shown = shown
        listing = item.device_list
        while listing.count():
            old = listing.takeAt(0).widget()
            old.hide()
            old.deleteLater()
        if not rows:
            message = QLabel(waiting or ('No devices' if devices is not None else
                                         'Update FrameWork on the Frame to list devices here'), objectName='muted')
            message.setWordWrap(True)
            listing.addWidget(message)
            return
        for label, connected, battery, charging in rows:
            entry = QFrame(objectName='dashboardDevice')
            grid = QGridLayout(entry)
            grid.setContentsMargins(9, 6, 9, 6)
            grid.setVerticalSpacing(3)
            grid.setColumnStretch(0, 1)
            name = QLabel(label, objectName='reading')
            name.setWordWrap(True)
            grid.addWidget(name, 0, 0, 1, 2)
            grid.addWidget(QLabel('Connected' if connected else 'Not connected', objectName='muted'), 1, 0)
            if battery is not None:
                level = QLabel(f'{battery}%' + (' ⚡' if charging else ''), objectName='muted')
                grid.addWidget(level, 1, 1, Qt.AlignmentFlag.AlignRight)
            listing.addWidget(entry)

    def refresh_dashboard_widgets(self):
        if self.dashboard_refreshing:
            # A widget added (or a switch changed) while readings are on their way: read again after.
            self.dashboard_refresh_again = True
            return
        if (not self.isVisible() or self._current_tab() != TAB_DASHBOARD or
                not self.dashboard_widgets or not self.frame_config):
            return
        self.dashboard_refresh_again = False
        requested = [name for name in self.dashboard_widgets if name in LIVE_WIDGETS]
        if not requested:
            self._update_dashboard_widgets()
            return
        self.dashboard_refreshing = True
        # Numbered, so a switch held after a change knows which readings came after it (_widget_rpc).
        self.dashboard_requests = number = getattr(self, 'dashboard_requests', 0) + 1

        def again():
            self.dashboard_refreshing = False
            if getattr(self, 'dashboard_refresh_again', False):
                self.refresh_dashboard_widgets()

        def finished(value):
            if isinstance(value, dict):
                self.dashboard_live = value
            self.dashboard_seen = number
            self._update_dashboard_widgets()
            again()

        def failed(error):
            again()

        def older(error):
            # A Frame from before Capture's (or Playspaces') widget: everything else it can answer.
            if any(n in requested for n in NEWER_WIDGETS) and 'Invalid dashboard widgets' in str(error):
                self._frame_rpc('dashboard_status', {'widgets': [n for n in requested if n not in NEWER_WIDGETS]},
                                finished, failed)
                return True  # nothing to tell: the status line stays as it was
            failed(error)
        self._frame_rpc('dashboard_status', {'widgets': requested}, finished, older)
