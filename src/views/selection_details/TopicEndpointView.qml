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

import QtQuick
import QtQuick.Window
import QtQuick.Controls
import QtQuick.Layouts

import org.eclipse.cyclonedds.insight
import "qrc:/src/views"
import "qrc:/src/views/elements"
import "qrc:/src/views/icons"


Rectangle {
    id: topicEndpointView
    color: Constants.mainContentColor(rootWindow.isDarkMode)

    property int domainId
    property string topicName
    property bool hasQosMismatch: false
    property int writerCount: 0
    property int readerCount: 0
    // Until then it is not known whether there are endpoints.
    property bool writersLoaded: false
    property bool readersLoaded: false

    // Entity type to create once both endpoint lists are known, 0 = none.
    property int pendingCreateEntityType: 0

    function requestCreateEndpoint(entityType) {
        pendingCreateEntityType = entityType
        openPendingCreateEndpoint()
    }

    function openPendingCreateEndpoint() {
        if (pendingCreateEntityType === 0
                || !endpointWriterModel.isEndpointsLoaded()
                || !endpointReaderModel.isEndpointsLoaded())
            return
        const entityType = pendingCreateEntityType
        pendingCreateEntityType = 0
        createEndpoint(entityType)
    }

    // With an endpoint, the dialog starts with its type and QoS.
    function createEndpoint(entityType, endpointType, endpointKey) {
        const topicTypes = (endpointType ? [endpointType] : [])
            .concat(endpointWriterModel.getAllTopicTypes(), endpointReaderModel.getAllTopicTypes())
        const uniqueTypes = topicTypes.filter((type, index) => topicTypes.indexOf(type) === index)
        readerTesterDialogId.setTypes(domainId, topicName, uniqueTypes, entityType)
        readerTesterDialogId.setQosSources(endpointWriterModel, endpointReaderModel, endpointKey ?? "")
        readerTesterDialogId.open()
    }

    readonly property color secondaryTextColor: Constants.secondaryTextColor(rootWindow.isDarkMode)

    EndpointModel {
        id: endpointWriterModel
    }

    EndpointModel {
        id: endpointReaderModel
    }

    Connections {
        target: endpointWriterModel
        function onTopicHasQosMismatchSignal(mismatch) {
            topicEndpointView.hasQosMismatch = mismatch
        }

        function onTotalEndpointsSignal(count) {
            topicEndpointView.writerCount = count
        }

        function onEndpointsLoadedSignal() {
            topicEndpointView.writersLoaded = true
            topicEndpointView.openPendingCreateEndpoint()
        }
    }

    Connections {
        target: endpointReaderModel
        function onTopicHasQosMismatchSignal(mismatch) {
            topicEndpointView.hasQosMismatch = mismatch
        }

        function onTotalEndpointsSignal(count) {
            topicEndpointView.readerCount = count
        }

        function onEndpointsLoadedSignal() {
            topicEndpointView.readersLoaded = true
            topicEndpointView.openPendingCreateEndpoint()
        }
    }

    Component.onCompleted: {
        console.log("TopicEndpointView for topic:", topicName, ", domainId:", domainId)
        endpointWriterModel.setDomainId(parseInt(domainId), topicName, 4)
        endpointReaderModel.setDomainId(parseInt(domainId), topicName, 3)
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Constants.pageMargin

        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0

            RowLayout {
                Layout.fillWidth: true
                Layout.bottomMargin: 14
                spacing: 9

                DetailBadge {
                    kind: "topic"
                }
                Label {
                    Layout.maximumWidth: Math.ceil(implicitWidth) + 2
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    text: topicName
                    font.pixelSize: Constants.pageTitleFontSize
                    font.bold: true
                    elide: Text.ElideMiddle
                }
                Label {
                    Layout.alignment: Qt.AlignBaseline
                    text: qsTrId("entity.domain.value").arg(domainId)
                    color: topicEndpointView.secondaryTextColor
                }
                WarningTriangle {
                    id: warning_triangle
                    Layout.preferredHeight: 26
                    Layout.preferredWidth: 26
                    enableTooltip: true
                    tooltipText: qsTrId("endpoint.qos.mismatch.detected")
                    visible: topicEndpointView.hasQosMismatch
                }
                Item {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                }
                HeaderButton {
                    objectName: "topicCompare"
                    symbol: "compare"
                    text: qsTrId("compare.start")
                    enabled: !endpointCompareModel.active
                    onClicked: endpointCompareModel.start()
                }
                HeaderButton {
                    objectName: "topicCreateReader"
                    symbol: "plus"
                    text: qsTrId("entity.reader")
                    Accessible.name: qsTrId("listener.create.reader")
                    onClicked: topicEndpointView.createEndpoint(3)
                }
                HeaderButton {
                    objectName: "topicCreateWriter"
                    symbol: "plus"
                    text: qsTrId("entity.writer")
                    Accessible.name: qsTrId("tester.create.writer")
                    onClicked: topicEndpointView.createEndpoint(4)
                }
            }

            // Stays while another topic is selected, so endpoints of two topics can be compared.
            Rectangle {
                objectName: "compareBar"
                visible: endpointCompareModel.active
                Layout.fillWidth: true
                Layout.bottomMargin: 12
                implicitHeight: compareBarLayout.implicitHeight + 12
                radius: Constants.controlRadius
                color: Qt.alpha(Constants.accentColor, rootWindow.isDarkMode ? 0.3 : 0.1)
                border.width: 1
                border.color: Constants.accentColor

                RowLayout {
                    id: compareBarLayout
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.leftMargin: 12
                    anchors.rightMargin: 6
                    spacing: 9

                    Label {
                        objectName: "compareHint"
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0
                        wrapMode: Text.Wrap
                        text: endpointCompareModel.first.key === undefined
                              ? qsTrId("compare.pick.first") : qsTrId("compare.pick.second")
                    }
                    HeaderButton {
                        objectName: "compareCancel"
                        text: qsTrId("general.cancel")
                        onClicked: endpointCompareModel.cancel()
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true

                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.preferredWidth: 1
                    spacing: 8

                    RowLayout {
                        Layout.fillWidth: true

                        Label {
                            text: qsTrId("topic.writers")
                            font.pixelSize: 14
                            font.bold: true
                        }

                        Rectangle {
                            Layout.preferredWidth: writerCountLabel.implicitWidth + 12
                            Layout.preferredHeight: 20
                            radius: 10
                            color: Constants.infoBadgeColor

                            Label {
                                id: writerCountLabel
                                anchors.centerIn: parent
                                text: writerCount
                                font.bold: true
                                color: Constants.infoBadgeTextColor
                            }
                        }

                        Item {
                            Layout.fillWidth: true
                        }
                    }

                    ListView {
                        id: listViewWriter
                        model: endpointWriterModel
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        interactive: true
                        ScrollBar.vertical: ScrollBar {
                            policy: ScrollBar.AsNeeded
                        }

                        Label {
                            objectName: "writersHint"
                            visible: topicEndpointView.writersLoaded && topicEndpointView.writerCount === 0
                            width: parent.width
                            wrapMode: Text.Wrap
                            text: qsTrId("topic.writers.empty")
                            color: Constants.hintTextColor
                        }

                        delegate: EndpointCard {
                            domainId: topicEndpointView.domainId
                            onCreateEndpointRequested: (entityType) => topicEndpointView.createEndpoint(
                                entityType, endpoint_topic_type, endpoint_key)
                            isWriter: true
                            readerModel: endpointReaderModel
                            writerModel: endpointWriterModel
                        }
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.preferredWidth: 1
                    spacing: 8

                    RowLayout {
                        Layout.fillWidth: true

                        Label {
                            text: qsTrId("topic.readers")
                            font.pixelSize: 14
                            font.bold: true
                        }

                        Rectangle {
                            Layout.preferredWidth: readerCountLabel.implicitWidth + 12
                            Layout.preferredHeight: 20
                            radius: 10
                            color: Constants.accentBadgeColor

                            Label {
                                id: readerCountLabel
                                anchors.centerIn: parent
                                text: readerCount
                                font.bold: true
                                color: Constants.accentColor
                            }
                        }

                        Item {
                            Layout.fillWidth: true
                        }
                    }

                    ListView {
                        id: listViewReader
                        model: endpointReaderModel
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        interactive: true

                        ScrollBar.vertical: ScrollBar {
                            policy: ScrollBar.AsNeeded
                        }

                        Label {
                            objectName: "readersHint"
                            visible: topicEndpointView.readersLoaded && topicEndpointView.readerCount === 0
                            width: parent.width
                            wrapMode: Text.Wrap
                            text: qsTrId("topic.readers.empty")
                            color: Constants.hintTextColor
                        }

                        delegate: EndpointCard {
                            domainId: topicEndpointView.domainId
                            onCreateEndpointRequested: (entityType) => topicEndpointView.createEndpoint(
                                entityType, endpoint_topic_type, endpoint_key)
                            isWriter: false
                            readerModel: endpointReaderModel
                            writerModel: endpointWriterModel
                        }
                    }
                }
            }
        }
    }
}
