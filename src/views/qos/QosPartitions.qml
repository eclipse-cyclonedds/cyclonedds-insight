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
QosList {
    id: field

    function toRow(value) { return {partition: value} }
    function toValue(row) { return row.partition }

    addText: qsTrId("qos.partition.add")

    delegate: RowLayout {
        id: row
        required property int index
        required property string partition

        width: field.width
        spacing: 8

        TextField {
            Layout.fillWidth: true
            leftPadding: 10
            placeholderText: qsTrId("placeholder.partition")
            text: row.partition
            selectByMouse: true
            onTextEdited: field.change(row.index, "partition", text)
        }
        Button {
            text: qsTrId("general.remove")
            onClicked: field.remove(row.index)
        }
    }
}
