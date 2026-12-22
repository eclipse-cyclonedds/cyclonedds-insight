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

from models.graph_model import GraphModel, addSpeeds
from models.monitor_poller import parseResponse


def test_speeds_are_requested_while_started_and_visible():
    model = GraphModel()
    calls = []
    model.monitorClient.start = lambda: calls.append("start")
    model.monitorClient.stop = lambda: calls.append("stop")
    model.setPaused(True)
    model.start()
    assert calls == ["stop", "stop"]
    model.setPaused(False)
    model.stop()
    assert calls[2:] == ["start", "stop"]


def test_speeds_are_added_up_for_processes_and_domains():
    class Model:
        speeds = {("host:a", 0): (10.0, 1.0), ("host:a", 5): (20.0, 2.0), ("host:b", 0): (5.0, 0.0)}

    assert GraphModel.nodeSpeeds(Model()) == {
        "host:a": {"sent": 30.0, "received": 3.0},
        "host:b": {"sent": 5.0, "received": 0.0},
        "Domain 0": {"sent": 15.0, "received": 1.0},
        "Domain 5": {"sent": 20.0, "received": 2.0},
    }


def test_first_total_of_a_process_is_not_a_speed():
    def response(**totals):
        return {"participants": [{"guid": "p", "writers": [{"guid": name, "sent_bytes": total}
                                                           for name, total in totals.items()]}]}

    participants = {"p": (("127.0.0.1", 1), "host:a", 0)}
    first = parseResponse(response(a=5000, b=900), 3.0)
    assert addSpeeds(first[0], participants) == {}
    # A writer that has been removed does not reduce the speed, a new one adds all its bytes.
    second = parseResponse(response(a=5300, c=60), 6.0, first, 3.0)
    assert addSpeeds(second[0], participants) == {("host:a", 0): (120.0, 0.0)}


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
