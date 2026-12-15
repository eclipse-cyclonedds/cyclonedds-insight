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

import threading
import time
import unittest
from contextlib import nullcontext
from dataclasses import dataclass
from types import SimpleNamespace
from unittest.mock import patch

from PySide6.QtCore import QCoreApplication, QEventLoop, QObject, QThread, QTimer, Signal
from cyclonedds.idl import IdlStruct
from cyclonedds.idl.types import int32, sequence

from dds_access.dispatcher import DispatcherThread
from models.sequence_playback import SequencePlayback
from models.tester_model import SequenceItem, WriterItem
from module_handler import DataModelHandler


@dataclass
class ReplaySample(IdlStruct, typename="ReplaySample"):
    value: int32
    values: sequence[int32]


class Repository(QObject):
    newWriterSignal = Signal(str, int, str, str, object)
    endpointFailed = Signal(str, str)


class Worker(DispatcherThread):
    """Use the production command drain without creating network endpoints."""
    def __init__(self):
        super().__init__("writer", 0, "test", None, None, None)
        self.wake = threading.Event()
        self.guardCondition = SimpleNamespace(set=lambda value: self.wake.set() if value else None)
        self.done = threading.Event()
        self.sent = []
        self.writerData["writer"] = (None, self, "test")

    def run(self):
        try:
            while not self.done.is_set():
                self.wake.wait(0.01)
                self.wake.clear()
                self._drainEndpointCommands()
                self._drainSequenceCommands()
        finally:
            self._sequenceHandler = None
            self._sequenceTypeSnapshot = None

    def write(self, sample):
        self.sent.append(("write", sample, QThread.currentThread(), time.monotonic()))

    def dispose(self, sample):
        self.sent.append(("dispose", sample, QThread.currentThread(), time.monotonic()))


class PlaybackTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QCoreApplication.instance() or QCoreApplication([])

    def setUp(self):
        self.handler = DataModelHandler()
        self.handler.addTypeFromNetwork("ReplaySample", ReplaySample)
        root = self.handler.sampleToJson("ReplaySample", ReplaySample(7, [1, 2, 3]))["root"]
        writer = WriterItem.fromImported({
            "id": "writer", "domain_id": 0, "topic_name": "test", "topic_type": "ReplaySample",
            "qos": {}, "messages": [{"root": root}], "ids": ["message"],
            "names": ["Message"], "index_by_id": {"message": 0}, "hidden": True,
        }, lambda *args: self.fail("Replay must not materialize an editor on the GUI thread"))
        writer.isStarted = True
        self.worker = Worker()
        self.worker.start()
        self.tester = QObject()
        self.tester.dataModelHandler = self.handler
        self.tester.datamodelRepoModel = Repository()
        self.tester.items = {"writer": writer}
        self.tester.threads = {0: self.worker}
        self.tester._startWriter = lambda writer_id: None
        self.playback = SequencePlayback(self.tester)
        self.errors = []
        self.playback.operationError.connect(self.errors.append)
        self.sequence = SequenceItem("Recording")
        self.ticks = 0
        self.heartbeat = QTimer()
        self.heartbeat.setInterval(1)
        self.heartbeat.timeout.connect(self.tick)
        self.heartbeat.start()

    def tick(self):
        self.ticks += 1

    def tearDown(self):
        self.heartbeat.stop()
        self.playback.shutdown()
        self.worker.done.set()
        self.worker.wake.set()
        self.assertTrue(self.worker.wait(3000))

    def wait_until(self, condition, timeout=30):
        # Block until the next event instead of sleeping: the time-sliced
        # preparation gets one slice per call, and sleep(0.001) can last 10+ ms
        # on loaded CI runners (macOS), which starved 100000-step preparations.
        # The 1 ms heartbeat guarantees a wake-up, so conditions changed by the
        # worker thread and the deadline are still checked regularly. A nested
        # QEventLoop is avoided on purpose: it would also run deferred deletes
        # left behind by earlier test modules. The timeout only matters when
        # the condition never becomes true.
        deadline = time.monotonic() + timeout
        while not condition() and time.monotonic() < deadline:
            self.app.processEvents(QEventLoop.AllEvents | QEventLoop.WaitForMoreEvents)
        self.assertTrue(condition(), self.errors)

    def steps(self, count):
        self.sequence.sequenceSteps = [
            {"message_id": "message", "operation": "write", "delay_ms": 0} for _ in range(count)]

    def test_new_writers_settle_before_first_send(self):
        self.steps(2)
        self.tester.items["writer"].isStarted = False
        self.tester._startWriter = lambda writer_id: QTimer.singleShot(
            0, lambda: self.tester.datamodelRepoModel.newWriterSignal.emit(writer_id, 0, "test", "ReplaySample", {}))
        with patch("models.sequence_playback.WRITER_SETTLE_MS", 300):
            started = time.monotonic()
            self.playback.start(self.sequence, self.sequence.selectedRows, True, 1, settle_new_writers=True)
            self.wait_until(lambda: len(self.worker.sent) == 2 and not self.playback.busy)
        self.assertGreaterEqual(self.worker.sent[0][3] - started, 0.3)
        self.assertFalse(self.errors)

    def test_running_writers_send_without_settle_pause(self):
        self.steps(1)
        with patch("models.sequence_playback.WRITER_SETTLE_MS", 2000):
            started = time.monotonic()
            self.playback.start(self.sequence, self.sequence.selectedRows, True, 1, settle_new_writers=True)
            self.wait_until(lambda: len(self.worker.sent) == 1)
        self.assertLess(self.worker.sent[0][3] - started, 1.0)

    def test_endpoint_creation_does_not_wait_or_construct_on_ui_thread(self):
        from models.datamodel_model.datamodel_model import DatamodelModel
        initial = DispatcherThread("first", 1, "test", ReplaySample, (None,) * 4, None)
        repo = SimpleNamespace(
            threads={}, pendingEndpoints={}, onData=lambda *args: None,
            endpointCreated=lambda *args: None, endpointCreationFailed=lambda *args: None)
        with patch("models.datamodel_model.datamodel_model.DispatcherThread", return_value=initial), \
                patch.object(initial, "start"), \
                patch.object(initial, "isSetUpDone", side_effect=AssertionError("GUI waited for DDS")):
            DatamodelModel.createEndpoint(repo, "first", 1, "test", ReplaySample, (None,) * 4, None, "ReplaySample")
        # Requests arriving during initialization are queued even without a guard.
        initial.addEndpoint("second", "test", ReplaySample, (None,) * 4, None)
        self.assertEqual(initial.endpointCommands.get_nowait()[0], "second")
        created = []
        self.worker._createEndpoint = lambda *args: created.append((args[0], QThread.currentThread()))
        self.worker.addEndpoint("later", "test", ReplaySample, (None,) * 4, None)
        self.wait_until(lambda: bool(created))
        self.assertEqual(created, [("later", self.worker)])

    def test_shutdown_requested_before_domain_initialization_is_retained(self):
        dispatcher = DispatcherThread("initial", 1, "test", ReplaySample, (None,) * 4, None)
        dispatcher.stop()
        with patch("dds_access.dispatcher.DomainParticipantFactory.get_participant", return_value=nullcontext(None)), \
                patch.object(dispatcher, "_createEndpoint") as create:
            dispatcher.run()
        create.assert_not_called()
        self.assertFalse(dispatcher.running)
        self.assertTrue(dispatcher.isSetUpDone())

    def test_large_preparation_yields_and_can_be_cancelled(self):
        self.steps(100000)
        self.playback.start(self.sequence, self.sequence.selectedRows, True, 1)
        self.assertTrue(self.playback.preparing)
        self.assertFalse(self.playback._entries)
        self.wait_until(lambda: self.ticks >= 3)
        self.assertTrue(self.playback.preparing)
        self.playback.stop()
        self.assertFalse(self.playback.busy)
        self.assertFalse(self.playback._messages)
        self.assertFalse(self.worker.sent)

    def test_large_preparation_completes_while_gui_timer_runs(self):
        self.steps(100000)
        with patch.object(self.playback, "_begin"):
            self.playback.start(self.sequence, self.sequence.selectedRows, True, 1)
            self.wait_until(lambda: not self.playback.preparing)
        self.assertEqual(self.playback.total, 100000)
        self.assertEqual(len(self.playback._messages), 1)
        self.assertGreater(self.ticks, 3)
        self.assertEqual(self.errors, [])

    def test_conversion_runs_on_worker_and_preserves_operations(self):
        self.steps(3)
        self.sequence.sequenceSteps[1].update(operation="dispose", delay_ms=20)
        converted_threads = []
        original = DataModelHandler.sampleFromJson
        def convert(handler, *args):
            converted_threads.append(QThread.currentThread())
            time.sleep(0.025)  # A costly conversion must not stall the UI timer.
            return original(handler, *args)
        with patch.object(DataModelHandler, "sampleFromJson", convert):
            self.playback.start(self.sequence, [0, 1, 2], True, 1)
            self.wait_until(lambda: not self.playback.busy)
        self.assertEqual(self.errors, [])
        self.assertEqual([entry[0] for entry in self.worker.sent], ["write", "dispose", "write"])
        self.assertTrue(all(entry[1] == ReplaySample(7, [1, 2, 3]) for entry in self.worker.sent))
        self.assertTrue(all(thread == self.worker for thread in converted_threads))
        self.assertGreater(self.ticks, 10)
        self.assertEqual(self.playback.completed, 3)

    def test_repeat_fixed_interval(self):
        self.steps(2)
        self.playback.start(self.sequence, [1], False, 20, repeat=True)
        self.wait_until(lambda: len(self.worker.sent) >= 3)
        self.playback.stop()
        self.wait_until(lambda: not self.playback.busy)
        self.assertTrue(all(entry[0] == "write" for entry in self.worker.sent))
        self.assertGreaterEqual(self.worker.sent[2][3] - self.worker.sent[0][3], 0.03)

    def test_stop_waits_for_current_conversion_without_sending_later_steps(self):
        self.steps(2)
        entered, release = threading.Event(), threading.Event()
        original = DataModelHandler.sampleFromJson
        def convert(handler, *args):
            entered.set()
            release.wait(2)
            return original(handler, *args)
        with patch.object(DataModelHandler, "sampleFromJson", convert):
            self.playback.start(self.sequence, [0, 1], True, 1)
            try:
                self.wait_until(entered.is_set)
                self.playback.stop()
                self.assertTrue(self.playback.busy)
                self.assertFalse(self.playback.playing)
            finally:
                release.set()
            self.wait_until(lambda: not self.playback.busy)
        self.assertEqual(len(self.worker.sent), 1)

    def test_stop_during_writer_start_waits_for_acknowledgement(self):
        self.steps(1)
        self.tester.items["writer"].isStarted = False
        requested = []
        self.tester._startWriter = requested.append
        self.playback.start(self.sequence, [0], True, 1)
        self.wait_until(lambda: bool(requested))
        self.playback.stop()
        self.assertTrue(self.playback.busy)
        self.tester.datamodelRepoModel.newWriterSignal.emit("writer", 0, "test", "ReplaySample", {})
        self.assertFalse(self.playback.busy)
        self.assertFalse(self.worker.sent)

    def test_conversion_error_is_reported_and_playback_unlocks(self):
        self.steps(1)
        with patch.object(DataModelHandler, "sampleFromJson", side_effect=ValueError("bad sample")):
            self.playback.start(self.sequence, [0], True, 1)
            self.wait_until(lambda: not self.playback.busy)
        self.assertEqual(len(self.errors), 1)
        self.assertFalse(self.worker.sent)

    def test_missing_reference_fails_before_writers_start(self):
        self.steps(1)
        self.sequence.sequenceSteps[0]["message_id"] = "missing"
        self.playback.start(self.sequence, [0], True, 1)
        self.wait_until(lambda: not self.playback.busy)
        self.assertEqual(len(self.errors), 1)
        self.assertFalse(self.worker.sent)


if __name__ == "__main__":
    unittest.main()
