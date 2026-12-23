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

pragma Singleton

import QtCore
import QtQuick

Item {
    // All colors of the application are defined here. Light and dark have their own
    // value for each color; the additional themes in Themes.qml map it to one of
    // the few colors they consist of.
    property bool darkMode: false
    property string themeId: ""
    readonly property var theme: Themes.find(themeId)

    // Raised and sunken edges with square corners, see Bevel.qml.
    readonly property bool bevels: theme?.bevelLight !== undefined

    function rounded(radius) {
        return bevels ? 0 : radius
    }

    function pick(light, dark, role) {
        return theme ? theme[role] : darkMode ? dark : light
    }

    // Light mode
    property color lightPressedColor: "lightgrey"
    property color lightBorderColor: "lightgray"
    property color lightCardBackgroundColor: "#f6f6f6"
    property color lightHeaderBackground: "#ebebeb"
    property color lightOverviewBackground: "#f3f3f3"
    property color lightMainContentBackground: "lightgray"
    property color lightSelectionBackground: "black"
    property color lightMainContent: "white"
    property color lightSeparator: "#cccccc"
    property color lightDesignBorder: "#dddddd"
    property color lightSecondaryText: "#4f4f4f"
    property color lightMutedForeground: "#505050"

    // Dark mode
    property color darkPressedColor: "#262626"
    property color darkBorderColor: "black"
    property color darkCardBackgroundColor: "#323232"
    property color darkHeaderBackground: "#323233"
    property color darkOverviewBackground: "#252526"
    property color darkMainContentBackground: "#1e1e1e"
    property color darkSelectionBackground: "white"
    property color darkMainContent: "black"
    property color darkSeparator: "#555555"
    property color darkDesignBorder: "#464646"
    property color darkSecondaryText: "#c2c2c2"
    property color darkMutedForeground: "#d0d0d0"

    property color lightSplitHandle: "#d0d0d0"
    property color darkSplitHandle: "#404040"

    // Shown in the settings to choose from
    readonly property var lightPreview: ({
        background: lightMainContent, header: lightHeaderBackground, sidebar: lightOverviewBackground,
        surface: lightCardBackgroundColor, border: lightDesignBorder, control: lightSeparator,
        accent: accentBlue
    })
    readonly property var darkPreview: ({
        background: darkMainContent, header: darkHeaderBackground, sidebar: darkOverviewBackground,
        surface: darkCardBackgroundColor, border: darkDesignBorder, control: darkSeparator,
        accent: accentBlue
    })

    // Brand and semantic colors
    readonly property color accentBlue: "#274ff6"
    readonly property color accentColor: pick(accentBlue, accentBlue, "accent")
    readonly property color graphDomainColor: pick("#14b4ff", "#14b4ff", "info")
    readonly property color graphUploadColor: pick("#419287", "#419287", "success")
    readonly property color graphDownloadColor: pick("#2f62b9", "#2f62b9", "info")
    readonly property color graphThirdMetricColor: "#a566d4"
    readonly property color successColor: pick("#36a269", "#36a269", "success")
    readonly property color errorColor: pick("#d04a4a", "#d04a4a", "error")
    readonly property color warningColor: pick("#f4b83f", "#f4b83f", "warning")

    // Text and buttons on the colors above
    readonly property color textOnAccentColor: pick("white", "white", "onAccent")
    readonly property color textOnAccentSecondaryColor: pick("#e8ecff", "#e8ecff", "onAccent")
    readonly property color accentRowButtonColor: pick("#ffffff", "#ffffff", "onAccent")
    readonly property color accentRowButtonHoverColor: pick("#e8ecff", "#e8ecff", "onAccent")
    readonly property color accentRowButtonBorderColor: pick("#d5dcff", "#d5dcff", "onAccent")
    readonly property color textOnStatusColor: pick("white", "white", "onStatus")
    readonly property color textOnWarningColor: pick("#3d2c00", "#3d2c00", "onWarning")
    readonly property color partitionMatchColor: "#258a4b"
    readonly property color partitionMatchBorderColor: "#35b86b"

    // Text
    readonly property color strongTextColor: pick("#262626", "#eeeeee", "text")
    readonly property color plainTextColor: pick("black", "white", "text")
    readonly property color logTextColor: pick("#262626", "#e4e4e4", "text")
    readonly property color detailTextColor: pick("#303030", "#e0e0e0", "text")
    readonly property color endpointTextColor: pick("#303030", "#e5e5e5", "text")
    readonly property color buttonTextColor: pick("#303030", "white", "controlText")
    readonly property color graphTextColor: pick("#202020", "#ffffff", "text")
    readonly property color segmentTextColor: pick("#262626", "#d0d0d0", "mutedText")
    readonly property color hintTextColor: pick("#5c5c5c", "#b8b8b8", "secondaryText")
    readonly property color checkmarkColor: pick("#5a5a5a", "#b8b8b8", "secondaryText")
    readonly property color dialogSecondaryTextColor: pick("#555555", "#c8c8c8", "secondaryText")
    readonly property color rowDetailsColor: pick("#555555", "#d0d0d0", "secondaryText")
    readonly property color placeholderTextColor: pick("#737373", "#9a9a9a", "secondaryText")
    readonly property color expandIconColor: pick("#606060", "#b0b0b0", "secondaryText")
    readonly property color actionIconColor: pick("#404040", "#e0e0e0", "controlText")
    readonly property color selectedNavigationColor: pick(accentBlue, "#ffffff", "text")

    // Buttons and controls
    readonly property color controlColor: pick("#f5f5f5", "#292929", "control")
    readonly property color controlHoverColor: pick("#e9e9e9", "#383838", "controlHover")
    readonly property color neutralButtonColor: pick("#f1f1f1", "#303030", "control")
    readonly property color neutralButtonHoverColor: pick("#e8e8e8", "#3e3e3e", "controlHover")
    readonly property color neutralButtonPressedColor: pick("#d7d7d7", "#4a4a4a", "controlHover")
    readonly property color notificationButtonHoverColor: pick("#e7e7e7", "#3b3b3b", "controlHover")
    readonly property color documentationButtonColor: pick("#e1e1e1", "#404040", "control")
    readonly property color documentationButtonHoverColor: pick("#d7e0ff", "#505050", "controlHover")
    readonly property color floatingButtonColor: pick("#ffffff", "#383838", "control")
    readonly property color floatingButtonHoverColor: pick("#e9e9e9", "#484848", "controlHover")
    readonly property color flatButtonHoverColor: pick("#c9c7c7", "#454545", "controlHover")
    readonly property color flatButtonPressedColor: pick("#b9b7b7", "#555555", "controlHover")
    readonly property color chipColor: pick("#eeeeee", "#292929", "surface")
    readonly property color chipHoverColor: pick("#d9d9d9", "#444444", "surfaceHover")
    readonly property color controlOutlineColor: pick("#b5b5b5", "#666666", "border")
    readonly property color duplicateIconColor: pick("#707070", "#a0a0a0", "mutedText")
    readonly property color disabledIconColor: pick("#a0a0a0", "#606060", "border")

    // Tabs and segment switches
    readonly property color segmentTrackColor: pick("#e9e9e9", "#292929", "surface")
    readonly property color segmentBorderColor: pick("#d0d0d0", "#484848", "border")
    readonly property color segmentSelectedColor: pick("#fafafa", "#414141", "control")
    readonly property color segmentSelectedBorderColor: pick("#d5d5d5", "#535353", "border")
    readonly property color segmentHoverColor: pick("#e0e0e0", "#333333", "surfaceHover")
    readonly property color modeSelectedColor: pick("#ffffff", "#484848", "control")
    readonly property color modeSelectedBorderColor: pick("#c6c6c6", "#747474", "border")
    readonly property color modeHoverColor: pick("#dddddd", "#363636", "surfaceHover")
    readonly property color tabColor: pick("#dcdcdc", "#383838", "surface")
    readonly property color tabBorderColor: pick("#d8d8d8", "#424242", "border")
    readonly property color tabSelectedBorderColor: pick("#d2d2d2", "#555555", "border")
    readonly property color tabSeparatorColor: pick("#707070", "#171717", "border")
    readonly property color tabToggleColor: pick("#eeeeee", "#424242", "surface")
    readonly property color shapesTabColor: pick("#e2e2e2", "#383838", "header")
    readonly property color policyTabColor: pick("#ebebeb", "#303030", "header")
    readonly property color policyTabHoverColor: pick("#e1e1e1", "#3b3b3b", "surfaceHover")
    readonly property color policyTabBorderColor: pick("#d3d3d3", "#454545", "border")
    readonly property color sourceTabHoverColor: pick("#dfdfdf", "#3a3a3a", "surfaceHover")

    // Surfaces
    readonly property color messageRowColor: pick("#fafafa", "#292929", "surface")
    readonly property color sampleInfoColor: pick("#eeeeee", "#1e1e1e", "background")
    readonly property color readerRowHoverColor: pick("#ececec", "#363636", "surfaceHover")
    readonly property color endpointCardHoverColor: pick("#ededed", "#383838", "surfaceHover")
    readonly property color endpointCardPressedColor: pick("#e3e3e3", "#3d3d3d", "surfaceHover")
    readonly property color shapeRowColor: pick("#f8f8f8", "#292929", "surface")
    readonly property color shapeRowHoverColor: pick("#e9edf7", "#3b3f49", "surfaceHover")
    readonly property color shapeRowHoverBorderColor: pick("#c7cee0", "#626a7b", "accent")
    readonly property color shapeLegendColor: pick("#e9e9e9", "#383838", "surface")
    readonly property color shapeCanvasColor: theme?.field ?? pick("#ffffff", "#111111", "background")
    readonly property color shapeOutlineColor: pick("black", "darkgray", "mutedText")
    readonly property color aboutBoxColor: pick("#f3f3f3", "#292929", "surface")
    readonly property color interfacesPanelColor: pick("#f5f6f8", "#292929", "surface")
    readonly property color qosSourceColor: pick("#ededed", "#292929", "header")
    readonly property color qosFooterColor: pick("#f0f0f0", "#292929", "surface")
    readonly property color dialogBoxColor: pick("#eeeeee", "#303030", "surface")
    readonly property color dialogBorderColor: pick("#d5d5d5", "#505050", "border")
    readonly property color editorColor: theme?.field ?? pick("#ffffff", "#191919", "background")
    readonly property color editorGutterColor: pick("#f0f0f0", "#242424", "sidebar")
    readonly property color vendorBadgeColor: pick("#e8e8e8", "#444444", "surfaceHover")
    readonly property color statusCircleColor: pick("#e2e2e2", "#3a3a3a", "surface")
    readonly property color partitionBorderColor: pick("#d0d0d0", "#555555", "border")

    // Accent and status
    readonly property color accentTintColor: pick("#e7ebff", "#26345f", "accentSoft")
    readonly property color accentTintTextColor: pick("#17338f", "#dce3ff", "text")
    readonly property color accentBadgeColor: pick("#e6ebff", "#17254f", "accentSoft")
    readonly property color infoBadgeColor: pick("#dceeff", "#173d63", "surfaceHover")
    readonly property color infoBadgeTextColor: pick("#145c9e", "#8cc8ff", "info")
    readonly property color errorTintColor: pick("#ffe6e8", "#4b2528", "errorSoft")
    readonly property color problemsColor: pick("#fff4f5", "#35282a", "errorSoft")
    readonly property color problemsHoverColor: pick("#fbe9eb", "#463033", "errorSoft")
    readonly property color removeButtonHoverColor: pick("#ffeaec", "#47272a", "errorSoft")
    readonly property color removeButtonPressedColor: pick("#ffd9dc", "#5a292d", "errorSoft")
    readonly property color removeButtonBorderColor: pick("#c83f49", "#e56b73", "error")
    readonly property color removeButtonIconColor: pick("#b72f39", "#ff949b", "error")
    readonly property color shapeWarningColor: pick("#ffe3e3", "#512727", "errorSoft")
    readonly property color shapeWarningTextColor: pick("#9b2525", "#ffaaaa", "text")
    readonly property color warningTintColor: pick("#fff1cf", "#55451f", "warningSoft")
    readonly property color warningHaloColor: pick("#fff0c8", "#4a3b1d", "warningSoft")
    readonly property color warningOutlineColor: pick("#c88a12", "#f8cc72", "warning")
    readonly property color warningSymbolColor: pick("#4a3506", "#352709", "onWarning")
    readonly property color successTintColor: pick("#def4e7", "#254531", "surfaceHover")

    // The accent is much brighter in the additional themes.
    readonly property real navigationSelectionOpacity: theme ? 0.25 : darkMode ? 0.45 : 0.12

    // Behind the lines of a chart
    readonly property color plotColor: theme?.field ?? "transparent"

    // Typography
    property int pageTitleFontSize: 20
    property int sectionTitleFontSize: 13
    property int bodyFontSize: 11
    property int captionFontSize: 10

    // Shape and spacing
    readonly property int cardRadius: rounded(8)
    readonly property int controlRadius: rounded(6)
    readonly property int badgeRadius: rounded(7)
    property int pageMargin: 16

    // Theme-aware colors
    function endpointOwnerColor(darkMode) {
        return darkMode ? "#d1adff" : "#7040a0"
    }

    function mainContentColor(darkMode) {
        return theme ? theme.background : darkMode ? darkMainContent : lightMainContent
    }

    function mainContentBackgroundColor(darkMode) {
        return theme ? theme.background : darkMode
            ? darkMainContentBackground
            : lightMainContentBackground
    }

    function cardBackgroundColor(darkMode) {
        return theme ? theme.surface : darkMode
            ? darkCardBackgroundColor
            : lightCardBackgroundColor
    }

    function headerBackgroundColor(darkMode) {
        return theme ? theme.header : darkMode ? darkHeaderBackground : lightHeaderBackground
    }

    function titleBarColor(darkMode) {
        return theme?.titleBar ?? headerBackgroundColor(darkMode)
    }

    // Input fields and lists
    function fieldColor(darkMode) {
        return theme?.field ?? mainContentColor(darkMode)
    }

    function overviewBackgroundColor(darkMode) {
        return theme ? theme.sidebar : darkMode ? darkOverviewBackground : lightOverviewBackground
    }

    function borderColor(darkMode) {
        return theme ? theme.border : darkMode ? darkBorderColor : lightBorderColor
    }

    // The strong borders of some themes would hide the lines of a chart.
    function chartGridColor(darkMode) {
        return theme ? Qt.alpha(theme.border, 0.4) : designBorderColor(darkMode)
    }

    function designBorderColor(darkMode) {
        return theme ? theme.border : darkMode ? darkDesignBorder : lightDesignBorder
    }

    function secondaryTextColor(darkMode) {
        return theme ? theme.secondaryText : darkMode ? darkSecondaryText : lightSecondaryText
    }

    function mutedForegroundColor(darkMode) {
        return theme ? theme.mutedText : darkMode ? darkMutedForeground : lightMutedForeground
    }

    function splitHandleColor(darkMode) {
        return theme ? theme.surfaceHover : darkMode ? darkSplitHandle : lightSplitHandle
    }

    function separatorColor(darkMode) {
        return theme ? theme.border : darkMode ? darkSeparator : lightSeparator
    }

    function selectionBackgroundColor(darkMode) {
        return theme ? theme.accent : darkMode
            ? darkSelectionBackground
            : lightSelectionBackground
    }
}
