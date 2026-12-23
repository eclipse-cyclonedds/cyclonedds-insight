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

    // The other list may have opened something else in the meantime.
    function closeDetails(details) {
        if (childView === details)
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

        SegmentedControl {
            id: viewSelector
            objectName: "sidebarViewSelector"
            Layout.fillWidth: true
            Layout.leftMargin: 10
            Layout.rightMargin: 4
            options: [qsTrId("entity.topics"), qsTrId("entity.participants")]
            icon: EntityIcon {
                property int index
                symbol: index === 0 ? "topic" : "participant"
            }
            onActivated: index => currentIndex = index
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
        onRowSelected: details = childView
        onSelectionLost: sideView.closeDetails(details)
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.leftMargin: 10
    }

    ParticipantsOverview {
        id: participantOverview
        visible: viewSelector.currentIndex === 1
        onRowSelected: details = childView
        onSelectionLost: sideView.closeDetails(details)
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
