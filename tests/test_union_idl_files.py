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

"""Imports the union IDL files in tests/idl with idlc and uses their unions in
the Tester, the Listener and presets, wherever a union can hide: behind
typedefs, in (typedef'd) sequences and arrays, in structs, in unions and as
optional, and switching between different structs."""

import os
import unittest

from PySide6.QtCore import QModelIndex

from models.data_tree_model import DataTreeModel
from models.tester_model import TesterModel
from test_module_handler import ROLE_NAMES, QtTestCase
from test_tester_unions import Repository, Worker, child

IDL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "idl")
IDL_FILES = [os.path.join(IDL_DIR, name)
             for name in ("union_shared.idl", "union_reports.idl", "union_commands.idl")]
TOPIC = "insight_union::reports::Report"
COMMAND_TOPIC = "insight_union::commands::CommandMessage"
SHARED = "insight_union::shared::"
VALUE_CASES = ["integer", "real", "text", "position"]


def item(value):
    """An element of a sequence, array or optional, as in every preset."""
    return {"__value__": {"__value__": value}}


def chars(value):
    """A sequence<char> lists its characters, as for struct members."""
    return [item(character) for character in value]


class TesterActions:
    """Tester actions on self.tester and self.tree, as the Tester view calls them."""

    def createWriter(self, topic):
        tester = TesterModel({0: Worker()}, self.handler, Repository())
        errors = []
        tester.operationError.connect(errors.append)
        tester.addWriter("w1", 0, "topic", topic, None)
        self.assertEqual(errors, [])
        self.tester = tester
        self.tree = tester.items["w1"].getDataTreeModel(0)
        return tester, self.tree

    def case(self, union, name):
        self.tester.setUnionCase(0, 0, union, self.tree.getUnionCaseModel(union).index(name))
        return child(self.tree, union, name)

    def add(self, parent):
        self.tester.addArrayItem(0, 0, parent)
        return self.tree.index(self.tree.rowCount(parent) - 1, 0, parent)

    def first(self, parent):
        return self.tree.index(0, 0, parent)

    def set(self, parent, name, value):
        self.tree.setData(child(self.tree, parent, name), value)

    def text(self, sequence, value):
        """ShortText is a sequence<char>: one element per character."""
        for character in value:
            self.tree.setData(self.first(self.add(sequence)), character)

    def assertSample(self, expected):
        self.assertEqual(self.tree.getDataObj().serialize(), expected.serialize())

    def assertPresetRoundTrip(self, topic, expected):
        root = self.tree.toJson()["root"]
        restored = DataTreeModel(self.handler.getRootNode(topic))
        restored.fromJson(root, self.handler)
        self.assertEqual(restored.getDataObj().serialize(), expected.serialize())
        self.assertEqual(self.handler.sampleFromJson(topic, root).serialize(), expected.serialize())
        return root, restored


class UnionIdlTestCase(TesterActions, QtTestCase):

    def setUp(self):
        self.idlImport = self.importIdl(None, idlFiles=IDL_FILES)
        self.handler = self.idlImport.load()
        self.T = self.handler.allTypes
        self.Value = self.T[SHARED + "Value"]
        self.Position = self.T[SHARED + "Position"]
        self.Selection = self.T[SHARED + "Selection"]


