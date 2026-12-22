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
import QtQuick.Controls.Basic as Basic
import QtQuick.Layouts
import "qrc:/src/views"
import "qrc:/src/views/icons"
import "qrc:/src/views/nodes/SpeedFormat.js" as SpeedFormat

Item {
    id: panel
    property bool expanded: false
    property var entries: []
    // Apart from the entries, so that new speeds do not rebuild the list.
    property var speeds: ({})
    property bool speedEnabled: false
    property string speedUnit: ""
    property string selectedNodeKey: ""
    property alias metric: metricComboBox.currentIndex
    readonly property bool sortedBySpeed: metric > 3
    readonly property string speedField: metric === 4 ? "sent" : "received"
    readonly property bool showDomains: showDomainsCheckBox.checked
    readonly property var metricColors: [Constants.accentColor, Constants.successColor, Constants.graphThirdMetricColor]
    property string pendingNodeKey: ""
    readonly property real maximum: !entries.length ? 0 : sortedBySpeed ? speedOf(entries[0].key) : entries[0].value
    signal nodeSelected(string key)
    signal speedsRequested()

    // Speeds change all the time. As long as the order is the same, the list is
    // not rebuilt, and otherwise it keeps its position.
    function setEntries(rows) {
        if (sortedBySpeed && rows.length === entries.length
                && rows.every((row, i) => row.key === entries[i].key && row.color === entries[i].color
                                          && row.participants === entries[i].participants
                                          && row.endpoints === entries[i].endpoints
                                          && row.topics === entries[i].topics))
            return
        const position = rankingList.contentY
        entries = rows
        if (sortedBySpeed) {
            rankingList.forceLayout()
            rankingList.contentY = Math.max(0, Math.min(position, rankingList.contentHeight - rankingList.height))
        }
    }

    function speedOf(key) {
        return speeds[key] ? speeds[key][speedField] : 0
    }

    function showNode(key, isDomain) {
        pendingNodeKey = key
        if (isDomain) showDomainsCheckBox.checked = true
        expanded = true
        Qt.callLater(revealPendingNode)
    }

    function revealPendingNode() {
        if (!expanded || !pendingNodeKey) return
        for (var i = 0; i < entries.length; ++i) {
            if (entries[i].key === pendingNodeKey) {
                rankingList.positionViewAtIndex(i, ListView.Contain)
                pendingNodeKey = ""
                return
            }
        }
    }

    onEntriesChanged: if (pendingNodeKey) Qt.callLater(revealPendingNode)
    onSelectedNodeKeyChanged: if (!selectedNodeKey) pendingNodeKey = ""

    visible: expanded
    width: Math.min(320, parent.width * 0.4)

    Rectangle {
        anchors.fill: parent
        color: Constants.cardBackgroundColor(rootWindow.isDarkMode)
        border.color: Constants.designBorderColor(rootWindow.isDarkMode)
        radius: Constants.cardRadius
    }
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 12
        spacing: 12
        Basic.Button {
            id: toggleButton
            objectName: "closeNodeStatisticsButton"
            Layout.fillWidth: true
            flat: true
            text: qsTrId("statistics")
            onClicked: panel.expanded = false
            contentItem: RowLayout {
                spacing: 8
                ChevronIcon {
                    direction: "right"
                    iconColor: Constants.mutedForegroundColor(rootWindow.isDarkMode)
                }
                Label {
                    text: toggleButton.text
                    font.bold: true
                    color: Constants.strongTextColor
                }
                Item { Layout.fillWidth: true }
            }
        }
        ComboBox {
            id: metricComboBox
            objectName: "nodeStatisticsMetricComboBox"
            Layout.fillWidth: true
            model: [qsTrId("entity.participants"), qsTrId("entity.endpoints"), qsTrId("entity.topics"), qsTrId("node.statistics.combined"),
                    qsTrId("node.speeds.sent"), qsTrId("node.speeds.received")]
            currentIndex: 3
            onActivated: if (panel.sortedBySpeed && !panel.speedEnabled) panel.speedsRequested()
        }
        CheckBox {
            id: showDomainsCheckBox
            objectName: "nodeStatisticsShowDomainsCheckBox"
            text: qsTrId("node.statistics.show.domains")
            checked: true
        }
        Flow {
            visible: panel.metric === 3
            Layout.fillWidth: true
            spacing: 8
            Repeater {
                model: [qsTrId("entity.participants"), qsTrId("entity.endpoints"), qsTrId("entity.topics")]
                Row {
                    required property int index
                    required property string modelData
                    spacing: 4
                    Rectangle {
                        width: 6; height: 6; radius: 3
                        anchors.verticalCenter: parent.verticalCenter
                        color: panel.metricColors[parent.index]
                    }
                    Label {
                        text: parent.modelData
                        font.pixelSize: 10
                        color: Constants.mutedForegroundColor(rootWindow.isDarkMode)
                    }
                }
            }
        }
        ListView {
            id: rankingList
            objectName: "nodeStatisticsRanking"
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            spacing: 4
            model: panel.entries
            ScrollBar.vertical: ScrollBar { id: rankingScrollBar }
            delegate: Basic.ItemDelegate {
                id: row
                required property var modelData
                objectName: "nodeStatisticRow_" + modelData.key
                width: Math.max(0, rankingList.width - Math.max(12, rankingScrollBar.width + 8))
                height: (modelData.hostName ? 76 : 60) + (panel.metric === 3 ? 20 : 0)
                        + (!speedsVisible ? 0 : speedsStacked ? 38 : 20)
                // Two values such as "1023.99 KB/s" do not fit next to each other in a narrow panel.
                readonly property bool speedsStacked: width < 210
                readonly property bool speedsVisible: panel.speedEnabled || panel.sortedBySpeed
                readonly property var speed: panel.speeds[modelData.key]
                onClicked: panel.nodeSelected(modelData.key)
                background: Rectangle {
                    radius: Constants.controlRadius
                    color: row.modelData.key === panel.selectedNodeKey
                         ? Qt.rgba(row.modelData.color.r, row.modelData.color.g, row.modelData.color.b, 0.16)
                         : row.hovered ? Constants.mainContentColor(rootWindow.isDarkMode) : "transparent"
                }
                contentItem: ColumnLayout {
                    spacing: 4
                    RowLayout {
                        Layout.fillWidth: true
                        Label {
                            Layout.fillWidth: true
                            text: row.modelData.name
                            textFormat: Text.PlainText
                            elide: Text.ElideMiddle
                            font.pixelSize: 12
                            color: Constants.strongTextColor
                        }
                        Label {
                            visible: panel.metric < 3
                            text: row.modelData.value
                            font.bold: true
                            color: Constants.strongTextColor
                        }
                    }
                    Row {
                        visible: panel.metric === 3
                        spacing: 12
                        Repeater {
                            model: [row.modelData.participants, row.modelData.endpoints, row.modelData.topics]
                            Row {
                                required property int index
                                required property int modelData
                                spacing: 4
                                Rectangle {
                                    width: 6; height: 6; radius: 3
                                    anchors.verticalCenter: parent.verticalCenter
                                    color: panel.metricColors[parent.index]
                                }
                                Label {
                                    text: parent.modelData
                                    font.bold: true
                                    color: Constants.strongTextColor
                                }
                            }
                        }
                    }
                    Grid {
                        visible: row.speedsVisible
                        columns: row.speedsStacked ? 1 : 2
                        columnSpacing: 12
                        rowSpacing: 2
                        Repeater {
                            model: [
                                {field: "sent", direction: "up", color: Constants.graphUploadColor, name: qsTrId("node.speeds.sent")},
                                {field: "received", direction: "down", color: Constants.graphDownloadColor, name: qsTrId("node.speeds.received")}
                            ]
                            Row {
                                id: speedValue
                                required property var modelData
                                spacing: 3
                                ArrowIcon {
                                    anchors.verticalCenter: parent.verticalCenter
                                    width: 12
                                    height: 12
                                    direction: speedValue.modelData.direction
                                    iconColor: speedValue.modelData.color
                                }
                                Label {
                                    objectName: "nodeStatisticSpeed-" + speedValue.modelData.field
                                    text: row.speed ? SpeedFormat.format(row.speed[speedValue.modelData.field], panel.speedUnit) : "–"
                                    font.pixelSize: 12
                                    font.bold: panel.sortedBySpeed && speedValue.modelData.field === panel.speedField
                                    color: Constants.strongTextColor
                                    Accessible.name: speedValue.modelData.name + " " + text
                                }
                            }
                        }
                    }
                    Label {
                        Layout.fillWidth: true
                        visible: row.modelData.hostName !== ""
                        text: row.modelData.hostName
                        textFormat: Text.PlainText
                        elide: Text.ElideMiddle
                        font.pixelSize: 10
                        color: Constants.mutedForegroundColor(rootWindow.isDarkMode)
                    }
                    Rectangle {
                        Layout.fillWidth: true
                        implicitHeight: 6
                        radius: 3
                        clip: true
                        color: Constants.designBorderColor(rootWindow.isDarkMode)
                        Rectangle {
                            visible: panel.metric !== 3
                            width: panel.maximum > 0 ? parent.width * Math.min(1, (panel.sortedBySpeed ? panel.speedOf(row.modelData.key)
                                                                                             : row.modelData.value) / panel.maximum) : 0
                            height: parent.height
                            radius: parent.radius
                            color: row.modelData.color
                        }
                        Row {
                            anchors.fill: parent
                            visible: panel.metric === 3
                            Repeater {
                                model: [row.modelData.participants, row.modelData.endpoints, row.modelData.topics]
                                Rectangle {
                                    required property int index
                                    required property int modelData
                                    width: panel.maximum > 0 ? parent.width * modelData / panel.maximum : 0
                                    height: parent.height
                                    color: panel.metricColors[index]
                                }
                            }
                        }
                    }
                }
            }
            Label {
                anchors.centerIn: parent
                width: parent.width
                visible: panel.entries.length === 0
                text: qsTrId("node.statistics.empty")
                wrapMode: Text.Wrap
                horizontalAlignment: Text.AlignHCenter
                color: Constants.mutedForegroundColor(rootWindow.isDarkMode)
            }
        }
    }
}
