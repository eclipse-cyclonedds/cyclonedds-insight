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

from PySide6.QtCore import Qt, QModelIndex, QAbstractListModel, Qt, QByteArray
from PySide6.QtCore import QObject, Property, Signal, Slot
from loguru import logger as logging
import typing
import uuid
import os
import json
from dds_access.dispatcher import DispatcherThread
from dds_access.dds_data import DdsData
from dds_access import dds_utils
from dds_access.qos_provider_utils import (
    get_qos_provider_keys,
    load_qos_from_provider,
)
from cyclonedds.core import Qos
from dds_access.datatypes.entity_type import EntityType
from module_handler import DataModelHandler
from utils.qml_utils import QmlUtils


class DatamodelModel(QAbstractListModel):

    """The types below their project. Types from the network are below a group without a name."""

    NameRole = Qt.UserRole + 1
    IsGroupRole = Qt.UserRole + 2
    # Name of the project, also for its types
    ProjectRole = Qt.UserRole + 3
    ActiveRole = Qt.UserRole + 4
    CountRole = Qt.UserRole + 5

    newDataArrived = Signal(
        str, str, str, bool, str, str, str, str, str, str, str, str, str, str,
        str, str, object
    )
    isLoadingSignal = Signal(bool)
    progressChanged = Signal()
    groupsChanged = Signal()
    requestDataType = Signal(str, int, str, str)
    newWriterSignal = Signal(str, int, str, str, object)
    newReaderSignal = Signal(str, int, str, str, object)
    qosProviderError = Signal(str)
    operationError = Signal(str)
    endpointFailed = Signal(str, str)
    # A reader or writer requested in the create dialog is ready.
    requestedEndpointCreated = Signal(bool, arguments=["isWriter"])

    def __init__(self, threads, dataModelHandler, parent=typing.Optional[QObject]) -> None:
        super().__init__()
        self.dataModelHandler: DataModelHandler = dataModelHandler
        self.dataModelHandler.isLoadingSignal.connect(self.moduleHanlderIsLoading)
        self.dataModelHandler.typesChanged.connect(self._updateRows)
        self.dataModelHandler.progressChanged.connect(self._progressChanged)
        self.dataModelHandler.operationError.connect(self.operationError.emit)

        self.ddsData = DdsData()
        self.requestDataType.connect(self.ddsData.requestDataType)
        self.ddsData.response_data_type_signal.connect(self.receiveDataType)

        self.threads = threads
        self.readerRequests = {}
        self.pendingEndpoints = {}
        self._requestedEndpoints = set()
        self._progress = 0.0
        # (project name, type name or None for the group)
        self._rows = []
        # Project name -> (active, number of types)
        self._groups = {}
        self._updateRows()

    @Slot()
    def _updateRows(self):
        """Inserts and removes only what changed, so that the list does not jump."""
        rows, groups = [], {}
        for project, names in self.dataModelHandler.rows():
            group = project.name if project else ""
            groups[group] = (project.active if project else True, len(names))
            rows.append((group, None))
            rows += [(group, name) for name in names]

        old = self._rows
        shorter = min(len(old), len(rows))
        first = next((row for row in range(shorter) if old[row] != rows[row]), shorter)
        last = next((row for row in range(shorter - first) if old[-1 - row] != rows[-1 - row]), shorter - first)
        self._groups = {**self._groups, **groups}
        if len(old) - last > first:
            self.beginRemoveRows(QModelIndex(), first, len(old) - last - 1)
            self._rows = old[:first] + old[len(old) - last:]
            self.endRemoveRows()
        if len(rows) - last > first:
            self.beginInsertRows(QModelIndex(), first, len(rows) - last - 1)
            self._rows = rows
            self.endInsertRows()
        self._groups = groups
        for row, (_, name) in enumerate(self._rows):
            if name is None:
                self.dataChanged.emit(self.index(row), self.index(row), [self.ActiveRole, self.CountRole])
        self.groupsChanged.emit()

    def activeStates(self):
        """Returns the name of each group and whether it is active."""
        return {group: active for group, (active, _) in self._groups.items()}

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole) -> typing.Any:
        if not index.isValid():
            return None
        group, name = self._rows[index.row()]
        if role == self.NameRole:
            return group if name is None else name
        if role == self.IsGroupRole:
            return name is None
        if role == self.ProjectRole:
            return group
        if role == self.ActiveRole:
            return self._groups[group][0]
        if role == self.CountRole:
            return self._groups[group][1]
        return None

    def roleNames(self) -> typing.Dict[int, QByteArray]:
        return {
            self.NameRole: b'name',
            self.IsGroupRole: b'isGroup',
            self.ProjectRole: b'project',
            self.ActiveRole: b'active',
            self.CountRole: b'typeCount',
        }

    def rowCount(self, index: QModelIndex = QModelIndex()) -> int:
        return 0 if index.isValid() else len(self._rows)

    @Slot()
    def loadModules(self):
        self.dataModelHandler.startLoading()

    @Property(bool, notify=isLoadingSignal)
    def loading(self):
        return self.dataModelHandler.isLoading

    @Property(float, notify=progressChanged)
    def progress(self):
        return self._progress

    @Slot(float)
    def _progressChanged(self, value):
        self._progress = value
        self.progressChanged.emit()

    @Slot(bool)
    def moduleHanlderIsLoading(self, loading: bool):
        self.isLoadingSignal.emit(loading)

    @Slot()
    def clear(self):
        # An import can have been started while the user was asked.
        self.dataModelHandler.whenLoaded(self.dataModelHandler.clear)

    @Slot(str, bool)
    def setProjectActive(self, name, active):
        self.dataModelHandler.whenLoaded(lambda: self.dataModelHandler.setProjectActive(name, active))

    @Slot(str, str, result=bool)
    def canRenameProject(self, name, newName):
        return self.dataModelHandler.canRenameProject(name, newName.strip())

    @Slot(str, str)
    def renameProject(self, name, newName):
        self.dataModelHandler.whenLoaded(lambda: self.dataModelHandler.renameProject(name, newName.strip()))

    @Slot(str)
    def removeProject(self, name):
        self.dataModelHandler.whenLoaded(lambda: self.dataModelHandler.removeProject(name))

    @Slot(str, str, str, bool, str, str, str, str, str, int, str, str, str, str, object)
    def onData(self, _id: str, data: str, sample_info: str, valid_data: bool,
               source_timestamp: str, transmission_time: str,
               received_timestamp: str, writer_id: str, reader_id: str,
               domain_id: int, writer_participant_id: str, topic_type: str,
               topic_name: str, instance_handle: str, sample):
        participant = None
        if domain_id in self.ddsData.the_domains:
            participant = self.ddsData.the_domains[domain_id].getParticipantByKey(
                writer_participant_id
            )

        process_name = dds_utils.getProcessName(participant)
        hostname = dds_utils.getHostname(participant)
        process_id = dds_utils.getProperty(participant, dds_utils.PIDS)
        addresses = dds_utils.getProperty(participant, dds_utils.ADDRESSES)

        self.newDataArrived.emit(
            _id, data, sample_info, valid_data, source_timestamp,
            transmission_time, received_timestamp, writer_id, reader_id,
            process_name, hostname, process_id, addresses, topic_type, topic_name,
            instance_handle, sample
        )

    @Slot()
    def shutdownEndpoints(self):
        for key in list(self.threads.keys()):
            self.threads[key].stop()
            self.threads[key].wait()
        self.threads.clear()

    @Slot(int, str, str, int, QObject)
    def setQosSelection(self, domain_id, topic_name, topic_type, entityTypeInteger, qosModel):
        logging.debug("add endpoint request" + str(domain_id) + " " + str(topic_name) + " " + str(topic_type))
        qos = qosModel.toQos()
        entityType = EntityType(entityTypeInteger)

        id = "m" + str(uuid.uuid4()).replace("-", "_")
        self._requestedEndpoints.add(id)
        self.handleEndpointCreation(id, domain_id, topic_name, topic_type, qos, entityType)

    @Slot(int, str, str, int, str, str, result=bool)
    def setQosProviderSelection(
            self, domain_id, topic_name, topic_type, entityTypeInteger,
            file_path, profile_key):
        try:
            entityType = EntityType(entityTypeInteger)
            qos = load_qos_from_provider(
                file_path, profile_key, entityType
            )
            endpointId = "m" + str(uuid.uuid4()).replace("-", "_")
            self._requestedEndpoints.add(endpointId)
            self.handleEndpointCreation(
                endpointId, domain_id, topic_name, topic_type, qos, entityType
            )
            return True
        except Exception as error:
            message = f"Failed to load QoS provider: {error}"
            logging.error(message)
            self.qosProviderError.emit(message)
            return False

    @Slot(str, int, result=list)
    def getQosProviderKeys(self, file_path, entityTypeInteger):
        return get_qos_provider_keys(
            file_path, EntityType(entityTypeInteger)
        )

    def handleEndpointCreation(self, mId, domain_id, topic_name, topic_type, qos, entityType):
        if self.dataModelHandler.hasType(topic_type):
            class_type = self.dataModelHandler.getType(topic_type)

            logging.debug(str(class_type))
            self.createEndpoint(mId, domain_id, topic_name, class_type, qos, entityType, topic_type)
        elif self.dataModelHandler.isLoading:
            self.dataModelHandler.whenLoaded(lambda: self.handleEndpointCreation(
                mId, domain_id, topic_name, topic_type, qos, entityType))
        else:
            typeRequestId = str(uuid.uuid4())
            self.readerRequests[typeRequestId] = (mId, domain_id, topic_type, topic_name, qos, entityType)
            self.requestDataType.emit(typeRequestId, domain_id, topic_type, topic_name)

    @Slot(str, int, str, str, int, str, object, object)
    def createEndpointFromTester(self, _id, domainId, topic_name, topic_type, entityType, presetName, messageRoot, allQosDict):
        try:
            logging.debug("add endpoint request" + str(domainId) + " " + str(topic_name) + " " + str(topic_type) + " with qos: " + str(allQosDict))
            dpQos = Qos()
            topicQos = Qos.fromdict(allQosDict.get("topic_qos", {}))
            endpointQos = Qos.fromdict(allQosDict.get("endpoint_qos", {}))
            pubSubQos = Qos.fromdict(allQosDict.get(
                "publisher_qos", allQosDict.get("subscriber_qos", {})
            ))
            self.handleEndpointCreation(_id, domainId, topic_name, topic_type,
                                        (dpQos, topicQos, pubSubQos, endpointQos),
                                        EntityType(entityType))
        except Exception as error:
            message = f"Failed to create endpoint '{topic_name}': {error}"
            logging.error(message)
            self.endpointFailed.emit(_id, message)
            self.operationError.emit(message)

    @Slot(str, int)
    def setQosSelectionFromFile(self, filePath: str, entityType: int):
        try:
            self._setQosSelectionFromFile(filePath, entityType)
        except Exception as error:
            message = f"Cannot import listener preset '{os.path.basename(filePath)}': {error}"
            logging.error(message)
            self.operationError.emit(message)

    def _setQosSelectionFromFile(self, filePath: str, entityType: int):
        logging.info(f"Import preset from {filePath}")
        if not os.path.isfile(filePath):
            raise FileNotFoundError(filePath)
            return

        with open(filePath, "r", encoding="utf-8") as f:
            content = f.read()
            j = json.loads(content)

            presets = j.get("presets", [])
            for preset in presets:
                _id = preset.get("id", str(uuid.uuid4()))
                domainId = preset.get("domain_id", 0)
                topic_name = preset.get("topic_name", "")
                topic_type = preset.get("topic_type", "")

                if "qos" in preset:
                    allQosDict = preset["qos"]

                    dpQos = Qos()

                    topicQos = Qos.fromdict(allQosDict.get("topic_qos", {}))
                    endpointQos = Qos.fromdict(allQosDict.get("endpoint_qos", {}))
                    pubSubQos = Qos.fromdict(allQosDict.get(
                        "publisher_qos", allQosDict.get("subscriber_qos", {})
                    ))

                    self.handleEndpointCreation(_id, domainId, topic_name, topic_type, (dpQos, topicQos, pubSubQos, endpointQos), EntityType(entityType))

    @Slot(str, object)
    def receiveDataType(self, requestId, dataType):
        request = self.readerRequests.pop(requestId, None)
        if request is None:
            return

        (_id, domain_id, topic_type, topic_name, qos, entityType) = request
        if dataType is None:
            self._requestedEndpoints.discard(_id)
            message = f"Failed to retrieve datatype '{topic_type}' from the network."
            logging.error(message)
            self.operationError.emit(message)
            return

        try:
            self.dataModelHandler.addTypeFromNetwork(topic_type, dataType)
            self.createEndpoint(_id, domain_id, topic_name, dataType, qos, entityType, topic_type)
        except Exception as error:
            self._requestedEndpoints.discard(_id)
            message = f"Failed to create endpoint '{topic_name}' for datatype '{topic_type}': {error}"
            logging.exception(message)
            self.operationError.emit(message)

    def createEndpoint(self, id, domainId: int, topicName: str, dataType, qos, entityType: EntityType, topic_type):
        logging.debug(f"add endpoint with qos: {str(qos)}")

        self.pendingEndpoints[id] = (domainId, topicName, topic_type, qos, entityType)
        if domainId in self.threads:
            self.threads[domainId].addEndpoint(id, topicName, dataType, qos, entityType)
        else:
            self.threads[domainId] = DispatcherThread(id, domainId, topicName, dataType, qos, entityType)
            self.threads[domainId].onData.connect(self.onData, Qt.ConnectionType.QueuedConnection)
            self.threads[domainId].endpointCreated.connect(self.endpointCreated)
            self.threads[domainId].endpointCreationFailed.connect(self.endpointCreationFailed)
            self.threads[domainId].start()

        logging.debug("Endpoint creation requested")

    @Slot(str)
    def endpointCreated(self, id):
        pending = self.pendingEndpoints.pop(id, None)
        if pending is None:
            return
        (domainId, topicName, topic_type, qos, entityType) = pending
        (dpQos, topicQos, pubSubQos, endpointQos) = qos
        qosDict = {
            "domain_partition_qos": dpQos.asdict(),
            "topic_qos": topicQos.asdict(),
            "endpoint_qos": endpointQos.asdict(),
            "publisher_qos": pubSubQos.asdict(),
            "subscriber_qos": pubSubQos.asdict()
        }

        # Add to Tester tab
        if entityType == EntityType.WRITER:
            self.newWriterSignal.emit(id, domainId, topicName, topic_type, qosDict)
        if entityType == EntityType.READER:
            self.newReaderSignal.emit(id, domainId, topicName, topic_type, qosDict)

        if id in self._requestedEndpoints:
            self._requestedEndpoints.discard(id)
            self.requestedEndpointCreated.emit(entityType == EntityType.WRITER)

        logging.debug("add endpoint ... DONE")

    @Slot(str, str)
    def endpointCreationFailed(self, id, message):
        self.pendingEndpoints.pop(id, None)
        self._requestedEndpoints.discard(id)
        self.endpointFailed.emit(id, message)
        self.operationError.emit(message)

    @Slot(str)
    def exportListenerPresets(self, filePath: str):
        logging.info(f"Export listener presets to {filePath}")

        exportData = { "presets": [] }
        for _, dspThread in self.threads.items():
            for (_, topic, subscriber, reader, _) in dspThread.readerData:
                exportData["presets"].append({
                    "domain_id": dspThread.domain_id,
                    "topic_name": topic.name,
                    "topic_type": topic.typename,
                    "qos": {
                        "topic_qos": topic.get_qos().asdict(),
                        "subscriber_qos": subscriber.get_qos().asdict(),
                        "endpoint_qos": reader.get_qos().asdict()
                    }
                })

        qmlUtils = QmlUtils()
        if not qmlUtils.saveFileContent(filePath, json.dumps(exportData, indent=4)):
            self.operationError.emit(f"Could not export listener presets to '{filePath}'.")
