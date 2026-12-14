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
from models.datamodel_model.datamodel_model import DatamodelModel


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


if __name__ == "__main__":
    unittest.main()
