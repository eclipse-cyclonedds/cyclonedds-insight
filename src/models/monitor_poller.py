"""
 * Copyright(c) 2026 Sven Trittler
 *
 * This program and the accompanying materials are made available under the
 * terms of the Eclipse Public License v. 2.0 which is available at
 * http://www.eclipse.org/legal/epl-2.0, or the Eclipse Distribution License
 * v. 1.0 which is available at
 * http://www.eclipse.org/org/documents/edl-v10.php.
 *
 * SPDX-License-Identifier: EPL-2.0 OR BSD-3-Clause
"""

import io
import json
import re
import time
from dataclasses import dataclass, field
from http.client import HTTPResponse

from loguru import logger as logging
from PySide6.QtCore import QCoreApplication, QObject, Qt, QThread, QTimer, QUrl, Signal, Slot
from PySide6.QtNetwork import QAbstractSocket, QNetworkAccessManager, QNetworkProxy, QNetworkRequest, QTcpSocket

from dds_access import dds_utils
from dds_access.dds_utils import DEBUG_MONITORS, getProperty


# All endpoints are requested independently of each other. Those that did not answer
# have their own, smaller limit, so that they never take the place of the others.
MAX_REQUESTS = 64
MAX_RETRIES = 16
CONNECT_TIMEOUT = 5.0
ANSWER_TIMEOUT = 10.0
MAX_RETRY_DELAY = 60.0
# The values of a round are published after this time, late ones with the next round.
ROUND_TIME = 1.5
# For how long the last values of an endpoint are used while it does not answer.
MIN_BRIDGE_TIME = 15.0
BRIDGED_ROUNDS = 3


def getMonitorAddress(participant):
    """The host and port of the debug monitor of a participant, None if it is not enabled."""
    protocol, _, address = getProperty(participant, DEBUG_MONITORS).partition("/")
    host, _, port = address.rpartition(":")
    if protocol not in ("tcp", "tcp6") or not host or not port.isdigit():
        return None
    return host.strip("[]"), int(port)


def createMonitorRequest(address):
    host, port = address
    url = QUrl()
    url.setScheme("http")
    url.setHost(host)
    url.setPort(port)
    url.setPath("/")
    request = QNetworkRequest(url)
    # Cyclone DDS serves the next one only after the connection is closed.
    request.setRawHeader(b"Connection", b"close")
    request.setAttribute(QNetworkRequest.Attribute.Http2AllowedAttribute, False)
    request.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute,
                         QNetworkRequest.RedirectPolicy.ManualRedirectPolicy)
    return request


def createMonitorManager(parent):
    manager = QNetworkAccessManager(parent)
    # The monitors are in the same network as DDS.
    manager.setProxy(QNetworkProxy(QNetworkProxy.ProxyType.NoProxy))
    return manager


def isCompleteAnswer(data):
    """Whether an answer has arrived completely. Without a length only the end of the connection ends it."""
    end = data.find(b"\r\n\r\n")
    if end < 0:
        return False
    head = bytes(data[:end]).lower()
    if b"transfer-encoding: chunked" in head:
        # Cyclone DDS writes the size of the last chunk as 0000.
        return re.search(rb"\r\n0+\r\n\r\n\Z", data[-32:]) is not None
    _, found, length = head.partition(b"content-length:")
    length = length.split(b"\r\n")[0].strip()
    return bool(found) and length.isdigit() and len(data) >= end + 4 + int(length)


def readAnswer(data):
    """The content of an HTTP answer."""
    class Connection:
        def makefile(self, mode):
            return io.BytesIO(data)

    response = HTTPResponse(Connection())
    response.begin()
    if response.status != 200:
        raise ValueError(f"HTTP status {response.status}")
    return response.read()


@dataclass
class MonitorEntry:
    """The values of one writer or reader."""
    participant: str
    guid: str
    topic: str
    values: dict