class UnionIdlFilesTest(UnionIdlTestCase):

    def fullSample(self):
        """A Report that sets a different case in every union."""
        Value, Position, Selection = self.Value, self.Position, self.Selection
        Reading = self.T["insight_union::reports::Reading"]
        return self.T[TOPIC](
            sourceId=7,
            value=Value(text="hello"),
            alias=Value(position=Position(0.5, 0.0)),
            values=[Value(real=1.5), Value(integer=3)],
            boundedAliases=[Value(text="x")],
            valuePair=[Value(integer=0), Value(real=2.5)],
            inlineArray=[Value(position=Position(0.0, 1.25)), Value(integer=0)],
            selections=[Selection(values=[Value(integer=9)]),
                        Selection(positions=[Position(3.0, 0.0)]),
                        Selection(comment="note")],
            reading=Reading(value=Value(real=4.5), optionalValue=Value(integer=11)),
            readings=[Reading(value=Value(text="r"), optionalValue=None)],
            optionalSelection=Selection(comment="opt"))

    def test_import_registers_unions_and_typedefs(self):
        self.assertEqual(self.idlImport.errors, [])
        self.assertEqual(sorted(self.handler.topLevelTypes), [COMMAND_TOPIC, TOPIC])
        for name in ("Value", "Selection"):
            self.assertTrue(self.handler.isUnionType(self.T[SHARED + name]), name)
        self.assertIs(self.handler.getUnionClass(SHARED + "ValueAlias"), self.Value)

    def test_every_union_gets_a_case_selection(self):
        root = self.handler.getRootNode(TOPIC)
        unions = []

        def collect(node):
            if node.role == DataTreeModel.IsUnionRole:
                unions.append(node)
            for entry in node.childItems:
                collect(entry)
        collect(root)

        # value, alias, 2x valuePair, 2x inlineArray, reading.value
        self.assertEqual(len(unions), 7)
        for node in unions:
            self.assertEqual(node.unionCaseNames, VALUE_CASES, node.itemName)
            self.assertEqual([entry.itemName for entry in node.childItems], ["integer"])
        roles = {entry.itemName: ROLE_NAMES[entry.role] for entry in root.childItems}
        self.assertEqual(roles["alias"], "IsUnionRole")
        self.assertEqual(roles["values"], "IsSequenceRole")
        self.assertEqual(roles["valuePair"], "IsArrayRole")
        self.assertEqual(roles["optionalSelection"], "IsOptionalRole")

    def test_new_writer_sample_is_valid(self):
        _, tree = self.createWriter(TOPIC)

        sample = tree.getDataObj()

        self.assertEqual(sample.alias, self.Value(integer=0))
        self.assertEqual(sample.valuePair, [self.Value(integer=0)] * 2)
        data = sample.serialize()
        self.assertEqual(type(sample).deserialize(data).serialize(), data)

    def test_tester_edits_every_union(self):
        _, tree = self.createWriter(TOPIC)
        top = QModelIndex()

        self.set(top, "sourceId", "7")
        self.text(self.case(child(tree, top, "value"), "text"), "hello")
        self.set(self.case(child(tree, top, "alias"), "position"), "latitude", "0.5")

        values = child(tree, top, "values")
        tree.setData(self.case(self.first(self.add(values)), "real"), "1.5")
        self.set(self.first(self.add(values)), "integer", "3")

        self.text(self.case(self.first(self.add(child(tree, top, "boundedAliases"))), "text"), "x")
        tree.setData(self.case(self.first(tree.index(1, 0, child(tree, top, "valuePair"))), "real"), "2.5")
        position = self.case(self.first(self.first(child(tree, top, "inlineArray"))), "position")
        self.set(position, "longitude", "1.25")

        selections = child(tree, top, "selections")
        inner = self.add(self.case(self.first(self.add(selections)), "values"))
        self.set(self.first(inner), "integer", "9")
        positions = self.add(self.case(self.first(self.add(selections)), "positions"))
        self.set(positions, "latitude", "3.0")
        self.text(self.case(self.first(self.add(selections)), "comment"), "note")

        reading = child(tree, top, "reading")
        tree.setData(self.case(child(tree, reading, "value"), "real"), "4.5")
        self.set(self.first(self.add(child(tree, reading, "optionalValue"))), "integer", "11")

        readingElement = self.add(child(tree, top, "readings"))
        self.text(self.case(child(tree, readingElement, "value"), "text"), "r")

        optional = self.add(child(tree, top, "optionalSelection"))
        self.text(self.case(self.first(optional), "comment"), "opt")

        self.assertSample(self.fullSample())
        # Saved as preset and loaded again, every union keeps its case and value.
        self.assertPresetRoundTrip(TOPIC, self.fullSample())

    def test_listener_shows_every_union(self):
        sample = self.fullSample()

        root = self.handler.sampleToJson(TOPIC, sample)["root"]

        self.assertEqual(root["sourceId"], 7)
        self.assertEqual(root["value"], {"text": chars("hello")})
        self.assertEqual(root["alias"], {"position": {"latitude": 0.5, "longitude": 0.0}})
        self.assertEqual(root["values"], [item({"real": 1.5}), item({"integer": 3})])
        self.assertEqual(root["boundedAliases"], [item({"text": chars("x")})])
        self.assertEqual(root["valuePair"], [item({"integer": 0}), item({"real": 2.5})])
        self.assertEqual(root["inlineArray"][0],
                         item({"position": {"latitude": 0.0, "longitude": 1.25}}))
        self.assertEqual(root["selections"], [
            item({"values": [item({"integer": 9})]}),
            item({"positions": [{"__value__": {"latitude": 3.0, "longitude": 0.0}}]}),
            item({"comment": chars("note")})])
        self.assertEqual(root["reading"], {"value": {"real": 4.5},
                                           "optionalValue": [item({"integer": 11})]})
        self.assertEqual(root["readings"],
                         [{"__value__": {"value": {"text": chars("r")}, "optionalValue": []}}])
        self.assertEqual(root["optionalSelection"], [item({"comment": chars("opt")})])
        self.assertEqual(self.handler.sampleFromJson(TOPIC, root).serialize(), sample.serialize())
        # The Listener also asks for enum labels.
        labelled = self.handler.sampleToJson(TOPIC, sample, enum_names=True)
        self.assertEqual(labelled["root"]["alias"], root["alias"])

    def test_union_without_value(self):
        """VK_NOTHING has no case: the Listener shows the union without a value."""
        empty = self.Value(discriminator=self.T[SHARED + "ValueKind"].VK_NOTHING, value=None)
        sample = self.handler.getRootNode(TOPIC).dataType
        sample.value = empty

        root = self.handler.sampleToJson(TOPIC, sample)["root"]

        self.assertEqual(root["value"], {})


