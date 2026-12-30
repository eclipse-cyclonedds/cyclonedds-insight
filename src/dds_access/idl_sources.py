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
    """The folders and name of an include, or nothing if it leaves its folder."""
    normalized = os.path.normpath(include.replace("\\", "/"))
    if os.path.isabs(normalized) or normalized.startswith(os.pardir):
        return ()
    return Path(normalized).parts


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
        self.stored_dir = stored_dir
        self.roots = list(dict.fromkeys(source.root for source in sources if source.root))
        self._includes = {}
        self._files = {}
        self._by_name = {}
        for source in sources:
            self._add_name(source.path)
        self._stored = {}
        if stored_dir:
            for stored in find_idl_files([stored_dir]):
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
        same_name = [file for file in self._by_name.get(parts[-1], ()) if file != path]
        matches = [file for file in same_name if Path(file).parts[-len(parts):] == parts]
        if matches:
            file = max(matches, key=lambda match: common_folders(match, path))
            return file, str(Path(file).parents[len(parts) - 1])
        for folder in above + ([self.stored_dir] if self.stored_dir else []):
            file = os.path.join(folder, *parts)
            if self._is_file(file):
                return file, folder
        # The folders of the include do not exist, e.g. because all files are in one folder.
        for files in (same_name, self._stored.get(parts[-1], [])):
            if len(files) == 1:
                return files[0], None
        return None, None

    def units(self):
        """Returns what to compile: the sources and all files they include."""
        names = {source.path: source.name for source in self.sources}
        pending = [source.path for source in self.sources]
        edges = {}
        while pending:
            path = pending.pop()
            if path in edges:
                continue
            edges[path] = []
            for include in self.includes(path):
                file, folder = self.resolve(include, path)
                edges[path].append((include, file, folder))
                if file is None:
                    continue
                parts = parts_of(include)
                if parts and (len(parts) > 1 or file not in names):
                    # Later imports find the file by this name.
                    names[file] = os.path.join(*parts)
                names.setdefault(file, os.path.basename(file))
                pending.append(file)

        stored = os.path.join(self.stored_dir, "") if self.stored_dir else None
        units = []
        for path in edges:
            # Stored files belong to an earlier import, their types exist already.
            if stored and path.startswith(stored):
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
