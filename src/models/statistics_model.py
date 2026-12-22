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

from PySide6.QtCore import Qt, QModelIndex, QObject, QThread, Signal, Slot, Property, QAbstractTableModel, QLocale, QSortFilterProxyModel
from PySide6.QtGui import QColor
from loguru import logger as logging
import uuid
import requests
import json
from dds_access import dds_data
from cyclonedds.builtin import DcpsParticipant
from dds_access import dds_utils
from dds_access.dds_utils import getProperty, DEBUG_MONITORS, getAppName, getHostname
import random
import colorsys
import datetime
import time
from threading import Lock


# The charts in the order in which they are shown.
VALUE_UNITS = {
    "sent_bytes": "bytes",
    "received_bytes": "bytes",
    "samples_per_second": "Samples/s",
    "unread_samples": "Samples",
    "time_throttled": "ms",
    "throttle_count": "Events",
    "discarded_bytes": "bytes",
    "rexmit_bytes": "bytes",
    "rexmit_count": "Samples",
    "rexmit_lost_count": "Samples",
    "n_acks_received": "ACKNACK",
    "n_nacks_received": "ACKNACK",
    "n_reliable_readers": "Matched"
}


class PollingThread(QThread):

    onData = Signal(str, object, object)
    error = Signal(str)

    def __init__(self, parent=None):
        super().__init__()
        self.running = False
        self.mutex = Lock()
        self.color_mapping = {}
        self.last_samples = {} # writer -> sequence number, time
        self.pollIntervalSeconds = 3
        self.aggregateBy = "writer"
        self.aggregateByRequest = self.aggregateBy
        self.dgbPorts = {}
        self.dgbPortsRequest = self.dgbPorts
        self.dgbPortChangeRequest = False

    def getRandomColor(self):
        h = random.random()
        s = random.uniform(0.5, 1.0)  # not too gray
        v = random.uniform(0.7, 1.0)  # not too dark
        r, g, b = colorsys.hsv_to_rgb(h, s, v)
        return (int(r * 255), int(g * 255), int(b * 255))

    def poll(self):
        logging.trace("Debug monitor timer triggered")

        values = {name: {} for name in VALUE_UNITS}
        seen_writers = set()

        already_processed_ip_port = []
        for participant_key in self.dgbPorts.keys():
            (ip, port, _, _, _) = self.dgbPorts[participant_key]
            if f"{ip}:{port}" in already_processed_ip_port:
                logging.trace(f"skip {ip}:{port} - already processed.")
                continue
            already_processed_ip_port.append(f"{ip}:{port}")

            json_data = {}
            try:
                url = "http://" + ip + ":" + port + "/"
                logging.trace(f"Downloading JSON from: {url}")
                headers = {
                    'Connection': 'close'
                }
                response = requests.get(url, timeout=(3, 5), verify=False, headers=headers)
                logging.trace(f"Response code: {str(response.status_code)}")
                response.raise_for_status()
                json_data = response.json()
                # logging.trace(json.dumps(json_data, indent=4))
            except Exception as e:
                logging.error(str(e))
                self.error.emit("[" + datetime.datetime.now().isoformat() + "] " + url + " " + str(e))
                continue

            self.addValues(values, json_data, participant_key, time.monotonic(), seen_writers)

        self.last_samples = {guid: last for guid, last in self.last_samples.items() if guid in seen_writers}
        for name, aggregated in values.items():
            self.onData.emit(name, aggregated, self.color_mapping.copy())

    def addValues(self, values, json_data, polled_participant, received_at, seen_writers):
        """Adds the values of one process to the aggregated ones."""

        def add(name, key, value):
            if value is None:
                return
            if key not in self.color_mapping:
                self.color_mapping[key] = self.getRandomColor()
            values[name][key] = values[name].get(key, 0) + value

        def keyFor(participant_key, endpoint, endpoint_guid):
            if self.aggregateBy in ("writer", "reader"):
                # Values of readers do not belong to one writer, so each reader has its own.
                return endpoint_guid
            if self.aggregateBy == "topic":
                return endpoint.get("topic", "undefined")
            if self.aggregateBy == "participant":
                return participant_key
            (_, _, appName, host, domainId) = self.dgbPorts[participant_key]
            return {"domain": str(domainId), "process": appName, "host": host}.get(self.aggregateBy, "undefined")

        participant_of_reader = {}
        for participant in json_data.get("participants", []):
            participant_key = dds_utils.normalizeGuid(participant["guid"])
            if participant_key not in self.dgbPorts:
                logging.warning(f"{participant_key} not in dgbPorts")
                continue

            for writer in participant.get("writers", []):
                guid = dds_utils.normalizeGuid(writer["guid"])
                key = keyFor(participant_key, writer, guid)
                ack = writer.get("ack", {})
                add("sent_bytes", key, writer.get("sent_bytes"))
                add("rexmit_bytes", key, writer.get("rexmit_bytes"))
                add("rexmit_count", key, ack.get("rexmit_count"))
                add("rexmit_lost_count", key, ack.get("rexmit_lost_count"))
                add("n_acks_received", key, ack.get("n_acks_received"))
                add("n_nacks_received", key, ack.get("n_nacks_received"))
                add("n_reliable_readers", key, writer.get("heartbeat", {}).get("n_reliable_readers"))
                add("throttle_count", key, writer.get("throttle_count"))
                if "time_throttled" in writer:
                    add("time_throttled", key, writer["time_throttled"] / 1e6) # ns -> ms
                if "seq" in writer:
                    seen_writers.add(guid)
                    (last_seq, last_time) = self.last_samples.get(guid, (None, received_at))
                    if last_seq is not None and received_at > last_time:
                        add("samples_per_second", key, max(0, writer["seq"] - last_seq) / (received_at - last_time))
                    self.last_samples[guid] = (writer["seq"], received_at)

            for reader in participant.get("readers", []):
                guid = dds_utils.normalizeGuid(reader["guid"])
                participant_of_reader[guid] = participant_key
                key = keyFor(participant_key, reader, guid)
                add("received_bytes", key, reader.get("received_bytes"))
                history = reader.get("rhc", {})
                if "n_vsamples" in history and "n_vread" in history:
                    add("unread_samples", key, history["n_vsamples"] - history["n_vread"])

        # What this process has discarded, listed by the remote writers that sent it.
        for proxy_participant in json_data.get("proxy_participants", []):
            for writer in proxy_participant.get("proxy_writers", []):
                discarded = writer.get("discarded_sample_bytes", 0) + writer.get("discarded_fragment_bytes", 0)
                receivers = (participant_of_reader.get(dds_utils.normalizeGuid(reader["guid"]))
                             for reader in writer.get("local_readers", []))
                participant_key = next((key for key in receivers if key), polled_participant)
                add("discarded_bytes", keyFor(participant_key, writer, dds_utils.normalizeGuid(writer["guid"])), discarded)

    def run(self):
        self.running = True
        self.last_samples = {} # The time while it was stopped does not count.

        start_time = time.monotonic()
        while self.running:

            if time.monotonic() - start_time >= self.pollIntervalSeconds:
                with self.mutex:
                    if self.aggregateByRequest != self.aggregateBy:
                        self.color_mapping.clear()
                        self.aggregateBy = self.aggregateByRequest
                    if self.dgbPortChangeRequest:
                        self.dgbPorts = self.dgbPortsRequest.copy()
                
                self.poll()
                start_time = time.monotonic()  # reset the timer
            else:
                time.sleep(0.1) # fast exit

        logging.trace("Statistics-Polling thread stopped")

    def stop(self):
        self.running = False

    def stillRunning(self):
        return self.running

    def setInterval(self, seconds):
        logging.trace(f"Set update interval to: {seconds} seconds")
        self.pollIntervalSeconds = seconds

    def setDbgPorts(self, dgbPorts):
        with self.mutex:
            self.dgbPortsRequest = dgbPorts.copy()
            self.dgbPortChangeRequest = True

    def setAggregation(self, aggre: str):
        with self.mutex:
            logging.trace(f"Set aggregateByRequest to: {aggre}")
            self.aggregateByRequest = aggre

    def changeColor(self, aggkey: str, color: QColor):
        with self.mutex:
            if aggkey in self.color_mapping:
                self.color_mapping[aggkey] = color.red(), color.green(), color.blue()


