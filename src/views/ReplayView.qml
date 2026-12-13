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
import QtQuick.Layouts
import "qrc:/src/views/selection_details"

Rectangle {
    id: replayView
    objectName: "replayView"
    required property var replayModel
    anchors.fill: parent
    color: Constants.mainContentColor(rootWindow.isDarkMode)
    readonly property var playback: replayModel.sequencePlayback
    readonly property bool hasRecording: replayModel.filePath.length > 0

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Constants.pageMargin
        spacing: 16

        RowLayout {
            Layout.fillWidth: true
            spacing: 9
            DetailBadge { kind: "replay" }
            Label {
                text: qsTrId("tab.replay")
                font.pixelSize: Constants.pageTitleFontSize
                font.bold: true
            }
            Item { Layout.fillWidth: true }
            Button {
                objectName: "replayLoad"
                text: qsTrId("replay.load")
                enabled: !replayModel.playbackBusy
                onClicked: rootWindow.openReplayImport()
            }
        }

        Item { Layout.fillHeight: true }

        Rectangle {
            Layout.fillWidth: true
            Layout.maximumWidth: 680
            Layout.alignment: Qt.AlignHCenter
            implicitHeight: controls.implicitHeight + 40
            radius: Constants.cardRadius
            color: Constants.cardBackgroundColor(rootWindow.isDarkMode)
            border.width: 1
            border.color: Constants.designBorderColor(rootWindow.isDarkMode)

            ColumnLayout {
                id: controls
                anchors.fill: parent
                anchors.margins: 20
                spacing: 16

                Label {
                    Layout.fillWidth: true
                    text: replayView.hasRecording ? replayModel.fileName : qsTrId("replay.empty")
                    font.pixelSize: Constants.pageTitleFontSize
                    font.bold: true
                    elide: Text.ElideMiddle
                    ToolTip.visible: fileHover.hovered && replayView.hasRecording
                    ToolTip.text: replayModel.filePath
                    HoverHandler { id: fileHover }
                }
                Label {
                    Layout.fillWidth: true
                    visible: !replayView.hasRecording
                    text: qsTrId("replay.hint")
                    wrapMode: Text.WordWrap
                    color: Constants.secondaryTextColor(rootWindow.isDarkMode)
                }

                RowLayout {
                    Layout.fillWidth: true
                    visible: replayModel.sequenceNames.length > 1
                    Label { text: qsTrId("replay.sequence") }
                    ComboBox {
                        objectName: "replaySequence"
                        Layout.fillWidth: true
                        model: replayModel.sequenceNames
                        currentIndex: replayModel.selectedSequence
                        enabled: !replayModel.playbackBusy
                        onActivated: replayModel.selectedSequence = currentIndex
                    }
                }

                Label {
                    objectName: "replayStatus"
                    Layout.fillWidth: true
                    visible: replayView.hasRecording
                    text: replayView.playback.preparing ? qsTrId("tester.sequence.preparing")
                          : replayView.playback.busy && !replayView.playback.playing
                            ? qsTrId("tester.sequence.finishing")
                            : replayView.playback.total > 0
                              ? qsTrId("tester.sequence.progress").arg(replayView.playback.completed).arg(replayView.playback.total)
                              : qsTrId("replay.ready").arg(replayModel.stepCount)
                    wrapMode: Text.WordWrap
                    color: Constants.secondaryTextColor(rootWindow.isDarkMode)
                }
                ProgressBar {
                    objectName: "replayProgress"
                    Layout.fillWidth: true
                    visible: replayView.hasRecording
                    from: 0
                    to: Math.max(1, replayModel.stepCount)
                    value: replayView.playback.completed
                    indeterminate: replayView.playback.preparing
                }

                RowLayout {
                    Layout.fillWidth: true
                    Label { text: qsTrId("replay.speed") }
                    ComboBox {
                        id: speedSelector
                        objectName: "replaySpeed"
                        model: ["0.25×", "0.5×", "1×", "2×", "4×"]
                        readonly property var speeds: [0.25, 0.5, 1, 2, 4]
                        currentIndex: speeds.indexOf(replayModel.speed)
                        enabled: !replayModel.playbackBusy
                        onActivated: replayModel.speed = speeds[currentIndex]
                    }
                    Item { Layout.fillWidth: true }
                    Button {
                        objectName: "replayPlayStop"
                        text: replayView.playback.playing ? qsTrId("general.stop") : qsTrId("tester.sequence.play")
                        highlighted: true
                        enabled: replayView.playback.playing
                                 || (!replayModel.playbackBusy && replayModel.stepCount > 0)
                        onClicked: {
                            if (replayView.playback.playing)
                                replayView.playback.stop()
                            else
                                replayModel.play()
                        }
                    }
                }
            }
        }

        Item { Layout.fillHeight: true }
    }
}
