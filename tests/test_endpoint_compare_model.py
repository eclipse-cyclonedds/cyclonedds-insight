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

from types import SimpleNamespace

import pytest
from PySide6.QtCore import QObject
from cyclonedds.core import Policy, Qos

from dds_access.datatypes.entity_type import EntityType
from dds_access.dds_data import DataEndpoint
from models.endpoint_compare_model import EndpointCompareModel, compare_endpoints, format_duration

P = Policy.PresentationAccessScope


def endpoint(kind, *policies, key="k", topic="Square", type_name="ShapeType", type_id=None):
    return DataEndpoint(SimpleNamespace(key=key, topic_name=topic, type_name=type_name,
                                        type_id=type_id, qos=Qos(*policies)), kind)


def writer(*policies, **options):
    return endpoint(EntityType.WRITER, *policies, **options)


def reader(*policies, **options):
    return endpoint(EntityType.READER, *policies, **options)


def rows(result):
    return {row["name"]: row for row in result["rows"]}


def test_matching_endpoints_have_no_differences():
    result = compare_endpoints(0, writer(Policy.Reliability.Reliable(100)), 0, reader(Policy.Reliability.Reliable(100)))
    assert result["writerAndReader"]
    assert result["conflicts"] == []
    assert result["differences"] == 0


@pytest.mark.parametrize("offered, requested, policy", [
    (Policy.Reliability.BestEffort, Policy.Reliability.Reliable(100), "Reliability"),
    (Policy.Durability.Volatile, Policy.Durability.TransientLocal, "Durability"),
    (Policy.Deadline(2000), Policy.Deadline(1000), "Deadline"),
    (Policy.LatencyBudget(10), Policy.LatencyBudget(0), "LatencyBudget"),
    (Policy.Ownership.Shared, Policy.Ownership.Exclusive, "Ownership"),
    (P.Instance(False, False), P.Topic(False, False), "PresentationAccessScope"),
    (P.Topic(False, False), P.Group(False, False), "PresentationAccessScope"),
    (Policy.Liveliness.Automatic(100), Policy.Liveliness.ManualByTopic(100), "Liveliness"),
    (Policy.Liveliness.Automatic(200), Policy.Liveliness.Automatic(100), "Liveliness"),
    (Policy.DestinationOrder.ByReceptionTimestamp, Policy.DestinationOrder.BySourceTimestamp, "DestinationOrder"),
    (P.Topic(False, False), P.Topic(True, False), "PresentationAccessScope"),
])
def test_incompatible_qos_is_explained(offered, requested, policy):
    # The order in which they are given does not matter.
    for result in (compare_endpoints(0, writer(offered), 0, reader(requested)),
                   compare_endpoints(0, reader(requested), 0, writer(offered))):
        assert result["conflicts"] == [policy]
        # The cause is the first row.
        assert result["rows"][0]["conflict"] and result["rows"][0]["name"].startswith(policy)


@pytest.mark.parametrize("offered, requested", [
    (Policy.Reliability.Reliable(100), Policy.Reliability.BestEffort),
    (P.Group(True, True), P.Topic(False, False)),
    (Policy.Deadline(1000), Policy.Deadline(2000)),
])
def test_a_writer_may_offer_more_than_requested(offered, requested):
    result = compare_endpoints(0, writer(offered), 0, reader(requested))
    assert result["conflicts"] == []
    assert result["differences"] > 0


def test_topic_type_domain_and_partition_are_checked():
    result = compare_endpoints(1, writer(Policy.Partition(["left"]), topic="Sqare", type_name="A"),
                               2, reader(topic="Square", type_name="B"))
    assert result["conflicts"] == ["domain", "topic", "type", "Partition"]
    assert rows(result)["Partition"]["conflict"]


@pytest.mark.parametrize("name, writer_id, reader_id, conflicts, unclear", [
    ("ShapeType", b"1", b"1", [], False),
    ("ShapeType", b"1", b"2", [], True),
    ("Other", b"1", b"2", [], True),
    ("Other", b"1", None, ["type"], False),
    ("ShapeType", b"1", None, [], False),
])
def test_type_names_only_count_without_type_ids(name, writer_id, reader_id, conflicts, unclear):
    result = compare_endpoints(0, writer(type_id=writer_id and SimpleNamespace(value=writer_id)),
                               0, reader(type_name=name, type_id=reader_id and SimpleNamespace(value=reader_id)))
    assert result["conflicts"] == conflicts
    assert result["typeUnclear"] == unclear


def test_partition_wildcards_match():
    result = compare_endpoints(0, writer(Policy.Partition(["left"])), 0, reader(Policy.Partition(["le*"])))
    assert result["conflicts"] == []


def test_only_relevant_differences_are_listed():
    result = compare_endpoints(0, writer(Policy.Reliability.Reliable(100), Policy.DataRepresentation(True, False), key="w"),
                               0, reader(Policy.Reliability.BestEffort, Policy.DataRepresentation(True, True), key="r"))
    differences = {row["name"]: (row["a"], row["b"]) for row in result["rows"] if row["differs"]}
    # Neither the GUID nor the blocking time, which best effort does not have.
    assert differences == {"Reliability": ("Reliable", "BestEffort"),
                           "DataRepresentation": ("XCDR1", "XCDR1, XCDR2")}


def test_policies_of_one_kind_are_no_difference():
    result = compare_endpoints(0, writer(Policy.OwnershipStrength(3)), 0, reader())
    assert result["differences"] == 0
    # Between two writers it is one.
    result = compare_endpoints(0, writer(Policy.OwnershipStrength(3)), 0, writer(Policy.OwnershipStrength(4)))
    assert not result["writerAndReader"]
    assert result["differences"] == 1 and result["conflicts"] == []


def test_durations_are_readable():
    assert [format_duration(value) for value in (9223372036854775807, 1500000000, 100000000, 5000, 7, 0)] \
        == ["infinite", "1.5 s", "100 ms", "5 us", "7 ns", "0 ns"]


def test_endpoints_are_picked_across_topics():
    class Source(QObject):
        def __init__(self, domain_id, data):
            super().__init__()
            self.domain_id = domain_id
            self.endpoints = {data.endpoint.key: data}

    square, circle = Source(1, reader(key="r")), Source(1, writer(key="w", topic="Circle"))
    model = EndpointCompareModel()
    compared = []
    model.compared.connect(lambda: compared.append(model.result))

    model.start()
    model.pick(square, "gone")
    assert model.active and model.first == {}
    model.pick(square, "r")
    assert model.first["key"] == "r"
    model.pick(square, "r")
    assert model.active and model.first == {}

    model.pick(square, "r")
    model.pick(circle, "w")
    assert not model.active
    assert len(compared) == 1
    # The writer is on the left, although it was picked last.
    assert (compared[0]["a"]["key"], compared[0]["b"]["key"]) == ("w", "r")