class StructSwitchingUnionTest(UnionIdlTestCase):
    """Unions that switch between different structs, which hold unions,
    arrays, sequences and optionals themselves (union_commands.idl)."""

    def setUp(self):
        super().setUp()
        self.createWriter(COMMAND_TOPIC)
        self.top = QModelIndex()
        T = self.T
        self.Command = T["insight_union::commands::Command"]
        self.Move = T["insight_union::commands::Move"]
        self.Configure = T["insight_union::commands::Configure"]
        self.Step = T["insight_union::commands::Step"]
        self.Flag = T["insight_union::commands::Flag"]

    def names(self, index):
        return [self.tree.index(row, 0, index).internalPointer().itemName
                for row in range(self.tree.rowCount(index))]

    def defaultMove(self):
        return self.Move(self.Position(0.0, 0.0), 0.0, None)

    def sample(self, **values):
        defaults = dict(commandId=0,
                        command=self.Command(move=self.defaultMove()),
                        history=[self.Command(move=self.defaultMove())] * 2,
                        flag=self.Flag(on=self.Configure([0, 0, 0], [], "")))
        defaults.update(values)
        return self.T[COMMAND_TOPIC](**defaults)

    def test_switch_between_structs(self):
        command = child(self.tree, self.top, "command")

        move = child(self.tree, command, "move")
        self.assertEqual(self.names(move), ["target", "speed", "hint"])
        self.set(child(self.tree, move, "target"), "latitude", "1.5")
        self.set(move, "speed", "2.5")
        hint = self.add(child(self.tree, move, "hint"))
        self.tree.setData(self.case(self.first(hint), "real"), "0.25")
        self.assertSample(self.sample(command=self.Command(
            move=self.Move(self.Position(1.5, 0.0), 2.5, self.Value(real=0.25)))))

        configure = self.case(command, "configure")
        self.assertEqual(self.tree.rowCount(command), 1)
        self.assertEqual(self.names(configure), ["parameterIds", "values", "name"])
        ids = child(self.tree, configure, "parameterIds")
        self.tree.setData(self.first(self.tree.index(2, 0, ids)), "42")
        values = child(self.tree, configure, "values")
        position = self.case(self.first(self.add(values)), "position")
        self.set(position, "longitude", "3.0")
        self.set(configure, "name", "cfg")
        self.assertSample(self.sample(command=self.Command(configure=self.Configure(
            [0, 0, 42], [self.Value(position=self.Position(0.0, 3.0))], "cfg"))))

        # Back to the first struct: it starts from its defaults again.
        move = self.case(command, "move")
        self.assertEqual(self.names(move), ["target", "speed", "hint"])
        self.assertEqual(self.tree.rowCount(child(self.tree, move, "hint")), 0)
        self.assertSample(self.sample())

    def test_sequence_of_unions_with_struct_case(self):
        command = child(self.tree, self.top, "command")
        steps = self.case(command, "steps")

        first = self.first(self.add(steps))
        self.assertEqual(self.tree.getUnionCaseModel(first), ["move", "waitMs"])
        move = child(self.tree, first, "move")
        self.set(child(self.tree, move, "target"), "latitude", "4.0")
        second = self.first(self.add(steps))
        self.tree.setData(self.case(second, "waitMs"), "500")

        self.assertSample(self.sample(command=self.Command(steps=[
            self.Step(move=self.Move(self.Position(4.0, 0.0), 0.0, None)),
            self.Step(waitMs=500)])))

        # The Tester view passes booleans as text.
        self.tree.setData(self.case(command, "emergency"), "true")
        self.assertSample(self.sample(command=self.Command(emergency=True)))

    def test_array_of_unions_with_different_cases(self):
        history = child(self.tree, self.top, "history")
        configure = self.case(self.first(self.tree.index(0, 0, history)), "configure")
        self.set(configure, "name", "first")
        self.tree.setData(self.case(self.first(self.tree.index(1, 0, history)), "emergency"), "true")

        self.assertSample(self.sample(history=[
            self.Command(configure=self.Configure([0, 0, 0], [], "first")),
            self.Command(emergency=True)]))

    def test_boolean_union_with_default_case(self):
        flag = child(self.tree, self.top, "flag")
        self.assertEqual(self.tree.getUnionCaseModel(flag), ["on", "off"])

        off = self.case(flag, "off")
        positions = self.case(off, "positions")
        self.set(self.add(positions), "latitude", "7.0")

        self.assertSample(self.sample(flag=self.Flag(
            off=self.Selection(positions=[self.Position(7.0, 0.0)]))))

    def test_preset_and_listener_keep_every_case(self):
        command = child(self.tree, self.top, "command")
        steps = self.case(command, "steps")
        move = child(self.tree, self.first(self.add(steps)), "move")
        hint = self.add(child(self.tree, move, "hint"))
        self.tree.setData(self.case(self.first(hint), "integer"), "3")
        history = child(self.tree, self.top, "history")
        self.set(self.case(self.first(self.tree.index(1, 0, history)), "configure"), "name", "h")
        flag = child(self.tree, self.top, "flag")
        self.case(self.case(flag, "off"), "comment")
        expected = self.sample(
            command=self.Command(steps=[self.Step(
                move=self.Move(self.Position(0.0, 0.0), 0.0, self.Value(integer=3)))]),
            history=[self.Command(move=self.defaultMove()),
                     self.Command(configure=self.Configure([0, 0, 0], [], "h"))],
            flag=self.Flag(off=self.Selection(comment=[])))
        self.assertSample(expected)

        root, restored = self.assertPresetRoundTrip(COMMAND_TOPIC, expected)
        restoredCommand = child(restored, QModelIndex(), "command")
        self.assertEqual(restored.getUnionCaseIndex(restoredCommand), 2)

        received = self.handler.sampleToJson(COMMAND_TOPIC, expected, enum_names=True)["root"]
        self.assertEqual(received, root)


