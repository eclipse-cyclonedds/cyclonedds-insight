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

import QtCore
import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Basic as Basic
import QtQuick.Layouts

import org.eclipse.cyclonedds.insight
import "qrc:/src/views/elements"
import "qrc:/src/views/icons"
import "qrc:/src/views/selection_details"

// Main navigation between the pages of the application.
Rectangle {
    id: navigationRail

    // Index of the page shown in the main StackLayout.
    property int currentPage: 1

    readonly property bool expanded: navigationSettings.expanded

    implicitWidth: expanded ? 220 : 52
    color: Constants.headerBackgroundColor(rootWindow.isDarkMode)

    Behavior on implicitWidth {
        NumberAnimation {
            duration: 140
            easing.type: Easing.OutCubic
        }
    }

    Settings {
        id: navigationSettings
        category: "navigation"
        property bool expanded: false
    }

    // Shows only the icon, or the icon with its label while the rail is expanded.
    component RailButton: SidebarIconButton {
        id: railButton
        property bool selected: false
        property string label: ""
        // Same icon as in the header of the page.
        property string kind: ""

        Layout.fillWidth: true
        Layout.leftMargin: 6
        Layout.rightMargin: 6
        Layout.preferredHeight: 40
        symbol: ""
        toolTipText: navigationRail.expanded ? "" : label
        toolTipSide: "right"
        Accessible.name: label
        onActiveFocusChanged: if (visualFocus) railScroll.reveal(railButton)
        iconColor: selected
                   ? (rootWindow.isDarkMode ? "#ffffff" : Constants.accentColor)
                   : Constants.mutedForegroundColor(rootWindow.isDarkMode)

        Rectangle {
            anchors.fill: parent
            z: -1
            visible: railButton.selected
            radius: Constants.controlRadius
            color: Constants.accentColor
            opacity: rootWindow.isDarkMode ? 0.45 : 0.12
        }
        Rectangle {
            x: -6
            anchors.verticalCenter: parent.verticalCenter
            visible: railButton.selected
            width: 3
            height: 22
            radius: 1.5
            color: Constants.accentColor
        }
        DetailBadge {
            x: 8
            anchors.verticalCenter: parent.verticalCenter
            visible: railButton.kind.length > 0
            kind: railButton.kind
            color: "transparent"
            iconColor: railButton.iconColor
            iconScale: ["settings", "about"].includes(railButton.kind) ? 1.3 : 1.15
        }
        Label {
            anchors.left: parent.left
            anchors.leftMargin: 42
            anchors.right: parent.right
            anchors.rightMargin: 8
            anchors.verticalCenter: parent.verticalCenter
            visible: navigationRail.expanded
            text: railButton.label
            elide: Text.ElideRight
            color: railButton.iconColor
            font.bold: railButton.selected
        }
    }

    Flickable {
        id: railScroll
        objectName: "navigationScroll"
        anchors.fill: parent
        clip: true
        contentHeight: buttons.height + 14
        flickableDirection: Flickable.VerticalFlick
        boundsBehavior: Flickable.StopAtBounds
        // Slim enough to leave the icons uncovered on every platform style.
        ScrollBar.vertical: Basic.ScrollBar {
            id: railScrollBar
            width: 5
            padding: 1
            visible: railScroll.contentHeight > railScroll.height
            contentItem: Rectangle {
                radius: width / 2
                color: Constants.mutedForegroundColor(rootWindow.isDarkMode)
                opacity: railScrollBar.pressed || railScrollBar.hovered ? 0.8 : 0.4
            }
        }

        // Keep the button reached with the keyboard visible.
        function reveal(button) {
            const top = buttons.y + button.y
            contentY = Math.max(0, Math.min(top, Math.max(contentY, top + button.height - height)))
        }

        ColumnLayout {
            id: buttons
            y: 6
            width: railScroll.width
            // Fill the rail so the lower buttons stay at the bottom while there is room.
            height: Math.max(implicitHeight, railScroll.height - 14)
            spacing: 4

            RailButton {
                objectName: "navigationHome"
                kind: "home"
                label: qsTrId("general.home")
                selected: navigationRail.currentPage === 1
                onClicked: rootWindow.openHome()
            }
            RailButton {
                objectName: "navigationShapes"
                kind: "shapes"
                label: qsTrId("general.shapedemo")
                selected: navigationRail.currentPage === 3
                onClicked: rootWindow.openShapesDemo()
            }
            RailButton {
                objectName: "navigationConfig"
                kind: "configuration"
                label: qsTrId("general.configeditor")
                selected: navigationRail.currentPage === 2
                onClicked: rootWindow.openConfigEditor()
            }
            RailButton {
                objectName: "navigationLogs"
                kind: "log"
                label: qsTrId("log.application")
                selected: navigationRail.currentPage === 5
                onClicked: rootWindow.openLogs()
            }

            Item {
                Layout.fillHeight: true
            }

            RailButton {
                objectName: "navigationSettings"
                kind: "settings"
                label: qsTrId("general.settings")
                selected: navigationRail.currentPage === 0
                onClicked: rootWindow.openSettings()
            }
            RailButton {
                id: helpButton
                objectName: "navigationHelp"
                kind: "about"
                label: qsTrId("general.help")
                selected: navigationRail.currentPage === 4
                highlighted: helpMenu.visible
                onClicked: helpMenu.open()

                Menu {
                    id: helpMenu
                    x: helpButton.width + 4
                    y: helpButton.height - height

                    MenuItem {
                        text: qsTrId("general.checkupdates")
                        onTriggered: checkForUpdatesWindow.showAndCheckForUpdates()
                    }
                    MenuItem {
                        text: qsTrId("general.about")
                        onTriggered: rootWindow.openAbout()
                    }
                }
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.leftMargin: 10
                Layout.rightMargin: 10
                Layout.preferredHeight: 1
                color: Constants.separatorColor(rootWindow.isDarkMode)
            }

            RailButton {
                objectName: "navigationExpand"
                label: navigationRail.expanded ? qsTrId("navigation.collapse") : qsTrId("navigation.expand")
                onClicked: navigationSettings.expanded = !navigationSettings.expanded

                NavigationIcon {
                    x: 11
                    anchors.verticalCenter: parent.verticalCenter
                    symbol: navigationRail.expanded ? "collapse" : "expand"
                    iconColor: Constants.mutedForegroundColor(rootWindow.isDarkMode)
                }
            }
        }
    }

    Rectangle {
        anchors.right: parent.right
        width: 1
        height: parent.height
        color: Constants.designBorderColor(rootWindow.isDarkMode)
    }
}
