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
import "qrc:/src/views/icons"
import "qrc:/src/views/selection_details"


TreeView {
    id: treeView
    visible: viewSelector.currentIndex === 0
    Layout.fillWidth: true
    Layout.fillHeight: true
    Layout.leftMargin: 10
    clip: true
    flickableDirection: Flickable.VerticalFlick
    ScrollBar.horizontal: ScrollBar {
        policy: ScrollBar.AlwaysOff
    }
    ScrollBar.vertical: ScrollBar {}
    selectionModel: ItemSelectionModel {
        id: treeSelection
        onCurrentIndexChanged: {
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
            width: Math.max(0, parent.width - padding - x - 10 - (warning_triangle.visible ? 25 : 0))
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
            anchors.right: parent.right
            anchors.rightMargin: 15
            enableTooltip: true
            tooltipText: qsTrId("endpoint.qos.mismatch.detected")
        }
    }

    function getCurrentIndex() {
        return treeSelection.currentIndex
    }

    function openContextMenu(index) {
        if (treeModelProxy.getIsRowDomain(index)) {
            domainContextMenu.popup()
        } else if (treeModelProxy.getIsRowTopic(index)) {
            topicContextMenu.domainId = treeModelProxy.getDomain(index)
            topicContextMenu.topicName = treeModelProxy.getName(index)
            topicContextMenu.popup()
        }
    }

    Menu {
        id: domainContextMenu

        MenuItem {
            text: qsTrId("domain.remove.contextmenu")
            onTriggered: sideView.requestDomainRemoval()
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
