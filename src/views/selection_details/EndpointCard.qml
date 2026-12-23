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
import QtQuick.Controls
import QtQuick.Layouts

import org.eclipse.cyclonedds.insight
import "qrc:/src/views"
import "qrc:/src/views/elements"
import "qrc:/src/views/icons"

Item {
    id: card
    objectName: "endpointCard"

    required property bool isWriter
    required property var readerModel
    required property var writerModel
    required property int domainId

    signal createEndpointRequested(int entityType)
    required property string endpoint_key
    required property string endpoint_participant_key
    required property string endpoint_participant_instance_handle
    required property string endpoint_topic_name
    required property string endpoint_topic_type
    required property string endpoint_qos
    required property string endpoint_type_id
    required property string endpoint_hostname
    required property string endpoint_process_id
    required property string endpoint_process_name
    required property bool endpoint_is_own_process
    required property string addresses
    required property bool endpoint_has_qos_mismatch
    required property string endpoint_qos_mismatch_text
    required property var partitions
    required property bool has_partitions

    width: ListView.view ? ListView.view.width : 0
    height: surface.height + 6

    readonly property var ownerModel: card.isWriter ? testerModel : listenerModel
    // Created in Listener or Tester, so it can be deleted here.
    property bool isManagedEndpoint: false
    // Everything this app has created, the Shapes demo included.
    readonly property bool isOwnEndpoint: endpoint_is_own_process || isManagedEndpoint
    readonly property color ownerColor: Constants.endpointOwnerColor(rootWindow.isDarkMode)

    function refreshOwnership() {
        isManagedEndpoint = ownerModel
            && ownerModel.endpointIdForGuid(domainId, endpoint_key) !== ""
    }

    Component.onCompleted: refreshOwnership()
    onOwnerModelChanged: refreshOwnership()
    onDomainIdChanged: refreshOwnership()
    onEndpoint_keyChanged: refreshOwnership()

    Connections {
        target: card.ownerModel
        function onRowsInserted() { card.refreshOwnership() }
        function onRowsRemoved() { card.refreshOwnership() }
        function onModelReset() { card.refreshOwnership() }
        function onDataChanged() { card.refreshOwnership() }
    }

    readonly property string endpointDetails:
        "Key: " + endpoint_key
        + "\nParticipant Key: " + endpoint_participant_key
        + "\nInstance Handle: " + endpoint_participant_instance_handle
        + "\nHostname: " + endpoint_hostname
        + "\nAddresses: " + addresses.replace(/,\s*/g, "\n  ")
        + "\nTopic Name: " + endpoint_topic_name
        + "\nTopic Type: " + endpoint_topic_type
        + endpoint_qos_mismatch_text
        + "\nQos:\n" + endpoint_qos
        + "\nType Id: " + endpoint_type_id

    function openDetails(globalPosition) {
        if (detailWindow.visible) {
            detailWindow.raise()
            return
        }
        detailWindow.x = globalPosition.x - detailWindow.width / 2
        detailWindow.y = globalPosition.y
        detailWindow.visible = true
    }

    readonly property bool pickedForComparison: endpointCompareModel.first.key === endpoint_key
                                                && endpointCompareModel.first.domainId === domainId

    function pickForComparison() {
        endpointCompareModel.pick(isWriter ? writerModel : readerModel, endpoint_key)
    }

    function openContextMenu() {
        refreshOwnership()
        const menu = isManagedEndpoint ? managedEndpointMenu : endpointMenu
        menu.popup()
    }

    Action {
        id: createReaderAction
        text: qsTrId("listener.create.reader")
        onTriggered: card.createEndpointRequested(3)
    }

    Action {
        id: createWriterAction
        text: qsTrId("tester.create.writer")
        onTriggered: card.createEndpointRequested(4)
    }

    Action {
        id: compareAction
        text: qsTrId("compare.with")
        onTriggered: card.pickForComparison()
    }

    Menu {
        id: endpointMenu
        objectName: "endpointContextMenu"

        MenuItem {
            objectName: "createReaderAction"
            action: createReaderAction
        }

        MenuItem {
            objectName: "createWriterAction"
            action: createWriterAction
        }

        MenuItem {
            objectName: "compareAction"
            action: compareAction
        }
    }

    // Keep native menu contents stable while the platform tracks hover and selection.
    Menu {
        id: managedEndpointMenu
        objectName: "managedEndpointContextMenu"

        MenuItem {
            objectName: "createReaderAction"
            action: createReaderAction
        }

        MenuItem {
            objectName: "createWriterAction"
            action: createWriterAction
        }

        MenuItem {
            objectName: "compareAction"
            action: compareAction
        }

        MenuSeparator {}

        MenuItem {
            objectName: "deleteEndpointAction"
            text: qsTrId("endpoint.delete")
            onTriggered: {
                if (card.isWriter) {
                    testerModel.deleteEndpoint(card.domainId, card.endpoint_key)
                } else {
                    listenerModel.deleteEndpoint(card.domainId, card.endpoint_key)
                }
            }
        }
    }

    Rectangle {
        id: surface
        // Leaves room for the scroll bar of the list.
        width: parent.width - 16
        x: 1
        height: rowLayout.implicitHeight + 11
        radius: Constants.controlRadius
        color: cardMouseArea.pressed
               ? Constants.endpointCardPressedColor
               : cardMouseArea.containsMouse
                 ? Constants.endpointCardHoverColor
                 : Constants.cardBackgroundColor(rootWindow.isDarkMode)
        border.width: card.pickedForComparison ? 2 : 1
        border.color: card.pickedForComparison
                      ? Constants.accentColor
                      : card.endpoint_has_qos_mismatch
                      ? Constants.warningColor
                      : Constants.designBorderColor(rootWindow.isDarkMode)

        Bevel {
            shown: !card.pickedForComparison && !card.endpoint_has_qos_mismatch
        }

        Rectangle {
            objectName: "endpointOwnerStripe"
            anchors.left: parent.left
            anchors.top: parent.top
            anchors.bottom: parent.bottom
            anchors.leftMargin: 2
            anchors.topMargin: Constants.controlRadius
            anchors.bottomMargin: Constants.controlRadius
            width: 3
            radius: 1.5
            color: card.ownerColor
            visible: card.isOwnEndpoint
        }

        MouseArea {
            id: cardMouseArea
            anchors.fill: parent
            hoverEnabled: true
            acceptedButtons: Qt.LeftButton | Qt.RightButton
            cursorShape: Qt.PointingHandCursor
            onClicked: (mouse) => {
                if (mouse.button === Qt.RightButton)
                    card.openContextMenu()
                else if (endpointCompareModel.active)
                    card.pickForComparison()
                else
                    card.openDetails(mapToGlobal(mouse.x, mouse.y))
            }
        }

        ColumnLayout {
            id: rowLayout
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.leftMargin: 12
            anchors.rightMargin: 4
            anchors.topMargin: 4
            spacing: 3

            RowLayout {
                Layout.fillWidth: true
                spacing: 7

                Label {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    text: card.endpoint_process_name.length > 0
                          ? card.endpoint_process_name
                          : qsTrId("entity.process.unknown")
                    font.bold: true
                    elide: Text.ElideRight
                }

                Label {
                    objectName: "endpointPid"
                    text: card.endpoint_process_id.length > 0
                          ? qsTrId("entity.pid.value").arg(card.endpoint_process_id)
                          : ""
                    visible: text.length > 0
                    color: Constants.secondaryTextColor(rootWindow.isDarkMode)
                }

                // Hover for a preview of everything, click to keep it open in a window.
                IconActionButton {
                    id: infoButton
                    objectName: "endpointInfo"
                    implicitWidth: 24
                    implicitHeight: 24
                    icon: "info"
                    tooltipText: card.endpointDetails
                    onClicked: card.openDetails(mapToGlobal(width / 2, height))
                }
            }

            RowLayout {
                Layout.fillWidth: true
                // Room for both badges, so that every card has the same height.
                Layout.preferredHeight: 39
                spacing: 7

                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    Layout.alignment: Qt.AlignTop
                    spacing: 4

                    Label {
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0
                        text: card.endpoint_hostname
                        elide: Text.ElideRight
                        font.pixelSize: Constants.bodyFontSize
                        color: Constants.secondaryTextColor(rootWindow.isDarkMode)
                    }
                    Label {
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0
                        text: card.endpoint_key
                        elide: Text.ElideMiddle
                        font.pixelSize: Constants.captionFontSize
                        color: Constants.mutedForegroundColor(rootWindow.isDarkMode)
                    }
                }

                ColumnLayout {
                    Layout.alignment: Qt.AlignTop | Qt.AlignRight
                    spacing: 3

                    Rectangle {
                        objectName: "endpointOwnerBadge"
                        Layout.preferredWidth: ownerLabel.implicitWidth + 12
                        Layout.alignment: Qt.AlignRight
                        Layout.preferredHeight: 18
                        radius: Constants.badgeRadius
                        color: Qt.rgba(card.ownerColor.r, card.ownerColor.g, card.ownerColor.b,
                                       rootWindow.isDarkMode ? 0.18 : 0.1)
                        border.color: Qt.rgba(card.ownerColor.r, card.ownerColor.g, card.ownerColor.b, 0.4)
                        visible: card.isOwnEndpoint

                        Label {
                            id: ownerLabel
                            objectName: "endpointOwnerLabel"
                            anchors.centerIn: parent
                            text: qsTrId("endpoint.own.process")
                            color: card.ownerColor
                            font.pixelSize: Constants.captionFontSize
                            font.bold: true
                        }
                    }

                    Rectangle {
                        objectName: "endpointMismatchBadge"
                        Layout.preferredWidth: mismatchLabel.implicitWidth + 12
                        Layout.alignment: Qt.AlignRight
                        Layout.preferredHeight: 18
                        radius: Constants.badgeRadius
                        color: Constants.warningColor
                        visible: card.endpoint_has_qos_mismatch

                        Label {
                            id: mismatchLabel
                            anchors.centerIn: parent
                            text: qsTrId("endpoint.qos.mismatch")
                            color: Constants.textOnWarningColor
                            font.pixelSize: Constants.captionFontSize
                            font.bold: true
                        }
                    }
                }
            }

            // The whole width, because there are often several long addresses.
            // All of them are in the preview of the info button.
            Label {
                objectName: "endpointAddresses"
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                text: card.addresses.replace(/,\s*/g, ", ")
                elide: Text.ElideRight
                font.pixelSize: Constants.bodyFontSize
                color: Constants.secondaryTextColor(rootWindow.isDarkMode)
            }

            // Click a partition to mark the matching readers and writers.
            Flickable {
                Layout.fillWidth: true
                Layout.preferredHeight: 18
                contentWidth: partitionRow.width
                contentHeight: height
                boundsBehavior: Flickable.StopAtBounds
                clip: true
                visible: card.has_partitions

                Row {
                    id: partitionRow
                    spacing: 5

                    Repeater {
                        model: card.partitions

                        Rectangle {
                            height: 18
                            width: partitionLabel.implicitWidth + 12
                            radius: 4
                            color: partition_matched
                                   ? Constants.partitionMatchColor
                                   : Constants.chipColor
                            border.width: partition_selected ? 2 : 1
                            border.color: partition_selected
                                          ? Constants.warningColor
                                          : partition_matched ? Constants.partitionMatchBorderColor
                                                              : Constants.partitionBorderColor

                            Label {
                                id: partitionLabel
                                anchors.centerIn: parent
                                text: partition_name
                            }

                            MouseArea {
                                anchors.fill: parent
                                cursorShape: Qt.PointingHandCursor
                                onClicked: {
                                    if (partition_selected) {
                                        card.readerModel.clearPartitionMatching()
                                        card.writerModel.clearPartitionMatching()
                                    } else if (card.isWriter) {
                                        card.readerModel.setSelectedPartition(partition_name, "")
                                        card.writerModel.setSelectedPartition(
                                            partition_name, card.endpoint_key)
                                    } else {
                                        card.readerModel.setSelectedPartition(
                                            partition_name, card.endpoint_key)
                                        card.writerModel.setSelectedPartition(partition_name, "")
                                    }
                                }
                            }
                        }
                    }
                }
            }

            Label {
                visible: !card.has_partitions
                Layout.preferredHeight: 18
                text: qsTrId("endpoint.no.partition")
                verticalAlignment: Text.AlignVCenter
                font.pixelSize: Constants.bodyFontSize
                color: Constants.mutedForegroundColor(rootWindow.isDarkMode)
            }
        }
    }

    EndpointDetailWindow {
        id: detailWindow
        title: (card.isWriter
                ? qsTrId("entity.writer.value")
                : qsTrId("entity.reader.value")).arg(card.endpoint_key)
        endpointText: card.endpointDetails
        structured: true
        isWriter: card.isWriter
        endpointKey: card.endpoint_key
        participantKey: card.endpoint_participant_key
        instanceHandle: card.endpoint_participant_instance_handle
        topicName: card.endpoint_topic_name
        topicType: card.endpoint_topic_type
        typeId: card.endpoint_type_id
        hostname: card.endpoint_hostname
        processId: card.endpoint_process_id
        processName: card.endpoint_process_name
        addresses: card.addresses
        qos: card.endpoint_qos
        hasQosMismatch: card.endpoint_has_qos_mismatch
        qosMismatchText: card.endpoint_qos_mismatch_text
    }
}
