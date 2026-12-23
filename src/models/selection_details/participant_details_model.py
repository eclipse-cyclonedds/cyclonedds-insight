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

from PySide6.QtCore import QAbstractItemModel, QDateTime, Property, QSaveFile, Qt, QUrl, Slot, Signal
from PySide6.QtNetwork import QNetworkReply
from loguru import logger as logging
from dds_access import dds_data
from dds_access.dds_utils import getAppName
from models.monitor_poller import ANSWER_TIMEOUT, createMonitorManager, createMonitorRequest, getMonitorAddress
import json
import re
import uuid


class ParticipantDetailsModel(QAbstractItemModel):

    updateQosSignal = Signal(str)
    requestParticipantByKeySignal = Signal(str, int, str)
    monitorChanged = Signal()
    monitorDataReceived = Signal(str) # suggested file name
    monitorFailed = Signal(str, str) # address, error: unreachable, timeout or invalid
    operationError = Signal(str)

    def __init__(self, parent=None):
        super(ParticipantDetailsModel, self).__init__(parent)

        self.requestIds = set()
        self.domainId = -1
        self.appName = ""
        self.monitorAddress = None
        self.monitorData = b""
        self.manager = None
        self.reply = None

        self.dds_data = dds_data.DdsData()

        # self to dds_data
        self.requestParticipantByKeySignal.connect(self.dds_data.requestParticipantByKey, Qt.ConnectionType.QueuedConnection)
        # From dds_data to self
        self.dds_data.response_participant_by_key.connect(self.receive_participant, Qt.ConnectionType.QueuedConnection)

    @Slot(int, str)
    def start(self, domainId, pkey):
        self.domainId = domainId
        reqId = str(uuid.uuid4())
        self.requestIds.add(reqId)
        self.requestParticipantByKeySignal.emit(reqId, self.domainId, pkey)

    @Slot(str, int, object)
    def receive_participant(self, requestId: str, participant):
        if participant is None or requestId not in self.requestIds:
            return

        self.appName = getAppName(participant)
        self.monitorAddress = getMonitorAddress(participant)
        self.monitorChanged.emit()

        split = "Qos:\n"
        for idx, q in enumerate(participant.qos):
            split += "  " + str(q)
            if idx < len(participant.qos) - 1:
                split += "\n"

        self.updateQosSignal.emit(split)

    hasMonitor = Property(bool, lambda self: self.monitorAddress is not None, notify=monitorChanged)
    monitorLoading = Property(bool, lambda self: self.reply is not None, notify=monitorChanged)

    @Slot()
    def requestMonitorData(self):
        """Requests the JSON of the debug monitor once."""
        if self.monitorAddress is None or self.reply is not None:
            return
        if self.manager is None:
            self.manager = createMonitorManager(self)
        request = createMonitorRequest(self.monitorAddress)
        request.setTransferTimeout(int(ANSWER_TIMEOUT * 1000))
        self.reply = self.manager.get(request)
        self.reply.finished.connect(self._onMonitorReply)
        self.monitorChanged.emit()

    @Slot()
    def _onMonitorReply(self):
        reply = self.reply
        self.reply = None
        reply.deleteLater()
        self.monitorChanged.emit()

        Error = QNetworkReply.NetworkError
        error = ""
        if reply.error() in (Error.OperationCanceledError, Error.TimeoutError):
            error = "timeout"
        elif reply.error() != Error.NoError:
            error = "unreachable"
        else:
            try:
                # Indented, because it is one single line otherwise.
                self.monitorData = json.dumps(json.loads(bytes(reply.readAll())), indent=2, ensure_ascii=False).encode()
            except ValueError as e:
                logging.warning(f"Invalid answer of the debug monitor: {e}")
                error = "invalid"
        if error:
            address = "{}:{}".format(*self.monitorAddress)
            logging.warning(f"No data of the debug monitor {address}: {error} {reply.errorString()}")
            self.monitorFailed.emit(address, error)
            return

        name = re.sub(r"[^\w.-]+", "_", self.appName)
        self.monitorDataReceived.emit(f"{name}_{QDateTime.currentDateTime().toString('yyyyMMdd-HHmmss')}.json")

    @Slot(QUrl, result=bool)
    def saveMonitorData(self, url):
        """Saves the data that was requested last."""
        file = QSaveFile(url.toLocalFile())
        if file.open(QSaveFile.OpenModeFlag.WriteOnly) and file.write(self.monitorData) == len(self.monitorData) and file.commit():
            logging.info(f"Saved the data of the debug monitor to {file.fileName()}")
            return True
        message = f"Could not write file '{file.fileName()}': {file.errorString()}"
        logging.error(message)
        self.operationError.emit(message)
        return False
