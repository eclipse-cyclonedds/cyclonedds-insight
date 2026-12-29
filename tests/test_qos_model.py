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
from cyclonedds.core import Policy, Qos
from cyclonedds.util import duration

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
