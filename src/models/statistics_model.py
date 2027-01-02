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

from PySide6.QtCore import Qt, QModelIndex, QObject, Signal, Slot, Property, QAbstractTableModel, QLocale, QPointF, QSortFilterProxyModel
from PySide6.QtCharts import QLineSeries # noqa: F401, makes the lines of the charts usable in Python
from PySide6.QtGui import QColor
from loguru import logger as logging
import uuid
from dds_access import dds_data
from cyclonedds.builtin import DcpsParticipant
from dds_access.dds_utils import getAppName, getHostname
from models.monitor_poller import MonitorClient, getMonitorAddress
from array import array
from bisect import bisect_left
from functools import partial
import colorsys
import math
import random
import time


# The charts in the order in which they are shown.
VALUE_UNITS = {
    "sent_bytes": "bytes",
    "received_bytes": "bytes",
    "sent_bytes_per_second": "bytes/s",
    "received_bytes_per_second": "bytes/s",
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


def aggregate(entries, participants, aggregateBy):
    """Adds up the values of all endpoints that belong to the same writer, topic, participant etc."""
    values = {name: {} for name in VALUE_UNITS}
    for entry in entries:
        info = participants.get(entry.participant)
        if info is None:
            continue
        (_, appName, host, domainId) = info
        if aggregateBy in ("writer", "reader"):
            # Values of readers do not belong to one writer, so each reader has its own.
            key = entry.guid
            if not key:
                continue
        else:
            key = {"topic": entry.topic, "participant": entry.participant, "domain": str(domainId),
                   "process": appName, "host": host}.get(aggregateBy, "undefined")
        for name, value in entry.values.items():
            if name in values:
                values[name][key] = values[name].get(key, 0) + value
    return values


def aggregateFor(aggregateBy, entries, participants):
    """Called in the thread of the poller, therefore without the model."""
    return aggregateBy, aggregate(entries, participants, aggregateBy)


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

        self.aggregateBy = "writer"
        self.colors = {}
        self.client = MonitorClient(partial(aggregateFor, self.aggregateBy))
        self.client.data.connect(self._onData)
        self.client.statusChanged.connect(self._onStatus)
        self._status = {"total": 0, "answering": 0, "failed": {}}

        self._hasData = False

        self.dds_data = dds_data.DdsData()
        self.requestParticipants.connect(self.dds_data.requestParticipants, Qt.ConnectionType.QueuedConnection)
        self.dds_data.new_participant_signal.connect(self.new_participant_slot, Qt.ConnectionType.QueuedConnection)
        self.dds_data.response_participants_signal.connect(self.response_participants_slot, Qt.ConnectionType.QueuedConnection)
        self.dds_data.removed_participant_signal.connect(self.removed_participant_slot, Qt.ConnectionType.QueuedConnection)

        self.request_ids = []

        self.unitModels = {name: StatisticsUnitModel(name) for name in VALUE_UNITS}
        self.order = list(VALUE_UNITS)
        self.hiddenCharts = set()

    hasDataChanged = Signal()

    hasData = Property(bool, lambda self: self._hasData, notify=hasDataChanged)

    endpointsChanged = Signal()

    endpointCount = Property(int, lambda self: self._status["total"], notify=endpointsChanged)
    answeringEndpointCount = Property(int, lambda self: self._status["answering"], notify=endpointsChanged)

    @Property("QVariantList", notify=endpointsChanged)
    def failedEndpoints(self):
        """The endpoints whose values are missing, with their address, process, host and error."""
        processes = {}
        for (address, appName, host, _) in self.dgbPorts.values():
            processes.setdefault(address, (appName, host))
        rows = [{"process": processes[address][0], "host": processes[address][1],
                 "address": f"{address[0]}:{address[1]}", "error": error}
                for address, error in self._status["failed"].items() if address in processes]
        return sorted(rows, key=lambda row: (row["host"], row["process"], row["address"]))

    @Slot(object)
    def _onStatus(self, status):
        if status != self._status:
            self._status = status
            self.endpointsChanged.emit()

    @Slot(object)
    def _onData(self, data):
        aggregateBy, values = data
        if aggregateBy != self.aggregateBy:
            return # The grouping has changed in the meantime.
        for name, aggregated in values.items():
            for key in aggregated:
                if key not in self.colors:
                    self.colors[key] = self.getRandomColor()
            self.unitModels[name].onAggregatedData(aggregated, self.colors)
        if not self._hasData and any(values.values()):
            self._hasData = True
            self.hasDataChanged.emit()

    @staticmethod
    def getRandomColor():
        h = random.random()
        s = random.uniform(0.5, 1.0)  # not too gray
        v = random.uniform(0.7, 1.0)  # not too dark
        r, g, b = colorsys.hsv_to_rgb(h, s, v)
        return (int(r * 255), int(g * 255), int(b * 255))

    @Slot()
    def startStatistics(self):

        logging.info("Start statistics model")

        self.client.setParticipants(self.dgbPorts)
        self.client.start()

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

    visibleChartCount = Property(int, lambda self: len(self.order) - len(self.hiddenCharts), notify=chartsChanged)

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

        address = getMonitorAddress(participant)
        if address is not None:
            self.dgbPorts[str(participant.key)] = (address, getAppName(participant), getHostname(participant), domain_id)
            self.client.setParticipants(self.dgbPorts)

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
        self.client.setParticipants(self.dgbPorts)

    @Slot()
    def stop(self):
        logging.trace("Stop statistics model")
        self.client.stop()
        self._onStatus({"total": 0, "answering": 0, "failed": {}})

    @Slot(int)
    def setUpdateInterval(self, interval: int):
        self.client.setInterval(interval)

    @Slot(str)
    def setAggregation(self, aggre: str):
        self.aggregateBy = aggre.lower()
        self.colors.clear()
        self.client.setProcess(partial(aggregateFor, self.aggregateBy))

    @Slot()
    def clearStatistics(self):
        for key in self.unitModels.keys():
            self.unitModels[key].clearStatistics()

    @Slot(str, QColor)
    def changeColors(self, item: str, color: QColor):
        logging.debug(f"Change colors for: {item} to {color.red()},{color.green()},{color.blue()}")
        if item in self.colors:
            self.colors[item] = (color.red(), color.green(), color.blue())

        for k in self.unitModels.keys():
            self.unitModels[k].updateColors(item, color)

class StatisticsHistory:
    """The values of all lines of a chart over time.

    The rounds share their time, a line without a value in a round has a NaN there.
    """

    # More points than this are not visible, but slow down the chart.
    MAX_BUCKETS = 100

    def __init__(self):
        self.clear()

    def clear(self):
        self.times = array("d")
        self.gaps = set() # names of the lines with a missing value
        self.lines = {} # name -> (number of the first round, values)
        self.firstRound = 0
        self.peaks = array("d") # the highest value of each round

    @property
    def highest(self):
        return max(self.peaks, default=0.0)

    def add(self, now, values, oldest):
        """Adds a round and drops everything before the time oldest."""
        count = bisect_left(self.times, oldest)
        if count:
            del self.times[:count]
            del self.peaks[:count]
            self.firstRound += count
            for name, (first, line) in list(self.lines.items()):
                if first < self.firstRound:
                    del line[:self.firstRound - first]
                    self.lines[name] = (self.firstRound, line)
                if name in self.gaps and all(map(math.isnan, line)):
                    del self.lines[name]
                    self.gaps.discard(name)

        for name in values:
            if name not in self.lines:
                self.lines[name] = (self.firstRound + len(self.times), array("d"))
        self.times.append(now)
        self.gaps.update(self.lines.keys() - values.keys())
        for name, (_, line) in self.lines.items():
            line.append(values.get(name, math.nan))
        self.peaks.append(max(values.values(), default=0.0))

    def points(self, name):
        """The points to draw: all of them, or the lowest and highest of each bucket so that no peak is lost."""
        first, line = self.lines[name]
        offset = first - self.firstRound
        size = math.ceil(len(self.times) / self.MAX_BUCKETS)
        if size <= 2:
            return [(self.times[offset + i], value) for i, value in enumerate(line) if value == value]

        points = []
        # The limits of the buckets belong to the rounds, so that the line does not flicker while it moves.
        start = 0
        while start < len(line):
            end = min(len(line), start + size - (first + start) % size)
            bucket = line[start:end]
            values = [value for value in bucket if value == value] if name in self.gaps else bucket
            if values:
                picked = {bucket.index(min(values)), bucket.index(max(values))}
                if end == len(line) and bucket[-1] == bucket[-1]:
                    picked.add(len(bucket) - 1)
                points.extend((self.times[offset + start + i], bucket[i]) for i in sorted(picked))
            start = end
        return points

    def csv(self):
        """All values, a missing one is the last known one of the line."""
        def text(value):
            return str(int(value)) if value.is_integer() else repr(value)

        rows = [",".join(["Timestamp", *self.lines])]
        last = {name: "" for name in self.lines}
        for index, now in enumerate(self.times):
            for name, (first, line) in self.lines.items():
                i = index - (first - self.firstRound)
                if i >= 0 and line[i] == line[i]:
                    last[name] = text(line[i])
            rows.append(",".join([text(now), *last.values()]))
        return "\n".join(rows) + "\n"


class StatisticsUnitModel(QAbstractTableModel):
    # A round is complete. The lines are drawn only then, and all at once.
    newData = Signal()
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

    def __init__(self, prop, parent=None):
        super().__init__(parent)
        self.data_list = []
        self.hiddenItems = set()
        self.prop = prop
        self.clearOnNextData = False
        self.history = StatisticsHistory()
        self.historyMinutes = 2
        self.colors = {}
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

    highestValue = Property(float, lambda self: self.history.highest, notify=newData)

    @Slot(int)
    def setHistoryMinutes(self, minutes):
        self.historyMinutes = minutes

    @Slot(result=list)
    def lineNames(self):
        return list(self.history.lines)

    @Slot(str, result=QColor)
    def lineColor(self, name):
        return QColor(*self.colors[name])

    @Slot(str, QObject)
    def drawLine(self, name, line):
        # QML can only add one point after the other, which calculates the whole line each time.
        line.replace([QPointF(x, y) for x, y in self.history.points(name)])

    @Slot(result=str)
    def csv(self):
        return self.history.csv()

    def onAggregatedData(self, aggregated_data, color_mapping):
        logging.trace(f"New data received {self.prop}: {str(len(aggregated_data))}")
        # Updated in place, so that a list keeps its scroll position with every new value.
        for row in reversed(range(len(self.data_list))):
            if self.data_list[row][0] not in aggregated_data:
                self.beginRemoveRows(QModelIndex(), row, row)
                del self.data_list[row]
                self.endRemoveRows()
        rows = {item[0]: row for row, item in enumerate(self.data_list)}
        changed = []

        for topc_guid in aggregated_data.keys():
            value = float(aggregated_data[topc_guid]) # in qml there is no uint64, so we use float aka. double in qml
            (r, g, b) = color_mapping[topc_guid]
            item = [topc_guid, value, r, g, b]
            row = rows.get(topc_guid)
            if row is None:
                self.beginInsertRows(QModelIndex(), len(self.data_list), len(self.data_list))
                self.data_list.append(item)
                self.endInsertRows()
            elif self.data_list[row] != item:
                self.data_list[row] = item
                changed.append(row)

        if changed:
            # Once for all of them, each signal sorts the list anew.
            self.dataChanged.emit(self.index(min(changed), 0), self.index(max(changed), self.columnCount() - 1),
                                  [Qt.DisplayRole, self.ValueRole, self.RoleColorR, self.RoleColorG, self.RoleColorB])

        if self.clearOnNextData:
            self.history.clear()
            self.colors.clear()
            self.clearOnNextData = False
        now = int(time.time() * 1000)
        self.history.add(now, {name: float(value) for name, value in aggregated_data.items()},
                         now - self.historyMinutes * 60 * 1000)
        self.colors.update((name, color_mapping[name]) for name in aggregated_data)
        self.newData.emit()

    def clearStatistics(self):
        self.clearOnNextData = True

    def updateColors(self, item: str, color: QColor):
        if item in self.colors:
            self.colors[item] = (color.red(), color.green(), color.blue())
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
