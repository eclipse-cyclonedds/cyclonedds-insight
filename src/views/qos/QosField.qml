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

// One value of a policy, with an optional caption. The types based on it show the
// value and call edit() when the user changes it.
Item {
    id: field

    // <policy>_<field>, see QosModel
    property string key: ""
    property string caption: ""
    // Fields that do not apply to the current selection are hidden and do not count as changed.
    property bool available: true
    // The section of the QosModel that the policy belongs to
    readonly property var section: parent ? parent.section : null
    readonly property var value: section ? section.values[key] : undefined
    readonly property var defaultValue: section ? section.defaults[key] : undefined
    readonly property bool changed: value !== defaultValue
    // True for fields that use the whole width.
    property bool stretched: false
    // True for short fields, of which two share a row where there is space.
    property bool half: false
    default property alias content: row.data

    function edit(newValue) {
        section.values[key] = newValue
    }

    function reset() {
        edit(defaultValue)
    }

    width: !parent ? implicitWidth : half && parent.width >= 420 ? Math.floor((parent.width - 6) / 2) : parent.width
    implicitWidth: row.implicitWidth
    implicitHeight: row.implicitHeight
    visible: available

    RowLayout {
        id: row
        width: field.stretched ? field.width : Math.min(implicitWidth, field.width)
        spacing: 8

        Label {
            visible: field.caption.length > 0
            text: field.caption
            // Gives way to the field where space is short
            Layout.fillWidth: true
            Layout.preferredWidth: 225
            Layout.maximumWidth: 225
            Layout.minimumWidth: 60
            elide: Text.ElideRight
            color: Constants.dialogSecondaryTextColor
        }
    }
}
