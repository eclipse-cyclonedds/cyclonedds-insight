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
import QtQuick.Controls.Basic as Basic
import QtQuick.Dialogs
import QtQuick.Layouts
import QtCharts

import org.eclipse.cyclonedds.insight
import "qrc:/src/views"
import "qrc:/src/views/elements"
import "qrc:/src/views/icons"


Rectangle {
    id: rootStatViewId
    color: Constants.mainContentColor(rootWindow.isDarkMode)
    property var statisticModel: Object.create(null)
    property int keepHistoryMinutes: 2
    // The charts share the width, so a larger size also means fewer columns.
    readonly property var chartSizes: [0.75, 1, 1.5, 2.2]
    property int chartSizeIndex: 1
    readonly property real chartScale: chartSizes[chartSizeIndex]
    // Charts in a single row also use the height, the rest is left for their texts and values.
    readonly property real chartHeight: Math.max(200 * chartScale,
                                                 statisticModel.visibleChartCount <= chartGrid.columns ? 0.6 * height : 0)
    // Name of the chart that takes the whole view, empty while all of them are shown.
    property string maximizedChart: ""
    property real gridPosition: 0
    clip: true

    property var markers: []

    function startStatistics() {
        if (statisticModel) {
            console.log("Starting statistics");
            statisticModel.startStatistics()
        } else {
            console.error("Statistic model is not initialized.");
        }
    }

    function stopStatistics() {
        if (statisticModel) {
            console.log("Stopping statistics");
            statisticModel.stop();
        } else {
            console.error("Statistic model is not initialized.");
        }
    }

    function clearStatistics() {
        statisticModel.clearStatistics()
    }

    function toggleMaximized(name) {
        const flickable = chartsScroll.contentItem
        if (maximizedChart.length > 0) {
            maximizedChart = ""
            // The grid has its full height again only after the next layout.
            Qt.callLater(() => flickable.contentY = gridPosition)
        } else {
            gridPosition = flickable.contentY
            maximizedChart = name
            flickable.contentY = 0
        }
    }

    // Name of the chart that is dragged, empty while none is.
    property string draggedChart: ""
    // Position of the pointer in this view and where it has taken the chart.
    property point dragPosition: Qt.point(0, 0)
    property point dragOffset: Qt.point(0, 0)
    property string lastDragTarget: ""

    function moveDraggedChart() {
        const position = chartGrid.mapFromItem(rootStatViewId, dragPosition.x, dragPosition.y)
        let target = ""
        for (let i = 0; i < chartRepeater.count; ++i) {
            const chart = chartRepeater.itemAt(i)
            if (chart && chart.visible && position.x >= chart.x && position.x < chart.x + chart.width
                    && position.y >= chart.y && position.y < chart.y + chart.height)
                target = chart.chartName
        }
        // With different heights the pointer can still be above the same chart after
        // the move. Moving again would let both of them jump back and forth.
        if (target !== lastDragTarget) {
            lastDragTarget = target
            if (target.length > 0 && target !== draggedChart)
                statisticModel.moveChart(draggedChart, target)
        }
    }

    // Scrolls while a chart is held at the upper or lower edge.
    Timer {
        interval: 16
        repeat: true
        running: rootStatViewId.draggedChart.length > 0
        onTriggered: {
            const flickable = chartsScroll.contentItem
            const edge = 40
            const y = rootStatViewId.dragPosition.y
            const speed = y < edge ? Math.max(-edge, y - edge) : Math.min(edge, Math.max(0, y - (rootStatViewId.height - edge)))
            const limit = Math.max(0, chartsScroll.contentHeight - flickable.height)
            const next = Math.max(0, Math.min(limit, flickable.contentY + speed / 3))
            if (speed !== 0 && next !== flickable.contentY) {
                flickable.contentY = next
                rootStatViewId.moveDraggedChart()
            }
        }
    }

    Settings {
        id: chartSettings
        category: "statistics"
        property string chartOrder: ""
        property string hiddenCharts: ""
    }

    Component.onCompleted: statisticModel.restoreCharts(chartSettings.chartOrder, chartSettings.hiddenCharts)

    Connections {
        target: rootStatViewId.statisticModel
        function onChartsChanged() {
            chartSettings.chartOrder = rootStatViewId.statisticModel.chartOrder
            chartSettings.hiddenCharts = rootStatViewId.statisticModel.hiddenChartNames
        }
    }

    Shortcut {
        sequence: "Escape"
        enabled: rootStatViewId.visible && rootStatViewId.maximizedChart.length > 0
        onActivated: rootStatViewId.toggleMaximized("")
    }

    function chooseColor(name, color) {
        colorDialog.selectedColor = color
        colorDialog.name = name
        colorDialog.open()
    }

    readonly property var descriptions: ({
        "sent_bytes": qsTrId("statistics.description.sent_bytes"),
        "received_bytes": qsTrId("statistics.description.received_bytes"),
        "samples_per_second": qsTrId("statistics.description.samples_per_second"),
        "unread_samples": qsTrId("statistics.description.unread_samples"),
        "time_throttled": qsTrId("statistics.description.time_throttled"),
        "throttle_count": qsTrId("statistics.description.throttle_count"),
        "discarded_bytes": qsTrId("statistics.description.discarded_bytes"),
        "rexmit_bytes": qsTrId("statistics.description.rexmit_bytes"),
        "rexmit_count": qsTrId("statistics.description.rexmit_count"),
        "rexmit_lost_count": qsTrId("statistics.description.rexmit_lost_count"),
        "n_acks_received": qsTrId("statistics.description.n_acks_received"),
        "n_nacks_received": qsTrId("statistics.description.n_nacks_received"),
        "n_reliable_readers": qsTrId("statistics.description.n_reliable_readers")
    })

    // How to interpret the values.
    readonly property var tips: ({
        "sent_bytes": qsTrId("statistics.tip.sent_bytes"),
        "received_bytes": qsTrId("statistics.tip.received_bytes"),
        "samples_per_second": qsTrId("statistics.tip.samples_per_second"),
        "unread_samples": qsTrId("statistics.tip.unread_samples"),
        "time_throttled": qsTrId("statistics.tip.time_throttled"),
        "throttle_count": qsTrId("statistics.tip.throttle_count"),
        "discarded_bytes": qsTrId("statistics.tip.discarded_bytes"),
        "rexmit_bytes": qsTrId("statistics.tip.rexmit_bytes"),
        "rexmit_count": qsTrId("statistics.tip.rexmit_count"),
        "rexmit_lost_count": qsTrId("statistics.tip.rexmit_lost_count"),
        "n_acks_received": qsTrId("statistics.tip.n_acks_received"),
        "n_nacks_received": qsTrId("statistics.tip.n_nacks_received"),
        "n_reliable_readers": qsTrId("statistics.tip.n_reliable_readers")
    })

    readonly property var byteUnits: ["B", "KB", "MB", "GB", "TB", "PB"]
    // Unit of all values in bytes, -1 selects a suitable one for each value.
    property int byteUnitIndex: -1

    function byteUnitFor(bytes) {
        if (byteUnitIndex >= 0)
            return byteUnitIndex
        let index = 0
        while (index < byteUnits.length - 1 && bytes >= Math.pow(1024, index + 1))
            ++index
        return index
    }

    function formatBytes(bytes) {
        const index = byteUnitFor(bytes)
        const value = bytes / Math.pow(1024, index)
        // Rounded to zero it would look as if there was no data.
        const tooSmall = bytes > 0 && value < 0.01
        return (tooSmall ? "< " : "") + (tooSmall ? 0.01 : value).toLocaleString(Qt.locale(), "f", index === 0 ? 0 : 2)
               + " " + byteUnits[index]
    }

    // Rounds up so that the four grid steps have readable values. Only values
    // in a larger unit have steps below one.
    function axisStep(value, minimumStep) {
        const step = Math.max(minimumStep, value / 4)
        const magnitude = Math.pow(10, Math.floor(Math.log10(step)))
        const factor = [1, 2, 5, 10].find(f => f * magnitude >= step) || 10
        return factor * magnitude
    }

    function addMarkerToAllCharts(text, time) {
        for (let i = 0; i < chartRepeater.count; i++) {
            let chartObj = chartRepeater.itemAt(i);
            if (chartObj && chartObj.addMarker) {
                chartObj.addMarker(text, time);
            }
        }
    }

    function clearMarkers() {
        console.debug("Clear markers, count:", markers.length);
        for (var i = 0; i < markers.length; i++) {
            markers[i].destroy();
        }
        markers = [];
    }

    component FooterButton: Basic.Button {
        id: footerButton
        property string symbol: ""
        property bool bold: false

        padding: 0
        implicitHeight: 22
        hoverEnabled: true

        contentItem: Row {
            spacing: 4

            NavigationIcon {
                anchors.verticalCenter: parent.verticalCenter
                visible: footerButton.symbol.length > 0
                width: 13
                height: 13
                symbol: footerButton.symbol
                iconColor: footerLabel.color
            }
            Label {
                id: footerLabel
                anchors.verticalCenter: parent.verticalCenter
                text: footerButton.text
                font.pixelSize: Constants.bodyFontSize
                font.bold: footerButton.bold
                font.underline: footerButton.hovered || footerButton.visualFocus
                color: Constants.secondaryTextColor(rootWindow.isDarkMode)
            }
        }
        background: Item {}
        HoverHandler {
            cursorShape: Qt.PointingHandCursor
        }
    }

    ScrollView {
        id: chartsScroll
        anchors.fill: parent
        contentWidth: availableWidth
        contentHeight: chartGrid.implicitHeight
        clip: true
        ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

        GridLayout {
            id: chartGrid
            width: chartsScroll.availableWidth
            // Fewer charts share the whole width, which makes them easier to compare.
            columns: rootStatViewId.maximizedChart.length > 0 ? 1
                     : Math.max(1, Math.min(rootStatViewId.statisticModel.visibleChartCount,
                                            Math.floor((width + columnSpacing)
                                                       / (330 * rootStatViewId.chartScale + columnSpacing))))
            columnSpacing: 12
            rowSpacing: 12
            uniformCellWidths: true

            Repeater {
                id: chartRepeater
                model: statisticModel
                delegate: Rectangle {
                    id: currentStatUnitId
                    objectName: "statisticsChart-" + name_role
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    Layout.alignment: Qt.AlignTop
                    readonly property bool maximized: rootStatViewId.maximizedChart === name_role
                    readonly property string chartName: name_role
                    readonly property bool dragged: rootStatViewId.draggedChart === name_role
                    visible: chart_visible_role && (maximized || rootStatViewId.maximizedChart.length === 0)
                    onVisibleChanged: {
                        if (maximized && !chart_visible_role)
                            rootStatViewId.maximizedChart = ""
                    }
                    // The dragged chart follows the pointer, its place in the grid stays empty.
                    z: dragged ? 1 : 0
                    opacity: dragged ? 0.85 : 1
                    transform: Translate {
                        readonly property point pointer: {
                            chartsScroll.contentItem.contentY
                            return chartGrid.mapFromItem(rootStatViewId, rootStatViewId.dragPosition.x,
                                                         rootStatViewId.dragPosition.y)
                        }
                        x: currentStatUnitId.dragged ? pointer.x - rootStatViewId.dragOffset.x - currentStatUnitId.x : 0
                        y: currentStatUnitId.dragged ? pointer.y - rootStatViewId.dragOffset.y - currentStatUnitId.y : 0
                    }
                    implicitHeight: Math.max(cardLayout.implicitHeight + 20, maximized ? chartsScroll.height : 0)
                    radius: Constants.cardRadius
                    color: Constants.cardBackgroundColor(rootWindow.isDarkMode)
                    border.width: 1
                    border.color: dragged ? Constants.accentColor : Constants.designBorderColor(rootWindow.isDarkMode)

                    property var lineSeriesDict: ({})
                    property bool valuesVisible: false
                    readonly property bool inBytes: unit_name_role === "bytes"
                    property double highestValue: 0
                    readonly property int unitIndex: inBytes ? rootStatViewId.byteUnitFor(highestValue) : 0
                    readonly property double unitSize: Math.pow(1024, unitIndex)
                    readonly property double axisStep: rootStatViewId.axisStep(highestValue / unitSize,
                                                                               unitIndex === 0 ? 1 : 0.001)
                    readonly property var sortedValues: table_model_role.sorted

                    Connections {
                        target: table_model_role
                        function onVisibilityChanged() {
                            for (const name in currentStatUnitId.lineSeriesDict)
                                currentStatUnitId.lineSeriesDict[name].visible = table_model_role.isItemVisible(name)
                        }
                    }

                    Component.onCompleted: updateTimeAxis()

                    function updateTimeAxis() {
                        const now = Date.now()
                        axisX.min = new Date(now - keepHistoryMinutes * 60 * 1000)
                        axisX.max = new Date(now)
                    }

                    Connections {
                        target: rootStatViewId
                        function onKeepHistoryMinutesChanged() { currentStatUnitId.updateTimeAxis() }
                    }

                    function addMarker(labelText, timeMs) {
                        var comp = Qt.createComponent("qrc:/src/views/statistics/Marker.qml");
                        if (comp.status === Component.Ready) {
                            var m = comp.createObject(markersLayer, {
                                chart: myChart,
                                axisX: axisX,
                                time: timeMs,
                                text: labelText
                            });
                            if (m) {
                                // Assigned, not pushed, so that bindings notice it.
                                markers = markers.concat(m);
                            }
                        } else {
                            console.log("Marker error:", comp.errorString());
                        }
                    }

                    Connections {
                        target: table_model_role
                        function onNewData(guid, value, r, g, b, clearOnNextData) {
                            if (clearOnNextData) {
                                for (const name in currentStatUnitId.lineSeriesDict)
                                    myChart.removeSeries(currentStatUnitId.lineSeriesDict[name])
                                currentStatUnitId.lineSeriesDict = {}
                                currentStatUnitId.highestValue = 0
                            }

                            let line = currentStatUnitId.lineSeriesDict[guid]
                            if (!line) {
                                line = myChart.createSeries(ChartView.SeriesTypeLine, guid, axisX, axisY)
                                line.visible = table_model_role.isItemVisible(guid)
                                line.hovered.connect(function(point, state) {
                                    const position = myChart.mapToItem(rootStatViewId, myChart.mapToPosition(point, line))
                                    tooltip.text = line.name
                                    tooltip.textColor = line.color
                                    tooltip.x = position.x
                                    tooltip.y = position.y - tooltip.height - 8
                                    tooltip.visible = state
                                })
                                currentStatUnitId.lineSeriesDict[guid] = line
                            } else if (line.count >= keepHistoryMinutes * 60) {
                                line.remove(0)
                            }
                            line.color = Qt.rgba(r / 255, g / 255, b / 255, 1)
                            line.append(Date.now(), value)

                            currentStatUnitId.updateTimeAxis()
                            currentStatUnitId.highestValue = Math.max(currentStatUnitId.highestValue, value)
                        }
                    }

                    ColumnLayout {
                        id: cardLayout
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.top: parent.top
                        anchors.margins: 10
                        height: currentStatUnitId.maximized ? parent.height - 20 : implicitHeight
                        spacing: 4

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8

                            HoverHandler {
                                enabled: dragHandler.enabled
                                cursorShape: dragHandler.active ? Qt.ClosedHandCursor : Qt.OpenHandCursor
                            }
                            DragHandler {
                                id: dragHandler
                                target: null
                                enabled: rootStatViewId.maximizedChart.length === 0
                                         && rootStatViewId.statisticModel.visibleChartCount > 1
                                onActiveChanged: {
                                    if (active) {
                                        const start = centroid.scenePressPosition
                                        rootStatViewId.dragOffset = currentStatUnitId.mapFromItem(null, start.x, start.y)
                                        rootStatViewId.lastDragTarget = name_role
                                        rootStatViewId.dragPosition = rootStatViewId.mapFromItem(
                                                    null, centroid.scenePosition.x, centroid.scenePosition.y)
                                        rootStatViewId.draggedChart = name_role
                                    } else if (currentStatUnitId.dragged) {
                                        rootStatViewId.draggedChart = ""
                                    }
                                }
                                onCentroidChanged: {
                                    if (!active || !currentStatUnitId.dragged)
                                        return
                                    rootStatViewId.dragPosition = rootStatViewId.mapFromItem(
                                                null, centroid.scenePosition.x, centroid.scenePosition.y)
                                    rootStatViewId.moveDraggedChart()
                                }
                            }

                            NavigationIcon {
                                visible: dragHandler.enabled
                                Layout.preferredWidth: 13
                                Layout.preferredHeight: 13
                                Layout.rightMargin: -4
                                symbol: "grip"
                                iconColor: Constants.mutedForegroundColor(rootWindow.isDarkMode)
                            }
                            Label {
                                objectName: "statisticsTitle-" + name_role
                                text: name_role
                                font.bold: true
                            }
                            Label {
                                Layout.fillWidth: true
                                objectName: "statisticsUnit-" + name_role
                                text: currentStatUnitId.inBytes ? rootStatViewId.byteUnits[currentStatUnitId.unitIndex]
                                                                : unit_name_role
                                elide: Text.ElideRight
                                color: Constants.mutedForegroundColor(rootWindow.isDarkMode)
                                font.pixelSize: Constants.bodyFontSize
                            }
                            SidebarIconButton {
                                objectName: "statisticsHide-" + name_role
                                visible: !currentStatUnitId.maximized
                                symbol: "eye"
                                showToolTip: false
                                toolTipText: qsTrId("statistics.chart.hide")
                                onClicked: rootStatViewId.statisticModel.setChartVisible(name_role, false)
                            }
                            SidebarIconButton {
                                objectName: "statisticsMaximize-" + name_role
                                symbol: currentStatUnitId.maximized ? "restore" : "maximize"
                                showToolTip: false
                                toolTipText: currentStatUnitId.maximized ? qsTrId("statistics.chart.restore")
                                                                         : qsTrId("statistics.chart.maximize")
                                onClicked: rootStatViewId.toggleMaximized(name_role)
                            }
                        }

                        Label {
                            Layout.fillWidth: true
                            text: rootStatViewId.descriptions[name_role]
                            wrapMode: Text.Wrap
                            // Two lines everywhere keep the charts of a row aligned.
                            Layout.preferredHeight: Math.ceil(2 * descriptionMetrics.lineSpacing) + 4
                            maximumLineCount: 2
                            elide: Text.ElideRight
                            font.pixelSize: Constants.bodyFontSize
                            color: Constants.secondaryTextColor(rootWindow.isDarkMode)

                            FontMetrics {
                                id: descriptionMetrics
                                font.pixelSize: Constants.bodyFontSize
                            }
                        }

                        ChartView {
                            id: myChart
                            Layout.fillWidth: true
                            Layout.minimumWidth: 0
                            Layout.fillHeight: currentStatUnitId.maximized
                            Layout.preferredHeight: currentStatUnitId.maximized ? 200 : rootStatViewId.chartHeight
                            antialiasing: true
                            legend.visible: false
                            localizeNumbers: true
                            backgroundColor: "transparent"
                            plotAreaColor: "transparent"
                            // The labels of the markers are above the plot.
                            margins { left: 0; right: 0; top: 18; bottom: 0 }

                            readonly property color labelColor: Constants.mutedForegroundColor(rootWindow.isDarkMode)
                            readonly property color lineColor: Constants.separatorColor(rootWindow.isDarkMode)

                            // The lines keep the original values, so that another unit
                            // only changes the labels.
                            ValueAxis {
                                id: axisY
                                visible: false
                                min: 0
                                max: unitAxis.max * currentStatUnitId.unitSize
                            }

                            ValueAxis {
                                id: unitAxis
                                objectName: "statisticsAxis-" + name_role
                                tickCount: 5
                                labelFormat: "%." + Math.max(0, -Math.floor(Math.log10(currentStatUnitId.axisStep) + 1e-9)) + "f"
                                min: 0
                                max: 4 * currentStatUnitId.axisStep
                                color: myChart.lineColor
                                gridLineColor: Constants.designBorderColor(rootWindow.isDarkMode)
                                labelsColor: myChart.labelColor
                                labelsFont.pixelSize: Constants.captionFontSize
                            }

                            DateTimeAxis {
                                id: axisX
                                format: "hh:mm:ss"
                                tickCount: 4
                                color: myChart.lineColor
                                gridLineColor: Constants.designBorderColor(rootWindow.isDarkMode)
                                labelsColor: myChart.labelColor
                                labelsFont.pixelSize: Constants.captionFontSize
                            }

                            // An axis is only shown with a series.
                            LineSeries {
                                axisX: axisX
                                axisY: unitAxis
                            }

                            Item {
                                id: markersLayer
                                anchors.fill: parent
                                z: 1000
                            }
                        }

                        Label {
                            Layout.fillWidth: true
                            // Below the chart, so that a longer tip does not move the chart.
                            Layout.minimumHeight: Math.ceil(2 * descriptionMetrics.lineSpacing) + 4
                            objectName: "statisticsTip-" + name_role
                            text: qsTrId("statistics.tip").arg(rootStatViewId.tips[name_role])
                            wrapMode: Text.Wrap
                            font.pixelSize: Constants.bodyFontSize
                            color: Constants.mutedForegroundColor(rootWindow.isDarkMode)
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8

                            FooterButton {
                                objectName: "statisticsValues-" + name_role
                                symbol: currentStatUnitId.valuesVisible ? "chevron-down" : "chevron-right"
                                text: qsTrId("statistics.values")
                                onClicked: currentStatUnitId.valuesVisible = !currentStatUnitId.valuesVisible
                            }
                            Item {
                                Layout.fillWidth: true
                            }
                            FooterButton {
                                text: qsTrId("statistics.csv.export")
                                onClicked: exportCsvDialog.open()
                            }
                        }

                        RowLayout {
                            visible: currentStatUnitId.valuesVisible
                            Layout.fillWidth: true
                            Layout.leftMargin: 15
                            Layout.rightMargin: 14
                            spacing: 7

                            FooterButton {
                                objectName: "statisticsSortName-" + name_role
                                text: qsTrId("general.name")
                                bold: !currentStatUnitId.sortedValues.sortedByValue
                                symbol: !bold ? "" : currentStatUnitId.sortedValues.descending ? "chevron-down" : "chevron-up"
                                onClicked: currentStatUnitId.sortedValues.toggleSorting(false)
                            }
                            Item {
                                Layout.fillWidth: true
                            }
                            FooterButton {
                                objectName: "statisticsSortValue-" + name_role
                                text: qsTrId("statistics.value")
                                bold: currentStatUnitId.sortedValues.sortedByValue
                                symbol: !bold ? "" : currentStatUnitId.sortedValues.descending ? "chevron-down" : "chevron-up"
                                onClicked: currentStatUnitId.sortedValues.toggleSorting(true)
                            }
                            SidebarIconButton {
                                objectName: "statisticsShowAll-" + name_role
                                implicitHeight: 22
                                iconSize: 14
                                symbol: table_model_role.allVisible ? "eye" : "eye-off"
                                showToolTip: false
                                toolTipText: table_model_role.allVisible ? qsTrId("statistics.lines.hide.all")
                                                                       : qsTrId("statistics.lines.show.all")
                                onClicked: table_model_role.setAllVisible(!table_model_role.allVisible)
                            }
                        }

                        ListView {
                            id: valueList
                            objectName: "statisticsList-" + name_role
                            visible: currentStatUnitId.valuesVisible
                            Layout.fillWidth: true
                            Layout.preferredHeight: Math.min(count, currentStatUnitId.maximized ? 8 : 6) * 24
                            clip: true
                            boundsBehavior: Flickable.StopAtBounds
                            model: currentStatUnitId.sortedValues
                            ScrollBar.vertical: ScrollBar {}

                            delegate: RowLayout {
                                id: valueRow
                                required property string name
                                required property double value
                                required property int color_r
                                required property int color_g
                                required property int color_b
                                required property bool is_visible
                                readonly property color lineColor: Qt.rgba(color_r / 255, color_g / 255, color_b / 255, 1)

                                width: ListView.view.width - 14
                                height: 24
                                spacing: 7

                                Rectangle {
                                    implicitWidth: 8
                                    implicitHeight: 8
                                    radius: 4
                                    color: valueRow.lineColor
                                    opacity: valueRow.is_visible ? 1 : 0.4

                                    MouseArea {
                                        anchors.fill: parent
                                        anchors.margins: -5
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: rootStatViewId.chooseColor(valueRow.name, valueRow.lineColor)
                                    }
                                }
                                Label {
                                    objectName: "statisticsRow-" + name_role
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0
                                    text: valueRow.name
                                    elide: Text.ElideMiddle
                                    opacity: valueRow.is_visible ? 1 : 0.45
                                }
                                Label {
                                    objectName: "statisticsValue-" + name_role
                                    text: currentStatUnitId.inBytes ? rootStatViewId.formatBytes(valueRow.value)
                                                                    : valueRow.value.toLocaleString(Qt.locale(), "f",
                                                                          Number.isInteger(valueRow.value) ? 0 : 2)
                                    opacity: valueRow.is_visible ? 1 : 0.45
                                }
                                SidebarIconButton {
                                    objectName: "statisticsShow-" + name_role
                                    implicitHeight: 22
                                    iconSize: 14
                                    symbol: valueRow.is_visible ? "eye" : "eye-off"
                                    showToolTip: false
                                    toolTipText: valueRow.is_visible ? qsTrId("statistics.line.hide")
                                                                     : qsTrId("statistics.line.show")
                                    onClicked: table_model_role.setItemVisible(valueRow.name, !valueRow.is_visible)
                                }
                            }
                        }
                    }

                    FileDialog {
                        id: exportCsvDialog
                        currentFolder: StandardPaths.standardLocations(StandardPaths.HomeLocation)[0]
                        fileMode: FileDialog.SaveFile
                        defaultSuffix: "csv"
                        title: qsTrId("statistics.csv.export")
                        nameFilters: ["CSV files (*.csv)"]
                        selectedFile: StandardPaths.standardLocations(StandardPaths.HomeLocation)[0] + "/" + name_role + ".csv"
                        onAccepted: {
                            console.info("Export CSV to " + selectedFile)
                            qmlUtils.createFileFromQUrl(selectedFile)
                            var localPath = qmlUtils.toLocalFile(selectedFile);
                            var csv = "Timestamp";

                            // CSV Header
                            for (var guid in currentStatUnitId.lineSeriesDict) {
                                csv += "," + guid;
                            }
                            csv += "\n";

                            // Collect all unique timestamps
                            var timestampSet = new Set();
                            var guidList = [];
                            for (var guid in currentStatUnitId.lineSeriesDict) {
                                guidList.push(guid);
                                var line = currentStatUnitId.lineSeriesDict[guid];
                                for (var i = 0; i < line.count; ++i) {
                                    var point = line.at(i);
                                    timestampSet.add(point.x);
                                }
                            }
                            var timestamps = Array.from(timestampSet);
                            timestamps.sort(function(a, b) { return a - b; });

                            // Build a lookup: guid -> {timestamp -> value}
                            var valueMap = {};
                            for (var g = 0; g < guidList.length; ++g) {
                                var guid = guidList[g];
                                var line = currentStatUnitId.lineSeriesDict[guid];
                                valueMap[guid] = {};
                                for (var i = 0; i < line.count; ++i) {
                                    var point = line.at(i);
                                    valueMap[guid][point.x] = point.y;
                                }
                            }

                            // Write CSV rows
                            var lastValues = {};
                            for (var t = 0; t < timestamps.length; ++t) {
                                var row = "" + timestamps[t];
                                for (var g = 0; g < guidList.length; ++g) {
                                    var guid = guidList[g];
                                    var val = valueMap[guid][timestamps[t]];
                                    if (val !== undefined) {
                                        lastValues[guid] = val; // update last known value
                                    }
                                    row += "," + (lastValues[guid] !== undefined ? lastValues[guid] : "");
                                }
                                csv += row + "\n";
                            }

                            qmlUtils.saveFileContent(localPath, csv);
                        }
                    }
                }
            }
        }
    }

    ColorDialog {
        id: colorDialog
        property string name: ""
        onAccepted: {
            console.info("Change color to", selectedColor)
            statisticModel.changeColors(name, selectedColor)
            for (let i = 0; i < chartRepeater.count; i++) {
                let chartObj = chartRepeater.itemAt(i);
                if (chartObj && chartObj.lineSeriesDict && name in chartObj.lineSeriesDict) {
                    chartObj.lineSeriesDict[name].color = selectedColor;
                }
            }
        }
        onRejected: {
            console.info("Color change cancelled")
        }
    }

    ToolTip {
        id: tooltip
        visible: false
        delay: 0
        text: ""
        property color textColor: "black"
        contentItem: Label {
            id: tooltipText
            text: tooltip.text
            padding: 6
            color: tooltip.textColor
        }
        background: Rectangle {
            border.color: Constants.borderColor(rootWindow.isDarkMode)
            border.width: 1
            color: Constants.cardBackgroundColor(rootWindow.isDarkMode)
        }
    }
}
