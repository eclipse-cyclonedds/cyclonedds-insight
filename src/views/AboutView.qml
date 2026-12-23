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
import QtQuick.Controls
import QtQuick.Layouts

import org.eclipse.cyclonedds.insight
import "qrc:/src/views/selection_details"
import "qrc:/src/views/elements"
import "qrc:/src/views/icons"

Rectangle {
    id: aboutView

    readonly property color secondaryTextColor: Constants.secondaryTextColor(rootWindow.isDarkMode)
    property var viewHost: null

    color: Constants.mainContentColor(rootWindow.isDarkMode)

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 18
        spacing: 14

        RowLayout {
            Layout.fillWidth: true
            spacing: 9

            DetailBadge {
                kind: "about"
            }
            Label {
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                font.bold: true
                font.pixelSize: Constants.pageTitleFontSize
                text: qsTrId("general.about.short")
                wrapMode: Text.WordWrap
            }
            DetachViewButton {
                viewHost: aboutView.viewHost
                visible: viewHost !== null
            }
        }
        ScrollView {
            id: aboutScroll

            Layout.fillHeight: true
            Layout.fillWidth: true
            Layout.minimumHeight: 0
            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
            ScrollBar.vertical.policy: ScrollBar.AsNeeded
            clip: true
            contentWidth: availableWidth
            objectName: "aboutScroll"

            ColumnLayout {
                spacing: 20
                // Leave room so values do not run into the scroll bar.
                width: aboutScroll.availableWidth - 16

                GridLayout {
                    id: aboutDetails

                    Layout.fillWidth: true
                    columnSpacing: 28
                    columns: aboutScroll.availableWidth >= 540 ? 2 : 1
                    rowSpacing: 16

                    Item {
                        Layout.alignment: Qt.AlignHCenter | Qt.AlignTop
                        Layout.preferredHeight: aboutDetails.columns === 2 ? 150 : 100
                        Layout.preferredWidth: aboutDetails.columns === 2 ? 175 : 100

                        Image {
                            anchors.centerIn: parent
                            fillMode: Image.PreserveAspectFit
                            height: width
                            source: "qrc:/res/images/cyclonedds.png"
                            width: aboutDetails.columns === 2 ? 138 : 90
                        }
                    }
                    ColumnLayout {
                        Layout.alignment: Qt.AlignTop
                        Layout.fillWidth: true
                        spacing: 5

                        Label {
                            color: aboutView.secondaryTextColor
                            text: "Eclipse Cyclone DDS™"
                        }
                        Label {
                            Layout.fillWidth: true
                            Layout.minimumWidth: 0
                            font.bold: true
                            font.pixelSize: Constants.pageTitleFontSize
                            text: "CycloneDDS Insight"
                            wrapMode: Text.WordWrap
                        }
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 5

                            Label {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0
                                color: aboutView.secondaryTextColor
                                font.pixelSize: 15
                                text: qsTrId("about.version").arg(CYCLONEDDS_INSIGHT_VERSION)
                                wrapMode: Text.WrapAnywhere
                            }
                            Label {
                                color: aboutView.secondaryTextColor
                                font.pixelSize: 15
                                font.underline: true
                                text: "(" + CYCLONEDDS_INSIGHT_GIT_HASH_SHORT + ")"

                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor

                                    onClicked: Qt.openUrlExternally("https://github.com/eclipse-cyclonedds/cyclonedds-insight/commit/" + CYCLONEDDS_INSIGHT_GIT_HASH)
                                }
                            }
                        }
                        Rectangle {
                            Layout.fillWidth: true
                            border.color: Constants.designBorderColor(rootWindow.isDarkMode)
                            border.width: 1
                            color: Constants.aboutBoxColor
                            implicitHeight: branchLayout.implicitHeight + 8
                            radius: Constants.controlRadius

                            Bevel {}

                            RowLayout {
                                id: branchLayout

                                anchors.left: parent.left
                                anchors.margins: 4
                                anchors.right: parent.right
                                anchors.top: parent.top
                                spacing: 5

                                Label {
                                    color: aboutView.secondaryTextColor
                                    font.pixelSize: Constants.captionFontSize
                                    text: qsTrId("about.branch")
                                }
                                Label {
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0
                                    color: aboutView.secondaryTextColor
                                    font.bold: true
                                    font.pixelSize: Constants.captionFontSize
                                    text: CYCLONEDDS_INSIGHT_GIT_BRANCH.replace("refs/heads/", "")
                                    wrapMode: Text.WrapAnywhere
                                }
                            }
                        }
                        Item {
                            Layout.preferredHeight: 8
                        }
                        VersionRow {
                            label: qsTrId("about.based.on.python")
                            url: "https://github.com/eclipse-cyclonedds/cyclonedds-python/commit/" + CYCLONEDDS_PYTHON_GIT_HASH
                            value: CYCLONEDDS_PYTHON_GIT_HASH_SHORT
                        }
                        VersionRow {
                            label: qsTrId("about.based.on.cyclonedds")
                            url: "https://github.com/eclipse-cyclonedds/cyclonedds/commit/" + CYCLONEDDS_GIT_HASH
                            value: CYCLONEDDS_GIT_HASH_SHORT
                        }
                        VersionRow {
                            label: qsTrId("about.build.date")
                            value: CYCLONEDDS_INSIGHT_BUILD_DATE
                        }
                        VersionRow {
                            label: qsTrId("about.qt.runtime")
                            value: QT_VERSION
                        }
                        VersionRow {
                            label: qsTrId("about.python.runtime")
                            value: PYTHON_VERSION
                        }
                        Rectangle {
                            Layout.fillWidth: true
                            Layout.topMargin: 12
                            Layout.bottomMargin: 4
                            implicitHeight: contributorsLabel.implicitHeight + 16
                            radius: Constants.controlRadius
                            color: Qt.rgba(Constants.accentColor.r, Constants.accentColor.g,
                                           Constants.accentColor.b, rootWindow.isDarkMode ? 0.18 : 0.07)
                            border.width: 1
                            border.color: Qt.rgba(Constants.accentColor.r, Constants.accentColor.g,
                                                  Constants.accentColor.b, rootWindow.isDarkMode ? 0.45 : 0.25)

                            Label {
                                id: contributorsLabel

                                anchors.left: parent.left
                                anchors.right: parent.right
                                anchors.verticalCenter: parent.verticalCenter
                                anchors.leftMargin: 10
                                anchors.rightMargin: 10
                                text: qsTrId("about.contributors")
                                wrapMode: Text.Wrap
                            }
                        }
                        InfoSection {
                            Layout.topMargin: 12
                            title: qsTrId("about.section.os")

                            VersionRow {
                                label: qsTrId("about.os.name")
                                value: SYSTEM_INFO.osName
                            }
                            VersionRow {
                                label: qsTrId("about.os.type")
                                value: SYSTEM_INFO.osType
                            }
                            VersionRow {
                                label: qsTrId("about.os.version")
                                value: SYSTEM_INFO.osVersion
                            }
                            VersionRow {
                                label: qsTrId("about.os.kernel")
                                value: SYSTEM_INFO.kernelType
                            }
                            VersionRow {
                                label: qsTrId("about.os.kernel.version")
                                value: SYSTEM_INFO.kernelVersion
                            }
                        }
                        InfoSection {
                            Layout.topMargin: 12
                            title: qsTrId("about.section.hardware")

                            VersionRow {
                                label: qsTrId("about.hw.cpu.architecture")
                                value: SYSTEM_INFO.cpuArchitecture
                            }
                            VersionRow {
                                label: qsTrId("about.hw.app.architecture")
                                value: SYSTEM_INFO.appArchitecture
                            }
                        }
                    }
                }
            }
        }
    }

    // A titled group of rows, collapsed until its title is clicked.
    component InfoSection: ColumnLayout {
        id: infoSection

        property string title: ""
        property bool expanded: false
        default property alias rows: sectionRows.data

        Layout.fillWidth: true
        spacing: 5

        RowLayout {
            spacing: 4

            ChevronIcon {
                width: 14
                height: 14
                direction: infoSection.expanded ? "down" : "right"
                iconColor: aboutView.secondaryTextColor
            }
            Label {
                font.bold: true
                font.pixelSize: Constants.sectionTitleFontSize
                text: infoSection.title
            }

            TapHandler {
                onTapped: infoSection.expanded = !infoSection.expanded
            }
            HoverHandler {
                cursorShape: Qt.PointingHandCursor
            }
        }
        ColumnLayout {
            id: sectionRows

            Layout.fillWidth: true
            Layout.leftMargin: 18
            spacing: 5
            visible: infoSection.expanded
        }
    }

    component VersionRow: RowLayout {
        id: versionRow

        property string label: ""
        property string url: ""
        property string value: ""

        Layout.fillWidth: true
        spacing: 6

        Label {
            Layout.fillWidth: true
            Layout.minimumWidth: 0
            color: aboutView.secondaryTextColor
            text: versionRow.label
            wrapMode: Text.WordWrap
        }
        Label {
            color: aboutView.secondaryTextColor
            font.underline: versionRow.url.length > 0
            text: versionRow.value

            MouseArea {
                anchors.fill: parent
                cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                enabled: versionRow.url.length > 0

                onClicked: Qt.openUrlExternally(versionRow.url)
            }
        }
    }
}
