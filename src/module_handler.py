"""
 * Copyright(c) 2024 Sven Trittler
 *
 * This program and the accompanying materials are made available under the
 * terms of the Eclipse Public License v. 2.0 which is available at
 * http://www.eclipse.org/legal/epl-2.0, or the Eclipse Distribution License
 * v. 1.0 which is available at
 * http://www.eclipse.org/org/documents/edl-v10.php.
 *
 * SPDX-License-Identifier: EPL-2.0 OR BSD-3-Clause
"""

from loguru import logger as logging
import os
import sys
import importlib
import json
from pathlib import Path
from PySide6.QtCore import Slot, QDir
from PySide6.QtCore import QThread, Signal, QStandardPaths, qtTrId
from PySide6.QtCore import QObject
import inspect
import enum
from utils.system import delete_folder
from dataclasses import dataclass, fields, is_dataclass
import typing
from models.data_tree_model import DataTreeModel, DataTreeNode
import cyclonedds
import re
from utils.platform_utils import IS_MOBILE

def getMemberFields(cls):
    """Returns (name, type) pairs for the members of an IDL struct or union.

    Structs are dataclasses. Unions are not: their annotations are a dict of
    case name to cyclonedds.idl.types.case.
    """
    if is_dataclass(cls):
        return [(field_.name, field_.type) for field_ in fields(cls)]
    return list(cyclonedds.idl._type_helper.get_annotations(cls).items())


@dataclass
class DataModelItem:
    id: str
    parts: dict


