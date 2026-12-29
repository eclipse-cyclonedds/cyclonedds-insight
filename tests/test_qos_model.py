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
from cyclonedds.util import duration

from dds_access.datatypes.entity_type import EntityType
from dds_access.dds_data import DataEndpoint
from models.qos_model import QosModel

INFINITE = duration(infinite=True)


@pytest.fixture
def model():
    return QosModel()


def set_values(section, **values):
    for key, value in values.items():
        section.values.insert(key, value)


def test_defaults(model):
    participant, topic, group, endpoint = model.toQos()
    assert participant == Qos()
    assert group == Qos(Policy.PresentationAccessScope.Instance(coherent_access=False, ordered_access=False))
    for qos in (topic, endpoint):
        assert qos[Policy.Reliability] == Policy.Reliability.BestEffort
        assert qos[Policy.History] == Policy.History.KeepLast(1)
        assert qos[Policy.Deadline] == Policy.Deadline(INFINITE)
        assert qos[Policy.DurabilityService] == Policy.DurabilityService(0, Policy.History.KeepLast(1), -1, -1, -1)
        assert Policy.DataRepresentation not in qos
    assert endpoint[Policy.IgnoreLocal] == Policy.IgnoreLocal.Nothing
    assert Policy.Userdata not in endpoint and Policy.Topicdata not in topic


@pytest.mark.parametrize("values, policy", [
    # QML hands over durations as float.
    ({"Reliability_kind": "Reliable", "Reliability_max_blocking_time": 2e9}, Policy.Reliability.Reliable(2 * 10**9)),
    ({"Reliability_kind": "Reliable", "Reliability_max_blocking_time": -1}, Policy.Reliability.Reliable(INFINITE)),
    ({"History_kind": "KeepAll", "History_depth": 7}, Policy.History.KeepAll),
    ({"DataRepresentation_kind": "XCDR2"}, Policy.DataRepresentation(False, True)),
    ({"TypeConsistency_kind": "DisallowTypeCoercion", "TypeConsistency_force_type_validation": True},
     Policy.TypeConsistency.DisallowTypeCoercion(force_type_validation=True)),
    ({"DurabilityService_kind": "KeepAll", "DurabilityService_max_samples": 5},
     Policy.DurabilityService(0, Policy.History.KeepAll, 5, -1, -1)),
    ({"Userdata_data": "\u00e4"}, Policy.Userdata("\u00e4".encode("utf-8"))),
    ({"BinaryProperty_entries": [{"key": "a", "value": "b", "propagate": True}]}, Policy.BinaryProperty("a", b"b", True)),
])
def test_values_become_policies(model, values, policy):
    set_values(model.endpoint, **values)
    assert policy in model.endpoint.toQos().policies


def test_several_properties(model):
    entries = [("a", "1"), ("b", "2"), ("a", "3"), ("c", ""), ("", "4")]
    set_values(model.endpoint, Property_entries=[
        {"key": key, "value": value, "propagate": False} for key, value in entries])
    properties = [policy for policy in model.endpoint.toQos() if policy.__scope__.startswith("Property")]
    # The last one with the same key counts, and a property needs a key and a value.
    assert properties == [Policy.Property("a", "3", False), Policy.Property("b", "2", False)]


def test_sections_are_independent_and_reset_together(model):
    before = model.toQos()
    set_values(model.endpoint, Durability_kind="Persistent")
    set_values(model.group, Partition_partitions=["a", ""])
    _, topic, group, endpoint = model.toQos()
    assert topic == before[1]
    assert group[Policy.Partition] == Policy.Partition(["a", ""])
    assert endpoint[Policy.Durability] == Policy.Durability.Persistent
    model.reset()
    assert model.toQos() == before


def endpoints(entity_type, **qos):
    """Stands for the EndpointModel of the readers or writers of a topic."""
    model = QObject()
    model.endpoints = {key: DataEndpoint(SimpleNamespace(key=key, qos=Qos(*policies)), entity_type)
                       for key, policies in qos.items()}
    return model


def copy(model, target, writers=None, readers=None, key=""):
    model.setSources(endpoints(EntityType.WRITER, **(writers or {})), endpoints(EntityType.READER, **(readers or {})),
                     key, target.value)
    model.copyFrom(0)


WRITER_QOS = (
    Policy.Reliability.Reliable(1_500_000),
    Policy.Durability.TransientLocal,
    Policy.History.KeepAll,
    Policy.Ownership.Exclusive,
    Policy.OwnershipStrength(-3),
    Policy.DataRepresentation(use_cdrv0_representation=True, use_xcdrv2_representation=True),
    Policy.Liveliness.ManualByTopic(123_456_789_012_345_678),
    Policy.Lifespan(INFINITE),
    Policy.Deadline(1),
    Policy.DurabilityService(5, Policy.History.KeepLast(3), 4, 5, 6),
    Policy.Userdata(b"\xff\x00text"),
    Policy.Property("a", "1", True),
    Policy.Property("b", "2", True),
    Policy.BinaryProperty("a", b"\xff\x00", True),
    Policy.BinaryProperty("b", b"text", True),
    Policy.Partition(["a", "b*"]),
    Policy.PresentationAccessScope.Topic(coherent_access=True, ordered_access=False),
    Policy.Groupdata(b"group"),
)


def test_copied_qos_is_exact(model):
    copy(model, EntityType.WRITER, writers={"key": WRITER_QOS})
    assert model.source["key"] == "key" and model.source["isWriter"]
    assert model.source["summary"] == "Reliable, TransientLocal, a, b*"
    _, topic, group, endpoint = model.toQos()
    copied = group.policies + endpoint.policies
    assert [policy for policy in WRITER_QOS if policy not in copied] == []
    # Everything else is the default.
    default = QosModel().toQos()
    names = {policy.__scope__ for policy in WRITER_QOS}
    assert [policy for policy in endpoint if policy.__scope__ not in names] \
        == [policy for policy in default[3] if policy.__scope__ not in names]
    assert topic == default[1]


