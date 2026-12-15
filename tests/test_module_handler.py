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

import os
import sys
import tempfile
import time
import typing
import unittest
from dataclasses import dataclass

from PySide6.QtCore import QCoreApplication, QUrl
from cyclonedds.idl import IdlEnum, IdlStruct, IdlUnion
from cyclonedds.idl.annotations import nested
import cyclonedds.idl.types as t

from dds_access.idlc import IdlcWorkerThread
from models.data_tree_model import DataTreeModel
from module_handler import DataModelHandler, getMemberFields


ROLE_NAMES = {
    getattr(DataTreeModel, name): name
    for name in dir(DataTreeModel) if name.startswith("Is") and name.endswith("Role")
}

EVERYTHING_IDL = """
module mhtest {
    enum Color { RED, GREEN, BLUE };
    typedef long MyLong;
    typedef sequence<long> LongSeq;
    typedef long LongArr[3];
    @nested struct Inner { long x; string name; };
    struct Everything {
        @key long id;
        short s; unsigned short us; long l; unsigned long ul;
        long long ll; unsigned long long ull; octet o; boolean b;
        float f; double d; char c; string str; string<8> bstr;
        Color color; Inner inner; MyLong myLong;
        sequence<long> seq; sequence<long, 4> bseq; sequence<Inner> innerSeq;
        LongSeq tdSeq; long arr[2]; Inner innerArr[2]; LongArr tdArr;
        @optional long optLong; @optional Inner optInner;
    };
    module sub { struct Deep { long v; }; };
};
struct RootLevel { long a; };
"""

UNION_IDL = """
module mhunion {
    enum Kind { K_A, K_B, K_C };
    @nested struct Point { long x; long y; };
    @nested union U switch (Kind) {
        case K_A: long a;
        case K_B: string b;
        case K_C: Point p;
    };
    struct WithUnion { long id; U u; };
};
"""

# Role of each Everything member in the Tester's data tree.
EVERYTHING_ROLES = {
    "id": "IsIntRole", "s": "IsIntRole", "us": "IsIntRole", "l": "IsIntRole",
    "ul": "IsIntRole", "ll": "IsIntRole", "ull": "IsIntRole", "o": "IsIntRole",
    "b": "IsBoolRole", "f": "IsFloatRole", "d": "IsFloatRole", "c": "IsStrRole",
    "str": "IsStrRole", "bstr": "IsStrRole", "color": "IsEnumRole",
    "inner": "IsStructRole", "myLong": "IsIntRole", "seq": "IsSequenceRole",
    "bseq": "IsSequenceRole", "innerSeq": "IsSequenceRole", "tdSeq": "IsSequenceRole",
    "arr": "IsArrayRole", "innerArr": "IsArrayRole", "tdArr": "IsArrayRole",
    "optLong": "IsOptionalRole", "optInner": "IsOptionalRole",
}


def childRoles(node):
    return {child.itemName: ROLE_NAMES[child.role] for child in node.childItems}


def child(node, name):
    return next(item for item in node.childItems if item.itemName == name)


class IdlImport:
    """Compiles IDL text with idlc and loads it, as the IDL import does.

    Each instance uses its own folder and removes its generated modules from
    sys.modules afterwards, so tests can reuse module names.
    """

    def __init__(self, idlText, fileName="test.idl", idlFiles=None):
        self.directory = tempfile.TemporaryDirectory()
        # Windows may hand out an 8.3 short path (C:\Users\VSSADM~1\...) that
        # idlc rejects, as it expects each segment to match its long name.
        root = os.path.realpath(self.directory.name)
        if idlFiles:
            # Existing IDL files, imported together as the user would select them.
            self.idlFiles = [os.path.realpath(path) for path in idlFiles]
        else:
            self.idlFile = os.path.join(root, "source", fileName)
            os.makedirs(os.path.dirname(self.idlFile))
            with open(self.idlFile, "w") as file:
                file.write(idlText)
            self.idlFiles = [self.idlFile]

        self.handler = DataModelHandler()
        self.handler.datamodel_dir = os.path.join(root, "datamodel")
        self.handler.destination_folder_idl = os.path.join(root, "datamodel", "idl")
        self.handler.destination_folder_py = os.path.join(root, "datamodel", "py")
        self.errors = []
        self.handler.operationError.connect(self.errors.append)

    def compile(self):
        results = []
        worker = IdlcWorkerThread(
            [QUrl.fromLocalFile(path) for path in self.idlFiles],
            self.handler.destination_folder_py,
            self.handler.destination_folder_idl,
        )
        worker.doneSignale.connect(lambda success, message: results.append((success, message)))
        worker.run()
        return results[0]

    def load(self):
        success, message = self.compile()
        if not success:
            raise AssertionError(f"idlc failed: {message}")
        self.handler.loadModules()
        return self.handler

    def close(self):
        folder = self.handler.destination_folder_py
        if folder in sys.path:
            sys.path.remove(folder)
        for name, module in list(sys.modules.items()):
            if (getattr(module, "__file__", None) or "").startswith(folder):
                del sys.modules[name]
        self.directory.cleanup()


