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
import QtQuick.Dialogs

import org.eclipse.cyclonedds.insight
import "qrc:/src/views/nodes"
import "qrc:/src/views/statistics"
import "qrc:/src/views/elements"
import "qrc:/src/views/icons"
import "qrc:/src/views/selection_details"


SplitView {
    id: overviewRoot
    objectName: "overview"
    orientation: Qt.Horizontal
    handle: ResizeHandle { orientation: overviewRoot.orientation }

    property var childView
    property bool splitDetails: false
    property bool splitNodes: false
    property bool splitStatistics: false
    property bool splitTester: false
    property bool splitListener: false
    property var splitReplays: []
    property bool splitModeActive: false
    property bool sidebarCollapsed: false
    // Details, Nodes, Statistics, Tester and Listener precede the dynamic replay tabs.
    readonly property int replayTabOffset: 5
    readonly property int splitViewCount:
        (splitDetails ? 1 : 0)
        + (splitNodes ? 1 : 0)
        + (splitStatistics ? 1 : 0)
        + (splitTester ? 1 : 0)
        + (splitListener ? 1 : 0)
        + splitReplays.length
    readonly property bool multiViewEnabled: splitModeActive

    Item {
        id: sidebarPane
        visible: !overviewRoot.sidebarCollapsed
        SplitView.minimumWidth: 180
        SplitView.preferredWidth: 300

        Rectangle {
            anchors.fill: parent
            color: Constants.overviewBackgroundColor(rootWindow.isDarkMode)
        }

        SplitView {
            id: sidebarContent
            anchors.fill: parent
            orientation: Qt.Vertical
            handle: ResizeHandle { orientation: sidebarContent.orientation }

            Rectangle {
                id: domainSplit
                color: Constants.overviewBackgroundColor(rootWindow.isDarkMode)

                SplitView.minimumHeight: 50
                SplitView.fillHeight: true

                SideView {}
            }

            Rectangle {
                id: datamodelSplit
                color: Constants.overviewBackgroundColor(rootWindow.isDarkMode)

                SplitView.minimumHeight: dataModelOverview.collapsed
                                         ? dataModelOverview.headerHeight : 90
                SplitView.maximumHeight: dataModelOverview.collapsed
                                         ? dataModelOverview.headerHeight : 100000
                SplitView.preferredHeight: parent.height / 3

                DataModelOverview {
                    id: dataModelOverview
                }
            }
        }

    }

    Rectangle {
        id: centerItem
        SplitView.minimumWidth: 50
        SplitView.fillWidth: true
        color: Constants.mainContentColor(rootWindow.isDarkMode)

        // Takes the place of the collapsed sidebar; a click anywhere on it brings it back.
        SidebarActionButton {
            id: sidebarStrip
            objectName: "sidebarStrip"
            visible: overviewRoot.sidebarCollapsed
            anchors.left: parent.left
            anchors.top: parent.top
            anchors.bottom: parent.bottom
            width: visible ? 30 : 0
            isDarkMode: rootWindow.isDarkMode
            Accessible.name: qsTrId("sidebar.show")
            onClicked: overviewRoot.toggleSidebar()

            Rectangle {
                anchors.fill: parent
                z: -2
                color: Constants.overviewBackgroundColor(rootWindow.isDarkMode)
            }
            NavigationIcon {
                id: sidebarStripIcon
                anchors.horizontalCenter: parent.horizontalCenter
                y: 14
                symbol: "expand"
                iconColor: Constants.mutedForegroundColor(rootWindow.isDarkMode)
            }
            Label {
                anchors.horizontalCenter: parent.horizontalCenter
                y: sidebarStripIcon.y + sidebarStripIcon.height + 12 + (width - height) / 2
                rotation: 90
                text: qsTrId("sidebar.show")
                font.pixelSize: Constants.bodyFontSize
                color: Constants.secondaryTextColor(rootWindow.isDarkMode)
            }
        }

        Column {
            anchors.top: parent.top
            anchors.bottom: parent.bottom
            anchors.left: sidebarStrip.right
            anchors.right: parent.right

            Item {
                id: bar
                property int currentIndex: 0

                width: parent.width
                height: 36

                Rectangle {
                    anchors.fill: parent
                    color: Constants.headerBackgroundColor(rootWindow.isDarkMode)
                }

                Flickable {
                    id: tabFlickable
                    anchors.left: parent.left
                    anchors.right: splitViewStatus.visible
                                   ? splitViewStatus.left : sideBySideButton.left
                    anchors.rightMargin: 6
                    anchors.top: parent.top
                    anchors.topMargin: 4
                    anchors.bottom: parent.bottom
                    clip: true
                    contentWidth: tabRow.width
                    contentHeight: height
                    flickableDirection: Flickable.HorizontalFlick
                    boundsBehavior: Flickable.StopAtBounds

                    function revealTab(index) {
                        const tab = index < overviewRoot.replayTabOffset ? tabRow.children[index] : replayTabButtons.itemAt(index - overviewRoot.replayTabOffset)
                        if (!tab)
                            return
                        const rightEdge = tab.x + tab.width
                        const target = tab.x < contentX ? tab.x
                                     : rightEdge > contentX + width ? rightEdge - width
                                     : contentX
                        contentX = Math.max(0, Math.min(target, contentWidth - width))
                    }

                    onWidthChanged: revealTab(bar.currentIndex)
                    onContentWidthChanged: Qt.callLater(function() { revealTab(bar.currentIndex) })

                    Connections {
                        target: bar
                        function onCurrentIndexChanged() {
                            tabFlickable.revealTab(bar.currentIndex)
                        }
                    }

                    WheelHandler {
                        onWheel: function(event) {
                            const delta = event.pixelDelta.x || event.pixelDelta.y
                                       || event.angleDelta.x / 3 || event.angleDelta.y / 3
                            tabFlickable.contentX = Math.max(0, Math.min(
                                tabFlickable.contentX - delta,
                                tabFlickable.contentWidth - tabFlickable.width))
                            event.accepted = true
                        }
                    }

                    Row {
                        id: tabRow
                        height: tabFlickable.height
                        spacing: 0

                        InsightTabButton {
                            tabText: qsTrId("tab.details")
                            tabIcon: "details"
                            checked: overviewRoot.multiViewEnabled
                                     ? overviewRoot.splitDetails
                                     : bar.currentIndex === 0
                            paneToggleMode: overviewRoot.multiViewEnabled
                            paneIncluded: overviewRoot.splitDetails
                            paneToggleToolTip:
                                overviewRoot.tabToggleToolTip(0)
                            onClicked: overviewRoot.activateView(0)
                            onActiveFocusChanged: if (activeFocus) tabFlickable.revealTab(0)
                            height: parent.height
                            width: Math.max(130, minimumTabWidth)
                        }
                        InsightTabButton {
                            tabText: qsTrId("tab.nodes")
                            tabIcon: "nodes"
                            checked: overviewRoot.multiViewEnabled
                                     ? overviewRoot.splitNodes
                                     : bar.currentIndex === 1
                            paneToggleMode: overviewRoot.multiViewEnabled
                            paneIncluded: overviewRoot.splitNodes
                            paneToggleToolTip:
                                overviewRoot.tabToggleToolTip(1)
                            showLeftSeparator: overviewRoot.multiViewEnabled
                                               ? !overviewRoot.splitDetails
                                                 && !overviewRoot.splitNodes
                                               : bar.currentIndex !== 0
                                                 && bar.currentIndex !== 1
                            onClicked: overviewRoot.activateView(1)
                            onActiveFocusChanged: if (activeFocus) tabFlickable.revealTab(1)
                            height: parent.height
                            width: Math.max(130, minimumTabWidth)
                        }
                        InsightTabButton {
                            tabText: qsTrId("tab.statistics")
                            tabIcon: "statistics"
                            checked: overviewRoot.multiViewEnabled
                                     ? overviewRoot.splitStatistics
                                     : bar.currentIndex === 2
                            paneToggleMode: overviewRoot.multiViewEnabled
                            paneIncluded: overviewRoot.splitStatistics
                            paneToggleToolTip:
                                overviewRoot.tabToggleToolTip(2)
                            showLeftSeparator: overviewRoot.multiViewEnabled
                                               ? !overviewRoot.splitNodes
                                                 && !overviewRoot.splitStatistics
                                               : bar.currentIndex !== 1
                                                 && bar.currentIndex !== 2
                            onClicked: overviewRoot.activateView(2)
                            onActiveFocusChanged: if (activeFocus) tabFlickable.revealTab(2)
                            height: parent.height
                            width: Math.max(130, minimumTabWidth)
                        }
                        InsightTabButton {
                            tabText: qsTrId("tab.tester")
                            tabIcon: "tester"
                            checked: overviewRoot.multiViewEnabled
                                     ? overviewRoot.splitTester
                                     : bar.currentIndex === 3
                            paneToggleMode: overviewRoot.multiViewEnabled
                            paneIncluded: overviewRoot.splitTester
                            paneToggleToolTip:
                                overviewRoot.tabToggleToolTip(3)
                            showLeftSeparator: overviewRoot.multiViewEnabled
                                               ? !overviewRoot.splitStatistics
                                                 && !overviewRoot.splitTester
                                               : bar.currentIndex !== 2
                                                 && bar.currentIndex !== 3
                            onClicked: overviewRoot.activateView(3)
                            onActiveFocusChanged: if (activeFocus) tabFlickable.revealTab(3)
                            height: parent.height
                            width: Math.max(130, minimumTabWidth)
                        }
                        InsightTabButton {
                            tabText: qsTrId("tab.listener")
                            tabIcon: "listener"
                            checked: overviewRoot.multiViewEnabled
                                     ? overviewRoot.splitListener
                                     : bar.currentIndex === 4
                            paneToggleMode: overviewRoot.multiViewEnabled
                            paneIncluded: overviewRoot.splitListener
                            paneToggleToolTip:
                                overviewRoot.tabToggleToolTip(4)
                            showLeftSeparator: overviewRoot.multiViewEnabled
                                               ? !overviewRoot.splitTester
                                                 && !overviewRoot.splitListener
                                               : bar.currentIndex !== 3
                                                 && bar.currentIndex !== 4
                            onClicked: overviewRoot.activateView(4)
                            onActiveFocusChanged: if (activeFocus) tabFlickable.revealTab(4)
                            height: parent.height
                            width: Math.max(130, minimumTabWidth)
                        }
                        Repeater {
                            id: replayTabButtons
                            model: replayTabs
                            delegate: InsightTabButton {
                                required property int index
                                required property string title
                                required property var session
                                objectName: "replayTabButton-" + index
                                tabText: title
                                tabIcon: "replay"
                                closable: true
                                checked: overviewRoot.multiViewEnabled
                                         ? overviewRoot.isSplitViewSelected(overviewRoot.replayTabOffset + index)
                                         : bar.currentIndex === overviewRoot.replayTabOffset + index
                                paneToggleMode: overviewRoot.multiViewEnabled
                                paneIncluded: overviewRoot.isSplitViewSelected(overviewRoot.replayTabOffset + index)
                                paneToggleToolTip: overviewRoot.tabToggleToolTip(overviewRoot.replayTabOffset + index)
                                onClicked: overviewRoot.activateView(overviewRoot.replayTabOffset + index)
                                onCloseRequested: replayTabs.closeTab(index)
                                onActiveFocusChanged: if (activeFocus) tabFlickable.revealTab(overviewRoot.replayTabOffset + index)
                                height: tabRow.height
                                width: Math.min(280, Math.max(150, minimumTabWidth))
                            }
                        }
                    }

                }

                Rectangle {
                    id: splitViewStatus
                    visible: overviewRoot.multiViewEnabled
                             && bar.width >= tabRow.width + width + sideBySideButton.width + 24
                    anchors.right: sideBySideButton.left
                    anchors.rightMargin: 6
                    anchors.verticalCenter: parent.verticalCenter
                    width: splitViewStatusLabel.implicitWidth + 16
                    height: 22
                    radius: 11
                    color: Constants.accentTintColor
                    border.width: 1
                    border.color: Constants.accentColor

                    Label {
                        id: splitViewStatusLabel
                        anchors.centerIn: parent
                        text: qsTrId("tab.side-by-side.status").arg(
                                  overviewRoot.splitViewCount)
                        color: Constants.accentTintTextColor
                        font.pixelSize: Constants.captionFontSize
                        font.bold: true
                    }
                }

                Rectangle {
                    id: sideBySideButton
                    opacity: enabled ? 1 : 0.4
                    anchors.right: parent.right
                    anchors.rightMargin: 6
                    anchors.verticalCenter: parent.verticalCenter
                    width: 32
                    height: 28
                    radius: Constants.controlRadius
                    color: overviewRoot.splitModeActive
                           ? Constants.mainContentColor(rootWindow.isDarkMode)
                           : sideBySideMouseArea.containsMouse
                             ? Constants.flatButtonHoverColor
                             : "transparent"
                    border.width: 1
                    border.color: overviewRoot.splitModeActive
                                  ? Constants.accentColor
                                  : sideBySideMouseArea.containsMouse
                                    ? Constants.designBorderColor(
                                          rootWindow.isDarkMode)
                                    : "transparent"

                    SplitViewIcon {
                        anchors.centerIn: parent
                        width: 18
                        height: 16
                        iconColor: overviewRoot.splitModeActive
                                   ? Constants.accentColor
                                   : Constants.mutedForegroundColor(
                                         rootWindow.isDarkMode)
                    }

                    MouseArea {
                        id: sideBySideMouseArea
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: overviewRoot.toggleSplitMode()
                    }

                    ToolTip {
                        id: sideBySideTooltip
                        parent: sideBySideButton
                        visible: sideBySideMouseArea.containsMouse
                        delay: 500
                        text: overviewRoot.splitModeActive
                              ? qsTrId("tab.side-by-side.disable")
                              : qsTrId("tab.side-by-side.enable")
                        contentItem: Label {
                            text: sideBySideTooltip.text
                        }
                        background: Rectangle {
                            border.width: 1
                            border.color: Constants.borderColor(
                                              rootWindow.isDarkMode)
                            color: Constants.cardBackgroundColor(
                                       rootWindow.isDarkMode)
                        }
                    }

                }
            }
            SplitView {
                id: mainLayoutId
                width: parent.width
                height: parent.height - bar.height
                orientation: Qt.Horizontal
                handle: ResizeHandle { orientation: mainLayoutId.orientation }

                Item {
                    id: inspectTab
                    clip: true
                    visible: overviewRoot.isViewVisible(0)
                    SplitView.minimumWidth: 160
                    SplitView.preferredWidth:
                        mainLayoutId.width / overviewRoot.visibleViewCount()

                    ColumnLayout {
                        anchors.centerIn: parent
                        width: Math.min(380, Math.max(0, parent.width - 32))
                        spacing: 8

                        DetailBadge {
                            Layout.alignment: Qt.AlignHCenter
                            Layout.preferredWidth: 44
                            Layout.preferredHeight: 44
                            radius: 13
                            kind: "selection"
                            iconScale: 1.45
                        }

                        Label {
                            Layout.fillWidth: true
                            Layout.topMargin: 4
                            Layout.minimumWidth: 0
                            wrapMode: Text.Wrap
                            text: qsTrId("general.nothing.selected")
                            horizontalAlignment: Text.AlignHCenter
                            font.pixelSize: Constants.pageTitleFontSize
                            font.bold: true
                        }

                        Label {
                            Layout.fillWidth: true
                            Layout.minimumWidth: 0
                            text: qsTrId("details.selection.hint")
                            horizontalAlignment: Text.AlignHCenter
                            wrapMode: Text.Wrap
                            color: Constants.hintTextColor
                        }
                    }

                    StackView {
                        id: stackView
                        anchors.fill: parent
                    }
                }
                Item {
                    id: nodesTab
                    visible: overviewRoot.isViewVisible(1)
                    SplitView.minimumWidth: 160
                    SplitView.preferredWidth:
                        mainLayoutId.width / overviewRoot.visibleViewCount()

                    NodeView {
                        id: nodeView
                        anchors.fill: parent
                    }
                }
                Item {
                    id: statisticsTab
                    visible: overviewRoot.isViewVisible(2)
                    SplitView.minimumWidth: 160
                    SplitView.preferredWidth:
                        mainLayoutId.width / overviewRoot.visibleViewCount()

                    StatisticsWindow {
                        id: statisticsWindow
                    }
                }
                Item {
                    id: testerTab
                    visible: overviewRoot.isViewVisible(3)
                    SplitView.minimumWidth: 160
                    SplitView.preferredWidth:
                        mainLayoutId.width / overviewRoot.visibleViewCount()

                    TesterView {
                        id: testerView
                    }
                }
                Item {
                    id: listenerTab
                    visible: overviewRoot.isViewVisible(4)
                    SplitView.minimumWidth: 160
                    SplitView.preferredWidth:
                        mainLayoutId.width / overviewRoot.visibleViewCount()
                    SplitView.fillWidth: true

                    ListenerView {
                        id: listenerView
                    }
                }
                Repeater {
                    id: replayViews
                    model: replayTabs
                    delegate: Item {
                        required property int index
                        required property var session
                        visible: overviewRoot.isViewVisible(overviewRoot.replayTabOffset + index)
                        SplitView.minimumWidth: 160
                        SplitView.preferredWidth: mainLayoutId.width / overviewRoot.visibleViewCount()
                        SplitView.fillWidth: true
                        ReplayView { replayModel: parent.session }
                    }
                }
            }
        }
    }

    function clearView() {
        if (stackView) {
            stackView.clear()
        }
        if (childView) {
            childView.destroy()
        }    
    }

    function toggleSidebar() {
        sidebarCollapsed = !sidebarCollapsed
    }

    function showView(name, data) {
        clearView()
        console.log("Create component " + name)
        var childComponent = Qt.createComponent("qrc:/src/views/" + name)
        if (childComponent.status === Component.Ready) {
            childView = childComponent.createObject(stackView, data);
            stackView.replace(childView);
        } else {
            console.log("Failed to create component " + name, childComponent.errorString())
        }
    }

    function showDomainView(domainId) {
        showView("selection_details/DomainView.qml", {
                            domainId: domainId
                        })
    }

    function showHostView(domainId, summary) {
        showView("selection_details/HostView.qml", {
                            domainId: domainId,
                            summary: summary
                        })
    }

    function showProcessView(domainId, summary) {
        showView("selection_details/ProcessView.qml", {
                            domainId: domainId,
                            summary: summary
                        })
    }

    function showParticipantView(domainId, pkey, vendorName) {
        showView("selection_details/ParticipantView.qml", {
                            domainId: domainId,
                            participantKey: pkey,
                            vendorName: vendorName
                        })
    }

    // Lives here, so it stays open when another topic is selected.
    EndpointCompareWindow {
        id: endpointCompareWindow
    }

    Connections {
        target: endpointCompareModel
        function onCompared() {
            endpointCompareWindow.show()
            endpointCompareWindow.raise()
            endpointCompareWindow.requestActivate()
        }
    }

    function showTopicEndpointView(domainId, topicName) {
        showView("selection_details/TopicEndpointView.qml", {
                            domainId: domainId,
                            topicName: topicName
                        })
    }

    function createEndpointForTopic(domainId, topicName, entityType) {
        if (!childView || childView.topicName !== topicName
                || childView.domainId !== domainId
                || typeof childView.requestCreateEndpoint !== "function")
            showTopicEndpointView(domainId, topicName)
        if (childView && typeof childView.requestCreateEndpoint === "function")
            childView.requestCreateEndpoint(entityType)
    }

    function showEndpointView(domainId, endpKey, topicName, isWriter) {
        showView("selection_details/EndpointView.qml", {
                            domainId: domainId,
                            endpointKey: endpKey,
                            topicName: topicName,
                            isWriter: isWriter
                        })
    }

    function aboutToClose() {
        statisticsWindow.aboutToClose()
        nodeView.aboutToClose()
        if (childView && typeof childView.aboutToClose === "function") {
            childView.aboutToClose()
        }
        clearView()
    }

    Shortcut {
        sequences: [ StandardKey.New ]
        sequence: "Ctrl+1"
        onActivated: {
            console.log("Ctrl+1 pressed!")
            switchToTab(0)
        }
    }

    Shortcut {
        sequences: [ StandardKey.New ]
        sequence: "Ctrl+2"
        onActivated: {
            console.debug("Ctrl+2 pressed!")
            switchToTab(1)
        }
    }

    Shortcut {
        sequences: [ StandardKey.New ]
        sequence: "Ctrl+3"
        onActivated: {
            console.debug("Ctrl+3 pressed!")
            switchToTab(2)
        }
    }

    Shortcut {
        sequences: [ StandardKey.New ]
        sequence: "Ctrl+4"
        onActivated: {
            console.debug("Ctrl+4 pressed!")
            switchToTab(3)
        }
    }

    Shortcut {
        sequences: [ StandardKey.New ]
        sequence: "Ctrl+5"
        onActivated: {
            console.debug("Ctrl+5 pressed!")
            switchToTab(4)
        }
    }

    Shortcut {
        sequence: "Ctrl+B"
        onActivated: overviewRoot.toggleSidebar()
    }

    Shortcut {
        sequence: "Ctrl+6"
        onActivated: {
            console.debug("Ctrl+6 pressed!")
            overviewRoot.toggleSplitMode()
        }
    }

    function isSplitViewSelected(index) {
        if (index === 0)
            return splitDetails
        if (index === 1)
            return splitNodes
        if (index === 2)
            return splitStatistics
        if (index === 3)
            return splitTester
        if (index === 4)
            return splitListener
        if (index >= replayTabOffset)
            return splitReplays.includes(index - replayTabOffset)
        return false
    }

    function setSplitViewSelected(index, selected) {
        if (index === 0)
            splitDetails = selected
        else if (index === 1)
            splitNodes = selected
        else if (index === 2)
            splitStatistics = selected
        else if (index === 3)
            splitTester = selected
        else if (index === 4)
            splitListener = selected
        else if (index >= replayTabOffset) {
            const rows = splitReplays.filter(row => row !== index - replayTabOffset)
            if (selected)
                rows.push(index - replayTabOffset)
            splitReplays = rows
        }
    }

    function toggleSplitView(index) {
        if (splitModeActive
                && isSplitViewSelected(index)
                && splitViewCount === 1) {
            return
        }
        setSplitViewSelected(index, !isSplitViewSelected(index))
        resetSplitViewWidths()
    }

    function toggleSplitMode() {
        if (splitModeActive) {
            exitSplitMode()
            return
        }

        clearSplitViews()
        setSplitViewSelected(bar.currentIndex, true)
        splitModeActive = true
        resetSplitViewWidths()
    }

    function exitSplitMode() {
        for (let i = 0; i < replayTabOffset + replayTabs.count; ++i) {
            if (isSplitViewSelected(i)) {
                bar.currentIndex = i
                break
            }
        }
        splitModeActive = false
        clearSplitViews()
    }

    function clearSplitViews() {
        splitDetails = false
        splitNodes = false
        splitStatistics = false
        splitTester = false
        splitListener = false
        splitReplays = []
        resetSplitViewWidths()
    }

    function isViewVisible(index) {
        return multiViewEnabled
                ? isSplitViewSelected(index)
                : bar.currentIndex === index
    }

    function visibleViewCount() {
        return multiViewEnabled ? Math.max(1, splitViewCount) : 1
    }

    function resetSplitViewWidths() {
        Qt.callLater(function() {
            const paneWidth = mainLayoutId.width / visibleViewCount()
            inspectTab.SplitView.preferredWidth = paneWidth
            nodesTab.SplitView.preferredWidth = paneWidth
            statisticsTab.SplitView.preferredWidth = paneWidth
            testerTab.SplitView.preferredWidth = paneWidth
            listenerTab.SplitView.preferredWidth = paneWidth
            for (let i = 0; i < replayViews.count; ++i) {
                const pane = replayViews.itemAt(i)
                if (pane)
                    pane.SplitView.preferredWidth = paneWidth
            }
        })
    }

    function showReplay(index) {
        showTab(replayTabOffset + index)
    }

    Connections {
        target: replayTabs
        function onClosed(index) {
            overviewRoot.splitReplays = overviewRoot.splitReplays
                    .filter(row => row !== index).map(row => row > index ? row - 1 : row)
            const closedTab = overviewRoot.replayTabOffset + index
            if (bar.currentIndex > closedTab)
                bar.currentIndex--
            else if (bar.currentIndex === closedTab)
                bar.currentIndex = Math.min(closedTab, overviewRoot.replayTabOffset + replayTabs.count - 1)
            if (overviewRoot.multiViewEnabled && overviewRoot.splitViewCount === 0)
                overviewRoot.setSplitViewSelected(bar.currentIndex, true)
            overviewRoot.resetSplitViewWidths()
        }
    }

    function showTab(index) {
        bar.currentIndex = index
        if (multiViewEnabled) {
            setSplitViewSelected(index, true)
            resetSplitViewWidths()
        }
        Qt.callLater(function() { tabFlickable.revealTab(index) })
    }

    function showTester(selectedIndex) {
        showTab(3)
        testerView.selectPreset(selectedIndex)
    }

    function showListener() {
        showTab(4)
    }

    function activateView(index) {
        if (multiViewEnabled) {
            toggleSplitView(index)
        } else {
            bar.currentIndex = index
        }
        Qt.callLater(function() { tabFlickable.revealTab(index) })
    }

    function tabToggleToolTip(index) {
        if (splitModeActive
                && isSplitViewSelected(index)
                && splitViewCount === 1) {
            return qsTrId("tab.side-by-side.last-pane")
        }
        return isSplitViewSelected(index)
                ? qsTrId("tab.side-by-side.remove")
                : qsTrId("tab.side-by-side.add")
    }

    function switchToTab(targetIndex) {
        activateView(targetIndex)
    }

}
