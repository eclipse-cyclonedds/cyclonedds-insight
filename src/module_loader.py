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

"""Loads the Python modules that idlc generated. Works without Qt, so that any thread can do it."""

import importlib
import importlib.util
import inspect
import os
import re
import sys
from dataclasses import dataclass, field, fields, is_dataclass
from pathlib import Path

import cyclonedds
import cyclonedds.idl
from loguru import logger as logging


# Python packages of the IDL projects start with it. It must not appear in the names of types.
PACKAGE_PREFIX = "idlprj_"
PROJECT_PACKAGE = re.compile(rf"\b{PACKAGE_PREFIX}\w+(?:\.|::)")


def withoutProject(theType):
    """Returns the name of a type without the package of its project."""
    return PROJECT_PACKAGE.sub("", str(theType))


def typeKey(theType):
    """Returns the name of a type as in IDL, with which types are looked up."""
    return withoutProject(theType).replace(".", "::")


def isSameType(first, second):
    """Whether two types with the same name are the same for DDS."""
    if first is second:
        return True
    if isEnumClass(first) or isEnumClass(second):
        return (getattr(first, "__members__", None) is not None and getattr(second, "__members__", None) is not None
                and {name: member.value for name, member in first.__members__.items()}
                == {name: member.value for name, member in second.__members__.items()})
    try:
        for cls in (first, second):
            cls.__idl__.fill_type_data()
        # It contains hashes of all members and of the types they use.
        return first.__idl__._xt_bytedata == second.__idl__._xt_bytedata
    except Exception as error:
        logging.warning(f"Could not compare the types '{first}': {error}")
        return False


def getMemberFields(cls):
    """Returns (name, type) pairs for the members of an IDL struct or union.

    Structs are dataclasses. Unions are not: their annotations are a dict of
    case name to cyclonedds.idl.types.case.
    """
    if is_dataclass(cls):
        return [(field_.name, field_.type) for field_ in fields(cls)]
    return list(cyclonedds.idl._type_helper.get_annotations(cls).items())


def isEnumClass(cls):
    return hasattr(cls, "__idl_enum_default_value__")


def isNestedClass(cls):
    return "nested" in getattr(cls, "__idl_annotations__", {})


def getStructMembers(cls, structMembers):
    """Returns the members of a struct and adds those of the types within it to structMembers."""
    members = {}
    for name, type_ in getMemberFields(cls):
        if isinstance(type_, cyclonedds.idl._main.IdlMeta):
            fullCppScopeName = typeKey(type_.__idl_typename__)
            members[name] = fullCppScopeName
            structMembers[fullCppScopeName] = getStructMembers(type_, structMembers)
        elif isinstance(type_, cyclonedds.idl.types.typedef):
            members[name] = type_.name
        elif isinstance(type_, cyclonedds.idl._main.IdlEnumMeta):
            members[name] = typeKey(type_.__idl_typename__)
        else:
            members[name] = type_
    return members


@dataclass
class DataModelItem:
    id: str
    parts: dict


@dataclass
class LoadedTypes:
    allTypes: dict = field(default_factory=dict)
    topLevelTypes: dict = field(default_factory=dict)
    structMembers: dict = field(default_factory=dict)
    customTypes: dict = field(default_factory=dict)
    errors: list = field(default_factory=list)

    def update(self, other):
        for name in ("allTypes", "topLevelTypes", "structMembers", "customTypes"):
            getattr(self, name).update(getattr(other, name))