class QtTestCase(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QCoreApplication.instance() or QCoreApplication([])

    def importIdl(self, idlText, fileName="test.idl", idlFiles=None):
        idlImport = IdlImport(idlText, fileName, idlFiles)
        self.addCleanup(idlImport.close)
        return idlImport


class ImportedTypesTest(QtTestCase):
    """IDL files are compiled with idlc and registered for the Tester and Listener."""

    def setUp(self):
        self.idlImport = self.importIdl(EVERYTHING_IDL)
        self.handler = self.idlImport.load()

    def test_import_reports_no_errors(self):
        self.assertEqual(self.idlImport.errors, [])

    def test_top_level_types_are_topics_only(self):
        # Nested structs and enums can not be topics.
        self.assertEqual(
            sorted(self.handler.topLevelTypes),
            ["RootLevel", "mhtest::Everything", "mhtest::sub::Deep"],
        )
        self.assertEqual(self.handler.count(), 3)
        self.assertTrue(self.handler.hasType("mhtest::Everything"))
        self.assertFalse(self.handler.hasType("mhtest::Inner"))
        names = {self.handler.getName(index) for index in range(self.handler.count())}
        self.assertEqual(names, set(self.handler.topLevelTypes))
        self.assertIsNone(self.handler.getName(self.handler.count()))

    def test_all_types_are_registered(self):
        self.assertEqual(
            sorted(self.handler.allTypes),
            ["RootLevel", "mhtest::Color", "mhtest::Everything", "mhtest::Inner", "mhtest::sub::Deep"],
        )
        self.assertEqual(self.handler.getType("mhtest::Everything").__name__, "Everything")
        self.assertIsNone(self.handler.getType("mhtest::Missing"))

    def test_typedefs_are_custom_types(self):
        self.assertEqual(
            sorted(self.handler.customTypes),
            ["mhtest::LongArr", "mhtest::LongSeq", "mhtest::MyLong"],
        )
        self.assertEqual(self.handler.resolveCustomType("mhtest::MyLong"), t.int32)
        self.assertEqual(self.handler.resolveCustomType("mhtest::Unknown"), "mhtest::Unknown")

    def test_struct_members_keep_declaration_order(self):
        self.assertEqual(list(self.handler.structMembers["mhtest::Everything"]), list(EVERYTHING_ROLES))
        self.assertEqual(list(self.handler.structMembers["mhtest::Inner"]), ["x", "name"])
        self.assertEqual(self.handler.structMembers["mhtest::Everything"]["inner"], "mhtest.Inner")

    def test_root_node_roles(self):
        unresolved = set()
        root = self.handler.getRootNode("mhtest::Everything", unresolved)

        self.assertEqual(unresolved, set())
        self.assertEqual(ROLE_NAMES[root.role], "IsStructRole")
        self.assertEqual(childRoles(root), EVERYTHING_ROLES)

    def test_root_node_details(self):
        root = self.handler.getRootNode("mhtest::Everything")

        self.assertEqual(child(root, "color").enumItemNames, ["RED", "GREEN", "BLUE"])
        self.assertEqual(childRoles(child(root, "inner")), {"x": "IsIntRole", "name": "IsStrRole"})
        self.assertIsNone(child(root, "seq").maxElements)
        self.assertEqual(child(root, "bseq").maxElements, 4)
        self.assertEqual(child(root, "innerSeq").dataType.__class__.__name__, "Inner")
        self.assertEqual(child(root, "arr").childCount(), 2)
        self.assertEqual(child(root, "tdArr").childCount(), 3)
        arrayElement = child(root, "innerArr").child(0)
        self.assertEqual(ROLE_NAMES[arrayElement.role], "IsArrayElementRole")
        self.assertEqual(childRoles(arrayElement), {"x": "IsIntRole", "name": "IsStrRole"})
        self.assertEqual(child(root, "optLong").maxElements, 1)
        self.assertEqual(child(root, "optLong").dataType, 0)
        self.assertEqual(child(root, "optInner").dataType.__class__.__name__, "Inner")

    def test_initialized_sample(self):
        sample = self.handler.getInitializedDataObj("mhtest::Everything")
        Everything = self.handler.getType("mhtest::Everything")
        Inner = self.handler.getType("mhtest::Inner")

        # The char default is not pinned: an empty string can not be
        # serialized, and record/replay changes it to NUL.
        sample.c = "x"
        self.assertEqual(sample, Everything(
            id=0, s=0, us=0, l=0, ul=0, ll=0, ull=0, o=0, b=False, f=0.0, d=0.0,
            c="x", str="", bstr="", color=0, inner=Inner(x=0, name=""), myLong=0,
            seq=[], bseq=[], innerSeq=[], tdSeq=[], arr=[0, 0],
            innerArr=[Inner(x=0, name=""), Inner(x=0, name="")], tdArr=[0, 0, 0],
            optLong=None, optInner=None,
        ))
        # The default sample must be serializable, the Tester writes it as is.
        data = sample.serialize()
        self.assertEqual(Everything.deserialize(data).serialize(), data)

    def test_root_level_struct(self):
        root = self.handler.getRootNode("RootLevel")
        self.assertEqual(childRoles(root), {"a": "IsIntRole"})
        self.assertEqual(self.handler.getInitializedDataObj("RootLevel").a, 0)

    def test_nested_module(self):
        root = self.handler.getRootNode("mhtest::sub::Deep")
        self.assertEqual(childRoles(root), {"v": "IsIntRole"})

    def test_clear_removes_types_and_files(self):
        self.assertTrue(os.path.isdir(self.handler.datamodel_dir))

        self.handler.clear()

        self.assertEqual(self.handler.count(), 0)
        self.assertEqual(self.handler.allTypes, {})
        self.assertEqual(self.handler.structMembers, {})
        self.assertEqual(self.handler.customTypes, {})
        self.assertFalse(os.path.exists(self.handler.datamodel_dir))


class ImportSignalsTest(QtTestCase):

    def test_insert_signals_wrap_each_new_topic(self):
        idlImport = self.importIdl(EVERYTHING_IDL)
        events = []
        idlImport.handler.beginInsertModuleSignal.connect(lambda row: events.append(("begin", row)))
        idlImport.handler.endInsertModuleSignal.connect(lambda: events.append(("end",)))

        idlImport.load()

        self.assertEqual(events, [("begin", 0), ("end",), ("begin", 1), ("end",), ("begin", 2), ("end",)])

    def test_loading_again_adds_nothing(self):
        idlImport = self.importIdl(EVERYTHING_IDL)
        handler = idlImport.load()

        handler.loadModules()

        self.assertEqual(handler.count(), 3)
        self.assertEqual(idlImport.errors, [])

    def test_load_without_generated_folder_does_nothing(self):
        idlImport = self.importIdl(EVERYTHING_IDL)

        idlImport.handler.loadModules()

        self.assertEqual(idlImport.handler.count(), 0)
        self.assertEqual(idlImport.errors, [])


class ImportErrorsTest(QtTestCase):

    def test_invalid_idl_is_reported(self):
        idlImport = self.importIdl("module broken { struct S { long a } };")
        loading = []
        idlImport.handler.isLoadingSignal.connect(loading.append)

        success, message = idlImport.compile()
        idlImport.handler.idlcWorkerDone(success, message)

        self.assertFalse(success)
        self.assertIn("test.idl", message)
        self.assertEqual(len(idlImport.errors), 1)
        self.assertTrue(idlImport.errors[0].startswith("IDL import failed:"))
        self.assertEqual(loading, [False])
        self.assertEqual(idlImport.handler.count(), 0)

    def test_non_local_url_is_reported(self):
        results = []
        with tempfile.TemporaryDirectory() as folder:
            worker = IdlcWorkerThread([QUrl("https://example.com/a.idl")], folder + "/py", folder + "/idl")
            worker.doneSignale.connect(lambda success, message: results.append((success, message)))
            worker.run()

        self.assertEqual(len(results), 1)
        self.assertFalse(results[0][0])

    def test_broken_generated_module_is_reported(self):
        idlImport = self.importIdl(EVERYTHING_IDL)
        os.makedirs(idlImport.handler.destination_folder_py)
        with open(os.path.join(idlImport.handler.destination_folder_py, "mh_broken_module.py"), "w") as file:
            file.write("raise RuntimeError('boom')\n")

        idlImport.handler.loadModules()

        self.assertEqual(len(idlImport.errors), 1)
        self.assertIn("mh_broken_module", idlImport.errors[0])
        self.assertIn("boom", idlImport.errors[0])


class ImportedUnionTest(QtTestCase):
    """Unions load, show in the Listener and start valid in the Tester."""

    def test_struct_with_union_loads(self):
        idlImport = self.importIdl(UNION_IDL)
        handler = idlImport.load()

        self.assertEqual(idlImport.errors, [])
        self.assertEqual(list(handler.topLevelTypes), ["mhunion::WithUnion"])
        self.assertIn("mhunion::U", handler.allTypes)
        self.assertEqual(list(handler.structMembers["mhunion::U"]), ["a", "b", "p"])
        self.assertEqual(handler.structMembers["mhunion::WithUnion"]["u"], "mhunion.U")

    def test_tester_sample_starts_with_first_case(self):
        handler = self.importIdl(UNION_IDL).load()

        rootNode = handler.getRootNode("mhunion::WithUnion")

        sample = rootNode.dataType
        self.assertEqual(sample.u.discriminator, handler.allTypes["mhunion::Kind"].K_A)
        self.assertEqual(sample.u.value, 0)
        data = sample.serialize()
        self.assertEqual(type(sample).deserialize(data).serialize(), data)

    def test_listener_shows_active_case(self):
        handler = self.importIdl(UNION_IDL).load()
        types = handler.allTypes

        def toJson(union):
            sample = types["mhunion::WithUnion"](id=1, u=union)
            return handler.sampleToJson("mhunion::WithUnion", sample)["root"]

        self.assertEqual(toJson(types["mhunion::U"](a=7)), {"id": 1, "u": {"a": 7}})
        self.assertEqual(toJson(types["mhunion::U"](b="hi")), {"id": 1, "u": {"b": "hi"}})
        self.assertEqual(toJson(types["mhunion::U"](p=types["mhunion::Point"](1, 2))),
                         {"id": 1, "u": {"p": {"x": 1, "y": 2}}})

    def test_json_round_trip_keeps_case(self):
        handler = self.importIdl(UNION_IDL).load()
        types = handler.allTypes
        for union in (types["mhunion::U"](a=7), types["mhunion::U"](b="hi"),
                      types["mhunion::U"](p=types["mhunion::Point"](1, 2))):
            with self.subTest(union=union):
                sample = types["mhunion::WithUnion"](id=1, u=union)
                root = handler.sampleToJson("mhunion::WithUnion", sample)["root"]

                restored = handler.sampleFromJson("mhunion::WithUnion", root)

                self.assertEqual(restored.serialize(), sample.serialize())

    def test_tester_sample_with_struct_first_case(self):
        handler = self.importIdl("""
            module mhunion2 {
                @nested struct Point { long x; long y; };
                @nested union U switch (short) { case 1: Point p; case 2: long a; };
                struct WithUnion { U u; };
            };
        """).load()

        sample = handler.getRootNode("mhunion2::WithUnion").dataType

        self.assertEqual(sample.u.discriminator, 1)
        self.assertEqual((sample.u.value.x, sample.u.value.y), (0, 0))
        sample.serialize()


class MemberFieldsTest(unittest.TestCase):

    def test_struct_fields(self):
        @dataclass
        class S(IdlStruct, typename="mh::S"):
            a: t.int32
            b: str

        self.assertEqual(getMemberFields(S), [("a", t.int32), ("b", str)])

    def test_union_fields(self):
        class K(IdlEnum, typename="mh::K"):
            A = 0
            B = 1

        @nested
        class U(IdlUnion, discriminator=K, typename="mh::U"):
            a: t.case[K.A, t.int32]
            b: t.default[str]

        fields = getMemberFields(U)

        self.assertEqual([name for name, _ in fields], ["a", "b"])
        self.assertIsInstance(fields[0][1].__metadata__[0], t.case)
        self.assertIsInstance(fields[1][1].__metadata__[0], t.default)


class TypePredicatesTest(QtTestCase):

    def setUp(self):
        self.handler = DataModelHandler()

    def test_basic_types(self):
        for intType in [t.int8, t.uint8, t.int16, t.uint16, t.int32, t.uint32, t.int64, t.uint64, t.byte]:
            self.assertTrue(self.handler.isInt(intType), intType)
            self.assertFalse(self.handler.isFloat(intType), intType)
        for floatType in [t.float32, t.float64]:
            self.assertTrue(self.handler.isFloat(floatType), floatType)
            self.assertFalse(self.handler.isInt(floatType), floatType)
        self.assertTrue(self.handler.isStr(str))
        self.assertTrue(self.handler.isStr(t.bounded_str[5]))
        self.assertTrue(self.handler.isBool(bool))
        self.assertTrue(self.handler.isChar(t.char))
        self.assertFalse(self.handler.isChar(str))
        for basic in [t.int32, t.float64, str, bool]:
            self.assertTrue(self.handler.isBasic(basic), basic)

    def test_type_names_as_strings(self):
        self.assertTrue(self.handler.isInt("int32"))
        self.assertTrue(self.handler.isFloat("float64"))
        self.assertTrue(self.handler.isStr("str"))
        self.assertTrue(self.handler.isBool("bool"))
        self.assertTrue(self.handler.isSequence("sequence[int32]"))

    def test_sequences_and_arrays(self):
        self.assertTrue(self.handler.isSequence(t.sequence[t.int32]))
        self.assertTrue(self.handler.isSequence(t.sequence[t.int32, 3]))
        self.assertFalse(self.handler.isSequence(t.array[t.int32, 3]))
        self.assertTrue(self.handler.isArray(t.array[t.int32, 3]))
        self.assertFalse(self.handler.isArray(t.sequence[t.int32]))
        self.assertEqual(self.handler.getMetaDataType(t.array[t.int32, 3]).length, 3)
        self.assertEqual(self.handler.getMetaDataType(t.sequence[t.int32, 4]).max_length, 4)
        self.assertIsNone(self.handler.getMetaDataType(t.int32.__origin__))

    def test_optional(self):
        self.assertTrue(self.handler.isOptional(typing.Optional[t.int32]))
        self.assertEqual(self.handler.getOptionalType(typing.Optional[t.int32]), t.int32)
        self.assertFalse(self.handler.isOptional(t.int32))

    def test_enum(self):
        class Mode(IdlEnum, typename="mh::Mode"):
            ON = 0
            OFF = 1

        self.assertTrue(self.handler.isEnum(Mode))
        self.assertEqual(self.handler.getEnumItemNames(Mode), ["ON", "OFF"])
        self.handler.allTypes["mh::Mode"] = Mode
        self.assertTrue(self.handler.isEnum("mh.Mode"))
        self.assertEqual(self.handler.getEnumItemNames("mh::Mode"), ["ON", "OFF"])
        self.assertFalse(self.handler.isEnum(t.int32))

    def test_union_case(self):
        self.assertTrue(self.handler.isUnion(t.case[0, t.int32].__metadata__[0]))
        self.assertFalse(self.handler.isUnion(t.int32))

    def test_typedef_resolution(self):
        MyLong = t.typedef["mh::MyLong", t.int32]
        self.handler.customTypes["mh::MyLong"] = t.int32
        self.handler.customTypes["mh::MyLongAlias"] = "mh::MyLong"

        self.assertEqual(self.handler.getRealType(MyLong), t.int32)
        self.assertEqual(self.handler.getRealType("mh.MyLong"), t.int32)
        self.assertEqual(self.handler.resolveCustomType("mh::MyLongAlias"), t.int32)

    def test_convert_to_cpp_style(self):
        self.assertEqual(self.handler.convert_to_cpp_style("a.b._private.C"), "a::b::C")

    def test_unknown_type_is_reported_as_unresolved(self):
        unresolved = set()
        self.handler.toNode("mh::DoesNotExist", DataTreeModelRoot(), unresolved)
        self.assertEqual(unresolved, {"mh::DoesNotExist"})


def DataTreeModelRoot():
    from models.data_tree_model import DataTreeNode
    return DataTreeNode("root", "", DataTreeModel.IsStructRole)


class NetworkTypesTest(QtTestCase):
    """Types fetched with the type lookup service give the same data tree as imported ones."""

    def fetchFromNetwork(self, dataType, topicName):
        from cyclonedds.builtin import BuiltinDataReader, BuiltinTopicDcpsPublication
        from cyclonedds.domain import DomainParticipant
        from cyclonedds.pub import DataWriter
        from cyclonedds.topic import Topic
        from cyclonedds.util import duration
        from cyclonedds import dynamic

        participant = DomainParticipant(0)
        writer = DataWriter(participant, Topic(participant, topicName, dataType))
        reader = BuiltinDataReader(participant, BuiltinTopicDcpsPublication)
        endpoint = None
        deadline = time.monotonic() + 10
        while endpoint is None and time.monotonic() < deadline:
            for sample in reader.take(20):
                if sample.topic_name == topicName:
                    endpoint = sample
            time.sleep(0.05)
        self.assertIsNotNone(endpoint, "own writer was not discovered")
        networkType, _ = dynamic.get_types_for_typeid(participant, endpoint.type_id, duration(seconds=5))
        del writer
        return endpoint.type_name, networkType

    def test_network_type_matches_imported_type(self):
        idlImport = self.importIdl(EVERYTHING_IDL)
        imported = idlImport.load()
        typeName, networkType = self.fetchFromNetwork(
            imported.getType("mhtest::Everything"), "mh_test_network_everything"
        )

        handler = DataModelHandler()
        handler.addTypeFromNetwork(typeName, networkType)

        self.assertEqual(typeName, "mhtest::Everything")
        self.assertEqual(list(handler.topLevelTypes), ["mhtest::Everything"])
        self.assertIn("mhtest::Inner", handler.allTypes)
        self.assertIn("mhtest::Color", handler.allTypes)
        unresolved = set()
        root = handler.getRootNode(typeName, unresolved)
        self.assertEqual(unresolved, set())
        self.assertEqual(childRoles(root), EVERYTHING_ROLES)
        self.assertEqual(child(root, "bseq").maxElements, 4)
        self.assertEqual(child(root, "tdArr").childCount(), 3)
        sample = handler.getInitializedDataObj(typeName)
        sample.c = "x"
        data = sample.serialize()
        self.assertEqual(networkType.deserialize(data).serialize(), data)

    def test_network_type_with_union(self):
        idlImport = self.importIdl(UNION_IDL)
        imported = idlImport.load()
        typeName, networkType = self.fetchFromNetwork(
            imported.getType("mhunion::WithUnion"), "mh_test_network_union"
        )

        handler = DataModelHandler()
        handler.addTypeFromNetwork(typeName, networkType)

        self.assertEqual(list(handler.topLevelTypes), ["mhunion::WithUnion"])
        for name in ["mhunion::U", "mhunion::Kind", "mhunion::Point"]:
            self.assertIn(name, handler.allTypes)
        self.assertEqual(list(handler.structMembers["mhunion::U"]), ["a", "b", "p"])


if __name__ == "__main__":
    unittest.main()
