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

import gc
import json
import socket
import subprocess
import sys
import threading
import time
import weakref

import pytest
from PySide6.QtCore import QCoreApplication, QObject

from models import monitor_poller
from models.monitor_poller import MonitorClient, MonitorPoller, getMonitorAddress


class Monitor:
    """Serves one connection after the other and waits until it is closed, like Cyclone DDS."""

    def __init__(self, name, mode="good"):
        self.name = name
        self.mode = mode
        self.requests = []
        self.answers = []
        self.released = threading.Event()
        self.released.set()
        self.open = 0
        self.mostOpen = 0
        self.server = socket.create_server(("127.0.0.1", 0))
        self.address = self.server.getsockname()
        if mode == "closed":
            # Before a thread waits in accept(), which on Linux would still get the next connection.
            self.server.close()
            return
        threading.Thread(target=self.run, daemon=True).start()

    def run(self):
        while True:
            try:
                connection, _ = self.server.accept()
            except OSError:
                return
            self.requests.append(time.monotonic())
            self.open += 1
            self.mostOpen = max(self.open, self.mostOpen)
            with connection:
                try:
                    self.answer(connection)
                except OSError:
                    pass # The client has given up.
            self.open -= 1

    def answer(self, connection):
        self.released.wait()
        self.answers.append(time.monotonic())
        total = int(100 * time.monotonic())
        body = json.dumps({"participants": [{"guid": self.name, "writers": [{"guid": "w" + self.name, "seq": total}]}]})
        if self.mode == "slow":
            time.sleep(0.5)
        if self.mode == "invalid":
            body = '{"participants": [{"writers": 3}]}'
        if self.mode == "nonsense":
            body = "<html>"
        if self.mode != "hanging":
            # In chunks like Cyclone DDS. Without them only the end of the connection ends the answer,
            # and Qt sometimes opens a second connection if that comes before it has sent its request.
            connection.sendall(b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n")
            connection.sendall(b"\r\n%04X\r\n%s\r\n0000\r\n\r\n" % (len(body), body.encode()))
            connection.shutdown(socket.SHUT_WR)
        while connection.recv(1000):
            pass


@pytest.fixture
def poller():
    poller = MonitorPoller()
    yield poller
    started = time.monotonic()
    poller.shutdown()
    assert time.monotonic() - started < 1


def connect(poller, monitors, interval=0.2):
    client = MonitorClient(lambda entries, participants: {entry.participant: entry.values for entry in entries}, poller)
    client.received = []
    client.states = []
    client.data.connect(client.received.append)
    client.statusChanged.connect(client.states.append)
    client.setInterval(interval)
    client.setParticipants({monitor.name: (monitor.address,) for monitor in monitors})
    return client


def wait(milliseconds):
    # QTest.qWait() does not let other Python threads run. A QEventLoop for each call can block forever:
    # when it is deleted, Qt holds a lock and waits for Python, while the poller does it the other way round.
    end = time.monotonic() + milliseconds / 1000
    while True:
        QCoreApplication.processEvents()
        remaining = end - time.monotonic()
        if remaining <= 0:
            break
        time.sleep(min(remaining, 0.005))


def waitFor(condition, seconds=5):
    end = time.monotonic() + seconds
    while not condition() and time.monotonic() < end:
        wait(10)
    assert condition()


def test_endpoints_that_do_not_answer_do_not_delay_or_change_the_others(poller):
    good = [Monitor(f"good{i}") for i in range(60)]
    bad = [Monitor(f"bad{i}", "hanging") for i in range(80)] + [Monitor("invalid", "invalid"), Monitor("closed", "closed")]
    client = connect(poller, bad + good, 0.5)
    started = time.monotonic()
    client.start()
    waitFor(lambda: client.received and len(client.received[-1]) == len(good))
    # Even though there are more hanging endpoints than parallel requests.
    limit = monitor_poller.CONNECT_TIMEOUT
    assert time.monotonic() - started < limit
    waitFor(lambda: "samples_per_second" in client.received[-1]["good0"])
    # Each round is published within its interval, so three of them can take a bit more or less than 1.5 seconds.
    rounds = len(client.received)
    started = time.monotonic()
    waitFor(lambda: len(client.received) >= rounds + 3)
    assert 1 < time.monotonic() - started < 2.1
    for values in client.received[-3:]:
        assert set(values) == {monitor.name for monitor in good}
        for entry in values.values():
            assert entry["samples_per_second"] == pytest.approx(100, rel=0.15)
    # Windows tries to connect to a closed port for about two seconds.
    waitFor(lambda: bad[-1].address in client.states[-1]["failed"])
    status = client.states[-1]
    assert (status["total"], status["answering"]) == (142, 60)
    assert status["failed"][bad[-1].address] == "unreachable"
    assert status["failed"][bad[-2].address] == "invalid"

    # The calls return immediately, although requests are running.
    before = time.monotonic()
    client.setParticipants({})
    client.stop()
    assert time.monotonic() - before < 0.1


def test_short_interruptions_are_bridged_and_long_ones_are_reported(poller, monkeypatch):
    monkeypatch.setattr(monitor_poller, "MIN_BRIDGE_TIME", 1.5)
    monkeypatch.setattr(monitor_poller, "ANSWER_TIMEOUT", 0.3)
    monitor, other = Monitor("a"), Monitor("b")
    client = connect(poller, [monitor, other])
    client.start()
    waitFor(lambda: client.received and len(client.received[-1]) == 2)
    monitor.mode = "hanging"
    count = len(client.received)
    wait(800)
    assert len(client.received) > count + 1
    assert all(set(values) == {"a", "b"} for values in client.received[count:])
    waitFor(lambda: set(client.received[-1]) == {"b"})
    assert client.states[-1] == {"total": 2, "answering": 1, "failed": {monitor.address: "timeout"}}
    # It is tried less and less often, and is back without a restart.
    monitor.mode = "good"
    waitFor(lambda: set(client.received[-1]) == {"a", "b"}, 9)
    assert client.states[-1]["failed"] == {}


def test_values_are_cleared_when_the_last_endpoint_is_gone(poller, monkeypatch):
    monkeypatch.setattr(monitor_poller, "MIN_BRIDGE_TIME", 0.6)
    monkeypatch.setattr(monitor_poller, "ANSWER_TIMEOUT", 0.3)
    monitor = Monitor("a")
    monitor.released.clear()
    client = connect(poller, [monitor])
    client.start()
    # Nothing is known yet while the first answer is on its way.
    waitFor(lambda: client.states)
    assert client.received == []
    monitor.released.set()
    waitFor(lambda: client.received and "a" in client.received[-1])
    monitor.mode = "hanging"
    waitFor(lambda: client.received[-1] == {})
    assert client.states[-1] == {"total": 1, "answering": 0, "failed": {monitor.address: "timeout"}}
    # The same if the participants leave.
    monitor.mode = "good"
    waitFor(lambda: "a" in client.received[-1], 9)
    client.setParticipants({})
    waitFor(lambda: client.received[-1] == {})
    client.stop()


def test_no_request_right_after_a_late_answer(poller):
    # The rate between two answers right after each other would be wrong.
    monitor = Monitor("a")
    client = connect(poller, [monitor], 0.4)
    client.start()
    waitFor(lambda: client.received and "samples_per_second" in client.received[-1]["a"])
    monitor.released.clear()
    count = len(monitor.requests)
    waitFor(lambda: len(monitor.requests) > count)
    wait(1000)
    monitor.released.set()
    count = len(client.received)
    wait(1000)
    gaps = [later - earlier for earlier, later in zip(monitor.answers, monitor.answers[1:])]
    assert max(gaps) > 0.9 and min(gaps) > 0.19
    for values in client.received[count:]:
        assert values["a"]["samples_per_second"] == pytest.approx(100, rel=0.15)


def test_two_clients_share_the_requests(poller):
    monitor = Monitor("a", "slow")
    clients = [connect(poller, [monitor], 1) for _ in range(2)]
    for client in clients:
        client.start()
    waitFor(lambda: all(len(client.received) >= 3 for client in clients))
    assert monitor.mostOpen == 1
    assert len(monitor.requests) <= 4

    clients[0].stop()
    count = [len(client.received) for client in clients]
    waitFor(lambda: len(clients[1].received) > count[1] + 1)
    assert len(clients[0].received) == count[0]
    clients[1].stop()
    wait(700)
    requests = len(monitor.requests)
    wait(1300)
    assert len(monitor.requests) == requests


def test_refreshing_publishes_the_last_values_at_once(poller):
    monitor = Monitor("a")
    client = connect(poller, [monitor], 60)
    client.start()
    waitFor(lambda: client.received)
    client.refresh()
    waitFor(lambda: len(client.received) == 2, 1)
    assert client.received[0] == client.received[1]
    assert len(monitor.requests) == 1
    client.stop()


def test_a_restart_does_not_count_the_time_in_between(poller):
    monitor = Monitor("a")
    client = connect(poller, [monitor])
    for _ in range(20):
        client.start()
        client.stop()
    client.start()
    waitFor(lambda: client.received)
    assert "samples_per_second" not in client.received[0]["a"]
    client.stop()


def test_quitting_the_application_waits_for_the_running_poller():
    # In a process of its own, because it ends the application.
    monitor = Monitor("a", "hanging")
    script = f"""
import sys
sys.path[:0] = {sys.path!r}
from PySide6.QtCore import QCoreApplication, QTimer
from models.monitor_poller import MonitorClient, MonitorPoller
app = QCoreApplication([])
client = MonitorClient(lambda entries, participants: entries)
client.setParticipants({{"a": ({monitor.address!r},)}})
client.start()
QTimer.singleShot(500, app.quit)
app.exec()
print("finished", not MonitorPoller.instance().pollingThread.is_alive())
"""
    result = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, timeout=20)
    assert monitor.requests
    assert "QThread" not in result.stderr
    assert (result.returncode, result.stdout.strip()) == (0, "finished True"), result.stderr


