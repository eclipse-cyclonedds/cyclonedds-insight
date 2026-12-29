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

// Selection of one option: {text: shown name, value: value of the option}. The first is the default.
QosField {
    id: field

    property var options: []
    readonly property var value: options[Math.max(0, comboBox.currentIndex)].value

    function reset() {
        comboBox.currentIndex = 0
    }

    changed: comboBox.currentIndex > 0

    ComboBox {
        id: comboBox
        objectName: "qosChoiceBox"
        Layout.preferredWidth: 220
        model: field.options.map(option => option.text)
        Accessible.name: field.caption
    }
}
