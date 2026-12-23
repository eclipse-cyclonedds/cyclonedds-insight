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

// Tree of the sidebar with its search and context menus. The delegate is an
// EntityTreeRow.
TreeView {
    id: entityTree

    // The proxy model that is shown and searched.
    property var proxy
    // Tells whether the row at an index is a topic.
    property var isTopic: index => false
    property bool applyingSearch: false

    signal rowSelected(var index)
    signal domainRemovalRequested(int domainId)
    signal endpointRequested(int domainId, string topicName, int entityType)

    model: proxy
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
            if (!entityTree.applyingSearch)
                entityTree.rowSelected(currentIndex)
        }
    }

    function applySearch(text) {
        const index = treeSelection.currentIndex
        const name = proxy.getName(index)
        const domain = proxy.getDomain(index)

        applyingSearch = true
        proxy.setFilter(text)
        const current = treeSelection.currentIndex
        // A hidden selection would otherwise move on to a neighbouring row.
        if (current.valid && (proxy.getName(current) !== name || proxy.getDomain(current) !== domain))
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
        if (proxy.getIsRowDomain(index)) {
            openDomainMenu(proxy.getDomain(index))
        } else if (isTopic(index)) {
            topicContextMenu.domainId = proxy.getDomain(index)
            topicContextMenu.topicName = proxy.getName(index)
            topicContextMenu.popup()
        }
    }

    Menu {
        id: domainContextMenu

        property int domainId

        MenuItem {
            text: qsTrId("domain.remove.contextmenu")
            onTriggered: entityTree.domainRemovalRequested(domainContextMenu.domainId)
        }
    }

    Menu {
        id: topicContextMenu

        property int domainId
        property string topicName

        MenuItem {
            text: qsTrId("listener.create.reader")
            onTriggered: entityTree.endpointRequested(topicContextMenu.domainId, topicContextMenu.topicName, 3)
        }
        MenuItem {
            text: qsTrId("tester.create.writer")
            onTriggered: entityTree.endpointRequested(topicContextMenu.domainId, topicContextMenu.topicName, 4)
        }
    }
}
