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

import unittest

from PySide6.QtCore import QCoreApplication, QModelIndex, QObject, Signal, Slot

from module_handler import DataModelHandler
from models.data_tree_model import DataTreeModel
from models.tester_model import TesterModel
from test_module_handler import QtTestCase
from test_network_union_types import NetColor, NetInner, NetStruct, NetUnion


class Repository(QObject):
    newWriterSignal = Signal(str, int, str, str, object)
    endpointFailed = Signal(str, str)

    @Slot(str, int, str, str, int, str, object, object)
    def createEndpointFromTester(self, *args):
        pass


class Worker(QObject):
    def __init__(self):
        super().__init__()
        self.deleted = []

    @Slot(str, object)
    def write(self, *args):
        pass

    @Slot(str, object)
    def dispose(self, *args):
        pass

    @Slot(str, object)
    def unregisterInstance(self, *args):
        pass

    def deleteWriter(self, writerId):
        self.deleted.append(writerId)


def child(tree, parent, name):
    for row in range(tree.rowCount(parent)):
        index = tree.index(row, 0, parent)
        if index.internalPointer().itemName == name:
            return index
    raise AssertionError(f"no child {name}")


class TesterUnionTest(unittest.TestCase):
    """A writer for a type with unions can be created and fully edited in the Tester."""

    @classmethod
    def setUpClass(cls):
        cls.app = QCoreApplication.instance() or QCoreApplication([])

    def setUp(self):
        self.handler = DataModelHandler()
        self.handler.addTypeFromNetwork("net::test::NetStruct", NetStruct)
        self.tester = TesterModel({0: Worker()}, self.handler, Repository())
        self.errors = []
        self.tester.operationError.connect(self.errors.append)
        self.tester.addWriter("w1", 0, "topic", "net::test::NetStruct", None)
        self.tree = self.tester.items["w1"].getDataTreeModel(0)
        self.union = child(self.tree, QModelIndex(), "my_union")

    def selectCase(self, name):
        self.tester.setUnionCase(0, 0, self.union, self.tree.getUnionCaseModel(self.union).index(name))
        return child(self.tree, self.union, name)

    def assertSample(self, union):
        self.assertEqual(self.tree.getDataObj().serialize(), NetStruct(my_union=union).serialize())

    def test_writer_is_created_with_first_case(self):
        self.assertEqual(self.errors, [])
        self.assertEqual(self.tester.rowCount(), 1)
        self.assertEqual(self.tree.getUnionCaseModel(self.union), ["a", "b", "inner", "color"])
        self.assertEqual(self.tree.getUnionCaseIndex(self.union), 0)
        self.assertSample(NetUnion(a=0))

    def test_edit_primitive_case(self):
        self.tree.setData(self.selectCase("b"), "32767")

        self.assertEqual(self.tree.getUnionCaseIndex(self.union), 1)
        self.assertEqual(self.tree.rowCount(self.union), 1)
        self.assertSample(NetUnion(b=32767))

    def test_edit_struct_case(self):
        inner = self.selectCase("inner")
        self.tree.setData(child(self.tree, inner, "value"), "42")

        self.assertSample(NetUnion(inner=NetInner(42)))

    def test_edit_enum_case(self):
        color = self.selectCase("color")
        self.assertEqual(self.tree.getEnumModel(color), ["RED", "GREEN"])

        self.tree.setData(color, 1)

        self.assertSample(NetUnion(color=NetColor.GREEN))

    def test_switching_back_starts_from_default(self):
        self.tree.setData(self.selectCase("b"), "7")
        self.selectCase("a")

        self.assertSample(NetUnion(a=0))

    def test_preset_round_trip(self):
        self.tree.setData(child(self.tree, self.selectCase("inner"), "value"), "9")

        root = self.tree.toJson()["root"]
        restored = DataTreeModel(self.handler.getRootNode("net::test::NetStruct"))
        restored.fromJson(root, self.handler)

        self.assertEqual(root, {"my_union": {"inner": {"value": 9}}})
        self.assertEqual(restored.getDataObj().serialize(), self.tree.getDataObj().serialize())
        self.assertEqual(restored.getUnionCaseIndex(child(restored, QModelIndex(), "my_union")), 2)


NESTED_IDL = """
module mhtester {
    @nested union In switch (long) { case 1: long x; case 2: string s; };
    @nested union Out switch (short) { case 1: In inner; case 2: double d; };
    struct WithNested { Out o; sequence<In> list; };
};
"""


class TesterNestedUnionTest(QtTestCase):

    def test_nested_union_and_union_sequence(self):
        handler = self.importIdl(NESTED_IDL).load()
        types = handler.allTypes
        tester = TesterModel({0: Worker()}, handler, Repository())
        tester.addWriter("w1", 0, "topic", "mhtester::WithNested", None)
        tree = tester.items["w1"].getDataTreeModel(0)

        outer = child(tree, QModelIndex(), "o")
        inner = child(tree, outer, "inner")
        tester.setUnionCase(0, 0, inner, 1)
        tree.setData(child(tree, inner, "s"), "deep")

        sequence = child(tree, QModelIndex(), "list")
        tester.addArrayItem(0, 0, sequence)
        element = tree.index(0, 0, sequence)
        elementUnion = tree.index(0, 0, element)
        tester.setUnionCase(0, 0, elementUnion, 0)
        tree.setData(child(tree, elementUnion, "x"), "5")

        expected = types["mhtester::WithNested"](
            o=types["mhtester::Out"](inner=types["mhtester::In"](s="deep")),
            list=[types["mhtester::In"](x=5)])
        self.assertEqual(tree.getDataObj().serialize(), expected.serialize())

        root = tree.toJson()["root"]
        self.assertEqual(handler.sampleFromJson("mhtester::WithNested", root).serialize(), expected.serialize())


if __name__ == "__main__":
    unittest.main()