@pytest.mark.parametrize("form", ["0000", "0", "length", "end of connection"])
def test_answers_in_other_forms(poller, form):
    class OtherMonitor(Monitor):
        def answer(self, connection):
            body = b'{"participants": [{"guid": "a", "writers": [{"guid": "wa", "seq": 1}]}]}'
            if form in ("0000", "0"):
                # Cyclone DDS writes all sizes with four digits. The connection stays open,
                # so that only the last chunk ends the answer.
                data = b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n"
                data += b"".join(b"\r\n%04X\r\n%s" % (len(part), part) for part in (body[:20], body[20:]))
                data += b"\r\n%s\r\n\r\n" % form.encode()
                for i in range(0, len(data), 7):
                    connection.sendall(data[i:i + 7])
                    time.sleep(0.002)
            else:
                length = b"Content-Length: %d\r\n" % len(body) if form == "length" else b""
                connection.sendall(b"HTTP/1.1 200 OK\r\n" + length + b"\r\n" + body)
                if form == "end of connection":
                    connection.shutdown(socket.SHUT_WR)
            while connection.recv(1000):
                pass

    monitor = OtherMonitor("a")
    client = connect(poller, [monitor], 0.3)
    client.start()
    waitFor(lambda: len(client.received) == 2)
    assert client.received[-1]["a"]["seq"] == 1
    assert client.states[-1]["failed"] == {} and monitor.mostOpen == 1
    client.stop()


