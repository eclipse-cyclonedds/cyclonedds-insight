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

// List of partition names
Column {
    id: field

    property string key: ""
    readonly property bool available: true
    readonly property var section: parent ? parent.section : null
    readonly property var value: section ? section.values[key] : []
    readonly property bool changed: value.length > 0
    // The rows stay while the user types, so that the text field keeps the focus.
    property bool editing: false

    function edit() {
        const names = []
        for (let i = 0; i < partitionModel.count; ++i)
            names.push(partitionModel.get(i).partition)
        editing = true
        section.values[key] = names
        editing = false
    }

    function reset() {
        partitionModel.clear()
        edit()
    }

    onValueChanged: {
        if (editing)
            return
        partitionModel.clear()
        for (let i = 0; i < value.length; ++i)
            partitionModel.append({"partition": value[i]})
    }

    width: parent ? parent.width : implicitWidth
    spacing: 6

    ListModel {
        id: partitionModel
    }

    Repeater {
        model: partitionModel

        RowLayout {
            id: partitionRow
            required property int index
            required property string partition

            width: field.width
            spacing: 8

            TextField {
                Layout.fillWidth: true
                leftPadding: 10
                placeholderText: qsTrId("placeholder.partition")
                text: partitionRow.partition
                selectByMouse: true
                onTextEdited: {
                    partitionModel.setProperty(partitionRow.index, "partition", text)
                    field.edit()
                }
            }
            Button {
                text: qsTrId("general.remove")
                onClicked: {
                    partitionModel.remove(partitionRow.index)
                    field.edit()
                }
            }
        }
    }

    Button {
        text: qsTrId("qos.partition.add")
        onClicked: {
            partitionModel.append({"partition": ""})
            field.edit()
        }
    }
}
