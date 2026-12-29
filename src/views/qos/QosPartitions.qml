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

    readonly property bool available: true
    readonly property bool changed: partitionModel.count > 0

    function reset() {
        partitionModel.clear()
    }

    function names() {
        const partitions = []
        for (let i = 0; i < partitionModel.count; ++i)
            partitions.push(partitionModel.get(i).partition)
        return partitions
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
                onTextEdited: partitionModel.setProperty(partitionRow.index, "partition", text)
            }
            Button {
                text: qsTrId("general.remove")
                onClicked: partitionModel.remove(partitionRow.index)
            }
        }
    }

    Button {
        text: qsTrId("qos.partition.add")
        onClicked: partitionModel.append({"partition": ""})
    }
}
