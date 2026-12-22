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
import "qrc:/src/views/icons"
import "qrc:/src/views/selection_details"
import "qrc:/src/views/elements"


Rectangle {
    id: listenerTabId
    anchors.fill: parent
    color: Constants.mainContentColor(rootWindow.isDarkMode)
    property var component
    property var dataTreeModel: null
    property var sequenceModel: null
    property bool isSequenceEditorVisible: false
    property bool isDescriptionExpanded: false
    property bool isPresetNameEditorVisible: false
    property int currentDataIndex: 0
    property int testerRev: 0
    property int presetMappingRev: 0
    readonly property var playback: testerModel.sequencePlayback
    readonly property color surfaceColor: Constants.cardBackgroundColor(rootWindow.isDarkMode)
    readonly property color borderColor: Constants.designBorderColor(rootWindow.isDarkMode)
    readonly property color secondaryTextColor: Constants.secondaryTextColor(rootWindow.isDarkMode)

    function selectPreset(index) {
        const visibleIndex = testerModel.visiblePresets.visibleRow(index)
        librariesCombobox.currentIndex = visibleIndex >= 0 ? visibleIndex
                : (librariesCombobox.count > 0 ? 0 : -1)
        isSequenceEditorVisible = false
        refreshCurrentModels()
    }

    function refreshCurrentModels() {
        if (!testerModel || librariesCombobox.currentSourceIndex < 0) {
            dataTreeModel = null
            sequenceModel = null
            currentDataIndex = 0
            return
        }

        const dataItemCount = testerModel.getDataItemCount(librariesCombobox.currentSourceIndex)
        currentDataIndex = dataItemCount > 0
                ? Math.min(currentDataIndex, dataItemCount - 1)
                : 0
        // Empty QVariant returns become undefined in QML; keep model state nullable.
        dataTreeModel = testerModel.getTreeModel(librariesCombobox.currentSourceIndex, currentDataIndex) || null
        sequenceModel = testerModel.getSequenceModel(librariesCombobox.currentSourceIndex) || null
    }

    Connections {
        target: testerModel
        function onSelectionRequested(index) { selectPreset(index) }
        function onDataChanged() { testerRev++ }
        function onModelReset()  { testerRev++ }
        function onRowsInserted(){ testerRev++ }
        function onRowsRemoved() { testerRev++ }
        function onCountChanged() {
            testerRev++
            refreshCurrentModels()
        }
    }

    Connections {
        target: testerModel.visiblePresets
        function onRowsInserted() { presetMappingRev++ }
        function onRowsRemoved() { presetMappingRev++ }
        function onModelReset() { presetMappingRev++ }
        function onShowHiddenChanged() { presetMappingRev++ }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Constants.pageMargin
        spacing: 10

        Rectangle {
            Layout.fillWidth: true
            implicitHeight: presetConfigLayout.implicitHeight + 20
            enabled: !testerModel.playbackBusy
            radius: Constants.cardRadius
            color: listenerTabId.surfaceColor
            border.width: 1
            border.color: listenerTabId.borderColor

            ColumnLayout {
                id: presetConfigLayout
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.margins: 10
                spacing: 8

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8

                    Label {
                        text: qsTrId("tester.preset")
                        font.bold: true
                        color: listenerTabId.secondaryTextColor
                    }

                    ComboBox {
                        id: librariesCombobox
                        readonly property bool isMac: Qt.platform.os === "osx"
                        readonly property int popupOverlap: isMac ? 8 : 0
                        readonly property int popupInset: isMac ? 8 : 0
                        model: testerModel.visiblePresets
                        readonly property int currentSourceIndex: (presetMappingRev, testerModel.visiblePresets.sourceRow(currentIndex))
                        Layout.fillWidth: true
                        textRole: "name"
                        enabled: librariesCombobox.count > 0 && !testerModel.playbackBusy

                        popup: Popup {
                            y: librariesCombobox.height  - librariesCombobox.popupOverlap
                            x: librariesCombobox.popupInset
                            width: librariesCombobox.width - (2 * librariesCombobox.popupInset)
                            height: listenerTabId.height * 0.6
                            padding: 4
                            clip: true

                            // The search has its own model, so it never changes the selected preset.
                            function selectRow(row) {
                                if (row < 0)
                                    return
                                librariesCombobox.currentIndex = testerModel.presetSearch.sourceRow(row)
                                close()
                            }

                            contentItem: ColumnLayout {
                                SidebarSearchField {
                                    id: searchField
                                    objectName: "testerPresetSearch"
                                    Layout.fillWidth: true
                                    showToolTips: false
                                    placeholderText: qsTrId("tester.preset.search")

                                    onTextChanged: {
                                        testerModel.presetSearch.searchText = text
                                        presetList.showRow(text.trim().length > 0 ? 0 : presetList.selectedRow())
                                    }
                                    onAccepted: librariesCombobox.popup.selectRow(presetList.currentIndex)
                                    Keys.onUpPressed: presetList.decrementCurrentIndex()
                                    Keys.onDownPressed: presetList.incrementCurrentIndex()
                                    Keys.onEscapePressed: librariesCombobox.popup.close()
                                }
                                ListView {
                                    id: presetList
                                    objectName: "testerPresetList"
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true
                                    clip: true
                                    boundsBehavior: Flickable.StopAtBounds
                                    highlightMoveDuration: 0
                                    model: testerModel.presetSearch
                                    ScrollBar.vertical: ScrollBar {
                                        policy: ScrollBar.AsNeeded
                                    }

                                    function selectedRow() {
                                        return testerModel.presetSearch.visibleRow(librariesCombobox.currentIndex)
                                    }

                                    function showRow(row) {
                                        currentIndex = row < count ? row : -1
                                        if (currentIndex >= 0)
                                            positionViewAtIndex(currentIndex, ListView.Contain)
                                    }

                                    delegate: ItemDelegate {
                                        required property int index
                                        required property string name
                                        required property bool hidden

                                        width: ListView.view.width
                                        text: name
                                        font.italic: hidden
                                        highlighted: ListView.isCurrentItem
                                        background: Rectangle {
                                            radius: Constants.controlRadius
                                            color: highlighted ? Constants.accentTintColor
                                                 : hovered ? Constants.controlHoverColor : "transparent"
                                        }
                                        onClicked: librariesCombobox.popup.selectRow(index)
                                    }

                                    Label {
                                        anchors.centerIn: parent
                                        visible: presetList.count === 0
                                        text: qsTrId("tester.preset.search.empty")
                                        color: listenerTabId.secondaryTextColor
                                    }
                                }
                            }

                            onOpened: {
                                presetList.showRow(presetList.selectedRow())
                                searchField.forceActiveFocus()
                            }

                            onClosed: searchField.clear()
                        }

                        onCurrentSourceIndexChanged: {
                            currentDataIndex = 0
                            refreshCurrentModels()
                            if (testerModel && currentSourceIndex >= 0) {
                                descriptionField.text = testerModel.getDescription(currentSourceIndex)
                            } else {
                                descriptionField.text = ""
                            }
                        }

                        onCountChanged: {
                            if (count > 0 && currentIndex === -1)
                                currentIndex = 0
                        }
                    }

                    IconActionButton {
                        icon: "edit"
                        tooltipText: listenerTabId.isPresetNameEditorVisible
                                     ? qsTrId("tester.preset.editor.hide")
                                     : qsTrId("tester.preset.rename")
                        enabled: librariesCombobox.count > 0 && !testerModel.playbackBusy
                        opacity: enabled ? 1 : 0.5
                        onClicked: {
                            listenerTabId.isPresetNameEditorVisible =
                                !listenerTabId.isPresetNameEditorVisible
                            if (listenerTabId.isPresetNameEditorVisible) {
                                Qt.callLater(function() {
                                    presetNameField.forceActiveFocus()
                                    presetNameField.selectAll()
                                })
                            }
                        }
                    }

                    SidebarIconButton {
                        id: presetActionsButton
                        objectName: "testerPresetActions"
                        symbol: "more"
                        showToolTip: false
                        toolTipText: qsTrId("tester.preset.actions")
                        highlighted: presetActionsMenu.visible
                        onClicked: presetActionsMenu.open()

                        Menu {
                            id: presetActionsMenu
                            x: presetActionsButton.width - width
                            y: presetActionsButton.height + 4

                            MenuItem {
                                text: qsTrId("general.import")
                                onTriggered: importPresetDialog.open()
                            }

                            MenuSeparator {}

                            MenuItem {
                                text: qsTrId("tester.duplicate")
                                enabled: librariesCombobox.count > 0 && !testerModel.playbackBusy
                                onClicked: {
                                    testerModel.duplicatePreset(librariesCombobox.currentSourceIndex)
                                    selectPreset(testerModel.count - 1)
                                }
                            }

                            MenuItem {
                                text: qsTrId("tester.create-sequence")
                                onClicked: {
                                    testerModel.addSequence()
                                    selectPreset(testerModel.count - 1)
                                }
                            }

                            MenuSeparator {}

                            MenuItem {
                                text: (testerRev, testerModel.isPresetHidden(librariesCombobox.currentSourceIndex))
                                      ? qsTrId("tester.preset.unhide") : qsTrId("tester.preset.hide")
                                enabled: librariesCombobox.currentSourceIndex >= 0 && !testerModel.playbackBusy
                                onClicked: {
                                    const row = librariesCombobox.currentSourceIndex
                                    testerModel.setPresetHidden(row, !testerModel.isPresetHidden(row))
                                    if (librariesCombobox.currentIndex < 0 && librariesCombobox.count > 0)
                                        librariesCombobox.currentIndex = 0
                                    refreshCurrentModels()
                                }
                            }

                            MenuItem {
                                text: qsTrId("tester.presets.show-hidden")
                                checkable: true
                                checked: testerModel.visiblePresets.showHidden
                                onTriggered: {
                                    const row = librariesCombobox.currentSourceIndex
                                    testerModel.visiblePresets.showHidden = !testerModel.visiblePresets.showHidden
                                    selectPreset(row)
                                }
                            }

                            MenuSeparator {}

                            MenuItem {
                                text: qsTrId("tester.export.current")
                                enabled: librariesCombobox.count > 0 && !testerModel.playbackBusy
                                onClicked: {
                                    exportPresetDialog.exportAll = false
                                    exportOptionsDialog.open()
                                }
                            }

                            MenuItem {
                                text: qsTrId("tester.export.all")
                                enabled: testerModel.count > 0 && !testerModel.playbackBusy
                                onClicked: {
                                    exportPresetDialog.exportAll = true
                                    exportOptionsDialog.open()
                                }
                            }

                            MenuSeparator {}

                            MenuItem {
                                text: qsTrId("tester.delete.current")
                                enabled: librariesCombobox.count > 0 && !testerModel.playbackBusy
                                onClicked: {
                                    const idx = librariesCombobox.currentIndex
                                    testerModel.deleteWriter(librariesCombobox.currentSourceIndex)
                                    if (librariesCombobox.count > 0)
                                        librariesCombobox.currentIndex = Math.min(librariesCombobox.count - 1, Math.max(0, idx - 1))
                                    else
                                        librariesCombobox.currentIndex = -1
                                }
                            }

                            MenuItem {
                                text: qsTrId("tester.delete.all")
                                enabled: testerModel.count > 0 && !testerModel.playbackBusy
                                onClicked: testerModel.deleteAllWriters()
                            }
                        }
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    visible: librariesCombobox.currentSourceIndex >= 0
                             && listenerTabId.isPresetNameEditorVisible

                    Label {
                        text: qsTrId("general.name")
                        color: listenerTabId.secondaryTextColor
                    }

                    TextField {
                        id: presetNameField
                        text: librariesCombobox.currentSourceIndex >= 0 ? testerModel.getPresetName(librariesCombobox.currentSourceIndex) : ""
                        placeholderText: qsTrId("tester.preset.name.placeholder")
                        Layout.fillWidth: true
                        onTextChanged: {
                            if (testerModel) {
                                testerModel.setPresetName(librariesCombobox.currentSourceIndex, presetNameField.text)
                            }
                        }
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    visible: librariesCombobox.currentSourceIndex >= 0
                    spacing: 4

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8

                        Rectangle {
                            Layout.preferredWidth: 8
                            Layout.preferredHeight: 8
                            radius: 4
                            color: (testerRev, testerModel.getIsStarted(
                                        librariesCombobox.currentSourceIndex))
                                   ? Constants.successColor
                                   : Constants.errorColor
                        }

                        Label {
                            Layout.fillWidth: true
                            text: testerModel.getDescriptionName(librariesCombobox.currentSourceIndex)
                            wrapMode: Text.Wrap
                            font.bold: true
                        }

                        Button {
                            text: (testerRev, testerModel.getIsStarted(
                                       librariesCombobox.currentSourceIndex))
                                  ? qsTrId("general.stop")
                                  : qsTrId("general.start")
                            highlighted: !(testerRev, testerModel.getIsStarted(
                                               librariesCombobox.currentSourceIndex))
                            enabled: !testerModel.playbackBusy
                            onClicked: {
                                if (testerModel.getIsStarted(librariesCombobox.currentSourceIndex)) {
                                    testerModel.stopItem(librariesCombobox.currentSourceIndex)
                                } else {
                                    testerModel.startItem(librariesCombobox.currentSourceIndex)
                                }
                            }
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8

                        Label {
                            text: qsTrId("tester.description")
                            color: listenerTabId.secondaryTextColor
                        }

                        Item {
                            Layout.fillWidth: true
                            implicitHeight: 26

                            Label {
                                id: descriptionPreview
                                anchors.left: parent.left
                                anchors.right: descriptionExpandIndicator.left
                                anchors.rightMargin: 8
                                anchors.verticalCenter: parent.verticalCenter
                                text: {
                                    const description = (testerRev, testerModel.getDescription(librariesCombobox.currentSourceIndex))
                                    return description.length > 0 ? description : qsTrId("tester.description.placeholder")
                                }
                                opacity: (testerRev, testerModel.getDescription(librariesCombobox.currentSourceIndex).length > 0) ? 1 : 0.55
                                font.italic: (testerRev, testerModel.getDescription(librariesCombobox.currentSourceIndex).length === 0)
                                elide: Text.ElideRight
                                maximumLineCount: 1
                            }

                            ChevronIcon {
                                id: descriptionExpandIndicator
                                width: 16
                                height: 16
                                anchors.right: parent.right
                                anchors.verticalCenter: parent.verticalCenter
                                iconColor: Constants.expandIconColor
                                rotation: isDescriptionExpanded ? 180 : 0
                                opacity: 0.7

                                Behavior on rotation {
                                    NumberAnimation {
                                        duration: 120
                                        easing.type: Easing.OutCubic
                                    }
                                }
                            }

                            Rectangle {
                                anchors.left: parent.left
                                anchors.right: parent.right
                                anchors.bottom: parent.bottom
                                height: 1
                                color: Constants.separatorColor(rootWindow.isDarkMode)
                                opacity: descriptionMouseArea.containsMouse ? 1 : 0.6
                            }

                            MouseArea {
                                id: descriptionMouseArea
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: {
                                    isDescriptionExpanded = !isDescriptionExpanded
                                    if (isDescriptionExpanded) {
                                        descriptionField.forceActiveFocus()
                                    }
                                }
                            }
                        }
                    }

                    ScrollView {
                        id: descriptionScrollView
                        visible: isDescriptionExpanded
                        Layout.fillWidth: true
                        Layout.preferredHeight: 80
                        Layout.minimumHeight: 80
                        Layout.maximumHeight: 120
                        clip: true

                        ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                        ScrollBar.vertical.policy: ScrollBar.AsNeeded

                        TextArea {
                            id: descriptionField
                            placeholderText: qsTrId("tester.description.placeholder")
                            wrapMode: TextEdit.Wrap
                            selectByMouse: true
                            persistentSelection: true

                            onTextChanged: {
                                if (visible && testerModel && librariesCombobox.currentSourceIndex >= 0) {
                                    testerModel.setDescription(librariesCombobox.currentSourceIndex, text)
                                }
                            }
                        }
                    }
                }
            }
        }

        Item {
            visible: librariesCombobox.currentSourceIndex >= 0
            implicitHeight: 2
            implicitWidth: 1
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.leftMargin: 3
            Layout.rightMargin: 3
            Layout.bottomMargin: -11
            visible: dataTreeModel !== null && sequenceModel === null
            enabled: !testerModel.playbackBusy
            spacing: 3
            z: 2

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 29
                color: "transparent"

                Rectangle {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.bottom: parent.bottom
                    height: 1
                    color: Constants.separatorColor(rootWindow.isDarkMode)
                }

                ListView {
                    id: dataItemTabList
                    anchors.fill: parent
                    orientation: ListView.Horizontal
                    spacing: 2
                    clip: true
                    model: (testerRev, testerModel.getDataItemCount(librariesCombobox.currentSourceIndex))
                    currentIndex: currentDataIndex

                    delegate: Rectangle {
                        id: dataItemTab
                        required property int index
                        property bool selected: index === currentDataIndex
                        width: Math.max(76, tabNameLabel.implicitWidth + 24)
                        height: selected ? 29 : 26
                        y: selected ? 0 : 3
                        radius: 5
                        color: selected
                               ? listenerTabId.surfaceColor
                               : (Constants.cardBackgroundColor(rootWindow.isDarkMode))
                        border.width: 1
                        border.color: selected
                                      ? listenerTabId.borderColor
                                      : (Constants.separatorColor(rootWindow.isDarkMode))
                        opacity: selected || dataItemTabMouseArea.containsMouse ? 1 : 0.75

                        Rectangle {
                            visible: selected
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.bottom: parent.bottom
                            anchors.leftMargin: 1
                            anchors.rightMargin: 1
                            height: 2
                            color: parent.color
                        }

                        Label {
                            id: tabNameLabel
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.leftMargin: 12
                            anchors.rightMargin: 12
                            anchors.verticalCenter: parent.verticalCenter
                            visible: !tabNameEditor.visible
                            text: (testerRev, testerModel.getDataItemName(librariesCombobox.currentSourceIndex, index))
                            font.bold: selected
                        }

                        TextField {
                            id: tabNameEditor
                            anchors.fill: parent
                            visible: false
                            text: tabNameLabel.text
                            selectByMouse: true
                            leftPadding: 6
                            rightPadding: 6

                            function finishEditing() {
                                testerModel.setDataItemName(librariesCombobox.currentSourceIndex, index, text)
                                visible = false
                                testerRev++
                            }

                            onAccepted: finishEditing()
                            onActiveFocusChanged: {
                                if (!activeFocus && visible) {
                                    finishEditing()
                                }
                            }
                            Keys.onEscapePressed: {
                                text = tabNameLabel.text
                                visible = false
                            }
                        }

                        MouseArea {
                            id: dataItemTabMouseArea
                            anchors.fill: parent
                            enabled: !tabNameEditor.visible
                            acceptedButtons: Qt.LeftButton
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                currentDataIndex = index
                                refreshCurrentModels()
                            }
                            onDoubleClicked: {
                                currentDataIndex = index
                                tabNameEditor.text = tabNameLabel.text
                                tabNameEditor.visible = true
                                tabNameEditor.forceActiveFocus()
                                tabNameEditor.selectAll()
                            }
                        }

                        ToolTip {
                            id: dataItemTabTooltip
                            parent: dataItemTab
                            visible: dataItemTabMouseArea.containsMouse && !tabNameEditor.visible
                            delay: 500
                            text: qsTrId("tester.rename.hint")
                            contentItem: Label {
                                text: dataItemTabTooltip.text
                            }
                            background: Rectangle {
                                border.color: Constants.borderColor(rootWindow.isDarkMode)
                                border.width: 1
                                color: Constants.cardBackgroundColor(rootWindow.isDarkMode)
                            }
                        }
                    }
                }
            }

            ToolButton {
                id: addDataItemButton
                implicitWidth: 26
                implicitHeight: 26
                onClicked: {
                    const newIndex = testerModel.addDataItem(librariesCombobox.currentSourceIndex)
                    if (newIndex >= 0) {
                        currentDataIndex = newIndex
                        testerRev++
                        refreshCurrentModels()
                    }
                }

                Item {
                    anchors.centerIn: parent
                    width: 14
                    height: 14
                    z: 1

                    Rectangle {
                        anchors.centerIn: parent
                        width: parent.width
                        height: 2
                        radius: 1
                        color: Constants.mutedForegroundColor(rootWindow.isDarkMode)
                    }

                    Rectangle {
                        anchors.centerIn: parent
                        width: 2
                        height: parent.height
                        radius: 1
                        color: Constants.mutedForegroundColor(rootWindow.isDarkMode)
                    }
                }
            }

            ToolButton {
                id: duplicateDataItemButton
                implicitWidth: 26
                implicitHeight: 26
                hoverEnabled: true
                onClicked: {
                    const duplicateIndex = testerModel.duplicateDataItem(
                                librariesCombobox.currentSourceIndex, currentDataIndex)
                    if (duplicateIndex >= 0) {
                        currentDataIndex = duplicateIndex
                        testerRev++
                        refreshCurrentModels()
                    }
                }

                Item {
                    anchors.centerIn: parent
                    width: 15
                    height: 15
                    z: 1

                    Rectangle {
                        x: 1
                        y: 1
                        width: 10
                        height: 10
                        radius: 1
                        color: "transparent"
                        border.width: 1.5
                        border.color: Constants.duplicateIconColor
                    }

                    Rectangle {
                        x: 4
                        y: 4
                        width: 10
                        height: 10
                        radius: 1
                        color: duplicateDataItemButton.palette.button
                        border.width: 1.5
                        border.color: Constants.mutedForegroundColor(rootWindow.isDarkMode)
                    }
                }

                ToolTip {
                    id: duplicateDataItemTooltip
                    parent: duplicateDataItemButton
                    visible: duplicateDataItemButton.hovered
                    delay: 300
                    text: qsTrId("tester.duplicate.item")
                    contentItem: Label {
                        text: duplicateDataItemTooltip.text
                    }
                    background: Rectangle {
                        border.color: Constants.borderColor(rootWindow.isDarkMode)
                        border.width: 1
                        color: Constants.cardBackgroundColor(rootWindow.isDarkMode)
                    }
                }
            }

            ToolButton {
                implicitWidth: 26
                implicitHeight: 26
                enabled: (testerRev, testerModel.getDataItemCount(librariesCombobox.currentSourceIndex) > 1)
                onClicked: {
                    currentDataIndex = testerModel.removeDataItem(
                                librariesCombobox.currentSourceIndex, currentDataIndex)
                    testerRev++
                    refreshCurrentModels()
                }

                Rectangle {
                    anchors.centerIn: parent
                    width: 14
                    height: 2
                    radius: 1
                    z: 1
                    color: parent.enabled
                           ? (Constants.mutedForegroundColor(rootWindow.isDarkMode))
                           : Constants.disabledIconColor
                }
            }
        }

       Rectangle {
            id: contentRec
            color: listenerTabId.surfaceColor
            Layout.fillWidth: true
            Layout.fillHeight: true
            radius: Constants.cardRadius
            border.width: 1
            border.color: listenerTabId.borderColor
            clip: true
            z: 1

            Rectangle {
                anchors.fill: parent
                color: "transparent"
                visible: dataTreeModel === null && sequenceModel !== null

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 8
                    spacing: 8

                    RowLayout {
                        Layout.fillWidth: true

                        Label {
                            text: qsTrId("tester.sequence")
                            font.bold: true
                        }

                        Item {
                            Layout.fillWidth: true
                        }

                        Button {
                            text: isSequenceEditorVisible
                                  ? qsTrId("general.done")
                                  : qsTrId("tester.sequence.edit")
                            flat: true
                            enabled: !testerModel.playbackBusy
                            onClicked: {
                                isSequenceEditorVisible = !isSequenceEditorVisible
                            }
                        }
                    }

                    Flow {
                        Layout.fillWidth: true
                        Layout.preferredHeight: implicitHeight
                        spacing: 8
                        Button {
                            text: qsTrId("tester.sequence.select.all")
                            enabled: !testerModel.playbackBusy
                            onClicked: sequenceModel.selectAll(true)
                        }
                        Button {
                            text: qsTrId("tester.sequence.deselect.all")
                            enabled: !testerModel.playbackBusy
                            onClicked: sequenceModel.selectAll(false)
                        }
                        Label {
                            text: sequenceModel ? qsTrId("tester.sequence.selected.count")
                                  .arg(sequenceModel.selectedCount).arg(sequenceModel.count) : ""
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        id: sequenceEditor
                        property int availableIndex: -1
                        property int sequenceIndex: -1

                        GroupBox {
                            title: qsTrId("general.available")
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            visible: isSequenceEditorVisible
                            enabled: !testerModel.playbackBusy

                            ListView {
                                id: availableList
                                anchors.fill: parent
                                clip: true
                                model: (testerRev, testerModel.getAvailableDataItemCount())
                                currentIndex: sequenceEditor.availableIndex
                                onCurrentIndexChanged: sequenceEditor.availableIndex = currentIndex

                                delegate: ItemDelegate {
                                    required property int index
                                    width: ListView.view.width
                                    text: (testerRev, testerModel.getAvailableDataItemName(index))
                                    highlighted: index === availableList.currentIndex
                                    onClicked: availableList.currentIndex = index
                                }

                                ScrollBar.vertical: ScrollBar { }
                            }
                        }

                        ColumnLayout {
                            visible: isSequenceEditorVisible
                            enabled: !testerModel.playbackBusy
                            Layout.alignment: Qt.AlignVCenter
                            spacing: 8

                            Button {
                                id: addSequenceItemButton
                                enabled: availableList.currentIndex >= 0
                                implicitWidth: addSequenceItemContent.implicitWidth + leftPadding + rightPadding

                                Row {
                                    id: addSequenceItemContent
                                    anchors.centerIn: parent
                                    z: 1
                                    spacing: 5

                                    Label {
                                        text: qsTrId("general.add")
                                        color: addSequenceItemButton.enabled ? addSequenceItemButton.palette.buttonText : addSequenceItemButton.palette.mid
                                    }

                                    ArrowIcon {
                                        width: 18
                                        height: 18
                                        y: (parent.height - height) / 2
                                        iconColor: addSequenceItemButton.enabled ? addSequenceItemButton.palette.buttonText : addSequenceItemButton.palette.mid
                                    }
                                }
                                onClicked: {
                                    if (testerModel && sequenceModel) {
                                        sequenceModel.addSequenceItem(
                                                    testerModel.getAvailableDataItemId(availableList.currentIndex))
                                        testerRev++
                                    }
                                }
                            }

                            Button {
                                id: removeSequenceItemButton
                                enabled: sequenceList.currentIndex >= 0
                                implicitWidth: removeSequenceItemContent.implicitWidth + leftPadding + rightPadding

                                Row {
                                    id: removeSequenceItemContent
                                    anchors.centerIn: parent
                                    z: 1
                                    spacing: 5

                                    ArrowIcon {
                                        width: 18
                                        height: 18
                                        y: (parent.height - height) / 2
                                        direction: "left"
                                        iconColor: removeSequenceItemButton.enabled ? removeSequenceItemButton.palette.buttonText : removeSequenceItemButton.palette.mid
                                    }

                                    Label {
                                        text: qsTrId("general.remove")
                                        color: removeSequenceItemButton.enabled ? removeSequenceItemButton.palette.buttonText : removeSequenceItemButton.palette.mid
                                    }
                                }
                                onClicked: {
                                    if (sequenceModel) {
                                        sequenceModel.removeSequenceItem(sequenceList.currentIndex)
                                        testerRev++
                                    }
                                }
                            }
                        }

                        GroupBox {
                            title: isSequenceEditorVisible
                                   ? qsTrId("tester.sequence")
                                   : ""
                            Layout.fillWidth: true
                            Layout.fillHeight: true

                            ListView {
                                id: sequenceList
                                anchors.fill: parent
                                clip: true
                                model: sequenceModel
                                currentIndex: sequenceEditor.sequenceIndex

                                delegate: ItemDelegate {
                                    id: sequenceStepDelegate
                                    objectName: "sequenceStep-" + index
                                    required property int index
                                    required property string dataItemId
                                    required property string operation
                                    required property real delayMs
                                    required property bool stepSelected
                                    readonly property bool currentStep: listenerTabId.playback.busy
                                                && listenerTabId.playback.sequence === sequenceModel
                                                && listenerTabId.playback.position === index
                                    width: ListView.view.width
                                    highlighted: currentStep || index === sequenceList.currentIndex
                                    onClicked: sequenceList.currentIndex = index

                                    contentItem: ColumnLayout {
                                        spacing: 4
                                        RowLayout {
                                            Layout.fillWidth: true
                                            CheckBox {
                                                objectName: "sequenceStepSelected-" + sequenceStepDelegate.index
                                                text: String(sequenceStepDelegate.index + 1)
                                                checked: sequenceStepDelegate.stepSelected
                                                enabled: !testerModel.playbackBusy
                                                onClicked: sequenceModel.setSelected(sequenceStepDelegate.index, checked)
                                            }
                                            Label {
                                                Layout.fillWidth: true
                                                text: (testerRev, testerModel.getDataItemDisplayName(sequenceStepDelegate.dataItemId))
                                                elide: Text.ElideRight
                                                color: sequenceStepDelegate.highlighted
                                                       ? sequenceStepDelegate.palette.highlightedText
                                                       : sequenceStepDelegate.palette.text
                                            }
                                            ToolButton {
                                                objectName: "sequenceStepSend-" + sequenceStepDelegate.index
                                                text: "▶"
                                                Accessible.name: qsTrId("tester.sequence.send.single")
                                                enabled: !testerModel.playbackBusy
                                                onClicked: testerModel.sendSequenceStep(librariesCombobox.currentSourceIndex,
                                                                                       sequenceStepDelegate.index)
                                            }
                                        }
                                        Flow {
                                            Layout.fillWidth: true
                                            Layout.preferredHeight: implicitHeight
                                            spacing: 6
                                            ComboBox {
                                                objectName: "sequenceStepOperation-" + sequenceStepDelegate.index
                                                model: [qsTrId("general.write"), qsTrId("general.dispose")]
                                                currentIndex: sequenceStepDelegate.operation === "dispose" ? 1 : 0
                                                enabled: isSequenceEditorVisible && !testerModel.playbackBusy
                                                implicitContentWidthPolicy: ComboBox.WidestText
                                                onActivated: function(index) {
                                                    sequenceModel.setOperation(sequenceStepDelegate.index,
                                                                               index === 1 ? "dispose" : "write")
                                                }
                                            }
                                            Label {
                                                text: qsTrId("tester.sequence.delay")
                                                height: delayInput.height
                                                verticalAlignment: Text.AlignVCenter
                                            }
                                            TextField {
                                                id: delayInput
                                                objectName: "sequenceStepDelay-" + sequenceStepDelegate.index
                                                width: 120
                                                text: Number(sequenceStepDelegate.delayMs).toLocaleString(Qt.locale(), "f", 6)
                                                      .replace(/0+$/, "").replace(/[.,]$/, "")
                                                Accessible.name: qsTrId("tester.sequence.delay")
                                                validator: DoubleValidator {
                                                    locale: Qt.locale().name
                                                    bottom: 0
                                                    top: 2147483647
                                                    decimals: 6
                                                    notation: DoubleValidator.StandardNotation
                                                }
                                                enabled: isSequenceEditorVisible && !testerModel.playbackBusy
                                                onEditingFinished: {
                                                    if (acceptableInput)
                                                        sequenceModel.setDelay(sequenceStepDelegate.index,
                                                                               Number.fromLocaleString(Qt.locale(), text))
                                                    text = Qt.binding(function() {
                                                        return Number(sequenceStepDelegate.delayMs).toLocaleString(Qt.locale(), "f", 6)
                                                               .replace(/0+$/, "").replace(/[.,]$/, "")
                                                    })
                                                }
                                            }
                                            ToolButton {
                                                text: "↑"
                                                Accessible.name: qsTrId("tester.sequence.move.up")
                                                visible: isSequenceEditorVisible
                                                enabled: !testerModel.playbackBusy && sequenceStepDelegate.index > 0
                                                onClicked: sequenceList.currentIndex = sequenceModel.moveStep(sequenceStepDelegate.index, -1)
                                            }
                                            ToolButton {
                                                text: "↓"
                                                Accessible.name: qsTrId("tester.sequence.move.down")
                                                visible: isSequenceEditorVisible
                                                enabled: !testerModel.playbackBusy && sequenceStepDelegate.index < sequenceModel.count - 1
                                                onClicked: sequenceList.currentIndex = sequenceModel.moveStep(sequenceStepDelegate.index, 1)
                                            }
                                        }
                                    }
                                }

                                ScrollBar.vertical: ScrollBar { }
                            }
                        }
                    }
                }
            }

            TreeView {
                id: treeView
                enabled: !testerModel.playbackBusy
                model: dataTreeModel
                anchors.fill: parent
                anchors.margins: 8
                visible: dataTreeModel !== null && sequenceModel === null && librariesCombobox.count > 0
                clip: true
                flickableDirection: Flickable.VerticalFlick
                ScrollBar.horizontal: ScrollBar {
                    policy: ScrollBar.AlwaysOff
                }
                ScrollBar.vertical: ScrollBar {}
                selectionModel: ItemSelectionModel {
                    id: treeSelectionParticipant
                    onCurrentIndexChanged: {
                        // console.log("Selection changed to:", currentIndex)
                    }
                }
                delegate: Item {
                    implicitWidth: contentRec.width
                    implicitHeight: label.implicitHeight * 1.5

                    readonly property real indentation: 20
                    readonly property real padding: 5

                    // Assigned to by TreeView:
                    required property TreeView treeView
                    required property bool isTreeNode
                    required property bool expanded
                    required property int hasChildren
                    required property int depth
                    required property int row
                    required property int column
                    required property bool current

                    Rectangle {
                        id: background
                        anchors.fill: parent
                        visible: row === treeView.currentRow
                        color: Constants.selectionBackgroundColor(rootWindow.isDarkMode)
                        opacity: 0.3
                        radius: 5
                    }

                    ChevronIcon {
                        id: indicator
                        width: 14
                        height: 14
                        x: padding + (depth * indentation)
                        anchors.verticalCenter: parent.verticalCenter
                        visible: isTreeNode && hasChildren
                        iconColor: Constants.mutedForegroundColor(rootWindow.isDarkMode)
                        direction: expanded ? "down" : "right"

                        TapHandler {
                            function selectCurrentRow() {
                                let index = treeView.index(row, column)
                                treeView.selectionModel.setCurrentIndex(index, ItemSelectionModel.NoUpdate)
                            }

                            onSingleTapped: {
                                selectCurrentRow()
                                treeView.toggleExpanded(row)
                            }

                            onLongPressed: {
                                selectCurrentRow()
                                if (typeof treeView.expandRecursively === "function") {
                                    treeView.expandRecursively(row, -1)
                                } else {
                                    treeView.expand(row)
                                }
                            }
                        }
                    }
                    Label {
                        id: label
                        x: padding + (isTreeNode ? (depth + 1) * indentation : 0)
                        anchors.verticalCenter: parent.verticalCenter
                        width: implicitWidth
                        clip: true
                        text: model.display + display_hint
                    }
                    TextField {
                        id: inputFieldStr
                        visible: model.is_str
                        enabled: model.is_str
                        maximumLength: dataTreeModel !== null && dataTreeModel.getIsChar(treeView.index(row, column)) ? 1 : 32767
                        text: dataTreeModel !== null ? dataTreeModel.getStrValue(treeView.index(row, column)) : ""
                        placeholderText: qsTrId("tester.text.placeholder")
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.left: label.right
                        anchors.leftMargin: 5
                        readOnly: false
                        onTextChanged: {
                            if (dataTreeModel) {
                                if (model.is_str) {
                                    dataTreeModel.setData(treeView.index(row, column), inputFieldStr.text)
                                }
                            }
                        }
                    }
                    TextField {
                        id: inputFieldInt
                        visible: model.is_int
                        enabled: model.is_int
                        text: model.value !== undefined ? model.value : "0"
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.left: label.right
                        anchors.leftMargin: 5
                        readOnly: false
                        validator: RegularExpressionValidator {
                            regularExpression: /^[+-]?\d+$/
                        }
                        onTextChanged: {

                            if (dataTreeModel) {
                                if (model.is_int) {
                                    dataTreeModel.setData(treeView.index(row, column), inputFieldInt.text)
                                }
                            }
                        }
                    }
                    TextField {
                        id: inputFieldFloat
                        visible: model.is_float
                        enabled: model.is_float
                        text: model.value !== undefined ? model.value : "0.0"
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.left: label.right
                        anchors.leftMargin: 5
                        readOnly: false
                        validator: RegularExpressionValidator {
                            regularExpression: /^[+-]?(\d+(\.\d*)?|\.\d+)$/
                        }
                        onTextChanged: {
                            if (dataTreeModel) {
                                if (model.is_float) {
                                    dataTreeModel.setData(treeView.index(row, column), parseFloat(inputFieldFloat.text))
                                }
                            }
                        }
                    }
                    Switch {
                        id: toggleSwitch
                        visible: model.is_bool
                        enabled: model.is_bool
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.left: label.right
                        anchors.leftMargin: 5
                        checked: model.value !== undefined ? (model.value === "true" || model.value === "True") : false
                        onCheckedChanged: {
                            if (dataTreeModel) {
                                if (model.is_bool) {
                                    dataTreeModel.setData(treeView.index(row, column), toggleSwitch.checked)
                                }
                            }
                        }
                    }

                    ComboBox {
                        id: enumCombo
                        visible: dataTreeModel !== null ? dataTreeModel.getIsEnum(treeView.index(row, column)) : false
                        enabled: dataTreeModel !== null ? dataTreeModel.getIsEnum(treeView.index(row, column)) : false
                        model: dataTreeModel !== null ? dataTreeModel.getEnumModel(treeView.index(row, column)) : []
                        currentIndex: dataTreeModel !== null ? dataTreeModel.getEnumValue(treeView.index(row, column)) : -1
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.left: label.right
                        anchors.leftMargin: 5
                        implicitContentWidthPolicy: ComboBox.WidestText
                        onActivated: function(index) {
                            var modelIndex = treeView.index(row, column)
                            if (dataTreeModel && dataTreeModel.getIsEnum(modelIndex)) {
                                dataTreeModel.setData(modelIndex, index)
                            }
                        }
                    }

                    ComboBox {
                        id: unionCaseCombo
                        readonly property var caseNames: dataTreeModel !== null ? dataTreeModel.getUnionCaseModel(treeView.index(row, column)) : []
                        visible: caseNames.length > 0
                        enabled: visible
                        model: caseNames
                        currentIndex: dataTreeModel !== null ? dataTreeModel.getUnionCaseIndex(treeView.index(row, column)) : -1
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.left: label.right
                        anchors.leftMargin: 5
                        implicitContentWidthPolicy: ComboBox.WidestText
                        Accessible.name: qsTrId("tester.union.case")
                        ToolTip.visible: hovered
                        ToolTip.text: qsTrId("tester.union.case")
                        onActivated: function(index) {
                            testerModel.setUnionCase(librariesCombobox.currentSourceIndex,
                                                     currentDataIndex,
                                                     treeView.index(row, column),
                                                     index)
                        }
                    }

                    Button {
                        id: plusButtonId
                        visible: model.is_expandable
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.left: label.right
                        anchors.leftMargin: 5
                        text: "+"
                        onClicked: {
                            testerModel.addArrayItem(librariesCombobox.currentSourceIndex,
                                                     currentDataIndex,
                                                     treeView.index(row, column))
                        }
                    }
                    Button {
                        visible: model.is_sequence_element || model.is_optional_element
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.left: model.is_expandable ? plusButtonId.right : label.right
                        anchors.leftMargin: 5
                        text: "-"
                        onClicked: {
                            testerModel.removeArrayItem(librariesCombobox.currentSourceIndex,
                                                        currentDataIndex,
                                                        treeView.index(row, column))
                        }
                    }
                }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: playbackControls.implicitHeight + 16
            visible: sequenceModel !== null
            radius: Constants.cardRadius
            color: listenerTabId.surfaceColor
            border.width: 1
            border.color: listenerTabId.borderColor
            ColumnLayout {
                id: playbackControls
                anchors.fill: parent
                anchors.margins: 8
                Flow {
                    Layout.fillWidth: true
                    Layout.preferredHeight: implicitHeight
                    spacing: 8
                    ComboBox {
                        id: sequenceTiming
                        objectName: "sequenceTiming"
                        model: [qsTrId("tester.sequence.timing"), qsTrId("tester.sequence.fixed.interval")]
                        enabled: !testerModel.playbackBusy
                        implicitContentWidthPolicy: ComboBox.WidestText
                    }
                    SpinBox {
                        id: fixedInterval
                        objectName: "sequenceFixedInterval"
                        from: 1
                        to: 60000
                        value: 100
                        editable: true
                        enabled: sequenceTiming.currentIndex === 1 && !testerModel.playbackBusy
                        Accessible.name: qsTrId("tester.sequence.interval")
                    }
                    Label { text: "ms"; height: fixedInterval.height; verticalAlignment: Text.AlignVCenter }
                    CheckBox {
                        id: repeatSequence
                        objectName: "sequenceRepeat"
                        text: qsTrId("tester.sequence.repeat")
                        checked: false
                        enabled: !testerModel.playbackBusy
                    }
                    Button {
                        objectName: "sequencePlayStop"
                        readonly property bool currentPlayback: listenerTabId.playback.sequence === sequenceModel
                        text: currentPlayback && listenerTabId.playback.playing
                              ? qsTrId("tester.sequence.stop") : qsTrId("tester.sequence.play")
                        highlighted: true
                        enabled: (currentPlayback && listenerTabId.playback.playing)
                                 || (!testerModel.playbackBusy && sequenceModel !== null
                                     && sequenceModel.selectedCount > 0)
                        onClicked: {
                            if (currentPlayback && listenerTabId.playback.playing)
                                listenerTabId.playback.stop()
                            else
                                testerModel.playSequence(librariesCombobox.currentSourceIndex,
                                                         sequenceTiming.currentIndex === 0, fixedInterval.value,
                                                         repeatSequence.checked)
                        }
                    }
                }
                Label {
                    visible: listenerTabId.playback.sequence === sequenceModel
                    text: listenerTabId.playback.preparing ? qsTrId("tester.sequence.preparing")
                          : listenerTabId.playback.busy && !listenerTabId.playback.playing
                            ? qsTrId("tester.sequence.finishing")
                            : qsTrId("tester.sequence.progress").arg(listenerTabId.playback.completed).arg(listenerTabId.playback.total)
                }
                ProgressBar {
                    Layout.fillWidth: true
                    visible: listenerTabId.playback.sequence === sequenceModel
                    from: 0
                    to: Math.max(1, listenerTabId.playback.total)
                    value: listenerTabId.playback.completed
                    indeterminate: listenerTabId.playback.preparing
                }
            }
        }
        Rectangle {
            id: testerWriteActions
            readonly property bool started: (testerRev, testerModel.getIsStarted(librariesCombobox.currentSourceIndex))
            Layout.fillWidth: true
            Layout.preferredHeight: 46
            visible: librariesCombobox.currentSourceIndex >= 0 && sequenceModel === null
            enabled: !testerModel.playbackBusy
            radius: Constants.cardRadius
            color: listenerTabId.surfaceColor
            border.width: 1
            border.color: listenerTabId.borderColor
            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 8
                anchors.rightMargin: 8
                spacing: 8
                Button {
                    text: testerWriteActions.started ? qsTrId("general.write") : qsTrId("general.start")
                    highlighted: !testerWriteActions.started
                    font.bold: true
                    onClicked: {
                        if (testerWriteActions.started)
                            testerModel.writeData(librariesCombobox.currentSourceIndex, currentDataIndex)
                        else
                            testerModel.startItem(librariesCombobox.currentSourceIndex)
                    }
                }
                Item { Layout.fillWidth: true }
                Button {
                    text: qsTrId("general.dispose")
                    enabled: testerWriteActions.started
                    flat: true
                    onClicked: testerModel.disposeData(librariesCombobox.currentSourceIndex, currentDataIndex)
                }
                Button {
                    text: qsTrId("general.unregister")
                    enabled: testerWriteActions.started
                    flat: true
                    onClicked: testerModel.unregisterData(librariesCombobox.currentSourceIndex, currentDataIndex)
                }
            }
        }
    }

    Dialog {
        id: exportOptionsDialog
        anchors.centerIn: parent
        title: qsTrId("tester.preset.export")
        modal: true
        standardButtons: Dialog.Ok | Dialog.Cancel
        onOpened: hideOnImportCheck.checked = false
        onAccepted: exportPresetDialog.open()

        CheckBox {
            id: hideOnImportCheck
            text: qsTrId("tester.export.hide-on-import")
        }
    }

    FileDialog {
        id: exportPresetDialog
        currentFolder: StandardPaths.standardLocations(StandardPaths.HomeLocation)[0]
        fileMode: FileDialog.SaveFile
        defaultSuffix: "json"
        title: qsTrId("tester.preset.export")
        nameFilters: ["JSON files (*.json)"]
        selectedFile: StandardPaths.standardLocations(StandardPaths.HomeLocation)[0] + "/" + (presetNameField.text !== "" ? presetNameField.text : "preset") + ".json"
        property bool exportAll: false
        onAccepted: {
            var localPath = qmlUtils.toLocalFile(selectedFile);
            if (exportPresetDialog.exportAll) {
                testerModel.exportJsonAll(localPath, hideOnImportCheck.checked);
            } else {
                testerModel.exportJson(localPath, librariesCombobox.currentSourceIndex, hideOnImportCheck.checked);
            }
        }
    }

    FileDialog {
        id: importPresetDialog
        currentFolder: StandardPaths.standardLocations(StandardPaths.HomeLocation)[0]
        fileMode: FileDialog.OpenFiles
        title: qsTrId("tester.presets.import")
        nameFilters: ["JSON files (*.json)"]
        onAccepted: {
            var paths = []
            for (var i = 0; i < selectedFiles.length; i++)
                paths.push(qmlUtils.toLocalFile(selectedFiles[i]))
            testerModel.importJsonFiles(paths)
        }
    }
}
