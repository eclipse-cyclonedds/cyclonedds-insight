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

import copy
import pytest
from cyclonedds.core import Policy, Qos
from cyclonedds.util import duration
from PySide6.QtTest import QAbstractItemModelTester

from models.listener.listener_model import ListenerModel
from models.listener.reader_group_model import ReaderGroupModel


@pytest.fixture
def models():
    readers = ListenerModel({})
    # Restarting a reader adds it again under the same ID, as the application does.
    readers.createEndpointSignal.connect(
        lambda id, domain, name, type, *_: readers.addReader(id, domain, name, type, None))
    groups = ReaderGroupModel(readers)
    tester = QAbstractItemModelTester(groups, QAbstractItemModelTester.FailureReportingMode.Fatal)
    for id, domain, name in (("a", 1, "Square"), ("b", 0, "Triangle"), ("c", 0, "circle"), ("d", 1, "Arm")):
        readers.addReader(id, domain, name, "demo::" + name, None)
    yield readers, groups
    del tester


def rows(groups):
    result = []
    for row in range(groups.rowCount()):
        index = groups.index(row, 0)
        result.append(groups.data(index, groups.ReaderIdRole) or groups.data(index, groups.DomainIdRole))
    return result


def value(groups, key, role):
    return groups.data(groups.index(rows(groups).index(key), 0), role)


def test_readers_are_grouped_by_domain_and_sorted_by_topic(models):
    readers, groups = models
    assert rows(groups) == [0, "c", "b", 1, "d", "a"]
    readers.deleteReader("c")
    readers.deleteReader("b")
    assert rows(groups) == [1, "d", "a"]
    readers.deleteAllReaders()
    assert rows(groups) == []


def test_collapsed_group_stays_collapsed_for_new_readers(models):
    readers, groups = models
    groups.toggleGroup(0)
    readers.addReader("e", 0, "Line", "demo::Line", None)
    assert rows(groups) == [0, 1, "d", "a"]
    groups.toggleGroup(0)
    assert rows(groups) == [0, "c", "e", "b", 1, "d", "a"]


def test_search_opens_collapsed_groups_until_it_is_removed(models):
    _, groups = models
    groups.toggleGroup(0)
    groups.setSearchText(" CIRC ")
    assert rows(groups) == [0, "c"]
    groups.toggleGroup(0)
    assert rows(groups) == [0]
    groups.setSearchText("")
    assert rows(groups) == [0, 1, "d", "a"]


def test_domain_actions_affect_only_their_domain(models):
    readers, groups = models
    visibility = []
    readers.visibilityChanged.connect(lambda ids, shown: visibility.append((sorted(ids), shown)))

    readers.setDomainStopped(0, True)
    assert value(groups, 0, groups.StoppedRole) and value(groups, "b", groups.StoppedRole)
    assert not value(groups, 1, groups.StoppedRole) and not readers.allStopped
    readers.setDomainStopped(1, True)
    assert readers.allStopped

    readers.setChecked("c", False)
    assert not value(groups, 0, groups.IsCheckedRole)
    readers.setDomainChecked(0, False)
    readers.setDomainChecked(0, False)
    readers.setAllChecked(True)
    assert visibility == [(["c"], False), (["b"], False), (["b", "c"], True)]


def test_details_come_from_the_reader_qos(models):
    readers, groups = models
    qos = {"topic_qos": Qos(Policy.Durability.Volatile, Policy.History.KeepAll).asdict(),
           "subscriber_qos": Qos(Policy.Partition(["left", "right"])).asdict(),
           "endpoint_qos": Qos(Policy.Reliability.Reliable(duration(seconds=1)),
                               Policy.History.KeepLast(5)).asdict()}
    stored = copy.deepcopy(qos)
    readers.addReader("q", 1, "Zone", "demo::Zone", qos)
    text = value(groups, "q", groups.QosRole)
    assert len(text.splitlines()) == 4
    for policy in ("Durability.Volatile", "'left', 'right'", "Reliability.Reliable", "KeepLast(depth=5)"):
        assert policy in text
    assert value(groups, "q", groups.QosRole) == text
    assert readers.readers["q"].qos == stored
    assert value(groups, "a", groups.QosRole) == ""

    groups.toggleDetails("q")
    assert value(groups, "q", groups.ExpandedRole) and not value(groups, "a", groups.ExpandedRole)
    readers.deleteReader("q")
    readers.addReader("q", 1, "Zone", "demo::Zone", qos)
    assert not value(groups, "q", groups.ExpandedRole)


def test_restarted_reader_stays_hidden(models):
    readers, groups = models
    readers.setChecked("a", False)
    readers.stopReader("a")
    readers.startReader("a")
    assert not value(groups, "a", groups.StoppedRole)
    assert not value(groups, "a", groups.IsCheckedRole)


def test_renamed_reader_moves_to_its_new_position(models):
    readers, groups = models
    readers.addReader("a", 0, "Aaa", "demo::Aaa", None)
    assert rows(groups) == [0, "a", "c", "b", 1, "d"]
