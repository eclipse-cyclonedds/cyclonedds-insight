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

"""The IDL projects: each has its own IDL files, generated types and idlc options."""

import json
import os
import re
import shutil
from dataclasses import asdict, dataclass, field
from pathlib import Path

from loguru import logger as logging

from dds_access.idlc import IdlcOptions, recover_folder
from module_loader import PACKAGE_PREFIX

DEFAULT_PROJECT = "Default project"
SETTINGS_FILE = "project.json"
PROJECTS_FOLDER = "projects"


@dataclass
class IdlProject:
    name: str
    folder: str
    # Python package of the generated modules, so that projects can have modules with the
    # same name. The default project has none, like the types imported before projects existed.
    package: str = ""
    active: bool = True
    options: IdlcOptions = field(default_factory=IdlcOptions)

    @property
    def idl_dir(self):
        return os.path.join(self.folder, "idl")

    @property
    def py_dir(self):
        return os.path.join(self.folder, "py")

    def exists(self):
        return os.path.isdir(self.idl_dir) or os.path.isdir(self.py_dir)

    def read(self):
        for folder in (self.idl_dir, self.py_dir):
            recover_folder(folder)
        try:
            values = json.loads(Path(self.folder, SETTINGS_FILE).read_text(encoding="utf-8"))
            self.name = str(values.get("name", self.name))
            self.active = bool(values.get("active", True))
            self.options = IdlcOptions.from_dict(values.get("options", {}))
        except FileNotFoundError:
            pass
        except (OSError, ValueError, TypeError, AttributeError) as error:
            logging.warning(f"Could not read the settings of the IDL project '{self.name}': {error}")
        return self

    def save(self):
        values = {"name": self.name, "active": self.active, "options": asdict(self.options)}
        try:
            Path(self.folder, SETTINGS_FILE).write_text(json.dumps(values, indent=2), encoding="utf-8")
        except OSError as error:
            logging.warning(f"Could not save the settings of the IDL project '{self.name}': {error}")

    def delete(self):
        """Deletes the files. The folder of the default project also contains the other projects."""
        for folder in (self.idl_dir, self.py_dir):
            shutil.rmtree(folder, ignore_errors=True)
        Path(self.folder, SETTINGS_FILE).unlink(missing_ok=True)
        if self.package:
            shutil.rmtree(self.folder, ignore_errors=True)
        if self.exists():
            raise OSError(f"The files of the IDL project '{self.name}' could not be deleted.")


def default_project(base):
    return IdlProject(DEFAULT_PROJECT, base)


def read_projects(base):
    """Returns the projects that have files, the default one first."""
    default = default_project(base).read()
    default.name = DEFAULT_PROJECT
    projects = [default]
    root = os.path.join(base, PROJECTS_FOLDER)
    if os.path.isdir(root):
        for entry in sorted(os.listdir(root)):
            folder = os.path.join(root, entry)
            if os.path.isdir(folder) and re.fullmatch(r"\w+", entry, re.ASCII):
                projects.append(IdlProject(entry, folder, PACKAGE_PREFIX + entry).read())
    return [project for project in projects if project.exists()]


def new_project(base, name, projects):
    """Returns a project that is not saved yet. Its folder is also the name of a Python package."""
    if name.casefold() == DEFAULT_PROJECT.casefold():
        return default_project(base)
    wanted = re.sub(r"\W+", "_", name, flags=re.ASCII).strip("_")[:40] or "project"
    taken = {os.path.basename(project.folder).casefold() for project in projects}
    entry, number = wanted, 2
    while entry.casefold() in taken:
        entry = f"{wanted}_{number}"
        number += 1
    return IdlProject(name, os.path.join(base, PROJECTS_FOLDER, entry), PACKAGE_PREFIX + entry)
