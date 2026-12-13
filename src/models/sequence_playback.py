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

import math
import time

from PySide6.QtCore import QObject, Property, QTimer, Qt, Signal, Slot, qtTrId
from loguru import logger as logging
from utils.sequence_utils import SequenceMessage, sequence_steps


class SequenceSender(QObject):
    write = Signal(str, object)
    dispose = Signal(str, object)


# Pause between creating writers and the first send, so that DDS discovery
# can match them with readers before messages go out.
WRITER_SETTLE_MS = 500


class SequencePlayback(QObject):
    changed = Signal()
    operationError = Signal(str)

    def __init__(self, tester):
        super().__init__(tester)
        self.tester = tester
        self._sequence = None
        self._playing = False
        self._preparing = False
        self._repeat = False
        self._waiting = False
        self._pending = set()
        self._entries = []
        self._messages = {}
        self._domains = set()
        self._preparation = None
        self._cursor = 0
        self._completed = 0
        self._inflight = None
        self._senders = {}
        self._closed = False
        self._settle = False
        self._createdWriters = False
        self.prepareTimer = QTimer(self)
        self.prepareTimer.setSingleShot(True)
        self.prepareTimer.timeout.connect(self._prepare)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.timeout.connect(self._send)
        self.timeout = QTimer(self)
        self.timeout.setSingleShot(True)
        self.timeout.setInterval(30000)
        self.timeout.timeout.connect(lambda: self._fail(qtTrId("listener.error.timeout")))
        tester.datamodelRepoModel.newWriterSignal.connect(self._writerReady)
        tester.datamodelRepoModel.endpointFailed.connect(self._writerFailed)

    @Property(bool, notify=changed)
    def playing(self):
        return self._playing

    @Property(bool, notify=changed)
    def busy(self):
        return self._playing or self._preparing or self._waiting or bool(self._pending)

    @Property(bool, notify=changed)
    def preparing(self):
        return self._preparing or bool(self._pending)

    @Property(QObject, notify=changed)
    def sequence(self):
        return self._sequence

    @Property(int, notify=changed)
    def position(self):
        return self._entries[self._cursor]["row"] if self._entries and not self._preparing else -1

    @Property(int, notify=changed)
    def completed(self):
        return self._completed

    @Property(int, notify=changed)
    def total(self):
        return len(self._entries)

    def start(self, sequence, rows, use_delays, interval, repeat=False, settle_new_writers=False):
        if self.busy or self._closed:
            return
        try:
            rows = set(rows)
            if not rows or any(not 0 <= row < len(sequence.sequenceSteps) for row in rows) or not 1 <= interval <= 60000:
                raise ValueError(qtTrId("listener.error.range"))
            type_snapshot = self.tester.dataModelHandler.getTypeSnapshot()
        except Exception as error:
            self.operationError.emit(str(error))
            return
        self._entries = []
        self._messages = {}
        self._domains = set()
        self._sequence = sequence
        self._cursor = self._completed = 0
        self._use_delays, self._interval = use_delays, interval
        self._repeat = repeat
        self._settle = settle_new_writers
        self._createdWriters = False
        self._playing = self._preparing = True
        self._pending = set()
        self._preparation = self._prepareEntries(sequence, rows, type_snapshot)
        self.changed.emit()
        self.prepareTimer.start(0)

    def _prepareEntries(self, sequence, selected, type_snapshot):
        # Build the lookup once instead of scanning all writers for every step.
        references = {}
        for writer_id, writer in self.tester.items.items():
            if not hasattr(writer, "getDataItemIds"):
                continue
            for data_index, reference in enumerate(writer.getDataItemIds()):
                references[reference] = (writer_id, data_index)
                yield
        offset = 0
        for row, original in enumerate(sequence.sequenceSteps):
            step = sequence_steps({"sequence_steps": [dict(original)]}, copy_steps=False)[0]
            offset += step["delay_ms"]
            if row in selected:
                reference = step["message_id"]
                if reference not in references:
                    raise ValueError(qtTrId("listener.error.reference"))
                writer_id, data_index = references[reference]
                writer = self.tester.items[writer_id]
                if reference not in self._messages:
                    self._messages[reference] = SequenceMessage(
                        writer.getTopicType(), writer.messageSnapshot(data_index)["root"], type_snapshot)
                self._entries.append({"row": row, "offset_ms": offset, "writer_id": writer_id,
                                      "domain": writer.getDomainId(), "operation": step["operation"],
                                      "message_id": reference})
                self._domains.add(writer.getDomainId())
                if not writer.getIsStarted():
                    self._pending.add(writer_id)
            yield
        self._cycle_duration_ms = offset

    @Slot()
    def _prepare(self):
        # Bound each UI turn so rendering, Stop and input keep being serviced.
        deadline = time.monotonic() + 0.004
        try:
            for _ in range(256):
                next(self._preparation)
                if time.monotonic() >= deadline:
                    break
        except StopIteration:
            self._preparation = None
            self._preparing = False
            if self._pending:
                self._createdWriters = True
                self.timeout.start()
                for writer_id in list(self._pending):
                    self.tester._startWriter(writer_id)
            else:
                self._begin()
            self.changed.emit()
            return
        except Exception as error:
            self._pending.clear()  # No endpoint requests have been sent yet.
            self._fail(str(error))
            return
        self.prepareTimer.start(0)

    def _begin(self):
        if not self._playing or self._closed:
            self.changed.emit()
            return
        try:
            for domain in self._domains:
                worker = self.tester.threads[domain]
                if worker not in self._senders:
                    sender = SequenceSender(self)
                    sender.write.connect(worker.writeSequence, Qt.QueuedConnection)
                    sender.dispose.connect(worker.disposeSequence, Qt.QueuedConnection)
                    worker.sequenceWritten.connect(self._written, Qt.QueuedConnection)
                    self._senders[worker] = sender
            self._due = time.monotonic()
            if self._settle and self._createdWriters:
                self._due += WRITER_SETTLE_MS / 1000
            self.timer.start(0)
        except Exception as error:
            self._fail(str(error))
        self.changed.emit()

    @Slot(str, int, str, str, object)
    def _writerReady(self, writer_id, domain, topic, typename, qos):
        if writer_id not in self._pending:
            return
        self._pending.remove(writer_id)
        if not self._pending and not self._preparing:
            self.timeout.stop()
            self._begin()
        else:
            self.changed.emit()

    @Slot(str, str)
    def _writerFailed(self, writer_id, error):
        if writer_id in self._pending:
            self._fail(error)

    def _send(self):
        if not self._playing or self._pending or self._waiting:
            return
        remaining = math.ceil((self._due - time.monotonic()) * 1000)
        if remaining > 0:
            self.timer.start(min(remaining, 2147483647))
            return
        entry = self._entries[self._cursor]
        # Conversion and DDS writes both run on the dispatcher's worker thread.
        data = self._messages[entry["message_id"]]
        self._waiting = True
        self._inflight = entry["writer_id"]
        self.timeout.start()
        sender = self._senders[self.tester.threads[entry["domain"]]]
        signal = sender.dispose if entry["operation"] == "dispose" else sender.write
        signal.emit(self._inflight, data)

    @Slot(str, bool, str)
    def _written(self, writer_id, success, error):
        if not self._waiting or writer_id != self._inflight:
            return
        self._waiting = False
        self._inflight = None
        self.timeout.stop()
        if not success:
            self._fail(error)
            return
        self._completed += 1
        if not self._playing:
            self.stop()
            return
        previous = self._entries[self._cursor]
        if self._cursor == len(self._entries) - 1:
            if not self._repeat:
                self.stop()
                return
            self._cursor = self._completed = 0
            # Keep omitted leading/trailing delays when the selection wraps.
            gap = (self._cycle_duration_ms - previous["offset_ms"] + self._entries[0]["offset_ms"]
                   if self._use_delays else self._interval)
        else:
            self._cursor += 1
            current = self._entries[self._cursor]
            gap = current["offset_ms"] - previous["offset_ms"] if self._use_delays else self._interval
        self._due += gap / 1000
        self.changed.emit()
        self.timer.start(0)

    @Slot()
    def stop(self):
        self.timer.stop()
        self.prepareTimer.stop()
        self._preparation = None
        if self._preparing:
            self._pending.clear()  # Preparation has not requested any writers.
        self._playing = self._preparing = False
        self._messages.clear()
        # Keep an in-flight operation and pending creations tracked. Editing or
        # restarting is safe only after their acknowledgements have arrived.
        self.changed.emit()

    def _fail(self, error):
        self.timer.stop()
        self.timeout.stop()
        self.prepareTimer.stop()
        self._preparation = None
        self._playing = self._preparing = False
        self._pending.clear()
        self._messages.clear()
        self.changed.emit()
        message = qtTrId("tester.sequence.error").replace("%1", str(error))
        logging.error(message)
        self.operationError.emit(message)

    def clear(self):
        if self.busy:
            return
        self._sequence = None
        self._entries.clear()
        self._completed = 0
        self.changed.emit()

    @Slot()
    def shutdown(self):
        self._closed = True
        self.stop()
        self.timeout.stop()
