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
from pathlib import Path

from PySide6.QtTest import QAbstractItemModelTester

from dds_access.dds_utils import normalizeGuid
from models.monitor_poller import parseResponse
from models.statistics_model import StatisticsHistory, StatisticsModel, StatisticsUnitModel, VALUE_UNITS, aggregate


RED, BLUE = (255, 0, 0), (0, 0, 255)


def names(model):
    return [model.data(model.index(row, 0), StatisticsUnitModel.NameRole) for row in range(model.rowCount())]


def test_values_can_be_sorted_and_stay_sorted():
    unit = StatisticsUnitModel("sent_bytes")
    testers = [QAbstractItemModelTester(unit), QAbstractItemModelTester(unit.sorted)]
    colors = {"a": RED, "B": BLUE, "c": RED}
    unit.onAggregatedData({"a": 5, "B": 100, "c": 20}, colors)
    assert names(unit.sorted) == ["B", "c", "a"]

    resets = []
    unit.sorted.modelReset.connect(lambda: resets.append(True))
    unit.onAggregatedData({"a": 500, "B": 100, "c": 20}, colors)
    assert names(unit.sorted) == ["a", "B", "c"]
    # A reset would scroll the list back to its top.
    assert not resets

    unit.sorted.toggleSorting(True)
    assert names(unit.sorted) == ["c", "B", "a"]
    unit.sorted.toggleSorting(False)
    assert names(unit.sorted) == ["a", "B", "c"]
    unit.sorted.toggleSorting(False)
    assert names(unit.sorted) == ["c", "B", "a"]

    unit.onAggregatedData({"B": 1}, colors)
    assert names(unit.sorted) == ["B"]
    del testers


def test_item_hidden_before_its_first_value_stays_hidden():
    unit = StatisticsUnitModel("sent_bytes")
    unit.setItemVisible("a", False)
    unit.onAggregatedData({"a": 1}, {"a": RED})
    assert unit.data(unit.index(0, 0), unit.IsVisibleRole) is False


def test_models_can_be_destroyed():
    # Ends the process if the sorted model and its source are destroyed in the wrong order.
    for _ in range(5):
        StatisticsUnitModel("sent_bytes")
        gc.collect()


def test_items_are_hidden_in_one_chart_only():
    sent, received = (StatisticsUnitModel(name) for name in ("sent_bytes", "received_bytes"))
    for unit in (sent, received):
        unit.onAggregatedData({"a": 1, "b": 2}, {"a": RED, "b": BLUE})
    sent.setItemVisible("a", False)
    assert not sent.isItemVisible("a") and sent.isItemVisible("b")
    assert received.isItemVisible("a") and received.allVisible

    sent.setAllVisible(False)
    assert not sent.isItemVisible("b")
    assert received.allVisible
    sent.setAllVisible(True)
    assert sent.allVisible


def response(seq):
    return {
        "participants": [{
            "guid": "1:1:1:1c1",
            "writers": [{"guid": "1:1:1:103", "topic": "A", "seq": seq, "sent_bytes": 10, "rexmit_bytes": 1,
                         "throttle_count": 2, "time_throttled": 1500000,
                         "heartbeat": {"n_reliable_readers": 1},
                         "ack": {"n_acks_received": 3, "n_nacks_received": 4, "rexmit_count": 5, "rexmit_lost_count": 6}},
                        {"guid": "1:1:1:203", "topic": "B", "seq": 7, "sent_bytes": 0, "rexmit_bytes": 0}],
            "readers": [{"guid": "1:1:1:304", "topic": "B", "received_bytes": 70,
                         "rhc": {"present": True, "n_vsamples": 9, "n_vread": 2}},
                        {"guid": "1:1:1:404", "topic": "C", "received_bytes": 0, "rhc": {"present": False}}]}],
        "proxy_participants": [{
            "guid": "2:2:2:1c1",
            "proxy_writers": [{"guid": "2:2:2:103", "topic": "B", "local_readers": [{"guid": "1:1:1:304"}],
                               "discarded_sample_bytes": 30, "discarded_fragment_bytes": 12}]}]
    }


