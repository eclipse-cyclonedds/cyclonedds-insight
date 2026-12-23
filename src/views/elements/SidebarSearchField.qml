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
import QtQuick.Controls.Basic as Basic
import "qrc:/src/views"
import "qrc:/src/views/icons"

// Search field that applies its text on Enter, as filtering a large system is
// expensive. Escape and the clear button remove the filter.
Basic.TextField {
    id: control

    property bool showToolTips: true

    signal searchChanged(string text)

    function reset() {
        clear()
        searchChanged("")
    }

    // Hiding the field also removes the filter, so no rows stay hidden without a visible reason.
    function toggle() {
        visible = !visible
        if (visible)
            forceActiveFocus()
        else
            reset()
    }

    implicitHeight: 28
    leftPadding: 28
    rightPadding: 28
    topPadding: 0
    bottomPadding: 0
    verticalAlignment: TextInput.AlignVCenter
    selectByMouse: true
    color: Constants.strongTextColor
    placeholderTextColor: Constants.placeholderTextColor
    Accessible.name: placeholderText

    onAccepted: searchChanged(text)
    Keys.onEscapePressed: reset()

    background: Rectangle {
        radius: Constants.controlRadius
        color: Constants.fieldColor(rootWindow.isDarkMode)
        border.width: 1
        border.color: control.activeFocus
                      ? Constants.accentColor
                      : Constants.designBorderColor(rootWindow.isDarkMode)
        Bevel {
            sunken: true
            shown: !control.activeFocus
        }
    }

    NavigationIcon {
        anchors.left: parent.left
        anchors.leftMargin: 8
        anchors.verticalCenter: parent.verticalCenter
        width: 14
        height: 14
        symbol: "search"
        iconColor: control.placeholderTextColor
    }

    SidebarIconButton {
        anchors.right: parent.right
        anchors.rightMargin: 3
        anchors.verticalCenter: parent.verticalCenter
        width: 22
        height: 22
        visible: control.text.length > 0
        focusPolicy: Qt.NoFocus
        symbol: "close"
        iconSize: 14
        showToolTip: control.showToolTips
        toolTipText: qsTrId("sidebar.search.clear")
        onClicked: control.reset()
    }
}
