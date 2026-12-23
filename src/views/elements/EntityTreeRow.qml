/*
 * Copyright(c) 2026 Sven Trittler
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

import "qrc:/src/views"
import "qrc:/src/views/icons"
import "qrc:/src/views/selection_details"

// Row of an EntityTree with its icon, its name and the menu button of a domain.
Item {
    id: treeRow

    property string kind: ""
    property string text: ""
    property bool hasWarning: false

    // Assigned to by TreeView:
    required property EntityTree treeView
    required property bool isTreeNode
    required property bool expanded
    required property int hasChildren
    required property int depth
    required property int row
    required property int column
    required property bool current
    required property var model

    readonly property real indentation: 20
    readonly property real padding: 5

    implicitWidth: treeView.width
    implicitHeight: label.implicitHeight * 1.5
    onImplicitHeightChanged: treeView.entryHeight = implicitHeight

    function select() {
        const index = treeView.index(row, column)
        treeView.selectionModel.setCurrentIndex(index, ItemSelectionModel.NoUpdate)
        return index
    }

    TapHandler {
        acceptedButtons: Qt.RightButton
        onTapped: treeRow.treeView.openContextMenu(treeRow.select())
    }

    HoverHandler {
        id: rowHover
    }

    Rectangle {
        height: parent.height
        width: parent.width
        visible: treeRow.row === treeRow.treeView.currentRow
        color: Constants.selectionBackgroundColor(rootWindow.isDarkMode)
        opacity: 0.3
        radius: Constants.rounded(5)
    }

    ChevronIcon {
        width: 14
        height: 14
        x: treeRow.padding + treeRow.depth * treeRow.indentation
        anchors.verticalCenter: parent.verticalCenter
        visible: treeRow.isTreeNode && treeRow.hasChildren
        iconColor: Constants.mutedForegroundColor(rootWindow.isDarkMode)
        direction: treeRow.expanded ? "down" : "right"

        TapHandler {
            onSingleTapped: {
                treeRow.select()
                treeRow.treeView.toggleExpanded(treeRow.row)
            }
        }
    }

    DetailBadge {
        id: entityIcon
        x: treeRow.padding + (treeRow.isTreeNode ? (treeRow.depth + 1) * treeRow.indentation : 0)
        anchors.verticalCenter: parent.verticalCenter
        width: 18
        height: 18
        color: "transparent"
        iconColor: label.color
        kind: treeRow.kind
    }

    Label {
        id: label
        x: entityIcon.x + entityIcon.width + 5
        anchors.verticalCenter: parent.verticalCenter
        width: Math.max(0, parent.width - treeRow.padding - x - (warningTriangle.visible ? 25 : 0)
                            - (domainActions.visible ? 28 : 0))
        clip: true
        text: treeRow.text
    }

    WarningTriangle {
        id: warningTriangle
        visible: treeRow.hasWarning
        width: 15
        height: 15
        anchors.verticalCenter: label.verticalCenter
        anchors.right: domainActions.visible ? domainActions.left : parent.right
        anchors.rightMargin: domainActions.visible ? 4 : 5
        enableTooltip: true
        tooltipText: qsTrId("endpoint.qos.mismatch.detected")
    }

    SidebarIconButton {
        id: domainActions
        // The role is undefined while the search removes the row.
        visible: !!treeRow.model.is_domain && (rowHover.hovered || treeRow.row === treeRow.treeView.currentRow
                                               || IS_MOBILE)
        width: 24
        height: parent.height
        anchors.right: parent.right
        anchors.rightMargin: 4
        symbol: "more"
        toolTipText: qsTrId("general.more")
        onClicked: treeRow.treeView.openDomainMenu(parseInt(treeRow.model.display), domainActions)
    }
}
