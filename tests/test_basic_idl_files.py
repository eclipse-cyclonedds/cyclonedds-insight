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

"""Imports all IDL files in tests/idl with idlc, as the IDL import does, and
checks every topic in the Tester, the Listener and presets. The basic files
cover structs, sequences, arrays, optionals and enums with and without
modules."""

import glob
import os
import unittest

from PySide6.QtCore import QModelIndex

from models.data_tree_model import DataTreeModel
from test_module_handler import QtTestCase
from test_tester_unions import child
from test_union_idl_files import IDL_DIR, TesterActions, item

ALL_IDL_FILES = sorted(glob.glob(os.path.join(IDL_DIR, "*.idl")))
BASIC_TOPICS = [
    "GlobalSample",
    "Heartbeat",
    "insight_basic::Status",
    "insight_basic::fleet::Summary",
    "insight_basic::fleet::depot::Vehicle",
    "insight_basic::fleet::vehicle::Vehicle",
    "insight_collections::Collections",
    "insight_collections::Record",
]
UNION_TOPICS = ["insight_union::commands::CommandMessage", "insight_union::reports::Report"]
COLLECTIONS = "insight_collections::Collections"


class AllIdlFilesTest(TesterActions, QtTestCase):
    """Every topic of every IDL file in tests/idl works in Tester and Listener."""

    def setUp(self):
        self.idlImport = self.importIdl(None, idlFiles=ALL_IDL_FILES)
        self.handler = self.idlImport.load()
        self.T = self.handler.allTypes

    def test_import_finds_every_topic(self):
        self.assertEqual(self.idlImport.errors, [])
        self.assertEqual(sorted(self.handler.topLevelTypes), sorted(BASIC_TOPICS + UNION_TOPICS))

    def test_every_topic_in_tester_preset_and_listener(self):
        for topic in self.handler.topLevelTypes:
            with self.subTest(topic=topic):
                missing = set()
                root = self.handler.getRootNode(topic, missing)
                self.assertEqual(missing, set())

                self.createWriter(topic)
                sample = self.tree.getDataObj()
                data = sample.serialize()
                self.assertEqual(type(sample).deserialize(data).serialize(), data)
                self.assertPresetRoundTrip(topic, sample)

                received = self.handler.sampleToJson(topic, root.dataType, enum_names=True)["root"]
                self.assertEqual(received, self.tree.toJson()["root"])

    def test_add_elements_after_first_write(self):
        """The bindings rewrite a type's inner types when it is first used. Adding
        elements to every sequence and optional afterwards must still work."""
        for topic in self.handler.topLevelTypes:
            with self.subTest(topic=topic):
                self.createWriter(topic)
                self.tree.getDataObj().serialize()

                def fill(parent, depth):
                    for row in range(self.tree.rowCount(parent)):
                        index = self.tree.index(row, 0, parent)
                        role = index.internalPointer().role
                        if role in (DataTreeModel.IsSequenceRole, DataTreeModel.IsOptionalRole) and depth < 4:
                            self.add(index)
                        fill(index, depth + 1)
                fill(QModelIndex(), 0)

                sample = self.tree.getDataObj()
                data = sample.serialize()
                self.assertEqual(type(sample).deserialize(data).serialize(), data)
                self.assertPresetRoundTrip(topic, sample)
                self.assertEqual(self.handler.sampleToJson(topic, sample)["root"], self.tree.toJson()["root"])

    def test_same_struct_name_in_two_modules(self):
        vehicle = self.T["insight_basic::fleet::vehicle::Vehicle"]
        parked = self.T["insight_basic::fleet::depot::Vehicle"]

        self.assertIsNot(vehicle, parked)
        self.assertEqual(list(self.handler.structMembers["insight_basic::fleet::vehicle::Vehicle"]),
                         ["plate", "engine", "position", "reserveFuel"])
        self.assertEqual(list(self.handler.structMembers["insight_basic::fleet::depot::Vehicle"]),
                         ["slot", "engine"])

    def test_global_sample(self):
        self.createWriter("GlobalSample")
        top = QModelIndex()
        T = self.T

        self.set(top, "id", "3")
        self.tree.setData(child(self.tree, top, "level"), 2)
        self.set(top, "count", "-5")
        self.set(top, "label", "front")
        self.set(child(self.tree, top, "origin"), "y", "1.5")
        point = self.add(child(self.tree, top, "path"))
        self.set(point, "x", "2.5")
        self.set(top, "active", "true")

        expected = T["GlobalSample"](id=3, level=T["Level"].LEVEL_HIGH, count=-5, label="front",
                                     origin=T["Point2D"](0.0, 1.5), path=[T["Point2D"](2.5, 0.0)],
                                     active=True)
        self.assertSample(expected)
        root, _ = self.assertPresetRoundTrip("GlobalSample", expected)
        self.assertEqual(root["path"], [{"__value__": {"x": 2.5, "y": 0.0}}])

    def test_summary_with_sequences_of_structs_from_nested_modules(self):
        self.createWriter("insight_basic::fleet::Summary")
        top = QModelIndex()
        T = self.T
        vehicle = "insight_basic::fleet::vehicle::"

        car = self.add(child(self.tree, top, "vehicles"))
        self.set(car, "plate", "AB-12")
        engine = child(self.tree, car, "engine")
        self.tree.setData(child(self.tree, engine, "fuel"), 1)
        self.set(engine, "power", "150")
        self.set(child(self.tree, car, "position"), "latitude", "48.1")
        self.tree.setData(child(self.tree, car, "reserveFuel"), 1)
        slot = self.add(child(self.tree, top, "parked"))
        self.set(slot, "slot", "4")
        self.set(top, "total", "1")

        electric = T[vehicle + "Fuel"].FUEL_ELECTRIC
        expected = T["insight_basic::fleet::Summary"](
            vehicles=[T[vehicle + "Vehicle"](plate="AB-12", engine=T[vehicle + "Engine"](electric, 150),
                                             position=T[vehicle + "Position"](48.1, 0.0),
                                             reserveFuel=electric)],
            parked=[T["insight_basic::fleet::depot::Vehicle"](
                slot=4, engine=T[vehicle + "Engine"](T[vehicle + "Fuel"].FUEL_DIESEL, 0))],
            total=1)
        self.assertSample(expected)
        self.assertPresetRoundTrip("insight_basic::fleet::Summary", expected)

    def test_collections(self):
        self.createWriter(COLLECTIONS)
        top = QModelIndex()
        T = self.T

        def addValue(sequence, value):
            self.tree.setData(self.first(self.add(sequence)), value)

        self.set(top, "id", "9")
        addValue(child(self.tree, top, "payload"), "255")
        addValue(child(self.tree, top, "smallPayload"), "7")
        addValue(child(self.tree, top, "flags"), "true")
        addValue(child(self.tree, top, "modes"), 1)
        addValue(child(self.tree, top, "readings"), "0.5")
        addValue(child(self.tree, top, "longs"), "-1")

        row = self.first(self.add(child(self.tree, top, "matrix")))
        addValue(row, "11")
        addValue(row, "12")

        addValue(child(self.tree, top, "words"), "alpha")
        addValue(child(self.tree, top, "shortWords"), "beta")

        position = child(self.tree, top, "position")
        self.tree.setData(self.first(self.tree.index(2, 0, position)), "3.5")
        pose = child(self.tree, top, "pose")
        self.tree.setData(self.first(self.tree.index(0, 0, self.first(self.tree.index(1, 0, pose)))), "1.5")
        grid = child(self.tree, top, "grid")
        self.tree.setData(self.first(self.tree.index(2, 0, self.first(self.tree.index(1, 0, grid)))), "5")

        items = child(self.tree, top, "items")
        secondItem = self.tree.index(1, 0, items)
        self.set(secondItem, "id", "2")
        self.tree.setData(child(self.tree, secondItem, "mode"), 1)
        listed = self.add(child(self.tree, top, "itemList"))
        self.set(listed, "id", "3")
        nested = self.first(self.add(child(self.tree, top, "nestedLists")))
        self.set(self.add(nested), "id", "4")

        self.tree.setData(self.first(self.add(child(self.tree, top, "note"))), "hello")
        self.set(self.add(child(self.tree, top, "extra")), "id", "5")
        optionalLongs = self.first(self.add(child(self.tree, top, "optionalLongs")))
        addValue(optionalLongs, "6")

        Item, Mode = T["insight_collections::Item"], T["insight_collections::Mode"]
        expected = T[COLLECTIONS](
            id=9, payload=[255], smallPayload=[7], flags=[True], modes=[Mode.MODE_ON], readings=[0.5],
            longs=[-1], matrix=[[11, 12]], words=["alpha"], shortWords=["beta"],
            position=[0.0, 0.0, 3.5], pose=[[0.0, 0.0, 0.0], [1.5, 0.0, 0.0]],
            grid=[[0, 0, 0], [0, 0, 5]],
            items=[Item(0, Mode.MODE_OFF), Item(2, Mode.MODE_ON)], itemList=[Item(3, Mode.MODE_OFF)],
            nestedLists=[[Item(4, Mode.MODE_OFF)]],
            note="hello", extra=Item(5, Mode.MODE_OFF), optionalLongs=[6])
        self.assertSample(expected)

        root, _ = self.assertPresetRoundTrip(COLLECTIONS, expected)
        self.assertEqual(root["grid"], [item([item(0), item(0), item(0)]), item([item(0), item(0), item(5)])])
        received = self.handler.sampleToJson(COLLECTIONS, expected, enum_names=True)["root"]
        self.assertEqual(received, root)


if __name__ == "__main__":
    unittest.main()
