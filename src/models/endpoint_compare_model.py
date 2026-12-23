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

"""Compares two discovered endpoints and explains why they do not exchange data."""

from PySide6.QtCore import QObject, Property, Signal, Slot
from cyclonedds.qos import Policy

from dds_access.dds_data import DataEndpoint
from dds_access.dds_qos import dds_qos_policy_id, partitions_match_p, qos_match
from dds_access.dds_utils import (ADDRESSES, PIDS, getHostname, getProcessName, getProperty,
                                  getVendorName)

INFINITE = 9223372036854775807

# The policies which can prevent a match, named as in the Python API.
POLICY_NAMES = {
    dds_qos_policy_id.DDS_RELIABILITY_QOS_POLICY_ID: "Reliability",
    dds_qos_policy_id.DDS_DURABILITY_QOS_POLICY_ID: "Durability",
    dds_qos_policy_id.DDS_PRESENTATION_QOS_POLICY_ID: "PresentationAccessScope",
    dds_qos_policy_id.DDS_DEADLINE_QOS_POLICY_ID: "Deadline",
    dds_qos_policy_id.DDS_LATENCYBUDGET_QOS_POLICY_ID: "LatencyBudget",
    dds_qos_policy_id.DDS_OWNERSHIP_QOS_POLICY_ID: "Ownership",
    dds_qos_policy_id.DDS_LIVELINESS_QOS_POLICY_ID: "Liveliness",
    dds_qos_policy_id.DDS_DESTINATIONORDER_QOS_POLICY_ID: "DestinationOrder",
    dds_qos_policy_id.DDS_DATA_REPRESENTATION_QOS_POLICY_ID: "DataRepresentation",
}

# Only one kind of endpoint has these, so their absence on the other one is no difference.
ONE_SIDED_POLICIES = {"WriterDataLifecycle", "DurabilityService", "Lifespan", "OwnershipStrength",
                      "TransportPriority", "ReaderDataLifecycle", "TimeBasedFilter", "TypeConsistency"}

REPRESENTATIONS = {"use_cdrv0_representation": "XCDR1", "use_xcdrv2_representation": "XCDR2"}

DURATION_FIELDS = {"deadline", "budget", "lifespan", "lease_duration", "max_blocking_time",
                   "cleanup_delay", "filter_time", "autopurge_nowriter_samples_delay",
                   "autopurge_disposed_samples_delay"}


def format_duration(nanoseconds: int) -> str:
    if nanoseconds >= INFINITE:
        return "infinite"
    for factor, unit in ((10**9, "s"), (10**6, "ms"), (10**3, "us")):
        if nanoseconds >= factor:
            return f"{nanoseconds / factor:g} {unit}"
    return f"{nanoseconds} ns"


def format_value(name: str, value) -> str:
    if name in DURATION_FIELDS and isinstance(value, int):
        return format_duration(value)
    if isinstance(value, (list, tuple)):
        return ", ".join(str(entry) if entry != "" else '""' for entry in value)
    if isinstance(value, dict):
        return ", ".join(f"{key}: {format_value(key, entry)}" for key, entry in value.items())
    return str(value)


def policy_fields(policies: dict) -> dict:
    """Flattens the QoS into {(policy, field): text}; a policy's main value has the field ""."""
    fields = {}
    for policy, content in policies.items():
        if policy == "DataRepresentation":
            fields[(policy, "")] = ", ".join(name for field, name in REPRESENTATIONS.items() if content.get(field))
            continue
        if not isinstance(content, dict):
            fields[(policy, "")] = format_value(policy, content)
            continue
        for field, value in content.items():
            main = field == "kind" or len(content) == 1
            fields[(policy, "" if main else field)] = format_value(field, value)
    return fields


def format_type_id(type_id) -> str:
    if type_id is None:
        return ""
    value = getattr(type_id, "value", None)
    return bytes(value).hex() if isinstance(value, (bytes, bytearray)) else str(type_id)


def partitions_of(endpoint) -> list:
    return [str(name) for name in endpoint.qos[Policy.Partition].partitions] \
        if Policy.Partition in endpoint.qos else []


def summary(domain_id: int, data: DataEndpoint) -> dict:
    return {
        "domainId": domain_id,
        "key": str(data.endpoint.key),
        "isWriter": data.isWriter(),
        "topic": str(data.endpoint.topic_name),
        "process": getProcessName(data.participant),
        "pid": getProperty(data.participant, PIDS),
        "host": getHostname(data.participant),
    }


