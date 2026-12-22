/*
 * Copyright(c) 2024 Sven Trittler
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

import org.eclipse.cyclonedds.insight
import "qrc:/src/views"


Rectangle {
    id: domainViewId
    color: Constants.mainContentColor(rootWindow.isDarkMode)

    property int domainId

    RowLayout {
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: Constants.pageMargin
        spacing: 9

        DetailBadge {
            kind: "domain"
        }

        Label {
            Layout.fillWidth: true
            Layout.minimumWidth: 0
            text: qsTrId("entity.domain.value").arg(domainViewId.domainId)
            font.pixelSize: Constants.pageTitleFontSize
            font.bold: true
            elide: Text.ElideRight
        }
    }
}
