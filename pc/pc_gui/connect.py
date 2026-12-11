"""ConnectDialog: connecting this PC to a Frame for the first time (the steps are first_contact.py's)."""
import threading
from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtNetwork import QAbstractSocket, QNetworkInterface
from PySide6.QtWidgets import (QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QProgressBar, QPushButton,
                               QVBoxLayout)
from . import common, first_contact
import storage
from .common import DEFAULT_HOST, HOST
from .first_contact import ContactError

PAIR_STEPS = ('1. Turn on Developer Mode: Settings → System → Developer Mode.\n'
              '2. Open Settings → Developer → Pair New Host, and leave it open.\n'
              '3. Choose Pair here, then approve the request in the headset.')
PASSWORD_STEPS = ('1. Turn on Developer Mode: Settings → System → Developer Mode.\n'
                  '2. Set a password: Settings → Developer → Set User Password.\n'
                  '3. Enter it here. It is used once and not kept.')


class Steps(QObject):
    """Runs one blocking step in a thread; its result comes back in the window's thread."""
    done = Signal(object, object, object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.done.connect(lambda callback, value, problem: callback(value, problem), Qt.ConnectionType.QueuedConnection)

    def run(self, step, callback):
        def work():
            value, problem = None, None
            try:
                value = step()
            except ContactError as exc:
                problem = exc
            except Exception as exc:  # noqa: BLE001 — shown, whatever it is
                problem = ContactError(type(exc).__name__ + ': ' + str(exc)[:150])
            try:
                self.done.emit(callback, value, problem)
            except RuntimeError:
                pass  # the dialog is gone
        threading.Thread(target=work, daemon=True).start()


def own_addresses():
    """This PC's IPv4 addresses, one for each network that is up."""
    found = []
    for interface in QNetworkInterface.allInterfaces():
        flags = interface.flags()
        if not flags & QNetworkInterface.InterfaceFlag.IsRunning or flags & QNetworkInterface.InterfaceFlag.IsLoopBack:
            continue
        found += [entry.ip().toString() for entry in interface.addressEntries()
                  if entry.ip().protocol() == QAbstractSocket.NetworkLayerProtocol.IPv4Protocol]
    return found


class ConnectDialog(QDialog):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.steps = Steps(self)
        self.found = []
        self.password_route = False
        self.contact = None        # {'host', 'where', 'key'} once the Frame answered
        self.public = ''
        self.result_ = None        # what `check` found, once connected
        self.setWindowTitle('Connect to a Frame')
        self.setMinimumWidth(520)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(14)
        layout.addWidget(QLabel('Connect to a Frame', objectName='dialogHeading'))
        row = QHBoxLayout()
        self.address = QComboBox()
        self.address.setEditable(True)
        self.address.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.address.setAccessibleName('Frame address')
        self.address.setCurrentText(window.frame_host or DEFAULT_HOST)
        row.addWidget(self.address, 1)
        self.search_button = QPushButton('Search')
        self.search_button.clicked.connect(self.search)
        row.addWidget(self.search_button)
        layout.addLayout(row)
        self.guide = QLabel(PAIR_STEPS)
        self.guide.setWordWrap(True)
        layout.addWidget(self.guide)
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.password.setPlaceholderText('Password of the Frame’s steamos user')
        self.password.setAccessibleName('Frame password')
        self.password.hide()
        layout.addWidget(self.password)
        self.busy = QProgressBar()
        self.busy.setRange(0, 0)
        self.busy.setTextVisible(False)
        self.busy.hide()
        layout.addWidget(self.busy)
        self.state = QLabel('', objectName='muted')
        self.state.setWordWrap(True)
        self.state.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.state)
        layout.addStretch()
        buttons = QHBoxLayout()
        self.route_button = QPushButton('Use a Password')
        self.route_button.clicked.connect(self.change_route)
        buttons.addWidget(self.route_button)
        buttons.addStretch()
        self.close_button = QPushButton('Cancel')
        self.close_button.clicked.connect(self.reject)
        buttons.addWidget(self.close_button)
        self.go_button = QPushButton('Pair', objectName='primary')
        self.go_button.setDefault(True)
        self.go_button.clicked.connect(self.go)
        buttons.addWidget(self.go_button)
        layout.addLayout(buttons)
        self.next = self.start     # what the main button does

    def showEvent(self, event):
        super().showEvent(event)
        if not self.found and self.contact is None:
            self.search()

    # ---- what is shown --------------------------------------------------------------------------
    def _working(self, text):
        self.state.setText(text)
        self.busy.show()
        for widget in (self.address, self.search_button, self.password, self.route_button, self.go_button):
            widget.setEnabled(False)

    def _waiting(self, text, label, following):
        self.busy.hide()
        self.state.setText(text)
        for widget in (self.address, self.search_button, self.password, self.route_button, self.go_button):
            widget.setEnabled(True)
        self.go_button.setText(label)
        self.next = following

    def _retry(self, problem):
        self.contact = None
        self._waiting(str(problem), 'Connect' if self.password_route else 'Pair', self.start)

    def change_route(self):
        self.password_route = not self.password_route
        self.guide.setText(PASSWORD_STEPS if self.password_route else PAIR_STEPS)
        self.password.setVisible(self.password_route)
        self.route_button.setText('Use Pairing' if self.password_route else 'Use a Password')
        self._retry('')

    def go(self):
        self.next()

    # ---- the steps ------------------------------------------------------------------------------
    def search(self):
        self.search_button.setEnabled(False)
        self.state.setText('Looking for a Frame…')
        addresses = own_addresses()
        self.steps.run(lambda: first_contact.find(addresses), self._searched)

    def _searched(self, found, problem):
        self.search_button.setEnabled(not self.busy.isVisible())
        if self.busy.isVisible() or self.contact:
            return
        self.found = found or []
        typed = self.address.currentText()
        self.address.clear()
        self.address.addItems(['steamos@' + name for name, _address in self.found])
        # (A name typed or saved stays, unless it is only the default and another Frame was found.)
        keep = not self.found or typed in ('steamos@' + name for name, _a in self.found) or typed != DEFAULT_HOST
        self.address.setCurrentText(typed if keep else 'steamos@' + self.found[0][0])
        self.state.setText('Found ' + ', '.join(name for name, _address in self.found) + '.' if self.found else
                           'No Frame in Developer Mode was found on this network.')

    def start(self):
        host, found = self.address.currentText().strip(), self.found
        if not HOST.fullmatch(host):
            self.state.setText('Enter an address such as steamos@frame.')
            return
        if self.password_route and not self.password.text():
            self.state.setText('Enter the Frame’s password.')
            return

        def reach():
            address = first_contact.best_address(host, found)
            public = first_contact.own_key()
            first_contact.use_own_key()
            try:
                return address, public, first_contact.check(address)
            except ContactError:
                return address, public, None
        self._working('Looking for ' + host.partition('@')[2] + '…')
        self.steps.run(reach, self._reached)

    def _reached(self, value, problem):
        if problem:
            return self._retry(problem)
        host, self.public, result = value
        self.contact = {'host': host}
        if result:
            return self._connected(result)
        if self.password_route:
            return self._read_key()
        self._working('Approve the request in the headset…')

        def pair():
            first_contact.pair(first_contact.target(host)['hostname'], self.public)
        self.steps.run(pair, lambda _value, problem: self._retry(problem) if problem else self._read_key())

    def _read_key(self):
        host = self.contact['host']

        def read():
            where = first_contact.target(host)
            key = first_contact.host_key(host, where)
            return {'host': host, 'where': where, 'key': key, 'state': first_contact.known(where, key)}
        self._working('Reading the Frame’s identity…')
        self.steps.run(read, self._key_read)

    def _key_read(self, value, problem):
        if problem:
            return self._retry(problem)
        self.contact = value
        if value['state'] == 'same':
            return self._log_in()
        changed = ('This is not the identity this PC knew for this address. That is expected if the Frame was reset or '
                   'is another one; otherwise do not continue.\n\n' if value['state'] == 'changed' else '')
        self._waiting(changed + 'The Frame’s identity:\n' + first_contact.fingerprint(value['key']) +
                      '\n\nTo compare, run this in Konsole on the Frame:\n'
                      'ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub', 'Trust This Frame', self._trust)

    def _trust(self):
        contact = self.contact
        self._working('Connecting…')
        self.steps.run(lambda: first_contact.trust(contact['where'], contact['key']),
                       lambda _value, problem: self._retry(problem) if problem else self._log_in())

    def _log_in(self):
        host, public, password = self.contact['host'], self.public, self.password.text()
        by_password = self.password_route

        def log_in():
            if by_password:
                first_contact.install_key(host, password, public)
            return first_contact.check(host)
        self._working('Connecting…')
        self.steps.run(log_in, lambda value, problem: self._retry(problem) if problem else self._connected(value))

    def _connected(self, result):
        self.result_ = result
        self.password.clear()
        self.window.use_frame(self.contact['host'])
        self.guide.hide()
        self.password.hide()
        self.route_button.hide()
        self.search_button.hide()
        self.close_button.setText('Close')
        name = self.contact['host'].partition('@')[2]
        if not result['installed']:
            self._waiting(f'Connected to {name}. FrameWork is not installed on it yet.', 'Install FrameWork', self._install)
        elif not self._paired_here(result['paired']):
            other = result['paired'] is not None
            self._waiting(f'Connected to {name}.' + (' It is paired with another PC; pairing with this one replaces that.'
                                                     if other else ''), 'Pair With This PC', self._pair_companion)
        else:
            self._finished(f'Connected to {name}.')
        self.address.setEnabled(False)

    @staticmethod
    def _paired_here(remote):
        local = storage.read_json(common.PAIRING_FILE, kind=dict)
        if local is None:
            return True    # (no companion service here to pair with)
        return bool(remote) and remote.get('token') == local.get('token')

    def _install(self):
        self.accept()
        self.window.show_installation()

    def _pair_companion(self):
        self._working('Pairing…')
        self.window.send_pairing(lambda: self._finished('Connected and paired.'), self._pairing_failed)

    def _pairing_failed(self, exc):
        self._waiting('Could not pair: ' + str(exc)[:150], 'Pair With This PC', self._pair_companion)

    def _finished(self, text):
        self._waiting(text, 'Done', self.accept)
        self.address.setEnabled(False)
        self.close_button.hide()