class ModuleLoader:
    """Loads all generated modules of a folder, and those again that changed since the last time."""

    def __init__(self):
        # Content of the generated files when they were loaded
        self._loadedFiles = {}

    @staticmethod
    def _isInside(module, folder):
        path = getattr(module, "__file__", None)
        return bool(path) and os.path.normcase(path).startswith(os.path.normcase(os.path.join(folder, "")))

    def unload(self, folder):
        folder = os.path.abspath(folder)
        for name, module in list(sys.modules.items()):
            if self._isInside(module, folder):
                del sys.modules[name]
        self._loadedFiles = {}

    def _unloadChanged(self, folder):
        """Python keeps loaded modules, so changed ones have to be removed first."""
        files = {str(path): path.read_bytes() for path in Path(folder).rglob("*.py")}
        changed = {path for path, content in self._loadedFiles.items() if files.get(path) != content}
        for path in changed:
            # Python could take the old code from its cache, as it only compares the
            # size and the time in seconds.
            Path(importlib.util.cache_from_source(path)).unlink(missing_ok=True)
        if any(os.path.basename(path) != "__init__.py" for path in changed):
            # Types refer to each other, a mix of old and new ones would not work.
            self.unload(folder)
        elif changed:
            for name, module in list(sys.modules.items()):
                if getattr(module, "__file__", None) in changed:
                    del sys.modules[name]
        self._loadedFiles = files
        importlib.invalidate_caches()

    def load(self, folder, progress=lambda value: None, stopped=lambda: False, package=""):
        """Loads the types of a folder, whose modules are in the given package, if any."""
        types = LoadedTypes()
        folder = os.path.abspath(folder)
        if not os.path.isdir(folder):
            return types
        if folder not in sys.path:
            sys.path.insert(0, folder)
        self._unloadChanged(folder)

        self._total = max(1, len(self._loadedFiles))
        self._done = 0
        self._progress, self._stopped = progress, stopped
        prefix = f"{package}." if package else ""
        if package:
            if not os.path.isfile(os.path.join(folder, package, "__init__.py")):
                return types
            # Contains the types without any module
            self._loadPackage(package, folder, types)
        # Structs without any module, can only appear on root level
        # If several files define the same one, the file that was generated last counts.
        paths = {path: (path.is_file() and path.stat().st_mtime_ns, path.name)
                 for path in Path(folder, package).iterdir()}
        for path in sorted(paths, key=paths.get):
            name = path.name
            if name.endswith(".py"):
                if package:
                    continue
                self._loadGlobalTypes(Path(name).stem, folder, types)
            elif name != "__pycache__" and os.path.isfile(os.path.join(path, "__init__.py")):
                self._loadPackage(prefix + name, folder, types)
        progress(1.0)
        return types

    def _advance(self):
        self._done += 1
        self._progress(min(1.0, self._done / self._total))

    def _import(self, name, folder):
        module = importlib.import_module(name)
        if not self._isInside(module, folder):
            raise ImportError("a module of Python or CycloneDDS Insight has the same name")
        return module

    @staticmethod
    def _fail(types, message):
        logging.error(message)
        types.errors.append(message)

    def _loadGlobalTypes(self, moduleName, folder, types):
        if self._stopped():
            return
        try:
            module = self._import(moduleName, folder)
            for cls in list(vars(module).values()):
                # Skip what the generated file imports, e.g. enum.auto or IdlStruct.
                if not isinstance(cls, type) or cls.__module__ != module.__name__:
                    continue
                if not isNestedClass(cls) and issubclass(cls, cyclonedds.idl.IdlStruct):
                    types.topLevelTypes[cls.__name__] = DataModelItem(cls.__name__, [moduleName, cls.__name__])
                self._add(cls.__name__, cls, types)
        except Exception as error:
            self._fail(types, f"Failed to load generated IDL module '{moduleName}': {error}")
        self._advance()

    def _loadPackage(self, moduleName, folder, types):
        if self._stopped():
            return
        try:
            module = self._import(moduleName, folder)
        except Exception as error:
            self._fail(types, f"Failed to load generated IDL module '{moduleName}': {error}")
            return
        for typeName in getattr(module, "__all__", []):
            if self._stopped():
                return
            try:
                item = getattr(module, typeName)
                if inspect.ismodule(item):
                    self._loadPackage(item.__name__, folder, types)
                elif inspect.isclass(item):
                    typeId = typeKey(f"{moduleName}::{item.__name__}")
                    if not isNestedClass(item) and not isEnumClass(item):
                        types.topLevelTypes[typeId] = DataModelItem(typeId, [moduleName, item.__name__])
                    self._add(typeId, item, types)
                    self._advance()
                else:
                    metadata = getattr(item, "__metadata__", ())
                    if metadata and isinstance(metadata[0], cyclonedds.idl.types.typedef):
                        types.customTypes[typeKey(metadata[0].name)] = metadata[0].subtype
            except Exception as error:
                self._fail(types, f"Failed to load IDL type '{moduleName}::{typeName}': {error}")

    @staticmethod
    def _add(typeId, cls, types):
        if not isEnumClass(cls):
            types.structMembers[typeId] = getStructMembers(cls, types.structMembers)
        types.allTypes[typeId] = cls
