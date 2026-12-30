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

Canvas {
    id: root

    // Supported symbols: home, shapes, configuration, log, import, more, plus,
    // search, close, expand, collapse, chevron-down, chevron-up, chevron-right, play, pause,
    // eye, eye-off, delete, tree, text, flag,
    // maximize, restore, compare, reset, datatype.
    property string symbol: "home"
    property color iconColor: "grey"
    property real lineWidth: 1.5

    implicitWidth: 18
    implicitHeight: 18
    onSymbolChanged: requestPaint()
    onIconColorChanged: requestPaint()
    onLineWidthChanged: requestPaint()
    onWidthChanged: requestPaint()
    onHeightChanged: requestPaint()

    onPaint: {
        const ctx = getContext("2d")
        ctx.reset()
        ctx.clearRect(0, 0, width, height)
        ctx.scale(width / 18, height / 18)
        ctx.strokeStyle = root.iconColor
        ctx.fillStyle = root.iconColor
        ctx.lineWidth = root.lineWidth
        ctx.lineCap = "round"
        ctx.lineJoin = "round"
        ctx.beginPath()

        if (root.symbol === "home") {
            ctx.moveTo(2, 8.5)
            ctx.lineTo(9, 2.5)
            ctx.lineTo(16, 8.5)
            ctx.moveTo(4, 7.2)
            ctx.lineTo(4, 15.5)
            ctx.lineTo(14, 15.5)
            ctx.lineTo(14, 7.2)
            ctx.moveTo(7.3, 15.5)
            ctx.lineTo(7.3, 11)
            ctx.lineTo(10.7, 11)
            ctx.lineTo(10.7, 15.5)
        } else if (root.symbol === "shapes") {
            // Circle, triangle and square, as published by the demo.
            ctx.arc(4.9, 5.3, 3.4, 0, Math.PI * 2)
            ctx.moveTo(13, 1.9)
            ctx.lineTo(16.7, 8.2)
            ctx.lineTo(9.9, 8.2)
            ctx.closePath()
            ctx.rect(9.9, 10.9, 6, 5.6)
        } else if (root.symbol === "import") {
            ctx.moveTo(9, 2)
            ctx.lineTo(9, 10.8)
            ctx.moveTo(5.8, 7.8)
            ctx.lineTo(9, 11)
            ctx.lineTo(12.2, 7.8)
            ctx.moveTo(3, 10.5)
            ctx.lineTo(3, 15.5)
            ctx.lineTo(15, 15.5)
            ctx.lineTo(15, 10.5)
        } else if (root.symbol === "configuration") {
            // A file being edited with a pencil.
            ctx.moveTo(7.2, 16)
            ctx.lineTo(2.5, 16)
            ctx.lineTo(2.5, 1.8)
            ctx.lineTo(9.3, 1.8)
            ctx.lineTo(13, 5.5)
            ctx.lineTo(13, 6.8)
            ctx.moveTo(9.3, 1.8)
            ctx.lineTo(9.3, 5.5)
            ctx.lineTo(13, 5.5)
            ctx.moveTo(5.2, 8.6)
            ctx.lineTo(9.2, 8.6)
            ctx.moveTo(5.2, 11.8)
            ctx.lineTo(7.2, 11.8)
            ctx.moveTo(9.2, 16.2)
            ctx.lineTo(9.8, 13.4)
            ctx.lineTo(14.6, 8.6)
            ctx.lineTo(16.8, 10.8)
            ctx.lineTo(12, 15.6)
            ctx.closePath()
        } else if (root.symbol === "log") {
            // Console window with a prompt and its output.
            ctx.roundedRect(1.5, 2.2, 15, 13.6, 2, 2)
            ctx.moveTo(4.6, 5.6)
            ctx.lineTo(6.8, 7.6)
            ctx.lineTo(4.6, 9.6)
            ctx.moveTo(9.2, 7.6)
            ctx.lineTo(13.2, 7.6)
            ctx.moveTo(4.6, 12.4)
            ctx.lineTo(11, 12.4)
        } else if (root.symbol === "more") {
            for (let i = 0; i < 3; ++i) {
                ctx.moveTo(5.2 + i * 5, 9)
                ctx.arc(4 + i * 5, 9, 1.2, 0, Math.PI * 2)
            }
            ctx.fill()
            return
        } else if (root.symbol === "grip") {
            for (let i = 0; i < 6; ++i) {
                const x = i % 2 === 0 ? 6.5 : 11.5
                const y = 4 + Math.floor(i / 2) * 5
                ctx.moveTo(x + 1.2, y)
                ctx.arc(x, y, 1.2, 0, Math.PI * 2)
            }
            ctx.fill()
            return
        } else if (root.symbol === "plus") {
            ctx.moveTo(9, 3.5)
            ctx.lineTo(9, 14.5)
            ctx.moveTo(3.5, 9)
            ctx.lineTo(14.5, 9)
        } else if (root.symbol === "search") {
            ctx.arc(7.6, 7.6, 4.6, 0, Math.PI * 2)
            ctx.moveTo(11, 11)
            ctx.lineTo(15, 15)
        } else if (root.symbol === "close") {
            ctx.moveTo(5, 5)
            ctx.lineTo(13, 13)
            ctx.moveTo(13, 5)
            ctx.lineTo(5, 13)
        } else if (root.symbol === "chevron-down") {
            ctx.moveTo(5, 7)
            ctx.lineTo(9, 11)
            ctx.lineTo(13, 7)
        } else if (root.symbol === "chevron-up") {
            ctx.moveTo(5, 11)
            ctx.lineTo(9, 7)
            ctx.lineTo(13, 11)
        } else if (root.symbol === "chevron-right") {
            ctx.moveTo(7, 5)
            ctx.lineTo(11, 9)
            ctx.lineTo(7, 13)
        } else if (root.symbol === "play") {
            ctx.moveTo(5.5, 3.5)
            ctx.lineTo(14, 9)
            ctx.lineTo(5.5, 14.5)
            ctx.closePath()
        } else if (root.symbol === "pause") {
            ctx.moveTo(6.2, 4)
            ctx.lineTo(6.2, 14)
            ctx.moveTo(11.8, 4)
            ctx.lineTo(11.8, 14)
        } else if (root.symbol === "eye" || root.symbol === "eye-off") {
            ctx.moveTo(1.5, 9)
            ctx.quadraticCurveTo(9, -0.5, 16.5, 9)
            ctx.quadraticCurveTo(9, 18.5, 1.5, 9)
            ctx.moveTo(11.3, 9)
            ctx.arc(9, 9, 2.3, 0, Math.PI * 2)
            if (root.symbol === "eye-off") {
                ctx.moveTo(3, 15.5)
                ctx.lineTo(15, 2.5)
            }
        } else if (root.symbol === "delete") {
            ctx.moveTo(3, 4.8)
            ctx.lineTo(15, 4.8)
            ctx.moveTo(6.8, 4.8)
            ctx.lineTo(6.8, 2.5)
            ctx.lineTo(11.2, 2.5)
            ctx.lineTo(11.2, 4.8)
            ctx.moveTo(4.5, 4.8)
            ctx.lineTo(5.2, 15.5)
            ctx.lineTo(12.8, 15.5)
            ctx.lineTo(13.5, 4.8)
            ctx.moveTo(9, 7.8)
            ctx.lineTo(9, 12.5)
        } else if (root.symbol === "tree") {
            // An expanded parent row with two indented child rows.
            ctx.moveTo(2, 3.2)
            ctx.lineTo(4, 5.2)
            ctx.lineTo(6, 3.2)
            ctx.moveTo(9, 4)
            ctx.lineTo(16, 4)
            ctx.moveTo(4, 8)
            ctx.lineTo(4, 14.5)
            ctx.lineTo(6.5, 14.5)
            ctx.moveTo(4, 9.3)
            ctx.lineTo(6.5, 9.3)
            ctx.moveTo(9.5, 9.3)
            ctx.lineTo(16, 9.3)
            ctx.moveTo(9.5, 14.5)
            ctx.lineTo(16, 14.5)
        } else if (root.symbol === "datatype") {
            // Curly brackets, as around the members of a type.
            for (const side of [-1, 1]) {
                ctx.moveTo(9 + side * 3, 2.5)
                ctx.quadraticCurveTo(9 + side * 5, 2.5, 9 + side * 5, 4.5)
                ctx.lineTo(9 + side * 5, 7)
                ctx.quadraticCurveTo(9 + side * 5, 9, 9 + side * 7, 9)
                ctx.quadraticCurveTo(9 + side * 5, 9, 9 + side * 5, 11)
                ctx.lineTo(9 + side * 5, 13.5)
                ctx.quadraticCurveTo(9 + side * 5, 15.5, 9 + side * 3, 15.5)
            }
        } else if (root.symbol === "folder") {
            ctx.moveTo(2, 14.5)
            ctx.lineTo(2, 3.5)
            ctx.lineTo(7, 3.5)
            ctx.lineTo(9, 6)
            ctx.lineTo(16, 6)
            ctx.lineTo(16, 14.5)
            ctx.closePath()
        } else if (root.symbol === "text") {
            ctx.moveTo(2.5, 4)
            ctx.lineTo(15.5, 4)
            ctx.moveTo(2.5, 9)
            ctx.lineTo(15.5, 9)
            ctx.moveTo(2.5, 14)
            ctx.lineTo(10, 14)
        } else if (root.symbol === "reset") {
            // Arrow that turns back
            ctx.arc(9, 9.5, 5.5, -Math.PI * 0.75, Math.PI * 0.85)
            ctx.moveTo(4.9, 2.2)
            ctx.lineTo(4.9, 5.7)
            ctx.lineTo(8.4, 5.7)
        } else if (root.symbol === "flag") {
            ctx.moveTo(4, 16)
            ctx.lineTo(4, 2.5)
            ctx.lineTo(14.5, 2.5)
            ctx.lineTo(11.5, 6.2)
            ctx.lineTo(14.5, 10)
            ctx.lineTo(4, 10)
        } else if (root.symbol === "compare") {
            // A pair of scales.
            ctx.moveTo(9, 2)
            ctx.lineTo(9, 15.5)
            ctx.moveTo(5.5, 15.5)
            ctx.lineTo(12.5, 15.5)
            ctx.moveTo(3.5, 4.5)
            ctx.lineTo(14.5, 4.5)
            for (const x of [4, 14]) {
                ctx.moveTo(x, 4.5)
                ctx.lineTo(x - 2.8, 10.5)
                ctx.lineTo(x + 2.8, 10.5)
                ctx.lineTo(x, 4.5)
                ctx.moveTo(x + 2.8, 10.5)
                ctx.arc(x, 10.5, 2.8, 0, Math.PI)
            }
        } else if (root.symbol === "maximize" || root.symbol === "restore") {
            // Two corners that point outwards or inwards.
            const inwards = root.symbol === "restore"
            for (const [cornerX, cornerY, sign] of [[14.5, 3.5, 1], [3.5, 14.5, -1]]) {
                const x = inwards ? cornerX - sign * 4 : cornerX
                const y = inwards ? cornerY + sign * 4 : cornerY
                const arm = inwards ? sign * 4.5 : -sign * 4.5
                ctx.moveTo(x + arm, y)
                ctx.lineTo(x, y)
                ctx.lineTo(x, y - arm)
                ctx.moveTo(cornerX, cornerY)
                ctx.lineTo(cornerX - sign * 4, cornerY + sign * 4)
            }
        } else if (root.symbol === "expand" || root.symbol === "collapse") {
            const tip = root.symbol === "expand" ? 1 : -1
            for (const x of [6, 12]) {
                ctx.moveTo(x - 2 * tip, 5)
                ctx.lineTo(x + 2 * tip, 9)
                ctx.lineTo(x - 2 * tip, 13)
            }
        }
        ctx.stroke()
    }
}
