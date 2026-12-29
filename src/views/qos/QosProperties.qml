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

// List of properties, each with its own key
QosList {
    id: field

    // The names of the roles differ, because key and value are properties of the list.
    function toRow(value) {
        return {propertyKey: value.key, propertyValue: value.value, propagate: value.propagate}
    }
    function toValue(row) {
        return {key: row.propertyKey, value: row.propertyValue, propagate: row.propagate}
    }

    emptyValue: ({key: "", value: "", propagate: false})
    addText: qsTrId("qos.property.add")

    delegate: RowLayout {
        id: row
        required property int index
        required property string propertyKey
        required property string propertyValue
        required property bool propagate

        width: field.width
        spacing: 8

        TextField {
            objectName: "qosPropertyKey"
            Layout.fillWidth: true
            Layout.preferredWidth: 1
            leftPadding: 10
            placeholderText: qsTrId("placeholder.key")
            text: row.propertyKey
            selectByMouse: true
            onTextEdited: field.change(row.index, "propertyKey", text)
        }
        TextField {
            objectName: "qosPropertyValue"
            Layout.fillWidth: true
            Layout.preferredWidth: 1
            leftPadding: 10
            placeholderText: qsTrId("placeholder.value")
            text: row.propertyValue
            selectByMouse: true
            onTextEdited: field.change(row.index, "propertyValue", text)
        }
        CheckBox {
            text: qsTrId("qos.propagate")
            checked: row.propagate
            onToggled: field.change(row.index, "propagate", checked)
        }
        Button {
            text: qsTrId("general.remove")
            onClicked: field.remove(row.index)
        }
    }
}
