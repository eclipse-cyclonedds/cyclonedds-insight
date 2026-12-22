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

import org.eclipse.cyclonedds.insight
import "qrc:/src/views/elements"
import "qrc:/src/views/icons"
import "qrc:/src/views/selection_details"


TreeView {
    id: treeView
    property bool applyingSearch: false
    clip: true
    flickableDirection: Flickable.VerticalFlick
    ScrollBar.horizontal: ScrollBar {
        policy: ScrollBar.AlwaysOff
    }
    ScrollBar.vertical: ScrollBar {}
    selectionModel: ItemSelectionModel {
        id: treeSelection
        onCurrentIndexChanged: {
            // Keep the open details while the search hides or restores rows.
            if (treeView.applyingSearch)
                return
            console.log("Selection changed to:", currentIndex);
            if (treeModelProxy.getIsRowDomain(currentIndex)) {
                showDomainView(treeModelProxy.getDomain(currentIndex))
            } else if (treeModelProxy.getIsRowTopic(currentIndex)) {
                showTopicEndpointView(treeModelProxy.getDomain(currentIndex), treeModelProxy.getName(currentIndex))
            } else {
                console.log("Nothing found, clear view.")
                clearView()
            }
        }
    }
    model: treeModelProxy

    delegate: Item {
        implicitWidth: domainSplit.width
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

        TapHandler {
            acceptedButtons: Qt.RightButton
            onTapped: function(eventPoint) {
                let index = treeView.index(row, column)
                treeView.selectionModel.setCurrentIndex(index, ItemSelectionModel.NoUpdate)
                treeView.openContextMenu(index)
            }
        }

        HoverHandler {
            id: rowHover
        }

        Rectangle {
            id: background
            height: parent.height
            width: parent.width - 10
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
                onSingleTapped: {
                    let index = treeView.index(row, column)
                    treeView.selectionModel.setCurrentIndex(index, ItemSelectionModel.NoUpdate)
                    treeView.toggleExpanded(row)
                }
            }
        }
        DetailBadge {
            id: entityIcon
            x: padding + (isTreeNode ? (depth + 1) * indentation : 0)
            anchors.verticalCenter: parent.verticalCenter
            width: 18
            height: 18
            color: "transparent"
            iconColor: label.color
            kind: model.is_domain ? "domain" : "topic"
        }

        Label {
            id: label
            x: entityIcon.x + entityIcon.width + 5
            anchors.verticalCenter: parent.verticalCenter
            width: Math.max(0, parent.width - padding - x - 10 - (warning_triangle.visible ? 25 : 0)
                                - (domainActions.visible ? 28 : 0))
            clip: true
            text: model.is_domain
                  ? qsTrId("entity.domain.value").arg(model.display)
                  : model.display
        }

        WarningTriangle {
            id: warning_triangle
            visible: model.has_qos_mismatch
            width: 15
            height: 15
            anchors.verticalCenter: label.verticalCenter
            anchors.right: domainActions.visible ? domainActions.left : parent.right
            anchors.rightMargin: domainActions.visible ? 4 : 15
            enableTooltip: true
            tooltipText: qsTrId("endpoint.qos.mismatch.detected")
        }

        SidebarIconButton {
            id: domainActions
            // The role is undefined while the search removes the row.
            visible: !!model.is_domain && (rowHover.hovered || row === treeView.currentRow
                                           || IS_MOBILE)
            width: 24
            height: parent.height
            anchors.right: parent.right
            anchors.rightMargin: 14
            symbol: "more"
            toolTipText: qsTrId("general.more")
            onClicked: treeView.openDomainMenu(parseInt(model.display), domainActions)
        }
    }

    function applySearch(text) {
        const index = treeSelection.currentIndex
        const name = treeModelProxy.getName(index)
        const domain = treeModelProxy.getDomain(index)

        applyingSearch = true
        treeModelProxy.setFilter(text)
        const current = treeSelection.currentIndex
        // A hidden selection would otherwise move on to a neighbouring row.
        if (current.valid && (treeModelProxy.getName(current) !== name
                              || treeModelProxy.getDomain(current) !== domain))
            treeSelection.clearCurrentIndex()
        applyingSearch = false

        if (text.length > 0)
            expandRecursively()
    }

    function openDomainMenu(domainId, button) {
        domainContextMenu.domainId = domainId
        if (button)
            domainContextMenu.popup(button, 0, button.height)
        else
            domainContextMenu.popup()
    }

    function openContextMenu(index) {
        if (treeModelProxy.getIsRowDomain(index)) {
            openDomainMenu(treeModelProxy.getDomain(index))
        } else if (treeModelProxy.getIsRowTopic(index)) {
            topicContextMenu.domainId = treeModelProxy.getDomain(index)
            topicContextMenu.topicName = treeModelProxy.getName(index)
            topicContextMenu.popup()
        }
    }

    Menu {
        id: domainContextMenu

        property int domainId

        MenuItem {
            text: qsTrId("domain.remove.contextmenu")
            onTriggered: sideView.requestDomainRemoval(domainContextMenu.domainId)
        }
    }

    Menu {
        id: topicContextMenu

        property int domainId
        property string topicName

        MenuItem {
            text: qsTrId("listener.create.reader")
            onTriggered: createEndpointForTopic(topicContextMenu.domainId, topicContextMenu.topicName, 3)
        }
        MenuItem {
            text: qsTrId("tester.create.writer")
            onTriggered: createEndpointForTopic(topicContextMenu.domainId, topicContextMenu.topicName, 4)
        }
    }
}
