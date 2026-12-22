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

// Menu in which one of the options is selected.
Menu {
    id: optionMenu

    property var options: []
    property int selectedIndex: 0
    signal selected(int index)

    Instantiator {
        model: optionMenu.options
        delegate: MenuItem {
            required property int index
            required property string modelData
            text: modelData
            checkable: true
            checked: index === optionMenu.selectedIndex
            onTriggered: {
                optionMenu.selected(index)
                // The click has replaced the binding.
                checked = Qt.binding(() => index === optionMenu.selectedIndex)
            }
        }
        onObjectAdded: (index, object) => optionMenu.insertItem(index, object)
        onObjectRemoved: (index, object) => optionMenu.removeItem(object)
    }
}