def parseResponse(data, now, previous=None, previousTime=0.0):
    """Returns the entries of a response, with the rates since the previous one, and its participants."""
    entries = []
    participants = set()
    readers = {}
    old = {} if previous is None else {entry.guid: entry.values for entry in previous[0] if entry.guid}
    elapsed = now - previousTime

    def addRate(name, participant, guid, values, total):
        # The first value of a process is its total. An endpoint created since then started at zero.
        if previous is not None and participant in previous[1] and elapsed > 0 and total in values:
            values[name] = max(0, values[total] - old.get(guid, {}).get(total, 0)) / elapsed

    for participant in data["participants"]:
        key = dds_utils.normalizeGuid(participant["guid"])
        participants.add(key)
        for writer in participant.get("writers", []):
            guid = dds_utils.normalizeGuid(writer["guid"])
            ack = writer.get("ack", {})
            values = {name: source[name] for source, names in (
                (writer, ("sent_bytes", "rexmit_bytes", "throttle_count", "seq")),
                (ack, ("rexmit_count", "rexmit_lost_count", "n_acks_received", "n_nacks_received")),
                (writer.get("heartbeat", {}), ("n_reliable_readers",))) for name in names if name in source}
            if "time_throttled" in writer:
                values["time_throttled"] = writer["time_throttled"] / 1e6 # ns -> ms
            addRate("samples_per_second", key, guid, values, "seq")
            addRate("sent_bytes_per_second", key, guid, values, "sent_bytes")
            entries.append(MonitorEntry(key, guid, writer.get("topic", "undefined"), values))
        for reader in participant.get("readers", []):
            guid = dds_utils.normalizeGuid(reader["guid"])
            readers[guid] = key
            values = {"received_bytes": reader["received_bytes"]} if "received_bytes" in reader else {}
            history = reader.get("rhc", {})
            if "n_vsamples" in history and "n_vread" in history:
                values["unread_samples"] = history["n_vsamples"] - history["n_vread"]
            addRate("received_bytes_per_second", key, guid, values, "received_bytes")
            entries.append(MonitorEntry(key, guid, reader.get("topic", "undefined"), values))

    # What this process has discarded, listed by the remote writers that sent it. Every
    # process lists all writers of the system, so those without a loss are combined.
    fallback = next((dds_utils.normalizeGuid(item["guid"]) for item in data["participants"]), "")
    complete = set()
    for proxy in data.get("proxy_participants", []):
        for writer in proxy.get("proxy_writers", []):
            discarded = writer.get("discarded_sample_bytes", 0) + writer.get("discarded_fragment_bytes", 0)
            receivers = (readers.get(dds_utils.normalizeGuid(reader["guid"])) for reader in writer.get("local_readers", []))
            key = next((receiver for receiver in receivers if receiver), fallback)
            topic = writer.get("topic", "undefined")
            if discarded:
                guid = dds_utils.normalizeGuid(writer["guid"])
                entries.append(MonitorEntry(key, guid, topic, {"discarded_bytes": discarded}))
            elif (key, topic) not in complete:
                complete.add((key, topic))
                entries.append(MonitorEntry(key, "", topic, {"discarded_bytes": 0}))
    return entries, participants


@dataclass
class MonitorEndpoint:
    """The state of one address, used in the thread of the poller only."""
    address: tuple
    result: tuple = None
    receivedAt: float = 0.0
    startedAt: float = None
    # Used for all requests, one after the other.
    socket: QTcpSocket = None
    running: bool = False
    answer: bytearray = field(default_factory=bytearray)
    connected: bool = False
    answeredAt: float = None
    wanted: bool = True
    failures: int = 0
    failedAt: float = 0.0
    error: str = ""

    @property
    def unavailable(self):
        """Whether it does not answer at all, unlike one with a short interruption."""
        return self.failures > (3 if self.result is not None else 0)


@dataclass
class ClientState:
    interval: float
    run: int
    participants: dict
    nextRound: float = 0.0
    deadline: float = None
    addresses: set = field(default_factory=set)