@pytest.mark.parametrize("answer", [b"HTTP/1.1 500 Error\r\nContent-Length: 2\r\n\r\n{}",
                                    b"HTTP/1.1 200 OK\r\nContent-Length: 90\r\n\r\n{", b"nonsense"])
def test_wrong_answers_are_invalid(poller, answer):
    class WrongMonitor(Monitor):
        def answer(self, connection):
            connection.sendall(answer)
            connection.shutdown(socket.SHUT_WR)
            while connection.recv(1000):
                pass

    monitor = WrongMonitor("a")
    client = connect(poller, [monitor])
    client.start()
    waitFor(lambda: client.states and client.states[-1]["failed"])
    assert client.states[-1]["failed"] == {monitor.address: "invalid"}
    client.stop()


def test_a_problem_does_not_stop_the_thread(poller):
    monitor = Monitor("a")
    client = connect(poller, [monitor])
    client.setProcess(lambda entries, participants: 1 / 0)
    client.start()
    poller.post(lambda: 1 / 0)
    waitFor(lambda: client.states and client.states[-1]["answering"] == 1)
    assert client.received == []
    client.setProcess(lambda entries, participants: len(entries))
    waitFor(lambda: client.received)
    assert client.received[-1] == 1
    client.stop()


@pytest.mark.skipif(not socket.has_ipv6, reason="No IPv6")
def test_monitors_with_ipv6(poller):
    monitor = Monitor("a")
    monitor.server.close()
    try:
        monitor.server = socket.create_server(("::1", 0), family=socket.AF_INET6)
    except OSError:
        pytest.skip("No IPv6")
    monitor.address = monitor.server.getsockname()[:2]
    threading.Thread(target=monitor.run, daemon=True).start()
    client = connect(poller, [monitor])
    client.start()
    waitFor(lambda: client.received and "a" in client.received[-1])
    client.stop()


def test_the_thread_does_not_know_objects_of_qt(poller):
    # It would delete them if it had the last reference, which can block the application.
    client = connect(poller, [Monitor("a")])
    client.start()
    waitFor(lambda: client.received)
    assert poller.clients and not any(isinstance(item, QObject) for item in [poller, *poller.clients])
    gone = weakref.ref(client)
    client.stop()
    del client
    gc.collect()
    assert gone() is None


def test_retries_become_rarer():
    delays = [MonitorPoller.retryDelay(failures) for failures in range(1, 10)]
    assert delays == [1, 2, 4, 8, 16, 32, 60, 60, 60]


def test_monitor_addresses(monkeypatch):
    def address(text):
        monkeypatch.setattr(monitor_poller, "getProperty", lambda participant, names: text)
        return getMonitorAddress(None)

    assert address("tcp/192.168.1.5:1234") == ("192.168.1.5", 1234)
    assert address("tcp6/[fe80::1]:4321") == ("fe80::1", 4321)
    assert address("Unknown") is None
    assert address("udp/1.2.3.4:5") is None
