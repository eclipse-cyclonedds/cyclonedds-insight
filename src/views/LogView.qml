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
import "qrc:/src/views/selection_details"
import "qrc:/src/views/elements"

Rectangle {
    id: logView
    objectName: "logView"

    property bool autoScrollEnabled: true
    readonly property color borderColor: Constants.designBorderColor(rootWindow.isDarkMode)
    property string logCache: ""
    // Everything that is kept, also the lines that the search hides.
    property string logText: ""
    property string searchText: ""
    property string logLevel: "INFO"
    readonly property var logLevels: ["CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG", "TRACE"]
    property int maxLength: 10000
    property int removeLength: 2500
    property var viewHost: null

    function addLog(text) {
        logText += (logText.length > 0 ? "\n" : "") + text;
        const shown = matchingLines(text);
        if (searchText.length === 0 || shown.length > 0) {
            logTextArea.append(shown);
        }
        if (logText.length >= maxLength) {
            const notice = "Previous output was removed.\n";
            logText = notice + logText.slice(removeLength);
            if (searchText.length > 0) {
                logTextArea.text = matchingLines(logText);
            } else {
                // Keeps the selection, in contrast to a new text.
                logTextArea.remove(0, removeLength);
                logTextArea.insert(0, notice);
            }
        }
    }
    function matchingLines(text) {
        if (searchText.length === 0) {
            return text;
        }
        const wanted = searchText.toLowerCase();
        return text.split("\n").filter(line => line.toLowerCase().includes(wanted)).join("\n");
    }
    function search(text) {
        searchText = text;
        logTextArea.text = matchingLines(logText);
        Qt.callLater(scrollToEnd);
    }
    function logClear() {
        logTextArea.text = "";
        logText = "";
        logCache = "";
    }
    function scrollToEnd() {
        logTextArea.cursorPosition = logTextArea.length;
        logScrollView.contentItem.contentY = Math.max(0, logTextArea.contentHeight - logScrollView.availableHeight);
    }
    function setAutoScroll(enabled) {
        autoScrollEnabled = enabled;
        if (enabled) {
            if (logCache.length > 0) {
                addLog(logCache.slice(0, -1));
            }
            logCache = "";
            Qt.callLater(scrollToEnd);
        }
    }

    color: Constants.mainContentColor(rootWindow.isDarkMode)

    Component.onCompleted: loggerConfig.requestCurrentLogLevel()

    Connections {
        function onLogLevelChanged(logLevel) {
            logView.logLevel = logLevel;
        }
        function onLogMessage(out) {
            if (logView.autoScrollEnabled) {
                logView.addLog(out);
            } else {
                logView.logCache += out + "\n";
            }
        }

        target: loggerConfig
    }
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Constants.pageMargin
        spacing: 12

        RowLayout {
            Layout.fillWidth: true
            Layout.preferredHeight: 30
            spacing: 9

            DetailBadge {
                kind: "log"
            }
            Label {
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                elide: Text.ElideRight
                font.bold: true
                font.pixelSize: Constants.pageTitleFontSize
                text: qsTrId("log.application")
            }
            Item {
                Layout.fillWidth: true
            }
            Rectangle {
                Layout.preferredHeight: 8
                Layout.preferredWidth: 8
                color: logView.autoScrollEnabled ? Constants.successColor : Constants.warningColor
                radius: 4
            }
            Label {
                font.bold: true
                text: logView.autoScrollEnabled ? qsTrId("status.live") : qsTrId("status.paused")
            }
            DetachViewButton {
                viewHost: logView.viewHost
                visible: viewHost !== null
            }
        }
        RowLayout {
            Layout.fillWidth: true
            spacing: 9

            SidebarSearchField {
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                objectName: "logSearch"
                placeholderText: qsTrId("sidebar.search.enter")
                showToolTips: false

                onSearchChanged: text => logView.search(text)
            }
            HeaderButton {
                id: logLevelButton

                dropDown: true
                objectName: "logLevel"
                text: logView.width < 580 ? logView.logLevel : qsTrId("log.level").arg(logView.logLevel)

                onClicked: logLevelMenu.open()

                OptionMenu {
                    id: logLevelMenu

                    options: logView.logLevels
                    selectedIndex: logView.logLevels.indexOf(logView.logLevel)
                    y: logLevelButton.height + 4

                    onSelected: index => loggerConfig.setGlobalLogLevel(logView.logLevels[index])
                }
            }
            HeaderButton {
                iconOnly: logView.width < 580
                objectName: "logPause"
                symbol: logView.autoScrollEnabled ? "pause" : "play"
                text: logView.autoScrollEnabled ? qsTrId("general.pause") : qsTrId("general.resume")

                onClicked: logView.setAutoScroll(!logView.autoScrollEnabled)
            }
            HeaderButton {
                iconOnly: logView.width < 580
                objectName: "logClear"
                symbol: "delete"
                text: qsTrId("general.clear")

                onClicked: logView.logClear()
            }
        }
        Card {
            Layout.fillHeight: true
            Layout.fillWidth: true
            border.color: logView.autoScrollEnabled ? logView.borderColor : Constants.warningColor
            clip: true

            EmptyState {
                kind: "log"
                objectName: "logHint"
                text: logView.logText.length > 0 ? qsTrId("general.no.matches") : qsTrId("log.empty")
                visible: logTextArea.length === 0
            }
            ScrollView {
                id: logScrollView

                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                ScrollBar.vertical.policy: ScrollBar.AsNeeded
                anchors.fill: parent
                anchors.margins: 8
                contentWidth: availableWidth

                TextEdit {
                    id: logTextArea

                    color: Constants.logTextColor
                    objectName: "logTextArea"
                    padding: 4
                    readOnly: true
                    selectByKeyboard: true
                    selectByMouse: true
                    selectedTextColor: Constants.textOnAccentColor
                    selectionColor: Constants.accentColor
                    tabStopDistance: 40
                    width: logScrollView.availableWidth
                    wrapMode: TextEdit.Wrap

                    onContentHeightChanged: {
                        if (logView.autoScrollEnabled) {
                            Qt.callLater(logView.scrollToEnd);
                        }
                    }

                    TapHandler {
                        onTapped: logView.setAutoScroll(false)
                    }
                }
            }
        }
    }
}
