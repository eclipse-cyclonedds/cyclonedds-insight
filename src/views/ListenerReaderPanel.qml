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
import "qrc:/src/views/elements"
import "qrc:/src/views/icons"

// The listener's readers, grouped by domain.
Rectangle {
    id: panel

    signal collapseRequested()

    radius: Constants.cardRadius
    border.width: 1
    border.color: Constants.designBorderColor(rootWindow.isDarkMode)
    color: Constants.cardBackgroundColor(rootWindow.isDarkMode)

    component RowButton: SidebarIconButton {
        implicitWidth: 26
        implicitHeight: 24
        iconSize: 15
        showToolTip: false
    }

    EndpointDetailWindow {
        id: qosWindow
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 8
        spacing: 8

        RowLayout {
            Layout.fillWidth: true
            spacing: 2

            RowButton {
                objectName: "listenerReadersCollapse"
                symbol: "expand"
                toolTipText: qsTrId("listener.readers.panel.hide")
                onClicked: panel.collapseRequested()
            }
            Label {
                Layout.fillWidth: true
                Layout.leftMargin: 4
                text: qsTrId("listener.readers.title")
                font.bold: true
                elide: Text.ElideRight
            }
            RowButton {
                objectName: "listenerReadersStopAll"
                enabled: listenerModel.count > 0
                opacity: enabled ? 1 : 0.4
                symbol: listenerModel.allStopped ? "play" : "pause"
                toolTipText: listenerModel.allStopped ? qsTrId("listener.readers.start.all")
                                                      : qsTrId("listener.readers.stop.all")
                onClicked: listenerModel.allStopped ? listenerModel.startAllReaders()
                                                    : listenerModel.stopAllReaders()
            }
            RowButton {
                objectName: "listenerReadersShowAll"
                symbol: listenerModel.allChecked || listenerModel.count === 0 ? "eye" : "eye-off"
                toolTipText: listenerModel.allChecked ? qsTrId("listener.readers.deselect.all")
                                                      : qsTrId("listener.readers.select.all")
                onClicked: {
                    if (listenerModel.allChecked) {
                        listenerModel.setAllChecked(false)
                    } else {
                        listenerModel.setAllChecked(true)
                        // Also shows messages of readers deleted while they were hidden.
                        receiverProxyModel.clearHiddenReaderIds()
                    }
                }
            }
            RowButton {
                objectName: "listenerReadersDeleteAll"
                enabled: listenerModel.count > 0
                opacity: enabled ? 1 : 0.4
                symbol: "delete"
                toolTipText: qsTrId("listener.readers.delete.all")
                onClicked: listenerModel.deleteAllReaders()
            }
        }

        SidebarSearchField {
            objectName: "listenerReaderSearch"
            showToolTips: false
            Layout.fillWidth: true
            placeholderText: qsTrId("sidebar.search.enter")
            onSearchChanged: text => readerGroupModel.setSearchText(text)
        }

        ListView {
            id: readerList
            objectName: "listenerReaderList"
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            model: readerGroupModel

            delegate: Item {
                id: readerRow

                required property int index
                required property bool isGroup
                required property int domainId
                required property string readerId
                required property string topicName
                required property string topicType
                required property bool stoppedReader
                required property bool isChecked
                required property bool expanded
                required property string qos

                readonly property color nameColor: isChecked
                                                   ? (rootWindow.isDarkMode ? "#eeeeee" : "#262626")
                                                   : Constants.mutedForegroundColor(rootWindow.isDarkMode)

                function toggle() {
                    if (isGroup)
                        readerGroupModel.toggleGroup(domainId)
                    else
                        readerGroupModel.toggleDetails(readerId)
                }

                width: readerList.width - (readerScrollBar.visible ? readerScrollBar.width : 0)
                height: isGroup ? 28 : details.y + details.height + 6

                Rectangle {
                    anchors.fill: parent
                    radius: Constants.controlRadius
                    visible: rowHover.hovered
                    color: rootWindow.isDarkMode ? "#363636" : "#ececec"
                }
                HoverHandler {
                    id: rowHover
                }

                RowLayout {
                    id: titleRow
                    x: readerRow.isGroup ? 0 : 8
                    width: parent.width - x - 2
                    height: 28
                    spacing: 2

                    RowButton {
                        objectName: "readerToggle-" + readerRow.index
                        Layout.preferredWidth: 22
                        symbol: readerRow.expanded ? "chevron-down" : "chevron-right"
                        toolTipText: readerRow.isGroup
                                     ? (readerRow.expanded ? qsTrId("listener.domain.collapse")
                                                           : qsTrId("listener.domain.expand"))
                                     : readerRow.expanded ? qsTrId("listener.reader.details.hide")
                                                          : qsTrId("listener.reader.details.show")
                        onClicked: readerRow.toggle()
                    }

                    Rectangle {
                        visible: !readerRow.isGroup
                        Layout.rightMargin: 4
                        implicitWidth: 7
                        implicitHeight: 7
                        radius: 3.5
                        color: readerRow.stoppedReader ? Constants.warningColor : Constants.successColor
                    }

                    Label {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        verticalAlignment: Text.AlignVCenter
                        text: readerRow.isGroup ? "Domain " + readerRow.domainId : readerRow.topicName
                        font.bold: true
                        elide: Text.ElideRight
                        color: readerRow.nameColor

                        TapHandler {
                            onTapped: readerRow.toggle()
                        }
                    }

                    RowButton {
                        objectName: "readerStop-" + readerRow.index
                        symbol: readerRow.stoppedReader ? "play" : "pause"
                        toolTipText: readerRow.isGroup
                                     ? (readerRow.stoppedReader ? qsTrId("listener.domain.start")
                                                                : qsTrId("listener.domain.stop")).arg(readerRow.domainId)
                                     : readerRow.stoppedReader ? qsTrId("listener.reader.start")
                                                               : qsTrId("listener.reader.stop")
                        onClicked: {
                            if (readerRow.isGroup)
                                listenerModel.setDomainStopped(readerRow.domainId, !readerRow.stoppedReader)
                            else if (readerRow.stoppedReader)
                                listenerModel.startReader(readerRow.readerId)
                            else
                                listenerModel.stopReader(readerRow.readerId)
                        }
                    }
                    RowButton {
                        objectName: "readerShow-" + readerRow.index
                        symbol: readerRow.isChecked ? "eye" : "eye-off"
                        toolTipText: readerRow.isGroup
                                     ? (readerRow.isChecked ? qsTrId("listener.domain.hide")
                                                            : qsTrId("listener.domain.show")).arg(readerRow.domainId)
                                     : readerRow.isChecked ? qsTrId("listener.reader.hide")
                                                           : qsTrId("listener.reader.show")
                        onClicked: {
                            if (readerRow.isGroup)
                                listenerModel.setDomainChecked(readerRow.domainId, !readerRow.isChecked)
                            else
                                listenerModel.setChecked(readerRow.readerId, !readerRow.isChecked)
                        }
                    }
                    RowButton {
                        objectName: "readerDelete-" + readerRow.index
                        // Keeps its space in headings, so the other buttons stay aligned.
                        opacity: readerRow.isGroup ? 0 : 1
                        enabled: !readerRow.isGroup
                        symbol: "close"
                        toolTipText: qsTrId("listener.reader.delete")
                        onClicked: listenerModel.deleteReader(readerRow.readerId)
                    }
                }

                // Says what the name above stands for, and tells readers of one topic apart.
                ColumnLayout {
                    id: details
                    visible: !readerRow.isGroup
                    x: 45
                    y: titleRow.height - 3
                    width: parent.width - x - 6
                    spacing: 2

                    Repeater {
                        model: readerRow.isGroup ? []
                             : !readerRow.expanded
                               ? [[qsTrId("listener.reader.type"), readerRow.topicType]]
                               : [[qsTrId("entity.topic"), readerRow.topicName],
                                  [qsTrId("listener.reader.type"), readerRow.topicType],
                                  ["Domain", String(readerRow.domainId)]]

                        delegate: Item {
                            required property var modelData
                            Layout.fillWidth: true
                            implicitHeight: detailValue.implicitHeight

                            Label {
                                id: detailLabel
                                width: readerRow.expanded ? 48 : implicitWidth
                                text: parent.modelData[0]
                                elide: Text.ElideRight
                                font.pixelSize: Constants.captionFontSize
                                color: Constants.mutedForegroundColor(rootWindow.isDarkMode)
                            }
                            Label {
                                id: detailValue
                                anchors.left: detailLabel.right
                                anchors.leftMargin: 6
                                anchors.right: parent.right
                                text: parent.modelData[1]
                                // Type names have no spaces, so they wrap anywhere.
                                wrapMode: readerRow.expanded ? Text.WrapAnywhere : Text.NoWrap
                                elide: readerRow.expanded ? Text.ElideNone : Text.ElideRight
                                font.pixelSize: Constants.captionFontSize
                                color: Constants.secondaryTextColor(rootWindow.isDarkMode)
                            }
                        }
                    }

                    // The complete QoS, as in the topic overview: hover to read, click to keep it open.
                    Rectangle {
                        id: qosButton
                        objectName: "readerQos-" + readerRow.index
                        visible: readerRow.expanded && readerRow.qos.length > 0
                        Layout.topMargin: 3
                        implicitWidth: qosLabel.implicitWidth + 12
                        implicitHeight: 18
                        radius: 4
                        color: qosMouseArea.containsMouse
                               ? (rootWindow.isDarkMode ? "#444444" : "#d9d9d9")
                               : (rootWindow.isDarkMode ? "#292929" : "#eeeeee")
                        border.width: 1
                        border.color: rootWindow.isDarkMode ? "#666666" : "#b5b5b5"

                        Label {
                            id: qosLabel
                            anchors.centerIn: parent
                            text: "QoS"
                            color: Constants.mutedForegroundColor(rootWindow.isDarkMode)
                        }
                        MouseArea {
                            id: qosMouseArea
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                const position = mapToGlobal(width / 2, height)
                                qosWindow.title = readerRow.topicName
                                qosWindow.endpointText = qosPreview.text
                                if (qosWindow.visible) {
                                    qosWindow.raise()
                                    return
                                }
                                qosWindow.x = position.x - qosWindow.width / 2
                                qosWindow.y = position.y
                                qosWindow.visible = true
                            }
                        }
                        ToolTip {
                            id: qosPreview
                            objectName: "readerQosPreview"
                            visible: qosMouseArea.containsMouse
                            delay: 400
                            width: Math.min(implicitWidth, 620, rootWindow.width - 24)
                            text: qsTrId("shapes.qos.value").arg(readerRow.qos)
                            contentItem: Label {
                                text: qosPreview.text
                                wrapMode: Text.Wrap
                            }
                            background: Rectangle {
                                border.color: Constants.borderColor(rootWindow.isDarkMode)
                                border.width: 1
                                color: Constants.cardBackgroundColor(rootWindow.isDarkMode)
                                radius: Constants.controlRadius
                            }
                        }
                    }
                }
            }

            ScrollBar.vertical: ScrollBar {
                id: readerScrollBar
            }

            Label {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.margins: 8
                visible: listenerModel.count === 0
                text: qsTrId("listener.readers.empty")
                wrapMode: Text.Wrap
                color: Constants.secondaryTextColor(rootWindow.isDarkMode)
            }
        }
    }
}
