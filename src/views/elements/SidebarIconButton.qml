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

SidebarActionButton {
    id: control

    property string symbol: "more"
    // Also the name for assistive technologies, even without a tooltip.
    property string toolTipText: ""
    property bool showToolTip: true
    property color iconColor: Constants.mutedForegroundColor(isDarkMode)
    property real iconSize: 16
    // Where the tooltip appears: top or bottom.
    property string toolTipSide: "top"

    isDarkMode: rootWindow.isDarkMode
    implicitWidth: 28
    implicitHeight: 26
    Accessible.name: toolTipText

    NavigationIcon {
        anchors.centerIn: parent
        width: control.iconSize
        height: control.iconSize
        symbol: control.symbol
        iconColor: control.iconColor
    }

    ToolTip {
        id: buttonToolTip
        x: (control.width - width) / 2
        y: control.toolTipSide === "bottom" ? control.height + 4 : -height - 3
        visible: control.hovered && !control.down && !control.highlighted
                 && control.showToolTip && control.toolTipText.length > 0
        delay: 500
        text: control.toolTipText
        contentItem: Label {
            text: buttonToolTip.text
        }
        background: Rectangle {
            radius: Constants.controlRadius
            border.width: 1
            border.color: Constants.borderColor(control.isDarkMode)
            color: Constants.cardBackgroundColor(control.isDarkMode)
        }
    }
}
