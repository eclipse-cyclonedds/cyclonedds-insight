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

import copy

from cyclonedds.core import Qos
from PySide6.QtCore import QAbstractListModel, QModelIndex, Qt, Slot

from models.listener.listener_model import ListenerModel


class ReaderGroupModel(QAbstractListModel):
    """The listener's readers as a flat list with one heading row per domain.

    A row is identified by (domain ID, reader ID); headings have an empty reader ID.
    """

    IsGroupRole = Qt.UserRole + 1
    DomainIdRole = Qt.UserRole + 2
    ReaderIdRole = Qt.UserRole + 3
    TopicNameRole = Qt.UserRole + 4
    TopicTypeRole = Qt.UserRole + 5
    StoppedRole = Qt.UserRole + 6
    IsCheckedRole = Qt.UserRole + 7
    ExpandedRole = Qt.UserRole + 8
    QosRole = Qt.UserRole + 9

    def __init__(self, source: ListenerModel, parent=None):
        super().__init__(parent)
        self._source = source
        self._rows = []
        self._term = ""
        self._collapsed = set()
        # Collapsing during a search must not affect the groups after it.
        self._collapsed_in_search = set()
        # Readers whose details are shown.
        self._detailed = set()
        source.rowsInserted.connect(self._refresh)
        source.rowsRemoved.connect(self._refresh)
        source.modelReset.connect(self._refresh)
        source.dataChanged.connect(self._on_source_data_changed)
        self._refresh()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._rows)

    def roleNames(self):
        return {
            self.IsGroupRole: b"isGroup",
            self.DomainIdRole: b"domainId",
            self.ReaderIdRole: b"readerId",
            self.TopicNameRole: b"topicName",
            self.TopicTypeRole: b"topicType",
            self.StoppedRole: b"stoppedReader",
            self.IsCheckedRole: b"isChecked",
            self.ExpandedRole: b"expanded",
            self.QosRole: b"qos",
        }

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid() or index.row() >= len(self._rows):
            return None

        domain_id, reader_id = self._rows[index.row()]
        if role == self.IsGroupRole:
            return not reader_id
        if role == self.DomainIdRole:
            return domain_id
        if role == self.ReaderIdRole:
            return reader_id
        if role == self.ExpandedRole:
            if reader_id:
                return reader_id in self._detailed
            return domain_id not in self._active_collapsed()

        if not reader_id:
            if role == self.StoppedRole:
                return self._source.isDomainStopped(domain_id)
            if role == self.IsCheckedRole:
                return self._source.isDomainChecked(domain_id)
            return "" if role in self.roleNames() else None

        reader = self._source.readers.get(reader_id)
        if reader is None:
            return None
        if role == self.TopicNameRole:
            return reader.topic_name
        if role == self.TopicTypeRole:
            return reader.topic_type
        if role == self.StoppedRole:
            return reader.stopped
        if role == self.IsCheckedRole:
            return reader.isChecked
        if role == self.QosRole:
            return self._qos_text(reader.qos or {})
        return None

    @staticmethod
    def _qos_text(sections):
        """All policies of topic, subscriber and reader, one per line."""
        qos = Qos()
        for name in ("topic_qos", "subscriber_qos", "endpoint_qos"):
            # Reader policies take precedence over those of the topic.
            # fromdict() changes its argument, which is still needed to restart the reader.
            qos = qos + Qos.fromdict(copy.deepcopy(sections.get(name, {})))
        return "\n".join(f"  {policy}" for policy in qos)

    @Slot(str)
    def setSearchText(self, text: str):
        term = text.strip().casefold()
        if term != self._term:
            self._term = term
            self._collapsed_in_search.clear()
            self._refresh()

    @Slot(int)
    def toggleGroup(self, domain_id: int):
        self._active_collapsed().symmetric_difference_update({domain_id})
        self._refresh()

    @Slot(str)
    def toggleDetails(self, reader_id: str):
        self._detailed.symmetric_difference_update({reader_id})
        self._emit_state_changed()

    def _active_collapsed(self):
        return self._collapsed_in_search if self._term else self._collapsed

    def _matches(self, reader):
        return (not self._term or self._term in reader.topic_name.casefold()
                or self._term in reader.topic_type.casefold())

    def _wanted_rows(self):
        groups = {}
        for reader in self._source.readers.values():
            if self._matches(reader):
                groups.setdefault(reader.domainId, []).append(reader)

        rows = []
        for domain_id in sorted(groups):
            rows.append((domain_id, ""))
            if domain_id not in self._active_collapsed():
                readers = sorted(groups[domain_id], key=lambda r: (r.topic_name.casefold(), r.id))
                rows.extend((domain_id, reader.id) for reader in readers)
        return rows

    def _refresh(self, *_):
        """Applies the difference to the current rows, so the view keeps its position."""
        self._detailed.intersection_update(self._source.readers)
        wanted = self._wanted_rows()
        keep = set(wanted)

        last = len(self._rows) - 1
        while last >= 0:
            if self._rows[last] in keep:
                last -= 1
                continue
            first = last
            while first > 0 and self._rows[first - 1] not in keep:
                first -= 1
            self.beginRemoveRows(QModelIndex(), first, last)
            del self._rows[first:last + 1]
            self.endRemoveRows()
            last = first - 1

        present = set(self._rows)
        if self._rows != [row for row in wanted if row in present]:
            # A reader was renamed and moved.
            self.beginResetModel()
            self._rows = wanted
            self.endResetModel()
            return

        first = 0
        while first < len(wanted):
            if wanted[first] in present:
                first += 1
                continue
            last = first
            while last + 1 < len(wanted) and wanted[last + 1] not in present:
                last += 1
            self.beginInsertRows(QModelIndex(), first, last)
            self._rows[first:first] = wanted[first:last + 1]
            self.endInsertRows()
            first = last + 1

        self._emit_state_changed()

    def _on_source_data_changed(self, _first, _last, roles):
        if not roles or ListenerModel.TopicNameRole in roles:
            self._refresh()
        else:
            self._emit_state_changed()

    def _emit_state_changed(self):
        # A reader also determines the state of its heading.
        if self._rows:
            self.dataChanged.emit(self.index(0, 0), self.index(len(self._rows) - 1, 0), [
                self.TopicNameRole, self.TopicTypeRole, self.StoppedRole,
                self.IsCheckedRole, self.ExpandedRole, self.QosRole])
