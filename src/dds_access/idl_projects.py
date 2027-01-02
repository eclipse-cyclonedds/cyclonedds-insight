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

import os
import re
import shutil
import uuid
from dataclasses import dataclass, field

from PySide6.QtCore import QSettings

from dds_access.idlc import EXTENSIBILITIES, IdlcOptions, recover_folder
from module_loader import PACKAGE_PREFIX

DEFAULT_PROJECT = "Default project"
DEFAULT_ID = "default"
PROJECTS_FOLDER = "projects"

# The settings of a project are saved below idlProjects/<id of the project>.
SETTINGS_GROUP = "idlProjects"
OPTION_KEYS = {
    "extensibility": "extensibility",
    "case_sensitive": "caseSensitive",
    "nested": "onlyTopics",
    "keylist": "keylist",
    "legacy_union_ids": "legacyUnionIds",
    "defines": "defines",
    "include_dirs": "includeFolders",
    "additional": "additional",
}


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
    def id(self):
        """The name of its folder and, in the settings, of its entries. Independent of the name."""
        return os.path.basename(self.folder) if self.package else DEFAULT_ID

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
        settings = QSettings()
        settings.beginGroup(f"{SETTINGS_GROUP}/{self.id}")
        # Without settings, the project is active and has its id as name.
        self.name = settings.value("name", "", type=str).strip() or self.name
        self.active = settings.value("active", True, type=bool)
        defaults, options = IdlcOptions(), {}
        for option, key in OPTION_KEYS.items():
            default = getattr(defaults, option)
            kind = list if isinstance(default, tuple) else type(default)
            value = settings.value(f"options/{key}", kind(default), type=kind)
            options[option] = tuple(value) if kind is list else value
        if options["extensibility"] not in EXTENSIBILITIES:
            options["extensibility"] = defaults.extensibility
        self.options = IdlcOptions(**options)
        return self

    def save(self):
        """Saves the settings. Of the options, only those that are not the default."""
        settings = QSettings()
        settings.beginGroup(f"{SETTINGS_GROUP}/{self.id}")
        settings.remove("")
        if self.package or self.name != DEFAULT_PROJECT:
            settings.setValue("name", self.name)
        settings.setValue("active", self.active)
        defaults = IdlcOptions()
        for option, key in OPTION_KEYS.items():
            value = getattr(self.options, option)
            if value != getattr(defaults, option):
                settings.setValue(f"options/{key}", list(value) if isinstance(value, tuple) else value)

    def delete(self):
        """Deletes the files and settings. The folder of the default project also contains the other projects."""
        for folder in (self.idl_dir, self.py_dir):
            shutil.rmtree(folder, ignore_errors=True)
        if self.package:
            shutil.rmtree(self.folder, ignore_errors=True)
        if self.exists():
            raise OSError(f"The files of the IDL project '{self.name}' could not be deleted.")
        QSettings().remove(f"{SETTINGS_GROUP}/{self.id}")


def delete_settings():
    """Deletes the settings of all projects."""
    QSettings().remove(SETTINGS_GROUP)


def default_project(base):
    return IdlProject(DEFAULT_PROJECT, base)


def sort_projects(projects):
    """Sorts by name, the default project first."""
    return sorted(projects, key=lambda project: (bool(project.package), project.name.casefold()))


def read_projects(base):
    """Returns the projects that have files."""
    projects = [default_project(base).read()]
    root = os.path.join(base, PROJECTS_FOLDER)
    if os.path.isdir(root):
        for entry in os.listdir(root):
            folder = os.path.join(root, entry)
            if os.path.isdir(folder) and re.fullmatch(r"\w+", entry, re.ASCII):
                projects.append(IdlProject(entry, folder, PACKAGE_PREFIX + entry).read())
    return sort_projects(project for project in projects if project.exists())


def new_project(base, name):
    """Returns a project that is not saved yet, with a random id."""
    default = default_project(base)
    # If the default project was renamed, another project can have this name.
    if name.casefold() == DEFAULT_PROJECT.casefold() and not default.exists():
        return default
    entry = uuid.uuid4().hex[:8]
    return IdlProject(name, os.path.join(base, PROJECTS_FOLDER, entry), PACKAGE_PREFIX + entry)
