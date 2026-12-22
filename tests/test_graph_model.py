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

from models import graph_model
from models.graph_model import GraphModel, GraphStatisticThread


def test_paused_graph_does_not_poll():
    thread = GraphStatisticThread()
    thread.pollIntervalSeconds = 0
    polls = []
    thread.pollData = lambda: polls.append(1)
    thread.paused = True
    thread.start()
    thread.msleep(300)
    assert polls == []
    thread.paused = False
    thread.msleep(300)
    thread.stop()
    assert thread.wait(2000)
    assert polls


def test_speeds_are_added_up_for_processes_and_domains():
    class Model:
        speeds = {("host:a", 0): (10.0, 1.0), ("host:a", 5): (20.0, 2.0), ("host:b", 0): (5.0, 0.0)}

    assert GraphModel.nodeSpeeds(Model()) == {
        "host:a": {"sent": 30.0, "received": 3.0},
        "host:b": {"sent": 5.0, "received": 0.0},
        "Domain 0": {"sent": 15.0, "received": 1.0},
        "Domain 5": {"sent": 20.0, "received": 2.0},
    }


def test_first_poll_of_a_process_is_not_a_speed(monkeypatch):
    class Response:
        def __init__(self, total):
            self.total = total

        def raise_for_status(self):
            pass

        def json(self):
            return {"participants": [{"guid": "p", "writers": [{"sent_bytes": self.total}], "readers": []}]}

    now = [0.0]
    totals = iter([5000, 5300])
    monkeypatch.setattr(graph_model.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(graph_model.dds_utils, "normalizeGuid", lambda guid: guid)
    monkeypatch.setattr(graph_model.requests, "get", lambda *args, **kwargs: Response(next(totals)))
    thread = GraphStatisticThread()
    thread.running = True
    speeds = []
    thread.onData.connect(lambda *data: speeds.append(data))
    thread.pollData()
    thread.dgbPorts = {"p": ("127.0.0.1", "1", "host:a", 0)}
    for now[0] in (3.0, 6.0):
        thread.pollData()
    assert speeds == [(0, "host:a", "sent", 100.0)]


def test_nodes_are_sorted_by_speed_and_unknown_ones_are_last():
    class Model:
        nodeStatistics = {"host:a": (1, 1, 1), "host:b": (9, 9, 9), "host:c": (1, 1, 1)}

        def nodeSpeeds(self):
            return {"host:a": {"sent": 5.0, "received": 0.0}, "host:c": {"sent": 70.0, "received": 0.0}}

    def keys(metric):
        return [row["key"] for row in GraphModel.nodeStatisticsRows(Model(), metric)]

    assert keys(4) == ["host:c", "host:a", "host:b"]
    assert keys(5) == ["host:a", "host:c", "host:b"]
    assert keys(3) == ["host:b", "host:a", "host:c"]
