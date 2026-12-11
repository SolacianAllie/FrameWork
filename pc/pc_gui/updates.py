"""The Updates tab (installing FrameWork on the Frame, update checks, the update channel), conflicts
and the Frame installation check."""
import json
import re
import sys
import time
from PySide6.QtCore import QProcess, Qt, QTimer
from PySide6.QtWidgets import QApplication, QComboBox, QDialog, QHBoxLayout, QLabel, QPushButton, QTextBrowser, QVBoxLayout
from frame_install import (CHANNELS, SOURCE_VERSION, available_updates, is_prerelease,
                           parse_release_manifest, release_notes, version_tuple)
import hostos
from release_files import REPO
from .offline import offline_frame
from .common import COPYRIGHT, HERE, LICENSE_SUMMARY, legal_text, reflow_legal
from .install_dialog import FrameInstallDialog, restart_framework_pc
from .widgets import SettingsGroup, setting_row

# While the window stays open it asks GitHub again this often, so a release is offered without a reopen.
UPDATE_RECHECK_MS = 6 * 60 * 60 * 1000


class UpdatesMixin:
    """Part of the PC app's Window (framework_gui.py)."""

    def _about_page(self):
        # The licence and where the source is (the versions are on the Updates tab, with what to do with them).
        page, layout = self._settings_column()
        group = SettingsGroup('FrameWork')
        repo = f'https://github.com/{REPO}'

        def link(label, url):
            widget = QLabel(f'<a href="{url}">{label}</a>')
            widget.setOpenExternalLinks(True)
            return widget
        # The copies shipped with the app: they show offline, and while the repository is private.
        license_button = QPushButton('View License')
        license_button.clicked.connect(lambda: self.show_legal('license'))
        notices_button = QPushButton('Third-Party Notices')
        notices_button.clicked.connect(lambda: self.show_legal('notices'))
        group.add(setting_row('License', f'{LICENSE_SUMMARY} {COPYRIGHT}.', license_button, notices_button))
        group.add(setting_row('GitHub', 'Source code and releases', link(REPO, repo)))
        layout.addWidget(group)
        return page

    def show_legal(self, which):
        """FrameWork's licence or the third-party notices, from the copies installed with the app."""
        text = legal_text(which)
        title = 'FrameWork License' if which == 'license' else 'Third-Party Notices'
        if not text:
            self.message.setText(f'The {title.lower()} file is missing from this install. Reinstall FrameWork PC to restore it.')
            return
        if getattr(self, 'legal_dialog', None) is not None:
            self.legal_dialog.close()
        dialog, layout = self._text_window(title, 720, 600)
        view = QTextBrowser()
        view.setOpenExternalLinks(True)
        if which == 'notices':
            view.setMarkdown(re.sub(r'^# ', '### ', text, flags=re.MULTILINE))
        else:
            view.setPlainText(reflow_legal(text))
        layout.addWidget(view, 1)
        dialog.destroyed.connect(lambda _object=None: setattr(self, 'legal_dialog', None)
                                 if getattr(self, 'legal_dialog', None) is dialog else None)
        dialog.show()
        self.legal_dialog = dialog

    def _text_window(self, title, width, height):
        """A window for reading (the licence, the notices, What's New): its name, and the octagon
        close button at the top right as the Dashboard's cards have it. Closed, it is deleted."""
        dialog = QDialog(self)
        dialog.setWindowTitle(title)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.resize(width, height)
        layout = QVBoxLayout(dialog)
        header = QHBoxLayout()
        heading = QLabel(title, objectName='dialogHeading')
        heading.setWordWrap(True)
        header.addWidget(heading, 1)
        header.addWidget(self._symbol_button('close', 'Close ' + title, dialog.close, octagon=True))
        layout.addLayout(header)
        return dialog, layout

    def _exit_on_frame(self):
        if self._ask('Exit on Frame', 'Close FrameWork on the Frame until the next login or manual start?'):
            self._frame_rpc('exit_framework', {})

    def _updates_page(self):
        page, layout = self._settings_column()
        group = SettingsGroup('Updates')
        check_updates = QPushButton('Check for Updates')
        check_updates.setObjectName('primary')
        check_updates.clicked.connect(lambda: self.check_for_updates(manual=True))
        self.frame_update_button = QPushButton('Update Frame')
        self.frame_update_button.clicked.connect(lambda: self.show_updates('frame'))
        self.frame_update_button.hide()
        self.pc_update_button = QPushButton('Update PC App')
        self.pc_update_button.clicked.connect(lambda: self.show_updates('pc'))
        self.pc_update_button.hide()
        self.both_update_button = QPushButton('Update Both')
        self.both_update_button.setToolTip('Update the Frame, then the PC app')
        self.both_update_button.clicked.connect(lambda: self.show_updates('both'))
        self.both_update_button.hide()
        self.notes_button = QPushButton("What's New")
        self.notes_button.clicked.connect(self.show_release_notes)
        self.notes_button.hide()
        self.update_status_label = QLabel('Not checked yet', objectName='rowHint')
        self.update_status_label.setWordWrap(True)
        group.add(setting_row('Status', self.update_status_label, check_updates, self.notes_button,
                              self.both_update_button, self.frame_update_button, self.pc_update_button))
        self.channel_picker = QComboBox()
        self.channel_picker.setAccessibleName('Update channel')
        self.channel_picker.addItem('Stable', 'stable')
        self.channel_picker.addItem('Beta', 'beta')
        self.channel_picker.setCurrentIndex(max(0, self.channel_picker.findData(self.update_channel)))
        self.channel_picker.currentIndexChanged.connect(
            lambda _index: self.set_update_channel(self.channel_picker.currentData()))
        group.add(setting_row('Update Channel', 'Stable gets finished releases. Beta also gets betas and release '
                              'candidates. Both the Frame and this PC follow it.', self.channel_picker))
        layout.addWidget(group)

        # The versions, under what updates them. The Frame's row installs FrameWork, or once it has
        # been on this Frame, reinstalls it (with a clean install to choose from).
        group = SettingsGroup('Versions')
        self.frame_version_label = QLabel('Checking…', objectName='rowHint')
        self.frame_version_label.setWordWrap(True)
        self.install_button = QPushButton('Install FrameWork')
        self.install_button.clicked.connect(lambda: self.show_installation())
        exit_button = QPushButton('Exit on Frame')
        exit_button.setToolTip('Close FrameWork on the Frame until the next login or manual start.')
        exit_button.clicked.connect(self._exit_on_frame)
        group.add(setting_row('On the Frame', self.frame_version_label, self.install_button, exit_button))
        self.pc_version_label = QLabel(SOURCE_VERSION, objectName='rowHint')
        self.pc_version_label.setWordWrap(True)
        # After a PC companion update: the new version runs once FrameWork PC restarts.
        self.restart_pc_button = QPushButton('Restart FrameWork')
        self.restart_pc_button.setObjectName('primary')
        self.restart_pc_button.clicked.connect(self.restart_after_update)
        self.restart_pc_button.hide()
        group.add(setting_row('This PC', self.pc_version_label, self.restart_pc_button))
        layout.addWidget(group)
        self._show_install_choice()

        return page

    def check_conflicts(self):
        if not self.isVisible():
            return
        self._last_conflict_check = time.monotonic()
        self._frame_rpc('conflicts_status', {}, self._show_conflicts,
                        on_error=lambda _exc: self.conflicts_label.setText('Conflicts: Frame unavailable'))

    def _show_conflicts(self, status):
        issues = status.get('issues', []) if isinstance(status, dict) else []
        if issues:
            lines = [f"• {item.get('name', 'Unknown')}: {item.get('detail', 'Review this conflict')}"
                     for item in issues if isinstance(item, dict)]
            self.conflicts_label.setText('Conflicts detected:\n' + '\n'.join(lines))
        else:
            self.conflicts_label.setText('No conflicts detected')
        self._update_dashboard_widgets()

    def _check_frame_installation(self):
        if not self.isVisible():
            return
        command = ('test -x /home/steamos/.local/share/framework/current/frameworkctl.py '
                   '&& systemctl --user is-active --quiet framework.service && echo installed')
        self._ssh(command, lambda _raw: None, timeout=12000,
                  on_error=self._no_frame_installation)

    def _no_frame_installation(self, _exc):
        self.message.setText('Frame unavailable or FrameWork is stopped. Connect the Frame and retry, or connect to '
                             'one in Settings → PC App.')

    def _frame_known(self):
        """FrameWork has been seen on this Frame (now, or on an earlier connection)."""
        return bool(self.frame_version or offline_frame(self).known_version(self.frame_host))

    def _show_install_choice(self):
        known = self._frame_known()
        self.install_button.setText('Reinstall' if known else 'Install FrameWork')
        self.install_button.setToolTip('Installs FrameWork on the Frame again, after checking what it has now; '
                                       'can be a clean install. Your settings are kept.' if known else
                                       'Installs FrameWork on the Frame over SSH.')

    def show_installation(self, reinstall=None):
        """Installs FrameWork on the Frame, or reinstalls it where it has been before."""
        if self.install_dialog and self.install_dialog.isVisible():
            self.install_dialog.raise_()
            self.install_dialog.activateWindow()
            return
        reinstall = self._frame_known() if reinstall is None else reinstall
        tag = self.latest_release if 'frame' in self.update_targets and not reinstall else None
        self.install_dialog = FrameInstallDialog(self, tag, {'frame'}, reinstall=reinstall)
        self.install_dialog.finished.connect(lambda _result: setattr(self, 'install_dialog', None))
        self.install_dialog.show()
        if tag:
            self.install_dialog.check()

    def show_updates(self, target):
        """Updates the Frame, the PC companion, or 'both' (the Frame first, the PC's restart last)."""
        targets = {'frame', 'pc'} if target == 'both' else {target}
        if target not in ('frame', 'pc', 'both') or not self.latest_release or not targets <= self.update_targets:
            return
        if self.install_dialog and self.install_dialog.isVisible():
            self.install_dialog.raise_()
            self.install_dialog.activateWindow()
            return
        self.install_dialog = FrameInstallDialog(self, self.latest_release, targets)
        self.install_dialog.finished.connect(lambda _result: setattr(self, 'install_dialog', None))
        self.install_dialog.show()
        # Choosing Update is the go-ahead: the update starts at once and shows each step.
        self.install_dialog.check()

    def check_for_updates(self, manual=False, background=False):
        """background: the periodic re-check while the window stays open. It keeps the offer already
        shown until GitHub answers (and when it cannot), and waits out a check or an install in progress."""
        running = self.update_process
        if background and (running is not None or (self.install_dialog and self.install_dialog.isVisible())):
            return
        if running is not None:
            if running.arguments()[-1] == self.update_channel:
                if manual:
                    self.message.setText('An update check is already running.')
                return
            self.update_process = None
            running.kill()
        if manual:
            self.message.setText('Checking Frame and PC App updates…')
            self.dismissed_update = {'frame': '', 'pc': ''}
            self._save_settings()
        if not background:
            self.latest_release = None
            self.latest_release_versions = None
            self._refresh_update_offer()
        host = self.frame_host
        self._frame_rpc('get_state', {}, lambda state: self._frame_version_checked(state, host, manual),
                        on_error=lambda _exc: self._frame_version_unavailable(host, manual))
        process = QProcess(self)
        self.update_process = process
        process.setProgram(sys.executable)
        process.setArguments([str(HERE / 'frame_install.py'), '--latest', self.update_channel])
        process.finished.connect(lambda code, _status: self._release_checked(process, code, manual, background))
        process.errorOccurred.connect(lambda _error: self._release_checked(process, -1, manual, background)
                                      if process.state() == QProcess.ProcessState.NotRunning else None)
        process.start()
        watchdog = QTimer(process)
        watchdog.setSingleShot(True)
        watchdog.timeout.connect(process.kill)
        watchdog.start(90000)

    def _frame_version_checked(self, state, host, manual):
        if host != self.frame_host:
            return
        version = state.get('version') if isinstance(state, dict) else None
        store = offline_frame(self)
        if version_tuple(version):
            if store.host != host or store.state is None:
                store.remember(host, state)
            store.remember_version(host, version)
        self.frame_version = store.known_version(host)
        self._refresh_update_offer(manual=manual and self.update_process is None)

    def _frame_version_unavailable(self, host, manual):
        if host != self.frame_host:
            return
        self.frame_version = offline_frame(self).known_version(host)
        self._refresh_update_offer(manual=manual and self.update_process is None)

    def _release_checked(self, process, code, manual, background=False):
        if process is not self.update_process:
            process.deleteLater()
            return
        self.update_process = None
        try:
            if code:
                raise ValueError(bytes(process.readAllStandardError()).decode('utf-8', 'replace').strip()[-180:] or
                                 'GitHub is unavailable')
            reply = json.loads(bytes(process.readAllStandardOutput()))
            if not isinstance(reply, dict):
                raise ValueError('Could not read release details')
            tag = reply.get('tag')
            if tag:
                self.latest_release_versions = parse_release_manifest(str(reply.get('manifest')).encode('utf-8'), tag)
                self.latest_release_notes = reply.get('notes') if isinstance(reply.get('notes'), str) else ''
            self.latest_release = tag
            self._refresh_update_offer(manual=manual)
        except (ValueError, OSError, TypeError) as exc:
            if background:
                return  # GitHub is unreachable for now: the offer already shown stays
            self.latest_release = None
            self.latest_release_versions = None
            self.latest_release_notes = ''
            self._refresh_update_offer()
            if manual:
                self.message.setText('Could not check for updates: ' + str(exc)[:150])
        finally:
            process.deleteLater()

    def _refresh_update_offer(self, manual=False):
        tag = self.latest_release
        online = getattr(self, '_frame_online', None)
        self.update_targets = (available_updates(tag, self.frame_version if online is not False else None, self.pc_version,
                                                 self.latest_release_versions)
                               if not tag or version_tuple(tag) < (1, 0, 19) or self.latest_release_versions
                               else frozenset())
        # A Windows copy run from source has no setup program to update it with.
        windows_pc_update = hostos.WINDOWS and hostos.windows_install() is None and 'pc' in self.update_targets
        if windows_pc_update:
            self.update_targets = self.update_targets - {'pc'}
        offered = self.update_targets - {name for name in self.update_targets
                                         if self.dismissed_update.get(name) == tag}
        self.offered_targets = frozenset(offered)
        both = offered == {'frame', 'pc'}
        channel = ' beta' if is_prerelease(tag) else ''
        for target, (notice, label) in self.update_rows.items():
            label.setText({'frame': 'Frame update ', 'pc': 'PC App update ',
                           'both': 'FrameWork '}[target] + str(tag) + channel +
                          (' is available for the Frame and this PC.' if target == 'both' else ' is available from GitHub.'))
            notice.setVisible(both if target == 'both' else target in offered and not both)
        self.update_banner.setVisible(bool(offered))
        # Both out of date: one Update Both (the Frame first, the PC companion's restart last).
        all_targets = self.update_targets == {'frame', 'pc'}
        self.both_update_button.setVisible(all_targets)
        self.frame_update_button.setVisible('frame' in self.update_targets and not all_targets)
        self.pc_update_button.setVisible('pc' in self.update_targets and not all_targets)
        self.notes_button.setVisible(bool(self.update_targets and self.latest_release_notes))
        version_text = self.frame_version or ('Connect the Frame to read its version' if online is not False
                                              else 'FrameWork has not been found on this Frame')
        if self.frame_version and online is not True:
            version_text += ' (last known)'
        self.frame_version_label.setText(version_text)
        self._show_install_choice()
        if self.update_targets:
            names = ('the Frame and this PC' if len(self.update_targets) == 2 else
                     'the Frame' if 'frame' in self.update_targets else 'this PC')
            self.update_status_label.setText(f'FrameWork {tag}{channel} is available for {names}.')
        elif windows_pc_update:
            self.update_status_label.setText('A newer PC version exists. This copy runs from source: install '
                                             'FrameWork-PC-Setup.exe to update it.')
        elif tag and self.latest_release_versions is not None and online is False:
            self.update_status_label.setText('This PC is fully up to date. Connect the Frame to check it.')
        elif tag and self.latest_release_versions is not None:
            self.update_status_label.setText('Fully up to date')
        if manual:
            if self.update_targets:
                names = 'Frame and PC App' if len(self.update_targets) == 2 else (
                    'Frame' if 'frame' in self.update_targets else 'PC App')
                self.message.setText(names + ' update ' + tag + ' available. Choose the corresponding Update button.')
            elif windows_pc_update or online is False:
                self.message.setText(self.update_status_label.text())
            elif self.frame_version is None:
                self.message.setText('No PC update is available. Could not determine the Frame version; check its connection.')
            else:
                self.message.setText('Frame and PC App are up to date.')

    def _update_installed_target(self, target, tag):
        version = (self.latest_release_versions or {}).get(target, tag) if tag == self.latest_release else tag
        if target == 'frame':
            self.frame_version = version
            offline_frame(self).remember_version(self.frame_host, version)
        elif target == 'pc':
            self.pc_version = version
        self._refresh_update_offer()

    def pc_update_installed(self, tag):
        """A PC companion update is installed and waits for a restart (the install dialog's
        Restart FrameWork, or this tab's, which stays after the dialog is closed)."""
        version = (tag or '').lstrip('v')
        self.pc_version_label.setText(SOURCE_VERSION + (f' (FrameWork {version} is installed: restart to use it)'
                                                        if version else ' (an update is installed: restart to use it)'))
        self._update_installed_target('pc', tag)
        self.restart_pc_button.show()
        self.update_status_label.setText('The update is installed. Choose Restart FrameWork to start it.')

    def restart_after_update(self):
        self.restart_pc_button.setEnabled(False)
        problem = restart_framework_pc()
        if problem:
            self.restart_pc_button.setEnabled(True)
            self.message.setText('Could not restart FrameWork PC: ' + problem)
            return
        self.message.setText('Restarting FrameWork PC…')
        QApplication.instance().quit()

    def dismiss_update(self, target):
        if self.latest_release:
            for name in (('frame', 'pc') if target == 'both' else (target,)):
                self.dismissed_update[name] = self.latest_release
            self._save_settings()
        self._refresh_update_offer()

    def update_notes(self):
        """What changed since the oldest of the installs being offered this release."""
        installed = [version for target, version in (('frame', self.frame_version), ('pc', self.pc_version))
                     if target in self.update_targets and version_tuple(version)]
        oldest = min(installed, key=version_tuple) if installed else None
        return release_notes(self.latest_release_notes or '', self.latest_release or '', oldest)

    def show_release_notes(self):
        text = self.update_notes()
        if not text:
            self.message.setText('No release notes were found for ' + str(self.latest_release) + '.')
            return
        dialog, layout = self._text_window("What's new in FrameWork " + str(self.latest_release), 680, 560)
        notes = QTextBrowser()
        notes.setOpenExternalLinks(False)
        # Each release's title as a modest heading, not a page title.
        notes.setMarkdown(re.sub(r'^# ', '### ', text, flags=re.MULTILINE))
        layout.addWidget(notes, 1)
        dialog.show()
        self.notes_dialog = dialog

    def set_update_channel(self, channel):
        if channel not in CHANNELS or channel == self.update_channel:
            return
        self.update_channel = channel
        self._save_settings()
        # The Frame keeps a channel of its own for updating itself: it follows this one.
        self._frame_rpc('frame_update_channel', {'channel': channel, 'check': False}, lambda _value: None,
                        on_error=lambda _exc: True)  # an older or unreachable Frame: it follows on its next update
        self.check_for_updates(manual=True)
