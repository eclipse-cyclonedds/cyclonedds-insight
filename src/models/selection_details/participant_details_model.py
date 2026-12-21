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

from PySide6.QtCore import Qt, QAbstractItemModel, Qt, Slot, Signal
from dds_access import dds_data
from dds_access.dds_utils import getVendorShortName, getVendorPicture
import uuid


class ParticipantDetailsModel(QAbstractItemModel):

    updateQosSignal = Signal(str)
    updateVersionInfoSignal = Signal(str, str, str)
    updateVendorSignal = Signal(str, str)
    requestParticipantByKeySignal = Signal(str, int, str)

    def __init__(self, parent=None):
        super(ParticipantDetailsModel, self).__init__(parent)

        self.requestIds = set()
        self.domainId = -1

        self.dds_data = dds_data.DdsData()

        # self to dds_data
        self.requestParticipantByKeySignal.connect(self.dds_data.requestParticipantByKey, Qt.ConnectionType.QueuedConnection)
        # From dds_data to self
        self.dds_data.response_participant_by_key.connect(self.receive_participant, Qt.ConnectionType.QueuedConnection)
        self.dds_data.response_participant_version_info.connect(self.receive_version_info, Qt.ConnectionType.QueuedConnection)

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

        self.updateVendorSignal.emit(getVendorShortName(participant), getVendorPicture(participant))

        split = "Qos:\n"
        for idx, q in enumerate(participant.qos):
            split += "  " + str(q)
            if idx < len(participant.qos) - 1:
                split += "\n"

        self.updateQosSignal.emit(split)

    @Slot(str, object)
    def receive_version_info(self, requestId: str, versionInfo):
        if requestId not in self.requestIds:
            return
        self.requestIds.discard(requestId)
        versionInfo = versionInfo or {}
        # The vendor id the participant announces is more reliable than the
        # vendor guessed from its GUID prefix
        if versionInfo.get("vendorShortName"):
            self.updateVendorSignal.emit(versionInfo["vendorShortName"], versionInfo.get("vendorPicture", ""))
        self.updateVersionInfoSignal.emit(versionInfo.get("vendorName", ""),
                                          versionInfo.get("version", ""),
                                          versionInfo.get("protocolVersion", ""))
