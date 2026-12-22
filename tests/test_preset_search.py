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

import pytest
from PySide6.QtCore import QObject, Signal, Slot

from models.tester_model import SequenceItem, TesterModel


class Repository(QObject):
    newWriterSignal = Signal(str, int, str, str, object)
    endpointFailed = Signal(str, str)

    @Slot(str, int, str, str, int, str, object, object)
    def createEndpointFromTester(self, *args):
        pass


@pytest.fixture
def tester():
    model = TesterModel({}, None, Repository())
    for name in ("Square red", "Circle", "Red triangle", "Straße"):
        add(model, name)
    return model


def add(tester, name):
    tester.beginResetModel()
    tester.items[name] = SequenceItem(name, "", tester)
    tester.endResetModel()


def names(tester):
    search = tester.presetSearch
    return [search.index(row, 0).data(tester.NameRole) for row in range(search.rowCount())]


@pytest.mark.parametrize("text, expected", [
    ("", ["Square red", "Circle", "Red triangle", "Straße"]),
    ("   ", ["Square red", "Circle", "Red triangle", "Straße"]),
    ("RED", ["Square red", "Red triangle"]),
    ("tri red", ["Red triangle"]),
    (" red  squ ", ["Square red"]),
    ("STRASSE", ["Straße"]),
    (".*", []),
])
def test_search_finds_all_words_in_any_order(tester, text, expected):
    tester.presetSearch.searchText = text
    assert names(tester) == expected


def test_search_maps_to_the_visible_presets_and_does_not_change_them(tester):
    tester.setPresetHidden(0, True)
    visible, search = tester.visiblePresets, tester.presetSearch
    search.searchText = "red"

    assert names(tester) == ["Red triangle"]
    assert visible.rowCount() == 3
    assert search.sourceRow(0) == 1
    assert visible.sourceRow(search.sourceRow(0)) == 2
    assert search.visibleRow(1) == 0
    assert search.visibleRow(0) == -1

    visible.showHidden = True
    assert names(tester) == ["Square red", "Red triangle"]


def test_search_follows_changes_of_the_presets(tester):
    tester.presetSearch.searchText = "red"
    tester.setPresetName(1, "Circle red")
    assert names(tester) == ["Square red", "Circle red", "Red triangle"]
    tester.setPresetName(0, "Square blue")
    assert names(tester) == ["Circle red", "Red triangle"]
    tester.deleteWriter(1)
    assert names(tester) == ["Red triangle"]
    add(tester, "Another red")
    assert names(tester) == ["Red triangle", "Another red"]
    tester.deleteAllWriters()
    assert names(tester) == []


def test_rows_are_up_to_date_after_every_change_of_the_presets(tester):
    items = tester.items
    steps = [lambda: items.pop("Circle"), lambda: items.update(b=2), lambda: items.__setitem__("c", 3),
             lambda: items.__delitem__("b")]
    for step in steps:
        items.atRow(0)
        step()
        assert [items.atRow(row) for row in range(len(items))] == list(items.values())
