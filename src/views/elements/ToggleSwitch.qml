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

// Small switch to turn something on or off, for example in a row of a list.
// The user of the control sets checked when it is clicked.
Basic.AbstractButton {
    id: control

    // Also the name for assistive technologies.
    property string toolTipText: ""

    implicitWidth: 28
    implicitHeight: 16
    hoverEnabled: true
    opacity: enabled ? 1 : 0.5
    Accessible.role: Accessible.CheckBox
    Accessible.name: toolTipText
    Accessible.checkable: true
    Accessible.checked: checked

    background: Rectangle {
        radius: Constants.rounded(height / 2)
        color: control.checked ? Constants.accentColor : Constants.segmentTrackColor
        border.width: control.checked && !control.visualFocus ? 0 : 1
        border.color: control.visualFocus ? Constants.strongTextColor : Constants.controlOutlineColor
        Bevel {
            sunken: true
        }
    }
    contentItem: Item {
        Rectangle {
            x: control.checked ? parent.width - width - 3 : 3
            anchors.verticalCenter: parent.verticalCenter
            width: 10
            height: 10
            radius: Constants.rounded(5)
            color: control.checked ? Constants.textOnAccentColor : Constants.placeholderTextColor

            Behavior on x {
                NumberAnimation {
                    duration: 120
                    easing.type: Easing.OutCubic
                }
            }
        }
    }
    HoverHandler {
        cursorShape: Qt.PointingHandCursor
    }
    ThemedToolTip {
        x: (control.width - width) / 2
        y: -height - 5
        visible: control.hovered && !control.down && control.toolTipText.length > 0
        delay: 500
        text: control.toolTipText
    }
}
