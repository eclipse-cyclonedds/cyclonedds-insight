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

import "qrc:/src/views"
import "qrc:/src/views/selection_details"
import "qrc:/src/views/elements"


SecondaryWindow {
    id: proxyAuthWindow

    title: qsTrId("update.proxy.auth")
    visible: false
    flags: mobileWindow ? Qt.Window : (Qt.Dialog)
    modality: Qt.ApplicationModal
    color: Constants.mainContentColor(rootWindow.isDarkMode)

    property int proxyAuthWidth: 420
    // Fits the texts of every language.
    property int proxyAuthHeight: content.implicitHeight + 2 * content.anchors.margins
    property var resultHandler

    width: proxyAuthWidth
    height: proxyAuthHeight
    minimumWidth: mobileWindow ? 0 : proxyAuthWidth
    minimumHeight: mobileWindow ? 0 : proxyAuthHeight
    maximumWidth: mobileWindow ? 16777215 : proxyAuthWidth
    maximumHeight: mobileWindow ? 16777215 : proxyAuthHeight

    onVisibleChanged: {
        if (visible)
            proxyUsername.forceActiveFocus()
    }

    function closeAndClear() {
        proxyAuthWindow.visible = false
        proxyUsername.text = ""
        proxyPassword.text = ""
    }

    function submit() {
        if (!submitButton.enabled)
            return
        updaterModel.setProxyCredentials(proxyUsername.text, proxyPassword.text)
        closeAndClear()
        resultHandler.showAndCheckForUpdates()
    }

    ColumnLayout {
        id: content
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.margins: 18
        spacing: 14

        RowLayout {
            Layout.fillWidth: true
            spacing: 9

            DetailBadge {
                kind: "update"
            }

            Label {
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                text: qsTrId("update.proxy.required")
                font.pixelSize: Constants.pageTitleFontSize
                font.bold: true
                wrapMode: Text.Wrap
            }
        }

        Card {
            Layout.fillWidth: true
            implicitHeight: fields.implicitHeight + 28
            radius: Constants.rounded(9)

            ColumnLayout {
                id: fields
                anchors.fill: parent
                anchors.margins: 14
                spacing: 10

                TextField {
                    id: proxyUsername
                    objectName: "proxyUsername"
                    placeholderText: qsTrId("update.proxy.username")
                    Accessible.name: placeholderText
                    Layout.fillWidth: true
                    onAccepted: proxyPassword.forceActiveFocus()
                }

                TextField {
                    id: proxyPassword
                    objectName: "proxyPassword"
                    placeholderText: qsTrId("update.proxy.password")
                    Accessible.name: placeholderText
                    echoMode: TextInput.Password
                    Layout.fillWidth: true
                    onAccepted: proxyAuthWindow.submit()
                }

                Label {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    text: qsTrId("update.proxy.memory")
                    wrapMode: Text.Wrap
                    color: Constants.secondaryTextColor(rootWindow.isDarkMode)
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            Item {
                Layout.fillWidth: true
            }

            Button {
                text: qsTrId("general.cancel")
                onClicked: {
                    proxyAuthWindow.closeAndClear()
                    resultHandler.showWithoutUpdate()
                }
            }

            Button {
                id: submitButton
                text: qsTrId("update.proxy.submit")
                highlighted: true
                enabled: proxyUsername.length > 0 && proxyPassword.length > 0
                onClicked: proxyAuthWindow.submit()
            }
        }
    }
}