class StatisticsSortModel(QSortFilterProxyModel):
    """The values of one chart, sorted by name or value."""

    sortingChanged = Signal()

    def __init__(self, source):
        # Not a child of its source: Qt would destroy both in an order that crashes.
        super().__init__()
        self.setSourceModel(source)
        self.setSortCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.setSortRole(StatisticsUnitModel.ValueRole)
        self.sort(0, Qt.SortOrder.DescendingOrder)

    sortedByValue = Property(bool, lambda self: self.sortRole() == StatisticsUnitModel.ValueRole,
                             notify=sortingChanged)
    descending = Property(bool, lambda self: self.sortOrder() == Qt.SortOrder.DescendingOrder,
                          notify=sortingChanged)

    @Slot(bool)
    def toggleSorting(self, byValue: bool):
        """Sorts by the given column, or turns the order around if it is the current one."""
        role = StatisticsUnitModel.ValueRole if byValue else StatisticsUnitModel.NameRole
        if role == self.sortRole():
            descending = not self.descending
        else:
            descending = byValue
        self.setSortRole(role)
        self.sort(0, Qt.SortOrder.DescendingOrder if descending else Qt.SortOrder.AscendingOrder)
        self.sortingChanged.emit()


class StatisticsModel(QAbstractTableModel):

    newData = Signal(str, str, int, int, int, int)
    requestParticipants = Signal(str)
    statisticError = Signal(str)

    NameRole = Qt.UserRole + 1
    TableModelRole = Qt.UserRole + 2
    UnitNameRole = Qt.UserRole + 4
    ChartVisibleRole = Qt.UserRole + 5

    def roleNames(self):
        roles = {
            self.NameRole: b'name_role',
            self.TableModelRole: b'table_model_role',
            self.UnitNameRole: b'unit_name_role',
            self.ChartVisibleRole: b'chart_visible_role'
        }
        return roles

    def __init__(self, parent=None):
        super().__init__(parent)
        self.dgbPorts = {}
        self.data_list = {} 

        self.pollingThread = PollingThread(self)
        self.pollingThread.error.connect(self.statisticError)

        self._hasData = False
        self.pollingThread.onData.connect(self._onAggregatedData, Qt.ConnectionType.QueuedConnection)

        self.dds_data = dds_data.DdsData()
        self.requestParticipants.connect(self.dds_data.requestParticipants, Qt.ConnectionType.QueuedConnection)
        self.dds_data.new_participant_signal.connect(self.new_participant_slot, Qt.ConnectionType.QueuedConnection)
        self.dds_data.response_participants_signal.connect(self.response_participants_slot, Qt.ConnectionType.QueuedConnection)
        self.dds_data.removed_participant_signal.connect(self.removed_participant_slot, Qt.ConnectionType.QueuedConnection)

        self.request_ids = []

        self.unitModels = {name: StatisticsUnitModel(self.pollingThread, name) for name in VALUE_UNITS}
        self.order = list(VALUE_UNITS)
        self.hiddenCharts = set()

    hasDataChanged = Signal()

    hasData = Property(bool, lambda self: self._hasData, notify=hasDataChanged)

    @Slot(str, object, object)
    def _onAggregatedData(self, _prop, aggregated_data, _color_mapping):
        if aggregated_data and not self._hasData:
            self._hasData = True
            self.hasDataChanged.emit()

    @Slot()
    def startStatistics(self):

        logging.info("Start statistics model")

        if self.pollingThread.isRunning():
            self.pollingThread.stop()
            self.pollingThread.wait()

        self.pollingThread.setDbgPorts(self.dgbPorts)
        self.pollingThread.start()

        reqId = str(uuid.uuid4())
        self.request_ids.append(reqId)
        self.requestParticipants.emit(reqId)

    def rowCount(self, parent=QModelIndex()):
        return len(self.unitModels)

    def columnCount(self, parent=QModelIndex()):
        return 1

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        row = index.row()
        if row >= len(self.unitModels):
            return None

        key = self.order[row]
        item = self.unitModels[key]
    
        if role == self.NameRole:
            return key
        elif role == self.TableModelRole:
            return item
        elif role == self.UnitNameRole:
            return VALUE_UNITS[key]
        elif role == self.ChartVisibleRole:
            return key not in self.hiddenCharts

        return None

    chartsChanged = Signal()

    # Comma-separated names, so that they can be stored in the settings.
    chartOrder = Property(str, lambda self: ",".join(self.order), notify=chartsChanged)
    hiddenChartNames = Property(str, lambda self: ",".join(name for name in self.order if name in self.hiddenCharts),
                                notify=chartsChanged)
    visibleChartCount = Property(int, lambda self: len(self.order) - len(self.hiddenCharts), notify=chartsChanged)

    @Slot(str, str)
    def restoreCharts(self, order: str, hidden: str):
        """Restores the stored charts. Unknown ones are ignored, new ones are added at the end."""
        known = [name for name in dict.fromkeys(order.split(",")) if name in VALUE_UNITS]
        self.beginResetModel()
        self.order = known + [name for name in VALUE_UNITS if name not in known]
        self.hiddenCharts = set(hidden.split(",")) & set(VALUE_UNITS)
        self.endResetModel()
        self.chartsChanged.emit()

    @Slot(str, str)
    def moveChart(self, name: str, target: str):
        """Moves a chart to the place of another one."""
        if name not in self.order or target not in self.order or name == target:
            return
        source_row = self.order.index(name)
        row = self.order.index(target)
        self.beginMoveRows(QModelIndex(), source_row, source_row, QModelIndex(), row + 1 if row > source_row else row)
        self.order.insert(row, self.order.pop(source_row))
        self.endMoveRows()
        self.chartsChanged.emit()

    @Slot()
    def resetChartOrder(self):
        for row, name in enumerate(VALUE_UNITS):
            self.moveChart(name, self.order[row])

    @Slot(str, bool)
    def setChartVisible(self, name: str, is_visible: bool):
        if name not in self.order:
            return
        if is_visible:
            self.hiddenCharts.discard(name)
        else:
            self.hiddenCharts.add(name)
        self._emitChartVisibility()

    @Slot(bool)
    def setAllChartsVisible(self, is_visible: bool):
        self.hiddenCharts = set() if is_visible else set(self.order)
        self._emitChartVisibility()

    def _emitChartVisibility(self):
        self.dataChanged.emit(self.index(0, 0), self.index(len(self.order) - 1, 0), [self.ChartVisibleRole])
        self.chartsChanged.emit()

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if role != Qt.DisplayRole:
            return None
        if orientation == Qt.Horizontal:
            headers = ["Name", "Value"]
            if section < len(headers):
                return headers[section]
        return None

    @Slot(int, DcpsParticipant)
    def new_participant_slot(self, domain_id: int, participant: DcpsParticipant):

        dbg_mon_str: str = getProperty(participant, DEBUG_MONITORS)
        appName: str = getAppName(participant)
        host: str = getHostname(participant)

        splitProtoAdr = dbg_mon_str.split("/")
        if len(splitProtoAdr) > 0:
            if splitProtoAdr[0] == "tcp":
                splitIpPort = splitProtoAdr[1].split(":")
                if len(splitIpPort) > 1:
                    ip = splitIpPort[0]
                    port = splitIpPort[1]
                    self.dgbPorts[str(participant.key)] = (ip, port, appName, host, domain_id)

        self.pollingThread.setDbgPorts(self.dgbPorts)

    @Slot(str, int, object)
    def response_participants_slot(self, request_id: str, domain_id: int, participants):
        if request_id not in self.request_ids:
            return

        for participant in participants:
            self.new_participant_slot(domain_id, participant)

        self.request_ids.remove(request_id)

    @Slot(int, str)
    def removed_participant_slot(self, domain_id: int, participant_key: str):
        if participant_key in self.dgbPorts:
            del self.dgbPorts[participant_key]
        self.pollingThread.setDbgPorts(self.dgbPorts)

    @Slot()
    def stop(self):
        logging.trace("Stop statistics model")
        if self.pollingThread:
            if self.pollingThread.stillRunning():
                self.pollingThread.stop()
                self.pollingThread.wait()

    @Slot(int)
    def setUpdateInterval(self, interval: int):
        self.pollingThread.setInterval(interval)

    @Slot(str)
    def setAggregation(self, aggre: str):
        self.pollingThread.setAggregation(aggre.lower())

    @Slot()
    def clearStatistics(self):
        for key in self.unitModels.keys():
            self.unitModels[key].clearStatistics()

    @Slot(str, QColor)
    def changeColors(self, item: str, color: QColor):
        logging.debug(f"Change colors for: {item} to {color.red()},{color.green()},{color.blue()}")
        self.pollingThread.changeColor(item, color)

        for k in self.unitModels.keys():
            self.unitModels[k].updateColors(item, color)

