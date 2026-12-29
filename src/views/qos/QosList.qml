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

// Value that is a list with any number of entries. The types based on it have the row
// of an entry as delegate and convert the entries.
Column {
    id: field

    property string key: ""
    property string addText: ""
    property var emptyValue: ""
    property alias delegate: repeater.delegate
    readonly property bool available: true
    readonly property var section: parent ? parent.section : null
    readonly property var value: section?.values[key] ?? []
    readonly property bool changed: value.length > 0
    // The rows stay while the user types, so that the text field keeps the focus.
    property bool editing: false

    // Between a value of the list and the roles of its row
    function toRow(value) { return value }
    function toValue(row) { return row }

    function edit() {
        const values = []
        for (let i = 0; i < rows.count; ++i)
            values.push(toValue(rows.get(i)))
        editing = true
        section.values[key] = values
        editing = false
    }

    function change(index, role, newValue) {
        rows.setProperty(index, role, newValue)
        edit()
    }

    function remove(index) {
        rows.remove(index)
        edit()
    }

    function reset() {
        rows.clear()
        edit()
    }

    onValueChanged: {
        if (editing)
            return
        rows.clear()
        for (let i = 0; i < value.length; ++i)
            rows.append(toRow(value[i]))
    }

    width: parent ? parent.width : implicitWidth
    spacing: 6

    ListModel {
        id: rows
    }

    Repeater {
        id: repeater
        model: rows
    }

    Button {
        objectName: "qosAddButton"
        text: field.addText
        onClicked: {
            rows.append(field.toRow(field.emptyValue))
            field.edit()
        }
    }
}