def poll(aggregateBy):
    """The values after two answers within two seconds, in which 50 samples were written."""
    participants = {guid("1:1:1:1c1"): (("127.0.0.1", 1), "app", "host", 0)}
    first = parseResponse(response(100), 10.0)
    second = parseResponse(response(150), 12.0, first, 10.0)
    result = {name: [] for name in VALUE_UNITS}
    for entries, _ in (first, second):
        for name, values in aggregate(entries, participants, aggregateBy).items():
            result[name].append(values)
    return result


def guid(text):
    return normalizeGuid(text)


def test_values_of_a_process():
    result = poll("process")
    # The first sequence number is a total and not a rate.
    assert result.pop("samples_per_second") == [{}, {"app": 25.0}]
    assert result.pop("sent_bytes_per_second") == [{}, {"app": 0.0}]
    assert result.pop("received_bytes_per_second") == [{}, {"app": 0.0}]
    assert {name: values[-1] for name, values in result.items()} == {
        "sent_bytes": {"app": 10}, "received_bytes": {"app": 70}, "unread_samples": {"app": 7},
        "time_throttled": {"app": 1.5}, "throttle_count": {"app": 2}, "discarded_bytes": {"app": 42},
        "rexmit_bytes": {"app": 1}, "rexmit_count": {"app": 5}, "rexmit_lost_count": {"app": 6},
        "n_acks_received": {"app": 3}, "n_nacks_received": {"app": 4}, "n_reliable_readers": {"app": 1}}


def test_bytes_per_second():
    participants = {guid("1:1:1:1c1"): (("127.0.0.1", 1), "app", "host", 0)}
    first, later = response(100), response(150)
    for participant in later["participants"]:
        participant["writers"][0]["sent_bytes"] += 3000
        participant["readers"][0]["received_bytes"] += 500
    entries, _ = parseResponse(later, 12.0, parseResponse(first, 10.0), 10.0)
    values = aggregate(entries, participants, "process")
    assert values["sent_bytes_per_second"] == {"app": 1500.0}
    assert values["received_bytes_per_second"] == {"app": 250.0}


def test_values_by_topic_participant_and_writer():
    result = poll("topic")
    assert result["samples_per_second"][-1] == {"A": 25.0, "B": 0.0}
    assert result["discarded_bytes"][-1] == {"B": 42}

    result = poll("participant")
    assert result["discarded_bytes"][-1] == {guid("1:1:1:1c1"): 42}

    result = poll("writer")
    # The values of readers are not added to any writer.
    assert result["received_bytes"][-1] == {guid("1:1:1:304"): 70, guid("1:1:1:404"): 0}
    assert result["unread_samples"][-1] == {guid("1:1:1:304"): 7}
    assert result["discarded_bytes"][-1] == {guid("2:2:2:103"): 42}


def test_every_chart_has_a_description_and_a_tip():
    root = Path(__file__).parent.parent / "src"
    view = (root / "views/statistics/StatisticsView.qml").read_text(encoding="utf-8")
    catalogs = [path.read_text(encoding="utf-8") for path in (root / "translations").glob("*.ts")]
    assert len(catalogs) == 6
    for name in VALUE_UNITS:
        for text in (f"statistics.description.{name}", f"statistics.tip.{name}"):
            assert f'"{name}": qsTrId("{text}")' in view
            assert all(f'<message id="{text}">' in catalog for catalog in catalogs)


def test_charts_can_be_moved_and_hidden():
    model = StatisticsModel()
    tester = QAbstractItemModelTester(model)
    default = list(VALUE_UNITS)

    def charts():
        return [model.data(model.index(row, 0), model.NameRole) for row in range(model.rowCount())]

    model.moveChart(default[0], default[3])
    assert charts() == default[1:4] + default[:1] + default[4:]
    model.moveChart(default[-1], default[1])
    assert charts()[0] == default[-1]
    model.setChartVisible(default[2], False)
    assert model.visibleChartCount == len(default) - 1
    assert model.data(model.index(charts().index(default[2]), 0), model.ChartVisibleRole) is False

    model.resetChartOrder()
    assert charts() == default
    model.setAllChartsVisible(False)
    assert model.visibleChartCount == 0
    del tester


