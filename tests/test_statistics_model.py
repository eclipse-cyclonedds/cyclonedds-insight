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

from models import statistics_model
from models.statistics_model import VALUE_UNITS, PollingThread, StatisticsModel, StatisticsUnitModel


RED, BLUE = (255, 0, 0), (0, 0, 255)


def names(model):
    return [model.data(model.index(row, 0), StatisticsUnitModel.NameRole) for row in range(model.rowCount())]


def test_values_can_be_sorted_and_stay_sorted():
    unit = StatisticsUnitModel(PollingThread(), "sent_bytes")
    testers = [QAbstractItemModelTester(unit), QAbstractItemModelTester(unit.sorted)]
    colors = {"a": RED, "B": BLUE, "c": RED}
    unit.onAggregatedData("sent_bytes", {"a": 5, "B": 100, "c": 20}, colors)
    assert names(unit.sorted) == ["B", "c", "a"]

    resets = []
    unit.sorted.modelReset.connect(lambda: resets.append(True))
    unit.onAggregatedData("sent_bytes", {"a": 500, "B": 100, "c": 20}, colors)
    assert names(unit.sorted) == ["a", "B", "c"]
    # A reset would scroll the list back to its top.
    assert not resets

    unit.sorted.toggleSorting(True)
    assert names(unit.sorted) == ["c", "B", "a"]
    unit.sorted.toggleSorting(False)
    assert names(unit.sorted) == ["a", "B", "c"]
    unit.sorted.toggleSorting(False)
    assert names(unit.sorted) == ["c", "B", "a"]

    unit.onAggregatedData("sent_bytes", {"B": 1}, colors)
    assert names(unit.sorted) == ["B"]
    del testers


def test_only_the_first_item_clears_the_chart():
    unit = StatisticsUnitModel(PollingThread(), "sent_bytes")
    received = []
    unit.newData.connect(lambda name, value, r, g, b, clear: received.append((name, clear)))
    unit.clearStatistics()
    unit.onAggregatedData("sent_bytes", {"a": 1, "b": 2}, {"a": RED, "b": BLUE})
    unit.onAggregatedData("sent_bytes", {"a": 3}, {"a": RED})
    assert received == [("a", True), ("b", False), ("a", False)]


def test_item_hidden_before_its_first_value_stays_hidden():
    unit = StatisticsUnitModel(PollingThread(), "sent_bytes")
    unit.setItemVisible("a", False)
    unit.onAggregatedData("sent_bytes", {"a": 1}, {"a": RED})
    assert unit.data(unit.index(0, 0), unit.IsVisibleRole) is False


def test_models_can_be_destroyed():
    # Ends the process if the sorted model and its source are destroyed in the wrong order.
    for _ in range(5):
        StatisticsUnitModel(PollingThread(), "sent_bytes")
        gc.collect()


def test_items_are_hidden_in_one_chart_only():
    thread = PollingThread()
    sent, received = (StatisticsUnitModel(thread, name) for name in ("sent_bytes", "received_bytes"))
    for unit in (sent, received):
        unit.onAggregatedData(unit.prop, {"a": 1, "b": 2}, {"a": RED, "b": BLUE})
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


def poll(monkeypatch, aggregateBy):
    """Polls one process twice within two seconds, in which it writes 50 samples."""
    responses = iter([response(100), response(150)])
    times = iter([10.0, 12.0])

    class Response:
        status_code = 200

        def raise_for_status(self):
            pass

        def json(self):
            return next(responses)

    monkeypatch.setattr(statistics_model.requests, "get", lambda *args, **kwargs: Response())
    monkeypatch.setattr(statistics_model.time, "monotonic", lambda: next(times))
    thread = PollingThread()
    thread.aggregateBy = aggregateBy
    thread.dgbPorts = {guid("1:1:1:1c1"): ("127.0.0.1", "1", "app", "host", 0)}
    result = {}
    thread.onData.connect(lambda name, values, colors: result.setdefault(name, []).append(values))
    thread.poll()
    thread.poll()
    assert list(result) == list(VALUE_UNITS)
    return result


def guid(text):
    return statistics_model.dds_utils.normalizeGuid(text)


def test_values_of_a_process(monkeypatch):
    result = poll(monkeypatch, "process")
    # The first sequence number is a total and not a rate.
    assert result.pop("samples_per_second") == [{}, {"app": 25.0}]
    assert {name: values[-1] for name, values in result.items()} == {
        "sent_bytes": {"app": 10}, "received_bytes": {"app": 70}, "unread_samples": {"app": 7},
        "time_throttled": {"app": 1.5}, "throttle_count": {"app": 2}, "discarded_bytes": {"app": 42},
        "rexmit_bytes": {"app": 1}, "rexmit_count": {"app": 5}, "rexmit_lost_count": {"app": 6},
        "n_acks_received": {"app": 3}, "n_nacks_received": {"app": 4}, "n_reliable_readers": {"app": 1}}


def test_values_by_topic_participant_and_writer(monkeypatch):
    result = poll(monkeypatch, "topic")
    assert result["samples_per_second"][-1] == {"A": 25.0, "B": 0.0}
    assert result["discarded_bytes"][-1] == {"B": 42}

    result = poll(monkeypatch, "participant")
    assert result["discarded_bytes"][-1] == {guid("1:1:1:1c1"): 42}

    result = poll(monkeypatch, "writer")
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


def test_charts_can_be_moved_hidden_and_restored():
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

    other = StatisticsModel()
    other.restoreCharts(model.chartOrder, model.hiddenChartNames)
    assert (other.chartOrder, other.hiddenChartNames) == (model.chartOrder, default[2])
    # Charts of another version are ignored, missing ones are added.
    other.restoreCharts(f"unknown,{default[5]},{default[5]}", "unknown")
    assert other.order == [default[5]] + default[:5] + default[6:]
    assert other.visibleChartCount == len(default)

    model.resetChartOrder()
    assert charts() == default
    model.setAllChartsVisible(False)
    assert model.visibleChartCount == 0
    del tester
