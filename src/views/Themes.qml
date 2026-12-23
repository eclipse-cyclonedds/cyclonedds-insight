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

pragma Singleton

import QtQuick

// The additional color themes. Most only change colors; "dark" tells whether a theme
// is based on the dark or the light mode. These two are defined in Constants.qml.
//
// A new theme needs a block with the same entries here. A "name" is the same in all
// languages, without one it is "settings.theme.<id>" in the translations.
//
// Optional entries: "field" is the color of input fields, "titleBar" and "titleBarText"
// are the ones of the bar at the top. "bevelLight" and "bevelDark" give buttons and
// cards square corners with raised or sunken edges.
QtObject {
    readonly property var all: [
        {
            id: "contrast",
            dark: true,
            background: "#000000",
            header: "#1f1f1f",
            sidebar: "#000000",
            surface: "#000000",
            surfaceHover: "#3a3a3a",
            border: "#ffffff",
            control: "#000000",
            controlHover: "#3a3a3a",
            controlText: "#ffffff",
            text: "#ffffff",
            secondaryText: "#ffffff",
            mutedText: "#ffffff",
            accent: "#ffd500",
            onAccent: "#000000",
            accentSoft: "#332b00",
            info: "#4de1ff",
            success: "#3dff7c",
            warning: "#ff9f2e",
            warningSoft: "#472a05",
            error: "#ff7070",
            errorSoft: "#4a0f0f",
            onStatus: "#000000",
            onWarning: "#000000"
        },
        {
            id: "synthwave",
            dark: true,
            background: "#170b2e",
            header: "#34175c",
            sidebar: "#231042",
            surface: "#2d1552",
            surfaceHover: "#45227a",
            border: "#6a35a5",
            control: "#3d1c6e",
            controlHover: "#552a94",
            controlText: "#f6eaff",
            text: "#f6eaff",
            secondaryText: "#5fe3f2",
            mutedText: "#d9c4f5",
            accent: "#ff4fc3",
            onAccent: "#170b2e",
            accentSoft: "#5a1a5e",
            info: "#5fe3f2",
            success: "#4df0a0",
            warning: "#ffb454",
            warningSoft: "#5a3520",
            error: "#ff6478",
            errorSoft: "#5c1a3c",
            onStatus: "#170b2e",
            onWarning: "#170b2e"
        },
        {
            id: "aurora",
            name: "Aurora",
            dark: true,
            background: "#07131f",
            header: "#14304a",
            sidebar: "#0c1f30",
            surface: "#112a3f",
            surfaceHover: "#1c4058",
            border: "#2f6470",
            control: "#1b4a55",
            controlHover: "#256270",
            controlText: "#ecfff8",
            text: "#ecfff8",
            secondaryText: "#c3a6ff",
            mutedText: "#c4dcdc",
            accent: "#4dffa6",
            onAccent: "#00210f",
            accentSoft: "#0f4c44",
            info: "#b78cff",
            success: "#4dffa6",
            warning: "#ffc861",
            warningSoft: "#4a3b1c",
            error: "#ff7391",
            errorSoft: "#4d1c34",
            onStatus: "#06121e",
            onWarning: "#06121e"
        },
        {
            id: "popart",
            name: "Pop Art",
            dark: false,
            background: "#fffbe8",
            header: "#ffd60a",
            sidebar: "#fff1a8",
            surface: "#ffffff",
            surfaceHover: "#ffe65c",
            border: "#111111",
            control: "#bfe3ff",
            controlHover: "#8fcbff",
            controlText: "#111111",
            text: "#111111",
            secondaryText: "#0a3fb8",
            mutedText: "#3d3a2a",
            accent: "#e0102f",
            onAccent: "#ffffff",
            accentSoft: "#ffe8eb",
            info: "#0a3fb8",
            success: "#0f7a35",
            warning: "#ff9500",
            warningSoft: "#ffe3b8",
            error: "#c4001f",
            errorSoft: "#ffd6d6",
            onStatus: "#ffffff",
            onWarning: "#111111"
        },
        {
            id: "bubblegum",
            name: "Bubblegum",
            dark: false,
            background: "#fff5fb",
            header: "#ffb3dc",
            sidebar: "#ffe0f1",
            surface: "#ffffff",
            surfaceHover: "#ffd0ea",
            border: "#f08cc4",
            control: "#d9f7f5",
            controlHover: "#b4ece8",
            controlText: "#43123a",
            text: "#43123a",
            secondaryText: "#7a2f6b",
            mutedText: "#6d3a60",
            accent: "#c2107f",
            onAccent: "#ffffff",
            accentSoft: "#ffd3ea",
            info: "#00737d",
            success: "#1a7a4a",
            warning: "#ffb02e",
            warningSoft: "#ffe8bd",
            error: "#c2183c",
            errorSoft: "#ffdbe0",
            onStatus: "#ffffff",
            onWarning: "#43123a"
        },
        {
            id: "classicgray",
            name: "Classic Gray",
            dark: false,
            background: "#c0c0c0",
            header: "#c0c0c0",
            sidebar: "#ffffff",
            surface: "#c0c0c0",
            surfaceHover: "#d6d6d6",
            border: "#808080",
            control: "#c0c0c0",
            controlHover: "#d6d6d6",
            controlText: "#000000",
            text: "#000000",
            secondaryText: "#303030",
            mutedText: "#202020",
            accent: "#000080",
            onAccent: "#ffffff",
            accentSoft: "#a6caf0",
            info: "#000080",
            success: "#005000",
            warning: "#ffd700",
            warningSoft: "#ffffc0",
            error: "#900000",
            errorSoft: "#ffd0d0",
            onStatus: "#ffffff",
            onWarning: "#000000",
            field: "#ffffff",
            titleBar: "#000080",
            titleBarText: "#ffffff",
            bevelLight: "#ffffff",
            bevelDark: "#404040"
        }
    ]

    // Returns null for light and dark.
    function find(id) {
        return all.find(theme => theme.id === id) ?? null
    }
}