class MonitorClient(QObject):
    """Receives the values of its participants regularly. All methods return immediately."""

    # The result of the process function, and the state of the endpoints.
    data = Signal(object)
    statusChanged = Signal(object)
    _deliver = Signal(int, object, object)

    def __init__(self, process, poller=None):
        """process(entries, participants) prepares the values in the thread of the poller."""
        super().__init__()
        self.process = process
        self.poller = poller
        self.active = False
        self.run = 0
        self.interval = 3
        self.participants = {}
        self._deliver.connect(self._onDeliver, Qt.ConnectionType.QueuedConnection)

    def start(self):
        if self.active:
            return
        if self.poller is None:
            self.poller = MonitorPoller.instance()
        self.active = True
        self.run += 1
        self._update()

    def stop(self):
        if self.active:
            self.active = False
            self.poller.post(lambda: self.poller.removeClient(self))

    def setInterval(self, seconds):
        self.interval = seconds
        self._update()

    def setParticipants(self, participants):
        """Sets the participants: their key, and a tuple which starts with the address of their monitor."""
        self.participants = participants.copy()
        self._update()

    def refresh(self):
        """Processes the last values again, without waiting for the next round."""
        if self.active:
            self.poller.post(lambda: self.poller.refreshClient(self))

    def _update(self):
        if self.active:
            state = ClientState(self.interval, self.run, self.participants)
            self.poller.post(lambda: self.poller.updateClient(self, state))

    @Slot(int, object, object)
    def _onDeliver(self, run, data, status):
        # Values which were on their way while it was stopped are outdated.
        if self.active and run == self.run:
            self.statusChanged.emit(status)
            if data is not None:
                self.data.emit(data)


