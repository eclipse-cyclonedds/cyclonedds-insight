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
// The values are those that DatamodelModel.setQosSelection() expects.
Column {
    id: policies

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

    readonly property alias reliability: reliabilityChoice.value
    readonly property alias maxBlockingTime: maxBlockingTimeField.value
    readonly property alias durability: durabilityChoice.value
    readonly property alias history: historyChoice.value
    readonly property alias historyDepth: historyDepthField.value
    readonly property alias ownership: ownershipChoice.value
    readonly property alias ownershipStrength: ownershipStrengthField.value
    readonly property alias destinationOrder: destinationOrderChoice.value
    readonly property alias ignoreLocal: ignoreLocalChoice.value
    readonly property alias deadline: deadlineField.value
    readonly property alias latencyBudget: latencyBudgetField.value
    readonly property alias lifespan: lifespanField.value
    readonly property alias liveliness: livelinessChoice.value
    readonly property alias leaseDuration: leaseDurationField.value
    readonly property alias minimumSeparation: minimumSeparationField.value
    readonly property alias transportPriority: transportPriorityField.value
    readonly property bool xcdr1: representationChoice.value.includes(1)
    readonly property bool xcdr2: representationChoice.value.includes(2)
    readonly property alias typeConsistency: typeConsistencyChoice.value
    readonly property alias ignoreSequenceBounds: ignoreSequenceBoundsFlag.value
    readonly property alias ignoreStringBounds: ignoreStringBoundsFlag.value
    readonly property alias ignoreMemberNames: ignoreMemberNamesFlag.value
    readonly property alias preventTypeWidening: preventTypeWideningFlag.value
    readonly property alias allowForceTypeValidation: allowForceTypeValidationFlag.value
    readonly property alias disallowForceTypeValidation: disallowForceTypeValidationFlag.value
    readonly property alias maxSamples: maxSamplesField.value
    readonly property alias maxInstances: maxInstancesField.value
    readonly property alias maxSamplesPerInstance: maxSamplesPerInstanceField.value
    readonly property alias autodispose: autodisposeFlag.value
    readonly property alias autopurgeNoWriterDelay: autopurgeNoWriterField.value
    readonly property alias autopurgeDisposedDelay: autopurgeDisposedField.value
    readonly property alias serviceCleanupDelay: serviceCleanupField.value
    readonly property alias serviceHistory: serviceHistoryChoice.value
    readonly property alias serviceHistoryDepth: serviceDepthField.value
    readonly property alias serviceMaxSamples: serviceMaxSamplesField.value
    readonly property alias serviceMaxInstances: serviceMaxInstancesField.value
    readonly property alias serviceMaxSamplesPerInstance: serviceMaxSamplesPerInstanceField.value
    // User data of an endpoint or topic data
    readonly property alias userData: userDataField.value
    readonly property alias entityName: entityNameField.value
    readonly property alias propertyKey: propertyKeyField.value
    readonly property alias propertyValue: propertyValueField.value
    readonly property alias propertyPropagate: propertyPropagateFlag.value
    readonly property alias binaryPropertyKey: binaryPropertyKeyField.value
    readonly property alias binaryPropertyValue: binaryPropertyValueField.value
    readonly property alias binaryPropertyPropagate: binaryPropertyPropagateFlag.value

    function reset() {
        for (let i = 0; i < children.length; ++i)
            children[i].reset()
    }

    function names(values) {
        return values.map(value => ({text: value, value: value}))
    }

    width: parent ? parent.width : implicitWidth
    spacing: 2

    QosPolicy {
        name: qsTrId("qos.reliability")
        QosChoice {
            id: reliabilityChoice
            objectName: "qosReliability"
            options: [
                {text: "BestEffort", value: "DDS_RELIABILITY_BEST_EFFORT"},
                {text: "Reliable", value: "DDS_RELIABILITY_RELIABLE"}
            ]
        }
        QosDuration {
            id: maxBlockingTimeField
            available: reliabilityChoice.value === "DDS_RELIABILITY_RELIABLE"
            caption: "max_blocking_time"
            unit: "ms"
            defaultValue: 100
        }
    }

    QosPolicy {
        name: qsTrId("qos.durability")
        QosChoice {
            id: durabilityChoice
            options: [
                {text: "Volatile", value: "DDS_DURABILITY_VOLATILE"},
                {text: "TransientLocal", value: "DDS_DURABILITY_TRANSIENT_LOCAL"},
                {text: "Transient", value: "DDS_DURABILITY_TRANSIENT"},
                {text: "Persistent", value: "DDS_DURABILITY_PERSISTENT"}
            ]
        }
    }

    QosPolicy {
        name: qsTrId("qos.ownership")
        QosChoice {
            id: ownershipChoice
            options: [
                {text: "Shared", value: "DDS_OWNERSHIP_SHARED"},
                {text: "Exclusive", value: "DDS_OWNERSHIP_EXCLUSIVE"}
            ]
        }
    }

    QosPolicy {
        name: qsTrId("qos.data.representation")
        QosChoice {
            id: representationChoice
            options: [
                {text: qsTrId("general.default"), value: []},
                {text: "XCDR1", value: [1]},
                {text: "XCDR2", value: [2]},
                {text: "XCDR1 + XCDR2", value: [1, 2]}
            ]
        }
    }

    QosPolicy {
        available: policies.isReader
        name: qsTrId("qos.type.consistency")
        QosChoice {
            id: typeConsistencyChoice
            options: policies.names(["AllowTypeCoercion", "DisallowTypeCoercion"])
        }
        QosFlag {
            id: ignoreSequenceBoundsFlag
            available: typeConsistencyChoice.value === "AllowTypeCoercion"
            text: qsTrId("ignore_sequence_bounds")
            defaultValue: true
        }
        QosFlag {
            id: ignoreStringBoundsFlag
            available: typeConsistencyChoice.value === "AllowTypeCoercion"
            text: qsTrId("ignore_string_bounds")
            defaultValue: true
        }
        QosFlag {
            id: ignoreMemberNamesFlag
            available: typeConsistencyChoice.value === "AllowTypeCoercion"
            text: qsTrId("ignore_member_names")
        }
        QosFlag {
            id: preventTypeWideningFlag
            available: typeConsistencyChoice.value === "AllowTypeCoercion"
            text: qsTrId("prevent_type_widening")
        }
        QosFlag {
            id: allowForceTypeValidationFlag
            available: typeConsistencyChoice.value === "AllowTypeCoercion"
            text: qsTrId("force_type_validation")
        }
        QosFlag {
            id: disallowForceTypeValidationFlag
            available: typeConsistencyChoice.value === "DisallowTypeCoercion"
            text: qsTrId("force_type_validation")
        }
    }

    QosPolicy {
        name: qsTrId("qos.history")
        QosChoice {
            id: historyChoice
            options: policies.names(["KeepLast", "KeepAll"])
        }
        QosNumber {
            id: historyDepthField
            available: historyChoice.value === "KeepLast"
            caption: "depth"
            minimum: 1
            defaultValue: 1
        }
    }

    QosPolicy {
        name: qsTrId("qos.destination.order")
        QosChoice {
            id: destinationOrderChoice
            options: policies.names(["ByReceptionTimestamp", "BySourceTimestamp"])
        }
    }

    QosPolicy {
        name: qsTrId("qos.liveliness")
        QosChoice {
            id: livelinessChoice
            options: policies.names(["Automatic", "ManualByParticipant", "ManualByTopic"])
        }
        QosDuration {
            id: leaseDurationField
            caption: "lease_duration"
            defaultValue: 1
            defaultInfinite: true
        }
    }

    QosPolicy {
        available: !policies.isReader
        name: qsTrId("qos.lifespan")
        QosDuration {
            id: lifespanField
            defaultValue: 2
            defaultInfinite: true
        }
    }

    QosPolicy {
        name: qsTrId("qos.deadline")
        QosDuration {
            id: deadlineField
            defaultValue: 2
            defaultInfinite: true
        }
    }

    QosPolicy {
        name: qsTrId("qos.latency.budget")
        QosDuration {
            id: latencyBudgetField
        }
    }

    QosPolicy {
        available: policies.isWriter
        name: qsTrId("qos.ownership.strength")
        QosNumber {
            id: ownershipStrengthField
        }
    }

    QosPolicy {
        available: policies.isWriter
        name: qsTrId("qos.writer.lifecycle")
        QosFlag {
            id: autodisposeFlag
            text: qsTrId("autodispose")
            defaultValue: true
        }
    }

    QosPolicy {
        available: policies.isReader
        name: qsTrId("qos.reader.lifecycle")
        QosDuration {
            id: autopurgeNoWriterField
            caption: "autopurge_nowriter_samples_delay"
            defaultValue: 1
            defaultInfinite: true
        }
        QosDuration {
            id: autopurgeDisposedField
            caption: "autopurge_disposed_samples_delay"
            defaultValue: 1
            defaultInfinite: true
        }
    }

    QosPolicy {
        name: qsTrId("qos.transport.priority")
        QosNumber {
            id: transportPriorityField
        }
    }

    QosPolicy {
        name: qsTrId("qos.resource.limits")
        QosNumber {
            id: maxSamplesField
            caption: "max_samples"
            minimum: -1
            defaultValue: -1
        }
        QosNumber {
            id: maxInstancesField
            caption: "max_instances"
            minimum: -1
            defaultValue: -1
        }
        QosNumber {
            id: maxSamplesPerInstanceField
            caption: "max_samples_per_instance"
            minimum: -1
            defaultValue: -1
        }
    }

    QosPolicy {
        available: policies.isReader
        name: qsTrId("qos.time.filter")
        QosNumber {
            id: minimumSeparationField
            unit: "s"
        }
    }

    QosPolicy {
        available: !policies.isTopic
        name: qsTrId("qos.ignore.local")
        QosChoice {
            id: ignoreLocalChoice
            options: policies.names(["Nothing", "Participant", "Process"])
        }
    }

    QosPolicy {
        available: !policies.isReader
        name: qsTrId("qos.durability.service")
        QosDuration {
            id: serviceCleanupField
            caption: "cleanup_delay"
            unit: "min"
        }
        QosChoice {
            id: serviceHistoryChoice
            caption: qsTrId("qos.history")
            options: policies.names(["KeepLast", "KeepAll"])
        }
        QosNumber {
            id: serviceDepthField
            available: serviceHistoryChoice.value === "KeepLast"
            caption: "depth"
            minimum: 1
            defaultValue: 1
        }
        QosNumber {
            id: serviceMaxSamplesField
            caption: "max_samples"
            minimum: -1
            defaultValue: -1
        }
        QosNumber {
            id: serviceMaxInstancesField
            caption: "max_instances"
            minimum: -1
            defaultValue: -1
        }
        QosNumber {
            id: serviceMaxSamplesPerInstanceField
            caption: "max_samples_per_instance"
            minimum: -1
            defaultValue: -1
        }
    }

    QosPolicy {
        name: policies.isTopic ? qsTrId("qos.topic.data") : qsTrId("qos.user.data")
        QosText {
            id: userDataField
            placeholder: policies.isTopic ? qsTrId("placeholder.topicdata") : qsTrId("placeholder.userdata")
        }
    }

    QosPolicy {
        available: !policies.isTopic
        name: qsTrId("qos.entity.name")
        QosText {
            id: entityNameField
            placeholder: qsTrId("placeholder.entity.name")
        }
    }

    QosPolicy {
        available: !policies.isTopic
        name: qsTrId("qos.property")
        QosText {
            id: propertyKeyField
            placeholder: qsTrId("placeholder.key")
        }
        QosText {
            id: propertyValueField
            placeholder: qsTrId("placeholder.value")
        }
        QosFlag {
            id: propertyPropagateFlag
            text: qsTrId("qos.propagate")
        }
    }

    QosPolicy {
        available: !policies.isTopic
        name: qsTrId("qos.binary.property")
        QosText {
            id: binaryPropertyKeyField
            placeholder: qsTrId("placeholder.key")
        }
        QosText {
            id: binaryPropertyValueField
            placeholder: qsTrId("placeholder.value")
        }
        QosFlag {
            id: binaryPropertyPropagateFlag
            text: qsTrId("qos.propagate")
        }
    }
}
