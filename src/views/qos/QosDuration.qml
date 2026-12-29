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

// Duration, which the model holds in nanoseconds. -1 is infinite. A copied duration that
// the unit cannot show exactly is shown in a smaller one. The user can select another unit.
QosField {
    id: field

    property string unit: "s"
    property bool canBeInfinite: true
    // Shown while the duration is infinite, in the unit of the field
    property int suggestion: 0
    readonly property var suggested: ({duration: suggestion * factors[unit], unit: unit})
    readonly property var factors: ({"min": 6e10, "s": 1e9, "ms": 1e6, "µs": 1e3, "ns": 1})
    readonly property var units: (unit === "min" ? ["min"] : []).concat("s", "ms", "µs", "ns")
    readonly property bool infinite: value === -1
    // The finite duration and its unit change together.
    property var shown: suggested
    readonly property int shownValue: Math.min(spinBox.to, Math.round(shown.duration / factors[shown.unit]))
    // The unit stays while the user types.
    property bool editing: false

    function editDuration(newValue) {
        editing = true
        edit(newValue)
        editing = false
    }

    function unitFor(duration) {
        const exact = name => duration % factors[name] === 0 && duration / factors[name] <= spinBox.to
        return [unit, "s", "ms", "µs", "ns"].find(exact) ?? unit
    }

    // The number stays, so that the field always shows the exact duration.
    function selectUnit(name) {
        const duration = shownValue * factors[name]
        shown = {duration: duration, unit: name}
        editDuration(duration)
    }

    onValueChanged: {
        shown = value >= 0 ? {duration: value, unit: editing ? shown.unit : unitFor(value)} : suggested
    }

    SpinBox {
        id: spinBox
        objectName: "qosSpinBox"
        to: 2147483647
        value: field.shownValue
        editable: true
        live: true
        // Without group separators, 1.500 could be read as one and a half.
        locale: Qt.locale("C")
        enabled: !field.infinite
        Accessible.name: field.caption
        // Not onValueModified, which is not emitted while the user types.
        onValueChanged: {
            if (value !== field.shownValue)
                field.editDuration(value * field.factors[field.shown.unit])
        }
    }
    ComboBox {
        objectName: "qosUnitBox"
        Layout.preferredWidth: 80
        model: field.units
        currentIndex: field.units.indexOf(field.shown.unit)
        enabled: !field.infinite
        Accessible.name: field.caption
        onActivated: index => field.selectUnit(field.units[index])
    }
    CheckBox {
        visible: field.canBeInfinite
        checked: field.infinite
        text: qsTrId("infinite")
        onToggled: field.editDuration(checked ? -1 : field.shown.duration)
    }
}