class StatisticsUnitModel(QAbstractTableModel):
    newData = Signal(str, float, int, int, int, bool)
    visibilityChanged = Signal()

    NameRole = Qt.UserRole + 1
    ValueRole = Qt.UserRole + 2
    RoleColorR = Qt.UserRole + 3
    RoleColorG = Qt.UserRole + 4
    RoleColorB = Qt.UserRole + 5
    IsVisibleRole = Qt.UserRole + 6

    def roleNames(self):
        roles = {
            Qt.DisplayRole: b'display',
            self.NameRole: b'name',
            self.ValueRole: b'value',
            self.RoleColorR: b'color_r',
            self.RoleColorG: b'color_g',
            self.RoleColorB: b'color_b',
            self.IsVisibleRole: b'is_visible'
        }
        return roles

    def __init__(self, pollingThread, prop, parent=None):
        super().__init__(parent)
        self.data_list = []
        self.hiddenItems = set()
        self.prop = prop
        self.clearOnNextData = False
        self.pollingThread = pollingThread
        self.pollingThread.onData.connect(self.onAggregatedData, Qt.ConnectionType.QueuedConnection)
        self._sorted = StatisticsSortModel(self)

    sorted = Property(QObject, lambda self: self._sorted, constant=True)

    def rowCount(self, parent=QModelIndex()):
        return len(self.data_list)

    def columnCount(self, parent=QModelIndex()):
        return 3

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        row = index.row()
        if row >= len(self.data_list):
            return None
        item = self.data_list[row]
        if role == self.NameRole:
            return item[0]
        elif role == self.ValueRole:
            return item[1]
        elif role == self.RoleColorR:
            return item[2]
        elif role == self.RoleColorG:
            return item[3]
        elif role == self.RoleColorB:
            return item[4]
        elif role == self.IsVisibleRole:
            return item[0] not in self.hiddenItems
        elif role == Qt.DisplayRole:
            column = index.column()
            curItem = item[index.column()-1]
            if column == 2:
                if isinstance(curItem, float) or (isinstance(curItem, int) and not isinstance(curItem, bool)):
                    return QLocale().toString(curItem)
            return curItem
        return None

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if role != Qt.DisplayRole:
            return None
        if orientation == Qt.Horizontal:
            headers = ["", "Name", "Value"]
            if section < len(headers):
                return headers[section]
        return None

    @Slot(str, object, object)
    def onAggregatedData(self, prop, aggregated_data, color_mapping):
        if prop != self.prop:
            return

        logging.trace(f"New data received {prop}: {str(len(aggregated_data))}")
        # Updated in place, so that a list keeps its scroll position with every new value.
        for row in reversed(range(len(self.data_list))):
            if self.data_list[row][0] not in aggregated_data:
                self.beginRemoveRows(QModelIndex(), row, row)
                del self.data_list[row]
                self.endRemoveRows()
        rows = {item[0]: row for row, item in enumerate(self.data_list)}

        for topc_guid in aggregated_data.keys():
            value = float(aggregated_data[topc_guid]) # in qml there is no uint64, so we use float aka. double in qml
            (r, g, b) = color_mapping[topc_guid]
            self.newData.emit(topc_guid, value, r, g, b, self.clearOnNextData)
            # Only the first item clears the chart, or it would drop the others.
            self.clearOnNextData = False
            item = [topc_guid, value, r, g, b]
            row = rows.get(topc_guid)
            if row is None:
                self.beginInsertRows(QModelIndex(), len(self.data_list), len(self.data_list))
                self.data_list.append(item)
                self.endInsertRows()
            elif self.data_list[row] != item:
                self.data_list[row] = item
                self.dataChanged.emit(self.index(row, 0), self.index(row, self.columnCount() - 1),
                                      [Qt.DisplayRole, self.ValueRole, self.RoleColorR, self.RoleColorG, self.RoleColorB])

    def clearStatistics(self):
        self.clearOnNextData = True

    def updateColors(self, item: str, color: QColor):
        for i in range(len(self.data_list)):
            if self.data_list[i][0] == item:
                self.data_list[i][2] = color.red()
                self.data_list[i][3] = color.green()
                self.data_list[i][4] = color.blue()
                self.dataChanged.emit(self.index(i, 0), self.index(i, self.columnCount() - 1), [self.RoleColorR, self.RoleColorG, self.RoleColorB, self.ValueRole, self.NameRole, self.IsVisibleRole])
                logging.debug(f"Updated color for {item} to {color.red()},{color.green()},{color.blue()}")
                break

    allVisible = Property(bool, lambda self: not self.hiddenItems, notify=visibilityChanged)

    @Slot(str, result=bool)
    def isItemVisible(self, item: str):
        return item not in self.hiddenItems

    @Slot(str, bool)
    def setItemVisible(self, item: str, is_visible: bool):
        """Shows or hides an item in this chart only."""
        if is_visible:
            self.hiddenItems.discard(item)
        else:
            self.hiddenItems.add(item)
        self._emitVisibility()

    @Slot(bool)
    def setAllVisible(self, is_visible: bool):
        self.hiddenItems = set() if is_visible else {item[0] for item in self.data_list}
        self._emitVisibility()

    def _emitVisibility(self):
        if self.data_list:
            self.dataChanged.emit(self.index(0, 0), self.index(len(self.data_list) - 1, self.columnCount() - 1),
                                  [self.IsVisibleRole])
        self.visibilityChanged.emit()