def test_endpoints_of_participants_and_missing_ones():
    from types import SimpleNamespace

    from cyclonedds.core import Policy, Qos

    def participant(key, address, name):
        return SimpleNamespace(key=key, qos=Qos(Policy.Property("__DebugMonitor", address), Policy.Property("__Pid", "7"),
                                                Policy.Property("__ProcessName", name), Policy.Property("__Hostname", "host")))

    model = StatisticsModel()
    model.new_participant_slot(5, participant("a", "tcp/10.0.0.1:80", "app"))
    model.new_participant_slot(5, participant("b", "tcp6/[::1]:81", "other"))
    model.new_participant_slot(5, SimpleNamespace(key="c", qos=Qos()))
    assert model.client.participants == {"a": (("10.0.0.1", 80), "app:7", "host", 5), "b": (("::1", 81), "other:7", "host", 5)}

    model._onStatus({"total": 2, "answering": 1, "failed": {("10.0.0.1", 80): "timeout"}})
    assert (model.endpointCount, model.answeringEndpointCount) == (2, 1)
    assert model.failedEndpoints == [{"process": "app:7", "host": "host", "address": "10.0.0.1:80", "error": "timeout"}]
    model.removed_participant_slot(5, "a")
    assert list(model.client.participants) == ["b"] and model.failedEndpoints == []


def test_history_drops_old_rounds_and_lines():
    history = StatisticsHistory()
    history.add(1000, {"a": 1.0, "gone": 9.0}, 0)
    history.add(2000, {"a": 2.0, "b": 5.5}, 0)
    history.add(3000, {"b": 6.0}, 0)
    assert history.points("a") == [(1000, 1), (2000, 2)]
    assert history.points("b") == [(2000, 5.5), (3000, 6)]
    # The last known value fills the gaps.
    assert history.csv() == "Timestamp,a,gone,b\n1000,1,9,\n2000,2,9,5.5\n3000,2,9,6\n"

    history.add(4000, {"a": 4.0}, 2000)
    assert list(history.lines) == ["a", "b"]
    assert history.highest == 6 # The 9 has left the chart.
    assert history.points("a") == [(2000, 2), (4000, 4)]
    history.add(5000, {"a": 5.0}, 3500)
    assert list(history.lines) == ["a"] and history.points("a") == [(4000, 4), (5000, 5)]


def test_history_keeps_peaks_of_a_long_line():
    history = StatisticsHistory()
    for i in range(1800):
        history.add(i, {"a": 100.0 if i == 777 else -50.0 if i == 1234 else float(i % 7)}, 0)
    points = history.points("a")
    assert len(points) <= 2 * history.MAX_BUCKETS + 1
    assert (777, 100) in points and (1234, -50) in points and points[-1] == (1799, 1799 % 7)
    assert points == sorted(points)
    # The same points are drawn after the next round, except in the last bucket.
    history.add(1800, {"a": 0.0}, 1)
    assert set(points[2:-3]) <= set(history.points("a"))
    assert history.csv().count("\n") == 1801


def test_empty_data_removes_the_current_values():
    model = StatisticsModel()
    model._onData((model.aggregateBy, {"sent_bytes": {"a": 5}}))
    unit = model.unitModels["sent_bytes"]
    assert unit.rowCount() == 1
    model._onData((model.aggregateBy, aggregate([], {}, model.aggregateBy)))
    # The history stays, only the values of now are gone.
    assert unit.rowCount() == 0 and unit.lineNames() == ["a"]


def test_clearing_keeps_the_lines_until_the_next_values():
    model = StatisticsUnitModel("sent_bytes")
    model.onAggregatedData({"a": 1}, {"a": (1, 2, 3)})
    model.clearStatistics()
    assert model.lineNames() == ["a"]
    assert model.csv().split("\n")[1].split(",")[0].isdigit() # whole milliseconds
    model.onAggregatedData({"b": 2}, {"b": (4, 5, 6)})
    assert model.lineNames() == ["b"] and model.lineColor("b").getRgb()[:3] == (4, 5, 6)
    assert model.highestValue == 2

    # Also without new values, which would keep the lines of the previous grouping.
    model.clearStatistics()
    model.onAggregatedData({}, {})
    assert model.lineNames() == [] and model.highestValue == 0
