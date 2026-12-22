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
import QtQuick.Dialogs

import org.eclipse.cyclonedds.insight
import "qrc:/src/views"
import "qrc:/src/views/elements"
import "qrc:/src/views/selection_details"


Rectangle {
    id: statisticsMainViewId
    anchors.fill: parent
    color: Constants.mainContentColor(rootWindow.isDarkMode)
    clip: true

    property bool statsRunning: false
    readonly property bool hasData: statisticModelId.hasData

    readonly property var intervals: [1, 2, 3, 5, 8, 10, 30, 60, 900, 1800, 3600]
    property int intervalIndex: 2
    onIntervalIndexChanged: statisticModelId.setUpdateInterval(intervals[intervalIndex])

    readonly property var ranges: [1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 144, 233, 720, 1440]
    property int rangeIndex: 1

    readonly property var aggregations: ["Domain", "Host", "Process", "Participant", "Topic", "Writer"]
    readonly property var aggregationNames: [qsTrId("entity.domain"), qsTrId("entity.host"), qsTrId("entity.process"),
                                             qsTrId("participant.title"), qsTrId("entity.topic"), qsTrId("entity.writer")]
    property int aggregationIndex: 2
    onAggregationIndexChanged: {
        statisticsView.clearStatistics()
        statisticModelId.setAggregation(aggregations[aggregationIndex])
    }

    Component.onCompleted: {
        statisticModelId.setUpdateInterval(intervals[intervalIndex])
        statisticModelId.setAggregation(aggregations[aggregationIndex])
    }

    readonly property var endpointErrors: ({
        "unreachable": qsTrId("statistics.endpoint.unreachable"),
        "timeout": qsTrId("statistics.endpoint.timeout"),
        "invalid": qsTrId("statistics.endpoint.invalid")
    })

    function formatMinutes(minutes) {
        return minutes % 60 === 0 ? minutes / 60 + " h" : minutes + " min"
    }

    function formatSeconds(seconds) {
        return seconds % 60 === 0 ? formatMinutes(seconds / 60) : seconds + " s"
    }

    function toggleStatistics() {
        if (statsRunning)
            statisticsView.stopStatistics()
        else
            statisticsView.startStatistics()
        statsRunning = !statsRunning
    }

    function addMarker() {
        statisticsView.addMarkerToAllCharts(markerTextField.text, Date.now())
        markerPopup.close()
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
                    objectName: "statisticsToggle"
                    symbol: statisticsMainViewId.statsRunning ? "pause" : "play"
                    text: statisticsMainViewId.statsRunning ? qsTrId("general.stop") : qsTrId("general.start")
                    onClicked: statisticsMainViewId.toggleStatistics()
                }

                HeaderButton {
                    id: rangeButton
                    objectName: "statisticsRange"
                    dropDown: true
                    text: qsTrId("statistics.range").arg(
                              statisticsMainViewId.formatMinutes(statisticsMainViewId.ranges[statisticsMainViewId.rangeIndex]))
                    onClicked: rangeMenu.open()

                    OptionMenu {
                        id: rangeMenu
                        y: rangeButton.height + 4
                        options: statisticsMainViewId.ranges.map(statisticsMainViewId.formatMinutes)
                        selectedIndex: statisticsMainViewId.rangeIndex
                        onSelected: index => statisticsMainViewId.rangeIndex = index
                    }
                }

                HeaderButton {
                    id: aggregationButton
                    objectName: "statisticsAggregation"
                    dropDown: true
                    text: qsTrId("statistics.aggregate").arg(
                              statisticsMainViewId.aggregationNames[statisticsMainViewId.aggregationIndex])
                    onClicked: aggregationMenu.open()

                    OptionMenu {
                        id: aggregationMenu
                        y: aggregationButton.height + 4
                        options: statisticsMainViewId.aggregationNames
                        selectedIndex: statisticsMainViewId.aggregationIndex
                        onSelected: index => statisticsMainViewId.aggregationIndex = index
                    }
                }

                HeaderButton {
                    id: unitButton
                    objectName: "statisticsUnit"
                    dropDown: true
                    readonly property var units: [qsTrId("node.speeds.automatic")].concat(statisticsView.byteUnits)
                    text: qsTrId("statistics.unit").arg(units[statisticsView.byteUnitIndex + 1])
                    onClicked: unitMenu.open()

                    OptionMenu {
                        id: unitMenu
                        y: unitButton.height + 4
                        options: unitButton.units
                        selectedIndex: statisticsView.byteUnitIndex + 1
                        onSelected: index => statisticsView.byteUnitIndex = index - 1
                    }
                }

                HeaderButton {
                    id: chartsButton
                    objectName: "statisticsCharts"
                    dropDown: true
                    text: qsTrId("statistics.charts").arg(statisticModelId.visibleChartCount).arg(chartList.count)
                    onClicked: chartsPopup.open()

                    Popup {
                        id: chartsPopup
                        y: chartsButton.height + 4
                        margins: 8
                        padding: 10
                        focus: true
                        background: Rectangle {
                            radius: Constants.cardRadius
                            color: Constants.cardBackgroundColor(rootWindow.isDarkMode)
                            border.width: 1
                            border.color: Constants.designBorderColor(rootWindow.isDarkMode)
                        }
                        contentItem: ColumnLayout {
                            spacing: 8

                            ListView {
                                id: chartList
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                Layout.preferredHeight: count * 26
                                clip: true
                                boundsBehavior: Flickable.StopAtBounds
                                model: statisticModelId
                                ScrollBar.vertical: ScrollBar {}

                                delegate: CheckBox {
                                    required property string name_role
                                    required property bool chart_visible_role
                                    objectName: "statisticsChartVisible-" + name_role
                                    width: ListView.view.width
                                    height: 26
                                    text: name_role
                                    checked: chart_visible_role
                                    onToggled: {
                                        statisticModelId.setChartVisible(name_role, checked)
                                        // The click has replaced the binding.
                                        checked = Qt.binding(() => chart_visible_role)
                                    }
                                }
                            }
                            RowLayout {
                                spacing: 8

                                HeaderButton {
                                    readonly property bool allVisible: statisticModelId.visibleChartCount === chartList.count
                                    objectName: "statisticsChartsAll"
                                    text: allVisible ? qsTrId("statistics.charts.hide.all") : qsTrId("statistics.charts.show.all")
                                    onClicked: statisticModelId.setAllChartsVisible(!allVisible)
                                }
                                HeaderButton {
                                    objectName: "statisticsChartsReset"
                                    text: qsTrId("statistics.charts.reset")
                                    onClicked: statisticModelId.resetChartOrder()
                                }
                            }
                        }
                    }
                }

                HeaderButton {
                    id: endpointsButton
                    objectName: "statisticsEndpoints"
                    dropDown: true
                    visible: statisticModelId.endpointCount > 0
                    text: qsTrId("statistics.endpoints").arg(statisticModelId.answeringEndpointCount)
                                                        .arg(statisticModelId.endpointCount)
                    onClicked: endpointsPopup.open()

                    Rectangle {
                        objectName: "statisticsEndpointsWarning"
                        visible: statisticModelId.failedEndpoints.length > 0
                        anchors.right: parent.right
                        anchors.top: parent.top
                        anchors.margins: -3
                        width: 9
                        height: 9
                        radius: 4.5
                        color: Constants.warningColor
                    }

                    Popup {
                        id: endpointsPopup
                        y: endpointsButton.height + 4
                        margins: 8
                        padding: 10
                        focus: true
                        background: Rectangle {
                            radius: Constants.cardRadius
                            color: Constants.cardBackgroundColor(rootWindow.isDarkMode)
                            border.width: 1
                            border.color: Constants.designBorderColor(rootWindow.isDarkMode)
                        }
                        contentItem: ColumnLayout {
                            spacing: 8

                            Label {
                                objectName: "statisticsEndpointsText"
                                Layout.preferredWidth: 340
                                text: statisticModelId.failedEndpoints.length > 0 ? qsTrId("statistics.endpoints.failed")
                                      : statisticModelId.answeringEndpointCount < statisticModelId.endpointCount
                                        ? qsTrId("statistics.waiting") : qsTrId("statistics.endpoints.ok")
                                wrapMode: Text.Wrap
                                color: Constants.secondaryTextColor(rootWindow.isDarkMode)
                            }
                            ListView {
                                id: failedList
                                visible: count > 0
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                Layout.preferredHeight: Math.min(count, 8) * 42
                                clip: true
                                boundsBehavior: Flickable.StopAtBounds
                                model: statisticModelId.failedEndpoints
                                ScrollBar.vertical: ScrollBar {}

                                delegate: Column {
                                    required property var modelData
                                    width: ListView.view.width - 12
                                    height: 42
                                    spacing: 2

                                    Label {
                                        objectName: "statisticsEndpointFailed"
                                        width: parent.width
                                        text: modelData.process + " (" + modelData.host + ")"
                                        elide: Text.ElideMiddle
                                    }
                                    Label {
                                        width: parent.width
                                        text: modelData.address + " · " + statisticsMainViewId.endpointErrors[modelData.error]
                                        elide: Text.ElideRight
                                        font.pixelSize: Constants.bodyFontSize
                                        color: Constants.mutedForegroundColor(rootWindow.isDarkMode)
                                    }
                                }
                            }
                        }
                    }
                }

                HeaderButton {
                    id: markerButton
                    objectName: "statisticsMarker"
                    symbol: "flag"
                    text: qsTrId("statistics.marker")
                    enabled: statisticsMainViewId.statsRunning && statisticsMainViewId.hasData
                    onClicked: markerPopup.open()

                    Popup {
                        id: markerPopup
                        y: markerButton.height + 4
                        margins: 8
                        padding: 10
                        focus: true
                        onOpened: {
                            markerTextField.selectAll()
                            markerTextField.forceActiveFocus()
                        }
                        background: Rectangle {
                            radius: Constants.cardRadius
                            color: Constants.cardBackgroundColor(rootWindow.isDarkMode)
                            border.width: 1
                            border.color: Constants.designBorderColor(rootWindow.isDarkMode)
                        }
                        contentItem: RowLayout {
                            spacing: 8

                            TextField {
                                id: markerTextField
                                objectName: "statisticsMarkerName"
                                Layout.preferredWidth: 180
                                placeholderText: qsTrId("statistics.marker.placeholder")
                                onAccepted: statisticsMainViewId.addMarker()
                            }
                            HeaderButton {
                                objectName: "statisticsMarkerAdd"
                                text: qsTrId("statistics.marker.add")
                                onClicked: statisticsMainViewId.addMarker()
                            }
                        }
                    }
                }
            }

            SidebarIconButton {
                id: moreButton
                objectName: "statisticsMore"
                Layout.alignment: Qt.AlignTop
                Layout.preferredHeight: 28
                symbol: "more"
                showToolTip: false
                toolTipText: qsTrId("general.more")
                highlighted: moreMenu.visible
                onClicked: moreMenu.open()

                Menu {
                    id: moreMenu
                    x: moreButton.width - width
                    y: moreButton.height + 4
                    width: Math.max(implicitWidth, 240)

                    OptionMenu {
                        title: qsTrId("statistics.update.interval")
                        options: statisticsMainViewId.intervals.map(statisticsMainViewId.formatSeconds)
                        selectedIndex: statisticsMainViewId.intervalIndex
                        onSelected: index => statisticsMainViewId.intervalIndex = index
                    }

                    MenuSeparator {}

                    MenuItem {
                        text: qsTrId("statistics.charts.larger")
                        enabled: statisticsView.chartSizeIndex < statisticsView.chartSizes.length - 1
                        onTriggered: statisticsView.chartSizeIndex++
                    }
                    MenuItem {
                        text: qsTrId("statistics.charts.smaller")
                        enabled: statisticsView.chartSizeIndex > 0
                        onTriggered: statisticsView.chartSizeIndex--
                    }

                    MenuSeparator {}

                    MenuItem {
                        text: qsTrId("statistics.markers.clear")
                        enabled: statisticsView.markers.length > 0
                        onTriggered: clearMarkerDialog.open()
                    }
                }
            }
        }

        MonitorHint {
            objectName: "statisticsHint"
            Layout.fillWidth: true
        }

        StatisticsModel {
            id: statisticModelId
            Component.onDestruction: {
                statisticModelId.stop()
            }
        }

        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true

            StatisticsView {
                id: statisticsView
                anchors.fill: parent
                statisticModel: statisticModelId
                keepHistoryMinutes: statisticsMainViewId.ranges[statisticsMainViewId.rangeIndex]
                visible: statisticsMainViewId.hasData
            }

            ColumnLayout {
                visible: !statisticsMainViewId.hasData || statisticModelId.visibleChartCount === 0
                anchors.centerIn: parent
                width: Math.min(380, Math.max(0, parent.width - 32))
                spacing: 12

                DetailBadge {
                    Layout.alignment: Qt.AlignHCenter
                    Layout.preferredWidth: 44
                    Layout.preferredHeight: 44
                    radius: 13
                    kind: "statistics"
                    iconScale: 1.45
                }
                Label {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    text: statisticModelId.visibleChartCount === 0 ? qsTrId("statistics.charts.none")
                          : statisticsMainViewId.statsRunning ? qsTrId("statistics.waiting") : qsTrId("statistics.empty")
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.Wrap
                    color: Constants.secondaryTextColor(rootWindow.isDarkMode)
                }
            }
        }
    }

    MessageDialog {
        id: clearMarkerDialog
        title: qsTrId("general.alert");
        text: qsTrId("statistic.clear.markers.confirm");
        buttons: MessageDialog.Ok | MessageDialog.Cancel;
        onButtonClicked: function (button, role) {
            if (role === MessageDialog.AcceptRole || role === MessageDialog.YesRole) {
                statisticsView.clearMarkers()
            }
        }
    }

    function aboutToClose() {
        console.log("StatisticsWindow is closing")
        statisticsView.stopStatistics()
        statsRunning = false
    }
}