def compare_endpoints(domain_a: int, a: DataEndpoint, domain_b: int, b: DataEndpoint) -> dict:
    """Returns the rows of the comparison and the names of those which prevent a match."""
    rows = []
    conflicts = []
    type_unclear = False
    writer_and_reader = a.isWriter() != b.isWriter()
    qos_a, qos_b = a.endpoint.qos.asdict(), b.endpoint.qos.asdict()
    fields_a, fields_b = policy_fields(qos_a), policy_fields(qos_b)

    if writer_and_reader:
        writer, reader = (a, b) if a.isWriter() else (b, a)
        if domain_a != domain_b:
            conflicts.append("domain")
        if a.endpoint.topic_name != b.endpoint.topic_name:
            conflicts.append("topic")
        # The names only count if an endpoint does not tell its type ID. Different IDs can still
        # belong to compatible types, which only the reader itself can decide.
        type_ids = format_type_id(a.endpoint.type_id), format_type_id(b.endpoint.type_id)
        if all(type_ids):
            type_unclear = type_ids[0] != type_ids[1]
        elif a.endpoint.type_name != b.endpoint.type_name:
            conflicts.append("type")
        if not partitions_match_p(partitions_of(writer.endpoint), partitions_of(reader.endpoint)):
            conflicts.append("Partition")
        for mismatch in qos_match(reader.endpoint, writer.endpoint):
            # Without a name it is the topic or type, which are covered above.
            policy = POLICY_NAMES.get(mismatch)
            if policy is not None and policy not in conflicts:
                conflicts.append(policy)

    def add(group: str, name: str, text_a: str, text_b: str, conflict=False, comparable=True):
        rows.append({"group": group, "name": name, "a": text_a, "b": text_b,
                     "differs": comparable and text_a != text_b, "conflict": conflict})

    add("general", "domain", str(domain_a), str(domain_b), "domain" in conflicts)
    add("general", "topic", str(a.endpoint.topic_name), str(b.endpoint.topic_name), "topic" in conflicts)
    add("general", "type", str(a.endpoint.type_name), str(b.endpoint.type_name), "type" in conflicts)
    add("general", "typeid", format_type_id(a.endpoint.type_id), format_type_id(b.endpoint.type_id))
    add("general", "vendor", getVendorName(a.participant), getVendorName(b.participant))
    add("general", "addresses", getProperty(a.participant, ADDRESSES), getProperty(b.participant, ADDRESSES),
        comparable=False)
    add("general", "key", str(a.endpoint.key), str(b.endpoint.key), comparable=False)

    for policy, field in sorted(fields_a.keys() | fields_b.keys() | {("Partition", "")}):
        text_a, text_b = fields_a.get((policy, field), ""), fields_b.get((policy, field), "")
        one_sided = writer_and_reader and policy in ONE_SIDED_POLICIES and (policy in qos_a) != (policy in qos_b)
        # A detail which only one kind of the policy has; the different kinds are listed already.
        one_sided |= field != "" and policy in qos_a and policy in qos_b and "" in (text_a, text_b)
        conflict = policy in conflicts and text_a != text_b
        add("qos", policy + (f" · {field}" if field else ""), text_a, text_b, conflict, not one_sided)

    # What prevents the match comes first.
    rows.sort(key=lambda row: not row["conflict"])

    return {
        "a": summary(domain_a, a),
        "b": summary(domain_b, b),
        "rows": rows,
        "conflicts": conflicts,
        "typeUnclear": type_unclear,
        "writerAndReader": writer_and_reader,
        "differences": sum(row["differs"] for row in rows),
    }


class EndpointCompareModel(QObject):
    """Remembers the picked endpoint, so the second one can come from another topic."""

    changed = Signal()
    compared = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._active = False
        self._first = None
        self._result = {}

    active = Property(bool, lambda self: self._active, notify=changed)
    first = Property("QVariantMap", lambda self: summary(*self._first) if self._first else {}, notify=changed)
    result = Property("QVariantMap", lambda self: self._result, notify=compared)

    @Slot()
    def start(self):
        self._active = True
        self._first = None
        self.changed.emit()

    @Slot()
    def cancel(self):
        self._active = False
        self._first = None
        self.changed.emit()

    @Slot(QObject, str)
    def pick(self, endpointModel, key: str):
        """Takes the first endpoint, or compares it with this one if there is one already."""
        data = endpointModel.endpoints.get(key)
        if data is None:
            return
        picked = (endpointModel.domain_id, data)
        if self._first is None:
            self._active = True
            self._first = picked
            self.changed.emit()
        elif self._first[0] == picked[0] and str(self._first[1].endpoint.key) == key:
            # A second click takes the choice back.
            self._first = None
            self.changed.emit()
        else:
            # The writer comes first, as in the topic view.
            left, right = (picked, self._first) if data.isWriter() and self._first[1].isReader() \
                else (self._first, picked)
            self._result = compare_endpoints(*left, *right)
            self.cancel()
            self.compared.emit()
