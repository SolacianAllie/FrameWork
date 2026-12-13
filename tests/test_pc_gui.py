"""Desktop theme and connection input checks without opening a GUI session."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

try:
    import PySide6.QtWebEngineWidgets  # noqa: F401
except ImportError:
    raise unittest.SkipTest('PySide6 WebEngine is not installed')

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'pc'))
from frame_install import SOURCE_VERSION  # noqa: E402
from framework_gui import Window  # noqa: E402
from pc_gui.bridge import FrameBridge  # noqa: E402
from pc_gui.common import (DASHBOARD_MODULES, HOST, ICON_TEMPLATE, frame_state_serial, parse_frame_status,  # noqa: E402
                           parse_frame_theme, read_settings)
from pc_gui.install_dialog import FrameInstallDialog  # noqa: E402
from pc_gui.widgets import (MovableCard, OverviewBoard, battery_fill_levels, controls_widget, set_color,  # noqa: E402
                            settle_grid, themed_svg)


class PcGuiTests(unittest.TestCase):
    def offline(self):
        """A remembered Frame state and queue in a scratch folder, never the user's own."""
        from pc_gui.offline import OfflineFrame
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        return OfflineFrame(Path(folder.name) / 'frame_offline.json')

    def test_frame_reply_before_javascript_load_does_not_prevent_recovery(self):
        from unittest.mock import Mock
        page = Mock()
        view = Mock()
        view.page.return_value = page
        window = SimpleNamespace(frame_view=view, preview_view=None, _set_frame_status=Mock(), _battery=None, _theme_from_state=Mock(),
                               frame_host='steamos@frame', _offline_frame=self.offline())
        bridge = SimpleNamespace(window=window, view=view, _state_loaded=False, _run=Mock())
        reply = {'ok': True, 'value': {'config': {'modules': {}}}}
        FrameBridge._deliver(bridge, 2147483647, reply)
        callback = page.runJavaScript.call_args.args[1]
        callback(False)
        self.assertFalse(bridge._state_loaded)
        callback(True)
        self.assertTrue(bridge._state_loaded)
        self.assertIn('FrameWorkUI.receiveState(', page.runJavaScript.call_args.args[0])

    def test_frame_controls_views_load_again_when_their_render_process_ends(self):
        from unittest.mock import Mock, patch
        from pc_gui.frame_view import FrameViewMixin
        controls, preview = Mock(), Mock()
        fake = SimpleNamespace(frame_view=controls, preview_view=preview, _frame_view_ready=True, message=Mock(),
                             WEB_VIEW_RETRIES=FrameViewMixin.WEB_VIEW_RETRIES, _frame_html=lambda role: '<' + role + '>')
        fake._reload_web_view = lambda view, role: FrameViewMixin._reload_web_view(fake, view, role)
        status = SimpleNamespace(name='CrashedTerminationStatus')
        with patch('pc_gui.frame_view.QTimer.singleShot', side_effect=lambda delay, call: call()):
            FrameViewMixin._web_view_ended(fake, preview, 'preview', status, 11)
            self.assertEqual(preview.setHtml.call_args.args[0], '<preview>')
            self.assertTrue(fake._frame_view_ready, 'the controls view is unaffected')
            FrameViewMixin._web_view_ended(fake, controls, 'controls', status, 11)
            self.assertFalse(fake._frame_view_ready)
            self.assertEqual(controls.setHtml.call_args.args[0], '<controls>')
            # A view closed on purpose is left alone; repeated ends stop and say so.
            FrameViewMixin._web_view_ended(fake, Mock(), 'preview', status, 0)
            for _ in range(4):
                FrameViewMixin._web_view_ended(fake, preview, 'preview', status, 11)
        self.assertEqual(preview.setHtml.call_count, 4)
        self.assertIn('Select Refresh', fake.message.setText.call_args.args[0])

    def test_initial_frame_state_retries_until_loaded_without_overlapping_refreshes(self):
        from unittest.mock import Mock
        bridge = SimpleNamespace(_state_loaded=False, _refresh_pending=False, _run=Mock())
        bridge.refresh = lambda: FrameBridge.refresh(bridge)
        fake = SimpleNamespace(_frame_online=True, _pairing_checked='steamos@frame', frame_host='steamos@frame',
                             frame_view=Mock(), preview_view=None, _frame_view_ready=True, _frame_serial=7, frame_bridge=bridge,
                             _offline_frame=self.offline())
        Window._frame_state_changed(fake, 7)
        Window._frame_state_changed(fake, 7)
        self.assertEqual(bridge._run.call_count, 1)
        # A failed refresh clears the in-flight guard; unchanged status can retry.
        bridge._refresh_pending = False
        Window._frame_state_changed(fake, 7)
        self.assertEqual(bridge._run.call_count, 2)
        bridge._state_loaded = True
        bridge._refresh_pending = False
        Window._frame_state_changed(fake, 7)
        self.assertEqual(bridge._run.call_count, 2)
        Window._frame_state_changed(fake, 8)
        self.assertEqual(bridge._run.call_count, 3)

    def test_monitor_setup_is_answered_on_this_pc(self):
        """Systems → Monitors' setup group (12-monitors.js), through FrameBridge to this PC."""
        import screensctl
        posted, replies = [], []
        startup = {'enabled': True, 'available': True}

        def companion(method, path, body, done):
            posted.append((method, path, body))
            if path == '/screens/startup':
                startup.update(enabled=body['enabled'], pending=True, note='Quit SteamVR to apply the change.')
            done({'enabled': True, 'running': None, 'autostart': dict(startup)}, None)

        fake = SimpleNamespace(companion=companion, MONITOR_RATES=Window.MONITOR_RATES)
        fake._monitor_autostart = lambda note='': Window._monitor_autostart(fake, note)
        reply = lambda value, error: replies.append((value, error))  # noqa: E731
        with tempfile.TemporaryDirectory() as folder, patch.object(screensctl, 'state_dir', return_value=Path(folder)), \
                patch.object(screensctl, 'autostart_enabled', return_value=True), \
                patch.object(screensctl, 'helper_binary', return_value=Path(__file__)):
            Window.monitor_setup(fake, 'pc_monitors_status', None, reply)
            value, error = replies[-1]
            self.assertIsNone(error)
            self.assertEqual(value['service']['enabled'], True)
            self.assertEqual(value['autostart']['enabled'], True)
            self.assertEqual(value['default_fps'], screensctl.DEFAULTS['fps'])
            Window.monitor_setup(fake, 'pc_monitors_set', {'default_fps': 60}, reply)
            self.assertEqual(posted[-2], ('POST', '/screens/control', {'action': 'set', 'settings': {'fps': 60}}))
            Window.monitor_setup(fake, 'pc_monitors_set', {'service': False}, reply)
            self.assertEqual(posted[-2], ('POST', '/screens/service', {'enabled': False}))
            Window.monitor_setup(fake, 'pc_monitors_set', {'autostart': False}, reply)
            self.assertEqual(posted[-2], ('POST', '/screens/startup', {'enabled': False}))
            self.assertTrue(replies[-1][0]['autostart']['pending'])
            self.assertIn('Quit SteamVR', replies[-1][0]['autostart']['note'])
            count = len(posted)
            for change in ({'default_fps': 61}, {'default_fps': True}, {'service': 1}, {'service': True, 'autostart': True}, None):
                Window.monitor_setup(fake, 'pc_monitors_set', change, reply)
                self.assertEqual(replies[-1], (None, 'Invalid monitor setup change'), change)
            self.assertEqual(len(posted), count, 'nothing invalid reaches the companion')

    def test_the_display_arrangement_is_answered_on_this_pc_off_the_window_thread(self):
        """Systems → Monitors → Arrangement (12-monitors.js) reads and moves this PC's displays."""
        import threading
        import time
        import desktop_layout
        from unittest.mock import patch
        from PySide6.QtCore import QCoreApplication, QObject
        app = QCoreApplication.instance() or QCoreApplication([])
        main, threads, replies = threading.get_ident(), [], []
        fake = QObject()   # the window

        def wait(count):
            # By count: the worker may not have started (and logged its thread) yet.
            deadline = time.monotonic() + 5
            while len(replies) < count and time.monotonic() < deadline:
                app.processEvents()
            self.assertEqual((len(replies), len(threads)), (count, count))

        def read():
            threads.append(threading.get_ident())
            return {'available': True, 'displays': []}

        def arrange(change):
            threads.append(threading.get_ident())
            raise ValueError('Displays cannot overlap')
        reply = lambda value, error: replies.append((value, error, threading.get_ident()))  # noqa: E731
        with patch.object(desktop_layout, 'read', side_effect=read), patch.object(desktop_layout, 'arrange', side_effect=arrange):
            Window.desktop_arrangement(fake, 'pc_desktop_layout', {}, reply)
            wait(1)
            Window.desktop_arrangement(fake, 'pc_desktop_arrange', {'displays': []}, reply)
            wait(2)
        self.assertEqual(replies[0][:2], ({'available': True, 'displays': []}, None))
        self.assertEqual(replies[1][:2], (None, 'Displays cannot overlap'))
        self.assertNotIn(main, threads, 'the work runs off the window thread')
        self.assertEqual({r[2] for r in replies}, {main}, 'the reply comes back on it')

    def test_about_shows_the_license_shipped_with_the_app(self):
        from pc_gui.common import COPYRIGHT, legal_text
        self.assertIn('GNU GENERAL PUBLIC LICENSE', legal_text('license'))
        self.assertIn(COPYRIGHT, legal_text('notices'))
        self.assertIsNone(legal_text('passwd'))

    def test_monitor_names_pass_between_the_settings_pane_and_the_arrangement(self):
        """Systems → Monitors: the settings pane and the arrangement beside it tell each other only."""
        from PySide6.QtCore import QObject
        ran = {'controls': [], 'preview': []}
        view = lambda role: SimpleNamespace(page=lambda: SimpleNamespace(runJavaScript=ran[role].append))  # noqa: E731
        window = SimpleNamespace(frame_view=view('controls'), preview_view=view('preview'))
        holder = QObject()
        bridge = FrameBridge.__new__(FrameBridge)
        QObject.__init__(bridge, holder)
        bridge.window, bridge.view = window, window.frame_view
        bridge.shareMonitors('{"selected":"monitor-0"}')
        self.assertEqual(ran['controls'], [])
        self.assertEqual(ran['preview'], ['window.FrameWorkUI?.shareMonitors?.(' + json.dumps('{"selected":"monitor-0"}') + ')'])
        bridge.shareMonitors('x' * 20000)
        self.assertEqual(len(ran['preview']), 1, 'an oversized message goes nowhere')

    def test_monitors_are_set_on_this_pc_with_or_without_the_frame(self):
        """Systems → Monitors: the Frame only passes monitor settings on to this PC (and only while
        streaming from it), so the PC's own service answers them, the Frame away or not."""
        sent, delivered = [], []
        window = SimpleNamespace(_frame_online=False, companion=lambda *call: (sent.append(call[:3]), call[3]({'settings': {}}, None)))
        bridge = FrameBridge.__new__(FrameBridge)
        bridge.window, bridge._deliver = window, lambda ident, reply: delivered.append((ident, reply))
        self.assertTrue(bridge._on_this_pc(1, {'action': 'screens_status'}))
        self.assertTrue(bridge._on_this_pc(2, {'action': 'screens_action', 'arg': {'action': 'hide', 'screen': 'monitor-1'}}))
        self.assertEqual(sent, [('GET', '/screens/controls', None), ('POST', '/screens/control', {'action': 'hide', 'screen': 'monitor-1'})])
        self.assertEqual(delivered, [(1, {'ok': True, 'value': {'settings': {}}}), (2, {'ok': True, 'value': {'settings': {}}})])
        window._frame_online = True
        self.assertTrue(bridge._on_this_pc(3, {'action': 'screens_status'}))
        self.assertEqual(len(sent), 3)

    def test_dropdowns_and_menus_are_rounded_and_drop_below_their_button(self):
        from PySide6.QtCore import QPoint, Qt
        from PySide6.QtWidgets import QApplication, QComboBox, QMenu, QWidget
        from pc_gui.theme import ComboListGap, chevrons, polish_popup
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        app = QApplication.instance() or QApplication([])
        holder = QWidget()
        holder.resize(300, 200)
        holder.setStyleSheet('QComboBox { combobox-popup: 0; }')  # as the window's stylesheet has it
        combo = QComboBox(holder)
        combo.addItems(['Stable', 'Beta'])
        combo.move(20, 20)
        self.assertIs(polish_popup(combo), combo)
        container = combo.view().parentWidget()
        # A frameless, see-through list window: the stylesheet's rounded corners are what shows.
        self.assertTrue(container.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground))
        self.assertTrue(container.windowFlags() & Qt.WindowType.FramelessWindowHint)
        polish_popup(combo)  # a second call changes nothing
        self.assertEqual(len([c for c in combo.children() if isinstance(c, ComboListGap)]), 1)
        menu = polish_popup(QMenu(holder))
        self.assertTrue(menu.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground))
        # The list opens a few pixels below its button, never over it.
        holder.show()
        combo.showPopup()
        app.processEvents()
        below = combo.mapToGlobal(combo.rect().bottomLeft()).y()
        self.assertGreaterEqual(container.mapToGlobal(QPoint()).y(), below + 1)
        combo.hidePopup()
        holder.close()
        # The chevrons are files in the theme's text colour (the stylesheet takes no inline SVG).
        with tempfile.TemporaryDirectory() as folder:
            down, up = chevrons('#F4F8FF', folder)
            self.assertIn('stroke="#F4F8FF"', Path(down).read_text())
            self.assertIn('rotate(180', Path(up).read_text())
            self.assertEqual(chevrons('#F4F8FF', folder), [down, up])

    def _board(self, titles, saved=None, width=1104):
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication([])
        cards = [MovableCard(title) for title in titles]
        board = OverviewBoard(cards, lambda: None, saved)
        board.resize(width, 400)
        board.show()
        app.processEvents()
        return board, cards

    def test_offline_startup_check_does_not_open_installer(self):
        from unittest.mock import Mock
        fake = SimpleNamespace(isVisible=lambda: True, message=Mock(), show_installation=Mock(),
                               show_connect=Mock())
        fake._no_frame_installation = Window._no_frame_installation.__get__(fake)
        fake._ssh = lambda _command, _callback, **options: options['on_error'](ConnectionError('offline'))
        Window._check_frame_installation(fake)
        fake.show_installation.assert_not_called()
        fake.show_connect.assert_not_called()
        self.assertIn('Frame unavailable', fake.message.setText.call_args.args[0])

    def test_cooling_dropdown_includes_saved_profiles_without_writing_on_refresh(self):
        from unittest.mock import Mock
        from PySide6.QtWidgets import QApplication, QPushButton
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        _app = QApplication.instance() or QApplication([])
        fake = SimpleNamespace(fixed_cards={}, dashboard_widget_cards={}, overview_board=Mock(isVisible=lambda: True),
                               _remove_widget_button=lambda _name: QPushButton("Remove"),
                               _widget_rpc=Mock(), _choose_fan_profile=lambda *_args: None,
                               refresh_dashboard_widgets=Mock(), refresh_all=Mock(), remove_dashboard_widget=Mock())
        fake._with_card_menu = lambda name, box: Window._with_card_menu(fake, name, box)
        fake._card_icon = lambda name, box: None
        item = Window._dashboard_card(fake, 'cooling')
        # Right-click on a card: Refresh, Collapse, Remove from Dashboard.
        menu = Window._card_menu(fake, 'cooling', item)
        self.assertEqual([action.text() for action in menu.actions() if action.text()], ['Refresh', 'Collapse', 'Remove from Dashboard'])
        menu.actions()[-1].trigger()
        fake.remove_dashboard_widget.assert_called_once_with('cooling')
        fake.frame_config = {'modules': {'cooling': {'enabled': True, 'profile': 'custom',
            'active_profile': 'night', 'saved_profiles': [{'id': 'night', 'name': 'Night'}]}}}
        fake.dashboard_live = {}
        fake.colors = {}
        fake.theme_name = 'Classic'
        Window._update_dashboard_widgets(fake)
        self.assertEqual(item.profile_picker.currentText(), 'Night')
        self.assertNotEqual(item.profile_picker.findData('full'), -1)
        fake._widget_rpc.assert_not_called()
        Window._choose_fan_profile(fake, item, item.profile_picker.currentIndex())
        fake._widget_rpc.assert_called_once_with('use_cooling_profile', {'id': 'night'})
        # As in the Cooling module: no unsaved Custom choice while a saved profile or a preset is in use,
        # and one named Custom only while an unsaved custom curve is.
        self.assertEqual(item.profile_picker.findData('custom'), -1)
        fake.frame_config['modules']['cooling']['profile'] = 'balanced'
        Window._update_dashboard_widgets(fake)
        self.assertEqual(item.profile_picker.findData('custom'), -1)
        self.assertEqual(item.profile_picker.currentText(), 'Balanced')
        fake.frame_config['modules']['cooling'].update(profile='custom', active_profile='')
        Window._update_dashboard_widgets(fake)
        self.assertEqual(item.profile_picker.currentText(), 'Custom')
        self.assertNotIn('unsaved', ' '.join(item.profile_picker.itemText(i) for i in range(item.profile_picker.count())).lower())
        item.close()

    def test_dashboard_widgets_are_quick_controls(self):
        """Each widget changes its part of FrameWork in place, its switches first: themes, Controls, Capture,
        the cooling profiles; Devices lists the devices; a clicked switch holds until a newer reading."""
        from unittest.mock import Mock
        from PySide6.QtWidgets import QApplication, QHBoxLayout, QPushButton
        from pc_gui.common import DASHBOARD_ICONS, MODULE_ICON_DIR
        from pc_gui.widgets import ModuleIcon, module_icon_svgs
        from customization import CLASSIC_COLORS
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        _app = QApplication.instance() or QApplication([])
        self.assertNotIn('apps', DASHBOARD_MODULES)
        # Every widget has its module's icon, and each one draws.
        for name in DASHBOARD_MODULES:
            source = DASHBOARD_ICONS[name]
            frame, art = module_icon_svgs(source if source.startswith('@') else str(MODULE_ICON_DIR / source),
                                          {**CLASSIC_COLORS, 'blue': '#123456'})
            self.assertTrue(ModuleIcon(source if source.startswith('@') else str(MODULE_ICON_DIR / source),
                                       CLASSIC_COLORS).renderers[0].isValid(), name)
            if art:
                self.assertNotIn('#30b9ff', art.lower(), 'drawn in the theme\'s colours')
                self.assertIn('#123456', art)
        rpc = Mock()
        fake = SimpleNamespace(fixed_cards={}, dashboard_widget_cards={}, overview_board=Mock(isVisible=lambda: True), _frame_online=True,
                               _remove_widget_button=lambda _name: QPushButton('Remove'), _frame_rpc=rpc,
                               message=Mock(), refresh_dashboard_widgets=Mock(), refresh_all=Mock(),
                               remove_dashboard_widget=Mock(), dashboard_requests=0, dashboard_seen=0,
                               send_clipboard_to_frame=Mock(), receive_clipboard_from_frame=Mock())
        for method in ('_with_card_menu', '_choose_fan_profile', '_choose_performance', '_choose_theme',
                       '_show_recording_time', '_widget_rpc', '_update_dashboard_widgets', '_update_device_list'):
            setattr(fake, method, getattr(Window, method).__get__(fake))
        fake._card_icon = lambda name, box: None
        cards = {name: Window._dashboard_card(fake, name)
                 for name in ('customization', 'controls', 'capture', 'cooling', 'devices', 'clipboard')}

        def place(card, widget):
            for layout in card.column.findChildren(QHBoxLayout):
                for index in range(layout.count()):
                    if layout.itemAt(index).widget() is widget:
                        return layout
            return None
        # Switches come first, under the header, each with its name on the left.
        self.assertLess(cards['capture'].column.indexOf(place(cards['capture'], cards['capture'].switches['record'])),
                        cards['capture'].column.indexOf(cards['capture'].headline))
        bluetooth = place(cards['devices'], cards['devices'].switches['bluetooth'])
        self.assertEqual(bluetooth.itemAt(0).widget().text(), 'Bluetooth')
        self.assertTrue(cards['devices'].headline.isHidden(), 'no "Bluetooth on" headline')
        # Customization: the theme, then what follows it, then the keyboard.
        self.assertEqual(list(cards['customization'].switches), ['system_wide', 'passthrough_theme', 'takeover'])
        fake.frame_config = {'modules': {
            'customization': {'enabled': True, 'theme': 'ember', 'system_wide': True, 'keyboard': {'takeover': True}},
            'controls': {'enabled': True}, 'devices': {'enabled': True},
            'capture': {'enabled': True, 'screenshots': False, 'recording': {'block_passthrough': True}},
            'cooling': {'enabled': True, 'profile': 'quiet', 'performance': 'battery_saver'}}}
        fake.dashboard_live = {
            'controls': {'available': True, 'aux': True, 'aux_conflict': False, 'knocks': False, 'taps': True,
                         'calibrated': [], 'last': None, 'running': True},
            'capture': {'recording': True, 'stopping': False, 'seconds': 65, 'last': 'old.mp4', 'error': ''},
            'cooling': {'pwm': 74, 'pwm_max': 98, 'rpm_estimate': 3000, 'hottest': {'celsius': 41.2}},
            'devices': {'available': True, 'enabled': True, 'list': [
                {'name': 'Steam Frame Controller', 'kind': 'vr_controller', 'side': 'left', 'connected': True, 'battery': 38,
                 'charging': False}, {'name': 'Steam Frame Controller', 'kind': 'vr_controller', 'side': 'right',
                                      'connected': True, 'battery': 57}, {'name': 'Headphones', 'kind': 'audio', 'connected': False, 'battery': None}]}}
        fake.colors, fake.theme_name, fake._battery = {}, 'Classic', None
        with patch.object(QApplication.clipboard(), 'text', return_value='word ' * 200) as read:
            clip = cards['clipboard']
            Window._update_dashboard_widgets(fake)
            read.assert_not_called()
            clip.show()
            for _ in range(3):
                Window._update_dashboard_widgets(fake)
            read.assert_called_once()
            clip.hide()
            QApplication.clipboard().dataChanged.emit()
            read.assert_called_once()
            clip.show()
            self.assertEqual(read.call_count, 2)
            clip.hide()
        custom = cards['customization']
        self.assertEqual(custom.theme_picker.currentData(), 'ember')
        self.assertTrue(custom.switches['takeover'].isChecked() and custom.switches['system_wide'].isChecked())
        custom.theme_picker.activated.emit(custom.theme_picker.findData('hev'))
        self.assertEqual(rpc.call_args.args[:2], ('set_theme', {'theme': 'hev'}))
        controls = cards['controls']
        self.assertEqual([controls.switches[key].isChecked() for key in ('aux', 'knocks', 'taps')], [True, False, True])
        capture = cards['capture']
        self.assertTrue(capture.headline.text().startswith('Recording · 1:0'))
        self.assertEqual(capture.record_button.text(), 'Stop')
        capture.clock.stop()
        cooling = cards['cooling']
        self.assertEqual((cooling.temperature.text(), cooling.fan_percent.text(), cooling.fan_meter.value()),
                         ('41 °C', '76%', 76))
        self.assertEqual(cooling.performance_picker.currentData(), 'battery_saver')
        self.assertEqual(cooling.profile_picker.currentData(), 'quiet')
        devices = cards['devices']
        entries = [devices.device_list.itemAt(i).widget() for i in range(devices.device_list.count())]
        self.assertTrue(all(entry.objectName() == 'dashboardDevice' for entry in entries))
        texts = [entry.layout().itemAt(i).widget().text() for entry in entries
                 for i in range(entry.layout().count())]
        self.assertEqual(texts, ['Left Controller', 'Connected', '38%', 'Right Controller', 'Connected', '57%',
                                 'Headphones', 'Not connected'])
        clip = cards['clipboard']
        self.assertTrue(clip.preview.wordWrap() and clip.preview.text().endswith('…'))
        # A clicked switch holds its place: an older reading can't flip it back, a newer one decides.
        knocks = controls.switches['knocks']
        knocks.click()
        action, arg, done, _failed = rpc.call_args.args
        self.assertEqual((action, arg), ('set_controls', {'changes': [[['knocks', 'enabled'], True]]}))
        Window._update_dashboard_widgets(fake)  # a reading from before the change
        self.assertTrue(knocks.isChecked(), 'held while the change is on its way')
        fake.dashboard_requests = 3
        done({})
        Window._update_dashboard_widgets(fake)  # reading 0 still: older than the change
        self.assertTrue(knocks.isChecked())
        fake.dashboard_seen = 4
        fake.dashboard_live['controls']['knocks'] = True
        Window._update_dashboard_widgets(fake)
        self.assertTrue(knocks.isChecked() and not controls.holding)
        # Refused: straight back.
        controls.switches['taps'].click()
        rpc.call_args.args[3](RuntimeError('no'))
        self.assertTrue(controls.switches['taps'].isChecked() and not controls.holding)
        # The Frame away: nothing to press.
        fake._frame_online = False
        Window._update_dashboard_widgets(fake)
        self.assertFalse(custom.switches['takeover'].isEnabled())
        self.assertEqual(capture.headline.text(), 'Frame unavailable')
        for item in cards.values():
            item.close()

    def test_controls_widget_says_what_controls_is_doing(self):
        self.assertIn('controls', DASHBOARD_MODULES)
        self.assertEqual(controls_widget({}), ('Checking', ''))
        self.assertEqual(controls_widget({'available': False})[0], 'Not installed')
        self.assertEqual(controls_widget({'available': True, 'running': False}),
                         ('Waiting for SteamVR', 'Controls starts with SteamVR on the Frame.'))
        self.assertEqual(controls_widget({'available': True, 'running': True}), ('Running', ''))

    def test_grid_settles_pushed_cards_and_fills_gaps(self):
        placed = settle_grid({'a': [0, 0, 6, 4], 'b': [6, 0, 6, 4], 'c': [0, 9, 12, 3]})
        self.assertEqual(placed['c'], [0, 4, 12, 3])
        moved = settle_grid({'a': [0, 0, 6, 4], 'b': [0, 1, 6, 4], 'c': [6, 0, 6, 4]}, 'b')
        self.assertEqual(moved['b'], [0, 0, 6, 4])
        self.assertEqual(moved['a'], [0, 4, 6, 4])
        self.assertEqual(moved['c'], [6, 0, 6, 4])

    def test_card_can_land_on_any_side_with_a_landing_box(self):
        from PySide6.QtCore import QPoint
        saved = {'source': [0, 0, 4, 35], 'target': [4, 35, 4, 35]}
        for side, cell in (('left', (0, 35)), ('right', (8, 35)), ('above', (4, 0)), ('below', (4, 70))):
            with self.subTest(side=side):
                board, (source, target) = self._board(('Source', 'Target'), saved)
                # Hold the card away from the target first so the target rises to the top.
                unit = (board.width() + 16) / 12
                board.drag_preview(source, board.mapToGlobal(QPoint(round(cell[0] * unit), cell[1] * 8)), QPoint(0, 0))
                self.assertTrue(board.marker.isVisible())
                landing = board.pending[source]
                self.assertEqual((board.marker.x(), board.marker.y(), board.marker.width(), board.marker.height()),
                                 board._pixels(landing))
                board.commit(source)
                self.assertFalse(board.marker.isVisible())
                self.assertEqual((source.x(), source.y(), source.width(), source.height()), board._pixels(landing))
                self.assertFalse(source.geometry().intersects(target.geometry()))
                relation = {'left': source.geometry().right() < target.geometry().left(),
                            'right': source.geometry().left() > target.geometry().right(),
                            'above': source.geometry().bottom() < target.geometry().top(),
                            'below': source.geometry().top() > target.geometry().bottom()}[side]
                self.assertTrue(relation, (side, board.rects[source], board.rects[target]))
                board.close()

    def test_card_resizes_to_the_full_board_width_and_layout_round_trips(self):
        board, (one, two) = self._board(('One', 'Two'))
        board.resize_preview(one, 5000, 300)
        board.commit(one)
        self.assertEqual(board.rects[one][2], 12)
        self.assertEqual(one.width(), board.width())
        self.assertFalse(one.geometry().intersects(two.geometry()))
        saved = board.grid()
        board.close()
        again, (first, second) = self._board(('One', 'Two'), saved)
        self.assertEqual(again.grid(), saved)
        again.close()

    def test_card_height_steps_preserve_wrapped_content(self):
        from PySide6.QtWidgets import QApplication, QLabel
        board, (item,) = self._board(('Diagnostics',))
        reading = QLabel('A long reading that needs to wrap on compact cards. ' * 5)
        reading.setWordWrap(True)
        item.column.insertWidget(0, reading)
        QApplication.processEvents()
        board.resize_preview(item, 220, 1)
        board.commit(item)
        QApplication.processEvents()
        self.assertEqual(item.heading.text(), 'Diagnostics')
        self.assertGreaterEqual(reading.height(), reading.heightForWidth(reading.width()))
        height = item.height()
        board.resize_preview(item, item.width(), height + 8)
        board.commit(item)
        self.assertEqual(item.height(), height + 8)
        board.close()

    def test_card_grip_sits_on_the_top_edge_and_content_stays_at_the_top(self):
        from PySide6.QtWidgets import QPushButton
        board, (card_item,) = self._board(('Clipboard',))
        self.assertLessEqual(card_item.handle.geometry().bottom(), 22)
        board.close()
        loose = MovableCard('Diagnostics')
        button = QPushButton('Pull diagnostic logs')
        loose.column.addWidget(button)
        board, _cards = self._board((), None)
        board.add_card(loose)
        board.resize_preview(loose, 600, 500)
        board.commit(loose)
        self.assertLess(button.mapTo(loose, button.rect().topLeft()).y(), 110)
        board.close()

    def test_pc_file_browser_goes_anywhere_on_the_pc(self):
        fake = SimpleNamespace(pc_browse='/tmp/FrameWork/Transfer', _refresh_files=lambda _side: None)
        Window._file_up(fake, 'pc')
        self.assertEqual(Window._file_directory(fake, 'pc'), Path('/tmp/FrameWork'))
        for _ in range(5):
            Window._file_up(fake, 'pc')
        self.assertEqual(fake.pc_browse, '/')  # up as far as the top, no further
        with tempfile.TemporaryDirectory() as root:
            refreshed = []
            fake = SimpleNamespace(pc_browse='/tmp', pc_folder_edit=SimpleNamespace(text=lambda: root, setText=lambda _: None),
                                   message=SimpleNamespace(setText=self.fail),
                                   _refresh_pc_files=lambda: refreshed.append(True))
            Window.go_pc_folder(fake)
            self.assertEqual(fake.pc_browse, str(Path(root).resolve()))
            self.assertEqual(refreshed, [True])

    def test_pc_paths_display_relative_to_the_local_home(self):
        from pathlib import PurePosixPath, PureWindowsPath
        from pc_gui.common import pc_display
        from desktop_utilities import validate_pc_folder
        linux = PurePosixPath('/home/me')
        windows = PureWindowsPath(r'C:\Users\User')
        self.assertEqual(pc_display('/home/me', linux), '~')
        self.assertEqual(pc_display('/home/me/Documents/FrameWork', linux), '~/Documents/FrameWork')
        self.assertEqual(pc_display('/home/me-other/Documents/FrameWork', linux),
                         '/home/me-other/Documents/FrameWork')
        self.assertEqual(pc_display(r'c:\users\USER\Documents\FrameWork', windows), '~/Documents/FrameWork')
        self.assertEqual(pc_display(r'~\Documents\FrameWork', windows), '~/Documents/FrameWork')
        self.assertEqual(pc_display(r'D:\Documents\FrameWork', windows), r'D:\Documents\FrameWork')
        path = pc_display(r'C:\Users\User\Documents\FrameWork\Transfer', windows)
        self.assertEqual(validate_pc_folder(path), '~/Documents/FrameWork/Transfer')

    def test_home_opens_each_sides_framework_folder(self):
        with tempfile.TemporaryDirectory() as root:
            asked = []
            fake = SimpleNamespace(pc_browse='/', pc_content_root=root + '/FrameWork', frame_browse='/etc',
                                   frame_content_root='~/Documents/FrameWork', message=SimpleNamespace(setText=self.fail),
                                   _refresh_files=asked.append)
            Window._file_home(fake, 'pc')
            Window._file_home(fake, 'frame')
            self.assertEqual(fake.pc_browse, str(Path(root, 'FrameWork').resolve()))
            self.assertTrue(Path(root, 'FrameWork').is_dir())
            self.assertEqual(fake.frame_browse, '/home/steamos/Documents/FrameWork')
            self.assertEqual(asked, ['pc', 'frame'])

    def test_file_lists_right_click_offers_what_fits_the_selection(self):
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QApplication, QTreeWidget, QTreeWidgetItem
        QApplication.instance() or QApplication([])
        tree = QTreeWidget()
        tree.setSelectionMode(QTreeWidget.SelectionMode.ExtendedSelection)
        for name, kind in (('Backups', 'directory'), ('a.txt', 'file')):
            item = QTreeWidgetItem([name])
            item.setData(0, Qt.ItemDataRole.UserRole, {'kind': kind, 'name': name})
            tree.addTopLevelItem(item)
        tree.resize(300, 200)
        tree.show()
        fake = SimpleNamespace(frame_file_tree=tree, frame_browse='/home/steamos/Documents', pc_browse='/tmp',
                               _send_selected_to_pc=lambda: None, _send_selected_to_frame=lambda: None)
        texts = lambda menu: [action.text() for action in menu.actions() if action.text()]
        at = lambda row: tree.visualItemRect(tree.topLevelItem(row)).center()
        self.assertEqual(texts(Window._file_menu(fake, 'frame', at(0))), ['Open', 'Copy Path', 'Delete', 'New Folder', 'Refresh'])
        self.assertEqual(texts(Window._file_menu(fake, 'frame', at(1))), ['Send to PC', 'Copy Path', 'Delete', 'New Folder', 'Refresh'])
        self.assertEqual([item.text(0) for item in tree.selectedItems()], ['a.txt'], 'right-click selects what it is on')
        self.assertEqual(Window._file_item_path(fake, 'frame', {'name': 'a.txt'}), '~/Documents/a.txt')
        tree.clearSelection()
        empty = tree.viewport().rect().bottomRight()
        self.assertEqual(texts(Window._file_menu(fake, 'frame', empty)), ['New Folder', 'Refresh'])
        tree.close()

    def test_settings_rows_keep_their_height_on_a_tall_page(self):
        """About and Updates: a row's name, hint and buttons stay together; the page's spare height
        goes below the cards."""
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        from PySide6.QtWidgets import QApplication, QLabel, QPushButton
        from pc_gui.widgets import SettingsGroup, setting_row
        QApplication.instance() or QApplication([])
        page, layout = Window._settings_column(SimpleNamespace(_scroll_page=lambda: Window._scroll_page(None)))
        group = SettingsGroup('FrameWork')
        rows = [group.add(setting_row('License', 'GNU General Public License, version 3 or later. Copyright © 2026 ZoliSoft.',
                                      QPushButton('View License'), QPushButton('Third-Party Notices'))),
                group.add(setting_row('GitHub', 'Source code and releases', QLabel('<a href="x">ZoliSoft/FrameWork</a>')))]
        layout.addWidget(group)
        page.resize(1260, 700)
        page.show()
        QApplication.processEvents()
        self.assertEqual([row.height() for row in rows],
                         [max(row.minimumHeight(), row.minimumSizeHint().height()) for row in rows])
        page.close()

    def test_frame_file_browser_path_bar_shows_the_folder_shown(self):
        from pc_gui.files import frame_absolute, frame_display
        self.assertEqual(frame_absolute('~/Documents/FrameWork/'), '/home/steamos/Documents/FrameWork')
        self.assertEqual(frame_absolute('/usr/../etc'), '/etc')
        self.assertIsNone(frame_absolute('Documents'))
        self.assertEqual(frame_display('/home/steamos/Documents/FrameWork/Backups'), '~/Documents/FrameWork/Backups')
        self.assertEqual(frame_display('/etc'), '/etc')
        shown, asked = [], []
        fake = SimpleNamespace(frame_browse='/home/steamos/Documents/FrameWork/Transfer', frame_listing=None,
                               frame_config={'modules': {'customization': {'transfer_folder': '~/Documents/FrameWork/Transfer'}}},
                               frame_folder_edit=SimpleNamespace(hasFocus=lambda: False, setText=shown.append),
                               frame_file_location=SimpleNamespace(hide=lambda: None, show=lambda: None, setText=lambda _t: None),
                               frame_file_tree=None, _fill_file_tree=lambda *_args: None,
                               _refresh_files=lambda side: asked.append(fake.frame_browse))
        fake._frame_transfer_folder = lambda: Window._frame_transfer_folder(fake)
        fake._frame_relative = lambda: Window._frame_relative(fake)
        fake._valid_frame_folder = Window._valid_frame_folder
        # Up from the transfer folder, and up again: past the content root.
        Window._file_up(fake, 'frame')
        Window._file_up(fake, 'frame')
        self.assertEqual(asked, ['/home/steamos/Documents/FrameWork', '/home/steamos/Documents'])
        self.assertEqual(Window._frame_target(fake), {'path': '/home/steamos/Documents'})
        # Into a folder: the path bar shows it (no second line under it).
        fake.frame_browse = '/home/steamos/Documents/FrameWork/Backups'
        Window._fill_frame_listing(fake, {'path': '/home/steamos/Documents/FrameWork/Backups', 'directories': [], 'files': []},
                                   '/home/steamos/Documents/FrameWork/Backups')
        self.assertEqual(shown[-1], '~/Documents/FrameWork/Backups')
        # Inside the transfer folder an older Frame is asked by its relative path too.
        fake.frame_browse = '/home/steamos/Documents/FrameWork/Transfer/Old'
        self.assertEqual(Window._frame_target(fake), {'path': '/home/steamos/Documents/FrameWork/Transfer/Old', 'relative': 'Old'})

    def test_card_titles_actions_and_move_bar_share_one_row(self):
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        from PySide6.QtCore import QPoint
        from PySide6.QtWidgets import QApplication, QPushButton
        app = QApplication.instance() or QApplication([])
        for title, action in (('Directories', None), ('Desktop capture', 'Restart')):
            with self.subTest(title=title):
                card = MovableCard(title)
                button = QPushButton(action) if action else None
                if button:
                    card.set_header_action(button)
                card.resize(500, 220)
                card.show()
                app.processEvents()
                heading = card.findChild(type(card.handle), 'cardHeading')
                self.assertLessEqual(abs(card.handle.geometry().center().x() - card.width() / 2), 1)
                self.assertLess(card.handle.geometry().bottom(), heading.geometry().top() + 4)
                if button:
                    button_y = button.mapTo(card, QPoint()).y() + button.height() / 2
                    self.assertLessEqual(abs(button_y - heading.geometry().center().y()), 5)
                card.set_collapsed(True)
                self.assertFalse(card.body.isVisible())
                self.assertEqual(card.chevron.accessibleName(), 'Expand ' + title)
                card.set_collapsed(False)
                self.assertTrue(card.body.isVisible())
                card.close()

    def test_first_frame_install_takes_the_newest_release_or_the_one_it_carries(self):
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        from PySide6.QtWidgets import QApplication, QWidget
        app = QApplication.instance() or QApplication([])
        # PAIRING_FILE is set from STATE_DIR on import: patched too, or the test reads the real one.
        with tempfile.TemporaryDirectory() as root, patch('pc_gui.common.STATE_DIR', Path(root)), \
                patch('pc_gui.common.PAIRING_FILE', Path(root) / 'pairing.json'):
            parent = QWidget()
            parent.frame_host = 'steamos@frame'
            dialog = FrameInstallDialog(parent)
            calls = []
            dialog._run = lambda program, args, callback, **kwargs: calls.append((program, args, callback))
            dialog._prepare_bundle()
            self.assertEqual(calls[0][1][1:], ['--latest', 'stable'])
            carried = Path(root) / 'frame-install.tar.gz'
            # GitHub is away and this app brings none (the source tree): it says so.
            with patch('pc_gui.install_dialog.INSTALL_BUNDLE', carried):
                dialog._latest_found()
                self.assertIn('No FrameWork release could be found', dialog.state.text())
                self.assertEqual(len(calls), 1)
                # It brings one, and GitHub has nothing newer: that one, without a download.
                carried.write_bytes(b'x')
                dialog._last_process_output = b'{"tag": "v1.0.16"}'
                dialog._latest_found()
                self.assertEqual((dialog.bundle, dialog.release_tag), (carried, 'v' + SOURCE_VERSION))
                self.assertIn('included with this PC App', dialog.log.toPlainText())
                self.assertEqual(calls.pop()[0], 'scp')
                dialog.carried, dialog.archive_uploaded = False, False
            # A newer one, or none brought along: downloaded.
                dialog._last_process_output = b'{"tag": "v99.0.0"}'
                dialog._latest_found()
                self.assertEqual(calls.pop()[1][1:3], ['--download', 'v99.0.0'])
                carried.unlink()
                dialog._last_process_output = b'{"tag": "v1.0.16"}'
                dialog._latest_found()
            self.assertEqual(calls[1][1][1:3], ['--download', 'v1.0.16'])
            self.assertEqual(calls[1][1][4:], ['frame'])
            self.assertEqual(calls[1][2], dialog._copy_bundle)
            (Path(root) / 'pairing.json').write_text('{"token":"test","port":47621}')
            installed = []
            dialog.window = SimpleNamespace(frame_host='steamos@frame', refresh_theme=lambda: None,
                                            refresh_status=lambda: None,
                                            _update_installed_target=lambda *args: installed.append(args))
            dialog._installed()
            self.assertEqual(installed, [('frame', 'v1.0.16')])
            self.assertEqual(calls[2][0], 'ssh')
            calls[2][2]()
            self.assertEqual(calls[3][0], 'scp')
            calls[3][2]()
            self.assertEqual(calls[4][0], 'ssh')
            calls[4][2]()
            self.assertIn('paired', dialog.state.text())
            dialog.reject()
        self.assertIsNotNone(app)

    def test_update_banner_names_only_outdated_installations(self):
        class Widget:
            def __init__(self):
                self.visible = False
                self.text = ''

            def setText(self, value):
                self.text = value

            def show(self):
                self.visible = True

            def hide(self):
                self.visible = False

            def setVisible(self, value):
                self.visible = value

        def window(**values):
            rows = {'both': (Widget(), Widget()), 'frame': (Widget(), Widget()), 'pc': (Widget(), Widget())}
            return SimpleNamespace(**{'latest_release_versions': None, 'dismissed_update': {}, 'update_rows': rows,
                                      'update_banner': Widget(), 'update_channel': 'stable', 'latest_release_notes': 'notes',
                                      'frame_update_button': Widget(), 'pc_update_button': Widget(),
                                      'both_update_button': Widget(), 'notes_button': Widget(), 'message': Widget(),
                                      'frame_version_label': Widget(), '_show_install_choice': lambda: None, '_frame_online': True, 'update_status_label': Widget(), **values})

        for frame, pc, label in ((None, '1.0.12', 'PC companion'),
                                 ('1.0.12', '1.0.13', 'Frame'),
                                 ('1.0.12', '1.0.12', 'Frame and PC companion')):
            with self.subTest(frame=frame, pc=pc):
                fake = window(latest_release='v1.0.13', frame_version=frame, pc_version=pc)
                rows = fake.update_rows
                Window._refresh_update_offer(fake)
                self.assertTrue(fake.update_banner.visible)
                self.assertTrue(fake.notes_button.visible)
                both = label == 'Frame and PC companion'
                self.assertEqual(fake.update_targets, {'frame', 'pc'} if both else {label.lower().split()[0]})
                if both:
                    # One offer, one button: the Frame first, the PC companion's restart last.
                    self.assertTrue(rows['both'][0].visible)
                    self.assertEqual(rows['both'][1].text, 'FrameWork v1.0.13 is available for the Frame and this PC.')
                    # The Updates tab says the same.
                    self.assertEqual(fake.update_status_label.text, 'FrameWork v1.0.13 is available for the Frame and this PC.')
                    self.assertEqual(fake.frame_version_label.text, '1.0.12')
                    self.assertFalse(rows['frame'][0].visible or rows['pc'][0].visible)
                    self.assertTrue(fake.both_update_button.visible)
                    self.assertFalse(fake.frame_update_button.visible or fake.pc_update_button.visible)
                else:
                    self.assertFalse(rows['both'][0].visible or fake.both_update_button.visible)
                    for target in fake.update_targets:
                        self.assertTrue(rows[target][0].visible)
                        self.assertTrue(rows[target][1].text.startswith(('Frame' if target == 'frame' else 'PC App') + ' update'))
                Window.dismiss_update(SimpleNamespace(latest_release=fake.latest_release, dismissed_update=fake.dismissed_update,
                                                      _save_settings=lambda: None,
                                                      _refresh_update_offer=lambda: Window._refresh_update_offer(fake)),
                                      'both' if both else next(iter(fake.update_targets)))
                self.assertFalse(fake.update_banner.visible)
        fake = window(latest_release='v1.0.20', frame_version='1.0.19', pc_version='1.0.19',
                      latest_release_versions={'frame': '1.0.19', 'pc': '1.0.20'})
        Window._refresh_update_offer(fake)
        self.assertEqual(fake.update_targets, {'pc'})
        self.assertFalse(fake.update_rows['frame'][0].visible)
        self.assertTrue(fake.update_rows['pc'][0].visible)
        # The Beta channel names a beta as one.
        fake = window(latest_release='v1.0.30-beta.2', frame_version='1.0.29', pc_version='1.0.29', update_channel='beta')
        Window._refresh_update_offer(fake)
        self.assertIn('v1.0.30-beta.2 beta is available', fake.update_rows['both'][1].text)
        # What's New covers everything since the older of the two installs.
        notes = '\n\n'.join(f'# FrameWork v1.0.{n}' + (' (stable)' if n % 2 else '') + f': release {n}\n\nChanged {n}.' for n in (31, 30, 29, 28))
        fake = SimpleNamespace(latest_release='v1.0.31', latest_release_notes=notes, update_targets=frozenset({'frame', 'pc'}),
                               frame_version='1.0.29', pc_version='1.0.28')
        text = Window.update_notes(fake)
        self.assertEqual([line for line in text.splitlines() if line.startswith('# ')],
                         ['# FrameWork v1.0.31 (stable): release 31', '# FrameWork v1.0.30: release 30', '# FrameWork v1.0.29 (stable): release 29'])

    def test_switching_channel_replaces_an_in_flight_update_check(self):
        from unittest.mock import Mock

        previous_check = Mock()
        previous_check.arguments.return_value = ['frame_install.py', '--latest', 'beta']
        stable_check = Mock()
        fake = SimpleNamespace(update_process=previous_check, update_channel='beta', message=Mock(),
                               frame_host='steamos@frame', _save_settings=Mock(), _frame_rpc=Mock(),
                               _refresh_update_offer=Mock())
        fake.check_for_updates = Window.check_for_updates.__get__(fake)
        fake._release_checked = Window._release_checked.__get__(fake)

        with patch('pc_gui.updates.QProcess', return_value=stable_check), patch('pc_gui.updates.QTimer'):
            Window.set_update_channel(fake, 'stable')
        previous_check.kill.assert_called_once_with()
        stable_check.start.assert_called_once_with()
        self.assertEqual(stable_check.setArguments.call_args.args[0][-2:], ['--latest', 'stable'])
        self.assertIs(fake.update_process, stable_check)
        fake._release_checked(previous_check, 0, True)
        previous_check.readAllStandardOutput.assert_not_called()
        previous_check.deleteLater.assert_called_once_with()
        self.assertIs(fake.update_process, stable_check)

    def test_a_background_recheck_keeps_the_offer_shown_until_github_answers(self):
        from unittest.mock import Mock

        def fake_window(**extra):
            fake = SimpleNamespace(update_process=None, update_channel='stable', message=Mock(), install_dialog=None,
                                   frame_host='steamos@frame', _save_settings=Mock(), _frame_rpc=Mock(),
                                   _refresh_update_offer=Mock(), latest_release='v1.2.1',
                                   latest_release_versions={'frame': '1.2.1', 'pc': '1.2.1'},
                                   latest_release_notes='notes', **extra)
            fake.check_for_updates = Window.check_for_updates.__get__(fake)
            fake._release_checked = Window._release_checked.__get__(fake)
            return fake

        fake = fake_window()
        check = Mock()
        with patch('pc_gui.updates.QProcess', return_value=check), patch('pc_gui.updates.QTimer'):
            fake.check_for_updates(background=True)
        check.start.assert_called_once_with()
        self.assertEqual(fake.latest_release, 'v1.2.1', 'the banner stays while GitHub is asked')
        fake._refresh_update_offer.assert_not_called()
        fake._release_checked(check, 1, False, True)  # GitHub unreachable
        self.assertEqual((fake.latest_release, fake.latest_release_versions['pc']), ('v1.2.1', '1.2.1'))
        fake._refresh_update_offer.assert_not_called()
        fake.message.setText.assert_not_called()
        self.assertIsNone(fake.update_process)

        # A check already running, or an install dialog open, is left alone.
        for busy in ({'update_process': Mock()}, {'install_dialog': Mock(isVisible=Mock(return_value=True))}):
            fake = fake_window()
            for name, value in busy.items():
                setattr(fake, name, value)
            with patch('pc_gui.updates.QProcess') as process:
                fake.check_for_updates(background=True)
            process.assert_not_called()
            fake._frame_rpc.assert_not_called()

        # The check on opening still clears the offer first and reports a failure as before.
        fake = fake_window()
        check = Mock()
        with patch('pc_gui.updates.QProcess', return_value=check), patch('pc_gui.updates.QTimer'):
            fake.check_for_updates()
        self.assertIsNone(fake.latest_release)
        fake._release_checked(check, 1, False)
        self.assertIsNone(fake.latest_release)

    def test_pc_update_installs_then_waits_for_restart_framework(self):
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        from PySide6.QtWidgets import QApplication, QWidget
        app = QApplication.instance() or QApplication([])
        for steamvr, appimage in ((False, False), (True, False), (False, True), (True, True)):
            with self.subTest(steamvr=steamvr, appimage=appimage), tempfile.TemporaryDirectory() as root, \
                    patch('pc_gui.common.STATE_DIR', Path(root) / 'state'):
                if appimage:
                    from frame_install import PC_APPIMAGE
                    installer = Path(root) / PC_APPIMAGE
                    installer.touch()
                else:
                    installer = Path(root) / 'source/pc/install-pc.sh'
                    installer.parent.mkdir(parents=True)
                    installer.write_text('#!/bin/bash\n')
                parent = QWidget()
                parent.status = {'steamvr': {'running': steamvr}}
                dialog = FrameInstallDialog(parent, 'v1.0.19', {'pc'})
                self.assertTrue(dialog.check_button.isHidden())
                dialog.workdir = Path(root)
                calls, timers = [], []
                dialog._run = lambda program, args, callback, **kwargs: calls.append((program, args, callback, kwargs))
                dialog._pc_ready()  # downloaded: the install follows without another press
                if appimage:
                    self.assertEqual(calls[0][:2], (str(installer), ['--install', '--defer-restart']))
                    self.assertEqual(calls[0][3]['env_vars'], {'APPIMAGE_EXTRACT_AND_RUN': '1'})
                else:
                    self.assertEqual(calls[0][:2], ('bash', [str(installer)]))
                    self.assertEqual(calls[0][3]['env_vars'], {'FRAMEWORK_PC_DEFER_RESTART': '1'})
                self.assertTrue(calls[0][3]['live'])
                with patch('pc_gui.install_dialog.QTimer.singleShot', lambda ms, fn: timers.append(fn)):
                    calls[0][2]()
                # The update completes, then waits for Restart FrameWork: nothing closes on its own.
                self.assertEqual(timers, [])
                self.assertEqual(dialog.progress.value(), dialog.progress.maximum())
                self.assertFalse(dialog.restart_button.isHidden())
                self.assertEqual(dialog.restart_button.text(), 'Restart FrameWork')
                self.assertIn('Choose Restart FrameWork', dialog.state.text())
                # A restart would end the companion's SteamVR connection: it says so.
                self.assertEqual('SteamVR is running on this PC' in dialog.state.text(), steamvr)
                with patch('subprocess.run', return_value=SimpleNamespace(returncode=0)) as scheduled, \
                        patch('pc_gui.install_dialog.QApplication') as application:
                    dialog.restart_application()
                self.assertEqual(scheduled.call_args.args[0][0:4],
                                 ['systemd-run', '--user', '--collect', '--on-active=2s'])
                application.instance.return_value.quit.assert_called_once()
                # The restarted tray service starts hidden; the note brings the window back, once.
                from pc_gui.common import take_reopen
                self.assertTrue(take_reopen())
                self.assertFalse(take_reopen())
                dialog.reject()
        self.assertIsNotNone(app)

    def test_frame_update_is_one_press_and_shows_each_install_stage_live(self):
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        from PySide6.QtWidgets import QApplication, QWidget
        app = QApplication.instance() or QApplication([])
        parent = QWidget()
        parent.frame_host = 'steamos@frame'
        dialog = FrameInstallDialog(parent, 'v1.0.24', {'frame'})
        self.assertTrue(dialog.check_button.isHidden())
        self.assertTrue(dialog.developer_mode.isChecked(), 'an update needs no Developer Mode confirmation')
        calls = []
        dialog._run = lambda program, args, callback, **kwargs: calls.append((program, args, callback, kwargs))
        dialog._ready()  # readiness passed: the install starts without another press
        self.assertEqual(calls[-1][0], 'ssh')
        self.assertTrue(calls[-1][3]['live'])
        self.assertEqual(dialog.progress.value(), 5)

        class Output:
            def __init__(self, *chunks):
                self.chunks = list(chunks)

            def readAllStandardOutput(self):
                return self.chunks.pop(0) if self.chunks else b''
        dialog.process = object()  # a step is running
        out = Output(b'Checking Steam UI...\nFrameWork install: Building the native panel (about 20 sec',
                     b'onds)\ng++ warning\n')
        dialog._read_live(out)
        self.assertEqual(dialog.step_text, 'Installing FrameWork on the Frame…', 'a half line waits for its end')
        dialog._read_live(out)
        self.assertEqual(dialog.step_text, 'Building the native panel (about 20 seconds)…')
        self.assertIn('g++ warning', dialog.log.toPlainText())
        dialog.step_started -= 12
        dialog._show_step()
        self.assertEqual(dialog.state.text(), 'Building the native panel (about 20 seconds)… · 12 s')
        dialog.process = None
        dialog.release_tag = 'v1.0.24'
        dialog._paired()
        self.assertIn('FrameWork 1.0.24 is running on the Frame', dialog.state.text())
        self.assertIn('SteamVR did not need restarting', dialog.state.text())
        self.assertEqual(dialog.progress.value(), dialog.progress.maximum())
        dialog.reject()
        self.assertIsNotNone(app)

    def test_reinstall_reads_the_frame_first_and_can_be_clean(self):
        """FrameWork was on this Frame before: Reinstall reads what the Frame has (read-only), runs the
        readiness check, and installs, as a clean install when chosen."""
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        from PySide6.QtWidgets import QApplication, QWidget
        from frame_install import DEBUG_FORWARDS_PASSWORD_NEEDED, REINSTALL_CHECK
        app = QApplication.instance() or QApplication([])
        parent = QWidget()
        parent.frame_host = 'steamos@frame'
        dialog = FrameInstallDialog(parent, None, {'frame'}, reinstall=True)
        self.assertEqual(dialog.windowTitle(), 'Reinstall FrameWork on the Frame')
        self.assertEqual(dialog.install_button.text(), 'Reinstall on Frame')
        self.assertTrue(dialog.developer_mode.isChecked(), 'it ran here before: no Developer Mode question')
        self.assertFalse(dialog.clean_install.isHidden())
        self.assertFalse(dialog.clean_install.isChecked(), 'a plain reinstall unless chosen')
        calls = []
        dialog._run = lambda program, args, callback, **kwargs: calls.append((program, args, callback, kwargs))
        dialog.check()
        self.assertEqual(calls[-1][2], dialog._check_installed, 'after the connection: the installed check')
        dialog._check_installed()
        self.assertEqual(calls[-1][3]['data'], REINSTALL_CHECK)
        self.assertEqual(calls[-1][2], dialog._prepare_bundle)
        dialog._remote_preflight()
        self.assertNotIn('close-debugger-forwards', calls[-1][3]['data'])
        on_failure = calls[-1][3]['failed']
        self.assertFalse(on_failure(1), 'other failures cannot authorize changes')
        with patch('pc_gui.install_dialog.QInputDialog.getText', return_value=('', False)) as prompt:
            count = len(calls)
            self.assertTrue(on_failure(DEBUG_FORWARDS_PASSWORD_NEEDED))
            self.assertEqual(len(calls), count)
            self.assertIn('Readiness paused', dialog.state.text())
            prompt.assert_called_once()
        with patch('pc_gui.install_dialog.QInputDialog.getText', return_value=('test $ password', True)):
            self.assertTrue(on_failure(DEBUG_FORWARDS_PASSWORD_NEEDED))
        self.assertEqual(calls[-1][2], dialog._ready)
        self.assertIn('close-debugger-forwards', calls[-1][3]['data'])
        self.assertIn('\ntest $ password\n', calls[-1][3]['data'])
        self.assertNotIn('test $ password', ' '.join(calls[-1][1]) + dialog.log.toPlainText())
        dialog._ready()
        self.assertTrue(dialog.install_button.isEnabled(), 'it waits for Reinstall on Frame')
        dialog.clean_install.setChecked(True)
        self.assertFalse(dialog.frame_password.isHidden(), 'the Cooling controller can come with it')
        dialog.frame_password.setText('pa ss$1')
        dialog.install()
        self.assertIn('FRAMEWORK_SUDO_STDIN=1 FRAMEWORK_CLEAN_INSTALL=1 bash "$stage/install.sh"', calls[-1][3]['data'])
        self.assertIn('\npa ss$1\nFRAMEWORK_PASSWORD_', calls[-1][3]['data'])
        self.assertNotIn('pa ss', ' '.join(calls[-1][1]), 'never in a command line')
        self.assertEqual(dialog.frame_password.text(), '', 'not kept once sent')
        self.assertFalse(dialog.clean_install.isEnabled())
        dialog.release_tag = 'v1.1.1'
        dialog._paired()
        self.assertIn('FrameWork 1.1.1 is reinstalled', dialog.state.text())
        dialog.reject()
        # A first install has neither.
        first = FrameInstallDialog(parent, None, {'frame'})
        self.assertTrue(first.clean_install.isHidden() and not first.reinstall)
        self.assertFalse(first.frame_password.isHidden())
        update = FrameInstallDialog(parent, 'v1.1.4', {'frame'})
        self.assertTrue(update.frame_password.isHidden(), 'a one-step update asks nothing')
        update.reject()
        self.assertNotIn('FRAMEWORK_CLEAN_INSTALL', __import__('frame_install').installation_script(
            '/home/steamos/Downloads/framework-oneclick-' + '0' * 32 + '.tar.gz'))
        first.reject()
        self.assertIsNotNone(app)

    def test_versions_card_offers_install_or_reinstall(self):
        from pc_gui.updates import UpdatesMixin
        button = SimpleNamespace(text='', tip='', setText=lambda value: setattr(button, 'text', value),
                                 setToolTip=lambda value: setattr(button, 'tip', value))
        for version, known, label in ((None, None, 'Install FrameWork'), ('1.1.0', None, 'Reinstall'),
                                      (None, '1.0.30', 'Reinstall')):
            with self.subTest(version=version, known=known), \
                    patch('pc_gui.updates.offline_frame', return_value=SimpleNamespace(known_version=lambda _host: known)):
                fake = SimpleNamespace(frame_version=version, frame_host='steamos@frame', install_button=button)
                fake._frame_known = lambda: UpdatesMixin._frame_known(fake)
                UpdatesMixin._show_install_choice(fake)
                self.assertEqual(button.text, label)

    def test_update_both_does_the_frame_then_the_pc_and_retries_only_what_failed(self):
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        from PySide6.QtWidgets import QApplication, QWidget
        app = QApplication.instance() or QApplication([])
        with self.assertRaises(ValueError):
            FrameInstallDialog(QWidget(), None, {'frame', 'pc'})  # a first install is the Frame alone
        with tempfile.TemporaryDirectory() as root, patch('pc_gui.common.STATE_DIR', Path(root) / 'state'), \
                patch('pc_gui.common.PAIRING_FILE', Path(root) / 'state/pairing.json'):
            (Path(root) / 'state').mkdir()
            (Path(root) / 'state/pairing.json').write_text('{}')
            (Path(root) / 'source/pc').mkdir(parents=True)
            (Path(root) / 'source/pc/install-pc.sh').write_text('#!/bin/bash\n')
            parent = QWidget()
            parent.frame_host = 'steamos@frame'
            parent.status = {'steamvr': {'running': False}}
            parent.refresh_theme = parent.refresh_status = lambda: None
            parent._update_installed_target = lambda *_args: None
            dialog = FrameInstallDialog(parent, 'v1.0.29', {'frame', 'pc'})
            self.assertTrue(dialog.check_button.isHidden())
            self.assertEqual(dialog.progress.maximum(), 8)
            dialog.workdir = Path(root)
            calls = []
            dialog._run = lambda program, args, callback, **kwargs: calls.append((program, args, callback, kwargs))
            dialog._ready()                      # the Frame's readiness passed: install
            self.assertEqual(dialog.progress.value(), 5)
            calls[-1][2]()                       # installed; pairing follows
            self.assertEqual(dialog.progress.value(), 6)
            calls[-1][2]()
            calls[-1][2]()
            calls[-1][2]()   # pairing: folder, copy, permissions
            self.assertTrue(dialog.frame_done)
            self.assertEqual(calls[-1][0], 'bash', 'the PC companion follows the Frame')
            self.assertEqual(dialog.progress.value(), 7)
            # The PC step fails: the message says the Frame is done, and Try Again redoes only the PC.
            process = SimpleNamespace(program=lambda: 'bash', deleteLater=lambda: None,
                                      readAllStandardOutput=lambda: b'')
            dialog.process = process
            dialog._finished(process, 1, None, live=True)
            self.assertIn('FrameWork is updated on the Frame, but the PC app update stopped', dialog.state.text())
            before = len(calls)
            dialog.check()
            self.assertEqual(calls[before][0], 'bash')
            self.assertEqual(len(calls), before + 1, 'no Frame step runs again')
            timers = []
            with patch('pc_gui.install_dialog.QTimer.singleShot', lambda ms, fn: timers.append(fn)):
                calls[-1][2]()
            self.assertEqual(dialog.progress.value(), 8)
            self.assertIn('FrameWork 1.0.29 is running on the Frame. PC App 1.0.29 installed. Choose Restart FrameWork',
                          dialog.state.text())
            self.assertEqual(timers, [])
            self.assertFalse(dialog.restart_button.isHidden())
            dialog.reject()
        self.assertIsNotNone(app)

    def test_closing_the_window_ends_its_process_and_maybe_frameworks(self):
        from pc_gui.tray import QUIT_ALL
        for keep, in_tray, status in ((True, True, 0), (False, True, QUIT_ALL), (True, False, QUIT_ALL)):
            with self.subTest(keep=keep, in_tray=in_tray):
                event = SimpleNamespace(accept=lambda: setattr(event, 'accepted', True))
                fake = SimpleNamespace(close_to_tray=keep, in_tray=in_tray)
                with patch('framework_gui.QApplication') as application:
                    Window.closeEvent(fake, event)
                self.assertTrue(event.accepted)
                application.instance.return_value.exit.assert_called_once_with(status)

    def test_the_tray_loads_no_web_engine_and_the_service_never_exits_42(self):
        import subprocess
        pc = Path(__file__).resolve().parents[1] / 'pc'
        probe = ('import sys; sys.path.insert(0, %r); import pc_gui.tray; '
                 'print(any(name.startswith("PySide6.QtWebEngine") for name in sys.modules))' % str(pc))
        result = subprocess.run([sys.executable, '-c', probe], capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout.strip(), 'False')
        unit = (pc / 'framework-pc-gui.service').read_text()
        self.assertIn('Environment=FRAMEWORK_PC_TRAY_SERVICE=1', unit)
        self.assertNotIn('42', unit)
        # framework_gui.py hands every launch but --window to the tray before loading the window.
        source = (pc / 'framework_gui.py').read_text()
        self.assertLess(source.index("sys.exit(tray.run(sys.argv[1:]))"), source.index('from pc_gui.frame_view'))

    def test_login_minimization_keeps_manual_and_update_reopen_visible(self):
        from unittest.mock import Mock
        from pc_gui import tray

        cases = [
            (True, False, True, True, None),
            (True, False, True, False, ((), {'minimized': True})),
            (True, False, False, True, ((), {'minimized': False})),
            (False, False, True, True, ((False,), {})),
            (True, True, True, True, ((True,), {})),
        ]
        for tray_start, reopened, minimize, has_tray, expected in cases:
            with self.subTest(tray_start=tray_start, reopened=reopened, minimize=minimize, has_tray=has_tray), \
                    patch.dict(os.environ, {'FRAMEWORK_PC_TRAY_SERVICE': '1'}), \
                    patch('pc_gui.tray.QLocalServer'), patch('pc_gui.tray.QIcon'), patch('pc_gui.tray.restore_icon'), \
                    patch('pc_gui.tray.take_reopen', return_value=reopened), \
                    patch('pc_gui.tray.common.read_settings', return_value={'start_minimized': minimize}), \
                    patch('pc_gui.tray.Tray') as factory:
                factory.return_value.icon = has_tray
                tray.main(Mock(), tray_start)
                window = factory.return_value.open_window
                if expected is None:
                    window.assert_not_called()
                else:
                    self.assertEqual(window.call_args, expected)

    def test_a_slow_switch_shows_pending_and_reverts_on_failure(self):
        from unittest.mock import Mock
        from PySide6.QtCore import QPoint, Qt
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QApplication, QLabel
        from pc_gui.widgets import ThemedSwitch, setting_row

        app = QApplication.instance() or QApplication([])
        switch = ThemedSwitch('', progress=True)
        note = QLabel()
        row = setting_row('Start Monitors with SteamVR', note, switch)
        row.resize(450, 80)
        row.show()
        app.processEvents()
        window = SimpleNamespace(_run_utility=Mock())

        def change(enabled):  # as Start on Login does: a utility process, then its answer
            switch.begin_change(enabled)

            def failed(error):
                switch.finish_change(not enabled)
                note.setText(str(error))
                return True
            window._run_utility('true', [], lambda _output: switch.finish_change(enabled), on_error=failed)
        switch.toggled.connect(change)
        QTest.mouseClick(row, Qt.MouseButton.LeftButton, pos=QPoint(40, 20))
        self.assertTrue(switch.isChecked())
        self.assertFalse(switch.isEnabled())
        self.assertEqual(switch.accessibleDescription(), '', 'fast changes have no progress flash')
        QTest.mouseClick(row, Qt.MouseButton.LeftButton, pos=QPoint(40, 20))
        window._run_utility.assert_called_once()
        window._run_utility.call_args.kwargs['on_error'](ValueError('Stop SteamVR before changing Monitors autostart.'))
        self.assertFalse(switch.isChecked())
        self.assertTrue(switch.isEnabled())
        self.assertEqual(switch.accessibleDescription(), '')
        self.assertIn('Stop SteamVR', note.text())

        track = QPoint(switch.width() - 28, switch.height() // 2)
        switch_pos = switch.pos()
        QTest.mouseClick(switch, Qt.MouseButton.LeftButton, pos=track)
        self.assertTrue(switch.isChecked(), 'the right side of the painted slider accepts clicks')
        QTest.qWait(475)
        self.assertEqual(switch.accessibleDescription(), 'Enabling…')
        self.assertEqual(switch.pos(), switch_pos, 'progress keeps the slider in place')
        window._run_utility.call_args.args[2](b'')
        self.assertTrue(switch.isChecked())
        self.assertTrue(switch.isEnabled())
        self.assertEqual(switch.accessibleDescription(), 'On')
        QTest.mouseClick(switch, Qt.MouseButton.LeftButton, pos=track)
        self.assertFalse(switch.isChecked(), 'completion text does not lock out the next click')
        window._run_utility.call_args.args[2](b'')
        self.assertFalse(switch.isChecked())
        self.assertTrue(switch.isEnabled())
        self.assertEqual(switch.accessibleDescription(), '')
        row.close()
        self.assertIsNotNone(app)

    def test_the_tray_starts_the_window_process_and_follows_its_exit(self):
        from pc_gui import tray
        program, arguments = tray.window_command(True, reopened=True)
        self.assertEqual(program, sys.executable)
        self.assertEqual(arguments[-4:], [str(tray.GUI), '--window', '--in-tray', '--reopened'])
        self.assertNotIn('--in-tray', tray.window_command(False)[1])
        self.assertEqual(tray.status_label({'capture': {'state': 'stuck'}}), 'Capture needs recovery')
        self.assertEqual(tray.status_label({'capture': {'state': 'streaming'}}), 'Desktop streaming')
        self.assertEqual(tray.status_label({}), 'Ready')
        for code, icon, quits in ((0, True, False), (1, True, False), (tray.QUIT_ALL, True, True), (0, False, True)):
            with self.subTest(code=code, icon=icon):
                process = SimpleNamespace(deleteLater=lambda: None)
                fake = SimpleNamespace(window=process, icon=object() if icon else None)
                with patch('pc_gui.tray.QApplication') as application:
                    tray.Tray._window_finished(fake, process, code)
                self.assertIsNone(fake.window)
                self.assertEqual(application.instance.return_value.quit.called, quits)
        # A finished window that is no longer the current one changes nothing.
        current = object()
        fake = SimpleNamespace(window=current, icon=None)
        with patch('pc_gui.tray.QApplication') as application:
            tray.Tray._window_finished(fake, SimpleNamespace(), tray.QUIT_ALL)
        self.assertIs(fake.window, current)
        application.instance.return_value.quit.assert_not_called()

    def test_open_window_shows_the_running_window_instead_of_starting_another(self):
        from pc_gui import tray
        fake = SimpleNamespace(window_running=lambda: True)
        with patch('pc_gui.tray.send') as send, patch('pc_gui.tray.QProcess') as process:
            tray.Tray.open_window(fake)
        send.assert_called_once_with(tray.window_socket_name(), b'show')
        process.assert_not_called()

    def test_menu_launch_starts_the_tray_service_and_shows_it(self):
        from pc_gui import tray
        with tempfile.TemporaryDirectory() as root:
            config = Path(root) / 'config'
            unit = config / 'systemd/user/framework-pc-gui.service'
            with patch.dict(os.environ, {'XDG_CONFIG_HOME': str(config)}):
                self.assertFalse(tray.start_tray_service('sock'), 'no service installed: this launch is the tray')
                unit.parent.mkdir(parents=True)
                unit.write_text('[Service]\n')
                answers = iter([False, False, True])
                with patch('pc_gui.tray.subprocess.run', return_value=SimpleNamespace(returncode=0)) as run, \
                        patch('pc_gui.tray.show_running', side_effect=lambda *a: next(answers)) as show, \
                        patch('pc_gui.tray.time.sleep'):
                    self.assertTrue(tray.start_tray_service('sock'))
                self.assertEqual(run.call_args.args[0], ['systemctl', '--user', 'start', 'framework-pc-gui.service'])
                self.assertEqual(show.call_count, 3, 'waits for the service to answer, then shows its window')
                with patch('pc_gui.tray.subprocess.run', return_value=SimpleNamespace(returncode=1)):
                    self.assertFalse(tray.start_tray_service('sock'))

    def test_kwin_remembers_where_the_window_was(self):
        import configparser
        import subprocess
        from pc_gui import placement
        with tempfile.TemporaryDirectory() as root:
            rules = Path(root) / 'kwinrulesrc'
            rules.write_text('[General]\nOrder=other-rule\n\n[other-rule]\nwmclass=x\n')
            calls = []

            def run(command, **kwargs):
                calls.append(command)
                if command[0] == 'kwriteconfig6':  # what kwriteconfig6 does, enough for this
                    parser = configparser.ConfigParser(interpolation=None, strict=False)
                    parser.optionxform = str
                    parser.read(command[2])
                    group, key, value = command[4], command[6], command[7]
                    if not parser.has_section(group):
                        parser.add_section(group)
                    parser.set(group, key, value)
                    with open(command[2], 'w') as file:
                        parser.write(file, space_around_delimiters=False)
                return subprocess.CompletedProcess(command, 0)
            with patch('pc_gui.placement.shutil.which', return_value='/usr/bin/tool'):
                self.assertFalse(placement.ensure_window_rule(rules, run, desktop='GNOME'))
                self.assertEqual(calls, [])
                self.assertTrue(placement.ensure_window_rule(rules, run, desktop='KDE'))
                text = rules.read_text()
                self.assertIn('Order=other-rule,framework-pc-window', text)
                self.assertIn('wmclass=org.framework.PCCompanion', text)
                self.assertIn('positionrule=4', text)
                self.assertIn('types=1', text)
                self.assertEqual(calls[-1], ['qdbus6', 'org.kde.KWin', '/KWin', 'reconfigure'])
                # KWin filled in what it remembered; the next start leaves the rule alone.
                with open(rules, 'a') as file:
                    file.write('position=120,80\n')
                calls.clear()
                self.assertTrue(placement.ensure_window_rule(rules, run, desktop='KDE'))
                self.assertEqual(calls, [])
                self.assertIn('position=120,80', rules.read_text())
            with patch('pc_gui.placement.shutil.which', return_value=None):
                self.assertFalse(placement.ensure_window_rule(rules, run, desktop='KDE'))

    def test_window_geometry_is_saved_and_restored(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / 'gui.json'
            path.write_text(json.dumps({'window_geometry': 'AdnQywADAAA='}))
            self.assertEqual(read_settings(path)['window_geometry'], 'AdnQywADAAA=')
            path.write_text(json.dumps({'window_geometry': 5}))
            self.assertEqual(read_settings(path)['window_geometry'], '')
        saved = []
        fake = SimpleNamespace(window_geometry='', _save_settings=lambda: saved.append(fake.window_geometry),
                               saveGeometry=lambda: __import__('PySide6.QtCore', fromlist=['QByteArray']).QByteArray(b'geo'))
        Window._remember_geometry(fake)
        Window._remember_geometry(fake)
        self.assertEqual(saved, ['Z2Vv'], 'saved once, only when it changed')

    def test_four_battery_sections_keep_exact_fraction(self):
        self.assertEqual(battery_fill_levels(None), (0, 0, 0, 0))
        self.assertEqual(battery_fill_levels(13), (0.52, 0, 0, 0))
        self.assertEqual(battery_fill_levels(25), (1, 0, 0, 0))
        self.assertEqual(battery_fill_levels(99), (1, 1, 1, 0.96))

    def test_live_frame_status_validates_battery_and_theme(self):
        value = {'config': {'modules': {'customization': {'theme': 'hev', 'profiles': []}}},
                 'battery': {'percent': 86, 'state': 'On battery', 'charging': False, 'plugged': False}}
        config, name, colors, battery, version = parse_frame_status({'ok': True, 'value': value})
        self.assertEqual((name, battery['percent'], config['modules']['customization']['theme']), ('HEV', 86, 'hev'))
        self.assertIsNone(version)
        value['version'] = '1.0.13'
        self.assertEqual(parse_frame_status({'ok': True, 'value': value})[4], '1.0.13')
        self.assertEqual(colors['accent'], '#ffb454')
        for invalid in (-1, 101, '86', True):
            value['battery']['percent'] = invalid
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                parse_frame_status({'ok': True, 'value': value})
        value['battery']['percent'] = None
        self.assertIsNone(parse_frame_status({'ok': True, 'value': value})[3]['percent'])
        with self.assertRaises(ValueError):
            parse_frame_status({'ok': False, 'error': 'Frame unavailable'})

    def test_state_serial_from_desktop_status(self):
        self.assertEqual(frame_state_serial({"ok": True, "value": {"state_serial": 7}}), 7)
        for raw in ({"ok": True, "value": {}}, {"ok": True, "value": {"state_serial": True}}, None, {"value": 7},
                    {"ok": True, "value": {"state_serial": "7"}}):
            with self.subTest(raw=raw):
                self.assertIsNone(frame_state_serial(raw))

    def test_builtin_and_custom_frame_palettes(self):
        config = {'modules': {'customization': {'theme': 'hev', 'profiles': []}}}
        name, colors = parse_frame_theme(json.dumps(config).encode())
        self.assertEqual(name, 'HEV')
        self.assertEqual(colors['accent'], '#ffb454')
        config['modules']['customization'] = {'theme': 'user_123', 'profiles': [
            {'id': 'user_123', 'name': 'My palette', 'colors': {'accent': '#112233'}}]}
        name, colors = parse_frame_theme(json.dumps(config).encode())
        self.assertEqual(name, 'My palette')
        self.assertEqual(colors['accent'], '#112233')
        self.assertEqual(colors['text'], '#f4f8ff')

    def test_invalid_colors_and_hosts_are_rejected(self):
        config = {'modules': {'customization': {'theme': 'user_123', 'profiles': [
            {'id': 'user_123', 'name': 'Bad', 'colors': {'accent': 'red; background: white'}}]}}}
        with self.assertRaises(ValueError):
            parse_frame_theme(json.dumps(config).encode())
        self.assertIsNone(HOST.fullmatch('steamos@frame;reboot'))
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / 'gui.json'
            self.assertEqual(read_settings(path)['pc_folder'], str(Path.home() / 'Documents/FrameWork/Transfer'))
            self.assertEqual(read_settings(path)['pc_content_folders']['logs'],
                             str(Path.home() / 'Documents/FrameWork/Logs'))
            self.assertEqual(read_settings(path)['frame_content_root'], '~/Documents/FrameWork')
            path.write_text(json.dumps({'frame_host': 'steamos@frame;reboot'}))
            self.assertEqual(read_settings(path)['frame_host'], 'steamos@frame')
            path.write_text(json.dumps({'pc_folder': '/tmp/my-existing-transfer',
                                        'frame_content_root': '~/Videos/Boot_Videos'}))
            self.assertEqual(read_settings(path)['pc_folder'], str(Path.home() / 'Documents/FrameWork/Transfer'))
            self.assertEqual(read_settings(path)['frame_content_root'], '~/Videos/Boot_Videos')
            path.write_text(json.dumps({'dashboard_widgets': ['cooling', 'cooling', 'invalid'],
                                        'pc_content_folders': {'logs': '/tmp/my-logs'},
                                        'frame_content_folders': {'boot_videos': '~/Videos/Custom'}}))
            # Before layout version 2, Connections and Desktop Capture were fixed cards: they join the list.
            self.assertEqual(read_settings(path)['dashboard_widgets'], ['connections', 'desktop_capture', 'cooling'])
            path.write_text(json.dumps({'dashboard_widgets': ['cooling'], 'dashboard_version': 2}))
            self.assertEqual(read_settings(path)['dashboard_widgets'], ['cooling'], 'removed defaults stay removed')
            self.assertTrue(read_settings(path)['close_to_tray'], 'closing keeps the tray by default')
            self.assertTrue(read_settings(path)['start_minimized'], 'existing installs start in the tray')
            self.assertEqual(read_settings(path)['update_channel'], 'stable', 'stable releases unless chosen')
            path.write_text(json.dumps({'close_to_tray': False, 'start_minimized': False, 'update_channel': 'beta'}))
            self.assertFalse(read_settings(path)['close_to_tray'])
            self.assertFalse(read_settings(path)['start_minimized'])
            self.assertEqual(read_settings(path)['update_channel'], 'beta')
            path.write_text(json.dumps({'update_channel': 'test'}))
            self.assertEqual(read_settings(path)['update_channel'], 'beta', 'the first name of the Beta channel')
            path.write_text(json.dumps({'update_channel': 'nightly'}))
            self.assertEqual(read_settings(path)['update_channel'], 'stable')
            # Frame Connection and Tweaks were folded into Connections and Desktop Capture: a saved
            # Dashboard shows those in their place (and size), once each.
            path.write_text(json.dumps({'dashboard_version': 2, 'dashboard_widgets': ['frame_connection', 'cooling', 'tweaks'],
                                        'card_grid': {'overview': {'tweaks': [0, 4, 2, 3], 'cooling': [2, 0, 2, 3]}},
                                        'collapsed_cards': {'overview': {'frame_connection': True}}}))
            saved = read_settings(path)
            self.assertEqual(saved['dashboard_widgets'], ['connections', 'cooling', 'desktop_capture'])
            self.assertEqual(saved['card_grid']['overview'], {'desktop_capture': [0, 28, 2, 21], 'cooling': [2, 0, 2, 21]})
            self.assertEqual(saved['collapsed_cards']['overview'], {'connections': True})
            path.write_text(json.dumps({'card_grid_pitch': 8, 'card_grid': saved['card_grid']}))
            self.assertEqual(read_settings(path)['card_grid'], saved['card_grid'])
            path.write_text(json.dumps({'dashboard_version': 2, 'dashboard_widgets': ['connections', 'frame_connection',
                                                                                       'desktop_capture', 'tweaks']}))
            self.assertEqual(read_settings(path)['dashboard_widgets'], ['connections', 'desktop_capture'])
            path.write_text(json.dumps({'dashboard_widgets': ['cooling', 'cooling', 'invalid'],
                                        'pc_content_folders': {'logs': '/tmp/my-logs'},
                                        'frame_content_folders': {'boot_videos': '~/Videos/Custom'}}))
            self.assertEqual(read_settings(path)['pc_content_folders']['logs'], str(Path.home() / 'Documents/FrameWork/Logs'))
            self.assertEqual(read_settings(path)['frame_content_folders']['boot_videos'], '~/Documents/FrameWork/Boot_Videos')
            path.write_text(json.dumps({'dismissed_update': 'v1.0.14'}))
            self.assertEqual(read_settings(path)['dismissed_update'], {'frame': 'v1.0.14', 'pc': 'v1.0.14'})

    def test_unchanged_theme_is_not_restyled(self):
        # Every Frame state reply re-applies the theme; restyling then repolished the whole window
        # (up to 16% of a core while idle on the Bracer view).
        from types import SimpleNamespace
        from unittest.mock import Mock
        colors = {'accent': '#ff9f43', 'text': '#ffffff'}
        fake = SimpleNamespace(_applied_theme=('Classic', tuple(sorted(colors.items()))), setStyleSheet=Mock(),
                               _save_theme=Mock(), message=Mock())
        for _ in range(2):
            Window.apply_theme(fake, 'Classic', dict(colors), save=True)
        fake.setStyleSheet.assert_not_called()
        fake._save_theme.assert_called_once_with('Classic', colors)  # the first reply only

    def test_theme_replaces_the_desktop_accent(self):
        # Breeze drew keyboard focus under a tab's name in the desktop's accent colour (purple here).
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        from PySide6.QtGui import QColor, QPalette
        from PySide6.QtWidgets import QApplication
        from pc_gui.theme import theme_palette
        QApplication.instance() or QApplication([])
        desktop = QPalette()
        desktop.setColor(QPalette.ColorRole.Highlight, QColor('#6c53a6'))
        for accent, text in (('#ff9f43', '#000000'), ('#3c00ff', '#ffffff')):
            palette = theme_palette({'accent': accent}, desktop)
            for group in (QPalette.ColorGroup.Active, QPalette.ColorGroup.Inactive):
                for role in (QPalette.ColorRole.Highlight, QPalette.ColorRole.Link, QPalette.ColorRole.Accent):
                    self.assertEqual(palette.color(group, role).name(), accent)
                self.assertEqual(palette.color(group, QPalette.ColorRole.HighlightedText).name(), text)
        self.assertEqual(desktop.color(QPalette.ColorRole.Highlight).name(), '#6c53a6', 'a copy')

    def test_label_colour_is_set_only_when_it_changes(self):
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        from PySide6.QtWidgets import QApplication, QLabel
        from unittest.mock import patch
        QApplication.instance() or QApplication([])
        label = QLabel('97%')
        with patch.object(label, 'setStyleSheet', wraps=label.setStyleSheet) as restyle:
            for color in ('#ff9f43', '#ff9f43', '#30b9ff', '#30b9ff'):
                set_color(label, color)
        self.assertEqual([c.args[0] for c in restyle.call_args_list], ['color: #ff9f43;', 'color: #30b9ff;'])

    def test_icon_uses_active_frame_palette(self):
        template = ICON_TEMPLATE.read_text('utf-8')
        name, colors = parse_frame_theme(json.dumps({'modules': {'customization': {
            'theme': 'hev', 'profiles': []}}}).encode())
        self.assertEqual(name, 'HEV')
        svg = themed_svg(template, colors)
        self.assertIn('stop-color="#ff8c32"', svg)
        self.assertIn('stop-color="#ffb454"', svg)
        self.assertIn('fill="#252321"', svg)
        self.assertNotIn('#30b9ff', svg)
        with self.assertRaises(ValueError):
            themed_svg(template, {**colors, 'blue': 'red'})
        # An icon using only some role colours (any case) takes those.
        partial = themed_svg('<svg><path fill="#30B9FF" stroke="#123456"/></svg>', colors)
        self.assertIn('fill="#ff8c32"', partial.lower())
        self.assertIn('#123456', partial)

    def test_pages_get_the_icon_from_this_pc(self):
        from unittest.mock import Mock
        import app_icon
        delivered = []
        window = SimpleNamespace(message=Mock())
        bridge = SimpleNamespace(window=window, _deliver=lambda ident, reply: delivered.append((ident, reply)),
                                 _run=Mock(side_effect=AssertionError('not sent to the Frame')))
        FrameBridge.request(bridge, json.dumps({'id': 4, 'action': 'framework_icon', 'arg': {}}))
        self.assertEqual(delivered, [(4, {'ok': True, 'value': app_icon.load(ICON_TEMPLATE)})])


class SystemsLayoutTests(unittest.TestCase):
    def test_setup_guide_saves_progress_and_applies_zolis_dashboard(self):
        import subprocess
        root = Path(__file__).resolve().parents[1]
        code = r'''
import os, sys
from pathlib import Path
from unittest.mock import Mock, patch
sys.path.insert(0, sys.argv[1])
from PySide6.QtWidgets import QApplication
from framework_gui import Window
from pc_gui.common import SETUP_STEPS, TAB_DASHBOARD, TAB_FRAME, read_backup, read_settings
from pc_gui.setup_guide import ZOLI_DASHBOARD

app = QApplication([])
assert read_settings()['setup_step'] == 'welcome'
with patch.object(Window, 'open_window', Mock()), patch.object(Window, 'refresh_theme', Mock()), \
        patch.object(Window, '_create_frame_view', lambda win: setattr(win, 'frame_view', Mock())), \
        patch.object(Window, '_create_preview_view', Mock()):
    win = Window(start_polling=False)
    win.resize(1300, 860)
    win.show()
    guide = win.setup_guide
    guide.resume()
    assert guide.isVisible()
    for step in SETUP_STEPS:
        guide.forward.click()
        assert read_settings()['setup_step'] == win._frame_view_name() == step
        assert win._current_tab() == TAB_FRAME
    assert guide.forward.text() == 'Finish'
    guide.back.click()
    assert read_settings()['setup_step'] == 'visor'
    guide.skip.click()
    assert read_settings()['setup_step'] is None and guide.isHidden()
    assert win._current_tab() == TAB_DASHBOARD

    win.add_dashboard_widget('capture')
    before = read_settings()
    win.refresh_frame = Mock()
    win._frame_rpc = Mock(side_effect=lambda action, arg, done, failed: done({}))
    win.companion = Mock(side_effect=lambda method, path, data, done: done({}, None))
    guide.open()
    guide.defaults.click()
    assert win._frame_rpc.call_args.args[:2] == ('setup_preset', {'preset': 'zoli'})
    assert [call.args[:2] for call in win.companion.call_args_list] == [('POST', '/screens/control'), ('POST', '/screens/service')]
    assert win.setup_step == 'panel'
    saved = read_settings()
    assert saved['dashboard_widgets'] == [name for name, _, _ in ZOLI_DASHBOARD]
    assert saved['card_grid'].get('utilities') == before['card_grid'].get('utilities')
    for name, rect, collapsed in ZOLI_DASHBOARD:
        card = win.dashboard_widget_cards[name]
        assert saved['card_grid']['overview'][card.card_id] == list(rect)
        assert saved['collapsed_cards']['overview'][card.card_id] == card.collapsed == collapsed
    assert 'capture' not in win.dashboard_widget_cards
    _, pc_backup = read_backup(next((Path(win.pc_content_root) / 'Backups').glob('*.zip')))
    assert pc_backup['gui.json']['dashboard_widgets'] == before['dashboard_widgets']
    guide.finish()
    assert win.dashboard_widget_cards['files'].files_slot.indexOf(win.files_panel) >= 0
os._exit(0)
'''
        with tempfile.TemporaryDirectory() as base:
            env = {**os.environ, 'HOME': base, 'XDG_CONFIG_HOME': str(Path(base) / 'config'),
                   'XDG_DATA_HOME': str(Path(base) / 'data'), 'QT_QPA_PLATFORM': 'offscreen'}
            done = subprocess.run([sys.executable, '-c', code, str(root / 'pc')], env=env, cwd=base,
                                  text=True, capture_output=True, timeout=30)
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_a_window_started_minimized_runs_its_startup_checks_when_first_restored(self):
        """Without a tray the window starts minimized: the Setup Guide, install check and update check
        wait until it is restored, then run once (later state changes leave them alone)."""
        import subprocess
        root = Path(__file__).resolve().parents[1]
        code = r'''
import os, sys
from unittest.mock import Mock, patch
sys.path.insert(0, sys.argv[1])
from PySide6.QtWidgets import QApplication
from framework_gui import Window

app = QApplication([])
with patch.object(Window, 'open_window', Mock()), patch.object(Window, 'refresh_theme', Mock()), \
        patch.object(Window, '_create_frame_view', lambda win: setattr(win, 'frame_view', Mock())), \
        patch.object(Window, '_create_preview_view', Mock()):
    win = Window(start_polling=False)
    assert win.update_timer.isActive() and win.update_timer.interval() == 6 * 60 * 60 * 1000
    win.check_for_updates = Mock()
    win._check_frame_installation = Mock()
    win.check_conflicts = Mock()
    win.setup_guide.resume = Mock()
    win._start_minimized = True
    win.showMinimized()
    app.processEvents()
    assert win.setup_guide.resume.call_count == 0, 'nothing runs while the window stays minimized'
    win.showNormal()
    win.activateWindow()
    app.processEvents()
    assert win.setup_guide.resume.call_count == 1 and not win._start_minimized
    win.showMinimized()
    app.processEvents()
    win.showNormal()
    app.processEvents()
    assert win.setup_guide.resume.call_count == 1
    deadline = __import__('time').monotonic() + 5
    while not win.check_for_updates.called and __import__('time').monotonic() < deadline:
        app.processEvents()
    assert win.check_for_updates.call_count == 1 and win._check_frame_installation.call_count == 1
    win.update_timer.timeout.emit()
    assert win.check_for_updates.call_args.kwargs == {'background': True}
os._exit(0)
'''
        with tempfile.TemporaryDirectory() as base:
            env = {**os.environ, 'HOME': base, 'XDG_CONFIG_HOME': str(Path(base) / 'config'),
                   'XDG_DATA_HOME': str(Path(base) / 'data'), 'QT_QPA_PLATFORM': 'offscreen'}
            done = subprocess.run([sys.executable, '-c', code, str(root / 'pc')], env=env, cwd=base,
                                  text=True, capture_output=True, timeout=30)
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_preview_folds_away_and_back_and_tabs_are_outlined_and_centred(self):
        """Systems' VR Preview: < folds it into the settings pane, > brings it back, and the choice is
        kept in gui.json; the tab bars draw no base line and centre their tabs."""
        import subprocess
        root = Path(__file__).resolve().parents[1]
        code = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
from PySide6.QtCore import QCoreApplication, QElapsedTimer, Qt
from PySide6.QtWidgets import QApplication
from unittest.mock import Mock, patch
import framework_gui
from pc_gui.common import GUI_FILE, TAB_FRAME, read_settings
from pc_gui.widgets import SeparatedTabBar
app = QApplication([])
def frame_view(win):
    win.frame_view = Mock()
def wait(win):
    clock = QElapsedTimer(); clock.start()
    while win._preview_slide is not None and clock.elapsed() < 5000:
        QCoreApplication.processEvents()
with patch.object(framework_gui.Window, 'refresh_theme', Mock()), patch.object(framework_gui.Window, 'open_window', Mock()), \
        patch.object(framework_gui.Window, '_create_frame_view', frame_view), \
        patch.object(framework_gui.Window, '_create_preview_view', Mock()):
    win = framework_gui.Window(start_polling=False)
    for timer in (win.status_timer, win.dashboard_timer, win.theme_timer):
        timer.stop()
    win.resize(1300, 860); win.show(); win.PREVIEW_SLIDE_MS = 30
    win._select_tab(TAB_FRAME); QCoreApplication.processEvents()
    from PySide6.QtCore import QPoint
    handle = win.preview_handle
    def spot():
        QCoreApplication.processEvents()
        at = handle.mapTo(win, QPoint())
        return at.x() + handle.width() // 2, at.y() + handle.height() // 2
    split = win.workspace_splitter
    middle = split.mapTo(win, QPoint()).y() + split.height() // 2
    open_x, open_y = spot()
    out = [win.preview_area.isVisible(), handle.isVisible() and handle.accessibleName() == 'Hide the VR Preview'
           and abs(open_y - middle) <= 1 and abs(open_x - win.preview_area.mapTo(win, QPoint()).x()) <= 12]
    handle.click(); wait(win)
    shut_x, shut_y = spot()
    out += [win.preview_area.isVisible(), handle.isVisible() and handle.accessibleName() == 'Show the VR Preview'
            and shut_y == open_y and win.centralWidget().width() - shut_x <= 26 + handle.width(),
            json.loads(GUI_FILE.read_text())['preview_collapsed'], read_settings()['preview_collapsed']]
    win._select_tab(framework_gui.TAB_DASHBOARD); QCoreApplication.processEvents()
    gone = not handle.isVisible()
    win._select_tab(TAB_FRAME)
    out.append(win.preview_area.isVisible() or not gone)   # stays folded on coming back; the handle is Systems' only
    handle.click(); wait(win)
    out += [win.preview_area.isVisible(), win.preview_area.width() > 300, json.loads(GUI_FILE.read_text())['preview_collapsed']]
    bars = [win.tabs.tabBar(), win.settings_tabs.tabBar(), win.frame_switch]
    out += [all(isinstance(b, SeparatedTabBar) and not b.drawBase() for b in bars), 'alignment: center' in win.styleSheet()]
    print(json.dumps(out), flush=True)
import os
os._exit(0)
'''
        with tempfile.TemporaryDirectory() as base:
            state = Path(base) / 'config/framework-pc'
            state.mkdir(parents=True)
            (state / 'gui.json').write_text(json.dumps({'frame_host': 'steamos@frame.invalid'}))
            env = {**os.environ, 'HOME': base, 'XDG_CONFIG_HOME': str(Path(base) / 'config'),
                   'XDG_DATA_HOME': str(Path(base) / 'data'), 'QT_QPA_PLATFORM': 'offscreen'}
            done = subprocess.run([sys.executable, '-c', code, str(root / 'pc')], env=env, cwd=base,
                                  text=True, capture_output=True, timeout=90)
        self.assertEqual(json.loads((done.stdout.strip().splitlines() or ['null'])[-1]),
                         [True, True, False, True, True, True, False, True, True, False, True, True], done.stderr[-2000:])

    def test_licence_windows_close_with_the_octagon_button_and_read_as_paragraphs(self):
        """License, Third-Party Notices and What's New: the octagon close button at the top right (no
        Close button box), and the licence's hard-wrapped lines joined into paragraphs."""
        import subprocess
        root = Path(__file__).resolve().parents[1]
        code = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
from PySide6.QtCore import QCoreApplication
from PySide6.QtWidgets import QApplication, QDialogButtonBox, QTextBrowser
from unittest.mock import Mock, patch
import framework_gui
from pc_gui.widgets import OctagonButton
app = QApplication([])
def frame_view(win):
    win.frame_view = Mock()
with patch.object(framework_gui.Window, 'refresh_theme', Mock()), patch.object(framework_gui.Window, 'open_window', Mock()), \
        patch.object(framework_gui.Window, '_create_frame_view', frame_view), \
        patch.object(framework_gui.Window, '_create_preview_view', Mock()):
    win = framework_gui.Window(start_polling=False)
    for timer in (win.status_timer, win.dashboard_timer, win.theme_timer):
        timer.stop()
    out = []
    for which, name in (('license', 'Close FrameWork License'), ('notices', 'Close Third-Party Notices')):
        win.show_legal(which); QCoreApplication.processEvents()
        dialog = win.legal_dialog
        close = [b for b in dialog.findChildren(OctagonButton) if b.accessibleName() == name]
        text = dialog.findChild(QTextBrowser).toPlainText()
        out.append([len(close), not dialog.findChildren(QDialogButtonBox), close[0].kind if close else None])
        if which == 'license':
            out.append(text.splitlines()[0])
        close[0].click()
        for _ in range(5):
            QCoreApplication.sendPostedEvents(None, 0); QCoreApplication.processEvents()
        out.append(win.legal_dialog is None)
    print(json.dumps(out), flush=True)
import os
os._exit(0)
'''
        with tempfile.TemporaryDirectory() as base:
            state = Path(base) / 'config/framework-pc'
            state.mkdir(parents=True)
            (state / 'gui.json').write_text(json.dumps({'frame_host': 'steamos@frame.invalid'}))
            env = {**os.environ, 'HOME': base, 'XDG_CONFIG_HOME': str(Path(base) / 'config'),
                   'XDG_DATA_HOME': str(Path(base) / 'data'), 'QT_QPA_PLATFORM': 'offscreen'}
            done = subprocess.run([sys.executable, '-c', code, str(root / 'pc')], env=env, cwd=base,
                                  text=True, capture_output=True, timeout=90)
        self.assertEqual(json.loads((done.stdout.strip().splitlines() or ['null'])[-1]),
                         [[1, True, 'close'], 'GNU GENERAL PUBLIC LICENSE Version 3, 29 June 2007', True,
                          [1, True, 'close'], True], done.stderr[-2000:])

    def test_tabs_keep_their_place_on_the_rail_and_move_only_unlocked(self):
        """The tabs sit on their own rail across the window: the same place and size whichever tab is
        open, the VR Preview shown or not. They are rearranged only with the rail's lock open."""
        import subprocess
        root = Path(__file__).resolve().parents[1]
        code = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
from PySide6.QtCore import QCoreApplication, QPoint
from PySide6.QtWidgets import QApplication
from unittest.mock import Mock, patch
import framework_gui
from pc_gui.common import TAB_DASHBOARD, TAB_FRAME, TAB_SETTINGS, TAB_MODULES
app = QApplication([])
def frame_view(win):
    win.frame_view = Mock()
with patch.object(framework_gui.Window, 'refresh_theme', Mock()), patch.object(framework_gui.Window, 'open_window', Mock()), \
        patch.object(framework_gui.Window, '_create_frame_view', frame_view), \
        patch.object(framework_gui.Window, '_create_preview_view', Mock()):
    win = framework_gui.Window(start_polling=False)
    for timer in (win.status_timer, win.dashboard_timer, win.theme_timer):
        timer.stop()
    win.resize(1300, 860); win.show()
    bar = win.tabs.tabBar()
    places = set()
    for key in list(win.tab_pages):
        win._select_tab(key)
        for _ in range(3): QCoreApplication.processEvents()
        places.add((bar.mapTo(win, QPoint()).x(), bar.mapTo(win, QPoint()).y(), bar.width(),
                    win.tabs.mapTo(win, QPoint()).y(), win.subtabs.mapTo(win, QPoint()).y()))
    win._select_tab(TAB_FRAME); QCoreApplication.processEvents()
    systems = [win.subtabs.currentWidget().isAncestorOf(win.frame_switch), win.frame_refresh_button.isVisible()]
    win._select_tab(TAB_SETTINGS); QCoreApplication.processEvents()
    settings = win.subtabs.currentWidget().isAncestorOf(win.settings_tabs.tabBar())
    win._select_tab(TAB_DASHBOARD); QCoreApplication.processEvents()
    dashboard = [win.add_widget_button.isVisible(), win.frame_refresh_button.isVisible()]
    lock_at_end = win.tabs_lock.mapTo(win, QPoint()).x() > win.add_widget_button.mapTo(win, QPoint()).x() and \
        abs(win.tabs_lock.mapTo(win, QPoint()).x() + win.tabs_lock.width() - (win.navigation_rail.mapTo(win, QPoint()).x() + win.navigation_rail.width())) <= 12
    menu = [action.text() for action in win._tabs_menu().actions()]
    centred = abs((bar.mapTo(win, QPoint()).x() + bar.width() / 2) - (win.navigation_rail.mapTo(win, QPoint()).x() + win.navigation_rail.width() / 2)) <= 2
    locked = bar.isMovable()
    win._toggle_tabs_lock()
    unlocked = [bar.isMovable(), win.tabs_lock.accessibleName()]
    # A dragged tab takes its page with it; the page shown stays the one shown.
    page = win.tabs.currentWidget()
    bar.moveTab(0, 2)
    moved = [win.tabs.widget(2) is win.tab_pages[TAB_DASHBOARD], win.tabs.currentWidget() is page,
             win.tab_order.index(TAB_DASHBOARD) == 2]
    win._toggle_tabs_lock()
    print(json.dumps([len(places), systems, settings, dashboard, centred, locked, unlocked, bar.isMovable(), moved, lock_at_end, menu]), flush=True)
import os
os._exit(0)
'''
        with tempfile.TemporaryDirectory() as base:
            state = Path(base) / 'config/framework-pc'
            state.mkdir(parents=True)
            (state / 'gui.json').write_text(json.dumps({'frame_host': 'steamos@frame.invalid'}))
            env = {**os.environ, 'HOME': base, 'XDG_CONFIG_HOME': str(Path(base) / 'config'),
                   'XDG_DATA_HOME': str(Path(base) / 'data'), 'QT_QPA_PLATFORM': 'offscreen'}
            done = subprocess.run([sys.executable, '-c', code, str(root / 'pc')], env=env, cwd=base,
                                  text=True, capture_output=True, timeout=90)
        self.assertEqual(json.loads((done.stdout.strip().splitlines() or ['null'])[-1]),
                         [1, [True, True], True, [True, False], True, False,
                          [True, 'Lock the tabs in place'], False, [True, True, True], True, ['Unlock Tabs to Rearrange']], done.stderr[-2000:])


class OctagonButtonTests(unittest.TestCase):
    def test_octagon_buttons_draw_the_shared_ui_glyph(self):
        """The Dashboard's octagon buttons are the shared UI's (ui/03-widgets.js glyph): its octagon,
        stroke widths and shade, filled by state, at the .fw-symbol-button size."""
        from pc_gui.widgets import OCTAGON_BUTTON_SIZE, OCTAGON_ART_SIZE, octagon_svg
        colors = {'blue': '#30b9ff', 'accent': '#a675ff'}
        svg = octagon_svg('terminal', colors, '#111e2c')
        self.assertIn('d="M20 3H44L61 20V44L44 61H20L3 44V20Z" fill="#111e2c" stroke="url(#shade)" stroke-width="3"', svg)
        self.assertIn('stroke-width="4"', svg)
        self.assertEqual((OCTAGON_BUTTON_SIZE, OCTAGON_ART_SIZE), (44, 39))
        widgets = (Path(__file__).resolve().parents[1] / 'modules/dock_folders/ui/03-widgets.js').read_text()
        self.assertIn("{d:'M20 3H44L61 20V44L44 61H20L3 44V20Z'", widgets)
        for bad in (('nope', colors, '#000000'), ('close', {**colors, 'accent': 'red;'}, '#000000'),
                    ('close', colors, '#000000"/><x')):
            with self.assertRaises(ValueError):
                octagon_svg(*bad)


class BackupRestoreTests(unittest.TestCase):
    """Restoring a backup saves both devices' current settings first, restores the Frame, then the PC."""

    def _window(self, root, frame_now, frame_restore_fails=False, answers=(True,)):
        from framework_gui import Window as W
        rpc = []
        answers = list(answers)

        def frame_rpc(action, arg, callback=None, on_error=None):
            rpc.append((action, arg))
            if action == 'backup_export':
                callback(frame_now) if frame_now is not None else on_error(RuntimeError('unreachable'))
            elif action == 'backup_restore':
                if frame_restore_fails and arg['bundle'] != frame_now:
                    on_error(RuntimeError('rejected'))
                else:
                    callback({'config': arg['bundle']['layout']})
        message = SimpleNamespace(text='')
        message.setText = lambda text: setattr(message, 'text', text)
        fake = SimpleNamespace(pc_content_root=root, message=message, _frame_rpc=frame_rpc,
                               _save_settings=lambda: None, _theme_from_state=lambda value: None,
                               _ask=lambda title, text: answers.pop(0), frame_config=None)
        fake._restore_from = lambda chosen: W._restore_from(fake, chosen)
        return fake, rpc

    def _backup(self, root, state, frame, pc):
        from pc_gui.common import write_backup
        for name, value in pc.items():
            (state / name).write_text(json.dumps(value))
        path = write_backup(Path(root) / 'Backups', frame)
        for name in pc:
            (state / name).unlink()
        return path

    def test_restore_saves_current_settings_first_then_restores_both(self):
        with tempfile.TemporaryDirectory() as root:
            state = Path(root) / 'state'
            state.mkdir()
            with patch('pc_gui.common.STATE_DIR', state):
                chosen = self._backup(root, state, {'layout': {'old': 1}}, {'gui.json': {'theme': 'old'}})
                (state / 'gui.json').write_text(json.dumps({'theme': 'current'}))
                fake, rpc = self._window(root, {'layout': {'current': 1}})
                fake._restore_from(chosen)
                self.assertEqual([a for a, _ in rpc], ['backup_export', 'backup_restore'])
                self.assertEqual(json.loads((state / 'gui.json').read_text()), {'theme': 'old'})
                self.assertEqual(fake.frame_config, {'old': 1})
                before = [p for p in (Path(root) / 'Backups').iterdir() if 'before-restore' in p.name]
                self.assertEqual(len(before), 1)
                from pc_gui.common import read_backup
                frame, pc = read_backup(before[0])
                self.assertEqual(frame, {'layout': {'current': 1}})
                self.assertEqual(pc, {'gui.json': {'theme': 'current'}})
                self.assertIn('Frame settings restored', fake.message.text)

    def test_pc_write_failure_puts_the_frame_back(self):
        with tempfile.TemporaryDirectory() as root:
            state = Path(root) / 'state'
            state.mkdir()
            with patch('pc_gui.common.STATE_DIR', state):
                chosen = self._backup(root, state, {'layout': {'old': 1}}, {'gui.json': {'theme': 'old'}})
                (state / 'gui.json').write_text(json.dumps({'theme': 'current'}))
                fake, rpc = self._window(root, {'layout': {'current': 1}})
                with patch('pc_gui.common.replace_pc_files', side_effect=OSError('disk full')):
                    fake._restore_from(chosen)
                self.assertEqual([a for a, _ in rpc], ['backup_export', 'backup_restore', 'backup_restore'])
                self.assertEqual(rpc[2][1]['bundle'], {'layout': {'current': 1}})
                self.assertEqual(fake.frame_config, {'current': 1})
                self.assertIn('put back', fake.message.text)
                self.assertEqual(json.loads((state / 'gui.json').read_text()), {'theme': 'current'})

    def test_rooms_ride_in_the_zip_and_go_last_only_after_the_settings(self):
        from pc_gui.common import read_backup, write_backup
        from pc_gui.common import backup_has_rooms, backup_rooms
        with tempfile.TemporaryDirectory() as root:
            state = Path(root) / 'state'
            state.mkdir()
            with patch('pc_gui.common.STATE_DIR', state):
                tar = Path(root) / 'rooms.tar'
                tar.write_bytes(os.urandom(9 * 1024 * 1024))  # larger than the settings limit
                chosen = write_backup(Path(root) / 'Backups', {'layout': {'old': 1}}, rooms=tar)
                self.assertTrue(backup_has_rooms(chosen))
                self.assertEqual(read_backup(chosen)[0], {'layout': {'old': 1}})
                out = Path(root) / 'out.tar'
                self.assertTrue(backup_rooms(chosen, out))
                self.assertEqual(out.read_bytes(), tar.read_bytes())
                self.assertFalse(backup_has_rooms(self._backup(root, state, {'layout': {}}, {})))

                sent = []
                fake, rpc = self._window(root, {'layout': {'current': 1}})
                fake._restore_rooms = lambda path, done: (sent.append(path), done(' Rooms staged.'))
                fake._restore_from(chosen)
                self.assertEqual(sent, [chosen])
                self.assertTrue(fake.message.text.startswith('Frame settings restored.'))
                self.assertTrue(fake.message.text.endswith('Rooms staged.'))

                sent.clear()
                fake, _rpc = self._window(root, {'layout': {'current': 1}}, frame_restore_fails=True, answers=(True,))
                fake._restore_rooms = lambda path, done: sent.append(path)
                fake._restore_from(chosen)
                self.assertEqual(sent, [], 'no rooms when the settings were not restored')

    def test_frame_failure_leaves_pc_unchanged_unless_asked(self):
        with tempfile.TemporaryDirectory() as root:
            state = Path(root) / 'state'
            state.mkdir()
            with patch('pc_gui.common.STATE_DIR', state):
                chosen = self._backup(root, state, {'layout': {'old': 1}}, {'gui.json': {'theme': 'old'}})
                (state / 'gui.json').write_text(json.dumps({'theme': 'current'}))
                fake, _rpc = self._window(root, {'layout': {'current': 1}}, frame_restore_fails=True,
                                          answers=(True, False))
                fake._restore_from(chosen)
                self.assertIn('Nothing was restored', fake.message.text)
                self.assertEqual(json.loads((state / 'gui.json').read_text()), {'theme': 'current'})
                fake, _rpc = self._window(root, {'layout': {'current': 1}}, frame_restore_fails=True,
                                          answers=(True, True))
                fake._restore_from(chosen)
                self.assertIn('the Frame settings were not', fake.message.text)
                self.assertEqual(json.loads((state / 'gui.json').read_text()), {'theme': 'old'})

    def test_replace_pc_files_is_all_or_none(self):
        from pc_gui.common import replace_pc_files
        with tempfile.TemporaryDirectory() as root, patch('pc_gui.common.STATE_DIR', Path(root)):
            (Path(root) / 'gui.json').write_text('{"a": 1}')
            real = os.replace
            calls = []

            def failing(src, dst):
                calls.append(dst)
                if len(calls) == 2:
                    raise OSError('fail')
                real(src, dst)
            with patch('os.replace', side_effect=failing), self.assertRaises(OSError):
                replace_pc_files({'gui.json': {'a': 2}, 'steam_args.json': {'b': 1}})
            self.assertEqual(json.loads((Path(root) / 'gui.json').read_text()), {'a': 1})
            self.assertFalse((Path(root) / "steam_args.json").exists())
            self.assertEqual(sorted(p.name for p in Path(root).iterdir()), ["gui.json"])

    def test_read_backup_rejects_other_zips(self):
        import zipfile
        from pc_gui.common import read_backup
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / 'x.zip'
            with zipfile.ZipFile(path, 'w') as archive:
                archive.writestr('manifest.json', '{"kind": "other"}')
            with self.assertRaises(ValueError):
                read_backup(path)
            path.write_bytes(b'not a zip')
            with self.assertRaises(ValueError):
                read_backup(path)


class PairingRefreshTests(unittest.TestCase):
    def _run(self, local, remote):
        from framework_gui import Window as W
        calls = []
        message = SimpleNamespace(text='')
        message.setText = lambda text: setattr(message, 'text', text)
        fake = SimpleNamespace(frame_host='steamos@frame', message=message)
        fake._ssh = lambda command, callback, data=b'', on_error=None, **_: calls.append((command, data)) or \
            callback(json.dumps(remote).encode() if 'cat ~' in command else b'')
        with tempfile.TemporaryDirectory() as root, patch('pc_gui.common.PAIRING_FILE', Path(root) / 'pairing.json'):
            (Path(root) / 'pairing.json').write_text(json.dumps(local))
            W._refresh_pairing(fake)
        return calls, fake

    def test_old_pairing_with_this_token_gets_the_fingerprint(self):
        local = {'token': 't' * 30, 'port': 47621, 'fingerprint': 'a' * 64}
        calls, fake = self._run(local, {'token': 't' * 30, 'port': 47621, 'hosts': ['10.0.0.2']})
        self.assertEqual(len(calls), 2)
        written = json.loads(calls[1][1])
        self.assertEqual(written, {**local, 'hosts': ['10.0.0.2']})
        self.assertEqual(fake._pairing_checked, 'steamos@frame')
        self.assertIn('encrypted', fake.message.text)

    def test_other_pc_or_current_pairing_is_left_alone(self):
        local = {'token': 't' * 30, 'port': 47621, 'fingerprint': 'a' * 64}
        for remote in ({'token': 'x' * 30, 'port': 47621}, local, {}):
            with self.subTest(remote=remote):
                calls, _fake = self._run(local, remote)
                self.assertEqual(len(calls), 1)


class TransferTests(unittest.TestCase):
    def test_free_name_counts_up(self):
        from pc_gui.common import free_name
        self.assertEqual(free_name('a.png', set()), 'a.png')
        self.assertEqual(free_name('a.png', {'a.png'}), 'a (2).png')
        self.assertEqual(free_name('a.png', {'a.png', 'a (2).png'}), 'a (3).png')

    def test_streaming_is_seen_on_steam_ports(self):
        from pc_gui.common import streaming_from_this_pc
        with tempfile.TemporaryDirectory() as root:
            table = Path(root) / 'tcp'
            header = '  sl  local_address rem_address   st\n'
            table.write_text(header + '   0: 360AA8C0:699D 3B0AA8C0:C350 01 0\n')  # local port 27037
            self.assertTrue(streaming_from_this_pc((str(table),)))
            table.write_text(header + '   0: 360AA8C0:699D 3B0AA8C0:C350 0A 0\n')  # listening only
            self.assertFalse(streaming_from_this_pc((str(table),)))

    def test_collision_choices(self):
        from framework_gui import Window as W
        for choice, expected in (('keep', [('a.png', 'a (2).png'), ('b.png', 'b.png')]),
                                 ('replace', [('a.png', 'a.png'), ('b.png', 'b.png')]),
                                 ('skip', [('b.png', 'b.png')])):
            with self.subTest(choice=choice):
                asked = []
                fake = SimpleNamespace(_collision_choice=lambda names, device: asked.append(names) or choice)
                self.assertEqual(W._plan_transfers(fake, ['a.png', 'b.png'], {'a.png'}, 'the Frame'), expected)
                self.assertEqual(asked, [['a.png']])
        fake = SimpleNamespace(_collision_choice=lambda *_: self.fail('asked without a clash'))
        self.assertEqual(W._plan_transfers(fake, ['c.png'], {'a.png'}, 'the Frame'), [('c.png', 'c.png')])


class RenewPairingTests(unittest.TestCase):
    def _fake(self, reachable=True):
        from framework_gui import Window as W
        calls = []
        message = SimpleNamespace(text='')
        message.setText = lambda text: setattr(message, 'text', text)
        label = SimpleNamespace(text='')
        label.setText = lambda text: setattr(label, 'text', text)

        def ssh(command, callback, data=b'', on_error=None, **_):
            calls.append((command, data))
            if reachable:
                callback(b'')
            else:
                on_error(RuntimeError('timed out'))
        fake = SimpleNamespace(frame_host='steamos@frame', message=message, pairing_label=label, _ssh=ssh,
                               _ask=lambda *_: True)
        fake.send_pairing = W.send_pairing.__get__(fake)
        return W, fake, calls

    def test_new_token_and_certificate_reach_the_frame(self):
        W, fake, calls = self._fake()
        with tempfile.TemporaryDirectory() as root, patch('pc_gui.common.STATE_DIR', Path(root)), \
                patch('pc_gui.common.TOKEN_FILE', Path(root) / 'token'), \
                patch('pc_gui.common.PAIRING_FILE', Path(root) / 'pairing.json'):
            (Path(root) / 'token').write_text('old-token\n')
            (Path(root) / 'tls.crt').write_text('old')
            (Path(root) / 'tls.key').write_text('old')
            ran = []

            def run(args, **_):
                ran.append(args)
                if '--pairing' in args:
                    token = (Path(root) / 'token').read_text().strip()
                    (Path(root) / 'pairing.json').write_text(json.dumps({'token': token, 'port': 47621,
                                                                         'fingerprint': 'b' * 64}))
                return SimpleNamespace(returncode=0)
            with patch('subprocess.run', side_effect=run):
                W.renew_pairing(fake)
            token = (Path(root) / 'token').read_text().strip()
            self.assertNotEqual(token, 'old-token')
            self.assertFalse((Path(root) / 'tls.crt').exists())
            self.assertEqual(ran[1], ['systemctl', '--user', 'restart', 'framework-pc.service'])
            self.assertEqual(calls[0][0], 'true')
            self.assertEqual(json.loads(calls[1][1])['token'], token)
            self.assertIn('Paired again', fake.message.text)
            self.assertIn('Encrypted', fake.pairing_label.text)

    def test_unreachable_frame_changes_nothing(self):
        W, fake, calls = self._fake(reachable=False)
        with tempfile.TemporaryDirectory() as root, patch('pc_gui.common.STATE_DIR', Path(root)), \
                patch('pc_gui.common.TOKEN_FILE', Path(root) / 'token'), \
                patch('pc_gui.common.PAIRING_FILE', Path(root) / 'pairing.json'):
            (Path(root) / 'token').write_text('old-token\n')
            with patch('subprocess.run') as run:
                W.renew_pairing(fake)
            run.assert_not_called()
            self.assertEqual((Path(root) / 'token').read_text(), 'old-token\n')
            self.assertIn('Nothing changed', fake.message.text)
