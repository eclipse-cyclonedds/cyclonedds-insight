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
    readonly property var steps: replayModel.steps
    readonly property bool hasRecording: replayModel.filePath.length > 0
    readonly property int selectedCount: steps ? steps.selectedCount : 0
    // Row of the step being sent, or -1 when this sequence is not playing.
    readonly property int activeRow: playback.busy && playback.sequence === steps ? playback.position : -1

    readonly property int timeColumnWidth: 84

    function formatOffset(ms) {
        if (ms < 0)
            return "–"
        const seconds = ms / 1000
        const minutes = Math.floor(seconds / 60)
        if (minutes === 0)
            return seconds.toFixed(3) + " s"
        return minutes + ":" + (seconds - minutes * 60).toFixed(3).padStart(6, "0")
    }

    Connections {
        target: replayView.playback
        function onChanged() {
            if (replayView.activeRow >= 0)
                stepList.positionViewAtIndex(replayView.activeRow, ListView.Contain)
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Constants.pageMargin
        spacing: 12

        RowLayout {
            Layout.fillWidth: true
            spacing: 9
            DetailBadge { kind: "replay" }
            Label {
                text: qsTrId("tab.replay")
                font.pixelSize: Constants.pageTitleFontSize
                font.bold: true
            }
            Label {
                Layout.fillWidth: true
                visible: replayView.hasRecording
                text: replayModel.fileName
                elide: Text.ElideMiddle
                color: Constants.secondaryTextColor(rootWindow.isDarkMode)
                ToolTip.visible: fileHover.hovered
                ToolTip.text: replayModel.filePath
                HoverHandler { id: fileHover }
            }
        }

        // Transport: play/stop, sequence, timing and progress.
        Rectangle {
            Layout.fillWidth: true
            visible: replayView.hasRecording
            implicitHeight: transport.implicitHeight + 24
            radius: Constants.cardRadius
            color: Constants.cardBackgroundColor(rootWindow.isDarkMode)
            border.width: 1
            border.color: Constants.designBorderColor(rootWindow.isDarkMode)

            ColumnLayout {
                id: transport
                anchors.fill: parent
                anchors.margins: 12
                spacing: 10

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    Button {
                        objectName: "replayPlayStop"
                        text: replayView.playback.playing ? qsTrId("general.stop") : qsTrId("tester.sequence.play")
                        highlighted: true
                        implicitWidth: Math.max(implicitContentWidth + leftPadding + rightPadding, 96)
                        enabled: replayView.playback.playing
                                 || (!replayModel.playbackBusy && replayView.selectedCount > 0)
                        onClicked: {
                            if (replayView.playback.playing)
                                replayView.playback.stop()
                            else
                                replayModel.play()
                        }
                    }
                    Item { Layout.fillWidth: true }
                    Label {
                        visible: replayModel.sequenceNames.length > 1
                        text: qsTrId("replay.sequence")
                    }
                    ComboBox {
                        objectName: "replaySequence"
                        visible: replayModel.sequenceNames.length > 1
                        Layout.preferredWidth: 180
                        model: replayModel.sequenceNames
                        currentIndex: replayModel.selectedSequence
                        enabled: !replayModel.playbackBusy
                        onActivated: replayModel.selectedSequence = currentIndex
                    }
                    Label { text: qsTrId("replay.timing") }
                    ComboBox {
                        objectName: "replayTiming"
                        model: [qsTrId("tester.sequence.fixed.interval"), qsTrId("replay.timing.recorded")]
                        implicitContentWidthPolicy: ComboBox.WidestText
                        currentIndex: replayModel.useRecordedTiming ? 1 : 0
                        enabled: !replayModel.playbackBusy
                        onActivated: function(index) { replayModel.useRecordedTiming = index === 1 }
                    }
                    TextField {
                        id: intervalInput
                        objectName: "replayInterval"
                        visible: !replayModel.useRecordedTiming
                        Layout.preferredWidth: 72
                        horizontalAlignment: Text.AlignRight
                        text: String(replayModel.interval)
                        Accessible.name: qsTrId("tester.sequence.interval")
                        validator: IntValidator { bottom: 1; top: 60000 }
                        enabled: !replayModel.playbackBusy
                        onEditingFinished: {
                            if (acceptableInput)
                                replayModel.interval = parseInt(text)
                            text = Qt.binding(function() { return String(replayModel.interval) })
                        }
                    }
                    Label {
                        visible: intervalInput.visible
                        text: "ms"
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    Label {
                        objectName: "replayStatus"
                        Layout.maximumWidth: transport.width * 0.5
                        text: replayView.playback.preparing ? qsTrId("tester.sequence.preparing")
                              : replayView.playback.busy && !replayView.playback.playing
                                ? qsTrId("tester.sequence.finishing")
                                : replayView.playback.total > 0
                                  ? qsTrId("tester.sequence.progress").arg(replayView.playback.completed).arg(replayView.playback.total)
                                  : qsTrId("replay.ready").arg(replayView.selectedCount)
                        elide: Text.ElideRight
                        color: Constants.secondaryTextColor(rootWindow.isDarkMode)
                    }
                    ProgressBar {
                        objectName: "replayProgress"
                        Layout.fillWidth: true
                        from: 0
                        to: Math.max(1, replayView.playback.total > 0 ? replayView.playback.total : replayView.selectedCount)
                        value: replayView.playback.completed
                        indeterminate: replayView.playback.preparing
                    }
                }
            }
        }

        // Steps of the selected sequence; unchecked steps are skipped.
        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            visible: replayView.hasRecording
            radius: Constants.cardRadius
            color: Constants.cardBackgroundColor(rootWindow.isDarkMode)
            border.width: 1
            border.color: Constants.designBorderColor(rootWindow.isDarkMode)
            clip: true

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 1
                spacing: 0

                RowLayout {
                    Layout.fillWidth: true
                    Layout.leftMargin: 8
                    Layout.rightMargin: 8
                    Layout.topMargin: 4
                    Layout.bottomMargin: 4
                    spacing: 8
                    CheckBox {
                        objectName: "replaySelectAll"
                        tristate: true
                        Accessible.name: qsTrId("tester.sequence.select.all")
                        enabled: !replayModel.playbackBusy && replayModel.stepCount > 0
                        checkState: replayView.selectedCount === 0 ? Qt.Unchecked
                                    : replayView.selectedCount === replayModel.stepCount ? Qt.Checked
                                    : Qt.PartiallyChecked
                        nextCheckState: function() {
                            return checkState === Qt.Checked ? Qt.Unchecked : Qt.Checked
                        }
                        onClicked: replayView.steps.selectAll(checkState === Qt.Checked)
                    }
                    Label {
                        text: qsTrId("replay.steps")
                        font.bold: true
                    }
                    Label {
                        objectName: "replaySelectedCount"
                        text: qsTrId("tester.sequence.selected.count").arg(replayView.selectedCount).arg(replayModel.stepCount)
                        color: Constants.secondaryTextColor(rootWindow.isDarkMode)
                    }
                    Label {
                        Layout.fillWidth: true
                        text: qsTrId("replay.steps.hint")
                        elide: Text.ElideRight
                        font.pixelSize: Constants.captionFontSize
                        color: Constants.secondaryTextColor(rootWindow.isDarkMode)
                    }
                    Label {
                        Layout.preferredWidth: replayView.timeColumnWidth
                        Layout.rightMargin: stepScrollBar.width
                        horizontalAlignment: Text.AlignRight
                        text: qsTrId("replay.time")
                        font.pixelSize: Constants.captionFontSize
                        color: Constants.secondaryTextColor(rootWindow.isDarkMode)
                    }
                }
                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: 1
                    color: Constants.separatorColor(rootWindow.isDarkMode)
                }

                ListView {
                    id: stepList
                    objectName: "replaySteps"
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    model: replayView.steps
                    boundsBehavior: Flickable.StopAtBounds
                    ScrollBar.vertical: ScrollBar { id: stepScrollBar }

                    delegate: ItemDelegate {
                        id: stepDelegate
                        objectName: "replayStep-" + index
                        required property int index
                        required property string dataItemId
                        required property string operation
                        required property bool stepSelected
                        readonly property bool active: replayView.activeRow === index
                        readonly property bool done: replayView.activeRow > index && stepSelected
                        readonly property color textColor: active ? palette.highlightedText
                                                           : done ? Constants.secondaryTextColor(rootWindow.isDarkMode)
                                                           : palette.text
                        width: ListView.view.width
                        highlighted: active
                        topPadding: 2
                        bottomPadding: 2
                        rightPadding: stepScrollBar.width + 8
                        hoverEnabled: !replayModel.playbackBusy
                        onClicked: {
                            if (!replayModel.playbackBusy)
                                replayView.steps.setSelected(index, !stepSelected)
                        }

                        contentItem: RowLayout {
                            spacing: 8
                            opacity: !stepDelegate.stepSelected ? 0.45 : stepDelegate.done ? 0.6 : 1.0
                            CheckBox {
                                objectName: "replayStepSelected-" + stepDelegate.index
                                checked: stepDelegate.stepSelected
                                enabled: !replayModel.playbackBusy
                                Accessible.name: qsTrId("replay.steps") + " " + (stepDelegate.index + 1)
                                onClicked: replayView.steps.setSelected(stepDelegate.index, checked)
                            }
                            Label {
                                Layout.preferredWidth: stepNumberMetrics.advanceWidth
                                text: stepDelegate.active ? "▶" : String(stepDelegate.index + 1)
                                horizontalAlignment: Text.AlignRight
                                font.features: { "tnum": 1 }
                                color: stepDelegate.textColor
                                TextMetrics { id: stepNumberMetrics; text: String(replayModel.stepCount) + "0" }
                            }
                            Label {
                                Layout.fillWidth: true
                                text: replayModel.getDataItemDisplayName(stepDelegate.dataItemId)
                                elide: Text.ElideRight
                                font.strikeout: !stepDelegate.stepSelected
                                color: stepDelegate.textColor
                            }
                            Label {
                                visible: stepDelegate.operation === "dispose"
                                text: qsTrId("general.dispose")
                                font.pixelSize: Constants.captionFontSize
                                color: stepDelegate.active ? stepDelegate.textColor : Constants.errorColor
                            }
                            Label {
                                Layout.preferredWidth: replayView.timeColumnWidth
                                horizontalAlignment: Text.AlignRight
                                text: replayView.formatOffset(replayModel.stepOffsets[stepDelegate.index] ?? -1)
                                font.features: { "tnum": 1 }
                                color: stepDelegate.active ? stepDelegate.textColor
                                                           : Constants.secondaryTextColor(rootWindow.isDarkMode)
                            }
                        }
                    }
                }
            }
        }

        // Empty state before a recording is loaded.
        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true
            visible: !replayView.hasRecording
            ColumnLayout {
                anchors.centerIn: parent
                width: Math.min(parent.width, 480)
                spacing: 8
                Label {
                    Layout.fillWidth: true
                    text: qsTrId("replay.empty")
                    horizontalAlignment: Text.AlignHCenter
                    font.pixelSize: Constants.pageTitleFontSize
                    font.bold: true
                }
                Label {
                    Layout.fillWidth: true
                    text: qsTrId("replay.hint")
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.WordWrap
                    color: Constants.secondaryTextColor(rootWindow.isDarkMode)
                }
            }
        }
    }
}
