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
from cyclonedds.core import Policy, Qos

from dds_access.dds_qos import dds_qos_policy_id, qos_match

Scope = Policy.PresentationAccessScope
PRESENTATION = dds_qos_policy_id.DDS_PRESENTATION_QOS_POLICY_ID
LIVELINESS = dds_qos_policy_id.DDS_LIVELINESS_QOS_POLICY_ID
LATENCY = dds_qos_policy_id.DDS_LATENCYBUDGET_QOS_POLICY_ID


@pytest.mark.parametrize("requested, offered, mismatches", [
    (Scope.Group(False, False), Scope.Topic(False, False), [PRESENTATION]),
    (Scope.Topic(False, False), Scope.Instance(False, False), [PRESENTATION]),
    (Scope.Topic(False, False), Scope.Group(False, False), []),
    (Scope.Topic(True, False), Scope.Topic(False, False), [PRESENTATION]),
    (Policy.Liveliness.ManualByTopic(100), Policy.Liveliness.Automatic(100), [LIVELINESS]),
    (Policy.Liveliness.Automatic(100), Policy.Liveliness.ManualByTopic(100), []),
    # Zero is a value like any other.
    (Policy.LatencyBudget(0), Policy.LatencyBudget(10), [LATENCY]),
])
def test_requested_and_offered_qos(requested, offered, mismatches):
    reader, writer = (SimpleNamespace(topic_name="Square", type_name="ShapeType", qos=Qos(policy))
                      for policy in (requested, offered))
    assert qos_match(reader, writer) == mismatches
