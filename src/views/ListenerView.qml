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
import QtQuick.Layouts
import QtQuick.Dialogs

import org.eclipse.cyclonedds.insight
import "qrc:/src/views/selection_details"
import "qrc:/src/views/elements"
import "qrc:/src/views/icons"

Rectangle {
    id: listenerTabId
    anchors.fill: parent
    color: Constants.mainContentColor(rootWindow.isDarkMode)
    property bool treeView: true
    property bool autoScrollEnabled: true
    // The list also waits while the pointer is over it, so that a message
    // does not move away before a click on it completes.
    readonly property bool followingMessages: autoScrollEnabled && (!messagesHover.hovered || resumedByButton)
    property bool resumedByButton: false
    onFollowingMessagesChanged: scrollToNewest()
    readonly property color surfaceColor: Constants.cardBackgroundColor(rootWindow.isDarkMode)
    readonly property color borderColor: Constants.designBorderColor(rootWindow.isDarkMode)

    Settings {
        id: listenerSettings
        category: "listener"
        property bool readersExpanded: false
    }

    component HeaderButton: Basic.Button {
        id: headerButton
        property string symbol: ""

        implicitHeight: 28
        leftPadding: 10
        rightPadding: 10
        topPadding: 0
        bottomPadding: 0
        hoverEnabled: true
        opacity: enabled ? 1 : 0.45

        contentItem: Row {
            spacing: 7

            NavigationIcon {
                anchors.verticalCenter: parent.verticalCenter
                width: 15
                height: 15
                symbol: headerButton.symbol
                iconColor: Constants.mutedForegroundColor(rootWindow.isDarkMode)
            }
            Label {
                anchors.verticalCenter: parent.verticalCenter
                text: headerButton.text
            }
        }
        background: Rectangle {
            radius: Constants.controlRadius
            color: headerButton.down || headerButton.hovered
                   ? (rootWindow.isDarkMode ? "#383838" : "#e9e9e9")
                   : (rootWindow.isDarkMode ? "#292929" : "#f5f5f5")
            border.width: 1
            border.color: headerButton.visualFocus ? Constants.accentColor : listenerTabId.borderColor
        }
        HoverHandler {
            cursorShape: Qt.PointingHandCursor
        }
    }

    component DetailValue: TextEdit {
        readOnly: true
        selectByMouse: true
        wrapMode: Text.Wrap
        padding: 0
        color: Constants.secondaryTextColor(rootWindow.isDarkMode)
        Layout.fillWidth: true
        onActiveFocusChanged: {
            if (activeFocus) {
                listenerTabId.autoScrollEnabled = false;
            }
        }
    }

    function scrollToNewest() {
        if (listenerTabId.followingMessages) {
            listView.forceLayout()
            listView.positionViewAtEnd()
        }
    }

    TextMetrics {
        id: messageNumberMetrics
        font.pixelSize: Constants.captionFontSize
        text: "9".repeat(String(receiverModel.totalReceivedCount).length)
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Constants.pageMargin
        spacing: 10

        RowLayout {
            Layout.fillWidth: true
            Layout.preferredHeight: 30
            spacing: 9

            DetailBadge {
                kind: "listener"
            }

            Label {
                text: qsTrId("tab.listener")
                font.pixelSize: Constants.pageTitleFontSize
                font.bold: true
            }

            Item {
                Layout.fillWidth: true
            }

            HeaderButton {
                objectName: "listenerTreeToggle"
                // Names the view that a click leads to.
                symbol: listenerTabId.treeView ? "text" : "tree"
                text: listenerTabId.treeView ? qsTrId("listener.show.text") : qsTrId("listener.show.tree")
                onClicked: listenerTabId.treeView = !listenerTabId.treeView
            }

            HeaderButton {
                objectName: "listenerClear"
                symbol: "delete"
                text: qsTrId("listener.clear")
                enabled: receiverModel.messageCount > 0
                onClicked: receiverModel.clear()
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            Rectangle {
                id: viewModeSelector
                Layout.preferredWidth: Math.min(160, listenerTabId.width * 0.34)
                Layout.preferredHeight: 32
                radius: 5
                color: rootWindow.isDarkMode ? "#292929" : "#e9e9e9"
                border.width: 1
                border.color: rootWindow.isDarkMode ? "#484848" : "#d0d0d0"

                Row {
                    anchors.fill: parent
                    anchors.margins: 2
                    spacing: 2

                    Repeater {
                        model: [qsTrId("listener.view.log.short"),
                                qsTrId("listener.view.instances.short")]

                        Basic.ToolButton {
                            id: modeOption
                            required property int index
                            required property string modelData
                            readonly property bool selected: receiverModel.instanceView === (index === 1)
                            width: (parent.width - parent.spacing) / 2
                            height: parent.height
                            padding: 4
                            hoverEnabled: true
                            Accessible.name: index === 0 ? qsTrId("listener.view.log")
                                                       : qsTrId("listener.view.instances")
                            Accessible.checkable: true
                            Accessible.checked: selected
                            onClicked: receiverModel.instanceView = index === 1

                            contentItem: Label {
                                text: modeOption.modelData
                                horizontalAlignment: Text.AlignHCenter
                                verticalAlignment: Text.AlignVCenter
                                elide: Text.ElideRight
                                color: Constants.secondaryTextColor(rootWindow.isDarkMode)
                            }
                            background: Rectangle {
                                radius: 3
                                color: modeOption.selected
                                       ? (rootWindow.isDarkMode ? "#484848" : "#ffffff")
                                       : modeOption.hovered
                                         ? (rootWindow.isDarkMode ? "#363636" : Constants.lightDesignBorder)
                                         : "transparent"
                                border.width: modeOption.selected || modeOption.visualFocus ? 1 : 0
                                border.color: modeOption.visualFocus ? Constants.accentColor
                                              : rootWindow.isDarkMode ? "#747474" : "#c6c6c6"
                            }
                            HoverHandler {
                                cursorShape: Qt.PointingHandCursor
                            }
                        }
                    }
                }
            }

            SidebarSearchField {
                objectName: "listenerMessageSearch"
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                showToolTips: false
                placeholderText: qsTrId("sidebar.search.enter")
                onSearchChanged: text => receiverProxyModel.searchText = text
            }

            SidebarIconButton {
                id: actionsButton
                objectName: "listenerMore"
                Layout.preferredHeight: 28
                symbol: "more"
                showToolTip: false
                toolTipText: qsTrId("general.more")
                highlighted: actionsMenu.visible
                onClicked: actionsMenu.open()

                Menu {
                    id: actionsMenu
                    x: actionsButton.width - width
                    y: actionsButton.height + 4
                    width: Math.min(Math.max(implicitWidth, 320), listenerTabId.width - 2 * Constants.pageMargin)

                    MenuItem {
                        text: qsTrId("listener.watch.clear")
                        onTriggered: receiverModel.clearWatchlist()
                    }

                    MenuSeparator {}

                    MenuItem {
                        text: qsTrId("listener.preset.import")
                        onTriggered: importListenerPresetDialog.open()
                    }
                    MenuItem {
                        objectName: "listenerPresetExport"
                        text: qsTrId("listener.preset.export")
                        enabled: listenerModel.count > 0
                        onTriggered: exportListenerPresetDialog.open()
                    }
                    MenuSeparator {}

                    MenuItem {
                        objectName: "listenerLogExport"
                        text: qsTrId("listener.sample.export")
                        enabled: receiverModel.messageCount > 0
                        onTriggered: exportSampleLogFileDialog.open()
                    }

                    MenuItem {
                        objectName: "listenerReplayExport"
                        text: qsTrId("listener.replay.export")
                        enabled: receiverModel.replayCount > 0
                        onTriggered: exportReplayDialog.open()
                    }

                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 8

            SplitView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                orientation: Qt.Horizontal
                handle: ResizeHandle {}

                Rectangle {
                    color: listenerTabId.surfaceColor
                    radius: Constants.cardRadius
                    border.width: 1
                    border.color: listenerTabId.borderColor
                    SplitView.fillWidth: true
                    SplitView.minimumWidth: 200

                    HoverHandler {
                        id: messagesHover
                        onHoveredChanged: {
                            if (!hovered)
                                listenerTabId.resumedByButton = false
                        }
                    }

                    ListView {
                        id: listView
                        anchors.fill: parent
                        model: receiverProxyModel
                        anchors.margins: 10
                        clip: true
                        reuseItems: true
                        onContentHeightChanged: {
                            if (listenerTabId.followingMessages)
                                positionViewAtEnd()
                        }

                        delegate: Column {
                            id: sampleDelegate
                            width: ListView.view.width - listenerScrollBar.width
                            property bool sampleInfoVisible: false
                            property bool treeInitialized: false

                            ListView.onReused: {
                                sampleInfoVisible = false
                                treeInitialized = listenerTabId.treeView
                                if (treeLoader.item)
                                    treeLoader.item.resetExpansion()
                            }

                            Item {
                                height: index > 0 ? 4 : 0
                                width: parent.width
                            }
                            Rectangle {
                                visible: index > 0
                                width: parent.width
                                height: 1
                                color: Constants.separatorColor(rootWindow.isDarkMode)
                            }
                            Item {
                                height: index > 0 ? 4 : 0
                                width: parent.width
                            }

                            RowLayout {
                                width: parent.width
                                spacing: 6

                                Label {
                                    objectName: "messageNumber-" + index
                                    Layout.rightMargin: 12
                                    text: model.messageNumber
                                    font: messageNumberMetrics.font
                                    color: Constants.secondaryTextColor(rootWindow.isDarkMode)
                                    horizontalAlignment: Text.AlignRight
                                    Layout.preferredWidth: Math.max(32, messageNumberMetrics.advanceWidth)
                                    Layout.alignment: Qt.AlignTop
                                    Layout.topMargin: 4
                                }

                                Item {
                                    id: sampleContent
                                    // Roles are undefined while the list keeps the row for reuse.
                                    readonly property bool showingTree: listenerTabId.treeView
                                                                        && !!model.hasStructured
                                                                        && (treeLoader.status !== Loader.Ready
                                                                            || !treeLoader.item || treeLoader.item.hasPayload)
                                    implicitHeight: showingTree
                                                    ? (treeLoader.item ? treeLoader.item.implicitHeight : 24)
                                                    : receivedMessageText.implicitHeight
                                    Layout.fillWidth: true
                                    Layout.alignment: Qt.AlignTop

                                    Loader {
                                        id: treeLoader
                                        width: parent.width
                                        visible: sampleContent.showingTree
                                        active: listenerTabId.treeView || sampleDelegate.treeInitialized
                                        onLoaded: sampleDelegate.treeInitialized = true
                                        sourceComponent: MessageTree {
                                            onInteractionStarted: listenerTabId.autoScrollEnabled = false
                                            treeVisible: sampleContent.showingTree
                                            payloadJson: model.structuredJson || ""
                                            rootLabel: model.topicName
                                            scope: model.readerId + ":" + model.topicType + ":" + model.topicName
                                        }
                                    }

                                    TextEdit {
                                        id: receivedMessageText
                                        width: parent.width
                                        visible: !sampleContent.showingTree
                                        text: visible ? model.receivedMsg || "" : ""
                                        readOnly: true
                                        color: rootWindow.isDarkMode ? "white" : "black"
                                        wrapMode: Text.Wrap
                                        selectByMouse: true
                                        padding: 2
                                        onActiveFocusChanged: {
                                            if (activeFocus) {
                                                listenerTabId.autoScrollEnabled = false;
                                            }
                                        }
                                    }

                                }

                                TextEdit {
                                    id: receivedTimestampText
                                    objectName: "messageTimestamp-" + index
                                    text: model.receivedTimestamp
                                    readOnly: true
                                    selectByMouse: true
                                    padding: 0
                                    color: Constants.secondaryTextColor(rootWindow.isDarkMode)
                                    font.pixelSize: Constants.captionFontSize
                                    Layout.alignment: Qt.AlignTop
                                    Layout.topMargin: 4
                                    onActiveFocusChanged: {
                                        if (activeFocus)
                                            listenerTabId.autoScrollEnabled = false
                                    }
                                }

                                Rectangle {
                                    visible: !model.validData
                                    implicitWidth: invalidSampleLabel.implicitWidth + 12
                                    implicitHeight: 24
                                    radius: Constants.badgeRadius
                                    color: Constants.errorColor
                                    Layout.alignment: Qt.AlignTop

                                    Label {
                                        id: invalidSampleLabel
                                        anchors.centerIn: parent
                                        text: qsTrId("listener.sample.invalid")
                                        color: "white"
                                        font.bold: true
                                        font.pixelSize: Constants.captionFontSize
                                    }
                                }

                                IconActionButton {
                                    objectName: "sampleInfo-" + index
                                    icon: "info"
                                    active: sampleDelegate.sampleInfoVisible
                                    Layout.alignment: Qt.AlignTop
                                    onClicked: sampleDelegate.sampleInfoVisible =
                                               !sampleDelegate.sampleInfoVisible
                                }

                            }

                            Loader {
                                width: parent.width
                                active: sampleDelegate.sampleInfoVisible
                                visible: active
                                sourceComponent: Rectangle {
                                    width: parent.width
                                    height: sampleInfoLayout.implicitHeight + 12
                                    radius: Constants.controlRadius
                                    color: rootWindow.isDarkMode
                                           ? Constants.mainContentBackgroundColor(true)
                                           : "#eeeeee"
                                    border.width: 1
                                    border.color: listenerTabId.borderColor

                                    ColumnLayout {
                                        id: sampleInfoLayout
                                        anchors.fill: parent
                                        anchors.margins: 6
                                        spacing: 6

                                        Rectangle {
                                            Layout.fillWidth: true
                                            implicitHeight: originLayout.implicitHeight + 12
                                            radius: Constants.controlRadius
                                            color: rootWindow.isDarkMode ? "#292929" : "#fafafa"

                                            ColumnLayout {
                                                id: originLayout
                                                anchors.fill: parent
                                                anchors.margins: 6
                                                spacing: 3

                                                Label {
                                                    text: qsTrId("listener.sample.group.path")
                                                    color: Constants.secondaryTextColor(rootWindow.isDarkMode)
                                                    font.bold: true
                                                    font.pixelSize: Constants.captionFontSize
                                                }
                                                GridLayout {
                                                    Layout.fillWidth: true
                                                    columns: 2
                                                    columnSpacing: 12
                                                    rowSpacing: 2

                                                    Label { text: qsTrId("participant.domain"); font.bold: true }
                                                    DetailValue {
                                                        objectName: "messageDomain-" + index
                                                        text: model.domainId >= 0 ? model.domainId : "-"
                                                    }
                                                    Label { text: qsTrId("listener.sample.sent.from"); font.bold: true }
                                                    DetailValue {
                                                        text: model.writerApplication + ":"
                                                              + model.writerProcessId + "@"
                                                              + model.writerHostname
                                                    }
                                                    Label { text: qsTrId("listener.sample.writer.addresses"); font.bold: true }
                                                    DetailValue {
                                                        text: model.writerAddresses
                                                    }
                                                    Label { text: qsTrId("listener.sample.writer.id"); font.bold: true }
                                                    DetailValue {
                                                        text: model.writerId
                                                    }
                                                    Label { text: qsTrId("listener.sample.reader.id"); font.bold: true }
                                                    DetailValue {
                                                        text: model.ddsReaderId
                                                    }
                                                    Label { text: qsTrId("listener.sample.topic.name"); font.bold: true }
                                                    DetailValue {
                                                        text: model.topicName
                                                    }
                                                    Label { text: qsTrId("listener.sample.topic.type"); font.bold: true }
                                                    DetailValue {
                                                        text: model.topicType
                                                    }
                                                }
                                            }
                                        }

                                        Rectangle {
                                            Layout.fillWidth: true
                                            implicitHeight: timingLayout.implicitHeight + 12
                                            radius: Constants.controlRadius
                                            color: rootWindow.isDarkMode ? "#292929" : "#fafafa"

                                            ColumnLayout {
                                                id: timingLayout
                                                anchors.fill: parent
                                                anchors.margins: 6
                                                spacing: 3

                                                Label {
                                                    text: qsTrId("listener.sample.group.timing")
                                                    color: Constants.secondaryTextColor(rootWindow.isDarkMode)
                                                    font.bold: true
                                                    font.pixelSize: Constants.captionFontSize
                                                }
                                                GridLayout {
                                                    Layout.fillWidth: true
                                                    columns: 2
                                                    columnSpacing: 12
                                                    rowSpacing: 2

                                                    Label { text: qsTrId("listener.sample.source.timestamp"); font.bold: true }
                                                    DetailValue {
                                                        text: model.sourceTimestamp
                                                    }
                                                    Label { text: qsTrId("listener.sample.received.timestamp"); font.bold: true }
                                                    DetailValue {
                                                        text: model.receivedTimestamp
                                                    }
                                                    Label { text: qsTrId("listener.sample.transmission.time"); font.bold: true }
                                                    DetailValue {
                                                        text: model.transmissionTime
                                                    }
                                                }
                                                Label {
                                                    text: qsTrId("listener.sample.transmission.hint")
                                                    color: Constants.secondaryTextColor(rootWindow.isDarkMode)
                                                    font.pixelSize: Constants.captionFontSize
                                                    font.italic: true
                                                    wrapMode: Text.Wrap
                                                    Layout.fillWidth: true
                                                }
                                            }
                                        }

                                        Rectangle {
                                            Layout.fillWidth: true
                                            implicitHeight: rawInfoLayout.implicitHeight + 12
                                            radius: Constants.controlRadius
                                            color: rootWindow.isDarkMode ? "#292929" : "#fafafa"

                                            ColumnLayout {
                                                id: rawInfoLayout
                                                anchors.fill: parent
                                                anchors.margins: 6
                                                spacing: 3

                                                Label {
                                                    text: qsTrId("listener.sample.group.raw")
                                                    color: Constants.secondaryTextColor(rootWindow.isDarkMode)
                                                    font.bold: true
                                                    font.pixelSize: Constants.captionFontSize
                                                }
                                                DetailValue {
                                                    text: model.sampleInfo
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                        onMovementStarted: {
                            listenerTabId.autoScrollEnabled = false;
                        }
                        ScrollBar.vertical: ScrollBar {
                            id: listenerScrollBar
                            policy: ScrollBar.AsNeeded
                        }
                    }

                    Basic.Button {
                        id: autoScrollButton
                        objectName: "listenerAutoScroll"
                        text: qsTrId("listener.auto.scroll")
                        visible: !listenerTabId.followingMessages && receiverModel.messageCount > 0
                        // Centered, so it covers neither the arrows nor the info buttons.
                        anchors.horizontalCenter: parent.horizontalCenter
                        anchors.bottom: parent.bottom
                        anchors.bottomMargin: 10
                        height: 28
                        leftPadding: 14
                        rightPadding: 14
                        onClicked: {
                            listenerTabId.autoScrollEnabled = true;
                            listenerTabId.resumedByButton = true;
                        }
                        contentItem: Label {
                            text: autoScrollButton.text
                            verticalAlignment: Text.AlignVCenter
                        }
                        background: Rectangle {
                            radius: height / 2
                            color: autoScrollButton.hovered
                                   ? (rootWindow.isDarkMode ? "#484848" : "#e9e9e9")
                                   : (rootWindow.isDarkMode ? "#383838" : "#ffffff")
                            border.width: 1
                            border.color: autoScrollButton.visualFocus ? Constants.accentColor
                                                                       : listenerTabId.borderColor
                        }
                    }
                }

                ListenerReaderPanel {
                    id: readerPanel
                    visible: listenerSettings.readersExpanded
                    SplitView.preferredWidth: 300
                    SplitView.minimumWidth: 220
                    SplitView.maximumWidth: Math.max(220, listenerTabId.width - 240)
                    onCollapseRequested: listenerSettings.readersExpanded = false
                }
            }

            // Takes the place of the collapsed reader panel; a click anywhere on it brings it back.
            SidebarActionButton {
                id: readerStrip
                objectName: "listenerReaderStrip"
                visible: !listenerSettings.readersExpanded
                Layout.preferredWidth: 30
                Layout.fillHeight: true
                isDarkMode: rootWindow.isDarkMode
                Accessible.name: qsTrId("listener.readers.panel.show")
                onClicked: listenerSettings.readersExpanded = true

                Rectangle {
                    anchors.fill: parent
                    z: -2
                    radius: Constants.controlRadius
                    color: listenerTabId.surfaceColor
                    border.width: 1
                    border.color: listenerTabId.borderColor
                }
                NavigationIcon {
                    id: readerStripIcon
                    anchors.horizontalCenter: parent.horizontalCenter
                    y: 12
                    symbol: "collapse"
                    iconColor: Constants.mutedForegroundColor(rootWindow.isDarkMode)
                }
                Label {
                    anchors.horizontalCenter: parent.horizontalCenter
                    y: readerStripIcon.y + readerStripIcon.height + 12 + (width - height) / 2
                    rotation: 90
                    text: qsTrId("listener.readers.panel.show")
                    font.pixelSize: Constants.bodyFontSize
                    color: Constants.secondaryTextColor(rootWindow.isDarkMode)
                }
            }
        }
    }

    FileDialog {
        id: exportReplayDialog
        fileMode: FileDialog.SaveFile
        defaultSuffix: "json"
        nameFilters: ["JSON (*.json)"]
        title: qsTrId("listener.replay.export")
        onAccepted: receiverModel.exportReplay(qmlUtils.toLocalFile(selectedFile))
    }

    FileDialog {
        id: importListenerPresetDialog
        currentFolder: StandardPaths.standardLocations(StandardPaths.HomeLocation)[0]
        fileMode: FileDialog.OpenFiles
        title: qsTrId("listener.presets.import")
        nameFilters: ["JSON files (*.json)"]
        onAccepted: {
            for (var i = 0; i < selectedFiles.length; i++) {
                var selectedFile = selectedFiles[i];
                console.debug("Selected file: " + selectedFile);
                var localPath = qmlUtils.toLocalFile(selectedFile);
                datamodelRepoModel.setQosSelectionFromFile(localPath, 3);
            }
        }
    }

    FileDialog {
        id: exportListenerPresetDialog
        currentFolder: StandardPaths.standardLocations(StandardPaths.HomeLocation)[0]
        fileMode: FileDialog.SaveFile
        defaultSuffix: "json"
        title: qsTrId("listener.preset.export")
        nameFilters: ["JSON files (*.json)"]
        selectedFile: StandardPaths.standardLocations(StandardPaths.HomeLocation)[0] + "/listener.json"
        property bool exportAll: false
        onAccepted: {
            qmlUtils.createFileFromQUrl(selectedFile);
            var localPath = qmlUtils.toLocalFile(selectedFile);
            datamodelRepoModel.exportListenerPresets(localPath);
        }
    }

    FileDialog {
        id: exportSampleLogFileDialog
        currentFolder: StandardPaths.standardLocations(StandardPaths.HomeLocation)[0] + "/samples.log"
        fileMode: FileDialog.SaveFile
        defaultSuffix: "log"
        title: qsTrId("listener.sample.export")
        onAccepted: {
            qmlUtils.createFileFromQUrl(selectedFile);
            var localPath = qmlUtils.toLocalFile(selectedFile);
            receiverModel.exportToFile(localPath);
        }
    }
}
