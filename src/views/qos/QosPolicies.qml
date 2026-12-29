/*
 * Copyright(c) 2026 Sven Trittler
 *
 * This program and the accompanying materials are made available under the
 * terms of the Eclipse Public License v. 2.0 which is available at
 * http://www.eclipse.org/legal/epl-2.0, or the Eclipse Distribution License
 * v. 1.0 which is available at
 * http://www.eclipse.org/org/documents/edl-v10.php.
 *
 * SPDX-License-Identifier: EPL-2.0 OR BSD-3-Clause
*/

import QtQuick
import "qrc:/src/views"

// The policies of a reader, a writer or a topic. They are ordered by how often they are
// used, the most common ones first. Keep this order when adding a policy.
Column {
    id: policies

    // Section of the QosModel
    property var section: null
    // reader, writer or topic
    property string kind: "reader"
    readonly property bool isReader: kind === "reader"
    readonly property bool isWriter: kind === "writer"
    readonly property bool isTopic: kind === "topic"
    readonly property bool changed: {
        let result = false
        for (let i = 0; i < children.length; ++i)
            result = children[i].changed || result
        return result
    }

    width: parent ? parent.width : implicitWidth
    spacing: 2

    QosPolicy {
        name: qsTrId("qos.reliability")
        QosChoice {
            id: reliabilityChoice
            key: "Reliability_kind"
            objectName: "qosReliability"
            options: ["BestEffort", "Reliable"]
        }
        QosDuration {
            key: "Reliability_max_blocking_time"
            available: reliabilityChoice.value === "Reliable"
            caption: "max_blocking_time"
            unit: "ms"
        }
    }

    QosPolicy {
        name: qsTrId("qos.durability")
        QosChoice {
            key: "Durability_kind"
            options: ["Volatile", "TransientLocal", "Transient", "Persistent"]
        }
    }

    QosPolicy {
        name: qsTrId("qos.ownership")
        QosChoice {
            key: "Ownership_kind"
            options: ["Shared", "Exclusive"]
        }
    }

    QosPolicy {
        name: qsTrId("qos.data.representation")
        QosChoice {
            key: "DataRepresentation_kind"
            options: ["Default", "XCDR1", "XCDR2", "XCDR1 + XCDR2"]
        }
    }

    QosPolicy {
        available: policies.isReader
        name: qsTrId("qos.type.consistency")
        QosChoice {
            id: typeConsistencyChoice
            key: "TypeConsistency_kind"
            options: ["AllowTypeCoercion", "DisallowTypeCoercion"]
        }
        QosFlag {
            key: "TypeConsistency_ignore_sequence_bounds"
            available: typeConsistencyChoice.value === "AllowTypeCoercion"
            text: qsTrId("ignore_sequence_bounds")
        }
        QosFlag {
            key: "TypeConsistency_ignore_string_bounds"
            available: typeConsistencyChoice.value === "AllowTypeCoercion"
            text: qsTrId("ignore_string_bounds")
        }
        QosFlag {
            key: "TypeConsistency_ignore_member_names"
            available: typeConsistencyChoice.value === "AllowTypeCoercion"
            text: qsTrId("ignore_member_names")
        }
        QosFlag {
            key: "TypeConsistency_prevent_type_widening"
            available: typeConsistencyChoice.value === "AllowTypeCoercion"
            text: qsTrId("prevent_type_widening")
        }
        QosFlag {
            key: "TypeConsistency_force_type_validation"
            text: qsTrId("force_type_validation")
        }
    }

    QosPolicy {
        name: qsTrId("qos.history")
        QosChoice {
            id: historyChoice
            key: "History_kind"
            options: ["KeepLast", "KeepAll"]
        }
        QosNumber {
            key: "History_depth"
            available: historyChoice.value === "KeepLast"
            caption: "depth"
            minimum: 1
        }
    }

    QosPolicy {
        name: qsTrId("qos.destination.order")
        QosChoice {
            key: "DestinationOrder_kind"
            options: ["ByReceptionTimestamp", "BySourceTimestamp"]
        }
    }

    QosPolicy {
        name: qsTrId("qos.liveliness")
        QosChoice {
            key: "Liveliness_kind"
            options: ["Automatic", "ManualByParticipant", "ManualByTopic"]
        }
        QosDuration {
            key: "Liveliness_lease_duration"
            caption: "lease_duration"
            suggestion: 1
        }
    }

    QosPolicy {
        available: !policies.isReader
        name: qsTrId("qos.lifespan")
        QosDuration {
            key: "Lifespan_lifespan"
            suggestion: 2
        }
    }

    QosPolicy {
        name: qsTrId("qos.deadline")
        QosDuration {
            key: "Deadline_deadline"
            suggestion: 2
        }
    }

    QosPolicy {
        name: qsTrId("qos.latency.budget")
        QosDuration {
            key: "LatencyBudget_budget"
            objectName: "qosLatencyBudget"
        }
    }

    QosPolicy {
        available: policies.isWriter
        name: qsTrId("qos.ownership.strength")
        QosNumber {
            key: "OwnershipStrength_strength"
        }
    }

    QosPolicy {
        available: policies.isWriter
        name: qsTrId("qos.writer.lifecycle")
        QosFlag {
            key: "WriterDataLifecycle_autodispose"
            text: qsTrId("autodispose")
        }
    }

    QosPolicy {
        available: policies.isReader
        name: qsTrId("qos.reader.lifecycle")
        QosDuration {
            key: "ReaderDataLifecycle_autopurge_nowriter_samples_delay"
            caption: "autopurge_nowriter_samples_delay"
            suggestion: 1
        }
        QosDuration {
            key: "ReaderDataLifecycle_autopurge_disposed_samples_delay"
            caption: "autopurge_disposed_samples_delay"
            suggestion: 1
        }
    }

    QosPolicy {
        name: qsTrId("qos.transport.priority")
        QosNumber {
            key: "TransportPriority_priority"
        }
    }

    QosPolicy {
        name: qsTrId("qos.resource.limits")
        QosNumber {
            key: "ResourceLimits_max_samples"
            caption: "max_samples"
            minimum: -1
        }
        QosNumber {
            key: "ResourceLimits_max_instances"
            caption: "max_instances"
            minimum: -1
        }
        QosNumber {
            key: "ResourceLimits_max_samples_per_instance"
            caption: "max_samples_per_instance"
            minimum: -1
        }
    }

    QosPolicy {
        available: policies.isReader
        name: qsTrId("qos.time.filter")
        QosDuration {
            key: "TimeBasedFilter_filter_time"
            canBeInfinite: false
        }
    }

    QosPolicy {
        available: !policies.isTopic
        name: qsTrId("qos.ignore.local")
        QosChoice {
            key: "IgnoreLocal_kind"
            options: ["Nothing", "Participant", "Process"]
        }
    }

    QosPolicy {
        available: !policies.isReader
        name: qsTrId("qos.durability.service")
        QosDuration {
            key: "DurabilityService_cleanup_delay"
            caption: "cleanup_delay"
            unit: "min"
        }
        QosChoice {
            id: serviceHistoryChoice
            key: "DurabilityService_kind"
            caption: qsTrId("qos.history")
            options: ["KeepLast", "KeepAll"]
        }
        QosNumber {
            key: "DurabilityService_depth"
            available: serviceHistoryChoice.value === "KeepLast"
            caption: "depth"
            minimum: 1
        }
        QosNumber {
            key: "DurabilityService_max_samples"
            caption: "max_samples"
            minimum: -1
        }
        QosNumber {
            key: "DurabilityService_max_instances"
            caption: "max_instances"
            minimum: -1
        }
        QosNumber {
            key: "DurabilityService_max_samples_per_instance"
            caption: "max_samples_per_instance"
            minimum: -1
        }
    }

    QosPolicy {
        name: policies.isTopic ? qsTrId("qos.topic.data") : qsTrId("qos.user.data")
        QosText {
            key: policies.isTopic ? "Topicdata_data" : "Userdata_data"
            placeholder: policies.isTopic ? qsTrId("placeholder.topicdata") : qsTrId("placeholder.userdata")
        }
    }

    QosPolicy {
        available: !policies.isTopic
        name: qsTrId("qos.entity.name")
        QosText {
            key: "EntityName_name"
            placeholder: qsTrId("placeholder.entity.name")
        }
    }

    QosPolicy {
        available: !policies.isTopic
        name: qsTrId("qos.property")
        QosText {
            key: "Property_key"
            placeholder: qsTrId("placeholder.key")
        }
        QosText {
            key: "Property_value"
            placeholder: qsTrId("placeholder.value")
        }
        QosFlag {
            key: "Property_propagate"
            text: qsTrId("qos.propagate")
        }
    }

    QosPolicy {
        available: !policies.isTopic
        name: qsTrId("qos.binary.property")
        QosText {
            key: "BinaryProperty_key"
            placeholder: qsTrId("placeholder.key")
        }
        QosText {
            key: "BinaryProperty_value"
            placeholder: qsTrId("placeholder.value")
        }
        QosFlag {
            key: "BinaryProperty_propagate"
            text: qsTrId("qos.propagate")
        }
    }
}
