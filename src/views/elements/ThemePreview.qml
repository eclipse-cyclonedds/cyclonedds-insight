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

// A tiny picture of the application in the given colors.
Rectangle {
    id: preview

    property var colors: Constants.lightPreview

    color: colors.background

    Rectangle {
        id: header
        width: parent.width
        height: 9
        color: preview.colors.titleBar ?? preview.colors.header

        Rectangle {
            anchors.right: parent.right
            anchors.rightMargin: 4
            anchors.verticalCenter: parent.verticalCenter
            width: 12
            height: 4
            radius: 2
            color: preview.colors.control
        }
    }
    Rectangle {
        id: sidebar
        anchors.top: header.bottom
        anchors.bottom: parent.bottom
        width: 23
        color: preview.colors.sidebar

        Column {
            x: 4
            y: 5
            spacing: 4

            Repeater {
                model: [15, 11, 13]

                Rectangle {
                    required property int index
                    required property int modelData
                    width: modelData
                    height: 2
                    radius: 1
                    color: index === 0 ? preview.colors.accent : preview.colors.border
                }
            }
        }
    }
    Rectangle {
        anchors.left: sidebar.right
        anchors.right: parent.right
        anchors.top: header.bottom
        anchors.bottom: parent.bottom
        anchors.margins: 5
        radius: 3
        color: preview.colors.surface
        border.width: 1
        border.color: preview.colors.border

        Rectangle {
            x: 5
            y: 5
            width: 17
            height: 3
            radius: 1.5
            color: preview.colors.accent
        }
        Rectangle {
            x: 5
            y: 12
            width: parent.width - 14
            height: 2
            radius: 1
            color: preview.colors.border
        }
    }
}
