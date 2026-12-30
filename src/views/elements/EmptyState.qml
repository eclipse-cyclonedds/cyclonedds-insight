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
import QtQuick.Layouts

import "qrc:/src/views"
import "qrc:/src/views/selection_details"

// Icon and hint in the middle of an area that has nothing to show yet.
ColumnLayout {
    id: emptyState

    property alias kind: badge.kind
    property string title: ""
    property alias text: hintLabel.text

    anchors.centerIn: parent
    width: Math.min(380, Math.max(0, parent.width - 32))
    spacing: 12

    DetailBadge {
        id: badge
        Layout.alignment: Qt.AlignHCenter
        Layout.preferredWidth: 44
        Layout.preferredHeight: 44
        radius: 13
        iconScale: 1.45
    }
    Label {
        visible: emptyState.title.length > 0
        Layout.fillWidth: true
        Layout.minimumWidth: 0
        text: emptyState.title
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.Wrap
        font.pixelSize: Constants.pageTitleFontSize
        font.bold: true
    }
    Label {
        id: hintLabel
        Layout.fillWidth: true
        Layout.minimumWidth: 0
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.Wrap
        color: Constants.hintTextColor
    }
}
