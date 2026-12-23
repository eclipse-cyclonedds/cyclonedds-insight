"""
 * Copyright(c) 2024 Sven Trittler
 *
 * This program and the accompanying materials are made available under the
 * terms of the Eclipse Public License v. 2.0 which is available at
 * http://www.eclipse.org/legal/epl-2.0, or the Eclipse Distribution License
 * v. 1.0 which is available at
 * http://www.eclipse.org/org/documents/edl-v10.php.
 *
 * SPDX-License-Identifier: EPL-2.0 OR BSD-3-Clause
"""

from PySide6 import QtCore
from PySide6.QtCore import QStandardPaths, QDir, QObject, Slot, Signal, QFile, QFileInfo, QUrl, QTemporaryDir
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QColor, QPalette, Qt
from loguru import logger as logging
import os
import uuid
import sys
from enum import Enum
from dds_access import dds_data
import requests


class QmlUtils(QObject):

    aboutToQuit = Signal()
    requestDdsDataJsonSignal = Signal(str)
    operationError = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)

        self._hasThemeColors = False
        self.ddsDataJsonRequests = {}
        self.dds_data = dds_data.DdsData()
        self.requestDdsDataJsonSignal.connect(self.dds_data.requestDdsDataToJson, Qt.ConnectionType.QueuedConnection)
        self.dds_data.response_dds_data_json_signal.connect(self.providedDdsDataJson, Qt.ConnectionType.QueuedConnection)

    @Slot(int)
    def setColorScheme(self, scheme):
        QApplication.styleHints().setColorScheme(Qt.ColorScheme(scheme))

    @Slot("QVariantMap")
    def setThemeColors(self, colors):
        """Colors the standard controls and windows like the theme.

        Without colors they get the ones of the system again.
        """
        if not colors and not self._hasThemeColors:
            return
        self._hasThemeColors = bool(colors)

        palette = QPalette()
        if colors:
            Role = QPalette.ColorRole
            for role, name in {
                Role.Window: "background", Role.WindowText: "text",
                Role.Base: "background", Role.AlternateBase: "surface", Role.Text: "text",
                Role.Button: "control", Role.ButtonText: "controlText",
                Role.ToolTipBase: "surface", Role.ToolTipText: "text",
                Role.PlaceholderText: "secondaryText",
                Role.Highlight: "accent", Role.HighlightedText: "onAccent",
                Role.Accent: "accent", Role.Link: "info",
            }.items():
                palette.setColor(role, QColor(colors[name]))
            if "field" in colors:
                palette.setColor(Role.Base, QColor(colors["field"]))
            for role in (Role.WindowText, Role.Text, Role.ButtonText):
                disabled = QColor(colors["text"])
                disabled.setAlphaF(0.4)
                palette.setColor(QPalette.ColorGroup.Disabled, role, disabled)
        QApplication.setPalette(palette)

    @Slot(str, result=str)
    def loadFileContent(self, file_path: str) -> str:
        file_path = self.removeFilePrefix(file_path)

        if not os.path.isfile(file_path):
            message = f"File does not exist: {file_path}"
            logging.error(message)
            self.operationError.emit(message)
            return ""

        try:
            with open(file_path, 'r', encoding='utf-8') as file:
                content = file.read()
                return content
        except Exception as e:
            message = f"Could not read file '{file_path}': {e}"
            logging.error(message)
            self.operationError.emit(message)
            return ""

    @Slot(str, str, result=bool)
    def saveFileContent(self, file_path, content):
        file_path = self.removeFilePrefix(file_path)
        if not os.path.isfile(file_path):
            message = f"Cannot save file because it does not exist: {file_path}"
            logging.error(message)
            self.operationError.emit(message)
            return False
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(content)
            logging.info(f"Saved content to file: {file_path}")
            return True
        except Exception as e:
            message = f"Could not write file '{file_path}': {e}"
            logging.error(message)
            self.operationError.emit(message)
            return False

    @Slot(result=str)
    def getUserHome(self):
        return os.path.expanduser("~")

    @Slot(str, result=bool)
    def isValidFile(self, path):
        file_info = QFileInfo(self.removeFilePrefix(path))
        return file_info.exists() and file_info.isFile()

    @Slot(QUrl, result=str)
    def toLocalFile(self, uri):
        return uri.toLocalFile()

    @Slot(QUrl, result=bool)
    def createFileFromQUrl(self, url):
        path = url.toLocalFile()
        file = QFile(path)
        info = QFileInfo(file)
        if not info.exists():
            dir_path = info.absolutePath()
            if not QDir().mkpath(dir_path):
                message = f"Could not create folder: {dir_path}"
                logging.error(message)
                self.operationError.emit(message)
                return False

            if file.open(QFile.WriteOnly):
                logging.debug(f"Created new file: {path}")
                file.close()
            else:
                message = f"Could not create file: {path}"
                logging.error(message)
                self.operationError.emit(message)
                return False
        else:
            logging.info(f"File already exists: {path}")
        return True

    def removeFilePrefix(self, file_path: str) -> str:
        if file_path.startswith("file://"):
            return file_path[7:]
        return file_path

    @Slot(str)
    def exportDdsDataAsJson(self, filePath):
        logging.info("Request export dds data as json ...")
        reqId = str(uuid.uuid4())
        self.ddsDataJsonRequests[reqId] = filePath
        self.requestDdsDataJsonSignal.emit(reqId)

    @Slot(str, str,)
    def providedDdsDataJson(self, reqId, content):
        if reqId in self.ddsDataJsonRequests.keys():
            self.saveFileContent(self.ddsDataJsonRequests[reqId], content)
