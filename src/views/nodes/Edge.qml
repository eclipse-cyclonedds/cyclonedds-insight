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
import QtQuick.Window
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Shapes

import org.eclipse.cyclonedds.insight
import "qrc:/src/views"
import "qrc:/src/views/icons"

Shape {
    id: edgeShape

    property Item node1
    property Item node2
    visible: !!(node1 && node2 && !node1.hiddenByUser && !node2.hiddenByUser)

    readonly property bool selectionActive: !!(node1 && node1.selectionActive)
    readonly property bool highlighted: !!((node1 && node1.selected) || (node2 && node2.selected)
        || (!selectionActive && ((node1 && node1.hovered) || (node2 && node2.hovered))))
    opacity: selectionActive && !highlighted ? 0.35 : 1
    z: highlighted ? 0 : -1
    property color edgeColor: highlighted ? Constants.accentColor
                              : Constants.mutedForegroundColor(rootWindow.isDarkMode)
    property real edgeWidth: highlighted ? 1.8 : 1.1

    property real bytesPerSecCalc: 1.0
    property real kbPerSecCalc: 1024
    property real mbPerSecCalc: 1024 * 1024
    property real gbPerSecCalc: 1024 * 1024 * 1024
    property real tbPerSecCalc: 1024 * 1024 * 1024 * 1024
    property real pbPerSecCalc: 1024 * 1024 * 1024 * 1024 * 1024

    property real currentCalc: 1.0

    property real uploadSpeedBytes: 0.0
    property real downloadSpeedBytes: 0.0

    anchors.fill: parent
    property string uploadText: ""
    property string downloadText: ""
    property string currentUnit: "B/s"
    property bool speedEnabled: false
    property bool isVertical: Math.abs(dx) < Math.abs(dy)
    property real labelOffset: 8 // distance above/below line

    property real startXPos: node1 ? node1.x + node1.width / 2 : 0
    property real startYPos: node1 ? node1.y + node1.height / 2 : 0
    property real endXPos: node2 ? node2.x + node2.width / 2 : 0
    property real endYPos: node2 ? node2.y + node2.height / 2 : 0

    // Length of the line (to normalize perpendicular offset)
    property real dx: endXPos - startXPos
    property real dy: endYPos - startYPos
    property real len: Math.sqrt(dx*dx + dy*dy) || 1
    property real nx: -dy / len // perpendicular unit vector x
    property real ny: dx / len  // perpendicular unit vector y
    readonly property real ux: dx / len
    readonly property real uy: dy / len
    readonly property real startInset: node1 ? node1.width / 2 + 3 : 0
    readonly property real endInset: node2 ? node2.width / 2 + 3 : 0

    Component.onCompleted: {
        setCurrentUnit(currentUnit);
    }

    ShapePath {
        strokeWidth: edgeWidth
        strokeColor: Qt.rgba(edgeColor.r, edgeColor.g, edgeColor.b, highlighted ? 0.85 : 0.35)
        fillColor: "transparent"
        capStyle: ShapePath.RoundCap

        // Dynamically bind the center of node1
        startX: startXPos + ux * startInset
        startY: startYPos + uy * startInset

        PathLine {
            // Dynamically bind the center of node2
            x: edgeShape.endXPos - edgeShape.ux * edgeShape.endInset
            y: edgeShape.endYPos - edgeShape.uy * edgeShape.endInset
        }
    }

    Row {
        id: uploadLabel
        spacing: 3
        visible: node1 && node2 && edgeShape.uploadSpeedBytes > 0.00 && edgeShape.speedEnabled

        ArrowIcon {
            width: 14
            height: 14
            y: (parent.height - height) / 2
            direction: "up"
            iconColor: Constants.graphUploadColor
        }

        Label {
            text: (edgeShape.uploadSpeedBytes / edgeShape.currentCalc).toFixed(2) + " " + edgeShape.currentUnit
            font.bold: true
            color: Constants.graphUploadColor
        }

        // midpoint + perpendicular offset up
        x: {
            if (edgeShape.isVertical) {
                return (edgeShape.startXPos + edgeShape.endXPos) / 2 - width / 2
            } else {
                return (edgeShape.startXPos + edgeShape.endXPos) / 2 + edgeShape.nx * edgeShape.labelOffset - width / 2
            }
        }
        y: {
            if (edgeShape.isVertical) {
                return (edgeShape.startYPos + edgeShape.endYPos) / 2 - edgeShape.labelOffset - height / 2
            } else {
                return (edgeShape.startYPos + edgeShape.endYPos) / 2 + edgeShape.ny * edgeShape.labelOffset - height / 2
            }
        }
        rotation: 0
    }

    Row {
        id: downloadLabel
        spacing: 3
        visible: node1 && node2 && edgeShape.downloadSpeedBytes > 0.00 && edgeShape.speedEnabled

        ArrowIcon {
            width: 14
            height: 14
            y: (parent.height - height) / 2
            direction: "down"
            iconColor: Constants.graphDownloadColor
        }

        Label {
            text: (edgeShape.downloadSpeedBytes / edgeShape.currentCalc).toFixed(2) + " " + edgeShape.currentUnit
            font.bold: true
            color: Constants.graphDownloadColor
        }

        x: {
            if (edgeShape.isVertical) {
                return (edgeShape.startXPos + edgeShape.endXPos) / 2 - width / 2
            } else {
                return (edgeShape.startXPos + edgeShape.endXPos) / 2 - edgeShape.nx * edgeShape.labelOffset - width / 2
            }
        }
        y: {
            if (edgeShape.isVertical) {
                return (edgeShape.startYPos + edgeShape.endYPos) / 2 + edgeShape.labelOffset - height / 2
            } else {
                return (edgeShape.startYPos + edgeShape.endYPos) / 2 - edgeShape.ny * edgeShape.labelOffset - height / 2
            }
        }
        rotation: 0
    }

    function updateDownBps(bps) {
        edgeShape.downloadSpeedBytes = bps;
    }

    function updateUpBps(bps) {
        edgeShape.uploadSpeedBytes = bps;
    }

    function setCurrentUnit(unit) {
        console.log("Setting current unit to: " + unit);
        if (unit === "B/s") {
            edgeShape.currentCalc = edgeShape.bytesPerSecCalc;
        } else if (unit === "KB/s") {
            edgeShape.currentCalc = edgeShape.kbPerSecCalc;
        } else if (unit === "MB/s") {
            edgeShape.currentCalc = edgeShape.mbPerSecCalc;
        } else if (unit === "GB/s") {
            edgeShape.currentCalc = edgeShape.gbPerSecCalc;
        } else if (unit === "TB/s") {
            edgeShape.currentCalc = edgeShape.tbPerSecCalc;
        } else if (unit === "PB/s") {
            edgeShape.currentCalc = edgeShape.pbPerSecCalc;
        } else {
            console.warn("Unknown unit: " + unit);
            return;
        }
        edgeShape.currentUnit = unit;
    }

    function enableSpeeds(enabled) {
        edgeShape.speedEnabled = enabled;
    }
}
