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
from dataclasses import dataclass
from types import SimpleNamespace

from PySide6.QtCore import QCoreApplication
from cyclonedds.idl import IdlEnum, IdlStruct, IdlUnion
from cyclonedds.idl.annotations import final, nested
import cyclonedds.idl.types as t

from module_handler import DataModelHandler
from models.data_tree_model import DataTreeModel
from models.datamodel_model.datamodel_model import DatamodelModel
from models.tester_model import TesterModel


# Same shape as the type in issue #137, as the type lookup service returns it,
# plus union cases that hold a struct and an enum.
class NetDiscriminator(IdlEnum, typename="net::test::NetDiscriminator"):
    NET_A = 0
    NET_B = 1
    NET_C = 2
    NET_D = 3


class NetColor(IdlEnum, typename="net::test::NetColor"):
    RED = 0
    GREEN = 1


@final
@nested
@dataclass
class NetInner(IdlStruct, typename="net::test::NetInner"):
    value: t.int32


@final
@nested
class NetUnion(IdlUnion, discriminator=NetDiscriminator, typename="net::test::NetUnion"):
    a: t.case[NetDiscriminator.NET_A, t.uint8]
    b: t.case[NetDiscriminator.NET_B, t.uint16]
    inner: t.case[NetDiscriminator.NET_C, NetInner]
    color: t.case[NetDiscriminator.NET_D, NetColor]


@final
@dataclass
class NetStruct(IdlStruct, typename="net::test::NetStruct"):
    my_union: NetUnion


class NetworkUnionTypeTest(unittest.TestCase):
    """Types fetched from the network may contain unions (issue #137)."""

    @classmethod
    def setUpClass(cls):
        cls.app = QCoreApplication.instance() or QCoreApplication([])

    def test_add_type_from_network_with_union_member(self):
        handler = DataModelHandler()

        handler.addTypeFromNetwork("net::test::NetStruct", NetStruct)

        self.assertIs(handler.allTypes["net::test::NetStruct"], NetStruct)
        self.assertIs(handler.allTypes["net::test::NetUnion"], NetUnion)
        self.assertIs(handler.allTypes["net::test::NetInner"], NetInner)
        self.assertIs(handler.allTypes["net::test::NetColor"], NetColor)
        self.assertIs(handler.allTypes["net::test::NetDiscriminator"], NetDiscriminator)
        self.assertEqual(
            handler.structMembers["net::test::NetStruct"],
            {"my_union": "net::test::NetUnion"},
        )
        self.assertEqual(
            set(handler.structMembers["net::test::NetUnion"]),
            {"a", "b", "inner", "color"},
        )
        self.assertIn("net::test::NetStruct", handler.topLevelTypes)

    def test_tester_sample_for_network_type_with_union(self):
        handler = DataModelHandler()
        handler.addTypeFromNetwork("net::test::NetStruct", NetStruct)

        sample = handler.getRootNode("net::test::NetStruct").dataType

        self.assertEqual(sample.my_union.discriminator, NetDiscriminator.NET_A)
        self.assertEqual(sample.my_union.value, 0)
        data = sample.serialize()
        self.assertEqual(NetStruct.deserialize(data).serialize(), data)


class ReceiveDataTypeTest(unittest.TestCase):
    """A type that arrives from the network creates the endpoint or reports why not."""

    def makeModel(self, addTypeFromNetwork):
        errors = []
        created = []
        model = SimpleNamespace(
            readerRequests={"request": ("m1", 0, "net::test::NetStruct", "topic", "qos", "reader")},
            dataModelHandler=SimpleNamespace(addTypeFromNetwork=addTypeFromNetwork),
            operationError=SimpleNamespace(emit=errors.append),
            createEndpoint=lambda *args: created.append(args),
            _requestedEndpoints={"m1"},
        )
        return model, errors, created

    def test_creates_endpoint(self):
        model, errors, created = self.makeModel(lambda *args: None)

        DatamodelModel.receiveDataType(model, "request", NetStruct)

        self.assertEqual(errors, [])
        self.assertEqual(
            created,
            [("m1", 0, "topic", NetStruct, "qos", "reader", "net::test::NetStruct")],
        )
        self.assertEqual(model.readerRequests, {})

    def test_reports_failure_while_handling_type(self):
        def fail(*args):
            raise IndexError("broken type")
        model, errors, created = self.makeModel(fail)

        DatamodelModel.receiveDataType(model, "request", NetStruct)

        self.assertEqual(created, [])
        self.assertEqual(len(errors), 1)
        self.assertIn("net::test::NetStruct", errors[0])
        self.assertIn("broken type", errors[0])
        self.assertEqual(model.readerRequests, {})

    def test_reports_missing_type(self):
        model, errors, created = self.makeModel(lambda *args: None)

        DatamodelModel.receiveDataType(model, "request", None)

        self.assertEqual(created, [])
        self.assertEqual(len(errors), 1)
        self.assertEqual(model.readerRequests, {})


