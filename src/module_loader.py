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
import sys
from dataclasses import dataclass, field, fields, is_dataclass
from pathlib import Path

import cyclonedds
import cyclonedds.idl
from loguru import logger as logging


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
            fullCppScopeName = type_.__idl_typename__.replace(".", "::")
            members[name] = fullCppScopeName
            structMembers[fullCppScopeName] = getStructMembers(type_, structMembers)
        elif isinstance(type_, cyclonedds.idl.types.typedef):
            members[name] = type_.name
        elif isinstance(type_, cyclonedds.idl._main.IdlEnumMeta):
            members[name] = type_.__idl_typename__.replace(".", "::")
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

    def load(self, folder, progress=lambda value: None, stopped=lambda: False):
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
        # Structs without any module, can only appear on root level
        for name in sorted(os.listdir(folder)):
            path = os.path.join(folder, name)
            if name.endswith(".py"):
                self._loadGlobalTypes(Path(name).stem, folder, types)
            elif name != "__pycache__" and os.path.isfile(os.path.join(path, "__init__.py")):
                self._loadPackage(name, folder, types)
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
                    typeId = f"{moduleName}::{item.__name__}".replace(".", "::")
                    if not isNestedClass(item) and not isEnumClass(item):
                        types.topLevelTypes[typeId] = DataModelItem(typeId, [moduleName, item.__name__])
                    self._add(typeId, item, types)
                    self._advance()
                else:
                    metadata = getattr(item, "__metadata__", ())
                    if metadata and isinstance(metadata[0], cyclonedds.idl.types.typedef):
                        types.customTypes[metadata[0].name.replace(".", "::")] = metadata[0].subtype
            except Exception as error:
                self._fail(types, f"Failed to load IDL type '{moduleName}::{typeName}': {error}")

    @staticmethod
    def _add(typeId, cls, types):
        if not isEnumClass(cls):
            types.structMembers[typeId] = getStructMembers(cls, types.structMembers)
        types.allTypes[typeId] = cls
