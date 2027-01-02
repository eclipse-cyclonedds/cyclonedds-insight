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
import "qrc:/src/views/icons"
import "qrc:/src/views/elements"


Rectangle {
    id: dataModelOverviewId
    implicitHeight: parent.height
    implicitWidth: parent.width
    color: Constants.overviewBackgroundColor(rootWindow.isDarkMode)
    property string contextMenuTopicName: ""
    property bool collapsed: false
    property string searchText: ""
    readonly property int headerHeight: 34

    Component.onCompleted: {
        datamodelRepoModel.loadModules()
    }

    // Loading a project mostly takes only a moment. Showing that would make the list flicker.
    readonly property bool loading: datamodelRepoModel.loading
    property bool loadingTakesLong: false
    readonly property bool showLoading: loading && loadingTakesLong

    onLoadingChanged: {
        loadingTakesLong = false
        if (loading)
            loadingDelay.restart()
        else
            loadingDelay.stop()
    }

    Timer {
        id: loadingDelay
        interval: 300
        onTriggered: dataModelOverviewId.loadingTakesLong = true
    }

    function toggleCollapsed() {
        collapsed = !collapsed
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        RowLayout {
            Layout.fillWidth: true
            Layout.preferredHeight: dataModelOverviewId.headerHeight
            Layout.maximumHeight: dataModelOverviewId.headerHeight
            Layout.leftMargin: 8
            Layout.rightMargin: 10
            spacing: 2

            Item {
                Layout.fillWidth: true
                Layout.fillHeight: true
                activeFocusOnTab: true
                Accessible.role: Accessible.Button
                Accessible.name: qsTrId("datamodel.title")
                Accessible.onPressAction: dataModelOverviewId.toggleCollapsed()
                Keys.onSpacePressed: dataModelOverviewId.toggleCollapsed()
                Keys.onReturnPressed: dataModelOverviewId.toggleCollapsed()

                ChevronIcon {
                    id: collapseIndicator
                    width: 12
                    height: 12
                    anchors.left: parent.left
                    anchors.verticalCenter: parent.verticalCenter
                    iconColor: collapseLabel.color
                    direction: dataModelOverviewId.collapsed ? "right" : "down"
                }
                Label {
                    id: collapseLabel
                    anchors.left: collapseIndicator.right
                    anchors.leftMargin: 6
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    text: qsTrId("datamodel.title")
                    elide: Text.ElideRight
                    font.pixelSize: Constants.bodyFontSize
                    font.bold: true
                    font.underline: parent.activeFocus
                    color: Constants.secondaryTextColor(rootWindow.isDarkMode)
                }
                MouseArea {
                    objectName: "dataModelHeader"
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: dataModelOverviewId.toggleCollapsed()
                }
            }

            SidebarIconButton {
                objectName: "dataModelSearchButton"
                visible: !dataModelOverviewId.collapsed
                symbol: "search"
                highlighted: searchField.visible
                toolTipText: qsTrId("sidebar.search.types")
                onClicked: searchField.toggle()
            }
            SidebarIconButton {
                objectName: "importDataTypesButton"
                enabled: !IS_MOBILE
                opacity: enabled ? 1 : 0.4
                symbol: "plus"
                toolTipText: qsTrId("datamodel.import")
                onClicked: idlImportDialog.open()
            }
            SidebarIconButton {
                id: dataModelMoreButton
                symbol: "more"
                toolTipText: qsTrId("general.more")
                highlighted: dataModelMoreMenu.visible
                onClicked: dataModelMoreMenu.open()

                Menu {
                    id: dataModelMoreMenu
                    y: dataModelMoreButton.height

                    MenuItem {
                        text: qsTrId("datamodel.clear")
                        enabled: !datamodelRepoModel.loading
                        onTriggered: clearDialog.open()
                    }
                }
            }
        }

        SidebarSearchField {
            id: searchField
            placeholderText: qsTrId("sidebar.search.enter")
            visible: false
            Layout.fillWidth: true
            Layout.leftMargin: 10
            Layout.rightMargin: 10
            Layout.bottomMargin: 6
            onSearchChanged: function(text) {
                dataModelOverviewId.searchText = text
                datamodelRepoModelProxy.setFilter(text)
                dataModelList.currentIndex = -1
            }
        }

        ColumnLayout {
            objectName: "dataModelLoading"
            visible: dataModelOverviewId.showLoading && !dataModelOverviewId.collapsed
            Layout.fillWidth: true
            Layout.leftMargin: 10
            Layout.rightMargin: 10
            Layout.bottomMargin: 6
            spacing: 3

            Label {
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                text: idlImportModel.importing ? qsTrId("datamodel.importing") : qsTrId("datamodel.loading")
                color: Constants.hintTextColor
                elide: Text.ElideRight
            }
            ProgressBar {
                Layout.fillWidth: true
                value: datamodelRepoModel.progress
            }
        }

        ListView {
            id: dataModelList
            objectName: "dataModelList"
            visible: !dataModelOverviewId.collapsed
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.leftMargin: 10
            clip: true
            ScrollBar.vertical: ScrollBar {}
            model: datamodelRepoModelProxy
            // Like in the trees above, the arrow keys move the selection and open or close a project.
            activeFocusOnTab: true
            currentIndex: -1
            highlightMoveDuration: 0
            onCountChanged: if (count === 0) currentIndex = -1
            Keys.onLeftPressed: if (currentItem) currentItem.collapseOrLeave()
            Keys.onRightPressed: if (currentItem) currentItem.expandOrEnter()
            Keys.onSpacePressed: if (currentItem) currentItem.toggle()
            Keys.onReturnPressed: if (currentItem) currentItem.toggle()
            Keys.onEnterPressed: if (currentItem) currentItem.toggle()

            Label {
                objectName: "dataModelHint"
                visible: dataModelList.count === 0 && !datamodelRepoModel.loading
                width: parent.width - 10
                topPadding: 4
                wrapMode: Text.Wrap
                color: Constants.hintTextColor
                text: dataModelOverviewId.searchText.length > 0 ? qsTrId("general.no.matches")
                                                                : qsTrId("datamodel.empty")
            }

            delegate: Item {
                id: typeRow

                required property int index
                required property string name
                required property bool isGroup
                required property string project
                required property bool active
                required property int typeCount

                readonly property bool isProject: isGroup && project.length > 0
                readonly property bool groupCollapsed: datamodelRepoModelProxy.collapsed.includes(project)

                implicitWidth: dataModelOverviewId.width
                implicitHeight: isGroup ? 28 : nameLabel.implicitHeight * 1.5

                function select() {
                    ListView.view.currentIndex = index
                    ListView.view.forceActiveFocus()
                }

                function toggle() {
                    if (isGroup)
                        datamodelRepoModelProxy.toggleCollapsed(project)
                }

                // Closes the project, or goes from a type to its project.
                function collapseOrLeave() {
                    if (!isGroup) {
                        const row = datamodelRepoModelProxy.groupRow(index)
                        if (row >= 0)
                            ListView.view.currentIndex = row
                    } else if (!groupCollapsed) {
                        toggle()
                    }
                }

                // Opens the project, or goes to its first type.
                function expandOrEnter() {
                    if (isGroup && groupCollapsed)
                        toggle()
                    else if (isGroup && typeCount > 0)
                        ListView.view.incrementCurrentIndex()
                }

                function openMenu() {
                    select()
                    if (isProject) {
                        projectMenu.project = project
                        projectMenu.projectIsActive = active
                        projectMenu.popup()
                    } else if (!isGroup) {
                        dataModelOverviewId.contextMenuTopicName = name
                        dataModelContextMenu.popup()
                    }
                }

                Rectangle {
                    height: parent.height
                    width: parent.width - 10
                    visible: typeRow.ListView.isCurrentItem || rowHover.hovered
                    color: Constants.selectionBackgroundColor(rootWindow.isDarkMode)
                    opacity: typeRow.ListView.isCurrentItem ? 0.3 : 0.15
                    radius: Constants.rounded(5)
                }

                HoverHandler {
                    id: rowHover
                }

                ChevronIcon {
                    visible: typeRow.isGroup && typeRow.typeCount > 0
                    x: 5
                    anchors.verticalCenter: parent.verticalCenter
                    width: 12
                    height: 12
                    iconColor: Constants.mutedForegroundColor(rootWindow.isDarkMode)
                    direction: typeRow.groupCollapsed ? "right" : "down"
                }

                NavigationIcon {
                    id: rowIcon
                    visible: typeRow.isProject || !typeRow.isGroup
                    x: typeRow.isGroup ? 21 : 31
                    anchors.verticalCenter: parent.verticalCenter
                    width: typeRow.isGroup ? 14 : 13
                    height: width
                    lineWidth: 1.3
                    symbol: typeRow.isGroup ? "folder" : "datatype"
                    iconColor: Constants.placeholderTextColor
                }

                Label {
                    id: nameLabel
                    x: rowIcon.visible ? rowIcon.x + rowIcon.width + 6 : 21
                    width: Math.min(implicitWidth, (typeRow.isGroup ? groupActions.x - 30 : parent.width - 25) - x)
                    anchors.verticalCenter: parent.verticalCenter
                    elide: Text.ElideMiddle
                    font.bold: typeRow.isGroup
                    color: typeRow.active ? Constants.strongTextColor : Constants.placeholderTextColor
                    text: typeRow.isGroup && !typeRow.isProject ? qsTrId("datamodel.network") : typeRow.name
                }

                Label {
                    visible: typeRow.isGroup && typeRow.typeCount > 0
                    anchors.left: nameLabel.right
                    anchors.leftMargin: 7
                    anchors.verticalCenter: parent.verticalCenter
                    color: Constants.placeholderTextColor
                    text: typeRow.typeCount
                }

                MouseArea {
                    objectName: "dataModelRow"
                    anchors.fill: parent
                    acceptedButtons: Qt.LeftButton | Qt.RightButton
                    onClicked: mouse => {
                        typeRow.select()
                        if (typeRow.isGroup && mouse.button === Qt.LeftButton)
                            typeRow.toggle()
                        else
                            typeRow.openMenu()
                    }
                }

                Row {
                    id: groupActions
                    visible: typeRow.isProject
                    anchors.right: parent.right
                    anchors.rightMargin: 12
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 4

                    ToggleSwitch {
                        objectName: "toggleProject"
                        anchors.verticalCenter: parent.verticalCenter
                        enabled: !dataModelOverviewId.showLoading
                        checked: typeRow.active
                        toolTipText: typeRow.active ? qsTrId("datamodel.project.deactivate")
                                                    : qsTrId("datamodel.project.activate")
                        onClicked: {
                            typeRow.select()
                            datamodelRepoModel.setProjectActive(typeRow.project, !typeRow.active)
                        }
                    }
                    SidebarIconButton {
                        height: 24
                        width: 26
                        symbol: "more"
                        toolTipText: qsTrId("general.more")
                        onClicked: typeRow.openMenu()
                    }
                }
            }
        }
    }

    Menu {
        id: projectMenu
        property string project: ""
        property bool projectIsActive: true

        MenuItem {
            text: projectMenu.projectIsActive ? qsTrId("datamodel.project.deactivate")
                                              : qsTrId("datamodel.project.activate")
            enabled: !datamodelRepoModel.loading
            onTriggered: datamodelRepoModel.setProjectActive(projectMenu.project, !projectMenu.projectIsActive)
        }
        MenuItem {
            text: qsTrId("datamodel.project.add")
            enabled: !IS_MOBILE && !idlImportModel.importing
            onTriggered: idlImportDialog.openProject(projectMenu.project)
        }
        MenuItem {
            text: qsTrId("datamodel.project.rename")
            enabled: !datamodelRepoModel.loading
            onTriggered: renameProjectPopup.openProject(projectMenu.project)
        }
        MenuItem {
            text: qsTrId("datamodel.project.remove")
            enabled: !datamodelRepoModel.loading
            onTriggered: {
                removeProjectDialog.project = projectMenu.project
                removeProjectDialog.open()
            }
        }
    }

    Menu {
        id: dataModelContextMenu

        MenuItem {
            text: qsTrId("listener.create.reader")
            onTriggered: {
                readerTesterDialogId.setType(
                            dataModelOverviewId.contextMenuTopicName, 3)
                readerTesterDialogId.open()
            }
        }
        MenuItem {
            text: qsTrId("tester.create.writer")
            onTriggered: {
                readerTesterDialogId.setType(
                            dataModelOverviewId.contextMenuTopicName, 4)
                readerTesterDialogId.open()
            }
        }
    }

    Popup {
        id: renameProjectPopup
        objectName: "renameProjectPopup"
        property string project: ""
        readonly property string newName: projectNameField.text.trim()
        readonly property bool canRename: datamodelRepoModel.canRenameProject(project, newName)

        parent: Overlay.overlay
        anchors.centerIn: parent
        modal: true
        width: 340
        padding: Constants.pageMargin
        background: Card {}

        function openProject(name) {
            project = name
            projectNameField.text = name
            open()
        }

        function rename() {
            if (!canRename)
                return
            datamodelRepoModel.renameProject(project, newName)
            close()
        }

        onOpened: {
            projectNameField.forceActiveFocus()
            projectNameField.selectAll()
        }

        contentItem: ColumnLayout {
            spacing: 8

            Label {
                text: qsTrId("datamodel.project.rename")
                font.bold: true
                font.pixelSize: Constants.sectionTitleFontSize
                color: Constants.secondaryTextColor(rootWindow.isDarkMode)
                Layout.fillWidth: true
            }
            TextField {
                id: projectNameField
                objectName: "renameProjectName"
                selectByMouse: true
                placeholderText: qsTrId("idl.import.project.name")
                Accessible.name: qsTrId("idl.import.project.name")
                Layout.fillWidth: true
                onAccepted: renameProjectPopup.rename()
            }
            Label {
                objectName: "renameProjectHint"
                visible: renameProjectPopup.newName.length > 0 && !renameProjectPopup.canRename
                text: qsTrId("datamodel.project.name.taken")
                color: Constants.errorColor
                wrapMode: Text.Wrap
                Layout.fillWidth: true
            }
            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: 6
                Item {
                    Layout.fillWidth: true
                }
                Button {
                    objectName: "renameProjectButton"
                    text: qsTrId("datamodel.project.rename")
                    highlighted: true
                    enabled: renameProjectPopup.canRename
                    onClicked: renameProjectPopup.rename()
                }
                Button {
                    text: qsTrId("general.cancel")
                    onClicked: renameProjectPopup.close()
                }
            }
        }
    }

    MessageDialog {
        id: clearDialog
        title: qsTrId("general.alert");
        text: qsTrId("datamodel.delete.confirm");
        buttons: MessageDialog.Ok | MessageDialog.Cancel;
        onButtonClicked: function (button, role) {
            if (role === MessageDialog.AcceptRole || role === MessageDialog.YesRole) {
                datamodelRepoModel.clear()
            }
        }
    }

    MessageDialog {
        id: removeProjectDialog
        property string project: ""
        title: qsTrId("general.alert")
        text: qsTrId("datamodel.project.remove.confirm").arg(project)
        buttons: MessageDialog.Ok | MessageDialog.Cancel
        onButtonClicked: function (button, role) {
            if (role === MessageDialog.AcceptRole || role === MessageDialog.YesRole)
                datamodelRepoModel.removeProject(project)
        }
    }
}