class ListenerUnionDisplayTest(unittest.TestCase):
    """The Listener shows the case a received union holds (issue #137)."""

    @classmethod
    def setUpClass(cls):
        cls.app = QCoreApplication.instance() or QCoreApplication([])

    def setUp(self):
        self.handler = DataModelHandler()
        self.handler.addTypeFromNetwork("net::test::NetStruct", NetStruct)

    def toJson(self, union):
        return self.handler.sampleToJson("net::test::NetStruct", NetStruct(my_union=union), enum_names=True)

    def test_primitive_case(self):
        self.assertEqual(self.toJson(NetUnion(b=32767))["root"], {"my_union": {"b": 32767}})

    def test_struct_case(self):
        self.assertEqual(self.toJson(NetUnion(inner=NetInner(5)))["root"], {"my_union": {"inner": {"value": 5}}})

    def test_enum_case(self):
        payload = self.toJson(NetUnion(color=NetColor.GREEN))
        self.assertEqual(payload["root"], {"my_union": {"color": 1}})
        self.assertEqual(list(payload["enumLabels"].values()), ["GREEN (1)"])

    def test_json_round_trip_keeps_case(self):
        # Exported recordings are replayed from this JSON.
        for union in (NetUnion(a=255), NetUnion(b=32767), NetUnion(inner=NetInner(5)), NetUnion(color=NetColor.GREEN)):
            with self.subTest(union=union):
                sample = NetStruct(my_union=union)
                root = self.handler.sampleToJson("net::test::NetStruct", sample)["root"]

                restored = self.handler.sampleFromJson("net::test::NetStruct", root)

                self.assertEqual(restored.serialize(), sample.serialize())

    def test_unknown_case_in_json_is_rejected(self):
        with self.assertRaises(ValueError):
            self.handler.sampleFromJson("net::test::NetStruct", {"my_union": {"nope": 1}})

    def test_tester_shows_union_as_one_node(self):
        root = self.handler.getRootNode("net::test::NetStruct")
        self.assertEqual([(n.itemName, n.role) for n in root.childItems],
                         [("my_union", DataTreeModel.IsUnionRole)])


class TesterAddWriterTest(unittest.TestCase):
    """A writer whose data cannot be prepared is reported and removed again."""

    @classmethod
    def setUpClass(cls):
        cls.app = QCoreApplication.instance() or QCoreApplication([])

    def test_reports_and_removes_writer_when_data_tree_fails(self):
        def fail(topicType):
            raise ValueError("Can only set one field of union.")
        errors, deleted, resets = [], [], []
        model = SimpleNamespace(
            _excludedWriterIds=set(), _pendingStarts={"w1"}, _cancelledStarts=set(),
            alreadyConnectedDomains=[0], items={},
            threads={0: SimpleNamespace(deleteWriter=deleted.append)},
            _createDataTreeModel=fail,
            operationError=SimpleNamespace(emit=errors.append),
            beginResetModel=lambda: resets.append("begin"),
            endResetModel=lambda: resets.append("end"),
        )

        TesterModel.addWriter(model, "w1", 0, "topic", "net::test::NetStruct", None)

        self.assertEqual(model.items, {})
        self.assertEqual(deleted, ["w1"])
        self.assertEqual(resets, [])
        # Tests load no translator, so only the message id is shown.
        self.assertEqual(errors, ["tester.error.create-writer"])


if __name__ == "__main__":
    unittest.main()
