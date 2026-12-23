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
import QtQuick.Window
import QtQuick.Controls
import QtQuick.Layouts

import org.eclipse.cyclonedds.insight
import "qrc:/src/views"
import "qrc:/src/views/elements"

// Two endpoints side by side, with whether they match on top.
SecondaryWindow {
    id: compareWindow
    objectName: "endpointCompareWindow"

    readonly property var result: endpointCompareModel.result
    readonly property bool hasResult: result.rows !== undefined
    readonly property var rows: !hasResult ? []
        : result.rows.filter(row => !onlyDifferences.checked || row.differs || row.conflict)
    readonly property color secondaryColor: Constants.secondaryTextColor(rootWindow.isDarkMode)
    readonly property color borderColor: Constants.designBorderColor(rootWindow.isDarkMode)
    readonly property bool blocked: hasResult && result.conflicts.length > 0
    readonly property bool unclear: hasResult && !blocked && result.typeUnclear
    readonly property color verdictColor: blocked ? Constants.errorColor
                                          : unclear ? Constants.warningColor : Constants.successColor
    readonly property int nameWidth: Math.min(210, width * 0.27)

    visible: false
    title: qsTrId("compare.title")
    width: 720
    minimumWidth: mobileWindow ? 0 : 520
    height: 460
    minimumHeight: mobileWindow ? 0 : 380
    color: Constants.mainContentColor(rootWindow.isDarkMode)

    function rowName(name) {
        switch (name) {
        case "domain": return qsTrId("entity.domain")
        case "topic": return "Topic"
        case "type": return qsTrId("listener.reader.type")
        case "typeid": return "Type ID"
        case "vendor": return qsTrId("compare.vendor")
        case "addresses": return qsTrId("entity.addresses")
        case "key": return "GUID"
        }
        return name
    }

    Shortcut {
        sequence: "Escape"
        onActivated: compareWindow.close()
    }

    component EndpointHeading: ColumnLayout {
        id: heading
        required property var endpoint
        Layout.fillWidth: true
        Layout.preferredWidth: 1
        Layout.minimumWidth: 0
        spacing: 2

        Label {
            Layout.fillWidth: true
            text: (heading.endpoint.isWriter ? qsTrId("entity.writer") : qsTrId("entity.reader"))
                  + "  " + heading.endpoint.process
            font.bold: true
            font.pixelSize: 14
            elide: Text.ElideRight
        }
        Label {
            Layout.fillWidth: true
            text: qsTrId("entity.pid.value").arg(heading.endpoint.pid) + "  |  " + heading.endpoint.host
            font.pixelSize: Constants.bodyFontSize
            color: compareWindow.secondaryColor
            elide: Text.ElideRight
        }
    }

    component ValueLabel: Label {
        required property var row
        property string value: ""
        Layout.fillWidth: true
        Layout.preferredWidth: 1
        Layout.minimumWidth: 0
        Layout.alignment: Qt.AlignTop
        text: value.length > 0 ? value : "–"
        wrapMode: Text.Wrap
        font.pixelSize: 12
        font.bold: row.differs || row.conflict
        color: row.conflict ? Constants.errorColor : row.differs ? palette.text : compareWindow.secondaryColor
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Constants.pageMargin
        spacing: 12
        visible: compareWindow.hasResult

        // Two writers or two readers never match, so there is nothing to tell about them.
        Rectangle {
            objectName: "compareVerdict"
            visible: compareWindow.hasResult && compareWindow.result.writerAndReader
            Layout.fillWidth: true
            implicitHeight: verdictText.implicitHeight + 18
            radius: Constants.controlRadius
            color: Qt.alpha(compareWindow.verdictColor, rootWindow.isDarkMode ? 0.22 : 0.09)
            border.width: 1
            border.color: compareWindow.verdictColor

            Label {
                id: verdictText
                objectName: "compareVerdictText"
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                anchors.leftMargin: 12
                anchors.rightMargin: 12
                wrapMode: Text.Wrap
                font.bold: true
                text: compareWindow.blocked
                      ? qsTrId("compare.verdict.blocked")
                        .arg(compareWindow.result.conflicts.map(compareWindow.rowName).join(", "))
                      : compareWindow.unclear ? qsTrId("compare.verdict.unclear")
                                              : qsTrId("compare.verdict.match")
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.leftMargin: 10
            Layout.rightMargin: 18
            spacing: 12

            CheckBox {
                id: onlyDifferences
                objectName: "compareOnlyDifferences"
                Layout.preferredWidth: compareWindow.nameWidth
                Layout.alignment: Qt.AlignTop
                leftPadding: 0
                checked: true
                text: qsTrId("compare.only.differences")
            }
            EndpointHeading {
                endpoint: compareWindow.hasResult ? compareWindow.result.a : ({})
            }
            EndpointHeading {
                endpoint: compareWindow.hasResult ? compareWindow.result.b : ({})
            }
        }

        Card {
            Layout.fillWidth: true
            Layout.fillHeight: true
            radius: Constants.controlRadius

            Label {
                anchors.centerIn: parent
                visible: compareWindow.rows.length === 0
                text: qsTrId("compare.no.differences")
                color: compareWindow.secondaryColor
            }

            ListView {
                objectName: "compareRows"
                anchors.fill: parent
                anchors.margins: 1
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                model: compareWindow.rows
                ScrollBar.vertical: ScrollBar {}

                delegate: Item {
                    id: rowItem
                    required property var modelData
                    width: ListView.view.width
                    height: rowContent.implicitHeight + 14

                    RowLayout {
                        id: rowContent
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.leftMargin: 9
                        anchors.rightMargin: 17
                        spacing: 12

                        Label {
                            objectName: "compareRowName"
                            Layout.preferredWidth: compareWindow.nameWidth
                            Layout.alignment: Qt.AlignTop
                            text: compareWindow.rowName(rowItem.modelData.name)
                            wrapMode: Text.Wrap
                            font.pixelSize: 12
                            color: compareWindow.secondaryColor
                        }
                        ValueLabel {
                            row: rowItem.modelData
                            value: rowItem.modelData.a
                        }
                        ValueLabel {
                            row: rowItem.modelData
                            value: rowItem.modelData.b
                        }
                    }
                    Rectangle {
                        anchors.bottom: parent.bottom
                        width: parent.width
                        height: 1
                        color: compareWindow.borderColor
                    }
                }
            }
        }
    }
}
