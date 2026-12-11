"""Client for the FrameWork PC companion (pc/framework_pc.py) running on the streaming PC.

The PC is found from the Frame's open Steam streaming connection (TCP 27036 or 27037), so no
address needs configuring; pairing stores the companion's token and its certificate's SHA-256
fingerprint. With a fingerprint, requests go over TLS to a PC presenting exactly that
certificate, and the token is sent only after it matched; never in the clear. Pairings from
before v1.0.22 have no fingerprint and use plain HTTP until the PC pairs the Frame again.
"""
import hashlib
import http.client
import json
import os
import re
import socket
import ssl
import threading
import time
from pathlib import Path

from .config import ROOT
from . import storage

PAIRING = ROOT / 'pc_companion.json'
STEAM_PORTS = (27036, 27037)  # Steam's streaming ports; newer clients connect on 27037
TIMEOUT = 2.5
UPLOAD_TIMEOUT = 60  # sending a file (a screenshot) to the PC
# Connections are kept for the next request (the Frame asks every few seconds; a TLS handshake
# each time was most of the link's idle cost). A kept connection is used again only within
# IDLE_SECONDS, below the PC server's 15-second idle timeout, so it is not one the PC is closing.
IDLE_SECONDS = 10
KEPT = 4


def load_pairing(path=PAIRING):
    data = storage.read_json(path, kind=dict)
    if data is None:
        return None
    token, port = data.get('token'), data.get('port', 47621)
    if not isinstance(token, str) or not 20 <= len(token) <= 200 or not isinstance(port, int):
        return None
    hosts = [h for h in data.get('hosts', []) if isinstance(h, str) and len(h) <= 64][:4]
    pin = data.get('fingerprint')
    if pin is not None and not (isinstance(pin, str) and re.fullmatch(r'[0-9a-f]{64}', pin)):
        return None
    return {'token': token, 'port': port, 'hosts': hosts, 'fingerprint': pin}


class PinMismatch(OSError):
    """The PC presented a certificate other than the paired one."""


def _connect(host, pairing):
    """An HTTP connection to the companion: TLS pinned to the paired certificate when there is one."""
    if not pairing.get('fingerprint'):
        return http.client.HTTPConnection(host, pairing['port'], timeout=TIMEOUT)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    # The certificate is self-signed; it is checked by its pinned fingerprint instead of a CA.
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    connection = http.client.HTTPSConnection(host, pairing['port'], timeout=TIMEOUT, context=context)
    connection.connect()
    der = connection.sock.getpeercert(binary_form=True)
    if not der or hashlib.sha256(der).hexdigest() != pairing['fingerprint']:
        connection.close()
        raise PinMismatch('the PC presented a different certificate than the one paired')
    return connection


class _NotSent(OSError):
    """The request could not be written, so the PC never received it."""
    def __init__(self, cause):
        super().__init__(str(cause))
        self.cause = cause


def _exchange(connection, method, path, data, headers):
    """(status, body, reusable) for one request on `connection`."""
    try:
        connection.request(method, path, body=data, headers=headers)
    except (OSError, http.client.HTTPException) as exc:
        raise _NotSent(exc) from exc
    reply = connection.getresponse()
    raw = reply.read(65536)
    # Reusable when the reply was read to its end and the PC keeps the connection open.
    return reply.status, raw, reply.isclosed() and not reply.will_close


def _ipv4(hex_addr):
    return socket.inet_ntoa(bytes.fromhex(hex_addr)[::-1])


def streaming_peers(tcp_table='/proc/net/tcp'):
    """IPv4 addresses of hosts the Frame has an established Steam streaming connection to."""
    peers = []
    try:
        rows = Path(tcp_table).read_text().splitlines()[1:]
    except OSError:
        return peers
    for row in rows:
        fields = row.split()
        if len(fields) < 4 or fields[3] != '01':  # 01 = ESTABLISHED
            continue
        address, port = fields[2].split(':')
        if int(port, 16) in STEAM_PORTS:
            ip = _ipv4(address)
            if ip not in peers:
                peers.append(ip)
    return peers


