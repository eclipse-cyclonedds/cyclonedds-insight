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
import QtQuick.Controls

import org.eclipse.cyclonedds.insight
import "qrc:/src/views/elements"

// Covers its parent while files are dragged over it.
DropArea {
    id: dropAreaId

    signal urlsDropped(var urls)

    anchors.fill: parent
    enabled: !IS_MOBILE
    onEntered: drag => drag.accepted = drag.hasUrls
    onDropped: drop => {
        drop.accept(Qt.CopyAction)
        dropAreaId.urlsDropped(drop.urls)
    }

    Rectangle {
        visible: dropAreaId.containsDrag
        anchors.fill: parent
        color: Constants.mainContentColor(rootWindow.isDarkMode)
        border.color: Constants.accentColor
        border.width: 2
        radius: Constants.rounded(10)

        EmptyState {
            kind: "datatype"
            title: qsTrId("idl.drop")
            text: qsTrId("idl.import.hint")
        }
    }
}
