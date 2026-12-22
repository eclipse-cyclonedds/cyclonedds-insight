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

from PySide6.QtCore import Qt, QAbstractItemModel, Slot, Signal, QTimer
from cyclonedds.builtin import DcpsParticipant
from loguru import logger as logging
from dds_access import dds_utils
import uuid
import os
import sys
import socket
import math
from utils.platform_utils import IS_MOBILE

if not IS_MOBILE:
    import psutil

from dds_access import dds_data
from dds_access.dds_utils import getAppName, getHostname, getVendorShortName, getVendorPicture
from models.monitor_poller import MonitorClient, getMonitorAddress


def addSpeeds(entries, participants):
    """Adds up the sent and received bytes per second of each process in each domain."""
    speeds = {}
    for entry in entries:
        info = participants.get(entry.participant)
        if info is None:
            continue
        for index, name in enumerate(("sent_bytes_per_second", "received_bytes_per_second")):
            if name in entry.values:
                speeds.setdefault((info[1], info[2]), [0.0, 0.0])[index] += entry.values[name]
    return {key: tuple(value) for key, value in speeds.items()}


class GraphModel(QAbstractItemModel):

    requestParticipants = Signal(str)
    requestDomainIds = Signal(str)
    requestGraphEndpoints = Signal(str, int)

    newNodeSignal = Signal(str, str, str, str, str, str)
    removeNodeSignal = Signal(str, str)
    removeEdgeBetweenNodes = Signal(str, str)
    updateEdgeSignal = Signal(str, str, str, float)
    nodeStatisticsSignal = Signal(str, int, int, int, float, float)
    nodeStatisticsUpdated = Signal()
    nodeSpeedsUpdated = Signal()

    def __init__(self, parent=None):
        super(GraphModel, self).__init__(parent)
        logging.debug(f"New instance GraphModel: {str(self)} id: {id(self)}")

        self.domain_id = -1
        self.currentRequestId = str(uuid.uuid4())
        self.appNames = {}
        self.domainIds = {}
        self.ignoreSelf = False
        self.endpoints = {}
        self.participantNodes = {}
        self.nodeStatistics = {}
        self.speeds = {} # node key, domain -> sent, received
        self.statisticsTimer = QTimer(self)
        self.statisticsTimer.setSingleShot(True)
        self.statisticsTimer.setInterval(100)
        self.statisticsTimer.timeout.connect(self.publishNodeStatistics)

        hostName = socket.gethostname()
        if IS_MOBILE:
            self.selfName = f"{hostName}:{dds_utils.formatProcessName(sys.executable)}:{os.getpid()}"
        else:
            proc = psutil.Process()
            self.selfName = f"{hostName}:{dds_utils.formatProcessName(proc.exe())}:{proc.pid}"

        self.dds_data = dds_data.DdsData()

        # self to dds_data
        self.requestParticipants.connect(self.dds_data.requestParticipants, Qt.ConnectionType.QueuedConnection)
        self.requestDomainIds.connect(self.dds_data.requestDomainIds, Qt.ConnectionType.QueuedConnection)
        self.requestGraphEndpoints.connect(self.dds_data.requestGraphEndpoints, Qt.ConnectionType.QueuedConnection)

        # From dds_data to self
        self.dds_data.new_participant_signal.connect(self.newParticipantSlot, Qt.ConnectionType.QueuedConnection)
        self.dds_data.removed_participant_signal.connect(self.removedParticipantSlot, Qt.ConnectionType.QueuedConnection)
        self.dds_data.response_participants_signal.connect(self.response_participants_slot, Qt.ConnectionType.QueuedConnection)
        self.dds_data.new_domain_signal.connect(self.newDomainSlot, Qt.ConnectionType.QueuedConnection)
        self.dds_data.removed_domain_signal.connect(self.removedDomainSlot, Qt.ConnectionType.QueuedConnection)
        self.dds_data.response_domain_ids_signal.connect(self.responseDomainIdsSlot, Qt.ConnectionType.QueuedConnection)
        self.dds_data.new_endpoint_signal.connect(self.newEndpointSlot, Qt.ConnectionType.QueuedConnection)
        self.dds_data.removed_endpoint_signal.connect(self.removedEndpointSlot, Qt.ConnectionType.QueuedConnection)
        self.dds_data.response_graph_endpoints_signal.connect(self.responseGraphEndpointsSlot, Qt.ConnectionType.QueuedConnection)

        self.dgbPorts = {}
        self.speedsStarted = False
        self.speedsPaused = False
        self.monitorClient = MonitorClient(addSpeeds)
        self.monitorClient.data.connect(self.onSpeeds)

    def acceptDomainId(self, domain_id: int):
        return self.domain_id == -1 or self.domain_id == domain_id

    @Slot(int, bool, bool)
    def setDomainId(self, domain_id: int, ignoreSelf: bool, speedEnabled: bool):

        logging.debug(f"init graph model {id(self)}")

        self.domain_id = domain_id
        self.ignoreSelf = ignoreSelf

        self.endpoints = {}
        self.participantNodes = {}
        self.nodeStatistics = {}
        self.speeds = {}
        self.appNames = {}
        self.domainIds = {}
        self.currentRequestId = str(uuid.uuid4())

        self.requestDomainIds.emit(self.currentRequestId)
        self.requestParticipants.emit(self.currentRequestId)
        self.requestGraphEndpoints.emit(self.currentRequestId, domain_id)

        if speedEnabled:
            self.start()

    @Slot(int)
    def newDomainSlot(self, domain_id: int):
        if not self.acceptDomainId(domain_id):
            return
        
        domainIdStr = f"Domain {domain_id}"
        if domain_id not in self.domainIds.keys():
            self.domainIds[domain_id] = []
            self.newNodeSignal.emit(domainIdStr, domainIdStr, "", "", "", "")
            self.scheduleNodeStatistics()

    @Slot(str, int, object)
    def response_participants_slot(self, request_id: str, domain_id: int, participants):
        if request_id != self.currentRequestId:
            return

        for participant in participants:
            self.newParticipant(domain_id, participant)

    @Slot(int, DcpsParticipant)
    def newParticipantSlot(self, domain_id: int, participant: DcpsParticipant):
        self.newParticipant(domain_id, participant)

    def newParticipant(self, domain_id: int, participant: DcpsParticipant):

        if not self.acceptDomainId(domain_id):
            return

        appName: str = getAppName(participant)
        host: str = getHostname(participant)
        nodeKey = f"{host}:{appName}"

        if nodeKey == self.selfName and self.ignoreSelf:
            if (domain_id, str(participant.key)) in self.participantNodes:
                self.removedParticipantSlot(domain_id, str(participant.key))
            return

        domainIdStr = f"Domain {domain_id}"
        participantKey = str(participant.key)
        previousNode = self.participantNodes.get((domain_id, participantKey))
        if previousNode and previousNode != nodeKey:
            self.removeParticipantFromApps(domain_id, participantKey)
        self.participantNodes[(domain_id, participantKey)] = nodeKey

        if domain_id not in self.domainIds.keys():
            self.domainIds[domain_id] = [str(participant.key)]
            self.newNodeSignal.emit(domainIdStr, domainIdStr, "", "", "", "")
        else:
            if str(participant.key) not in self.domainIds[domain_id]:
                self.domainIds[domain_id].append(str(participant.key))

        if nodeKey not in self.appNames.keys():
            self.appNames[nodeKey] = {
                domain_id: [str(participant.key)]
            }
        else:
            if domain_id not in self.appNames[nodeKey]:
                self.appNames[nodeKey][domain_id] = [str(participant.key)]
            else:
                if participantKey not in self.appNames[nodeKey][domain_id]:
                    self.appNames[nodeKey][domain_id].append(participantKey)

        self.newNodeSignal.emit(nodeKey, appName, domainIdStr, host, getVendorShortName(participant), getVendorPicture(participant))
        self.scheduleNodeStatistics()

        # Extracting debug monitor address
        address = getMonitorAddress(participant)
        if address is not None:
            self.dgbPorts[participantKey] = (address, nodeKey, domain_id)
            self.monitorClient.setParticipants(self.dgbPorts)

    @Slot(int, str)
    def removedParticipantSlot(self, domainId: int, participantKey: str):
        self.participantNodes.pop((domainId, participantKey), None)
        self.endpoints = {key: value for key, value in self.endpoints.items()
                          if not (key[0] == domainId and value[0] == participantKey)}
        if participantKey in self.domainIds.get(domainId, []):
            self.domainIds[domainId].remove(participantKey)
        self.removeParticipantFromApps(domainId, participantKey)
        if participantKey in self.dgbPorts:
            del self.dgbPorts[participantKey]
        self.monitorClient.setParticipants(self.dgbPorts)
        self.scheduleNodeStatistics()

    def removeParticipantFromApps(self, domainId, participantKey):
        toBeRemovedApps = []
        for appName in list(self.appNames.keys()):
            if domainId in self.appNames[appName]:
                if participantKey in self.appNames[appName][domainId]:
                    self.appNames[appName][domainId].remove(participantKey)

                    # Check if appName is present in any other domain with participants
                    found_in_other_domain = any(
                        domain != domainId and len(self.appNames[appName][domain]) > 0
                        for domain in self.appNames[appName]
                    )
                    if not found_in_other_domain:
                        if len(self.appNames[appName][domainId]) == 0:
                            toBeRemovedApps.append(appName)

                    if len(self.appNames[appName][domainId]) == 0:
                        self.removeEdgeBetweenNodes.emit(appName, f"Domain {domainId}")

        for remApp in toBeRemovedApps:
            if remApp in self.appNames.keys():
                del self.appNames[remApp]
                self.removeNodeSignal.emit(remApp, "")

    @Slot(int)
    def removedDomainSlot(self, domainId: int):
        if domainId in self.domainIds.keys():
            for nodeKey in list(self.appNames):
                if domainId not in self.appNames[nodeKey]:
                    continue
                del self.appNames[nodeKey][domainId]
                self.removeEdgeBetweenNodes.emit(nodeKey, f"Domain {domainId}")
                if not any(self.appNames[nodeKey].values()):
                    del self.appNames[nodeKey]
                    self.removeNodeSignal.emit(nodeKey, "")
            self.participantNodes = {key: value for key, value in self.participantNodes.items()
                                     if key[0] != domainId}
            self.endpoints = {key: value for key, value in self.endpoints.items() if key[0] != domainId}
            self.dgbPorts = {key: value for key, value in self.dgbPorts.items() if value[2] != domainId}
            self.monitorClient.setParticipants(self.dgbPorts)
            del self.domainIds[domainId]
            self.removeNodeSignal.emit(f"Domain {domainId}", "")
            self.scheduleNodeStatistics()

    @Slot(str, list)
    def responseDomainIdsSlot(self, requestId: str, domainIds):
        if requestId != self.currentRequestId:
            return

        for domainId in domainIds:
            if self.acceptDomainId(domainId):
                if domainId not in self.domainIds.keys():
                    self.domainIds[domainId] = []
                    domainIdStr = f"Domain {domainId}"
                    self.newNodeSignal.emit(domainIdStr, domainIdStr, "", "", "", "")
        self.scheduleNodeStatistics()

    def scheduleNodeStatistics(self):
        # Coalesce discovery bursts, while still updating during continuous traffic.
        if not self.statisticsTimer.isActive():
            self.statisticsTimer.start()

    @Slot(str, int, object)
    def newEndpointSlot(self, requestId, domainId, data):
        if requestId or not self.acceptDomainId(domainId):
            return
        endpoint = data.endpoint
        self.endpoints[(domainId, str(endpoint.key))] = (
            str(endpoint.participant_key), str(endpoint.topic_name))
        self.scheduleNodeStatistics()

    @Slot(str, int, object)
    def responseGraphEndpointsSlot(self, requestId, domainId, endpoints):
        if requestId != self.currentRequestId or not self.acceptDomainId(domainId):
            return
        for key, participant, topic in endpoints:
            self.endpoints[(domainId, key)] = (participant, topic)
        self.scheduleNodeStatistics()

    @Slot(int, str)
    def removedEndpointSlot(self, domainId, endpointKey):
        if self.endpoints.pop((domainId, endpointKey), None) is not None:
            self.scheduleNodeStatistics()

    @Slot()
    def publishNodeStatistics(self):
        counts = {key: [0, set(), 0] for key in self.appNames}
        for domain in self.domainIds:
            counts[f"Domain {domain}"] = [0, set(), 0]
        for (domain, participant), nodeKey in self.participantNodes.items():
            for key in (nodeKey, f"Domain {domain}"):
                counts[key][0] += 1
        for (domain, _), (participant, topic) in self.endpoints.items():
            nodeKey = self.participantNodes.get((domain, participant))
            if nodeKey is None:
                continue  # Endpoints may arrive before their participant metadata.
            for key in (nodeKey, f"Domain {domain}"):
                counts[key][1].add((domain, topic))
                counts[key][2] += 1

        # Compare processes with processes, and domains with domains. Logarithmic
        # scaling keeps small nodes readable beside very large installations.
        domainKeys = {f"Domain {domain}" for domain in self.domainIds}
        maxima = {False: [0, 0, 0], True: [0, 0, 0]}
        metrics = {key: (value[0], len(value[1]), value[2]) for key, value in counts.items()}
        for key, values in metrics.items():
            maximum = maxima[key in domainKeys]
            for index, value in enumerate(values):
                maximum[index] = max(maximum[index], value)
        for key, values in metrics.items():
            maximum = maxima[key in domainKeys]
            ratios = [math.log1p(value) / math.log1p(top) if top else 0
                      for value, top in zip(values, maximum)]
            available = sum(top > 0 for top in maximum)
            combined = sum(ratios) / available if available else 0
            # A single participant uses the unweighted base size, even when it
            # is the largest node. Only additional participants increase size.
            participantRatio = math.log(values[0]) / math.log(maximum[0]) if values[0] > 1 else 0
            self.nodeStatisticsSignal.emit(key, *values, 1 + 0.85 * participantRatio, 1 + 0.85 * combined)
        self.nodeStatistics = metrics
        self.nodeStatisticsUpdated.emit()
        self.publishSpeeds()

    @Slot()
    def publishSpeeds(self):
        # Without the processes that have left a domain.
        self.speeds = {key: speeds for key, speeds in self.speeds.items()
                       if self.appNames.get(key[0], {}).get(key[1])}
        self.nodeSpeedsUpdated.emit()

    @Slot(result="QVariantMap")
    def nodeSpeeds(self):
        """The sent and received bytes per second of each process, and of all processes of a domain."""
        result = {}
        for (nodeKey, domain), speeds in self.speeds.items():
            for key in (nodeKey, f"Domain {domain}"):
                total = result.setdefault(key, {"sent": 0.0, "received": 0.0})
                total["sent"] += speeds[0]
                total["received"] += speeds[1]
        return result

    @Slot(int, result=list)
    def nodeStatisticsRows(self, metric):
        if metric not in (0, 1, 2, 3, 4, 5):
            return []
        speeds = self.nodeSpeeds() if metric > 3 else {}

        def value(key, values):
            if metric > 3: # Nodes without a speed are the last ones.
                return speeds[key]["sent" if metric == 4 else "received"] if key in speeds else -1.0
            return sum(values) if metric == 3 else values[metric]

        rows = [{"key": key, "value": value(key, values),
                 "participants": values[0], "topics": values[1], "endpoints": values[2]}
                for key, values in self.nodeStatistics.items()]
        return sorted(rows, key=lambda row: (-row["value"], row["key"].casefold()))

    @Slot(object)
    def onSpeeds(self, speeds):
        # A process that no longer answers has no speed.
        for key in self.speeds.keys() - speeds.keys():
            self.updateEdge(key, 0.0, 0.0)
        for key, (sent, received) in speeds.items():
            self.updateEdge(key, sent, received)
        self.speeds = speeds
        self.publishSpeeds()

    def updateEdge(self, key, sent, received):
        (nodeKey, domain_id) = key
        if self.appNames.get(nodeKey, {}).get(domain_id):
            self.updateEdgeSignal.emit(f"Domain {domain_id}", nodeKey, "sent", sent)
            self.updateEdgeSignal.emit(f"Domain {domain_id}", nodeKey, "recv", received)

    def updateMonitorClient(self):
        if self.speedsStarted and not self.speedsPaused:
            self.monitorClient.setParticipants(self.dgbPorts)
            self.monitorClient.start()
        else:
            self.monitorClient.stop()

    @Slot()
    def start(self):
        self.speedsStarted = True
        self.updateMonitorClient()

    @Slot(int)
    def setUpdateInterval(self, seconds: int):
        self.monitorClient.setInterval(seconds)

    @Slot(bool)
    def setPaused(self, paused: bool):
        self.speedsPaused = paused
        self.updateMonitorClient()

    @Slot()
    def stop(self):
        self.speedsStarted = False
        self.updateMonitorClient()
        self.speeds = {}
        self.publishSpeeds()
