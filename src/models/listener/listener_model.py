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

from PySide6.QtCore import Qt, QModelIndex, QAbstractListModel, Qt, QByteArray, QStandardPaths, QFile, QDir, QThread, Property
from PySide6.QtCore import QObject, Signal, Slot
from loguru import logger as logging
import os
import sys
import importlib
import copy
from pathlib import Path
import uuid
import glob
from dataclasses import dataclass
import typing
from dds_access.dispatcher import DispatcherThread
from cyclonedds.core import Qos, Policy
from cyclonedds.util import duration
import types
from PySide6.QtQml import qmlRegisterType
from models.data_tree_model import DataTreeModel, DataTreeNode
from utils.qml_utils import QmlUtils

import json


@dataclass
class ReaderData:
    id: str
    domainId: int
    topic_name: str
    topic_type: str
    qos: object
    stopped: bool
    isChecked: bool


class ListenerModel(QAbstractListModel):
    IdRole = Qt.UserRole + 1
    TopicNameRole = Qt.UserRole + 2
    TopicTypeRole = Qt.UserRole + 3
    StoppedRole = Qt.UserRole + 4
    IsCheckedRole = Qt.UserRole + 5

    createEndpointSignal = Signal(str, int, str, str, int, str, object, object)
    allCheckedChanged = Signal()
    countChanged = Signal()
    allStoppedChanged = Signal()
    # Reader IDs whose messages are to be shown or hidden.
    visibilityChanged = Signal(list, bool)

    def __init__(self, threads, parent=None):
        super().__init__(parent)

        self.threads = threads
        self.readers = {}
        self.rowsInserted.connect(lambda *_: self.countChanged.emit())
        self.rowsRemoved.connect(lambda *_: self.countChanged.emit())
        self.modelReset.connect(self.countChanged.emit)
        self.countChanged.connect(self.allStoppedChanged.emit)
        self.dataChanged.connect(lambda *_: self.allStoppedChanged.emit())

    @Property(int, notify=countChanged)
    def count(self):
        return len(self.readers)

    def rowCount(self, parent=QModelIndex()):
        if parent.isValid():
            return 0
        return len(self.readers.keys())

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None

        _id = list(self.readers.keys())[index.row()]
        item = self.readers[_id]

        if role == self.IdRole:
            return _id
        if role == self.TopicNameRole:
            return item.topic_name
        if role == self.TopicTypeRole:
            return "Domain: " + str(item.domainId) + " | " + item.topic_type
        if role == self.StoppedRole:
            return item.stopped
        if role == self.IsCheckedRole:
            return item.isChecked

        return None

    def flags(self, index):
        if not index.isValid():
            return Qt.ItemIsEnabled
        return Qt.ItemIsEnabled | Qt.ItemIsSelectable | Qt.ItemIsEditable

    def roleNames(self):
        return {
            self.IdRole: b"readerId",
            self.TopicNameRole: b"topicName",
            self.TopicTypeRole: b"topicType",
            self.StoppedRole: b"stoppedReader",
            self.IsCheckedRole: b"isChecked"
        }

    def _row_for_id(self, _id: str):
        try:
            return list(self.readers.keys()).index(_id)
        except ValueError:
            return -1

    @Property(bool, notify=allCheckedChanged)
    def allChecked(self):
        return bool(self.readers) and all(reader.isChecked for reader in self.readers.values())

    @Property(bool, notify=allStoppedChanged)
    def allStopped(self):
        return bool(self.readers) and all(reader.stopped for reader in self.readers.values())

    def isDomainStopped(self, domainId: int):
        return all(reader.stopped for reader in self.readers.values() if reader.domainId == domainId)

    def isDomainChecked(self, domainId: int):
        return all(reader.isChecked for reader in self.readers.values() if reader.domainId == domainId)

    @Slot(int, str, result=str)
    def endpointIdForGuid(self, domainId: int, guid: str):
        thread = self.threads.get(domainId)
        readerId = thread.endpointIdForGuid(guid) if thread else ""
        return readerId if readerId in self.readers else ""

    @Slot(int, str)
    def deleteEndpoint(self, domainId: int, guid: str):
        readerId = self.endpointIdForGuid(domainId, guid)
        if readerId:
            self.deleteReader(readerId)

    @Slot(str)
    def deleteReader(self, _id: str):
        if _id in self.readers:
            logging.info(f"Delete reader {_id}")
            for key in self.threads:
                self.threads[key].deleteReader(_id)
            row = self._row_for_id(_id)
            self.beginRemoveRows(QModelIndex(), row, row)
            del self.readers[_id]
            self.endRemoveRows()
            self.allCheckedChanged.emit()

    @Slot(str)
    def startReader(self, _id: str):
        if _id in self.readers:
            logging.info(f"Start reader {_id}")
            readItem = self.readers[_id]
            self.createEndpointSignal.emit(_id, readItem.domainId, readItem.topic_name, readItem.topic_type, 3, "", {}, copy.deepcopy(readItem.qos))
            self.readers[_id].stopped = False
            row = self._row_for_id(_id)
            index = self.index(row, 0)
            self.dataChanged.emit(index, index, [self.StoppedRole])

    @Slot(str)
    def stopReader(self, _id: str):
        if _id in self.readers:
            logging.info(f"Stop reader {_id}")
            for key in self.threads:
                self.threads[key].deleteReader(_id)
            self.readers[_id].stopped = True
            row = self._row_for_id(_id)
            index = self.index(row, 0)
            self.dataChanged.emit(index, index, [self.StoppedRole])

    @Slot()
    def stopAllReaders(self):
        logging.info(f"Stop all readers")
        for key in self.readers:
            if not self.readers[key].stopped:
                self.stopReader(key)

    @Slot()
    def startAllReaders(self):
        logging.info(f"Start all readers")
        for key in self.readers:
            if self.readers[key].stopped:
                self.startReader(key)

    @Slot(int, bool)
    def setDomainStopped(self, domainId: int, stopped: bool):
        logging.info(f"Set stopped state of readers in domain {domainId} to {stopped}")
        for key, reader in list(self.readers.items()):
            if reader.domainId == domainId and reader.stopped != stopped:
                self.stopReader(key) if stopped else self.startReader(key)

    @Slot()
    def deleteAllReaders(self):
        logging.info(f"Delete all readers")
        for key in self.threads:
            self.threads[key].deleteAllReaders()
        self.beginResetModel()
        self.readers.clear()
        self.endResetModel()
        self.allCheckedChanged.emit()

    @Slot(str, bool)
    def setChecked(self, _id: str, checked: bool):
        logging.info(f"Set checked state of reader {_id} to {checked}")
        self._set_checked([_id], checked)

    @Slot(int, bool)
    def setDomainChecked(self, domainId: int, checked: bool):
        logging.info(f"Set checked state of readers in domain {domainId} to {checked}")
        self._set_checked([key for key, reader in self.readers.items()
                           if reader.domainId == domainId], checked)

    @Slot(bool)
    def setAllChecked(self, checked: bool):
        logging.info(f"Set checked state of all readers to {checked}")
        self._set_checked(list(self.readers), checked)

    def _set_checked(self, ids, checked: bool):
        changed = [key for key in ids
                   if key in self.readers and self.readers[key].isChecked != checked]
        if not changed:
            return
        for key in changed:
            self.readers[key].isChecked = checked
        self.dataChanged.emit(self.index(0, 0), self.index(self.rowCount() - 1, 0), [self.IsCheckedRole])
        self.allCheckedChanged.emit()
        self.visibilityChanged.emit(changed, checked)

    @Slot(str, int, str, str, object)
    def addReader(self, id: str, domainId, topic_name, topic_type: str, qos):
        logging.info("AddReader to ListenerModel")
        if id in self.readers:
            # Restarting a reader keeps its messages hidden.
            checked = self.readers[id].isChecked
            self.readers[id] = ReaderData(id, domainId, topic_name, topic_type, qos, False, checked)
            row = self._row_for_id(id)
            index = self.index(row, 0)
            self.dataChanged.emit(index, index, [
                self.TopicNameRole,
                self.TopicTypeRole,
                self.StoppedRole,
                self.IsCheckedRole
            ])
            self.allCheckedChanged.emit()
            return

        row = self.rowCount()
        self.beginInsertRows(QModelIndex(), row, row)
        self.readers[id] = ReaderData(id, domainId, topic_name, topic_type, qos, False, True)
        self.endInsertRows()
        self.allCheckedChanged.emit()
