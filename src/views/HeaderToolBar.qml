/*
 * Copyright(c) 2024 Sven Trittler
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
import QtQuick.Window
import QtQuick.Controls
import QtQuick.Layouts

import org.eclipse.cyclonedds.insight
import "qrc:/src/views/icons"
import "qrc:/src/views/elements"

ToolBar {
    id: headerToolBar
    topPadding: 10 + ((Qt.platform.os === "android" || Qt.platform.os === "ios") ? SafeArea.margins.top : 0)
    bottomPadding: 10
    leftPadding: 10 + ((Qt.platform.os === "android" || Qt.platform.os === "ios") ? SafeArea.margins.left : 0)
    rightPadding: 20 + ((Qt.platform.os === "android" || Qt.platform.os === "ios") ? SafeArea.margins.right : 0)
    property bool isStartupSpinning: true
    readonly property bool mobileToolbar: (Qt.platform.os === "android" || Qt.platform.os === "ios")
    readonly property int headerControlHeight: mobileToolbar ? 44 : 36
    property int startupSpinLoops: 0
    property bool isActivitySpinning: false
    readonly property bool isHeaderSpinning: isStartupSpinning || isActivitySpinning

    function startLogoSpin() {
        startupSpinLoops = 0
        isStartupSpinning = true
        headerLoadingId.currentFrame = 0
    }

    background: Rectangle {
        anchors.fill: parent
        color: Constants.titleBarColor(rootWindow.isDarkMode)
    }

    Connections {
        target: treeModel
        function onDiscover_domains_running_signal(active) {
            headerToolBar.isActivitySpinning = active
        }
    }

    contentItem: RowLayout {
        spacing: 8

        Item {
            Layout.preferredWidth: 30
            Layout.minimumWidth: 30
            Layout.preferredHeight: 30

            Image {
                id: cycloneLogo
                anchors.centerIn: parent
                visible: !isHeaderSpinning
                source: "qrc:/res/images/cyclonedds.png"
                sourceSize.width: 30
                sourceSize.height: 30
            }
            AnimatedImage {
                id: headerLoadingId
                anchors.centerIn: parent
                source: "qrc:/res/images/spinning.gif"
                visible: isHeaderSpinning
                playing: isHeaderSpinning
                paused: !isHeaderSpinning
                sourceSize.height: 42
                sourceSize.width: 42
                height: 42
                width: 42

                onCurrentFrameChanged: {
                    if (headerToolBar.isStartupSpinning
                            && frameCount > 1
                            && currentFrame === frameCount - 1) {
                        headerToolBar.startupSpinLoops++
                        if (headerToolBar.startupSpinLoops >= 2) {
                            headerToolBar.isStartupSpinning = false
                        }
                    }
                }
            }

            MouseArea {
                anchors.fill: parent
                onClicked: headerToolBar.startLogoSpin()
            }
        }

        Label {
            text: rootWindow.title
            color: Constants.theme?.titleBarText ?? palette.windowText
            font.pixelSize: 18
            font.weight: Font.DemiBold
            Layout.alignment: Qt.AlignVCenter
            Layout.fillWidth: headerToolBar.mobileToolbar
            Layout.minimumWidth: 0
            elide: Text.ElideRight
        }
        Item {
            visible: !headerToolBar.mobileToolbar
            Layout.fillWidth: true
        }

        SidebarIconButton {
            id: importReplayButton
            objectName: "importReplayButton"
            // Same look as the problems button next to it.
            Layout.preferredWidth: headerToolBar.mobileToolbar
                                   ? headerToolBar.headerControlHeight
                                   : importReplayLabel.implicitWidth + 42
            Layout.preferredHeight: headerToolBar.headerControlHeight
            Layout.alignment: Qt.AlignVCenter
            enabled: replayTabs.canLoad
            opacity: enabled ? 1 : 0.45
            symbol: ""
            toolTipText: qsTrId("listener.replay.import")
            toolTipSide: "bottom"
            onClicked: rootWindow.openReplayImport()

            background: Rectangle {
                radius: Constants.controlRadius
                color: importReplayButton.hovered
                       ? Constants.controlHoverColor
                       : Constants.controlColor
                border.width: 1
                border.color: importReplayButton.visualFocus
                              ? Constants.accentColor
                              : Constants.designBorderColor(rootWindow.isDarkMode)
                Bevel {
                    sunken: importReplayButton.down
                    shown: !importReplayButton.visualFocus
                }
            }

            NavigationIcon {
                x: headerToolBar.mobileToolbar ? (parent.width - width) / 2 : 10
                anchors.verticalCenter: parent.verticalCenter
                width: 16
                height: 16
                symbol: "import"
                iconColor: importReplayButton.iconColor
            }
            Label {
                id: importReplayLabel
                x: 32
                anchors.verticalCenter: parent.verticalCenter
                visible: !headerToolBar.mobileToolbar
                text: qsTrId("tab.replay")
            }
        }

        Rectangle {
            id: problemsButton
            implicitWidth: problemsContent.implicitWidth + 18
            Layout.minimumHeight: headerToolBar.headerControlHeight
            Layout.preferredHeight: headerToolBar.headerControlHeight
            Layout.maximumHeight: headerToolBar.headerControlHeight
            Layout.alignment: Qt.AlignVCenter
            radius: Constants.controlRadius
            color: rootWindow.problemCount > 0
                   ? problemsMouse.containsMouse
                     ? Constants.problemsHoverColor
                     : Constants.problemsColor
                   : problemsMouse.containsMouse
                     ? Constants.controlHoverColor
                     : Constants.controlColor
            border.width: 1
            border.color: rootWindow.problemCount > 0
                          ? Constants.errorColor
                          : Constants.designBorderColor(rootWindow.isDarkMode)

            Bevel {
                sunken: problemsMouse.pressed
            }

            Behavior on color { ColorAnimation { duration: 100 } }

            RowLayout {
                id: problemsContent
                anchors.centerIn: parent
                spacing: 6

                Item {
                    Layout.preferredWidth: 17
                    Layout.preferredHeight: 17

                    WarningTriangle {
                        anchors.fill: parent
                        visible: rootWindow.problemCount > 0
                        warningColor: Constants.errorColor
                    }

                    Rectangle {
                        anchors.fill: parent
                        visible: rootWindow.problemCount === 0
                        radius: width / 2
                        color: Constants.statusCircleColor
                        border.width: 1
                        border.color: Constants.designBorderColor(rootWindow.isDarkMode)

                        Label {
                            anchors.centerIn: parent
                            text: "✓"
                            color: Constants.checkmarkColor
                            font.bold: true
                            font.pixelSize: 10
                        }
                    }
                }

                Label {
                    text: rootWindow.problemCount > 0
                          ? qsTrId("errors.count").arg(rootWindow.problemCount)
                          : rootWindow.totalProblemCount > 0 ? qsTrId("errors.title") : qsTrId("errors.none")
                    font.bold: rootWindow.problemCount > 0
                }
            }

            MouseArea {
                id: problemsMouse
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: rootWindow.openProblems()
            }
        }

        SidebarActionButton {
            id: menuButton
            // Desktop platforms use the navigation rail.
            visible: IS_MOBILE
            isDarkMode: rootWindow.isDarkMode
            highlighted: menu.visible
            Layout.minimumHeight: headerToolBar.headerControlHeight
            Layout.preferredHeight: headerToolBar.headerControlHeight
            Layout.maximumHeight: headerToolBar.headerControlHeight
            Layout.minimumWidth: headerToolBar.headerControlHeight
            Layout.preferredWidth: headerToolBar.headerControlHeight
            Layout.maximumWidth: headerToolBar.headerControlHeight
            Layout.alignment: Qt.AlignVCenter
            topInset: 0
            bottomInset: 0
            onClicked: menu.open()
            flat: true

            MenuIcon {
                anchors.centerIn: parent
                width: 18
                height: 18
                z: 1
                iconColor: Constants.mutedForegroundColor(rootWindow.isDarkMode)
            }

            Menu {
                id: menu
                y: menuButton.height

                MenuItem {
                    text: qsTrId("general.home")
                    onTriggered: rootWindow.openHome()
                }
                MenuItem {
                    text: qsTrId("general.shapedemo")
                    onTriggered: rootWindow.openShapesDemo()
                }
                MenuItem {
                    text: qsTrId("general.settings")
                    onTriggered: rootWindow.openSettings()
                }
                MenuItem {
                    text: qsTrId("general.configeditor")
                    onTriggered: rootWindow.openConfigEditor()
                }
                MenuItem {
                    text: qsTrId("log.show")
                    onTriggered: rootWindow.openLogs()
                }
                MenuItem {
                    text: qsTrId("general.about")
                    onTriggered: rootWindow.openAbout()
                }
            }
        }
    }
}
