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

from dataclasses import asdict, fields
from inspect import isclass

from PySide6.QtCore import QObject, Property, Signal, Slot
from PySide6.QtQml import QJSValue, QQmlPropertyMap
from cyclonedds.core import Policy, Qos

from dds_access.datatypes.entity_type import EntityType
from dds_access.dds_utils import PIDS, getHostname, getProcessName, getProperty
from models.endpoint_compare_model import DURATION_FIELDS, INFINITE, policy_fields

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

# Policies which the dialog only offers for one kind of endpoint
READER_POLICIES = {"TypeConsistency", "ReaderDataLifecycle", "TimeBasedFilter"}
WRITER_POLICIES = {"Lifespan", "OwnershipStrength", "WriterDataLifecycle", "DurabilityService"}

# Number of values that tell similar endpoints apart
MAX_DIFFERENCES = 3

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


def policy_name(policy) -> str:
    # A property has its key in the scope: Property<key>
    return policy.__scope__.split("<")[0]


def read_policy(policy) -> dict:
    """Returns the values of a policy, the opposite of create_policy()."""
    name = policy_name(policy)
    if name == "DataRepresentation":
        flags = (policy.use_cdrv0_representation, policy.use_xcdrv2_representation)
        return {"kind": next((kind for kind, value in REPRESENTATIONS.items() if value == flags), "Default")}
    if name == "DurabilityService":
        values = {field.name: getattr(policy, field.name) for field in fields(policy)}
        values |= read_policy(values.pop("history"))
    else:
        values = asdict(policy)
        values.pop("__scope__", None)
        if "." in type(policy).__name__:
            values["kind"] = type(policy).__name__.split(".")[1]
    for field, value in values.items():
        if field in DURATION_FIELDS and value >= INFINITE:
            values[field] = -1
        elif isinstance(value, bytes):
            values[field] = value.decode("utf-8", errors="replace")
        elif isinstance(value, tuple):
            values[field] = list(value)
    return values


def describe_endpoint(data) -> dict:
    qos = data.endpoint.qos
    summary = [read_policy(qos[policy])["kind"] for policy in (Policy.Reliability, Policy.Durability)
               if policy in qos]
    if Policy.Partition in qos:
        summary += [name for name in qos[Policy.Partition].partitions if name]
    return {
        "key": str(data.endpoint.key),
        "isWriter": data.isWriter(),
        "process": getProcessName(data.participant),
        "pid": getProperty(data.participant, PIDS),
        "host": getHostname(data.participant),
        "summary": ", ".join(summary),
        # What distinguishes it from the other endpoints, see add_differences()
        "differences": "",
        # Number of further endpoints with the same QoS
        "others": 0,
    }


def add_differences(sources: list):
    """Names the values in which sources differ that would otherwise look the same."""
    groups = {}
    for source in sources:
        description = source["description"]
        look = tuple(description[key] for key in ("isWriter", "process", "pid", "host", "summary"))
        groups.setdefault(look, []).append(source)
    for group in groups.values():
        if len(group) == 1:
            continue
        values = [policy_fields(Qos(*source["policies"]).asdict()) for source in group]
        names = [name for name in sorted(set().union(*values)) if len({value.get(name) for value in values}) > 1]
        texts = [", ".join(f"{' '.join(filter(None, name))}: {shorten(value.get(name) or '-')}"
                           for name in names[:MAX_DIFFERENCES]) for value in values]
        for source, text in zip(group, texts):
            # The key is the last resort, for example for long data that only differs at its end.
            source["description"]["differences"] = text if texts.count(text) == 1 else source["description"]["key"]


def shorten(text: str) -> str:
    return text if len(text) <= 24 else text[:23] + "\u2026"


