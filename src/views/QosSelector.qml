/*
 * Copyright(c) 2024 Sven Trittler
 *
 * This program and the accompanying materials are made available under the
 * terms of the Eclipse Public License v. 2.0 which is available at
 * http://www.eclipse.org/legal/epl-2.0, or the Eclipse Distribution License
 * v. 1.0 which is available at
 * http://www.eclipse.org/org/documents/edl-v10.php.
 *
 * SPDX-License-Identifier: EPL-2.0 OR BSD-3-Clause
*/

import QtCore
import QtQuick
import QtQuick.Window
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs

import org.eclipse.cyclonedds.insight
import "qrc:/src/views/selection_details"
import "qrc:/src/views/elements"
import "qrc:/src/views/qos"


Popup {
    id: readerTesterDiaId
    property var model: null

    anchors.centerIn: parent
    modal: true
    width: Math.min(760, Math.max(0, parent ? parent.width - 24 : 0))
    height: Math.min(760, Math.max(0, parent ? parent.height - 24 : 0))
    padding: 0

    property int domainId: 0
    property string topicType
    property int entityType
    property int qosSourceIndex: 0
    property int qosPolicyIndex: 0
    readonly property bool changed: endpointPolicies.changed || pubSubPolicies.changed || topicPolicies.changed
    readonly property color surfaceColor: Constants.cardBackgroundColor(rootWindow.isDarkMode)
    readonly property color borderColor: Constants.dialogBorderColor
    readonly property color secondaryTextColor: Constants.dialogSecondaryTextColor

    background: Rectangle {
        radius: Constants.rounded(10)
        color: Constants.mainContentColor(rootWindow.isDarkMode)
        border.width: 1
        border.color: readerTesterDiaId.borderColor
        Bevel {}
    }

    Component.onCompleted: {
        console.log("Reader", readerTesterDiaId.topicType)
    }
    property string topicName
    property var topicTypeNameList: []
    property string selectedTypeText: ""
    property string buttonName: ""
    property string qosProviderFilePath: ""
    property var qosProviderKeys: []

    function setType(topicType, entityType) {
        topicTypeNameList = []
        topicName = topicType.replace(/::/g, "_");
        readerTesterDiaId.topicType = topicType
        readerTesterDiaId.entityType = entityType

        setButtonNameDefault()
    }

    function setTypes(domain, name, typeList, entityType) {
        readerTesterDiaId.domainId = domain
        readerTesterDiaId.topicName = name
        readerTesterDiaId.topicTypeNameList = typeList
        readerTesterDiaId.entityType = entityType
        domainIdTextField.text = domain

        setButtonNameDefault()
    }

    function setButtonName(name) {
        buttonName = name
    }

    function setButtonNameDefault() {
        buttonName = readerTesterDiaId.entityType === 3 ? qsTrId("listener.create.reader") : qsTrId("tester.create.writer")
    }

    function resetPolicies() {
        endpointPolicies.reset()
        pubSubPolicies.reset()
        topicPolicies.reset()
    }

    ScrollView {
        id: qosScrollView
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: buttonRow.top
        anchors.topMargin: 14
        anchors.leftMargin: 16
        anchors.rightMargin: 10
        anchors.bottomMargin: 8
        clip: true
        contentWidth: availableWidth

        ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
        ScrollBar.vertical.policy: ScrollBar.AsNeeded

        Column {
            id: lay
            width: qosScrollView.availableWidth
            spacing: 10

            Row {
                spacing: 9

                DetailBadge {
                    anchors.verticalCenter: parent.verticalCenter
                    kind: "qos"
                }

                Label {
                    anchors.verticalCenter: parent.verticalCenter
                    text: readerTesterDiaId.entityType === 3
                          ? qsTrId("qos.create.reader")
                          : qsTrId("qos.create.writer")
                    font.bold: true
                    font.pixelSize: Constants.pageTitleFontSize
                }
            }

            Card {
                width: parent.width
                implicitHeight: endpointBasics.implicitHeight + 20
                border.color: readerTesterDiaId.borderColor

                GridLayout {
                    id: endpointBasics
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.margins: 10
                    columns: 2
                    columnSpacing: 12
                    rowSpacing: 7

                    Label {
                        Layout.row: 0
                        Layout.column: 0
                        text: qsTrId("qos.domain")
                        color: readerTesterDiaId.secondaryTextColor
                    }
                    TextField {
                        id: domainIdTextField
                        Layout.row: 0
                        Layout.column: 1
                        Layout.preferredWidth: 70
                        text: "0"
                        validator: IntValidator {
                            bottom: 0
                            top: 232
                        }
                        focus: true
                        onTextChanged: {
                            if (domainIdTextField.text > 232) {
                                domainIdTextField.text = 232
                            }
                        }
                    }

                    Label {
                        Layout.row: 1
                        Layout.column: 0
                        text: qsTrId("qos.topic.type")
                        color: readerTesterDiaId.secondaryTextColor
                    }
                    ComboBox {
                        id: typeComboBox
                        Layout.row: 1
                        Layout.column: 1
                        Layout.fillWidth: true
                        model: topicTypeNameList
                        visible: topicTypeNameList.length !== 0
                        onCurrentTextChanged: {
                            topicType = typeComboBox.currentText
                        }
                    }
                    Label {
                        Layout.row: 1
                        Layout.column: 1
                        Layout.fillWidth: true
                        text: readerTesterDiaId.topicType
                        visible: topicTypeNameList.length === 0
                        wrapMode: Text.WrapAnywhere
                        color: readerTesterDiaId.secondaryTextColor
                    }

                    Label {
                        Layout.row: 2
                        Layout.column: 0
                        text: qsTrId("qos.topic.name")
                        color: readerTesterDiaId.secondaryTextColor
                    }
                    TextField {
                        id: topicNameTextFieldId
                        Layout.row: 2
                        Layout.column: 1
                        Layout.fillWidth: true
                        text: topicName
                    }
                }
            }

            RowLayout {
                width: parent.width
                spacing: 12

                Label {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    text: qsTrId("qos.title")
                    font.bold: true
                    elide: Text.ElideRight
                }

                SegmentedControl {
                    objectName: "qosSourceSelector"
                    Layout.preferredWidth: 360
                    Layout.minimumWidth: 200
                    options: [
                        qsTrId("qos.provider.source.manual"),
                        qsTrId("qos.provider.source.provider")
                    ]
                    currentIndex: readerTesterDiaId.qosSourceIndex
                    onActivated: index => readerTesterDiaId.qosSourceIndex = index
                }
            }

            Column {
                visible: readerTesterDiaId.qosSourceIndex === 0
                width: parent.width
                spacing: -1

                Row {
                    width: parent.width
                    height: 32
                    spacing: 3
                    z: 2

                    Repeater {
                        model: [
                            readerTesterDiaId.entityType === 3
                            ? qsTrId("entity.reader") : qsTrId("entity.writer"),
                            readerTesterDiaId.entityType === 3
                            ? qsTrId("entity.subscriber") : qsTrId("entity.publisher"),
                            qsTrId("entity.topic")
                        ]

                        Rectangle {
                            id: policyTab
                            required property int index
                            required property string modelData
                            readonly property bool selected:
                                readerTesterDiaId.qosPolicyIndex === index

                            width: (parent.width - 6) / 3
                            height: selected ? 33 : 29
                            y: selected ? 0 : 3
                            radius: Constants.controlRadius
                            color: selected
                                   ? readerTesterDiaId.surfaceColor
                                   : policyTabMouseArea.containsMouse
                                     ? Constants.policyTabHoverColor
                                     : Constants.policyTabColor
                            border.width: 1
                            border.color: selected
                                          ? readerTesterDiaId.borderColor
                                          : Constants.policyTabBorderColor

                            Bevel {}

                            Rectangle {
                                visible: policyTab.selected
                                anchors.left: parent.left
                                anchors.right: parent.right
                                anchors.bottom: parent.bottom
                                anchors.leftMargin: 1
                                anchors.rightMargin: 1
                                height: 2
                                color: readerTesterDiaId.surfaceColor
                            }

                            Label {
                                anchors.centerIn: parent
                                text: policyTab.modelData
                                font.bold: policyTab.selected
                            }

                            MouseArea {
                                id: policyTabMouseArea
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked:
                                    readerTesterDiaId.qosPolicyIndex =
                                        policyTab.index
                            }
                        }
                    }
                }

                Card {
                    width: parent.width
                    implicitHeight: policyForms.implicitHeight + 12
                    border.color: readerTesterDiaId.borderColor
                    z: 1

                    Column {
                        id: policyForms
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.top: parent.top
                        anchors.margins: 6

                        QosPolicies {
                            id: endpointPolicies
                            visible: readerTesterDiaId.qosPolicyIndex === 0
                            kind: readerTesterDiaId.entityType === 3 ? "reader" : "writer"
                        }

                        Column {
                            id: pubSubPolicies
                            readonly property bool changed: partitionPolicy.changed || presentationPolicy.changed
                                                            || groupDataPolicy.changed
                            visible: readerTesterDiaId.qosPolicyIndex === 1
                            width: parent.width
                            spacing: 2

                            function reset() {
                                partitionPolicy.reset()
                                presentationPolicy.reset()
                                groupDataPolicy.reset()
                            }

                            QosPolicy {
                                id: partitionPolicy
                                name: qsTrId("qos.partitions")
                                QosPartitions {
                                    id: partitionsField
                                }
                            }
                            QosPolicy {
                                id: presentationPolicy
                                name: qsTrId("qos.presentation")
                                QosChoice {
                                    id: accessScopeChoice
                                    options: topicPolicies.names(["Instance", "Topic", "Group"])
                                }
                                QosFlag {
                                    id: coherentAccessFlag
                                    text: qsTrId("coherent_access")
                                }
                                QosFlag {
                                    id: orderedAccessFlag
                                    text: qsTrId("ordered_access")
                                }
                            }
                            QosPolicy {
                                id: groupDataPolicy
                                name: qsTrId("qos.group.data")
                                QosText {
                                    id: groupDataField
                                    placeholder: qsTrId("placeholder.groupdata")
                                }
                            }
                        }

                        QosPolicies {
                            id: topicPolicies
                            visible: readerTesterDiaId.qosPolicyIndex === 2
                            kind: "topic"
                        }
                    }
                }
            }

            Card {
                visible: readerTesterDiaId.qosSourceIndex === 1
                width: parent.width
                implicitHeight: providerContent.implicitHeight + 20
                border.color: readerTesterDiaId.borderColor

                ColumnLayout {
                    id: providerContent
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.margins: 10
                    spacing: 7

                    Label {
                        text: qsTrId("qos.provider.file")
                        font.bold: true
                    }

                    RowLayout {
                        Layout.fillWidth: true

                        TextField {
                            Layout.fillWidth: true
                            text: readerTesterDiaId.qosProviderFilePath
                            placeholderText:
                                qsTrId("qos.provider.file.placeholder")
                            readOnly: true
                        }

                        Button {
                            text: qsTrId("qos.provider.browse")
                            onClicked: qosProviderFileDialog.open()
                        }
                    }

                    Label {
                        text: qsTrId("qos.provider.profile-key")
                        font.bold: true
                    }
                    ComboBox {
                        id: qosProviderKeyComboBox
                        Layout.fillWidth: true
                        model: readerTesterDiaId.qosProviderKeys
                        currentIndex:
                            readerTesterDiaId.qosProviderKeys.length > 0
                            ? 0 : -1
                        enabled:
                            readerTesterDiaId.qosProviderFilePath.length > 0
                            && !manualQosProviderKeyCheckBox.checked
                        displayText:
                            currentIndex >= 0
                            ? currentText
                            : readerTesterDiaId.qosProviderFilePath.length > 0
                              ? qsTrId(
                                    "qos.provider.profile-key.placeholder")
                              : ""
                    }

                    CheckBox {
                        id: manualQosProviderKeyCheckBox
                        text: qsTrId(
                                  "qos.provider.profile-key.manual")
                        enabled:
                            readerTesterDiaId.qosProviderFilePath.length > 0
                    }

                    TextField {
                        id: manualQosProviderKeyTextField
                        Layout.fillWidth: true
                        visible: manualQosProviderKeyCheckBox.checked
                        enabled:
                            readerTesterDiaId.qosProviderFilePath.length > 0
                        placeholderText:
                            qsTrId("qos.provider.profile-key.placeholder")
                        selectByMouse: true
                    }

                    Label {
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        color: readerTesterDiaId.secondaryTextColor
                        text: qsTrId("qos.provider.description")
                        enabled:
                            readerTesterDiaId.qosProviderFilePath.length > 0
                    }
                }
            }
        }
    }

    Rectangle {
        id: buttonRow
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        height: 44
        radius: Constants.rounded(10)
        color: Constants.qosFooterColor

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 6
            anchors.rightMargin: 6
            anchors.topMargin: 6
            anchors.bottomMargin: 6
            spacing: 6

            HeaderButton {
                objectName: "qosResetButton"
                visible: readerTesterDiaId.qosSourceIndex === 0 && readerTesterDiaId.changed
                symbol: "reset"
                text: qsTrId("qos.reset.all")
                onClicked: readerTesterDiaId.resetPolicies()
            }

            Item {
                Layout.fillWidth: true
            }

            Button {
                objectName: "cancelButton"
                text: qsTrId("general.cancel")
                Layout.preferredHeight: 30
                onClicked: readerTesterDiaId.close()
            }

            Button {
                id: createEndpointButton
                objectName: "createEndpointButton"
                text: buttonName
                highlighted: true
                Layout.preferredHeight: 30
                onClicked: {
                    if (readerTesterDiaId.qosSourceIndex === 1) {
                        if (readerTesterDiaId.qosProviderFilePath.length === 0) {
                            qosProviderErrorDialog.text = qsTrId("qos.provider.error.file-required")
                            qosProviderErrorDialog.open()
                            return
                        }
                        const profileKey = manualQosProviderKeyCheckBox.checked
                                ? manualQosProviderKeyTextField.text.trim()
                                : qosProviderKeyComboBox.currentText.trim()
                        if (profileKey.length === 0) {
                            qosProviderErrorDialog.text = qsTrId("qos.provider.error.profile-key-required")
                            qosProviderErrorDialog.open()
                            if (manualQosProviderKeyCheckBox.checked) {
                                manualQosProviderKeyTextField.forceActiveFocus()
                            } else {
                                qosProviderKeyComboBox.forceActiveFocus()
                            }
                            return
                        }
                        const success = readerTesterDiaId.model.setQosProviderSelection(
                                          domainIdTextField.text,
                                          topicNameTextFieldId.text,
                                          readerTesterDiaId.topicType,
                                          readerTesterDiaId.entityType,
                                          readerTesterDiaId.qosProviderFilePath,
                                          profileKey)
                        if (success) {
                            readerTesterDiaId.close()
                        }
                        return
                    }

                    model.setQosSelection(
                        // General
                        domainIdTextField.text,
                        topicNameTextFieldId.text,
                        topicType,
                        entityType,

                        // Reader/Writer
                        endpointPolicies.ownership,
                        endpointPolicies.durability,
                        endpointPolicies.reliability,
                        endpointPolicies.maxBlockingTime,
                        endpointPolicies.xcdr1,
                        endpointPolicies.xcdr2,
                        endpointPolicies.typeConsistency,
                        endpointPolicies.ignoreSequenceBounds,
                        endpointPolicies.ignoreStringBounds,
                        endpointPolicies.ignoreMemberNames,
                        endpointPolicies.preventTypeWidening,
                        endpointPolicies.allowForceTypeValidation,
                        endpointPolicies.disallowForceTypeValidation,
                        endpointPolicies.history,
                        endpointPolicies.historyDepth,
                        endpointPolicies.destinationOrder,
                        endpointPolicies.liveliness,
                        endpointPolicies.leaseDuration,
                        endpointPolicies.lifespan,
                        endpointPolicies.deadline,
                        endpointPolicies.latencyBudget,
                        endpointPolicies.ownershipStrength,
                        endpointPolicies.autodispose,
                        endpointPolicies.autopurgeNoWriterDelay,
                        endpointPolicies.autopurgeDisposedDelay,
                        endpointPolicies.transportPriority,
                        endpointPolicies.maxSamples,
                        endpointPolicies.maxInstances,
                        endpointPolicies.maxSamplesPerInstance,
                        endpointPolicies.minimumSeparation,
                        endpointPolicies.ignoreLocal,
                        endpointPolicies.userData,
                        endpointPolicies.entityName,
                        endpointPolicies.propertyKey,
                        endpointPolicies.propertyValue,
                        endpointPolicies.propertyPropagate,
                        endpointPolicies.binaryPropertyKey,
                        endpointPolicies.binaryPropertyValue,
                        endpointPolicies.binaryPropertyPropagate,
                        endpointPolicies.serviceCleanupDelay,
                        endpointPolicies.serviceHistory,
                        endpointPolicies.serviceHistoryDepth,
                        endpointPolicies.serviceMaxSamples,
                        endpointPolicies.serviceMaxInstances,
                        endpointPolicies.serviceMaxSamplesPerInstance,

                        // Pub/Sub
                        partitionsField.names(),
                        accessScopeChoice.value,
                        coherentAccessFlag.value,
                        orderedAccessFlag.value,
                        groupDataField.value,

                        // Topic
                        topicPolicies.ownership,
                        topicPolicies.durability,
                        topicPolicies.reliability,
                        topicPolicies.maxBlockingTime,
                        topicPolicies.xcdr1,
                        topicPolicies.xcdr2,
                        topicPolicies.history,
                        topicPolicies.historyDepth,
                        topicPolicies.destinationOrder,
                        topicPolicies.liveliness,
                        topicPolicies.leaseDuration,
                        topicPolicies.lifespan,
                        topicPolicies.deadline,
                        topicPolicies.latencyBudget,
                        topicPolicies.transportPriority,
                        topicPolicies.maxSamples,
                        topicPolicies.maxInstances,
                        topicPolicies.maxSamplesPerInstance,
                        topicPolicies.userData,
                        topicPolicies.serviceCleanupDelay,
                        topicPolicies.serviceHistory,
                        topicPolicies.serviceHistoryDepth,
                        topicPolicies.serviceMaxSamples,
                        topicPolicies.serviceMaxInstances,
                        topicPolicies.serviceMaxSamplesPerInstance,

                        // Participant: always the default one
                        true,
                        "",
                        true
                    )
                    readerTesterDiaId.close()
                }
            }
        }
    }

    Shortcut {
        sequences: ["Return", "Enter"]
        context: Qt.WindowShortcut
        enabled: readerTesterDiaId.opened && !qosProviderErrorDialog.visible
        onActivated: createEndpointButton.clicked()
    }

    FileDialog {
        id: qosProviderFileDialog
        currentFolder: StandardPaths.standardLocations(StandardPaths.HomeLocation)[0]
        fileMode: FileDialog.OpenFile
        nameFilters: [qsTrId("qos.provider.filter.xml"), qsTrId("qos.provider.filter.all")]
        title: qsTrId("qos.provider.file-dialog.title")
        onAccepted: {
            readerTesterDiaId.qosProviderFilePath = qmlUtils.toLocalFile(selectedFile)
            readerTesterDiaId.qosProviderKeys =
                    readerTesterDiaId.model.getQosProviderKeys(
                        readerTesterDiaId.qosProviderFilePath,
                        readerTesterDiaId.entityType)
            qosProviderKeyComboBox.currentIndex =
                    readerTesterDiaId.qosProviderKeys.length > 0 ? 0 : -1
            manualQosProviderKeyTextField.clear()
            manualQosProviderKeyCheckBox.checked =
                    readerTesterDiaId.qosProviderKeys.length === 0
        }
    }

    Connections {
        target: readerTesterDiaId.model
        ignoreUnknownSignals: true

        function onQosProviderError(message) {
            qosProviderErrorDialog.text = message
            qosProviderErrorDialog.open()
        }
    }

    MessageDialog {
        id: qosProviderErrorDialog
        title: qsTrId("qos.provider.dialog.title")
        buttons: MessageDialog.Ok
    }
}
