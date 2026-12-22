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


ColumnLayout {
    id: sideView
    anchors.fill: parent
    spacing: 0

    property int pendingDomainId: -1

    function requestDomainRemoval(domainId) {
        pendingDomainId = domainId
        removeDomainDialog.open()
    }

    function removePendingDomain() {
        treeModel.removeDomainRequest(pendingDomainId)
        if (childView && childView.domainId === pendingDomainId)
            clearView()
    }

    // Both lists share the search, so it stays active when switching between them.
    function applySearch(text) {
        topicOverview.applySearch(text)
        participantOverview.applySearch(text)
    }

    RowLayout {
        spacing: 0
        Layout.topMargin: 8

        Rectangle {
            id: viewSelector
            property int currentIndex: 0

            Layout.fillWidth: true
            Layout.preferredHeight: 30
            Layout.leftMargin: 10
            Layout.rightMargin: 4
            radius: 5
            color: rootWindow.isDarkMode ? "#292929" : "#e9e9e9"
            border.width: 1
            border.color: rootWindow.isDarkMode ? "#484848" : "#d0d0d0"

            Rectangle {
                id: selectedSegment
                x: 2 + viewSelector.currentIndex * (width + 2)
                y: 2
                width: (viewSelector.width - 6) / 2
                height: viewSelector.height - 4
                radius: 3
                color: rootWindow.isDarkMode ? "#414141" : "#fafafa"
                border.width: 1
                border.color: rootWindow.isDarkMode ? "#535353" : "#d5d5d5"

                Behavior on x {
                    NumberAnimation {
                        duration: 140
                        easing.type: Easing.OutCubic
                    }
                }
            }

            Row {
                anchors.fill: parent
                anchors.margins: 2
                spacing: 2

                Repeater {
                    model: [qsTrId("entity.topics"), qsTrId("entity.participants")]

                    Rectangle {
                        id: viewOption

                        required property int index
                        required property string modelData
                        readonly property bool selected:
                            viewSelector.currentIndex === index

                        width: (parent.width - 2) / 2
                        height: parent.height
                        radius: 3
                        color: !selected && optionMouseArea.containsMouse
                               ? rootWindow.isDarkMode ? "#333333" : "#e0e0e0"
                               : "transparent"

                        EntityIcon {
                            id: viewOptionIcon
                            anchors.left: parent.left
                            anchors.leftMargin: 6
                            anchors.verticalCenter: parent.verticalCenter
                            symbol: viewOption.index === 0 ? "topic" : "participant"
                            iconColor: viewOptionLabel.color
                        }

                        Label {
                            id: viewOptionLabel
                            anchors.left: viewOptionIcon.right
                            anchors.right: parent.right
                            anchors.verticalCenter: parent.verticalCenter
                            anchors.leftMargin: 5
                            anchors.rightMargin: 6
                            text: viewOption.modelData
                            horizontalAlignment: Text.AlignLeft
                            verticalAlignment: Text.AlignVCenter
                            elide: Text.ElideRight
                            color: rootWindow.isDarkMode
                                   ? Constants.darkMutedForeground : "#262626"
                        }

                        MouseArea {
                            id: optionMouseArea
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: viewSelector.currentIndex =
                                           viewOption.index
                        }

                        ToolTip {
                            id: viewOptionTooltip
                            parent: viewOption
                            visible: optionMouseArea.containsMouse
                                     && viewOptionLabel.truncated
                            delay: 400
                            text: viewOption.modelData
                            contentItem: Label {
                                text: viewOptionTooltip.text
                                padding: 4
                                color: rootWindow.isDarkMode
                                       ? "#eeeeee" : "#262626"
                            }
                            background: Rectangle {
                                radius: 5
                                border.width: 1
                                border.color: Constants.borderColor(rootWindow.isDarkMode)
                                color: Constants.cardBackgroundColor(rootWindow.isDarkMode)
                            }
                        }
                    }
                }
            }
        }

        SidebarIconButton {
            objectName: "sidebarCollapseButton"
            Layout.preferredWidth: 30
            Layout.preferredHeight: 30
            Layout.rightMargin: 6
            symbol: "collapse"
            iconSize: 18
            toolTipText: qsTrId("sidebar.hide")
            onClicked: overviewRoot.toggleSidebar()
        }
    }

    RowLayout {
        spacing: 2
        Layout.fillWidth: true
        Layout.topMargin: 6
        Layout.leftMargin: 12
        Layout.rightMargin: 10

        Label {
            Layout.fillWidth: true
            text: qsTrId("sidebar.domains")
            elide: Text.ElideRight
            font.pixelSize: Constants.bodyFontSize
            font.bold: true
            color: Constants.secondaryTextColor(rootWindow.isDarkMode)
        }

        SidebarIconButton {
            objectName: "sidebarSearchButton"
            symbol: "search"
            highlighted: searchField.visible
            toolTipText: qsTrId("sidebar.search.entities")
            onClicked: searchField.toggle()
        }

        SidebarIconButton {
            id: addDomainButton
            objectName: "addDomainButton"
            symbol: "plus"
            toolTipText: qsTrId("domain.add")
            highlighted: addDomainMenu.visible
            onClicked: addDomainMenu.open()

            Menu {
                id: addDomainMenu
                // Fits the longest translation.
                width: 290
                y: addDomainButton.height

                MenuItem {
                    text: qsTrId("domain.add")
                    onTriggered: addDomainView.open()
                }
                MenuItem {
                    text: qsTrId("domain.discover.automatically")
                    objectName: "domainDiscoveryMenuItem"
                    onTriggered: domainDiscoveryPopup.open()
                }
            }
        }

        SidebarIconButton {
            id: moreButton
            objectName: "sidebarMoreButton"
            symbol: "more"
            toolTipText: qsTrId("general.more")
            highlighted: moreMenu.visible
            onClicked: moreMenu.open()

            Menu {
                id: moreMenu
                // Fits the longest translation.
                width: 290
                y: moreButton.height

                MenuItem {
                    text: qsTrId("general.export.ddsentities")
                    onTriggered: rootWindow.openExportDdsEntities()
                }
            }
        }
    }

    SidebarSearchField {
        id: searchField
        objectName: "sidebarSearchField"
        placeholderText: qsTrId("sidebar.search.enter")
        visible: false
        Layout.fillWidth: true
        Layout.topMargin: 2
        Layout.bottomMargin: 6
        Layout.leftMargin: 10
        Layout.rightMargin: 10
        onSearchChanged: function(text) { sideView.applySearch(text) }
    }

    TopicOverview {
        id: topicOverview
        visible: viewSelector.currentIndex === 0
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.leftMargin: 10
    }

    ParticipantsOverview {
        id: participantOverview
        visible: viewSelector.currentIndex === 1
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.leftMargin: 10
    }

    MessageDialog {
        id: removeDomainDialog
        title: qsTrId("general.alert")
        text: qsTrId("domain.remove.confirm").arg(sideView.pendingDomainId)
        buttons: MessageDialog.Ok | MessageDialog.Cancel
        onButtonClicked: function(button, role) {
            if (role === MessageDialog.AcceptRole
                    || role === MessageDialog.YesRole)
                sideView.removePendingDomain()
        }
    }
}