class QosSection(QObject):
    """The policies of one entity. QML reads and writes values["<policy>_<field>"]."""

    def __init__(self, defaults: dict, parent=None):
        super().__init__(parent)
        self._policies = defaults
        self._defaults = {f"{policy}_{field}": value
                          for policy, content in defaults.items() for field, value in content.items()}
        self._values = QQmlPropertyMap.create(self)
        self._copied = []
        self.reset()

    @Property(QObject, constant=True)
    def values(self):
        return self._values

    @Property("QVariantMap", constant=True)
    def defaults(self):
        return self._defaults

    def reset(self):
        self._copied = []
        for key, value in self._defaults.items():
            self._values.insert(key, value)

    def copyPolicy(self, policy):
        name = policy_name(policy)
        values = read_policy(policy)
        if name in REPEATED_POLICIES:
            self._values.insert(f"{name}_entries", self.policyEntries(name) + [values])
        else:
            for field, value in values.items():
                self._values.insert(f"{name}_{field}", value)
            values = self.policyValues(name)
        self._copied.append((name, values, policy))

    def _copiedPolicy(self, name: str, values: dict):
        """Returns the copied policy if the user has not changed its values.

        It is exact, also where the values are only an approximation, for example
        of data that is no text.
        """
        return next((policy for copied_name, copied_values, policy in self._copied
                     if copied_name == name and copied_values == values), None)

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
        policies = (self._copiedPolicy(name, values) or create_policy(name, values)
                    for name in self._policies for values in self.policyEntries(name))
        # Of several properties with the same key, the last one counts.
        return Qos(*{policy.__scope__: policy for policy in policies if policy is not None}.values())


class QosModel(QObject):
    """The QoS of a new reader or writer, its subscriber or publisher and its topic."""

    sourceChanged = Signal()
    sourcesChanged = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._endpoint = QosSection(ENDPOINT_DEFAULTS, self)
        self._group = QosSection(GROUP_DEFAULTS, self)
        self._topic = QosSection(TOPIC_DEFAULTS, self)
        self._sourceIndex = -1
        self._sources = []

    @Property(QObject, constant=True)
    def endpoint(self):
        return self._endpoint

    @Property(QObject, constant=True)
    def group(self):
        return self._group

    @Property(QObject, constant=True)
    def topic(self):
        return self._topic

    @Property("QVariantMap", notify=sourceChanged)
    def source(self):
        """The endpoint that the QoS was copied from, see describe_endpoint(), or empty."""
        return self._sources[self._sourceIndex]["description"] if self._sourceIndex >= 0 else {}

    @Property(int, notify=sourceChanged)
    def sourceIndex(self):
        """The index of this endpoint in sources, or -1."""
        return self._sourceIndex

    def _setSourceIndex(self, index: int):
        if self._sourceIndex != index:
            self._sourceIndex = index
            self.sourceChanged.emit()

    @Slot()
    def reset(self):
        for section in (self._endpoint, self._group, self._topic):
            section.reset()
        self._setSourceIndex(-1)

    @Property(list, notify=sourcesChanged)
    def sources(self):
        """The endpoints whose QoS can be copied. Those with the same QoS share one entry."""
        return [source["description"] for source in self._sources]

    @Slot(QObject, QObject, str, int)
    def setSources(self, writers, readers, preferredKey: str, entityType: int):
        """Offers the QoS of these endpoints for a new endpoint of the given type.

        The preferred endpoint comes first.
        """
        others = WRITER_POLICIES if EntityType(entityType) == EntityType.READER else READER_POLICIES
        endpoints = list(writers.endpoints.values()) + list(readers.endpoints.values())
        endpoints.sort(key=lambda data: str(data.endpoint.key) != preferredKey)
        sources = []
        for data in endpoints:
            policies = [policy for policy in data.endpoint.qos if policy_name(policy) not in others]
            same = next((source for source in sources if source["policies"] == policies), None)
            if same is None:
                sources.append({"policies": policies, "description": describe_endpoint(data)})
            else:
                same["description"]["others"] += 1
        add_differences(sources)
        self._setSourceIndex(-1)
        self._sources = sources
        self.sourcesChanged.emit()

    @Slot()
    def clearSources(self):
        """Forgets the endpoints and a QoS that was copied from one of them."""
        if self._sourceIndex >= 0:
            self.reset()
        self._sources = []
        self.sourcesChanged.emit()

    @Slot(int)
    def copyFrom(self, index: int):
        """Takes the QoS of a source, or the defaults with the index -1.

        The topic keeps its values, because endpoints do not announce its QoS.
        """
        if not -1 <= index < len(self._sources):
            return
        self._endpoint.reset()
        self._group.reset()
        self._setSourceIndex(index)
        if index == -1:
            return
        for policy in self._sources[index]["policies"]:
            name = policy_name(policy)
            if name in GROUP_DEFAULTS:
                self._group.copyPolicy(policy)
            elif name in ENDPOINT_DEFAULTS:
                self._endpoint.copyPolicy(policy)

    def toQos(self) -> tuple:
        """Returns the QoS of the participant, the topic, the publisher or subscriber and the endpoint."""
        return Qos(), self._topic.toQos(), self._group.toQos(), self._endpoint.toQos()
