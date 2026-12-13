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

from pathlib import Path

from PySide6.QtCore import QAbstractListModel, QModelIndex, QObject, QTimer, Qt, Property, Signal, Slot, qtTrId

from models.tester_model import TesterModel, WriterItem, SequenceItem
from utils.preset_io import load_presets


class ReplayModel(TesterModel):
    """Independent replay session using the shared preset format and playback engine."""
    metadataChanged = Signal()
    # Step selection or timing mode changed.
    timingChanged = Signal()
    loadFinished = Signal(bool)

    def __init__(self, threads, dataModelHandler, datamodelRepoModel, presetIo=None):
        self.writerIds = set()
        self._filePath = ""
        self._sequences = []
        self._selectedSequence = 0
        # Fixed 100 ms spacing is the default; recorded timing is opt-in.
        self._useRecordedTiming = False
        self._interval = 100
        super().__init__(threads, dataModelHandler, datamodelRepoModel, presetIo=presetIo)

    @Slot(str, int, str, str, object)
    def addWriter(self, id, domainId, topic_name, topic_type, qos):
        # Repository notifications also include writers created by the Tester.
        if id in self.items or id in self._cancelledStarts:
            super().addWriter(id, domainId, topic_name, topic_type, qos)

    @Property(str, notify=metadataChanged)
    def filePath(self):
        return self._filePath

    @Property(str, notify=metadataChanged)
    def fileName(self):
        return Path(self._filePath).name if self._filePath else ""

    @Property(list, notify=metadataChanged)
    def sequenceNames(self):
        return [sequence.getPresetName() for sequence in self._sequences]

    @Property(int, notify=metadataChanged)
    def selectedSequence(self):
        return self._selectedSequence

    @selectedSequence.setter
    def selectedSequence(self, index):
        if not self.playbackBusy and 0 <= index < len(self._sequences) and index != self._selectedSequence:
            self._playback.clear()
            self._selectedSequence = index
            self.metadataChanged.emit()
            self.timingChanged.emit()

    @Property(int, notify=metadataChanged)
    def stepCount(self):
        return self._sequences[self._selectedSequence].count if self._sequences else 0

    @Property(QObject, notify=metadataChanged)
    def steps(self):
        """The selected sequence; its per-step selection decides what is played."""
        return self._sequences[self._selectedSequence] if self._sequences else None

    @Property(list, notify=timingChanged)
    def stepOffsets(self):
        """When each step is sent after Play, in milliseconds; -1 for skipped steps.

        Mirrors SequencePlayback: the first selected step is sent at once and
        skipped steps keep their delays in the recorded timeline.
        """
        if not self._sequences:
            return []
        sequence = self._sequences[self._selectedSequence]
        selected = set(sequence.selectedRows)
        offsets, offset, base, played = [], 0.0, None, 0
        # Steps were validated on import.
        for row, step in enumerate(sequence.sequenceSteps):
            offset += step.get("delay_ms", 0)
            if row not in selected:
                offsets.append(-1)
                continue
            if base is None:
                base = offset
            elapsed = offset - base if self._useRecordedTiming else played * self._interval
            offsets.append(elapsed)
            played += 1
        return offsets

    @Property(bool, notify=timingChanged)
    def useRecordedTiming(self):
        return self._useRecordedTiming

    @useRecordedTiming.setter
    def useRecordedTiming(self, value):
        if not self.playbackBusy and self._useRecordedTiming != bool(value):
            self._useRecordedTiming = bool(value)
            self.timingChanged.emit()

    @Property(int, notify=timingChanged)
    def interval(self):
        return self._interval

    @interval.setter
    def interval(self, value):
        if not self.playbackBusy and 1 <= value <= 60000 and self._interval != value:
            self._interval = value
            self.timingChanged.emit()

    @Slot(str, result=bool)
    def loadFile(self, path):
        if self.playbackBusy or self._pendingStarts:
            self.operationError.emit(qtTrId("preset.io.busy"))
            return False
        return self.presetIo.start(
            "import", lambda progress, check: load_presets([path], True, list(self.items), [], progress, check, remap_ids=True),
            lambda result, error: self._recordingDone(result, error, path))

    def _recordingDone(self, result, error, path):
        previous = set(self.items)
        super()._importDone(result, error)
        imported = set(self.items) - previous
        if not imported:
            self.loadFinished.emit(False)  # Keep the previous session when an import fails.
            return
        self._playback.clear()
        self.beginResetModel()
        for key in previous:
            item = self.items.pop(key)
            if isinstance(item, WriterItem):
                for tree in item.loadedTrees():
                    tree.deleteLater()
                for thread in self.threads.values():
                    thread.deleteWriter(key)
                self.writerIds.discard(key)
            else:
                item.deleteLater()
        self._sequences = [item for item in self.items.values() if isinstance(item, SequenceItem)]
        for sequence in self._sequences:
            sequence.selectionChanged.connect(self.timingChanged)
        self.writerIds.update(key for key, item in self.items.items() if isinstance(item, WriterItem))
        self.endResetModel()
        self.countChanged.emit()
        self._selectedSequence = 0
        self._filePath = path
        self.metadataChanged.emit()
        self.timingChanged.emit()
        self.loadFinished.emit(True)

    @Slot()
    def play(self):
        if self.playbackBusy or not self._sequences:
            return
        sequence = self._sequences[self._selectedSequence]
        if not sequence.selectedCount:
            return
        self._playback.start(sequence, sequence.selectedRows, self._useRecordedTiming, self._interval,
                             settle_new_writers=True)

    def release(self):
        """Release this session after pending DDS operations have acknowledged Stop.

        Returns the writers whose creation was requested but not yet
        acknowledged. A failed or timed-out playback stops waiting for them,
        but the DDS worker may still create them later.
        """
        unacknowledged = set(self._pendingStarts)
        self._pendingStarts.clear()
        self._playback.shutdown()
        self._playback.clear()
        self.beginResetModel()
        for key, item in self.items.items():
            if isinstance(item, WriterItem):
                for tree in item.loadedTrees():
                    tree.deleteLater()
                for thread in self.threads.values():
                    thread.deleteWriter(key)
            else:
                item.deleteLater()
        self.items.clear()
        self._sequences.clear()
        self.endResetModel()
        return unacknowledged


