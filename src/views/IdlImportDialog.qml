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

import QtCore
import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts

import org.eclipse.cyclonedds.insight
import "qrc:/src/views/elements"
import "qrc:/src/views/icons"
import "qrc:/src/views/selection_details"

// Selects the IDL files to import and the options of idlc.
Popup {
    id: dialog

    readonly property color labelColor: Constants.dialogSecondaryTextColor
    property string message: ""
    property bool optionsVisible: false

    function addUrls(urls) {
        message = ""
        idlImportModel.addUrls(urls)
        open()
    }

    function showProject() {
        // Keeps the cursor and a space at the end while the user edits the name.
        if (projectName.text.trim() !== idlImportModel.project)
            projectName.text = idlImportModel.project
        projectSelector.currentIndex = idlImportModel.projects.indexOf(idlImportModel.project)
    }

    function openProject(project) {
        idlImportModel.setCreateProject(false)
        idlImportModel.setProject(project)
        open()
    }

    function failureText(failed, reason) {
        return reason.length > 0 ? reason : qsTrId("idl.import.failed").arg(failed)
    }

    anchors.centerIn: parent
    modal: true
    focus: true
    closePolicy: Popup.CloseOnEscape
    width: Math.min(700, Math.max(0, parent ? parent.width - 24 : 0))
    height: Math.min(optionsVisible ? 850 : 560, Math.max(0, parent ? parent.height - 24 : 0))
    padding: 0

    onClosed: {
        message = ""
        // A running import continues and needs its files.
        if (!idlImportModel.importing)
            idlImportModel.clear()
    }

    background: Rectangle {
        radius: Constants.rounded(10)
        color: Constants.mainContentColor(rootWindow.isDarkMode)
        border.width: 1
        border.color: Constants.dialogBorderColor
        Bevel {}
    }

    Connections {
        target: idlImportModel
        function onRejected(count) {
            dialog.message = qsTrId("idl.import.invalid-files").arg(count)
        }
        function onProjectChanged() {
            dialog.showProject()
        }
        function onFinished(failed, message) {
            const success = failed === 0 && message.length === 0
            if (!dialog.opened) {
                if (!success)
                    rootWindow.showOperationError(dialog.failureText(failed, message))
            } else if (success) {
                // Files that were added during the import are not imported yet.
                if (idlImportModel.count === 0 && !idlImportModel.scanning)
                    dialog.close()
            } else {
                dialog.message = dialog.failureText(failed, message)
            }
        }
    }

    contentItem: Item {
        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 14
            spacing: 10

            RowLayout {
                Layout.fillWidth: true
                spacing: 9

                DetailBadge {
                    kind: "datatype"
                }
                Label {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    text: qsTrId("datamodel.import")
                    elide: Text.ElideRight
                    font.bold: true
                    font.pixelSize: Constants.pageTitleFontSize
                }
            }

            Label {
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                // Leaves the space to the controls in a small window.
                visible: dialog.height >= 500
                text: qsTrId("idl.import.hint")
                color: dialog.labelColor
                wrapMode: Text.Wrap
            }

            Card {
                Layout.fillWidth: true
                implicitHeight: projectContent.implicitHeight + 20
                border.color: Constants.dialogBorderColor

                ColumnLayout {
                    id: projectContent
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.margins: 10
                    spacing: 7
                    enabled: !idlImportModel.importing

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 9

                        Label {
                            text: qsTrId("idl.import.project")
                            font.bold: true
                        }
                        SegmentedControl {
                            objectName: "idlProjectMode"
                            // Without any project, there is only a new one.
                            visible: idlImportModel.projects.length > 0
                            Layout.preferredWidth: 230
                            options: [qsTrId("idl.import.project.new"), qsTrId("idl.import.project.existing")]
                            currentIndex: idlImportModel.createProject ? 0 : 1
                            onActivated: index => {
                                idlImportModel.setCreateProject(index === 0)
                                if (index === 0) {
                                    projectName.forceActiveFocus()
                                    projectName.selectAll()
                                }
                            }
                        }
                        TextField {
                            id: projectName
                            objectName: "idlProjectName"
                            visible: idlImportModel.createProject
                            Layout.fillWidth: true
                            Layout.minimumWidth: 0
                            selectByMouse: true
                            placeholderText: qsTrId("idl.import.project.name")
                            Accessible.name: qsTrId("idl.import.project.name")
                            Component.onCompleted: text = idlImportModel.project
                            onTextEdited: idlImportModel.setProject(text)
                        }
                        ComboBox {
                            id: projectSelector
                            objectName: "idlProject"
                            visible: !idlImportModel.createProject
                            Layout.fillWidth: true
                            Layout.minimumWidth: 0
                            model: idlImportModel.projects
                            Accessible.name: qsTrId("idl.import.project")
                            Component.onCompleted: dialog.showProject()
                            // A new model selects its first entry afterwards.
                            onModelChanged: Qt.callLater(dialog.showProject)
                            onActivated: index => idlImportModel.setProject(textAt(index))
                        }
                    }
                    Label {
                        objectName: "idlProjectHint"
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0
                        text: idlImportModel.projectExists
                              ? qsTrId("idl.import.project.exists").arg(idlImportModel.project)
                              : idlImportModel.createProject ? qsTrId("idl.import.project.new.hint")
                                                             : qsTrId("idl.import.project.existing.hint")
                        color: idlImportModel.projectExists ? Constants.errorColor : Constants.hintTextColor
                        wrapMode: Text.Wrap
                    }
                }
            }

            Card {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumHeight: dialog.optionsVisible ? 70 : 120
                border.color: Constants.dialogBorderColor

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 10
                    spacing: 8

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 6
                        enabled: !idlImportModel.importing

                        HeaderButton {
                            objectName: "addIdlFiles"
                            symbol: "plus"
                            text: qsTrId("idl.import.add.files")
                            onClicked: fileDialog.open()
                        }
                        HeaderButton {
                            objectName: "addIdlFolder"
                            symbol: "plus"
                            text: qsTrId("idl.import.add.folder")
                            onClicked: folderDialog.open()
                        }
                        Label {
                            Layout.fillWidth: true
                            Layout.minimumWidth: 0
                            horizontalAlignment: Text.AlignRight
                            elide: Text.ElideRight
                            color: dialog.labelColor
                            text: idlImportModel.scanning ? qsTrId("idl.import.scanning")
                                  : idlImportModel.count > 0 ? qsTrId("idl.import.count").arg(idlImportModel.count) : ""
                        }
                        HeaderButton {
                            objectName: "removeIdlFiles"
                            visible: idlImportModel.count > 0
                            symbol: "delete"
                            text: qsTrId("idl.import.remove.all")
                            onClicked: {
                                dialog.message = ""
                                idlImportModel.clear()
                            }
                        }
                    }

                    ListView {
                        id: fileList
                        objectName: "idlFileList"
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        boundsBehavior: Flickable.StopAtBounds
                        model: idlImportModel
                        ScrollBar.vertical: ScrollBar {}

                        Label {
                            anchors.centerIn: parent
                            visible: fileList.count === 0 && !idlImportModel.scanning
                            width: parent.width - 20
                            horizontalAlignment: Text.AlignHCenter
                            wrapMode: Text.Wrap
                            color: Constants.hintTextColor
                            text: qsTrId("idl.drop")
                        }

                        delegate: Item {
                            id: fileRow
                            required property int index
                            required property string name
                            required property string folder
                            required property string error

                            width: fileList.width
                            height: fileContent.implicitHeight + 8

                            ColumnLayout {
                                id: fileContent
                                anchors.left: parent.left
                                anchors.right: parent.right
                                anchors.rightMargin: 12
                                anchors.verticalCenter: parent.verticalCenter
                                spacing: 3

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 7

                                    NavigationIcon {
                                        Layout.preferredWidth: 13
                                        Layout.preferredHeight: 13
                                        lineWidth: 1.3
                                        symbol: "datatype"
                                        iconColor: fileRow.error.length > 0 ? Constants.errorColor
                                                                            : Constants.placeholderTextColor
                                    }
                                    Label {
                                        Layout.maximumWidth: fileContent.width * 0.6
                                        text: fileRow.name
                                        elide: Text.ElideMiddle
                                    }
                                    Label {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0
                                        text: fileRow.folder
                                        elide: Text.ElideMiddle
                                        color: Constants.placeholderTextColor
                                    }
                                    SidebarIconButton {
                                        enabled: !idlImportModel.importing
                                        symbol: "close"
                                        toolTipText: qsTrId("idl.import.remove")
                                        onClicked: idlImportModel.remove(fileRow.index)
                                    }
                                }
                                TextEdit {
                                    visible: fileRow.error.length > 0
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0
                                    Layout.leftMargin: 20
                                    text: fileRow.error
                                    textFormat: TextEdit.PlainText
                                    readOnly: true
                                    selectByMouse: true
                                    wrapMode: TextEdit.Wrap
                                    color: Constants.errorColor
                                    font.pixelSize: Constants.bodyFontSize
                                }
                            }
                        }
                    }
                }
            }

            Card {
                Layout.fillWidth: true
                // Shrinks in a small window, where its content scrolls.
                Layout.fillHeight: true
                Layout.preferredHeight: optionsHeader.implicitHeight + 20
                                        + (dialog.optionsVisible ? optionsGrid.implicitHeight + 8 : 0)
                Layout.minimumHeight: dialog.optionsVisible ? 70 : Layout.preferredHeight
                Layout.maximumHeight: Layout.preferredHeight
                objectName: "idlOptions"
                border.color: Constants.dialogBorderColor

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 10
                    spacing: 8

                    Item {
                        id: optionsHeader
                        objectName: "idlOptionsHeader"
                        Layout.fillWidth: true
                        implicitHeight: optionsTitle.implicitHeight
                        activeFocusOnTab: true
                        Accessible.role: Accessible.Button
                        Accessible.name: optionsTitle.text
                        Accessible.onPressAction: toggle()
                        Keys.onSpacePressed: toggle()

                        function toggle() {
                            dialog.optionsVisible = !dialog.optionsVisible
                        }

                        ChevronIcon {
                            id: optionsChevron
                            width: 12
                            height: 12
                            anchors.verticalCenter: parent.verticalCenter
                            iconColor: optionsTitle.color
                            direction: dialog.optionsVisible ? "down" : "right"
                        }
                        Label {
                            id: optionsTitle
                            anchors.left: optionsChevron.right
                            anchors.leftMargin: 6
                            text: qsTrId("idl.import.options")
                            font.bold: true
                            font.underline: optionsHeader.activeFocus
                        }
                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: optionsHeader.toggle()
                        }
                    }

                    ScrollView {
                        id: optionsScroll
                        visible: dialog.optionsVisible
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        contentWidth: availableWidth
                        clip: true

                        GridLayout {
                            id: optionsGrid
                            width: optionsScroll.availableWidth
                            enabled: !idlImportModel.importing
                            columns: 2
                            columnSpacing: 12
                            rowSpacing: 7

                            Label {
                                Layout.columnSpan: 2
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0
                                text: qsTrId("idl.import.options.hint")
                                color: Constants.hintTextColor
                                wrapMode: Text.Wrap
                            }

                            Label {
                                text: qsTrId("idl.import.extensibility")
                                color: dialog.labelColor
                            }
                            ComboBox {
                                objectName: "idlExtensibility"
                                model: idlImportModel.extensibilities
                                currentIndex: idlImportModel.extensibilities.indexOf(idlImportModel.extensibility)
                                Accessible.name: qsTrId("idl.import.extensibility")
                                onActivated: index => idlImportModel.extensibility = idlImportModel.extensibilities[index]
                            }

                            Flow {
                                Layout.columnSpan: 2
                                Layout.fillWidth: true
                                spacing: 8

                                CheckBox {
                                    text: qsTrId("idl.import.case")
                                    checked: idlImportModel.caseSensitive
                                    onToggled: idlImportModel.caseSensitive = checked
                                }
                                CheckBox {
                                    objectName: "idlNested"
                                    text: qsTrId("idl.import.nested")
                                    checked: idlImportModel.nested
                                    onToggled: idlImportModel.nested = checked
                                }
                                CheckBox {
                                    text: qsTrId("idl.import.keylist")
                                    checked: idlImportModel.keylist
                                    onToggled: idlImportModel.keylist = checked
                                }
                                CheckBox {
                                    text: qsTrId("idl.import.unions")
                                    checked: idlImportModel.legacyUnionIds
                                    onToggled: idlImportModel.legacyUnionIds = checked
                                }
                            }

                            Label {
                                text: qsTrId("idl.import.defines")
                                color: dialog.labelColor
                            }
                            TextField {
                                objectName: "idlDefines"
                                Layout.fillWidth: true
                                placeholderText: "NAME OTHER=1"
                                text: idlImportModel.defines
                                Accessible.name: qsTrId("idl.import.defines")
                                onTextEdited: idlImportModel.defines = text
                            }

                            Label {
                                Layout.alignment: Qt.AlignTop
                                Layout.topMargin: 6
                                text: qsTrId("idl.import.include")
                                color: dialog.labelColor
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 2

                                Repeater {
                                    model: idlImportModel.includeDirs

                                    RowLayout {
                                        required property int index
                                        required property string modelData
                                        Layout.fillWidth: true

                                        Label {
                                            Layout.fillWidth: true
                                            Layout.minimumWidth: 0
                                            text: parent.modelData
                                            elide: Text.ElideMiddle
                                        }
                                        SidebarIconButton {
                                            symbol: "close"
                                            toolTipText: qsTrId("idl.import.remove")
                                            onClicked: idlImportModel.removeIncludeDir(parent.index)
                                        }
                                    }
                                }
                                HeaderButton {
                                    symbol: "plus"
                                    text: qsTrId("idl.import.add.folder")
                                    onClicked: includeDialog.open()
                                }
                            }

                            Label {
                                text: qsTrId("idl.import.additional")
                                color: dialog.labelColor
                            }
                            TextField {
                                objectName: "idlAdditional"
                                Layout.fillWidth: true
                                placeholderText: "-W no-eof-newline"
                                text: idlImportModel.additional
                                Accessible.name: qsTrId("idl.import.additional")
                                onTextEdited: idlImportModel.additional = text
                            }
                            Label {
                                objectName: "idlReserved"
                                visible: idlImportModel.reservedArguments.length > 0
                                Layout.columnSpan: 2
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0
                                wrapMode: Text.Wrap
                                color: Constants.errorColor
                                text: qsTrId("idl.import.reserved").arg(idlImportModel.reservedArguments)
                            }

                            Label {
                                Layout.alignment: Qt.AlignTop
                                text: qsTrId("idl.import.command")
                                color: dialog.labelColor
                            }
                            TextEdit {
                                objectName: "idlCommand"
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0
                                text: idlImportModel.command
                                textFormat: TextEdit.PlainText
                                readOnly: true
                                selectByMouse: true
                                wrapMode: TextEdit.Wrap
                                color: Constants.strongTextColor
                            }
                        }
                    }
                }
            }

            Label {
                objectName: "idlImportMessage"
                visible: dialog.message.length > 0
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                text: dialog.message
                textFormat: Text.PlainText
                wrapMode: Text.Wrap
                maximumLineCount: 4
                elide: Text.ElideRight
                color: Constants.errorColor
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 6

                HeaderButton {
                    objectName: "resetIdlOptions"
                    visible: dialog.optionsVisible && !idlImportModel.optionsAreDefault && !idlImportModel.importing
                    symbol: "reset"
                    text: qsTrId("idl.import.options.reset")
                    onClicked: idlImportModel.resetOptions()
                }
                ProgressBar {
                    visible: idlImportModel.importing
                    Layout.fillWidth: true
                    Layout.minimumWidth: 40
                    value: datamodelRepoModel.progress
                }
                Label {
                    visible: idlImportModel.importing
                    color: dialog.labelColor
                    text: Math.round(datamodelRepoModel.progress * 100) + " %"
                }
                Item {
                    visible: !idlImportModel.importing
                    Layout.fillWidth: true
                }
                Button {
                    objectName: "cancelIdlImport"
                    text: qsTrId("general.cancel")
                    Layout.preferredHeight: 30
                    onClicked: {
                        if (idlImportModel.importing)
                            idlImportModel.cancel()
                        else
                            dialog.close()
                    }
                }
                Button {
                    visible: idlImportModel.importing
                    text: qsTrId("idl.import.background")
                    Layout.preferredHeight: 30
                    onClicked: dialog.close()
                }
                Button {
                    objectName: "startIdlImport"
                    visible: !idlImportModel.importing
                    enabled: idlImportModel.canStart
                    text: qsTrId("idl.import.start")
                    highlighted: true
                    Layout.preferredHeight: 30
                    onClicked: {
                        dialog.message = ""
                        idlImportModel.start()
                    }
                }
            }
        }

        IdlDropArea {
            enabled: !IS_MOBILE && !idlImportModel.importing
            onUrlsDropped: urls => dialog.addUrls(urls)
        }
    }

    FileDialog {
        id: fileDialog
        title: qsTrId("datamodel.import")
        currentFolder: StandardPaths.standardLocations(StandardPaths.HomeLocation)[0]
        fileMode: FileDialog.OpenFiles
        nameFilters: [qsTrId("idl.import.filter")]
        onAccepted: dialog.addUrls(selectedFiles)
    }
    FolderDialog {
        id: folderDialog
        title: qsTrId("datamodel.import")
        currentFolder: StandardPaths.standardLocations(StandardPaths.HomeLocation)[0]
        onAccepted: dialog.addUrls([selectedFolder])
    }
    FolderDialog {
        id: includeDialog
        title: qsTrId("idl.import.include")
        currentFolder: StandardPaths.standardLocations(StandardPaths.HomeLocation)[0]
        onAccepted: idlImportModel.addIncludeDir(selectedFolder)
    }
}
