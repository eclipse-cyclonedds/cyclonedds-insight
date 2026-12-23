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

// Switch between a few options, with a highlight that slides to the selected one.
// The user of the control sets currentIndex when an option is activated.
Rectangle {
    id: segmentedControl

    property var options: []
    // Longer names for assistive technologies where the options are abbreviated.
    property var descriptions: options
    property int currentIndex: 0
    // Optional icon in front of the text. It needs the properties index and iconColor.
    property Component icon: null
    signal activated(int index)

    readonly property real segmentWidth: (width - 2 - 2 * options.length) / options.length

    implicitHeight: 30
    radius: Constants.rounded(5)
    color: Constants.segmentTrackColor
    border.width: 1
    border.color: Constants.segmentBorderColor

    Bevel {
        sunken: true
    }

    Rectangle {
        x: 2 + segmentedControl.currentIndex * (width + 2)
        y: 2
        width: segmentedControl.segmentWidth
        height: segmentedControl.height - 4
        radius: Constants.rounded(3)
        color: Constants.segmentSelectedColor
        border.width: 1
        border.color: Constants.segmentSelectedBorderColor

        Bevel {}

        Behavior on x {
            NumberAnimation {
                duration: 140
                easing.type: Easing.OutCubic
            }
        }
    }

    Row {
        anchors.fill: parent
        anchors.margins: 2
        spacing: 2

        Repeater {
            model: segmentedControl.options

            Basic.AbstractButton {
                id: option

                required property int index
                required property string modelData
                readonly property bool selected: segmentedControl.currentIndex === index

                width: segmentedControl.segmentWidth
                height: parent.height
                text: modelData
                hoverEnabled: true
                Accessible.role: Accessible.RadioButton
                Accessible.name: segmentedControl.descriptions[index] ?? modelData
                Accessible.checkable: true
                Accessible.checked: selected
                onClicked: segmentedControl.activated(index)

                background: Rectangle {
                    radius: Constants.rounded(3)
                    color: !option.selected && option.hovered ? Constants.segmentHoverColor : "transparent"
                    border.width: option.visualFocus ? 1 : 0
                    border.color: Constants.accentColor
                }
                contentItem: Item {
                    Loader {
                        id: iconLoader
                        x: 6
                        anchors.verticalCenter: parent.verticalCenter
                        sourceComponent: segmentedControl.icon
                        onLoaded: {
                            item.index = option.index
                            item.iconColor = Qt.binding(() => optionLabel.color)
                        }
                    }
                    Label {
                        id: optionLabel
                        anchors.left: iconLoader.item ? iconLoader.right : parent.left
                        anchors.right: parent.right
                        anchors.leftMargin: iconLoader.item ? 5 : 6
                        anchors.rightMargin: 6
                        anchors.verticalCenter: parent.verticalCenter
                        horizontalAlignment: iconLoader.item ? Text.AlignLeft : Text.AlignHCenter
                        elide: Text.ElideRight
                        text: option.text
                        color: Constants.segmentTextColor
                    }
                }
                HoverHandler {
                    cursorShape: Qt.PointingHandCursor
                }
                ThemedToolTip {
                    visible: option.hovered && optionLabel.truncated
                    delay: 400
                    text: option.text
                }
            }
        }
    }
}