CHAR_UNION_IDL = """
module insight_char {
    @nested struct Point { double x; double y; };
    @nested union Step switch (char) { case 'm': Point move; case 'w': unsigned long waitMs; };
    struct Plan { sequence<Step> steps; };
};
"""


class CharDiscriminatorTest(TesterActions, QtTestCase):
    """A char discriminator works in the Tester and Listener. It is not in
    tests/idl: the Python bindings cannot create a DDS topic for it, as they
    put char labels into the XTypes TypeObject as text instead of numbers."""

    def test_edit_and_show_char_union(self):
        self.handler = self.importIdl(CHAR_UNION_IDL).load()
        T = self.handler.allTypes
        self.createWriter("insight_char::Plan")
        steps = child(self.tree, QModelIndex(), "steps")

        self.set(child(self.tree, self.first(self.add(steps)), "move"), "x", "1.5")
        self.tree.setData(self.case(self.first(self.add(steps)), "waitMs"), "20")

        expected = T["insight_char::Plan"](steps=[
            T["insight_char::Step"](move=T["insight_char::Point"](1.5, 0.0)),
            T["insight_char::Step"](waitMs=20)])
        self.assertSample(expected)
        root, _ = self.assertPresetRoundTrip("insight_char::Plan", expected)
        self.assertEqual(self.handler.sampleToJson("insight_char::Plan", expected)["root"], root)


if __name__ == "__main__":
    unittest.main()
