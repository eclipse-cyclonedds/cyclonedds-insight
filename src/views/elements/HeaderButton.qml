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
import QtQuick.Controls.Basic as Basic
import "qrc:/src/views"
import "qrc:/src/views/icons"

// Outlined button with an icon and a label for the toolbar of a view.
Basic.Button {
    id: headerButton

    property string symbol: ""
    // Leaves only the icon where space is short.
    property bool iconOnly: false
    property bool dropDown: false
    // Marks an option that is switched on.
    property bool active: false
    readonly property color iconColor: Constants.mutedForegroundColor(rootWindow.isDarkMode)

    implicitHeight: 28
    leftPadding: 10
    rightPadding: 10
    topPadding: 0
    bottomPadding: 0
    hoverEnabled: true
    opacity: enabled ? 1 : 0.45
    Accessible.name: text

    contentItem: Row {
        spacing: 7

        NavigationIcon {
            anchors.verticalCenter: parent.verticalCenter
            visible: headerButton.symbol.length > 0
            width: 15
            height: 15
            symbol: headerButton.symbol
            iconColor: headerButton.iconColor
        }
        Label {
            anchors.verticalCenter: parent.verticalCenter
            visible: !headerButton.iconOnly
            text: headerButton.text
        }
        NavigationIcon {
            anchors.verticalCenter: parent.verticalCenter
            visible: headerButton.dropDown
            width: 13
            height: 13
            symbol: "chevron-down"
            iconColor: headerButton.iconColor
        }
    }
    background: Rectangle {
        radius: Constants.controlRadius
        color: headerButton.down || headerButton.hovered
               ? Constants.controlHoverColor
               : headerButton.active ? Constants.accentTintColor : Constants.controlColor
        border.width: 1
        border.color: headerButton.visualFocus || headerButton.active ? Constants.accentColor
                                               : Constants.designBorderColor(rootWindow.isDarkMode)
        Bevel {
            sunken: headerButton.down || headerButton.active
            shown: !headerButton.visualFocus
        }
    }
    HoverHandler {
        cursorShape: Qt.PointingHandCursor
    }
}
