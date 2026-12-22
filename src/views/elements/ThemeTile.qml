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

// One choice of the color themes, with a preview above its name.
AbstractButton {
    id: themeTile

    property bool selected: false
    property var colors: Constants.lightPreview
    // Fills the right half, for a choice that switches between two themes.
    property var secondColors: null

    implicitWidth: 88
    implicitHeight: 68
    hoverEnabled: true
    Accessible.role: Accessible.RadioButton
    Accessible.name: text
    Accessible.checkable: true
    Accessible.checked: selected

    contentItem: Item {
        Rectangle {
            id: frame
            width: parent.width
            height: 50
            radius: Constants.controlRadius
            color: "transparent"
            border.width: themeTile.selected ? 2 : 1
            border.color: themeTile.selected || themeTile.visualFocus || themeTile.hovered
                          ? Constants.accentColor
                          : Constants.designBorderColor(rootWindow.isDarkMode)

            ThemePreview {
                id: firstPreview
                anchors.fill: parent
                anchors.margins: 3
                colors: themeTile.colors
            }
            Item {
                visible: themeTile.secondColors !== null
                anchors.right: firstPreview.right
                anchors.top: firstPreview.top
                anchors.bottom: firstPreview.bottom
                width: firstPreview.width / 2
                clip: true

                ThemePreview {
                    anchors.right: parent.right
                    width: firstPreview.width
                    height: parent.height
                    colors: themeTile.secondColors ?? themeTile.colors
                }
            }
        }
        Label {
            anchors.top: frame.bottom
            anchors.topMargin: 3
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            elide: Text.ElideRight
            text: themeTile.text
            font.pixelSize: Constants.bodyFontSize
            font.bold: themeTile.selected
        }
    }
    HoverHandler {
        cursorShape: Qt.PointingHandCursor
    }
}
