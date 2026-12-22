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
        id: treeSelectionParticipant
        onCurrentIndexChanged: {
            // Keep the open details while the search hides or restores rows.
            if (treeView.applyingSearch)
                return
            console.log("Selection changed to:", currentIndex);
            var domainId = participantModelProxy.getDomain(currentIndex);
            var name = participantModelProxy.getName(currentIndex);
            if (participantModelProxy.getIsRowDomain(currentIndex)) {
                showDomainView(domainId)
            } else if (participantModelProxy.getIsHost(currentIndex)) {
                showHostView(domainId, participantModelProxy.getNodeSummary(currentIndex))
            } else if (participantModelProxy.getIsProcess(currentIndex)) {
                showProcessView(domainId, participantModelProxy.getNodeSummary(currentIndex))
            } else if (participantModelProxy.getIsParticipant(currentIndex)) {
                name.slice(13)
                var vendorName = participantModelProxy.getVendorName(currentIndex);
                showParticipantView(domainId, name, vendorName)
            } else if (participantModelProxy.getIsTopic(currentIndex)) {
                showTopicEndpointView(domainId, name)
            } else if (participantModelProxy.getIsEndpoint(currentIndex)) {
                showEndpointView(domainId, name, participantModelProxy.getEndpointTopicName(currentIndex), participantModelProxy.getIsWriter(currentIndex))
            } else {
                console.log("Nothing found, clear view.")
                clearView()
            }
        }
    }
    model: participantModelProxy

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
            kind: model.is_domain ? "domain"
                  : model.is_host ? "host"
                  : model.is_process ? "process"
                  : model.is_participant ? "participant"
                  : model.is_topic ? "topic" : "endpoint"
        }

        Label {
            id: label
            x: entityIcon.x + entityIcon.width + 5
            anchors.verticalCenter: parent.verticalCenter
            width: Math.max(0, parent.width - padding - x - 10
                                - (domainActions.visible ? 28 : 0))
            clip: true
            text: model.is_domain
                  ? qsTrId("entity.domain.value").arg(model.display)
                  : model.is_reader
                    ? qsTrId("entity.reader.label.value").arg(model.display)
                    : model.is_writer
                      ? qsTrId("entity.writer.label.value").arg(model.display)
                      : model.display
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
        const index = treeSelectionParticipant.currentIndex
        const name = participantModelProxy.getName(index)
        const domain = participantModelProxy.getDomain(index)

        applyingSearch = true
        participantModelProxy.setFilter(text)
        const current = treeSelectionParticipant.currentIndex
        // A hidden selection would otherwise move on to a neighbouring row.
        if (current.valid && (participantModelProxy.getName(current) !== name
                              || participantModelProxy.getDomain(current) !== domain))
            treeSelectionParticipant.clearCurrentIndex()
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
        if (participantModelProxy.getIsRowDomain(index)) {
            openDomainMenu(participantModelProxy.getDomain(index))
        } else if (participantModelProxy.getIsTopic(index)) {
            topicContextMenu.domainId = participantModelProxy.getDomain(index)
            topicContextMenu.topicName = participantModelProxy.getName(index)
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
