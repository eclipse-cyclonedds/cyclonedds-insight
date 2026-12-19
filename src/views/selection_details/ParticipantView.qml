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
import QtQuick.Effects
import QtQuick.Layouts

import org.eclipse.cyclonedds.insight
import "qrc:/src/views"
import "qrc:/src/views/elements"


Rectangle {
    id: participantViewId
    color: Constants.mainContentColor(rootWindow.isDarkMode)

    property int domainId
    property string participantKey
    property string vendorName
    property string vendorShortName
    property string vendorPicture
    property bool qosLoaded: false
    property bool versionLoaded: false
    property string versionText
    property string protocolVersionText

    readonly property color secondaryTextColor: Constants.secondaryTextColor(rootWindow.isDarkMode)
    readonly property color textColor: rootWindow.isDarkMode ? "#eeeeee" : "#262626"
    readonly property bool hasVendorName: vendorName.length > 0 && vendorName !== "Unknown"

    component DetailRow: ColumnLayout {
        id: detail
        property string label
        property string value
        Layout.fillWidth: true
        Layout.minimumWidth: 0
        spacing: 4

        Label {
            Layout.fillWidth: true
            text: detail.label
            wrapMode: Text.Wrap
            color: participantViewId.secondaryTextColor
        }

        TextEdit {
            Layout.fillWidth: true
            Layout.minimumWidth: 0
            text: detail.value.length > 0 ? detail.value : qsTrId("participant.unknown")
            readOnly: true
            selectByMouse: true
            wrapMode: TextEdit.WrapAnywhere
            color: participantViewId.textColor
        }
    }

    ParticipantDetailsModel {
        id: participantModel
    }

    Component.onCompleted: {
        participantModel.start(domainId, participantKey)
    }

    Connections {
        target: participantModel

        function onUpdateQosSignal(qos) {
            qosTextArea.text = qos.startsWith("Qos:\n")
                    ? qos.substring(5)
                    : qos
            participantViewId.qosLoaded = true
        }

        function onUpdateVendorSignal(shortName, picture) {
            participantViewId.vendorShortName = shortName
            participantViewId.vendorPicture = picture
        }

        function onUpdateVersionInfoSignal(vendorName, version, protocolVersion) {
            if (vendorName.length > 0) {
                participantViewId.vendorName = vendorName
            }
            participantViewId.versionText = version
            participantViewId.protocolVersionText = protocolVersion
            participantViewId.versionLoaded = true
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Constants.pageMargin
        spacing: 14

        RowLayout {
            Layout.fillWidth: true
            spacing: 9

            DetailBadge {
                kind: "participant"
            }

            Label {
                Layout.fillWidth: true
                text: qsTrId("participant.title")
                font.pixelSize: Constants.pageTitleFontSize
                font.bold: true
                elide: Text.ElideRight
            }
        }

        // Vendor block: which implementation the participant runs, and its version
        Rectangle {
            id: vendorCard
            Layout.fillWidth: true
            implicitHeight: vendorRow.implicitHeight + 2 * vendorRow.anchors.margins
            radius: Constants.cardRadius
            color: Constants.cardBackgroundColor(rootWindow.isDarkMode)
            border.width: 1
            border.color: Constants.designBorderColor(rootWindow.isDarkMode)

            RowLayout {
                id: vendorRow
                anchors.fill: parent
                anchors.margins: 14
                spacing: 14

                // Logo of the vendor, its short name if there is no logo
                Rectangle {
                    Layout.alignment: Qt.AlignTop
                    Layout.preferredWidth: 48
                    Layout.preferredHeight: 48
                    radius: Constants.controlRadius + 2
                    // Dark mode: a recessed tile and a slightly brightened logo keep
                    // the (mostly blue) vendor logos readable without a light patch
                    color: rootWindow.isDarkMode
                           ? Constants.darkMainContentBackground
                           : Constants.lightMainContent
                    border.width: rootWindow.isDarkMode ? 0 : 1
                    border.color: Constants.designBorderColor(rootWindow.isDarkMode)

                    Image {
                        id: vendorLogo
                        anchors.fill: parent
                        anchors.margins: 7
                        source: participantViewId.vendorPicture
                        sourceSize.width: 96
                        sourceSize.height: 96
                        fillMode: Image.PreserveAspectFit
                        visible: status === Image.Ready
                        layer.enabled: rootWindow.isDarkMode
                        layer.effect: MultiEffect {
                            brightness: 0.15
                        }
                    }

                    Label {
                        anchors.fill: parent
                        anchors.margins: 4
                        visible: vendorLogo.status !== Image.Ready
                        text: participantViewId.vendorShortName.length > 0
                              ? participantViewId.vendorShortName
                              : "DDS"
                        textFormat: Text.PlainText
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                        fontSizeMode: Text.HorizontalFit
                        minimumPixelSize: 8
                        font.pixelSize: 13
                        font.weight: Font.DemiBold
                        color: Constants.mutedForegroundColor(rootWindow.isDarkMode)
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    Layout.alignment: Qt.AlignVCenter
                    spacing: 5

                    TextEdit {
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0
                        text: participantViewId.hasVendorName
                              ? participantViewId.vendorName
                              : qsTrId("participant.unknown")
                        font.bold: true
                        font.pixelSize: Constants.sectionTitleFontSize + 3
                        readOnly: true
                        selectByMouse: true
                        wrapMode: TextEdit.Wrap
                        color: participantViewId.textColor
                    }

                    // Label beside the value, above it when the window is narrow
                    GridLayout {
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0
                        columns: vendorCard.width < 360 ? 1 : 2
                        columnSpacing: 8
                        rowSpacing: 4

                        Label {
                            Layout.alignment: Qt.AlignTop
                            text: qsTrId("participant.version")
                            color: participantViewId.secondaryTextColor
                        }

                        TextEdit {
                            Layout.fillWidth: true
                            Layout.minimumWidth: 0
                            text: !participantViewId.versionLoaded
                                  ? qsTrId("participant.loading")
                                  : participantViewId.versionText.length > 0
                                    ? participantViewId.versionText
                                    : qsTrId("participant.unknown")
                            readOnly: true
                            selectByMouse: true
                            wrapMode: TextEdit.WrapAnywhere
                            color: participantViewId.versionText.length > 0
                                   ? participantViewId.textColor
                                   : participantViewId.secondaryTextColor
                        }

                        Label {
                            Layout.alignment: Qt.AlignTop
                            text: qsTrId("participant.rtps_version")
                            color: participantViewId.secondaryTextColor
                        }

                        TextEdit {
                            Layout.fillWidth: true
                            Layout.minimumWidth: 0
                            text: !participantViewId.versionLoaded
                                  ? qsTrId("participant.loading")
                                  : participantViewId.protocolVersionText.length > 0
                                    ? participantViewId.protocolVersionText
                                    : qsTrId("participant.unknown")
                            readOnly: true
                            selectByMouse: true
                            wrapMode: TextEdit.WrapAnywhere
                            color: participantViewId.protocolVersionText.length > 0
                                   ? participantViewId.textColor
                                   : participantViewId.secondaryTextColor
                        }
                    }
                }
            }
        }

        DetailGroup {
            Layout.fillWidth: true
            title: qsTrId("tab.details")

            GridLayout {
                anchors.fill: parent
                columns: width < 450 ? 1 : 2
                columnSpacing: 18
                rowSpacing: 12

                DetailRow {
                    Layout.preferredWidth: 1
                    label: qsTrId("participant.domain")
                    value: String(participantViewId.domainId)
                }

                DetailRow {
                    Layout.preferredWidth: 3
                    label: qsTrId("participant.key")
                    value: participantViewId.participantKey
                }
            }
        }

        DetailGroup {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 140
            title: qsTrId("participant.qos")

            Item {
                anchors.fill: parent

                Label {
                    anchors.centerIn: parent
                    visible: !participantViewId.qosLoaded
                    text: qsTrId("participant.loading")
                    color: participantViewId.secondaryTextColor
                }

                // A Flickable with an overlay scroll bar: the text width does not
                // depend on whether the scroll bar is shown, which avoids the
                // binding loop a ScrollView has with wrapped text
                Flickable {
                    id: qosFlickable
                    anchors.fill: parent
                    visible: participantViewId.qosLoaded
                    clip: true
                    contentWidth: width
                    contentHeight: qosTextArea.implicitHeight
                    boundsBehavior: Flickable.StopAtBounds
                    ScrollBar.vertical: ScrollBar {
                        policy: ScrollBar.AsNeeded
                    }

                    TextEdit {
                        id: qosTextArea
                        width: qosFlickable.width - 12
                        text: ""
                        readOnly: true
                        selectByMouse: true
                        wrapMode: TextEdit.Wrap
                        padding: 0
                        color: rootWindow.isDarkMode
                               ? "#e0e0e0"
                               : "#303030"
                    }
                }
            }
        }
    }
}
