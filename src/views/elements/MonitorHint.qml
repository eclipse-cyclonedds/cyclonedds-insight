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

// Explains which endpoints report the values of the statistics and the speeds.
RowLayout {
    spacing: 4

    DetailBadge {
        Layout.alignment: Qt.AlignTop
        Layout.preferredWidth: 18
        Layout.preferredHeight: 18
        kind: "about"
        color: "transparent"
        iconScale: 0.95
        iconColor: hintLabel.color
    }
    Label {
        id: hintLabel
        Layout.fillWidth: true
        Layout.minimumWidth: 0
        text: qsTrId("statistic.monitor.usage.hint")
        wrapMode: Text.Wrap
        color: Constants.secondaryTextColor(rootWindow.isDarkMode)
    }
}
