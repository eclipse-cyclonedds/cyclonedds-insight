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

// The additional color themes. They only change colors; "dark" tells whether a theme
// is based on the dark or the light mode. These two are defined in Constants.qml.
//
// A new theme needs a block with the same entries here and its name, as
// "settings.theme.<id>", in the translations.
QtObject {
    readonly property var all: [
        {
            id: "signal",
            dark: true,
            background: "#000000",
            header: "#262626",
            sidebar: "#0d0d0d",
            surface: "#171717",
            surfaceHover: "#303030",
            border: "#4a4a4a",
            control: "#007a00",
            controlHover: "#008f00",
            controlText: "#ffffff",
            text: "#ffffff",
            secondaryText: "#2ee62e",
            mutedText: "#e6e6e6",
            accent: "#ffee00",
            onAccent: "#000000",
            accentSoft: "#3a3600",
            info: "#35dcf0",
            success: "#2ee62e",
            warning: "#ff9f2e",
            warningSoft: "#472a05",
            error: "#ff5a5a",
            errorSoft: "#4a1616",
            onStatus: "#000000",
            onWarning: "#000000"
        },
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
            id: "forest",
            dark: true,
            background: "#121a16",
            header: "#25332c",
            sidebar: "#1b2621",
            surface: "#23302a",
            surfaceHover: "#30423a",
            border: "#3f5449",
            control: "#2c3d34",
            controlHover: "#3a5145",
            controlText: "#e7f0ea",
            text: "#e7f0ea",
            secondaryText: "#abbdb2",
            mutedText: "#cfdcd3",
            accent: "#5fd0a5",
            onAccent: "#0c1a14",
            accentSoft: "#1d4a3a",
            info: "#7cc4e8",
            success: "#7ddc6a",
            warning: "#f0b04a",
            warningSoft: "#4a3a18",
            error: "#ff7a70",
            errorSoft: "#4d2422",
            onStatus: "#0c1a14",
            onWarning: "#2a1d00"
        },
        {
            id: "sand",
            dark: false,
            background: "#fffdf9",
            header: "#ece4d8",
            sidebar: "#f5efe6",
            surface: "#f9f4ec",
            surfaceHover: "#eee4d5",
            border: "#d3c5b1",
            control: "#f1e8da",
            controlHover: "#e6d9c5",
            controlText: "#2a211a",
            text: "#2a211a",
            secondaryText: "#635548",
            mutedText: "#5a4c40",
            accent: "#a8481f",
            onAccent: "#ffffff",
            accentSoft: "#f6dccc",
            info: "#1f6480",
            success: "#3c7a3a",
            warning: "#e39a2b",
            warningSoft: "#fbe6c2",
            error: "#b83232",
            errorSoft: "#f8dcd6",
            onStatus: "#ffffff",
            onWarning: "#2f1e00"
        }
    ]

    // Returns null for light and dark.
    function find(id) {
        return all.find(theme => theme.id === id) ?? null
    }
}
