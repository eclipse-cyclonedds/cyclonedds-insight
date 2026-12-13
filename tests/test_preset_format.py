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
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

from PySide6.QtCore import QCoreApplication
from cyclonedds.idl import IdlStruct
from cyclonedds.idl.types import int32

from module_handler import DataModelHandler
from utils.preset_io import export_presets, export_recording, load_presets


@dataclass
class FormatSample(IdlStruct, typename="FormatSample"):
    value: int32


def nop(*args):
    pass


class PresetFormatTest(unittest.TestCase):
    """Record/Replay and Tester files share one format that older Testers can read.

    Tester 11.1 reads each writer from "message" plus "messages", uses the
    preset id as the id of the first message, and reads sequences only from
    "sequence_items" (a list of Write references). Newer fields are additions.
    """

    @classmethod
    def setUpClass(cls):
        cls.app = QCoreApplication.instance() or QCoreApplication([])

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name)
        self.handler = DataModelHandler()
        self.handler.addTypeFromNetwork("FormatSample", FormatSample)

    def tearDown(self):
        self.directory.cleanup()

    def root(self, value):
        return self.handler.sampleToJson("FormatSample", FormatSample(value))["root"]

    def assertReadableByOlderTester(self, document):
        references = set()
        for preset in document["presets"]:
            self.assertEqual(preset["message"]["id"], preset["id"])
            self.assertIsInstance(preset["messages"], list)
            references.add(preset["id"])
            references.update(message["id"] for message in preset["messages"])
        for sequence in document["sequence_presets"]:
            writes = [step["message_id"] for step in sequence["sequence_steps"] if step["operation"] == "write"]
            self.assertEqual(sequence["sequence_items"], writes)
            self.assertTrue(set(writes) <= references)

    def test_recording_export_is_readable_by_older_tester(self):
        reader = SimpleNamespace(id="reader", domainId=0, topic_name="format", topic_type="FormatSample", qos={})
        samples = [{"validData": operation == "write", "operation": operation, "sampleType": FormatSample,
                    "sampleCdr": FormatSample(value).serialize(), "topicType": "FormatSample",
                    "sourceTimestamp": index, "receivedTimestamp": index,
                    "replay": {"reader": reader, "writer_identity": writer, "received_monotonic_ns": index * 1_000_000}}
                   for index, (operation, writer, value) in enumerate(
                       [("write", "A", 1), ("write", "B", 2), ("dispose", "A", 1), ("write", "A", 3)])]
        export_recording(str(self.path / "recording.json"), samples, nop, nop, "Writer",
                         {FormatSample: self.handler.getTypeSnapshot()})
        document = json.loads((self.path / "recording.json").read_text())
        self.assertReadableByOlderTester(document)
        self.assertEqual([step["operation"] for step in document["sequence_presets"][0]["sequence_steps"]],
                         ["write", "write", "dispose", "write"])
        self.assertTrue(all(preset["hidden"] for preset in document["presets"]))

    def test_tester_export_is_readable_by_older_tester(self):
        writer = {"id": "writer", "domain_id": 0, "topic_name": "format", "topic_type": "FormatSample",
                  "preset_name": "Writer", "description": "", "hidden": True, "qos": {},
                  "messages": [{"root": self.root(1)}, {"root": self.root(2)}],
                  "ids": ["writer", "second"], "names": ["Data 1", "Data 2"]}
        sequence = {"id": "sequence", "preset_name": "Sequence", "description": "", "hidden": False,
                    "sequence_steps": [{"message_id": "second", "operation": "write", "delay_ms": 100},
                                       {"message_id": "writer", "operation": "dispose", "delay_ms": 50}]}
        export_presets(str(self.path / "tester.json"), [writer], [sequence], nop, nop)
        document = json.loads((self.path / "tester.json").read_text())
        self.assertReadableByOlderTester(document)
        self.assertTrue(document["presets"][0]["hidden"])

    def test_file_from_older_tester_imports_visibly_with_write_steps(self):
        # Shape written by Tester 11.1: no hidden flag, no sequence_steps, no timestamps.
        (self.path / "old.json").write_text(json.dumps({
            "presets": [{"id": "writer", "preset_name": "Writer", "description": "", "domain_id": 0,
                         "topic_name": "format", "topic_type": "FormatSample",
                         "message": {"root": self.root(1), "id": "writer", "name": "Data 1"},
                         "messages": [{"root": self.root(2), "id": "second", "name": "Data 2"}], "qos": {}}],
            "sequence_presets": [{"id": "sequence", "preset_name": "Sequence", "description": "",
                                  "sequence_items": ["second", "writer"]}]}))
        writers, sequences = load_presets([str(self.path / "old.json")], False, [], [], nop, nop)
        self.assertEqual([(preset["ids"], preset["hidden"]) for preset in writers], [(["writer", "second"], False)])
        self.assertFalse(sequences[0]["hidden"])
        self.assertEqual(sequences[0]["sequence_steps"],
                         [{"message_id": "second", "operation": "write", "delay_ms": 0},
                          {"message_id": "writer", "operation": "write", "delay_ms": 0}])


if __name__ == "__main__":
    unittest.main()
