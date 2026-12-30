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
import QtQuick.Dialogs

import org.eclipse.cyclonedds.insight
import "qrc:/src/views"
import "qrc:/src/views/selection_details"
import "qrc:/src/views/elements"


Item {
    id: shapeDemoViewId
    property var viewHost: null
    property var shapesMap
    property var pendingWriterMap
    property var triangleScale: 0.7
    property bool paused: false
    property bool controlsCollapsed: false
    property int currentControlTab: 0
    readonly property color borderColor: Constants.designBorderColor(rootWindow.isDarkMode)

    component FieldRow: RowLayout {
        id: fieldRow
        property string label: ""
        Layout.fillWidth: true
        spacing: 8

        Label {
            Layout.preferredWidth: 104
            text: fieldRow.label
            color: Constants.secondaryTextColor(rootWindow.isDarkMode)
            elide: Text.ElideRight
        }
    }

    component SliderRow: FieldRow {
        id: sliderRow
        property alias from: slider.from
        property alias to: slider.to
        property alias value: slider.value
        property string unit: ""

        Slider {
            id: slider
            Layout.fillWidth: true
            Layout.preferredHeight: 22
            stepSize: 1
        }
        Label {
            Layout.preferredWidth: 28
            text: slider.value + sliderRow.unit
            horizontalAlignment: Text.AlignRight
        }
    }

    Component.onCompleted: {
        shapesMap = {};
    }

    Connections {
        target: shapesDemoModel
        function onShapeUpdateSignale(id, shape, color, x, y, size, rotation, fillKind, disposed, fromDds) {

            var realSize = size;
            if (shape === "Triangle") {
                realSize = size * (2-shapeDemoViewId.triangleScale);
            }

            var realColor = color;
            if (fillKind >= 1) {
                realColor = "transparent";
            }

            var opacity = 1.0
            var centerColor = "black"
            if (!fromDds) {
                opacity = 0.5
                centerColor = "white"
            }
            var rgbaColor = pastelColorToQColor(realColor, opacity)

            var isHatch = fillKind > 1;
            var orientation = "";
            if (fillKind === 2) {
                orientation = "horizontal";
            } else if (fillKind === 3) {
                orientation = "vertical";
            }

            if (shapesMap[id] === undefined) {
                if (disposed) {
                    console.log("Shape with ID:", id, "was disposed");
                } else {
                    spawnShape(id, shape, x, y, realSize, rgbaColor, rotation, centerColor, !fromDds, orientation, isHatch);
                }
            } else {
                if (disposed) { 
                    console.log("Shape with ID", id, "was disposed");
                    destroyShape(id)
                } else {
                    updateShape(id, x, y, realSize, rotation, rgbaColor, orientation, isHatch); 
                }
            }
        }
    }

    function destroyShape(id) {
        if (shapesMap !== undefined && shapesMap[id] !== undefined) {
            shapesMap[id].destroy();
            delete shapesMap[id];
        }
    }

    function spawnShape(shapeId, shape, initX, initY, initSize, color, rotation, centerColor, isForeground, orientation, isHatch) {
        var rect = null;
        if (shape === "Circle") {
            var circleComponent = Qt.createComponent("qrc:/src/views/shapes_demo/ShapesDemoCircle.qml");
            if (circleComponent.status !== Component.Ready) {
                console.error("Failed to load ShapesDemoCircle.qml:", circleComponent.errorString());
                return;
            }
            rect = circleComponent.createObject(shapesPlane, { x: initX, y: initY, width: initSize, height: initSize, color: color, rotation: rotation, orientation: orientation, isHatch: isHatch, centerColor: centerColor, isForeground: isForeground });
        } else if (shape === "Triangle") {
            var triangleComponent = Qt.createComponent("qrc:/src/views/shapes_demo/ShapesDemoTriangle.qml");
            if (triangleComponent.status !== Component.Ready) {
                console.error("Failed to load ShapesDemoTriangle.qml:", circleComponent.errorString());
                return;
            }
            rect = triangleComponent.createObject(shapesPlane, { x: initX, y: initY, width: initSize, height: initSize, color: color, rotation: rotation, orientation: orientation, isHatch: isHatch, centerColor: centerColor, isForeground: isForeground });
        } else {
            var rectangleComponent = Qt.createComponent("qrc:/src/views/shapes_demo/ShapesDemoSquare.qml");
            if (rectangleComponent.status !== Component.Ready) {
                console.error("Failed to load ShapesDemoSquare.qml:", circleComponent.errorString());
                return;
            }
            rect = rectangleComponent.createObject(shapesPlane, { x: initX, y: initY, width: initSize, height: initSize, color: color, rotation: rotation, orientation: orientation, isHatch: isHatch, centerColor: centerColor, isForeground: isForeground });
        }
        if (rect !== null) {
            shapesMap[shapeId] = rect;
        }
    }

    function updateShape(id, newX, newY, newSize, rotation, color, orientation, isHatch) {
        if (shapesMap && shapesMap[id] !== undefined) {
            shapesMap[id].x = newX;
            shapesMap[id].y = newY;
            shapesMap[id].height = newSize;
            shapesMap[id].width = newSize;
            shapesMap[id].rotation = rotation;
            shapesMap[id].color = color;
            shapesMap[id].orientation = orientation;
            shapesMap[id].isHatch = isHatch;
        } else {
            console.log("Shape with ID", id, "not found!");
        }
    }

    Rectangle {
        id: background
        anchors.fill: parent
        color: Constants.mainContentColor(rootWindow.isDarkMode)

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: Constants.pageMargin
            spacing: 14

            RowLayout {
                Layout.fillWidth: true
                spacing: 9

                DetailBadge {
                    kind: "shapes"
                }

                Label {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    elide: Text.ElideRight
                    text: qsTrId("general.shapedemo")
                    font.pixelSize: Constants.pageTitleFontSize
                    font.bold: true
                }

                Item {
                    Layout.fillWidth: true
                }

                Rectangle {
                    Layout.preferredWidth: 8
                    Layout.preferredHeight: 8
                    radius: 4
                    color: shapeDemoViewId.paused ? Constants.errorColor : Constants.successColor
                }

                Label {
                    text: shapeDemoViewId.paused
                          ? qsTrId("status.paused")
                          : qsTrId("status.running")
                    font.bold: true
                }

                DetachViewButton {
                    viewHost: shapeDemoViewId.viewHost
                    visible: viewHost !== null
                }
            }

            RowLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                spacing: 12

                SidebarIconButton {
                    visible: shapeDemoViewId.controlsCollapsed
                    objectName: "shapeControlsExpandButton"
                    Layout.alignment: Qt.AlignTop
                    Layout.preferredHeight: 30
                    symbol: "expand"
                    toolTipText: qsTrId("sidebar.show")
                    onClicked: shapeDemoViewId.controlsCollapsed = false
                }

                ColumnLayout {
                    objectName: "shapeControls"
                    visible: !shapeDemoViewId.controlsCollapsed
                    Layout.preferredWidth: 300
                    Layout.minimumWidth: 300
                    Layout.maximumWidth: 300
                    Layout.fillHeight: true
                    spacing: 10

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 4

                        SegmentedControl {
                            objectName: "shapeControlTabs"
                            Layout.fillWidth: true
                            options: [qsTrId("demo.shapes.shapelab"), qsTrId("demo.shapes.manage")]
                            currentIndex: shapeDemoViewId.currentControlTab
                            onActivated: index => shapeDemoViewId.currentControlTab = index
                        }
                        SidebarIconButton {
                            objectName: "shapeControlsCollapseButton"
                            Layout.preferredHeight: 30
                            symbol: "collapse"
                            toolTipText: qsTrId("sidebar.hide")
                            onClicked: shapeDemoViewId.controlsCollapsed = true
                        }
                    }

                    StackLayout {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        currentIndex: shapeDemoViewId.currentControlTab

                        ScrollView {
                            id: createTabItem
                            objectName: "shapeLabScroll"
                            implicitWidth: 0
                            implicitHeight: 0
                            clip: true
                            contentWidth: availableWidth
                            contentHeight: leftColumn.implicitHeight
                            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                            ScrollBar.vertical.policy: ScrollBar.AsNeeded

                            ColumnLayout {
                                id: leftColumn
                                width: createTabItem.availableWidth
                                spacing: 10

                                DetailGroup {
                                    Layout.fillWidth: true
                                    title: qsTrId("demo.shapes.publish.shape")

                                    ColumnLayout {
                                        anchors.fill: parent
                                        spacing: 8

                                        FieldRow {
                                            label: qsTrId("demo.shapes.shape")
                                            ComboBox {
                                                id: shapeSelector
                                                Layout.fillWidth: true
                                                model: ["Square", "Triangle", "Circle", "<<ALL>>"]
                                            }
                                        }
                                        FieldRow {
                                            label: qsTrId("demo.shapes.color")
                                            ComboBox {
                                                id: colorSelector
                                                Layout.fillWidth: true
                                                model: ["Red", "Blue", "Green", "Yellow", "Orange", "Cyan", "Magenta", "Purple", "Gray", "Black", "<<ALL>>"]
                                            }
                                        }
                                        FieldRow {
                                            label: qsTrId("demo.shapes.fill")
                                            ComboBox {
                                                id: fillKindSelector
                                                Layout.fillWidth: true
                                                model: ["SOLID_FILL", "TRANSPARENT_FILL", "HORIZONTAL_HATCH_FILL", "VERTICAL_HATCH_FILL"]
                                            }
                                        }
                                        SliderRow {
                                            id: sizeSlider
                                            label: qsTrId("demo.shapes.size")
                                            from: 1
                                            to: 99
                                            value: 30
                                        }
                                        SliderRow {
                                            id: speedSlider
                                            label: qsTrId("demo.shapes.speed")
                                            from: 1
                                            to: 20
                                            value: 4
                                        }
                                        SliderRow {
                                            id: rotationSlider
                                            enabled: rotationSpeedSlider.value === 0
                                            label: qsTrId("demo.shapes.angle")
                                            to: 360
                                            unit: "\u00B0"
                                        }
                                        SliderRow {
                                            id: rotationSpeedSlider
                                            label: qsTrId("demo.shapes.rotation.speed")
                                            to: 20
                                        }

                                        Button {
                                            Layout.fillWidth: true
                                            text: qsTrId("demo.shapes.publish")
                                            onClicked: {
                                                console.log("Publish shape:", shapeSelector.currentText, "Color:", colorSelector.currentText, "Size:", sizeSlider.value, "Speed:", speedSlider.value);
                                                shapesDemoModel.setPublishInfos(
                                                    shapeSelector.currentText,
                                                    colorSelector.currentText,
                                                    sizeSlider.value,
                                                    speedSlider.value,
                                                    rotationSlider.value,
                                                    rotationSpeedSlider.value,
                                                    fillKindSelector.currentIndex);

                                                shapesDemoQosSelector.setType(shapeSelector.currentText, 4)
                                                shapesDemoQosSelector.setButtonName(qsTrId("demo.shapes.publish.shape"))
                                                shapesDemoQosSelector.open()
                                            }
                                        }
                                    }
                                }

                                DetailGroup {
                                    Layout.fillWidth: true
                                    title: qsTrId("demo.shapes.subscribe.shape")

                                    ColumnLayout {
                                        anchors.fill: parent
                                        spacing: 8

                                        FieldRow {
                                            label: qsTrId("demo.shapes.shape")
                                            ComboBox {
                                                id: shapeSelectorSubscribe
                                                Layout.fillWidth: true
                                                model: ["Square", "Triangle", "Circle", "<<ALL>>"]
                                            }
                                        }
                                        Button {
                                            Layout.fillWidth: true
                                            text: qsTrId("demo.shapes.subscribe")
                                            onClicked: {
                                                shapesDemoModel.setSubscribeInfos(shapeSelectorSubscribe.currentText);
                                                shapesDemoQosSelector.setType(shapeSelectorSubscribe.currentText, 3)
                                                shapesDemoQosSelector.setButtonName(qsTrId("demo.shapes.subscribe.shape"))
                                                shapesDemoQosSelector.open()
                                            }
                                        }
                                    }
                                }
                            }
                        }

                        Item {
                            ListView {
                                id: manageList
                                objectName: "manageList"
                                anchors.fill: parent
                                clip: true
                                ScrollBar.vertical: ScrollBar {}
                                model: shapesDemoModel
                                spacing: 6

                                delegate: Card {
                                    id: manageDelegate

                                    required property int index
                                    required property string name
                                    required property string qos
                                    readonly property string qosText: qsTrId("shapes.qos.value").arg(qos)

                                    width: ListView.view.width
                                    height: 44

                                    RowLayout {
                                        anchors.fill: parent
                                        anchors.leftMargin: 10
                                        anchors.rightMargin: 8
                                        spacing: 6

                                        Label {
                                            Layout.fillWidth: true
                                            Layout.minimumWidth: 0
                                            text: manageDelegate.name
                                            color: Constants.strongTextColor
                                            elide: Text.ElideRight
                                        }
                                        HeaderButton {
                                            id: detailsButton
                                            text: qsTrId("endpoint.details")
                                            onClicked: {
                                                if (endpDetailWindow.visible) {
                                                    endpDetailWindow.raise()
                                                } else {
                                                    const position = detailsButton.mapToGlobal(width / 2, height)
                                                    endpDetailWindow.x = position.x - endpDetailWindow.width / 2
                                                    endpDetailWindow.y = position.y
                                                    endpDetailWindow.visible = true
                                                }
                                            }

                                            ThemedToolTip {
                                                visible: detailsButton.hovered
                                                delay: 200
                                                text: manageDelegate.qosText
                                            }
                                        }
                                        IconActionButton {
                                            icon: "delete"
                                            destructive: true
                                            tooltipText: qsTrId("shapes.endpoint.remove")
                                            onClicked: shapesDemoModel.removeItem(manageDelegate.index)
                                        }
                                    }

                                    EndpointDetailWindow {
                                        id: endpDetailWindow
                                        title: manageDelegate.name
                                        endpointText: manageDelegate.qosText
                                    }
                                }
                            }
                            EmptyState {
                                visible: manageList.count === 0
                                kind: "shapes"
                                text: qsTrId("shapes.manage.empty")
                            }
                        }
                    }
                }

                Rectangle {
                    id: shapesPlane
                    objectName: "shapesPlane"
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    radius: Constants.cardRadius
                    color: Constants.shapeCanvasColor
                    border.width: 1
                    border.color: shapeDemoViewId.borderColor
                    clip: true

                    Bevel {
                        sunken: true
                    }

                    Rectangle {
                        visible: shapeDemoViewId.paused
                        anchors.top: parent.top
                        anchors.right: parent.right
                        anchors.margins: 10
                        width: pausedLabel.implicitWidth + 18
                        height: 26
                        radius: 13
                        color: Constants.shapeWarningColor

                        Label {
                            id: pausedLabel
                            anchors.centerIn: parent
                            text: qsTrId("shapes.paused")
                            font.bold: true
                            color: Constants.shapeWarningTextColor
                        }
                    }

                    MouseArea {
                        anchors.fill: parent
                        onClicked: {
                            shapeDemoViewId.paused = !shapeDemoViewId.paused
                            if (shapeDemoViewId.paused) {
                                shapesDemoModel.pause()
                            } else {
                                shapesDemoModel.resume()
                            }
                        }
                    }
                }
            }
        }
    }

    Rectangle {
        anchors.bottom: parent.bottom
        anchors.right: parent.right
        anchors.rightMargin: 18
        anchors.bottomMargin: 18

        color: "transparent"

        width: 130
        height: 50

        RowLayout {
            anchors.fill: parent
            spacing: 0

            Image {
                source: "qrc:/res/images/cyclonedds.png"
                sourceSize.width: 30
                sourceSize.height: 30

            }

            /*AnimatedImage {
                id: animatedLoadingId
                source: "qrc:/res/images/spinning.gif"
                sourceSize.height: 30
                sourceSize.width: 30
                height: 30
                width: 30
            }*/

            Label {
                text: "Cyclone DDS"
            }
        }
    }

    function pastelColor(name) {
        switch (name.toLowerCase()) {
        case "blue":
            return "#336699";
        case "red":
            return "#CC3333";
        case "green":
            return "#99CC66";
        case "orange":
            return "#FF9933";
        case "yellow":
            return "#FFFF66";
        case "magenta":
            return "#CC99CC";
        case "cyan":
            return "#99CCFF";
        case "gray":
            return "#999999";
        case "lightgray":
        case "light grey":
            return "#CCCCCC";
        case "black":
            return "#333333";
        case "purple":
            return "#9966CC";
        case "transparent":
            return "transparent";
        default:
            return "#333333"; // fallback to black
        }
    }

    function hexToRgb(hex) {
        if (hex === "transparent") {
            return { r: 0, g: 0, b: 0, a: 0 };
        }
        hex = hex.replace("#", "");
        const bigint = parseInt(hex, 16);
        return {
            r: (bigint >> 16) & 255,
            g: (bigint >> 8) & 255,
            b: bigint & 255
        };
    }

    function pastelColorToQColor(name, opacity = 1.0) {
        const hex = pastelColor(name);
        const rgb = hexToRgb(hex);
        if (name === "transparent") {
            return rgb;
        }
        return Qt.rgba(rgb.r / 255, rgb.g / 255, rgb.b / 255, opacity);
    }

    Connections {
        target: shapeDemoViewId.viewHost
        function onAboutToMove() {
            shapesDemoQosSelector.close()
        }
    }

    QosSelector {
        id: shapesDemoQosSelector
        parent: shapeDemoViewId
        model: shapesDemoModel
    }
}