class ReplayTabsModel(QAbstractListModel):
    TitleRole = Qt.UserRole + 1
    SessionRole = Qt.UserRole + 2
    changed = Signal()
    opened = Signal(int)
    closed = Signal(int)
    operationError = Signal(str)

    def __init__(self, threads, dataModelHandler, datamodelRepoModel, presetIo, parent=None):
        super().__init__(parent)
        self.threads = threads
        self.dataModelHandler = dataModelHandler
        self.datamodelRepoModel = datamodelRepoModel
        self.presetIo = presetIo
        self.writerIds = set()
        self._sessions = []
        self._closing = []
        self._loading = None
        self._collecting = False
        # Writers of released sessions whose creation may still be acknowledged.
        self._orphanStarts = set()
        self.presetIo.changed.connect(self.changed)
        datamodelRepoModel.newWriterSignal.connect(self._orphanWriterCreated)
        datamodelRepoModel.endpointFailed.connect(self._orphanWriterFailed)

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._sessions)

    def roleNames(self):
        return {self.TitleRole: b'title', self.SessionRole: b'session'}

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid() or not 0 <= index.row() < len(self._sessions):
            return None
        session = self._sessions[index.row()]
        if role in (Qt.DisplayRole, self.TitleRole):
            return session.fileName
        if role == self.SessionRole:
            return session
        return None

    @Property(int, notify=changed)
    def count(self):
        return len(self._sessions)

    @Property(bool, notify=changed)
    def busy(self):
        return any(session.sequencePlayback.busy for session in self._sessions + self._closing)

    @Property(bool, notify=changed)
    def canLoad(self):
        # Loading builds the session on the GUI thread, which would disturb the
        # timing of a running playback; PresetIo.allowed covers that case.
        allowed = getattr(self.presetIo, "allowed", lambda: True)
        return self._loading is None and not self.presetIo.busy and allowed()

    @Slot(str, result=bool)
    def loadFile(self, path):
        if self._loading is not None or self.presetIo.busy:
            self.operationError.emit(qtTrId("preset.io.busy"))
            return False
        session = ReplayModel(self.threads, self.dataModelHandler, self.datamodelRepoModel, self.presetIo)
        session.setParent(self)
        self._loading = session
        session.operationError.connect(self.operationError.emit)
        session.playbackChanged.connect(self._sessionChanged)
        session.loadFinished.connect(lambda ok: self._loadFinished(session, ok))
        self.changed.emit()
        if not session.loadFile(path):
            if self._loading is session:
                self._loading = None
                session.deleteLater()
                self.changed.emit()
            return False
        return True

    def _loadFinished(self, session, ok):
        if self._loading is not session:
            return
        self._loading = None
        if not ok:
            session.deleteLater()
            self.changed.emit()
            return
        row = len(self._sessions)
        self.writerIds.update(session.writerIds)
        self.beginInsertRows(QModelIndex(), row, row)
        self._sessions.append(session)
        self.endInsertRows()
        self.changed.emit()
        self.opened.emit(row)

    @Slot(int)
    def closeTab(self, row):
        if not 0 <= row < len(self._sessions):
            return
        self.beginRemoveRows(QModelIndex(), row, row)
        session = self._sessions.pop(row)
        self.endRemoveRows()
        self._closing.append(session)
        session.sequencePlayback.stop()
        self._sessionChanged()
        self.closed.emit(row)

    @Slot()
    def _sessionChanged(self):
        if self._collecting:
            return
        self._collecting = True
        try:
            for session in self._closing[:]:
                if not session.sequencePlayback.busy:
                    self._closing.remove(session)
                    orphans = session.release()
                    self._orphanStarts.update(orphans)
                    # Orphans stay excluded from the Tester until the DDS worker answers.
                    self.writerIds.difference_update(session.writerIds - orphans)
                    session.deleteLater()
        finally:
            self._collecting = False
        self.changed.emit()

    @Slot(str, int, str, str, object)
    def _orphanWriterCreated(self, writer_id, domain, topic, typename, qos):
        if writer_id not in self._orphanStarts:
            return
        self._orphanStarts.discard(writer_id)
        if domain in self.threads:
            self.threads[domain].deleteWriter(writer_id)
        # Other receivers of this notification, such as the Tester, must still
        # see the writer as excluded, so forget it only afterwards.
        QTimer.singleShot(0, lambda: self.writerIds.discard(writer_id))

    @Slot(str, str)
    def _orphanWriterFailed(self, writer_id, error):
        if writer_id in self._orphanStarts:
            self._orphanStarts.discard(writer_id)
            QTimer.singleShot(0, lambda: self.writerIds.discard(writer_id))

    @Slot()
    def shutdown(self):
        for session in self._sessions + self._closing:
            session.sequencePlayback.shutdown()
