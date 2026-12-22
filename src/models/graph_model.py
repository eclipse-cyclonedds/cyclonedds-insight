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

from PySide6.QtCore import Qt, QAbstractItemModel, Slot, Signal, QThread, QTimer
from cyclonedds.builtin import DcpsParticipant
from loguru import logger as logging
from dds_access import dds_utils
from threading import Lock
import uuid
import time
import os
import sys
import requests
import socket
import math
from utils.platform_utils import IS_MOBILE

if not IS_MOBILE:
    import psutil

from dds_access import dds_data
from dds_access.dds_utils import getAppName, getHostname, getVendorShortName, getVendorPicture, getProperty, DEBUG_MONITORS


class GraphStatisticThread(QThread):

    onData = Signal(int, str, str, float)
    error = Signal(str)

    def __init__(self, parent=None):
        super().__init__()
        self.running = False
        self.paused = False
        self.mutex = Lock()
        self.pollIntervalSeconds = 3
        self.dgbPorts = {}
        self.dgbPortsRequest = {}
        self.dgbPortChangeRequest = False

    def pollData(self):
        logging.debug("GraphStatisticThread: Polling data")

        # reset current counters for this poll
        sent_bytes = {}
        received_bytes = {}
        already_processed_ip_port = []

        for participant_key in self.dgbPorts.keys():

            if not self.running:
                return # fast exit

            (ip, port, _, _) = self.dgbPorts[participant_key]
            if f"{ip}:{port}" in already_processed_ip_port:
                continue
            already_processed_ip_port.append(f"{ip}:{port}")

            json_data = {}
            try:
                url = "http://" + ip + ":" + port + "/"
                response = requests.get(url, timeout=(3, 5), verify=False, headers={'Connection': 'close'})
                response.raise_for_status()
                json_data = response.json()
                # logging.trace(json.dumps(json_data, indent=4))
            except Exception as e:
                logging.error(str(e))
                continue

            if "participants" in json_data:
                for participant in json_data["participants"]:
                    pKeyCurrent = dds_utils.normalizeGuid(participant["guid"])
                    if pKeyCurrent not in self.dgbPorts:
                        continue

                    (_, _, nodeKey, domainId) = self.dgbPorts[pKeyCurrent]
                    if domainId not in sent_bytes.keys():
                        sent_bytes[domainId] = {}
                        received_bytes[domainId] = {}

                    if "writers" in participant:
                        for writer in participant["writers"]:
                            if "sent_bytes" in writer:
                                if nodeKey in sent_bytes[domainId]:
                                    sent_bytes[domainId][nodeKey] += writer["sent_bytes"]
                                else:
                                    sent_bytes[domainId][nodeKey] = writer["sent_bytes"]

                    if "readers" in participant:
                        for reader in participant["readers"]:
                            if "received_bytes" in reader:
                                if nodeKey in received_bytes[domainId]:
                                    received_bytes[domainId][nodeKey] += reader["received_bytes"]
                                else:
                                    received_bytes[domainId][nodeKey] = reader["received_bytes"]

        # Calculate bytes per second for sent and received
        bps_sent = {}
        bps_received = {}

        current_time = time.monotonic()
        if not hasattr(self, "last_poll_time"):
            self.last_poll_time = current_time
            self.last_sent_bytes = {k: v.copy() for k, v in sent_bytes.items()}
            self.last_received_bytes = {k: v.copy() for k, v in received_bytes.items()}
            return

        elapsed = current_time - self.last_poll_time
        for domain_id in sent_bytes:
            bps_sent[domain_id] = {}
            for nodeKey in sent_bytes[domain_id]:
                # The first value of a process is its total, not a speed.
                prev = self.last_sent_bytes.get(domain_id, {}).get(nodeKey)
                if prev is None:
                    continue
                curr = sent_bytes[domain_id][nodeKey]
                bps_sent[domain_id][nodeKey] = max(0, (curr - prev)) / elapsed if elapsed > 0 else 0

        for domain_id in received_bytes:
            bps_received[domain_id] = {}
            for nodeKey in received_bytes[domain_id]:
                prev = self.last_received_bytes.get(domain_id, {}).get(nodeKey)
                if prev is None:
                    continue
                curr = received_bytes[domain_id][nodeKey]
                bps_received[domain_id][nodeKey] = max(0, (curr - prev)) / elapsed if elapsed > 0 else 0

        self.last_poll_time = current_time
        self.last_sent_bytes = {k: v.copy() for k, v in sent_bytes.items()}
        self.last_received_bytes = {k: v.copy() for k, v in received_bytes.items()}

        for domain_id in bps_sent.keys():
            for nodeKey in bps_sent[domain_id].keys():
                self.onData.emit(domain_id, nodeKey, "sent", bps_sent[domain_id][nodeKey])

        for domain_id in bps_received.keys():
            for nodeKey in bps_received[domain_id].keys():
                self.onData.emit(domain_id, nodeKey, "recv", bps_received[domain_id][nodeKey])

    def run(self):
        self.running = True

        start_time = time.monotonic()
        while self.running:
            if not self.paused and time.monotonic() - start_time >= self.pollIntervalSeconds:
                with self.mutex:
                    if self.dgbPortChangeRequest:
                        self.dgbPorts = self.dgbPortsRequest.copy()
                        self.dgbPortChangeRequest = False
                    self.pollData()

                start_time = time.monotonic()  # reset the timer
            else:
                time.sleep(0.1) # fast exit

    def stop(self):
        self.running = False

    def setDbgPorts(self, dgbPorts):
        with self.mutex:
            self.dgbPortsRequest = dgbPorts.copy()
            self.dgbPortChangeRequest = True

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
        # The speeds of all processes arrive one after another.
        self.speedsTimer = QTimer(self)
        self.speedsTimer.setSingleShot(True)
        self.speedsTimer.setInterval(50)
        self.speedsTimer.timeout.connect(self.publishSpeeds)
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
        self.graphStatistics = GraphStatisticThread(self)
        self.graphStatistics.onData.connect(self.onGraphStatisticsData, Qt.ConnectionType.QueuedConnection)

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
        dbg_mon_str: str = getProperty(participant, DEBUG_MONITORS)
        splitProtoAdr = dbg_mon_str.split("/")
        if len(splitProtoAdr) > 0:
            if splitProtoAdr[0] == "tcp":
                splitIpPort = splitProtoAdr[1].split(":")
                if len(splitIpPort) > 1:
                    ip = splitIpPort[0]
                    port = splitIpPort[1]
                    self.dgbPorts[str(participant.key)] = (ip, port, nodeKey, domain_id)
        
        self.graphStatistics.setDbgPorts(self.dgbPorts)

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
        self.graphStatistics.setDbgPorts(self.dgbPorts)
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
            self.dgbPorts = {key: value for key, value in self.dgbPorts.items() if value[3] != domainId}
            self.graphStatistics.setDbgPorts(self.dgbPorts)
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

    @Slot(int, str, str, float)
    def onGraphStatisticsData(self, domain_id: int, nodeKey: str, t: str, bps: float):
        logging.debug(f"GraphModel: onGraphStatisticsData domain_id: {domain_id}, nodeKey: {nodeKey}, bps: {bps}")
        self.updateEdgeSignal.emit(f"Domain {domain_id}", nodeKey, t, bps)
        if self.graphStatistics.running:
            sent, received = self.speeds.get((nodeKey, domain_id), (0.0, 0.0))
            self.speeds[(nodeKey, domain_id)] = (bps, received) if t == "sent" else (sent, bps)
            if not self.speedsTimer.isActive():
                self.speedsTimer.start()

    @Slot()
    def start(self):
        if not self.graphStatistics.isRunning():
            logging.debug("Starting GraphStatistics thread")
            self.graphStatistics.start()
        else:
            logging.warning("GraphStatistics thread is already running.")

    @Slot(int)
    def setUpdateInterval(self, seconds: int):
        self.graphStatistics.pollIntervalSeconds = seconds

    @Slot(bool)
    def setPaused(self, paused: bool):
        # Unlike stop(), this does not wait for a running request.
        self.graphStatistics.paused = paused

    @Slot()
    def stop(self):
        logging.debug("Stopping GraphStatistics thread")
        self.graphStatistics.stop()
        self.graphStatistics.wait()
        self.speeds = {}
        self.publishSpeeds()
        logging.debug("GraphStatistics thread stopped")
