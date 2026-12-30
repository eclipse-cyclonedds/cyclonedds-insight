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

import "qrc:/src/views"

// Label with a value below it that can be selected and copied.
ColumnLayout {
    id: labeledValue

    property string label: ""
    property string value: ""

    Layout.fillWidth: true
    Layout.minimumWidth: 0
    // Otherwise a short row in a grid stretches its label.
    Layout.alignment: Qt.AlignTop
    spacing: 2

    Label {
        text: labeledValue.label
        color: Constants.secondaryTextColor(rootWindow.isDarkMode)
    }

    TextEdit {
        Layout.fillWidth: true
        Layout.preferredHeight: contentHeight
        text: labeledValue.value.length > 0 ? labeledValue.value : "-"
        color: Constants.strongTextColor
        readOnly: true
        wrapMode: TextEdit.WrapAnywhere
        selectByMouse: true
        padding: 0
    }
}
