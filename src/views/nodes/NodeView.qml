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
import QtQuick.Controls
import QtQuick.Layouts

import org.eclipse.cyclonedds.insight
import "qrc:/src/views"
import "qrc:/src/views/elements"
import "qrc:/src/views/icons"
import "qrc:/src/views/selection_details"


Rectangle {
    id: nodeView
    color: Constants.mainContentColor(rootWindow.isDarkMode)

    property int domainId: -1 // -1 shows all domains.
    property var domainIds: []
    property var graph: null
    readonly property bool running: graph !== null

    readonly property var speedUnits: ["B/s", "KB/s", "MB/s", "GB/s", "TB/s", "PB/s"]
    readonly property var speedIntervals: [1, 2, 3, 5, 10, 30]
    readonly property bool speedsVisible: speedsCheckBox.checked
    // Empty selects a suitable unit for each value.
    readonly property string speedUnit: unitComboBox.currentIndex > 0 ? speedUnits[unitComboBox.currentIndex - 1] : ""
    readonly property int speedInterval: speedIntervals[intervalComboBox.currentIndex]
    onSpeedIntervalChanged: if (graph) graph.speedInterval = speedInterval
    onSpeedsVisibleChanged: if (graph) graph.enableSpeeds(speedsVisible)
    onSpeedUnitChanged: if (graph) graph.speedUnit = speedUnit

    function showDomain(id) {
        if (domainId === id)
            return
        domainId = id
        restartGraph()
    }

    // Applies options that need a new graph. A stopped graph stays stopped.
    function restartGraph() {
        if (!running)
            return
        const statisticsExpanded = graph.statisticsExpanded
        const zoom = graph.zoomScale
        const metric = graph.statisticsMetric
        stopGraph()
        startGraph()
        if (graph) {
            graph.setNodeScale(zoom)
            graph.statisticsMetric = metric
            graph.statisticsExpanded = statisticsExpanded
        }
    }

    function stopGraph() {
        graph.stop()
        graph.destroy()
        graph = null
    }

    function startGraph() {
        const component = Qt.createComponent("qrc:/src/views/nodes/NodeDetailView.qml")
        if (component.status !== Component.Ready) {
            console.error("Component loading failed:", component.errorString())
            return
        }
        graph = component.createObject(graphArea, {
            domainId: domainId,
            hideSelf: hideSelfCheckBox.checked,
            speedEnabled: speedsVisible,
            speedUnit: speedUnit,
            speedInterval: speedInterval,
            sizeMode: sizeModeComboBox.currentIndex,
            idealLength: spacingSlider.value
        })
        if (graph)
            // After the menu that requested it has closed and returned the focus.
            graph.speedsRequested.connect(() => Qt.callLater(speedsPopup.open))
    }

    function aboutToClose() {
        if (graph)
            graph.stop()
    }

    function refreshDomains() {
        const ids = []
        for (let i = 0; i < domains.count; ++i)
            ids.push(parseInt(domains.objectAt(i).display))
        domainIds = ids.sort((a, b) => a - b)
        if (domainId !== -1 && !domainIds.includes(domainId))
            showDomain(-1)
    }

    Instantiator {
        id: domains
        model: treeModel
        delegate: QtObject {
            required property string display
        }
        onObjectAdded: Qt.callLater(nodeView.refreshDomains)
        onObjectRemoved: Qt.callLater(nodeView.refreshDomains)
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Constants.pageMargin
        spacing: 10

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            Flow {
                Layout.fillWidth: true
                spacing: 8

                HeaderButton {
                    objectName: "nodeToggleButton"
                    symbol: nodeView.running ? "pause" : "play"
                    text: nodeView.running ? qsTrId("general.stop") : qsTrId("general.start")
                    onClicked: nodeView.running ? nodeView.stopGraph() : nodeView.startGraph()
                }

                HeaderButton {
                    id: domainButton
                    objectName: "nodeDomainButton"
                    dropDown: true
                    text: nodeView.domainId === -1 ? qsTrId("node.domains.all")
                                                   : qsTrId("entity.domain.value").arg(nodeView.domainId)
                    onClicked: domainMenu.open()

                    OptionMenu {
                        id: domainMenu
                        y: domainButton.height + 4
                        options: [qsTrId("node.domains.all")].concat(
                                     nodeView.domainIds.map(id => qsTrId("entity.domain.value").arg(id)))
                        selectedIndex: nodeView.domainIds.indexOf(nodeView.domainId) + 1
                        onSelected: index => nodeView.showDomain(index === 0 ? -1 : nodeView.domainIds[index - 1])
                    }
                }

                HeaderButton {
                    id: optionsButton
                    objectName: "nodeOptionsButton"
                    dropDown: true
                    text: qsTrId("node.options")
                    onClicked: optionsPopup.open()

                    Popup {
                        id: optionsPopup
                        y: optionsButton.height + 4
                        margins: 8
                        padding: 12
                        focus: true
                        background: Rectangle {
                            radius: Constants.cardRadius
                            color: Constants.cardBackgroundColor(rootWindow.isDarkMode)
                            border.width: 1
                            border.color: Constants.designBorderColor(rootWindow.isDarkMode)
                        }
                        contentItem: ColumnLayout {
                            spacing: 10

                            CheckBox {
                                id: hideSelfCheckBox
                                objectName: "nodeHideSelfCheckBox"
                                text: qsTrId("node.hide.self")
                                onToggled: nodeView.restartGraph()
                            }
                            ComboBox {
                                id: sizeModeComboBox
                                objectName: "nodeSizeModeComboBox"
                                Layout.fillWidth: true
                                model: [qsTrId("node.size.uniform"), qsTrId("node.size.participants"),
                                        qsTrId("node.size.combined")]
                                onActivated: if (nodeView.graph) nodeView.graph.sizeMode = currentIndex
                            }
                            RowLayout {
                                spacing: 10

                                Label {
                                    text: qsTrId("node.spacing")
                                }
                                Slider {
                                    id: spacingSlider
                                    objectName: "nodeSpacingSlider"
                                    from: 50
                                    to: 500
                                    value: 110
                                    stepSize: 1
                                    Layout.preferredWidth: 150
                                    onMoved: if (nodeView.graph) nodeView.graph.idealLength = value
                                }
                            }
                        }
                    }
                }

                HeaderButton {
                    id: speedsButton
                    objectName: "nodeSpeedsButton"
                    dropDown: true
                    active: nodeView.speedsVisible
                    text: qsTrId("node.speeds").arg(nodeView.speedsVisible ? unitComboBox.displayText
                                                                          : qsTrId("node.speeds.off"))
                    onClicked: speedsPopup.open()

                    Popup {
                        id: speedsPopup
                        objectName: "nodeSpeedsPopup"
                        y: speedsButton.height + 4
                        margins: 8
                        padding: 12
                        focus: true
                        background: Rectangle {
                            radius: Constants.cardRadius
                            color: Constants.cardBackgroundColor(rootWindow.isDarkMode)
                            border.width: 1
                            border.color: Constants.designBorderColor(rootWindow.isDarkMode)
                        }
                        contentItem: ColumnLayout {
                            spacing: 10

                            CheckBox {
                                id: speedsCheckBox
                                objectName: "nodeSpeedsCheckBox"
                                text: qsTrId("node.show.speeds")
                            }
                            MonitorHint {
                                objectName: "nodeSpeedsPopupHint"
                                Layout.preferredWidth: 280
                            }
                            GridLayout {
                                Layout.fillWidth: true
                                columns: 2
                                columnSpacing: 10
                                rowSpacing: 8

                                Label {
                                    text: qsTrId("node.speeds.unit")
                                }
                                ComboBox {
                                    id: unitComboBox
                                    objectName: "nodeSpeedUnitComboBox"
                                    Layout.fillWidth: true
                                    model: [qsTrId("node.speeds.automatic")].concat(nodeView.speedUnits)
                                }
                                Label {
                                    text: qsTrId("statistics.update.interval")
                                }
                                ComboBox {
                                    id: intervalComboBox
                                    objectName: "nodeSpeedIntervalComboBox"
                                    Layout.fillWidth: true
                                    model: nodeView.speedIntervals.map(seconds => seconds + " s")
                                    currentIndex: 2
                                }
                            }
                            Flow {
                                Layout.fillWidth: true
                                spacing: 14

                                Repeater {
                                    model: [
                                        {direction: "up", color: Constants.graphUploadColor, text: qsTrId("node.speeds.sent")},
                                        {direction: "down", color: Constants.graphDownloadColor, text: qsTrId("node.speeds.received")}
                                    ]
                                    Row {
                                        id: legend
                                        required property var modelData
                                        spacing: 4

                                        ArrowIcon {
                                            anchors.verticalCenter: parent.verticalCenter
                                            width: 14
                                            height: 14
                                            direction: legend.modelData.direction
                                            iconColor: legend.modelData.color
                                        }
                                        Label {
                                            text: legend.modelData.text
                                            color: legend.modelData.color
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                HeaderButton {
                    objectName: "showHiddenNodesButton"
                    visible: nodeView.graph !== null && nodeView.graph.hiddenNodeCount > 0
                    symbol: "eye"
                    text: qsTrId("node.show.hidden").arg(nodeView.graph ? nodeView.graph.hiddenNodeCount : 0)
                    onClicked: nodeView.graph.showHiddenNodes()
                }
            }

            HeaderButton {
                objectName: "toggleNodeStatisticsButton"
                Layout.alignment: Qt.AlignTop
                text: qsTrId("statistics")
                enabled: nodeView.running
                active: nodeView.running && nodeView.graph.statisticsExpanded
                onClicked: nodeView.graph.statisticsExpanded = !nodeView.graph.statisticsExpanded
            }
        }

        Item {
            id: graphArea
            Layout.fillWidth: true
            Layout.fillHeight: true

            ColumnLayout {
                visible: !nodeView.running
                anchors.centerIn: parent
                width: Math.min(380, Math.max(0, parent.width - 32))
                spacing: 12

                DetailBadge {
                    Layout.alignment: Qt.AlignHCenter
                    Layout.preferredWidth: 44
                    Layout.preferredHeight: 44
                    radius: 13
                    kind: "nodes"
                    iconScale: 1.45
                }
                Label {
                    objectName: "nodeStoppedHint"
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    text: qsTrId("node.stopped")
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.Wrap
                    color: Constants.hintTextColor
                }
            }
        }
    }
}