class MonitorPoller(QObject):
    """Requests the statistics of all endpoints in parallel, in a thread of its own.

    Each endpoint is requested only once at a time, no matter how many clients need it,
    because Cyclone DDS serves one connection after the other.

    It uses sockets instead of QNetworkAccessManager, which has a thread of its own and creates an
    object for each request. With many requests that could block, and on Windows replies got mixed up.
    """

    _call = Signal(object)
    _instance = None

    @classmethod
    def instance(cls):
        if cls._instance is None:
            cls._instance = MonitorPoller()
            # Directly, because the poller belongs to its own thread, which cannot wait for itself.
            QCoreApplication.instance().aboutToQuit.connect(cls._instance.shutdown, Qt.ConnectionType.DirectConnection)
        return cls._instance

    def __init__(self):
        super().__init__()
        self.clients = {}
        self.endpoints = {}
        self.timer = None
        self.pollingThread = QThread()
        self.pollingThread.setObjectName("MonitorPoller")
        self.moveToThread(self.pollingThread)
        self._call.connect(self._onCall, Qt.ConnectionType.QueuedConnection)
        self.pollingThread.start()

    def post(self, function):
        """Runs a function in the thread of the poller."""
        self._call.emit(function)

    def shutdown(self):
        if self.pollingThread.isRunning():
            self.post(self._shutdown)
            self.pollingThread.wait()

    @Slot(object)
    def _onCall(self, function):
        function()

    def _shutdown(self):
        self.clients.clear()
        self._updateEndpoints()
        self.timer = None
        self.pollingThread.quit()

    def updateClient(self, client, state):
        previous = self.clients.get(client)
        if previous is not None and previous.run == state.run:
            state.nextRound = min(previous.nextRound, time.monotonic() + state.interval)
            state.deadline = previous.deadline
        state.addresses = {info[0] for info in state.participants.values()}
        self.clients[client] = state
        self._updateEndpoints()

    def removeClient(self, client):
        self.clients.pop(client, None)
        self._updateEndpoints()

    def refreshClient(self, client):
        state = self.clients.get(client)
        # The round that is running publishes its values soon anyway.
        if state is not None and state.deadline is None:
            self._publish(client, state, time.monotonic())

    def _updateEndpoints(self):
        addresses = set().union(*(state.addresses for state in self.clients.values()))
        for address in self.endpoints.keys() - addresses:
            self._remove(self.endpoints.pop(address))
        for address in addresses - self.endpoints.keys():
            self.endpoints[address] = MonitorEndpoint(address)

        if self.clients and self.timer is None:
            self.timer = QTimer(self)
            self.timer.setInterval(50)
            self.timer.timeout.connect(self._tick)
        if self.timer is not None:
            if not self.clients:
                self.timer.stop()
            elif not self.timer.isActive():
                self.timer.start()

    @Slot()
    def _tick(self):
        now = time.monotonic()
        for endpoint in self.endpoints.values():
            if endpoint.running:
                limit = ANSWER_TIMEOUT if endpoint.connected else CONNECT_TIMEOUT
                if now - endpoint.startedAt > limit:
                    self._abort(endpoint)
                    self._failed(endpoint, "timeout" if endpoint.connected else "unreachable", "")
            elif endpoint.failures and now >= endpoint.failedAt + self.retryDelay(endpoint.failures):
                endpoint.wanted = True

        for client, state in list(self.clients.items()):
            if state.deadline is not None and (now >= state.deadline or not any(
                    self.endpoints[address].running or self.endpoints[address].wanted
                    for address in state.addresses if not self.endpoints[address].failures)):
                state.deadline = None
                self._publish(client, state, now)

        for state in self.clients.values():
            if now >= state.nextRound:
                state.nextRound = max(now, state.nextRound + state.interval) if state.nextRound else now + state.interval
                state.deadline = now + min(ROUND_TIME, 0.8 * state.interval)
                for address in state.addresses:
                    endpoint = self.endpoints[address]
                    # Another client can just have requested it, or its answer took or still takes long.
                    # Two answers right after each other would give a wrong rate.
                    latest = max(endpoint.startedAt or 0.0, endpoint.receivedAt)
                    if (not endpoint.failures and not endpoint.running
                            and (not latest or now - latest >= 0.5 * state.interval)):
                        endpoint.wanted = True
        self._startRequests()

    @staticmethod
    def retryDelay(failures):
        return min(MAX_RETRY_DELAY, 2.0 ** min(failures - 1, 10))

    def _startRequests(self):
        running = [endpoint for endpoint in self.endpoints.values() if endpoint.running]
        requests = MAX_REQUESTS - len(running)
        retries = MAX_RETRIES - sum(endpoint.unavailable for endpoint in running)
        waiting = [endpoint for endpoint in self.endpoints.values() if endpoint.wanted and not endpoint.running]
        # Those which have answered are first, then the new ones, the longest waiting before the others.
        waiting.sort(key=lambda endpoint: (endpoint.unavailable, endpoint.result is None, endpoint.startedAt or 0.0))
        for endpoint in waiting:
            if requests <= 0 and not endpoint.unavailable:
                requests += self._makeRoom(running)
            if requests <= 0:
                break
            if endpoint.unavailable:
                if retries <= 0:
                    break
                retries -= 1
            requests -= 1
            self._start(endpoint)

    def _makeRoom(self, running):
        """Gives up a request that takes long and never had an answer. It is retried later."""
        now = time.monotonic()
        for endpoint in running:
            if (endpoint.running and endpoint.result is None and not endpoint.failures
                    and now - endpoint.startedAt > ROUND_TIME):
                self._abort(endpoint)
                self._failed(endpoint, "timeout" if endpoint.connected else "unreachable", "")
                return 1
        return 0

    def _start(self, endpoint):
        endpoint.wanted = False
        endpoint.connected = False
        endpoint.answeredAt = None
        endpoint.startedAt = time.monotonic()
        endpoint.running = True
        endpoint.answer.clear()
        if endpoint.socket is None:
            endpoint.socket = self._createSocket(endpoint)
        endpoint.socket.connectToHost(*endpoint.address)

    def _createSocket(self, endpoint):
        socket = QTcpSocket(self)
        # The monitors are in the same network as DDS.
        socket.setProxy(QNetworkProxy(QNetworkProxy.ProxyType.NoProxy))
        socket.connected.connect(lambda: self._onConnected(endpoint))
        socket.readyRead.connect(lambda: self._onReadyRead(endpoint))
        socket.errorOccurred.connect(lambda error: self._onError(endpoint, error))
        return socket

    def _abort(self, endpoint):
        # First, because closing the socket emits signals.
        endpoint.running = False
        if endpoint.socket is not None:
            # Cyclone DDS serves the next connection only after this one is closed.
            endpoint.socket.abort()

    def _remove(self, endpoint):
        self._abort(endpoint)
        if endpoint.socket is not None:
            endpoint.socket.deleteLater()
            endpoint.socket = None

    def _onConnected(self, endpoint):
        if endpoint.running:
            endpoint.connected = True
            host, port = endpoint.address
            host = f"[{host}]" if ":" in host else host
            endpoint.socket.write(f"GET / HTTP/1.1\r\nHost: {host}:{port}\r\nConnection: close\r\n\r\n".encode())

    def _onReadyRead(self, endpoint):
        if not endpoint.running:
            return
        if endpoint.answeredAt is None:
            # The counters are read now, a large answer can take much longer to arrive.
            endpoint.answeredAt = time.monotonic()
        endpoint.answer += bytes(endpoint.socket.readAll())
        if isCompleteAnswer(endpoint.answer):
            self._onFinished(endpoint)

    def _onError(self, endpoint, error):
        if not endpoint.running:
            return
        if endpoint.answeredAt is not None and error == QAbstractSocket.SocketError.RemoteHostClosedError:
            endpoint.answer += bytes(endpoint.socket.readAll())
            self._onFinished(endpoint)
            return
        details = endpoint.socket.errorString()
        self._abort(endpoint)
        self._failed(endpoint, "invalid" if endpoint.answeredAt is not None else "unreachable", details)

    def _onFinished(self, endpoint):
        self._abort(endpoint)
        now = endpoint.answeredAt
        try:
            result = parseResponse(json.loads(readAnswer(endpoint.answer)), now, endpoint.result, endpoint.receivedAt)
        except Exception as error:
            # Whatever it was, it must not stop the statistics of the others.
            self._failed(endpoint, "invalid", repr(error))
            return
        finally:
            endpoint.answer = bytearray()
        if endpoint.failures:
            logging.info(f"Statistics of {endpoint.address} are available again")
        endpoint.result = result
        endpoint.receivedAt = now
        endpoint.failures = 0

    def _failed(self, endpoint, error, details):
        endpoint.failures += 1
        endpoint.failedAt = time.monotonic()
        endpoint.error = error
        # Not with every attempt, which would fill the log.
        if endpoint.failures == 1:
            logging.warning(f"No statistics of {endpoint.address}: {error} {details}")

    def _publish(self, client, state, now):
        bridgeTime = max(MIN_BRIDGE_TIME, BRIDGED_ROUNDS * state.interval)
        entries = []
        failed = {}
        answering = 0
        for address in state.addresses:
            endpoint = self.endpoints[address]
            available = endpoint.result is not None and now - endpoint.receivedAt <= bridgeTime
            if available:
                answering += 1
                entries.append(endpoint.result[0])
            elif endpoint.failures:
                failed[address] = endpoint.error
        status = {"total": len(state.addresses), "answering": answering, "failed": failed}
        data = None
        # Without any answer the last values are outdated, unless the first ones are still on their way.
        if answering or len(failed) == len(state.addresses):
            try:
                data = client.process([entry for result in entries for entry in result], state.participants)
            except Exception as error:
                logging.exception(f"The statistics could not be processed: {error}")
        client._deliver.emit(state.run, data, status)
