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

"""The QoS policies that the create dialog edits."""

from dataclasses import fields
from inspect import isclass

from PySide6.QtCore import QObject, Property, Slot
from PySide6.QtQml import QJSValue, QQmlPropertyMap
from cyclonedds.core import Policy, Qos

from models.endpoint_compare_model import DURATION_FIELDS, INFINITE

# Policies and fields are named as in the Python API. Durations are in nanoseconds, -1 is infinite.
_COMMON_DEFAULTS = {
    "Reliability": {"kind": "BestEffort", "max_blocking_time": 100_000_000},
    "Durability": {"kind": "Volatile"},
    "Ownership": {"kind": "Shared"},
    "DataRepresentation": {"kind": "Default"},
    "History": {"kind": "KeepLast", "depth": 1},
    "DestinationOrder": {"kind": "ByReceptionTimestamp"},
    "Liveliness": {"kind": "Automatic", "lease_duration": -1},
    "Lifespan": {"lifespan": -1},
    "Deadline": {"deadline": -1},
    "LatencyBudget": {"budget": 0},
    "TransportPriority": {"priority": 0},
    "ResourceLimits": {"max_samples": -1, "max_instances": -1, "max_samples_per_instance": -1},
    "DurabilityService": {"cleanup_delay": 0, "kind": "KeepLast", "depth": 1,
                          "max_samples": -1, "max_instances": -1, "max_samples_per_instance": -1},
}

ENDPOINT_DEFAULTS = _COMMON_DEFAULTS | {
    "TypeConsistency": {"kind": "AllowTypeCoercion", "ignore_sequence_bounds": True,
                        "ignore_string_bounds": True, "ignore_member_names": False,
                        "prevent_type_widening": False, "force_type_validation": False},
    "OwnershipStrength": {"strength": 0},
    "WriterDataLifecycle": {"autodispose": True},
    "ReaderDataLifecycle": {"autopurge_nowriter_samples_delay": -1,
                            "autopurge_disposed_samples_delay": -1},
    "TimeBasedFilter": {"filter_time": 0},
    "IgnoreLocal": {"kind": "Nothing"},
    "Userdata": {"data": ""},
    "EntityName": {"name": ""},
    "Property": {"entries": []},
    "BinaryProperty": {"entries": []},
}

# An endpoint can have several of these, each with its own key. The entries have the fields
# key, value and propagate.
REPEATED_POLICIES = {"Property", "BinaryProperty"}

# The QoS of the publisher or subscriber
GROUP_DEFAULTS = {
    "Partition": {"partitions": []},
    "PresentationAccessScope": {"kind": "Instance", "coherent_access": False, "ordered_access": False},
    "Groupdata": {"data": ""},
}

TOPIC_DEFAULTS = _COMMON_DEFAULTS | {"Topicdata": {"data": ""}}

# DataRepresentation has two flags, which the dialog shows as one selection.
REPRESENTATIONS = {"XCDR1": (True, False), "XCDR2": (False, True), "XCDR1 + XCDR2": (True, True)}


def create_policy(name: str, values: dict):
    """Returns the policy with these values, or None if they stand for a policy that is not set."""
    values = dict(values)
    for field in DURATION_FIELDS & values.keys():
        # QML hands over large numbers as float.
        values[field] = int(values[field]) if values[field] >= 0 else INFINITE

    policy = getattr(Policy, name)
    if name == "DataRepresentation":
        if values["kind"] not in REPRESENTATIONS:
            return None
        xcdr1, xcdr2 = REPRESENTATIONS[values["kind"]]
        return policy(use_cdrv0_representation=xcdr1, use_xcdrv2_representation=xcdr2)
    if name == "DurabilityService":
        values["history"] = create_policy("History", {"kind": values.pop("kind"), "depth": values.pop("depth")})
        return policy(**values)
    if any(values.get(field) in ("", []) for field in ("data", "name", "key", "value", "partitions")):
        return None
    if name in ("Userdata", "Topicdata", "Groupdata"):
        return policy(data=values["data"].encode("utf-8"))
    if name == "BinaryProperty":
        values["value"] = values["value"].encode("utf-8")
    if "kind" in values:
        policy = getattr(policy, values["kind"])
        if not isclass(policy):
            return policy
        # Some fields only belong to one kind, for example the depth to KeepLast.
        values = {field.name: values[field.name] for field in fields(policy)}
    return policy(**values)


class QosSection(QObject):
    """The policies of one entity. QML reads and writes values["<policy>_<field>"]."""

    def __init__(self, defaults: dict, parent=None):
        super().__init__(parent)
        self._policies = defaults
        self._defaults = {f"{policy}_{field}": value
                          for policy, content in defaults.items() for field, value in content.items()}
        self._values = QQmlPropertyMap.create(self)
        self.reset()

    @Property(QObject, constant=True)
    def values(self):
        return self._values

    @Property("QVariantMap", constant=True)
    def defaults(self):
        return self._defaults

    def reset(self):
        for key, value in self._defaults.items():
            self._values.insert(key, value)

    def policyValues(self, policy: str) -> dict:
        result = {}
        for field in self._policies[policy]:
            value = self._values.value(f"{policy}_{field}")
            result[field] = value.toVariant() if isinstance(value, QJSValue) else value
        return result

    def policyEntries(self, policy: str) -> list:
        """Returns the values of each policy with this name, which are several for properties."""
        values = self.policyValues(policy)
        return values["entries"] if policy in REPEATED_POLICIES else [values]

    def toQos(self) -> Qos:
        policies = (create_policy(name, values) for name in self._policies for values in self.policyEntries(name))
        # Of several properties with the same key, the last one counts.
        return Qos(*{policy.__scope__: policy for policy in policies if policy is not None}.values())


class QosModel(QObject):
    """The QoS of a new reader or writer, its subscriber or publisher and its topic."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._endpoint = QosSection(ENDPOINT_DEFAULTS, self)
        self._group = QosSection(GROUP_DEFAULTS, self)
        self._topic = QosSection(TOPIC_DEFAULTS, self)

    @Property(QObject, constant=True)
    def endpoint(self):
        return self._endpoint

    @Property(QObject, constant=True)
    def group(self):
        return self._group

    @Property(QObject, constant=True)
    def topic(self):
        return self._topic

    @Slot()
    def reset(self):
        for section in (self._endpoint, self._group, self._topic):
            section.reset()

    def toQos(self) -> tuple:
        """Returns the QoS of the participant, the topic, the publisher or subscriber and the endpoint."""
        return Qos(), self._topic.toQos(), self._group.toQos(), self._endpoint.toQos()
