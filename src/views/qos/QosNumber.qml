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

// Number. With a minimum of -1, this value stands for unlimited.
QosField {
    id: field

    property int minimum: 0

    SpinBox {
        id: spinBox
        from: field.minimum
        to: 2147483647
        value: field.value ?? 0
        editable: true
        live: true
        // Without group separators, 1.500 could be read as one and a half.
        locale: Qt.locale("C")
        Accessible.name: field.caption
        // Not onValueModified, which is not emitted while the user types.
        onValueChanged: {
            if (field.value !== undefined && value !== field.value)
                field.edit(value)
        }
    }
    Label {
        visible: field.minimum === -1 && field.value === -1
        text: qsTrId("qos.unlimited")
        color: Constants.dialogSecondaryTextColor
    }
}
