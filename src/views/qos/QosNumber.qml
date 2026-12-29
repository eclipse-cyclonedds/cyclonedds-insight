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

// Number with an optional unit. A minimum of -1 stands for unlimited.
QosField {
    id: field

    property int defaultValue: 0
    property int minimum: 0
    property string unit: ""
    readonly property int value: spinBox.value

    function reset() {
        spinBox.value = defaultValue
    }

    changed: value !== defaultValue

    SpinBox {
        id: spinBox
        from: field.minimum
        to: 1e9
        value: field.defaultValue
        editable: true
        live: true
        Accessible.name: field.caption
    }
    Label {
        visible: text.length > 0
        text: field.value < 0 ? qsTrId("qos.unlimited") : field.unit
        color: Constants.dialogSecondaryTextColor
    }
}