class DataModelHandler(QObject):

    isLoadingSignal: Signal = Signal(bool)
    beginInsertModuleSignal: Signal = Signal(int)
    endInsertModuleSignal: Signal = Signal()
    operationError: Signal = Signal(str)

    def __init__(self, parent=typing.Optional[QObject]):
        super().__init__()

        self.idlcWorker = None
        self.app_data_dir: str = QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)
        self.datamodel_dir: str = os.path.join(self.app_data_dir, "datamodel")
        self.destination_folder_idl: str = os.path.join(self.datamodel_dir, "idl")
        self.destination_folder_py: str = os.path.join(self.datamodel_dir, "py")

        self.allTypes = {}
        self.topLevelTypes = {}
        self.structMembers = {}
        self.loaded_structs = {}
        self.customTypes = {}

    def count(self) -> int:
        return len(self.topLevelTypes.keys())

    def hasType(self, topicType: str) -> bool:
        return topicType in self.topLevelTypes

    def getType(self, topicTypeStr: str):
        if topicTypeStr in self.allTypes:
            return self.allTypes[topicTypeStr]
        return None

    def getName(self, index: int):
        if index < len(list(self.topLevelTypes.keys())):
            return str(list(self.topLevelTypes.keys())[index])
        return None

    def addUrls(self, urls):
        if IS_MOBILE:
            logging.warning("IDL file compilation is unavailable on mobile devices; use types discovered from the network.")
            return
        if self.idlcWorker:
            return
        
        self.isLoadingSignal.emit(True)

        logging.debug("add urls:" + str(urls))

        from dds_access.idlc import IdlcWorkerThread

        self.idlcWorker = IdlcWorkerThread(urls, self.destination_folder_py, self.destination_folder_idl)
        self.idlcWorker.doneSignale.connect(self.idlcWorkerDone)
        self.idlcWorker.start()

    @Slot(bool, str)
    def idlcWorkerDone(self, success, message):
        if success:
            self.loadModules()
        else:
            self.operationError.emit(f"IDL import failed:\n{message}")
        self.idlcWorker = None
        self.isLoadingSignal.emit(False)

    def clear(self):
        delete_folder(self.datamodel_dir)
        self.topLevelTypes.clear()
        self.structMembers.clear()
        self.loaded_structs.clear()
        self.allTypes.clear()
        self.customTypes.clear()

    def loadModules(self):
        logging.debug("loading modules")

        dir = QDir(self.destination_folder_py)
        if not dir.exists():
            return

        parent_dir = self.destination_folder_py
        sys.path.insert(0, parent_dir)

        # Structs without any module, can only appear on root level
        py_files = [f for f in os.listdir(parent_dir) if f.endswith('.py')]
        for py_file in py_files:            
            module_name = Path(py_file).stem
            try:
                module = importlib.import_module(module_name)
                self.add_idl_without_module(module)
            except Exception as e:
                message = f"Failed to load generated IDL module '{module_name}': {e}"
                logging.error(message)
                self.operationError.emit(message)

        submodules = [name for name in os.listdir(parent_dir) if os.path.isdir(os.path.join(parent_dir, name))]
        for submodule in submodules:
            self.import_module_and_nested(submodule)

    def addTypeFromNetwork(self, typeName, dataType):
        self.structMembers[typeName] = self.get_struct_members(dataType)
        self.allTypes[typeName] = dataType

        # Extract all types from within the type.
        # That is different from idl file import where all types
        # are at definition level available.
        self.getAllTypesFromTypeFromNetwork(dataType)
    
        # insert in datamodel repo
        self.beginInsertModuleSignal.emit(self.count())
        split = typeName.split("::")
        modName = typeName
        clsName = typeName
        if len(split) > 1:
            modName = split[0]
            clsName = "::".join(split[1:])
        self.topLevelTypes[typeName] = DataModelItem(typeName, [modName, clsName])
        self.endInsertModuleSignal.emit()

    def getAllTypesFromTypeFromNetwork(self, dataType):
        for name, type_ in getMemberFields(dataType):
            self.extractSingleFromNetwork(name, type_)

    def extractSingleFromNetwork(self, name, type_):
        if isinstance(type_, cyclonedds.idl._main.IdlMeta):
            cppFullScopeName = type_.__idl_typename__.replace(".", "::")
            self.allTypes[cppFullScopeName] = type_
            self.structMembers[cppFullScopeName] = self.get_struct_members(type_)
            self.getAllTypesFromTypeFromNetwork(type_)
            discriminator = getattr(type_, "__idl_discriminator__", None)
            if discriminator is not None:
                self.extractSingleFromNetwork("", discriminator)
        elif isinstance(type_, cyclonedds.idl.types.typedef):
            self.extractSingleFromNetwork("", type_.subtype)
            self.customTypes[type_.name.replace(".", "::")] = type_.subtype
        elif isinstance(type_, cyclonedds.idl._main.IdlEnumMeta):
            cppFullScopeName = type_.__idl_typename__.replace(".", "::")
            self.allTypes[cppFullScopeName] = type_
        elif hasattr(type_, "__metadata__"):
            if len(type_.__metadata__) > 0:
                x_type = type_.__metadata__[0]
                if isinstance(x_type, (cyclonedds.idl.types.array, cyclonedds.idl.types.sequence,
                                       cyclonedds.idl.types.case, cyclonedds.idl.types.default)):
                    self.extractSingleFromNetwork("", x_type.subtype)
        else:
            pass # nothing

    def import_module_and_nested(self, module_name):
        try:
            module = importlib.import_module(module_name)
            all_types = getattr(module, '__all__', [])
            for type_name in all_types:
                try:
                    cls = getattr(module, type_name)
                    if inspect.isclass(cls):
                        sId: str = f"{module_name}::{cls.__name__}".replace(".", "::")
                        if sId not in self.topLevelTypes:
                            if not self.has_nested_annotation(cls) and not self.is_enum(cls):
                                    self.beginInsertModuleSignal.emit(self.count())
                                    self.topLevelTypes[sId] = DataModelItem(sId, [module_name, cls.__name__])
                                    self.endInsertModuleSignal.emit()
                            else:
                                pass

                        if not self.is_enum(cls):
                            self.structMembers[sId] = self.get_struct_members(cls)
                        self.allTypes[sId] = cls

                    elif inspect.ismodule(cls):
                        self.import_module_and_nested(cls.__name__)
                    else:
                        if hasattr(cls, "__metadata__"):
                            if len(cls.__metadata__) > 0:

                                # Check for typedefs
                                if isinstance(cls.__metadata__[0], cyclonedds.idl.types.typedef):
                                    sId: str = cls.__metadata__[0].name.replace(".", "::")
                                    self.customTypes[sId] = cls.__metadata__[0].subtype


                except Exception as e:
                    message = f"Failed to load IDL type '{module_name}::{type_name}': {e}"
                    logging.error(message)
                    self.operationError.emit(message)
        except Exception as e:
            message = f"Failed to load generated IDL module '{module_name}': {e}"
            logging.error(message)
            self.operationError.emit(message)

        logging.trace(f"allTypes {json.dumps(self.allTypes, indent=2, default=str)}")
        logging.trace(f"customTypes {json.dumps(self.customTypes, indent=2, default=str)}")
        logging.trace(f"structMembers {json.dumps(self.structMembers, indent=2, default=str)}")

    def has_nested_annotation(self, cls):
        return 'nested' in getattr(cls, '__idl_annotations__', {})

    def is_enum(self, cls):
        return hasattr(cls, "__idl_enum_default_value__")

    def print_class_attributes(self, cls):
        logging.debug(f"Attributes of class {cls.__name__}:")
        for attr_name in dir(cls):
            logging.debug(f"  {attr_name}: {getattr(cls, attr_name)}")

    def add_idl_without_module(self, module):
        classes = [getattr(module, name) for name in dir(module) if isinstance(getattr(module, name), type)]
        for cls in classes:
            # Skip what the generated file imports, e.g. enum.auto or IdlStruct.
            if getattr(cls, "__module__", None) != module.__name__:
                continue
            sId: str = f"{cls.__name__}"
            if not self.has_nested_annotation(cls) and "(IdlStruct" in str(cls):
                
                if sId not in self.topLevelTypes:
                    self.beginInsertModuleSignal.emit(self.count())
                    self.topLevelTypes[sId] = DataModelItem(sId, [module.__name__, cls.__name__])
                    self.endInsertModuleSignal.emit()

            if not self.is_enum(cls):
                self.structMembers[sId] = self.get_struct_members(cls)
            self.allTypes[sId] = cls

    def get_struct_members(self, cls):
        members = {}
        for name, type_ in getMemberFields(cls):
            if inspect.isclass(type_) and type_ in self.loaded_structs:
                members[name] = type_
                self.structMembers[f"{type_.__module__}::{type_.__name__}".replace(".", "::")] = self.get_struct_members(type_)
            elif isinstance(type_, cyclonedds.idl._main.IdlMeta):
                fullCppScopeName = type_.__idl_typename__.replace(".", "::")
                members[name] = fullCppScopeName
                self.structMembers[fullCppScopeName] = self.get_struct_members(type_)
            elif isinstance(type_, cyclonedds.idl.types.typedef):
                members[name] = type_.name
            elif isinstance(type_, cyclonedds.idl._main.IdlEnumMeta):
                fullCppScopeName = type_.__idl_typename__.replace(".", "::")
                members[name] = fullCppScopeName
            else:
                members[name] = type_
        return members

    def getInitializedDataObj(self, topicType):
        """Returns an default initialized object of the given type"""

        logging.trace(f"get initialized obj for {topicType}, {type(topicType)}")

        topicType = self.getRealType(topicType)
        if not isinstance(topicType, str) and self.isArray(topicType):
            # Arrays of arrays (long grid[2][3], typedef'd arrays as elements).
            return self.getInitializedArray(topicType)
        if self.isChar(topicType):
            return "\0"
        if isinstance(topicType, cyclonedds.idl._main.IdlMeta):
            topicType = topicType.__idl_typename__
        topicType = str(topicType)

        if topicType.replace(".", "::") in self.structMembers or topicType.replace(".", "::") in self.allTypes or topicType.replace(".", "::") in self.customTypes:
            topicType = topicType.replace(".", "::")
        
        if topicType in self.customTypes:
            topicType = self.resolveCustomType(topicType)
            topicType = str(topicType).replace(".", "::")

        if topicType in self.allTypes and topicType in self.structMembers:
            if self.isUnionType(self.allTypes[topicType]):
                return self.getInitializedUnion(self.allTypes[topicType])

            initList = []
            for k in self.structMembers[topicType].keys():
                currentTypeName = self.structMembers[topicType][k]
                realType = self.getRealType(currentTypeName)
                if self.isOptional(realType):
                    initList.append(None)
                elif self.isArray(realType):
                    initList.append(self.getInitializedArray(realType))
                elif self.isSequence(realType):
                    initList.append([])
                elif self.isInt(realType) or self.isEnum(realType):
                    initList.append(0)
                elif self.isFloat(realType):
                    initList.append(0.0)
                elif self.isStr(realType):
                    initList.append("\0" if self.isChar(realType) else "")
                elif self.isBool(realType):
                    initList.append(False)
                elif self.isUnion(realType):
                    initList.append(None)
                elif self.isStruct(realType):
                    initList.append(self.getInitializedDataObj(realType))

            module = self.allTypes[topicType]
            logging.trace(f"init with list: {initList}")
            initializedObj = module(*initList)
            logging.trace(f"initialized obj: {initializedObj}")

        else:
            if self.isInt(topicType) or self.isEnum(topicType):
                return 0
            elif self.isFloat(topicType):
                return 0.0
            elif self.isBool(topicType):
                return False
            elif self.isStr(topicType):
                return ""
            elif self.isUnion(topicType):
                return None
            elif self.isSequence(topicType):
                return []
            else:
                logging.warning(f"Unknown type: {topicType}")
                initializedObj = None

        return initializedObj

    def elementType(self, node):
        """The type to build one element of a sequence, array or optional node from.

        An inner array (long grid[2][3]) has no name to look it up by, so its
        type is used directly.
        """
        itemType = getattr(node, "itemArrayType", None)
        if itemType is not None and not isinstance(itemType, str) and self.isArray(itemType):
            return itemType
        return node.itemArrayTypeName

    def getInitializedArray(self, arrayType):
        """Returns an array of default initialized elements."""
        metaType = self.getMetaDataType(arrayType)
        innerType = metaType.subtype
        if not self.isArray(innerType):
            innerType = getattr(innerType, "__idl_typename__", innerType)
        return [self.getInitializedDataObj(innerType) for _ in range(metaType.length)]

    @staticmethod
    def isUnionType(theType):
        return inspect.isclass(theType) and issubclass(theType, cyclonedds.idl.IdlUnion)

    def getInitializedUnion(self, unionType):
        """Returns the union holding its default case (see getDefaultUnionCase)."""
        name, caseType = self.getDefaultUnionCase(unionType)
        return unionType(**{name: self.getInitializedCaseValue(caseType)})

    def getUnionCases(self, unionType):
        """Returns (name, type) of every case, in declaration order."""
        cases = (self.getUnionCase(unionType, name) for name, _ in getMemberFields(unionType))
        return [case for case in cases if case is not None]

    def getDefaultUnionCase(self, unionType):
        """The first declared case that is not the default case, else the default case."""
        default = unionType.__idl_default__
        cases = self.getUnionCases(unionType)
        return next((case for case in cases if not default or case[0] != default[0]), cases[0])

    def getInitializedCaseValue(self, caseType):
        if self.isUnionType(caseType):
            return self.getInitializedUnion(caseType)
        if inspect.isclass(caseType) and issubclass(caseType, enum.Enum):
            return list(caseType)[0]
        return self.getInitializedDataObj(caseType)

    def getUnionCase(self, unionType, name):
        """Returns (name, type) of the case called name, or None."""
        default = unionType.__idl_default__
        cases = list(unionType.__idl_cases__.values()) + ([default] if default else [])
        return next((case for case in cases if case[0] == name), None)

    def getUnionClass(self, theType):
        """Returns the union class for a union type or its name, otherwise None."""
        # A typedef of a union (typedef MyUnion MyAlias;) stands for the union.
        theType = self.getRealType(theType)
        theType = getattr(theType, "__forward_arg__", theType)
        if self.isUnionType(theType):
            return theType
        name = str(getattr(theType, "__idl_typename__", theType)).replace(".", "::")
        unionType = self.allTypes.get(name)
        return unionType if self.isUnionType(unionType) else None

    @staticmethod
    def getActiveUnionCase(unionValue):
        """Returns (name, type) of the case a union value holds, or None."""
        cases = type(unionValue).__idl_cases__
        if unionValue.discriminator in cases:
            return cases[unionValue.discriminator]
        return type(unionValue).__idl_default__

    def unionCaseNode(self, name, caseType, parent, unresolved_types=None):
        """Builds the node for one union case, named after the case.

        A case is built like a struct member of the same type, so typedefs,
        sequences, arrays, strings, enums, structs and unions work alike.
        """
        if hasattr(caseType, "__idl_typename__"):
            # Named types (struct, enum, union) are known by name, as struct members are.
            caseType = caseType.__idl_typename__
        holder = DataTreeNode("", "", DataTreeModel.IsStructRole)
        self.appendMemberNode(name, caseType, holder, unresolved_types)
        if len(holder.childItems) != 1:
            return DataTreeNode(name, str(caseType), DataTreeModel.IsUnionRole, parent=parent)
        node = holder.childItems[0]
        node.parentItem = parent
        return node

    def newUnionNode(self, name, typeName, parent, unresolved_types=None, caseName=None):
        """Builds a union node holding one case, by default the default case.

        The node lists all case names, so the Tester can switch the case.
        """
        node = DataTreeNode(name, typeName, DataTreeModel.IsUnionRole, parent=parent)
        unionType = self.getUnionClass(typeName)
        if unionType is None:
            return node
        node.unionCaseNames = [case[0] for case in self.getUnionCases(unionType)]
        case = self.getUnionCase(unionType, caseName) if caseName else self.getDefaultUnionCase(unionType)
        node.appendChild(self.unionCaseNode(case[0], case[1], node, unresolved_types))
        return node

    def getRootNode(self, topic_type, unresolved_types=None):
        rootNode = DataTreeNode("root", topic_type, DataTreeModel.IsStructRole)
        rootNode.dataType = self.getInitializedDataObj(topic_type)
        return self.toNode(topic_type, rootNode, unresolved_types)

    def getTypeSnapshot(self):
        """Copy plain type definitions without sharing QObject state across threads."""
        return {
            "allTypes": self.allTypes.copy(),
            "structMembers": {name: members.copy() for name, members in self.structMembers.items()},
            "customTypes": self.customTypes.copy(),
        }

    @classmethod
    def fromTypeSnapshot(cls, snapshot):
        """Create a handler owned by the calling thread, independent of the repository."""
        handler = cls()
        handler.allTypes = snapshot["allTypes"].copy()
        handler.structMembers = {name: members.copy() for name, members in snapshot["structMembers"].items()}
        handler.customTypes = snapshot["customTypes"].copy()
        return handler

    def sampleFromJson(self, topic_type, root):
        """Convert on the calling worker, using only its own handler and tree."""
        missing = set()
        node = self.getRootNode(topic_type, missing)
        if missing:
            raise ValueError(qtTrId("listener.error.types").replace("%1", ", ".join(sorted(missing))))
        tree = DataTreeModel(node)
        tree.fromJson(root, self)
        return tree.getDataObj()

    def sampleToJson(self, topic_type, sample, enum_names=False):
        """Convert a sample, optionally including enum labels for the listener."""
        missing = set()
        root = self.getRootNode(topic_type, missing)
        if missing:
            raise ValueError(qtTrId("listener.error.types").replace("%1", ", ".join(sorted(missing))))
        # This unparented model is local to the conversion; no deferred QObject
        # deletion or event loop is needed for an export running on a worker.
        tree = DataTreeModel(root)
        enum_labels = {} if enum_names else None
        tree.fromDataObject(sample, self, enum_labels)
        payload = tree.toJson()
        if enum_labels:
            payload["enumLabels"] = enum_labels
        return payload

    def isInt(self, theType):
        args = typing.get_args(theType)
        intLikeNames = ["byte", "int8", "uint8", "int16", "uint16", "int32", "uint32", "int64", "uint64"]
        if len(args) > 1:
            if args[1] in intLikeNames:
                return True

        return str(theType).replace("::", ".").startswith("typing.Annotated[int") or str(theType) in intLikeNames

    def isFloat(self, theType):
        args = typing.get_args(theType)
        floatLikeNames = ["float32", "float64", "float128"]
        if len(args) > 1:
            if args[1] in floatLikeNames:
                return True

        return str(theType).replace("::", ".").startswith("typing.Annotated[float") or str(theType) in floatLikeNames

    def isEnum(self, theType):
        if isinstance(theType, cyclonedds.idl.IdlEnumMeta) or isinstance(theType, cyclonedds.idl.IdlEnum):
            return True

        smiCol = str(theType).replace(".", "::")
        if smiCol in self.allTypes:
            ret = self.is_enum(self.allTypes[smiCol])
            rel = self.getRealType(self.allTypes[smiCol])
            return ret

        args = typing.get_args(theType)
        if len(args) > 0:
            if hasattr(args[0], "__args__"):
                if len(args[0].__args__) > 0:
                    forwRef = args[0].__args__[0]
                    if isinstance(forwRef, typing.ForwardRef):
                        realType = self.getRealType(forwRef.__forward_arg__)
                        if forwRef.__forward_arg__ == "IdlEnum":
                            return True
                        else:
                            re = self.isEnum(realType)
                            return re
        return False

    def isUnion(self, theType):
        if isinstance(theType, cyclonedds.idl.types.case):
            logging.warning("Unions are currently not supported.")
            return True
        return False

    def isOptional(self, theType):
        if hasattr(theType, "__origin__"):
            if theType.__origin__ is typing.Union:
                return True
        return False

    def getOptionalType(self, theType):
        if hasattr(theType, "__args__"):
            if len(theType.__args__) > 0:
                optType = theType.__args__[0]
                if hasattr(optType, "__forward_arg__"):
                    return self.getRealType(optType.__forward_arg__)
                else:
                    return optType
        return None

    def getEnumItemNames(self, theType):
        smiCol = str(theType).replace(".", "::")
        if smiCol in self.allTypes:
            return getattr(self.allTypes[smiCol], "_member_names_")
        
        if isinstance(theType, cyclonedds.idl.IdlEnumMeta) or isinstance(theType, cyclonedds.idl.IdlEnum):
            if hasattr(theType, "_member_names_"):
                return getattr(theType, "_member_names_")

        return []

    def isChar(self, theType):
        args = typing.get_args(theType)
        if len(args) > 1:
            if args[1] in ["char", "wchar"]:
                return True
        return False

    def isStr(self, theType):
        return theType == str or str(theType).replace("::", ".").startswith("typing.Annotated[str") or theType == "str" or theType == "<class 'str'>"

    def isBool(self, theType):
        return theType == bool or str(theType).startswith("typing.Annotated[bool") or theType == "bool" or theType == "<class 'bool'>"

    def isArray(self, theType):
        smiCol = str(theType).replace(".", "::")
        if smiCol in self.customTypes:
            cls = self.customTypes[smiCol]
            if hasattr(cls, "__metadata__"):
                if len(cls.__metadata__) > 0:
                    _type = cls.__metadata__[0]
                    if isinstance(_type, cyclonedds.idl.types.array):
                        return True
        elif hasattr(theType, "__metadata__"):
            if len(theType.__metadata__) > 0:
                _type = theType.__metadata__[0]
                if isinstance(_type, cyclonedds.idl.types.array):
                    return True

        elif isinstance(theType, cyclonedds.idl.types.array):
            return True

        return False

    def getMetaDataType(self, theType):
        if hasattr(theType, "__metadata__"):
            if len(theType.__metadata__) > 0:
                _type = theType.__metadata__[0]
                return _type

        if isinstance(theType, cyclonedds.idl.types.sequence) or isinstance(theType, cyclonedds.idl.types.array):
            return theType

        return None

    def isSequence(self, theType):
        smiCol = str(theType).replace(".", "::")
        if smiCol in self.customTypes:
            cls = self.customTypes[smiCol]
            if hasattr(cls, "__metadata__"):
                if len(cls.__metadata__) > 0:
                    _type = cls.__metadata__[0]
                    if isinstance(_type, cyclonedds.idl.types.sequence):
                        return True
        elif hasattr(theType, "__metadata__"):
            if len(theType.__metadata__) > 0:
                _type = theType.__metadata__[0]
                if isinstance(_type, cyclonedds.idl.types.sequence):
                    return True
                
        elif isinstance(theType, cyclonedds.idl.types.sequence):
            return True

        if isinstance(theType, str):
            if theType.replace("::", ".").startswith("typing.Annotated[typing.Sequence"):
                return True
            if theType.startswith("sequence["):
                return True

        return False

    def isStruct(self, theType):

        if isinstance(theType, cyclonedds.idl.IdlMeta):
            return True

        return str(theType).replace(".", "::") in self.structMembers

    def isBasic(self, theType):
        return self.isInt(theType) or self.isFloat(theType) or self.isStr(theType) or self.isBool(theType)

    def isPredefined(self, theType):
        return self.isBasic(theType) or self.isStruct(theType) or self.isSequence(theType) or self.isArray(theType)

    def convert_to_cpp_style(self, attr_string):
        parts = [part for part in attr_string.split('.') if not part.startswith('_')]
        return '::'.join(parts)

    def toNode(self, theType: str, rootNode, unresolved_types=None):
        logging.trace(f"toNode {str(theType)}")

        if not isinstance(theType, str):
            # A type without a name, such as the inner array of long grid[2][3].
            self.appendMemberNode("", theType, rootNode, unresolved_types)
            return rootNode

        if theType.replace(".", "::") in self.structMembers:
            theType = theType.replace(".", "::")

        theType = self.convert_to_cpp_style(theType)

        if self.getUnionClass(theType) is not None:
            rootNode.appendChild(self.newUnionNode("", theType, rootNode, unresolved_types))
        elif theType in self.structMembers:
            for keyStructMem in self.structMembers[theType].keys():
                self.appendMemberNode(keyStructMem, self.structMembers[theType][keyStructMem], rootNode, unresolved_types)
        else:
            theType = self.resolveCustomType(str(theType))
            if not isinstance(theType, str) and self.isArray(theType):
                # A typedef'd array as element, such as Vector3 in Vector3 pose[2].
                self.appendMemberNode("", theType, rootNode, unresolved_types)
            elif self.isInt(theType):
                rootNode.appendChild(DataTreeNode("", theType, DataTreeModel.IsIntRole, parent=rootNode))
            elif self.isFloat(theType):
                rootNode.appendChild(DataTreeNode("", theType, DataTreeModel.IsFloatRole, parent=rootNode))
            elif self.isStr(theType):
                node = DataTreeNode("", theType, DataTreeModel.IsStrRole, parent=rootNode)
                node.isChar = rootNode.parentItem is not None and self.isChar(
                    self.getRealType(rootNode.parentItem.itemArrayType))
                node.itemValue = "\0" if node.isChar else None
                rootNode.appendChild(node)
            elif self.isBool(theType):
                rootNode.appendChild(DataTreeNode("", theType, DataTreeModel.IsBoolRole, parent=rootNode))
            elif self.isEnum(theType):
                node = DataTreeNode("", theType, DataTreeModel.IsEnumRole, parent=rootNode)
                node.enumItemNames = self.getEnumItemNames(theType)
                rootNode.appendChild(node)
            elif self.isUnion(theType):
                node = DataTreeNode("", theType, DataTreeModel.IsUnionRole, parent=rootNode)
                rootNode.appendChild(node)

            elif self.isSequence(theType):
                seqRootNode = DataTreeNode("", theType, DataTreeModel.IsSequenceRole, parent=rootNode)
                if rootNode.parentItem is not None:
                    metaType = self.getMetaDataType(self.getRealType(rootNode.parentItem.itemArrayType))
                    if metaType is not None:
                        seqRootNode.maxElements = metaType.max_length

                inner = theType.replace("::", ".")
                if inner.startswith("typing.Annotated[typing.Sequence["):
                    inner = inner.replace("typing.Annotated[typing.Sequence[", "", 1)
                else:
                    inner = inner.replace("sequence[", "", 1)

                inner = inner[:-1]

                regex = r"ForwardRef\('([^']+)'\)"
                match = re.search(regex, inner)
                if match:
                    inner = match.group(1)
                    inner = inner.replace(".", "::")
                    inner = self.resolveCustomType(inner)

                seqRootNode.dataType = self.getInitializedDataObj(inner)
                seqRootNode.itemArrayTypeName = str(inner)
                seqRootNode.itemArrayType = inner

                rootNode.appendChild(seqRootNode)

            # struct
            elif self.isStruct(theType):
                subRootNode = DataTreeNode("", theType, DataTreeModel.IsStructRole, parent=rootNode)
                subRootNode.dataType = self.getInitializedDataObj(str(theType).replace(".", "::"))
                self.toNode(str(theType).replace(".", "::"), subRootNode, unresolved_types)
                rootNode.appendChild(subRootNode)

            else:
                if unresolved_types is not None:
                    unresolved_types.add(str(theType))
                else:
                    logging.error(f"Unknown Datatype: {theType}")

        return rootNode

    def appendMemberNode(self, keyStructMem, memberType, rootNode, unresolved_types=None):
        """Appends the node for one struct member or union case of memberType."""
        tt = str(getattr(memberType, "__idl_typename__", memberType)).replace(".", "::")
        realType = self.getRealType(memberType)

        if self.isOptional(realType):
            optionalNode = DataTreeNode(keyStructMem, tt, DataTreeModel.IsOptionalRole, parent=rootNode)
            optionalNode.maxElements = 1
            optType = self.getOptionalType(realType)
            inner = (optType.__idl_typename__ if hasattr(optType, "__idl_typename__")
                     else str(optType)).replace(".", "::")
            optionalNode.dataType = self.getInitializedDataObj(optType)
            optionalNode.itemArrayTypeName = inner
            optionalNode.itemArrayType = optType
            rootNode.appendChild(optionalNode)

        # string
        elif self.isStr(realType):
            node = DataTreeNode(keyStructMem, tt, DataTreeModel.IsStrRole, parent=rootNode)
            node.isChar = self.isChar(realType)
            node.itemValue = "\0" if node.isChar else None
            rootNode.appendChild(node)

        # integer
        elif self.isInt(realType):
            rootNode.appendChild(DataTreeNode(keyStructMem, tt, DataTreeModel.IsIntRole, parent=rootNode))

        # float
        elif self.isFloat(realType):
            rootNode.appendChild(DataTreeNode(keyStructMem, tt, DataTreeModel.IsFloatRole, parent=rootNode))

        # bool
        elif self.isBool(realType):
            rootNode.appendChild(DataTreeNode(keyStructMem, tt, DataTreeModel.IsBoolRole, parent=rootNode))

        # union
        elif self.isUnion(realType) or self.getUnionClass(realType) is not None:
            node = self.newUnionNode(keyStructMem, tt, rootNode, unresolved_types)
            rootNode.appendChild(node)

        elif self.isArray(realType):
            arrayRootNode = DataTreeNode(keyStructMem, tt,DataTreeModel.IsArrayRole, parent=rootNode)
            metaType = self.getMetaDataType(realType)
            innerType = metaType.subtype
            if hasattr(innerType, "__idl_typename__"):
                inner = innerType.__idl_typename__
            else:
                inner = innerType
            arrayLength = metaType.length

            arrayRootNode.dataType = self.getInitializedDataObj(innerType)
            arrayRootNode.itemArrayTypeName = str(inner)
            arrayRootNode.itemArrayType = innerType

            for _ in range(arrayLength):
                arrElem = DataTreeNode("", "", DataTreeModel.IsArrayElementRole, parent=arrayRootNode)
                # An inner array has no name to look up: build it from its type.
                itemNode = self.toNode(self.elementType(arrayRootNode), arrElem, unresolved_types)
                arrayRootNode.appendChild(itemNode)

            rootNode.appendChild(arrayRootNode)

        # sequence
        elif self.isSequence(realType):
            seqRootNode = DataTreeNode(keyStructMem, tt,DataTreeModel.IsSequenceRole, parent=rootNode)

            metaType = self.getMetaDataType(realType)

            innerType = metaType.subtype
            if hasattr(innerType, "__idl_typename__"):
                inner = innerType.__idl_typename__
            else:
                inner = innerType
            seqRootNode.maxElements = metaType.max_length

            inner = self.getRealType(inner)

            seqRootNode.dataType = self.getInitializedDataObj(inner)
            seqRootNode.itemArrayTypeName = str(inner)
            seqRootNode.itemArrayType = inner

            rootNode.appendChild(seqRootNode)

        # enum
        elif self.isEnum(realType):
            node = DataTreeNode(keyStructMem, tt, DataTreeModel.IsEnumRole, parent=rootNode)
            node.enumItemNames = self.getEnumItemNames(realType)
            rootNode.appendChild(node)

        # struct
        elif self.isStruct(realType):
            subRootNode = DataTreeNode(keyStructMem, tt, DataTreeModel.IsStructRole, parent=rootNode)
            if isinstance(realType, cyclonedds.idl.IdlMeta):
                realType = realType.__idl_typename__
            subRootNode.dataType = self.getInitializedDataObj(str(realType).replace(".", "::"))
            self.toNode(str(realType).replace(".", "::"), subRootNode, unresolved_types)
            rootNode.appendChild(subRootNode)

        # Unknown
        else:
            if unresolved_types is not None:
                unresolved_types.add(str(realType))
            else:
                logging.error(f"Unknown Datatype: {tt} {keyStructMem} {str(realType)}")

    def resolveCustomType(self, typeName):
        if typeName in self.customTypes:
            return self.resolveCustomType(self.getRealType(self.customTypes[typeName]))
        else:
            return typeName

    def getRealType(self, inType):
        if isinstance(inType, cyclonedds.idl.types.bounded_str):
            # Once a type is used, the bindings replace Annotated[str, bounded_str[n]]
            # inside sequences and arrays by the bare bounded_str[n].
            return cyclonedds.idl.types.bounded_str[inType.max_length]
        outType = inType

        if isinstance(inType, cyclonedds.idl.types.typedef):
            outType = self.getRealType(inType.subtype)

        elif isinstance(inType, str):
            inTypeSemi = inType.replace(".", "::")
            if inTypeSemi in self.customTypes:
                outType = self.getRealType(self.customTypes[inTypeSemi])

        elif hasattr(inType, "__metadata__"):
            if len(inType.__metadata__) > 0:
                metaType = inType.__metadata__[0]
                if isinstance(metaType, cyclonedds.idl.types.typedef):
                    outType = self.getRealType(metaType)
        return outType
