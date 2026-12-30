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

"""Finds the IDL files to import and the files they include."""

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

COMMENT = re.compile(r"/\*.*?\*/|//[^\n]*", re.DOTALL)
INCLUDE = re.compile(r'^[ \t]*#[ \t]*include[ \t]*(?:"([^"\n]+)"|<([^>\n]+)>)', re.MULTILINE)


@dataclass(frozen=True)
class IdlSource:
    """An IDL file to import. The root is the folder that was added, if the file comes from one."""
    path: str
    root: str = ""

    @property
    def name(self):
        return os.path.relpath(self.path, self.root) if self.root else os.path.basename(self.path)


@dataclass
class IdlUnit:
    """What idlc needs to compile one file."""
    path: str
    name: str
    include_dirs: list = field(default_factory=list)
    # Files that are not in the folder their include asks for: include -> file
    aliases: dict = field(default_factory=dict)
    missing: list = field(default_factory=list)


def is_idl_file(path):
    return path.lower().endswith(".idl")


def find_idl_files(paths, stopped=lambda: False):
    """Returns the IDL files in the given files and folders, including all subfolders."""
    sources = {}
    for path in paths:
        path = os.path.abspath(path)
        if not os.path.isdir(path):
            if is_idl_file(path):
                sources.setdefault(path, IdlSource(path))
            continue
        for folder, folders, files in os.walk(path):
            if stopped():
                return list(sources.values())
            folders[:] = sorted(name for name in folders if not name.startswith("."))
            for name in sorted(files):
                if is_idl_file(name) and not name.startswith("."):
                    file = os.path.join(folder, name)
                    sources.setdefault(file, IdlSource(file, path))
    return list(sources.values())


def read_includes(path):
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    # An include after // is not at the start of the line, only /* */ has to be removed.
    text = COMMENT.sub(lambda match: " " if match[0].startswith("/*") else match[0], text)
    return [quoted or angled for quoted, angled in INCLUDE.findall(text)]


def parts_of(include):
    """The folders and name of an include, without the leading ".."."""
    normalized = os.path.normpath(include.replace("\\", "/"))
    if os.path.isabs(normalized):
        return ()
    return tuple(part for part in Path(normalized).parts if part != os.pardir)


def common_folders(first, second):
    count = 0
    for one, other in zip(Path(first).parts, Path(second).parts):
        if one != other:
            break
        count += 1
    return count


