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

// Duration, which the model holds in nanoseconds. -1 is infinite.
QosField {
    id: field

    property string unit: "s"
    property bool canBeInfinite: true
    // Shown while the duration is infinite, in the unit of the field
    property int suggestion: 0
    readonly property real factor: ({"ms": 1e6, "s": 1e9, "min": 6e10})[unit]
    readonly property bool infinite: value === -1
    property real finiteValue: suggestion * factor

    readonly property int shownValue: Math.min(spinBox.to, Math.round(finiteValue / factor))

    onValueChanged: {
        if (value >= 0)
            finiteValue = value
    }

    SpinBox {
        id: spinBox
        objectName: "qosSpinBox"
        to: 2147483647
        value: field.shownValue
        editable: true
        live: true
        enabled: !field.infinite
        Accessible.name: field.caption
        // Not onValueModified, which is not emitted while the user types.
        onValueChanged: {
            if (value !== field.shownValue)
                field.edit(value * field.factor)
        }
    }
    Label {
        text: field.unit
        color: Constants.dialogSecondaryTextColor
    }
    CheckBox {
        visible: field.canBeInfinite
        checked: field.infinite
        text: qsTrId("infinite")
        onToggled: field.edit(checked ? -1 : field.finiteValue)
    }
}
