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

from PySide6.QtTest import QAbstractItemModelTester

from models.statistics_model import PollingThread, StatisticsUnitModel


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
