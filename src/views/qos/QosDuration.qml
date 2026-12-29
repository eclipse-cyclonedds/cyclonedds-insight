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

// Duration that can also be infinite, which is the value -1.
QosField {
    id: field

    property int defaultValue: 0
    property bool defaultInfinite: false
    property string unit: "s"
    readonly property int value: infiniteCheckBox.checked ? -1 : spinBox.value

    function reset() {
        spinBox.value = defaultValue
        infiniteCheckBox.checked = defaultInfinite
    }

    changed: value !== (defaultInfinite ? -1 : defaultValue)

    SpinBox {
        id: spinBox
        to: 1e9
        value: field.defaultValue
        editable: true
        live: true
        enabled: !infiniteCheckBox.checked
        Accessible.name: field.caption
    }
    Label {
        text: field.unit
        color: Constants.dialogSecondaryTextColor
    }
    CheckBox {
        id: infiniteCheckBox
        checked: field.defaultInfinite
        text: qsTrId("infinite")
    }
}
