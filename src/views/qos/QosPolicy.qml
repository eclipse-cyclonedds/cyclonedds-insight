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
import "qrc:/src/views/elements"

// Name of a policy on the left and its fields on the right. A policy that differs
// from its default is highlighted and can be reset.
Rectangle {
    id: policy

    property string name: ""
    // False for policies that the kind of endpoint does not have.
    property bool available: true
    default property alias fields: fieldColumn.data
    readonly property var section: parent ? parent.section : null
    readonly property bool changed: {
        let result = false
        for (let i = 0; i < fieldColumn.children.length; ++i) {
            const field = fieldColumn.children[i]
            if (field.available && field.changed)
                result = true
        }
        return available && result
    }
    // The name moves above the fields where space is short.
    readonly property bool stacked: width < 560

    function reset() {
        for (let i = 0; i < fieldColumn.children.length; ++i) {
            if (typeof fieldColumn.children[i].reset === "function")
                fieldColumn.children[i].reset()
        }
    }

    width: parent ? parent.width : implicitWidth
    implicitHeight: fieldColumn.y + fieldColumn.implicitHeight + 6
    visible: available
    radius: Constants.rounded(4)
    color: changed ? Constants.accentTintColor : "transparent"

    Rectangle {
        visible: policy.changed
        width: 3
        height: parent.height
        radius: Constants.rounded(1)
        color: Constants.accentColor
    }

    Label {
        id: nameLabel
        x: 12
        y: policy.stacked ? 6 : 6 + Math.max(0, (firstRowHeight - implicitHeight) / 2)
        readonly property real firstRowHeight: {
            for (let i = 0; i < fieldColumn.children.length; ++i) {
                if (fieldColumn.children[i].available)
                    return Math.min(32, fieldColumn.children[i].height)
            }
            return implicitHeight
        }
        width: policy.stacked ? policy.width - 52 : 150
        text: policy.name
        font.bold: policy.changed
        elide: Text.ElideRight
        color: Constants.strongTextColor
    }

    Flow {
        id: fieldColumn
        readonly property var section: policy.section
        x: policy.stacked ? 12 : 170
        y: policy.stacked ? nameLabel.y + nameLabel.height + 4 : 6
        width: policy.width - x - 40
        spacing: 6
    }

    SidebarIconButton {
        anchors.right: parent.right
        anchors.rightMargin: 6
        y: 6
        visible: policy.changed
        symbol: "reset"
        toolTipText: qsTrId("qos.reset")
        onClicked: policy.reset()
    }
}
