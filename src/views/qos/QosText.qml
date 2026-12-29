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

QosField {
    id: field

    property string placeholder: ""
    readonly property string value: textField.text

    function reset() {
        textField.clear()
    }

    changed: value.length > 0
    stretched: true

    TextField {
        id: textField
        Layout.fillWidth: true
        leftPadding: 10
        placeholderText: field.placeholder
        selectByMouse: true
        Accessible.name: field.placeholder
    }
}