class Companion:
    def __init__(self, pairing_path=PAIRING, tcp_table='/proc/net/tcp'):
        self.pairing_path = pairing_path
        self.tcp_table = tcp_table
        self.host = None  # last host that answered
        self._kept = []  # (host, port, fingerprint), connection, last used; checked out while in use
        self._lock = threading.Lock()

    def _take(self, key):
        """A kept connection to `key`, or None. Expired ones are closed."""
        now, found, expired = time.monotonic(), None, []
        with self._lock:
            kept = []
            for item in self._kept:
                if now - item[2] > IDLE_SECONDS:
                    expired.append(item[1])
                elif found is None and item[0] == key:
                    found = item[1]
                else:
                    kept.append(item)
            self._kept = kept
        for connection in expired:
            connection.close()
        return found

    def _keep(self, key, connection):
        with self._lock:
            if len(self._kept) < KEPT:
                self._kept.append((key, connection, time.monotonic()))
                return
        connection.close()

    def close(self):
        with self._lock:
            kept, self._kept = self._kept, []
        for _key, connection, _used in kept:
            connection.close()

    def paired(self):
        # Asked with every published state (Monitors is greyed out without a PC): read again only
        # when the pairing file changes.
        try:
            stamp = os.stat(self.pairing_path)
            stamp = (stamp.st_mtime_ns, stamp.st_size)
        except OSError:
            stamp = None
        cached = getattr(self, '_paired_cache', None)
        if cached is None or cached[0] != stamp:
            cached = self._paired_cache = (stamp, stamp is not None and load_pairing(self.pairing_path) is not None)
        return cached[1]

    def _candidates(self, pairing):
        ordered = [self.host] if self.host else []
        for host in [*streaming_peers(self.tcp_table), *pairing['hosts']]:
            if host not in ordered:
                ordered.append(host)
        return ordered

    def send_file(self, route, name, data, extra=None):
        """Posts one file (`data`, bytes) to the companion as `name`, on a connection of its own
        (a slow upload never holds up the status requests). The PC writes it only once, so a
        retry after a lost reply does no harm. Raises ConnectionError when unreachable."""
        pairing = load_pairing(self.pairing_path)
        if not pairing:
            raise LookupError('PC companion is not paired')
        headers = {'Authorization': 'Bearer ' + pairing['token'], 'Content-Type': 'application/octet-stream',
                   'X-FrameWork-Name': name, **(extra or {})}
        last = 'No streaming PC is connected'
        for host in self._candidates(pairing):
            connection = None
            try:
                connection = _connect(host, pairing)
                connection.connect() if connection.sock is None else None
                connection.sock.settimeout(UPLOAD_TIMEOUT)
                status, raw, _reusable = _exchange(connection, 'POST', route, data, headers)
            except (OSError, http.client.HTTPException) as exc:
                last = str(getattr(exc, 'cause', None) or exc) or type(exc).__name__
                continue
            finally:
                if connection is not None:
                    connection.close()
            if status >= 400:
                try:
                    message = json.loads(raw).get('error')
                except (ValueError, AttributeError):
                    message = None
                raise ValueError(message or 'PC companion refused the file (%d)' % status)
            self.host = host
            try:
                return json.loads(raw)
            except ValueError:
                return {}
        raise ConnectionError('PC companion unreachable: ' + last[:160])

    def call(self, method, path, body=None):
        """Blocking request to the companion; raises ConnectionError when unreachable."""
        pairing = load_pairing(self.pairing_path)
        if not pairing:
            raise LookupError('PC companion is not paired')
        last = 'No streaming PC is connected'
        data = json.dumps(body or {}).encode() if method == 'POST' else None
        headers = {'Authorization': 'Bearer ' + pairing['token'], 'Content-Type': 'application/json'}
        for host in self._candidates(pairing):
            key = (host, pairing['port'], pairing['fingerprint'])
            connection = self._take(key)
            try:
                if connection is not None:
                    try:
                        status, raw, reusable = _exchange(connection, method, path, data, headers)
                    except _NotSent:
                        # The PC closed the kept connection (it restarted): nothing was sent.
                        connection.close()
                        connection = None
                    except (OSError, http.client.HTTPException):
                        connection.close()
                        connection = None
                        if method != 'GET':
                            raise  # it may have arrived: never send a change twice
                if connection is None:
                    connection = _connect(host, pairing)
                    status, raw, reusable = _exchange(connection, method, path, data, headers)
            except (OSError, http.client.HTTPException) as exc:
                if connection is not None:
                    connection.close()
                last = str(getattr(exc, 'cause', None) or exc) or type(exc).__name__
                continue
            if reusable:
                self._keep(key, connection)
            else:
                connection.close()
            if status >= 400:
                try:
                    message = json.loads(raw).get('error')
                except (ValueError, AttributeError):
                    message = None
                raise ValueError(message or 'PC companion refused the request (%d)' % status)
            try:
                value = json.loads(raw)
            except ValueError as exc:
                last = str(exc)
                continue
            self.host = host
            return value
        self.host = None
        raise ConnectionError('PC companion unreachable: ' + last[:160])
