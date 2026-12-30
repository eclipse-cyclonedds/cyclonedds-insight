"""
 * Copyright(c) 2026 Sven Trittler
 *
 * This program and the accompanying materials are made available under the
 * terms of the Eclipse Public License v. 2.0 which is available at
 * http://www.eclipse.org/legal/epl-2.0, or the Eclipse Distribution License
 * v. 1.0 which is available at
 * http://www.eclipse.org/org/documents/edl-v10.php.
 *
 * SPDX-License-Identifier: EPL-2.0 OR BSD-3-Clause
"""

import os

from PySide6.QtCore import (Property, QAbstractListModel, QByteArray, QDir, QModelIndex, QProcess, QSettings, Qt,
                            QUrl, Signal, Slot)

from dds_access.idl_sources import IdlSource, find_idl_files, is_idl_file
from dds_access.idlc import EXTENSIBILITIES, IdlcOptions
from utils.preset_io import PresetJob

# Options as they are edited and saved. Lists are text, defines and arguments as in a shell.
DEFAULTS = {
    "extensibility": "final",
    "caseSensitive": True,
    "nested": False,
    "keylist": False,
    "legacyUnionIds": False,
    "defines": "",
    "additional": "",
    "includeDirs": "",
}


class IdlImportModel(QAbstractListModel):
    """The files and the idlc options of the import dialog."""

    NameRole = Qt.ItemDataRole.UserRole + 1
    FolderRole = Qt.ItemDataRole.UserRole + 2
    ErrorRole = Qt.ItemDataRole.UserRole + 3

    countChanged = Signal()
    scanningChanged = Signal()
    importingChanged = Signal()
    optionsChanged = Signal()
    # Number of files that are no IDL files, or folders without any
    rejected = Signal(int)
    # Number of failed files and the message, if the import as a whole failed
    finished = Signal(int, str, arguments=["failed", "message"])

    def __init__(self, dataModelHandler, parent=None):
        super().__init__(parent)
        self.dataModelHandler = dataModelHandler
        self.dataModelHandler.importFinished.connect(self._importFinished)
        self._sources = []
        self._errors = {}
        self._importing = False
        self._scan = None
        self._pendingScans = []
        self._closed = False
        settings = QSettings()
        self._options = {key: settings.value(f"idlc/{key}", default, type=type(default))
                         for key, default in DEFAULTS.items()}
        if self._options["extensibility"] not in EXTENSIBILITIES:
            self._options["extensibility"] = DEFAULTS["extensibility"]

    # Files

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._sources)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or index.row() >= len(self._sources):
            return None
        source = self._sources[index.row()]
        if role in (self.NameRole, Qt.ItemDataRole.DisplayRole):
            return QDir.toNativeSeparators(source.name)
        if role == self.FolderRole:
            return QDir.toNativeSeparators(source.root or os.path.dirname(source.path))
        if role == self.ErrorRole:
            return self._errors.get(source.path, "")
        return None

    def roleNames(self):
        return {
            self.NameRole: QByteArray(b"name"),
            self.FolderRole: QByteArray(b"folder"),
            self.ErrorRole: QByteArray(b"error"),
        }

    @Property(int, notify=countChanged)
    def count(self):
        return len(self._sources)

    @Property(bool, notify=scanningChanged)
    def scanning(self):
        return self._scan is not None

    @Property(bool, notify=importingChanged)
    def importing(self):
        return self._importing

    @Slot(list)
    def addUrls(self, urls):
        """Adds files, and all IDL files of folders. Large folders are searched in the background."""
        paths, rejected = [], 0
        for url in urls:
            path = QUrl(url).toLocalFile()
            if path and (os.path.isdir(path) or is_idl_file(path)):
                paths.append(path)
            else:
                rejected += 1
        if rejected:
            self.rejected.emit(rejected)
        if not paths or self._closed:
            return
        if all(not os.path.isdir(path) for path in paths):
            self._addSources(find_idl_files(paths))
            return
        self._pendingScans.append(paths)
        self._startScan()

    def _startScan(self):
        if self._scan is not None or not self._pendingScans:
            return
        paths = self._pendingScans.pop(0)

        def scan(progress, check):
            return find_idl_files(paths, job.isInterruptionRequested)

        job = PresetJob(scan, self)
        self._scan = job
        self._scan.finished.connect(self._scanned)
        self.scanningChanged.emit()
        self._scan.start()

    @Slot()
    def _scanned(self):
        if self._scan is None:
            return
        job, self._scan = self._scan, None
        sources = job.result or []
        interrupted = job.isInterruptionRequested()
        job.deleteLater()
        if not interrupted:
            self._addSources(sources)
            if not sources:
                self.rejected.emit(1)
        self._startScan()
        self.scanningChanged.emit()

    def _addSources(self, sources):
        known = {source.path for source in self._sources}
        new = [source for source in sources if source.path not in known]
        if new:
            self.beginInsertRows(QModelIndex(), len(self._sources), len(self._sources) + len(new) - 1)
            self._sources += new
            self.endInsertRows()
            self.countChanged.emit()

    @Slot(int)
    def remove(self, row):
        if 0 <= row < len(self._sources) and not self._importing:
            self.beginRemoveRows(QModelIndex(), row, row)
            self._errors.pop(self._sources.pop(row).path, None)
            self.endRemoveRows()
            self.countChanged.emit()

    @Slot()
    def clear(self):
        if self._importing:
            return
        self._stopScan()
        self._setSources([], {})

    def _setSources(self, sources, errors):
        self.beginResetModel()
        self._sources, self._errors = sources, errors
        self.endResetModel()
        self.countChanged.emit()

    def _stopScan(self):
        self._pendingScans.clear()
        if self._scan is not None:
            self._scan.requestInterruption()

    # Options

    def _option(key):
        def get(self):
            return self._options[key]

        def set_(self, value):
            if self._options[key] != value:
                self._options[key] = value
                QSettings().setValue(f"idlc/{key}", value)
                self.optionsChanged.emit()

        return get, set_

    extensibility = Property(str, *_option("extensibility"), notify=optionsChanged)
    caseSensitive = Property(bool, *_option("caseSensitive"), notify=optionsChanged)
    nested = Property(bool, *_option("nested"), notify=optionsChanged)
    keylist = Property(bool, *_option("keylist"), notify=optionsChanged)
    legacyUnionIds = Property(bool, *_option("legacyUnionIds"), notify=optionsChanged)
    defines = Property(str, *_option("defines"), notify=optionsChanged)
    additional = Property(str, *_option("additional"), notify=optionsChanged)
    _includeText = Property(str, *_option("includeDirs"), notify=optionsChanged)
    del _option

    @Property(list, constant=True)
    def extensibilities(self):
        return list(EXTENSIBILITIES)

    @Property(list, notify=optionsChanged)
    def includeDirs(self):
        return [folder for folder in self._options["includeDirs"].split("\n") if folder]

    @Slot(QUrl)
    def addIncludeDir(self, url):
        folder = QDir.toNativeSeparators(url.toLocalFile())
        if folder and folder not in self.includeDirs:
            self._includeText = "\n".join([*self.includeDirs, folder])

    @Slot(int)
    def removeIncludeDir(self, index):
        folders = self.includeDirs
        if 0 <= index < len(folders):
            del folders[index]
            self._includeText = "\n".join(folders)

    @Property(bool, notify=optionsChanged)
    def optionsAreDefault(self):
        return self._options == DEFAULTS

    @Slot()
    def resetOptions(self):
        for key, default in DEFAULTS.items():
            self._options[key] = default
            QSettings().remove(f"idlc/{key}")
        self.optionsChanged.emit()

    def options(self):
        defines = [define.removeprefix("-D") for define in QProcess.splitCommand(self._options["defines"])]
        return IdlcOptions(
            extensibility=self._options["extensibility"],
            case_sensitive=self._options["caseSensitive"],
            nested=self._options["nested"],
            keylist=self._options["keylist"],
            legacy_union_ids=self._options["legacyUnionIds"],
            defines=tuple(define for define in defines if define),
            include_dirs=tuple(self.includeDirs),
            additional=self._options["additional"],
        )

    @Property(str, notify=optionsChanged)
    def command(self):
        """The options as they are given to idlc, to be shown to the user."""
        options = self.options()
        arguments = options.arguments()
        for folder in options.include_dirs:
            arguments += ["-I", folder]
        return " ".join(["idlc", *(f'"{argument}"' if " " in argument else argument for argument in arguments)])

    @Property(str, notify=optionsChanged)
    def reservedArguments(self):
        return " ".join(self.options().reserved())

    # Import

    @Slot()
    def start(self):
        if self._importing or self.scanning or not self._sources or self.reservedArguments:
            return
        self._importing = True
        self._errors = {}
        self._emitErrorsChanged()
        self.importingChanged.emit()
        self.dataModelHandler.importIdl(list(self._sources), self.options())

    @Slot()
    def cancel(self):
        if self._importing:
            self.dataModelHandler.cancelImport()

    @Slot(object)
    def _importFinished(self, result):
        """Failed files stay in the list, so that the user can fix and import them again."""
        errors = {path: message for path, message in result.errors.items() if path}
        message = result.errors.get("", "")
        if not result.cancelled and not message:
            known = {source.path for source in self._sources}
            sources = [source for source in self._sources if source.path in errors]
            # Included files are imported as well, although the user did not add them.
            sources += [IdlSource(path) for path in errors if path not in known]
            self._setSources(sources, errors)
        else:
            self._errors = errors
            self._emitErrorsChanged()
        self._importing = False
        self.importingChanged.emit()
        if not result.cancelled:
            self.finished.emit(len(errors), message)

    def _emitErrorsChanged(self):
        if self._sources:
            self.dataChanged.emit(self.index(0), self.index(len(self._sources) - 1), [self.ErrorRole])

    def shutdown(self):
        self._closed = True
        self._stopScan()
        if self._scan is not None:
            self._scan.wait()
