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

import "qrc:/src/views"

// Raised or sunken edge over the border of its parent. Only themes with bevels
// show it; in the others nothing is created.
Loader {
    id: bevel

    property bool sunken: false
    property bool shown: true
    // A tab is open towards its page.
    property bool openBottom: false

    anchors.fill: parent
    active: Constants.bevels && shown

    sourceComponent: Item {
        id: edges

        readonly property color outerTop: bevel.sunken ? Constants.theme.border : Constants.theme.bevelLight
        readonly property color outerBottom: bevel.sunken ? Constants.theme.bevelLight : Constants.theme.bevelDark
        readonly property color innerTop: bevel.sunken ? Constants.theme.bevelDark : "transparent"
        readonly property color innerBottom: bevel.sunken ? "transparent" : Constants.theme.border

        Rectangle {
            x: 1
            y: 1
            width: parent.width - 2
            height: 1
            color: edges.innerTop
        }
        Rectangle {
            x: 1
            y: 1
            width: 1
            height: parent.height - 2
            color: edges.innerTop
        }
        Rectangle {
            visible: !bevel.openBottom
            x: 1
            y: parent.height - 2
            width: parent.width - 2
            height: 1
            color: edges.innerBottom
        }
        Rectangle {
            x: parent.width - 2
            y: 1
            width: 1
            height: parent.height - (bevel.openBottom ? 1 : 2)
            color: edges.innerBottom
        }
        Rectangle {
            width: parent.width
            height: 1
            color: edges.outerTop
        }
        Rectangle {
            width: 1
            height: parent.height
            color: edges.outerTop
        }
        Rectangle {
            visible: !bevel.openBottom
            y: parent.height - 1
            width: parent.width
            height: 1
            color: edges.outerBottom
        }
        Rectangle {
            x: parent.width - 1
            width: 1
            height: parent.height
            color: edges.outerBottom
        }
    }
}