def test_copied_policy_can_be_changed(model):
    copy(model, EntityType.WRITER, writers={"key": WRITER_QOS})
    set_values(model.endpoint, Userdata_data="new", Reliability_kind="BestEffort")
    endpoint = model.toQos()[3]
    assert endpoint[Policy.Userdata] == Policy.Userdata(b"new")
    assert endpoint[Policy.Reliability] == Policy.Reliability.BestEffort
    assert endpoint[Policy.Deadline] == Policy.Deadline(1)


def test_added_property_keeps_the_copied_ones_exact(model):
    copy(model, EntityType.WRITER, writers={"key": WRITER_QOS})
    entries = model.endpoint.policyEntries("BinaryProperty")
    entries[1]["value"] = "changed"
    set_values(model.endpoint, BinaryProperty_entries=entries + [{"key": "c", "value": "new", "propagate": False}])
    properties = [policy for policy in model.toQos()[3] if policy.__scope__.startswith("BinaryProperty")]
    assert properties == [Policy.BinaryProperty("a", b"\xff\x00", True), Policy.BinaryProperty("b", b"changed", True),
                          Policy.BinaryProperty("c", b"new", False)]


def test_reader_takes_only_policies_of_readers(model):
    copy(model, EntityType.READER, writers={"key": WRITER_QOS})
    endpoint, default = model.toQos()[3], QosModel().toQos()[3]
    assert endpoint[Policy.Durability] == Policy.Durability.TransientLocal
    for policy in (Policy.Lifespan, Policy.OwnershipStrength, Policy.DurabilityService):
        assert endpoint[policy] == default[policy]


def test_reset_forgets_the_copy(model):
    copy(model, EntityType.READER, readers={"key": [Policy.Deadline(1)]})
    model.reset()
    assert model.source == {}
    assert model.toQos() == QosModel().toQos()


def test_next_dialog_forgets_only_a_copy(model):
    set_values(model.endpoint, Durability_kind="Persistent")
    model.clearSources()
    assert model.toQos()[3][Policy.Durability] == Policy.Durability.Persistent
    copy(model, EntityType.READER, readers={"key": [Policy.Deadline(1)]})
    model.clearSources()
    assert model.sources == [] and model.source == {}
    assert model.toQos() == QosModel().toQos()


def test_endpoints_with_the_same_qos_share_one_source(model):
    reliable, volatile = Policy.Reliability.Reliable(1), Policy.Durability.Volatile
    writers = {"w1": [reliable], "w2": [reliable, Policy.OwnershipStrength(3)], "w3": [volatile]}
    readers = {"r1": [reliable]}

    def sources(target, key=""):
        model.setSources(endpoints(EntityType.WRITER, **writers), endpoints(EntityType.READER, **readers),
                         key, target.value)
        return [(source["key"], source["others"]) for source in model.sources]

    # The strength is no policy of a reader, so it makes no difference for a new one.
    assert sources(EntityType.READER) == [("w1", 2), ("w3", 0)]
    assert sources(EntityType.WRITER) == [("w1", 1), ("w2", 0), ("w3", 0)]
    # The endpoint that the user clicked stands for all with its QoS.
    assert sources(EntityType.READER, "r1") == [("r1", 2), ("w3", 0)]


def test_offered_qos_is_only_used_on_request(model):
    model.setSources(endpoints(EntityType.WRITER, key=WRITER_QOS), endpoints(EntityType.READER), "", 4)
    assert model.toQos() == QosModel().toQos()
    model.copyFrom(1)
    model.copyFrom(-2)
    assert model.source == {} and model.sourceIndex == -1


def test_default_takes_the_copy_back(model):
    copy(model, EntityType.WRITER, writers={"key": WRITER_QOS})
    assert model.sourceIndex == 0
    model.copyFrom(-1)
    assert model.source == {} and model.sourceIndex == -1
    assert model.toQos() == QosModel().toQos()


def test_copy_keeps_the_topic(model):
    set_values(model.topic, Durability_kind="TransientLocal")
    copy(model, EntityType.WRITER, writers={"key": WRITER_QOS})
    assert model.toQos()[1][Policy.Durability] == Policy.Durability.TransientLocal
    model.copyFrom(-1)
    assert model.toQos()[1][Policy.Durability] == Policy.Durability.TransientLocal


def test_similar_sources_can_be_told_apart(model):
    reliable = Policy.Reliability.Reliable(1)
    model.setSources(endpoints(EntityType.WRITER,
                               a=[reliable, Policy.Deadline(100_000_000), Policy.LatencyBudget(5)],
                               b=[reliable, Policy.Deadline(INFINITE), Policy.LatencyBudget(5)],
                               c=[Policy.Durability.Volatile]),
                     endpoints(EntityType.READER), "", EntityType.WRITER.value)
    assert [source["differences"] for source in model.sources] == ["Deadline: 100 ms", "Deadline: infinite", ""]


def test_key_tells_sources_apart_that_differ_in_long_data(model):
    data = b"x" * 100
    model.setSources(endpoints(EntityType.WRITER, a=[Policy.Userdata(data + b"1")], b=[Policy.Userdata(data + b"2")]),
                     endpoints(EntityType.READER), "", EntityType.WRITER.value)
    assert [source["differences"] for source in model.sources] == ["a", "b"]
