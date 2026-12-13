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

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QCoreApplication, QObject, Signal

from models.replay_model import ReplayModel, ReplayTabsModel
from models.tester_model import TesterModel
from module_handler import DataModelHandler
from test_sequence_playback import ReplaySample


class Repository(QObject):
    newWriterSignal = Signal(str, int, str, str, object)
    endpointFailed = Signal(str, str)

    def createEndpointFromTester(self, *args):
        pass


class ImmediateIo(QObject):
    changed = Signal()
    busy = False

    def start(self, operation, function, callback):
        try:
            result = function(lambda value: None, lambda: None)
        except Exception as error:
            callback(None, str(error))
        else:
            callback(result, None)
        return True


class Thread(QObject):
    def __init__(self):
        super().__init__()
        self.deleted = []

    def deleteWriter(self, writer_id):
        self.deleted.append(writer_id)

    def write(self, *args):
        pass

    def dispose(self, *args):
        pass

    def unregisterInstance(self, *args):
        pass


class ReplayModelTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QCoreApplication.instance() or QCoreApplication([])

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "recording.json"
        self.path.write_text(json.dumps({
            "presets": [{"id": "writer", "topic_name": "test", "topic_type": "ReplaySample",
                         "domain_id": 0, "message": {"root": {}, "id": "writer"}}],
            "sequence_presets": [{"id": "sequence", "preset_name": "Recorded",
                                  "sequence_steps": [{"message_id": "writer", "operation": "dispose", "delay_ms": 123}]}],
        }))
        self.handler = DataModelHandler()
        self.handler.addTypeFromNetwork("ReplaySample", ReplaySample)
        self.repo = Repository()
        self.thread = Thread()
        self.replay = ReplayModel({0: self.thread}, self.handler, self.repo, presetIo=ImmediateIo())
        self.tester = TesterModel({0: self.thread}, self.handler, self.repo, presetIo=ImmediateIo(),
                                  excludedWriterIds=self.replay.writerIds)
        self.errors = []
        self.replay.operationError.connect(self.errors.append)
        self.addCleanup(self.replay.sequencePlayback.shutdown)
        self.addCleanup(self.tester.sequencePlayback.shutdown)

    def test_same_file_imports_into_independent_replay_and_editable_tester(self):
        self.assertTrue(self.tester.importJson(str(self.path)))
        self.assertTrue(self.replay.loadFile(str(self.path)))
        self.assertEqual(self.tester.count, 2)
        self.assertEqual(self.replay.sequenceNames, ["Recorded"])
        self.assertEqual(self.replay.stepCount, 1)
        self.assertTrue(set(self.tester.items).isdisjoint(self.replay.items))
        self.assertEqual(self.replay.fileName, "recording.json")
        self.assertFalse(self.replay.sequencePlayback.busy)
        self.assertTrue(all(tree is None for item in self.replay.items.values()
                            if hasattr(item, "dataTreeModels") for tree in item.dataTreeModels))
        self.assertFalse(self.errors)

    def test_writer_notifications_and_tester_clear_preserve_replay(self):
        self.replay.loadFile(str(self.path))
        replay_id = next(iter(self.replay.writerIds))
        self.repo.newWriterSignal.emit(replay_id, 0, "test", "ReplaySample", {})
        self.assertEqual(self.tester.count, 0)
        self.assertTrue(self.replay.items[replay_id].getIsStarted())
        self.repo.newWriterSignal.emit("tester-writer", 0, "test", "ReplaySample", {})
        self.assertEqual(self.tester.count, 1)
        self.assertNotIn("tester-writer", self.replay.items)
        self.tester.deleteAllWriters()
        self.assertEqual(self.thread.deleted, ["tester-writer"])
        self.assertIn(replay_id, self.replay.items)

    def test_replacement_releases_old_writers_and_failed_import_keeps_session(self):
        self.replay.loadFile(str(self.path))
        old_ids = set(self.replay.writerIds)
        self.replay.loadFile(str(self.path))
        self.assertEqual(self.replay.count, 2)
        self.assertTrue(old_ids.isdisjoint(self.replay.writerIds))
        self.assertEqual(set(self.thread.deleted), old_ids)
        current_ids = set(self.replay.items)
        invalid = Path(self.directory.name) / "broken.json"
        invalid.write_text("broken json")
        self.replay.loadFile(str(invalid))
        self.assertEqual(set(self.replay.items), current_ids)
        self.assertEqual(self.replay.filePath, str(self.path))
        self.assertEqual(len(self.errors), 1)

    def test_multiple_sequences_are_forwarded_to_playback(self):
        document = json.loads(self.path.read_text())
        document["sequence_presets"].append({"id": "other", "preset_name": "Other", "sequence_items": ["writer"]})
        self.path.write_text(json.dumps(document))
        self.replay.loadFile(str(self.path))
        self.replay.selectedSequence = 1
        with patch.object(self.replay.sequencePlayback, "start") as start:
            self.replay.play()
        self.assertEqual(start.call_args.args[0].getPresetName(), "Other")
        self.assertEqual(start.call_args.args[2:4], (False, 100))
        self.assertEqual(start.call_args.kwargs, {"settle_new_writers": True})
        self.assertEqual(self.replay.selectedSequence, 1)

    def test_steps_expose_offsets_and_skip_unchecked_steps(self):
        document = json.loads(self.path.read_text())
        document["sequence_presets"][0]["sequence_steps"] += [
            {"message_id": "writer", "operation": "write", "delay_ms": 50},
            {"message_id": "writer", "operation": "write", "delay_ms": 0.5}]
        self.path.write_text(json.dumps(document))
        self.replay.loadFile(str(self.path))
        self.replay.useRecordedTiming = True
        steps = self.replay.steps
        self.assertEqual(steps.count, 3)
        self.assertEqual(self.replay.stepOffsets, [0, 50, 50.5])
        steps.setSelected(1, False)
        # Skipped steps keep their delay in the timeline.
        self.assertEqual(self.replay.stepOffsets, [0, -1, 50.5])
        with patch.object(self.replay.sequencePlayback, "start") as start:
            self.replay.play()
        self.assertEqual(start.call_args.args[1], [0, 2])
        steps.selectAll(False)
        with patch.object(self.replay.sequencePlayback, "start") as start:
            self.replay.play()
        start.assert_not_called()
        self.assertFalse(self.errors)

    def test_fixed_interval_is_default_and_recorded_timing_is_optional(self):
        document = json.loads(self.path.read_text())
        document["sequence_presets"][0]["sequence_steps"] += [
            {"message_id": "writer", "operation": "write", "delay_ms": 50},
            {"message_id": "writer", "operation": "write", "delay_ms": 20}]
        self.path.write_text(json.dumps(document))
        self.replay.loadFile(str(self.path))
        self.assertFalse(self.replay.useRecordedTiming)
        self.assertEqual(self.replay.interval, 100)
        self.assertEqual(self.replay.stepOffsets, [0, 100, 200])
        changes = []
        self.replay.timingChanged.connect(lambda: changes.append(True))
        self.replay.interval = 40
        self.assertTrue(changes)
        self.assertEqual(self.replay.stepOffsets, [0, 40, 80])
        self.replay.interval = 0  # Out of range values are ignored.
        self.assertEqual(self.replay.interval, 40)
        with patch.object(self.replay.sequencePlayback, "start") as start:
            self.replay.play()
        self.assertEqual(start.call_args.args[2:4], (False, 40))
        self.replay.useRecordedTiming = True
        self.assertEqual(self.replay.stepOffsets, [0, 50, 70])
        with patch.object(self.replay.sequencePlayback, "start") as start:
            self.replay.play()
        self.assertEqual(start.call_args.args[2], True)

    def test_additional_message_references_are_remapped_and_preserved(self):
        document = json.loads(self.path.read_text())
        document["presets"][0]["messages"] = [{"id": "second-message", "root": {}}]
        document["sequence_presets"][0]["sequence_steps"].append(
            {"message_id": "second-message", "operation": "write", "delay_ms": 456})
        self.path.write_text(json.dumps(document))
        self.replay.loadFile(str(self.path))
        sequence = self.replay._sequences[0]
        self.assertEqual([step["operation"] for step in sequence.sequenceSteps], ["dispose", "write"])
        self.assertEqual([step["delay_ms"] for step in sequence.sequenceSteps], [123, 456])
        for reference in sequence.sequenceItems:
            self.assertNotIn(reference, ["writer", "second-message"])
            self.assertTrue(self.replay._getDataReference(reference)[0])
        self.assertFalse(self.errors)

    def test_legacy_recording_without_sequence_gets_playable_sequence(self):
        document = json.loads(self.path.read_text())
        del document["sequence_presets"]
        self.path.write_text(json.dumps(document))
        self.replay.loadFile(str(self.path))
        self.assertEqual(self.replay.stepCount, 1)
        self.assertEqual(len(self.replay.sequenceNames), 1)
        self.assertFalse(self.errors)

    def test_shared_io_reports_an_operation_blocked_by_other_playback(self):
        from utils.preset_io import PresetIo
        io = PresetIo()
        errors = []
        io.failed.connect(errors.append)
        io.allowed = lambda: False
        self.assertFalse(io.start("import", lambda *args: None, lambda *args: None))
        self.assertEqual(len(errors), 1)
        self.assertFalse(io.busy)

    def test_dynamic_tabs_open_independently_and_close_only_their_own_session(self):
        tabs = ReplayTabsModel({0: self.thread}, self.handler, self.repo, ImmediateIo())
        self.addCleanup(tabs.shutdown)
        opened, closed = [], []
        tabs.opened.connect(opened.append)
        tabs.closed.connect(closed.append)
        self.assertEqual(tabs.count, 0)
        tabs.loadFile(str(self.path))
        tabs.loadFile(str(self.path))
        self.assertEqual(opened, [0, 1])
        self.assertEqual(tabs.count, 2)
        self.assertEqual(tabs.data(tabs.index(0), tabs.TitleRole), "recording.json")
        first, second = tabs._sessions
        self.assertTrue(set(first.items).isdisjoint(second.items))
        first_writers = set(first.writerIds)
        second_writers = set(second.writerIds)
        tabs.closeTab(0)
        self.assertEqual(closed, [0])
        self.assertEqual(tabs.count, 1)
        self.assertIs(tabs._sessions[0], second)
        self.assertEqual(tabs.writerIds, second_writers)
        self.assertEqual(set(self.thread.deleted), first_writers)
        tabs.closeTab(0)
        self.assertEqual(tabs.count, 0)
        self.assertEqual(tabs.writerIds, set())

    def test_close_tab_waits_for_inflight_acknowledgement_before_releasing_writer(self):
        tabs = ReplayTabsModel({0: self.thread}, self.handler, self.repo, ImmediateIo())
        self.addCleanup(tabs.shutdown)
        tabs.loadFile(str(self.path))
        session = tabs._sessions[0]
        writer_id = next(iter(session.writerIds))
        session.sequencePlayback._waiting = True
        session.sequencePlayback._inflight = writer_id
        tabs.closeTab(0)
        self.assertEqual(tabs.count, 0)
        self.assertTrue(tabs.busy)
        self.assertIn(writer_id, tabs.writerIds)
        self.assertFalse(self.thread.deleted)
        session.sequencePlayback._written(writer_id, True, "")
        self.assertFalse(tabs.busy)
        self.assertFalse(tabs.writerIds)
        self.assertEqual(self.thread.deleted, [writer_id])

    def test_failed_import_creates_no_empty_tab(self):
        tabs = ReplayTabsModel({0: self.thread}, self.handler, self.repo, ImmediateIo())
        self.addCleanup(tabs.shutdown)
        self.path.write_text("invalid JSON")
        tabs.loadFile(str(self.path))
        self.assertEqual(tabs.count, 0)
        self.assertIsNone(tabs._loading)
        self.assertFalse(tabs.writerIds)

    def _closed_tab_with_unacknowledged_writer(self):
        tabs = ReplayTabsModel({0: self.thread}, self.handler, self.repo, ImmediateIo())
        self.addCleanup(tabs.shutdown)
        tester = TesterModel({0: self.thread}, self.handler, self.repo, presetIo=ImmediateIo(),
                             excludedWriterIds=tabs.writerIds)
        self.addCleanup(tester.sequencePlayback.shutdown)
        tabs.loadFile(str(self.path))
        session = tabs._sessions[0]
        writer_id = next(iter(session.writerIds))
        # Playback requested the writer, then failed (e.g. timeout) and stopped waiting.
        session._startWriter(writer_id)
        self.assertFalse(session.sequencePlayback.busy)
        tabs.closeTab(0)
        self.assertEqual(tabs.count, 0)
        self.assertIn(writer_id, tabs.writerIds)
        return tabs, tester, writer_id

    def test_late_writer_of_closed_tab_is_deleted_instead_of_adopted_by_tester(self):
        tabs, tester, writer_id = self._closed_tab_with_unacknowledged_writer()
        deleted = self.thread.deleted.count(writer_id)
        self.repo.newWriterSignal.emit(writer_id, 0, "test", "ReplaySample", {})
        self.assertNotIn(writer_id, tester.items)
        self.assertEqual(self.thread.deleted.count(writer_id), deleted + 1)
        QCoreApplication.processEvents()
        self.assertFalse(tabs.writerIds)
        self.assertFalse(tabs._orphanStarts)

    def test_failed_writer_of_closed_tab_is_forgotten(self):
        tabs, tester, writer_id = self._closed_tab_with_unacknowledged_writer()
        self.repo.endpointFailed.emit(writer_id, "failed")
        QCoreApplication.processEvents()
        self.assertFalse(tabs.writerIds)
        self.assertFalse(tabs._orphanStarts)

    def test_successful_load_reports_one_result_and_opens_one_tab(self):
        tabs = ReplayTabsModel({0: self.thread}, self.handler, self.repo, ImmediateIo())
        self.addCleanup(tabs.shutdown)
        results, opened = [], []
        tabs.opened.connect(opened.append)
        original = ReplayModel._recordingDone
        def record(session, *args):
            session.loadFinished.connect(results.append)
            original(session, *args)
        with patch.object(ReplayModel, "_recordingDone", record):
            self.assertTrue(tabs.loadFile(str(self.path)))
        self.assertEqual(results, [True])
        self.assertEqual(opened, [0])
        self.assertIsNone(tabs._loading)

    def test_can_load_follows_shared_io_permission(self):
        io = ImmediateIo()
        blocked = [False]
        io.allowed = lambda: not blocked[0]
        tabs = ReplayTabsModel({0: self.thread}, self.handler, self.repo, io)
        self.addCleanup(tabs.shutdown)
        self.assertTrue(tabs.canLoad)
        blocked[0] = True
        self.assertFalse(tabs.canLoad)

    def test_busy_session_rejects_loading_and_setting_changes(self):
        self.replay.loadFile(str(self.path))
        with patch.object(type(self.replay.sequencePlayback), "busy", new=property(lambda self: True)):
            self.assertFalse(self.replay.loadFile(str(self.path)))
            self.replay.interval = 500
            self.assertEqual(self.replay.interval, 100)
            self.replay.useRecordedTiming = True
            self.assertFalse(self.replay.useRecordedTiming)
        self.assertEqual(len(self.errors), 1)


if __name__ == "__main__":
    unittest.main()