class IncludeResolver:
    """Finds included files without include paths being set, where that is possible.

    An IDL file often includes others by a path relative to a folder that is not known
    here, e.g. "builtin_interfaces/msg/Time.idl" for ROS 2. That folder is above the
    including file, or above another file that is imported.
    """

    def __init__(self, sources, include_dirs=(), stored_dir=""):
        self.sources = sources
        self.include_dirs = [os.path.abspath(folder) for folder in include_dirs]
        # The found files have normalized paths, so that this one has to be as well.
        self.stored_dir = os.path.abspath(stored_dir) if stored_dir else ""
        self.roots = list(dict.fromkeys(source.root for source in sources if source.root))
        self._includes = {}
        self._files = {}
        self._by_name = {}
        for source in sources:
            self._add_name(source.path)
        self._stored = {}
        if self.stored_dir:
            for stored in find_idl_files([self.stored_dir]):
                self._stored.setdefault(os.path.basename(stored.path), []).append(stored.path)

    def _add_name(self, path):
        self._by_name.setdefault(os.path.basename(path), []).append(path)

    def _is_file(self, path):
        if path not in self._files:
            self._files[path] = os.path.isfile(path)
        return self._files[path]

    def includes(self, path):
        if path not in self._includes:
            try:
                self._includes[path] = read_includes(path)
            except OSError:
                # idlc reports that the file cannot be read.
                self._includes[path] = []
        return self._includes[path]

    def resolve(self, include, path):
        """Returns the file and the include folder it needs, or no folder for an alias."""
        own = os.path.dirname(path)
        above = [str(folder) for folder in Path(own).parents]
        candidates = [own, *self.include_dirs, *self.roots]
        for folder in candidates:
            file = os.path.normpath(os.path.join(folder, include))
            if self._is_file(file):
                return file, folder

        parts = parts_of(include)
        if not parts:
            return None, None
        # An include with ".." is not relative to an include folder.
        outside = os.pardir in Path(include.replace("\\", "/")).parts
        same_name = [file for file in self._by_name.get(parts[-1], ()) if file != path]
        matches = [file for file in same_name if Path(file).parts[-len(parts):] == parts]
        if matches:
            file = max(matches, key=lambda match: common_folders(match, path))
            return file, None if outside else str(Path(file).parents[len(parts) - 1])
        for folder in above + ([self.stored_dir] if self.stored_dir else []):
            file = os.path.join(folder, *parts)
            if self._is_file(file):
                return file, None if outside else folder
        # The folders of the include do not exist, e.g. because all files are in one folder.
        for files in (same_name, self._stored.get(parts[-1], [])):
            if len(files) == 1:
                return files[0], None
        return None, None

    def _stored_name(self, path, name):
        """Returns the name of the stored copy that the file replaces, or else the given name.

        A file can be selected with its folder in one import and without it in the next.
        """
        parts = Path(path).parts
        for stored in self._stored.get(os.path.basename(path), ()):
            stored = Path(stored).relative_to(self.stored_dir).parts
            if len(stored) > len(Path(name).parts) and parts[-len(stored):] == stored:
                name = os.path.join(*stored)
        return name

    def _names(self, edges):
        """Returns under which name each file is stored, so that the files still find each other."""
        names = {source.path: source.name for source in self.sources}
        if len({name.casefold() for name in names.values()}) < len(names):
            # Files with the same name from different folders, which the names have to contain then.
            try:
                common = os.path.commonpath([os.path.dirname(path) for path in names])
                names = {path: os.path.relpath(path, common) for path in names}
            except ValueError:
                # Different drives on Windows
                names = {path: os.path.join(*Path(path).parts[1:]) for path in names}
        for path, includes in edges.items():
            for include, file, folder in includes:
                if file is None:
                    continue
                parts = parts_of(include) or (os.path.basename(file),)
                if folder == os.path.dirname(path) and not os.path.isabs(include):
                    if file not in names:
                        relative = os.path.join(os.path.dirname(names[path]), include)
                        names[file] = os.path.join(*(parts_of(relative) or parts))
                elif file not in names or len(parts) > len(Path(names[file]).parts):
                    # Later imports find the file by this name.
                    names[file] = os.path.join(*parts)

        stored_files = {file for files in self._stored.values() for file in files}
        result, taken = {}, set()
        for path, name in names.items():
            if path in stored_files:
                continue
            stored = self._stored_name(path, name)
            name = name if stored.casefold() in taken else stored
            while name.casefold() in taken and len(Path(name).parts) < len(Path(path).parts) - 1:
                name = os.path.join(*Path(path).parts[-len(Path(name).parts) - 1:])
            taken.add(name.casefold())
            result[path] = name
        return result

    def units(self):
        """Returns what to compile: the sources and all files they include."""
        pending = [source.path for source in self.sources]
        edges = {}
        while pending:
            path = pending.pop(0)
            if path in edges:
                continue
            edges[path] = []
            for include in self.includes(path):
                file, folder = self.resolve(include, path)
                edges[path].append((include, file, folder))
                if file is None:
                    continue
                pending.append(file)

        names = self._names(edges)
        units = []
        for path in edges:
            # Stored files belong to an earlier import.
            if path not in names:
                continue
            unit = IdlUnit(path, names[path], list(self.include_dirs))
            seen, stack = {path}, [path]
            while stack:
                for include, file, folder in edges[stack.pop()]:
                    if file is None:
                        if include not in unit.missing:
                            unit.missing.append(include)
                        continue
                    if folder is None:
                        unit.aliases[include] = file
                    elif folder not in unit.include_dirs:
                        unit.include_dirs.append(folder)
                    if file not in seen:
                        seen.add(file)
                        stack.append(file)
            units.append(unit)
        return sorted(units, key=lambda unit: unit.name)
