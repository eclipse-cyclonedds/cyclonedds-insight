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
            }
        }

        ColumnLayout {
            objectName: "dataModelLoading"
            visible: datamodelRepoModel.loading && !dataModelOverviewId.collapsed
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
                implicitWidth: dataModelOverviewId.width
                implicitHeight: nameLabel.implicitHeight * 1.5

                Rectangle {
                    height: parent.height
                    width: parent.width - 10
                    color: (dataModelItemMouseArea.hovered
                            || (dataModelContextMenu.visible
                                && dataModelOverviewId.contextMenuTopicName === name))
                           ? Constants.selectionBackgroundColor(rootWindow.isDarkMode)
                           : "transparent"
                    opacity: 0.3
                    radius: Constants.rounded(5)
                }

                NavigationIcon {
                    id: typeIcon
                    x: 5
                    anchors.verticalCenter: parent.verticalCenter
                    width: 13
                    height: 13
                    lineWidth: 1.3
                    symbol: "datatype"
                    iconColor: Constants.placeholderTextColor
                }

                Label {
                    id: nameLabel
                    anchors.left: typeIcon.right
                    anchors.leftMargin: 7
                    anchors.right: parent.right
                    anchors.rightMargin: 25
                    anchors.verticalCenter: parent.verticalCenter
                    elide: Text.ElideMiddle
                    text: name
                }


                MouseArea {
                    id: dataModelItemMouseArea
                    anchors.fill: parent
                    acceptedButtons: Qt.LeftButton | Qt.RightButton
                    hoverEnabled: true
                    property bool hovered: false
                    onClicked: {
                        dataModelOverviewId.contextMenuTopicName = name
                        dataModelContextMenu.popup()
                    }
                    onEntered: {
                        hovered = true
                    }
                    onExited: {
                        hovered = false
                    }
                }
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
}
