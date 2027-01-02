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

"""Compiles IDL files to Python modules with idlc."""

import glob
import importlib
import keyword
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from loguru import logger as logging

from dds_access.idl_sources import IncludeResolver, find_idl_files
from utils.platform_utils import IS_MOBILE

if not IS_MOBILE:
    # Not available for all mobile platforms
    from PySide6.QtCore import QProcess

EXTENSIBILITIES = ("final", "appendable", "mutable")
# These decide what is generated and where to, which Insight relies on.
RESERVED_ARGUMENTS = ("-l", "-o", "-b", "-p", "-E", "-S", "-h", "-v")


def split_arguments(text):
    """Splits a text as a shell does. Nothing is compiled on mobile devices."""
    return [] if IS_MOBILE else QProcess.splitCommand(text)


@dataclass(frozen=True)
class IdlcOptions:
    """The options of idlc that the user can choose."""
    extensibility: str = "final"
    case_sensitive: bool = True
    nested: bool = False
    keylist: bool = False
    legacy_union_ids: bool = False
    defines: tuple = ()
    include_dirs: tuple = ()
    additional: str = ""

    def arguments(self):
        arguments = ["-x", self.extensibility]
        if self.case_sensitive:
            arguments += ["-f", "case-sensitive"]
        if self.nested:
            arguments += ["-n", "true"]
        if self.keylist:
            arguments += ["-f", "keylist"]
        if self.legacy_union_ids:
            arguments += ["-f", "legacy-union-member-ids"]
        for define in self.defines:
            arguments += ["-D", define]
        return arguments + split_arguments(self.additional)

    def reserved(self):
        """Returns the additional arguments that would break the import."""
        return [argument for argument in split_arguments(self.additional)
                if argument[:2] in RESERVED_ARGUMENTS]


@dataclass
class CompileResult:
    compiled: int = 0
    cancelled: bool = False
    # Path of the file ("" for all) -> message
    errors: dict = field(default_factory=dict)
    # Files of earlier imports that do not compile anymore: name -> message
    broken: dict = field(default_factory=dict)
    # Whether the types were replaced by the new ones
    applied: bool = False


class CompileCancelled(Exception):
    pass


def find_idlc():
    """Returns the paths of idlc and of its generator for Python."""
    if getattr(sys, "frozen", False):
        folder = sys._MEIPASS
        generators = sorted(glob.glob(os.path.join(folder, "_idlpy.*")))
        generator = generators[0] if generators else None
    else:
        folder = os.path.join(os.environ["CYCLONEDDS_HOME"], "bin") if "CYCLONEDDS_HOME" in os.environ else "."
        # With "-l py", idlc starts Python for every file to ask for this path, which takes
        # much longer than compiling the file.
        generator = str(importlib.import_module("cyclonedds.__idlc__").idlpy_path)
    if generator is None:
        raise FileNotFoundError("The IDL Python generator library (_idlpy) was not found.")
    return os.path.normpath(os.path.join(folder, "idlc")), os.path.normpath(generator)


def module_name(name):
    """Returns the name for the generated file, which idlc takes from the IDL file.

    It contains the folders: idlc writes all files with the same IDL module to one folder,
    where a/types.idl and b/types.idl would overwrite each other.
    """
    name = "".join(character if character.isalnum() or character == "_" else "_"
                   for character in os.path.splitext(name)[0])
    if not name.isidentifier():
        name = "_" + name
    if keyword.iskeyword(name) or name in sys.stdlib_module_names:
        name += "_idl"
    return name


def module_names(units):
    """Returns a different name for each file. a_b.idl and a/b.idl would have the same one."""
    names, taken = {}, set()
    for unit in sorted(units, key=lambda unit: unit.name):
        wanted = name = module_name(unit.name)
        number = 2
        # Not all file systems distinguish upper and lower case.
        while name.casefold() in taken:
            name = f"{wanted}_{number}"
            number += 1
        taken.add(name.casefold())
        names[unit.path] = name
    return names


def run_idlc(command, arguments, folder, cancelled):
    # Without QProcess: this runs in a thread, where Qt and Python can wait for each other forever.
    try:
        process = subprocess.Popen([command, *arguments], cwd=folder, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except OSError as error:
        return str(error)
    with process:
        while True:
            try:
                output, _ = process.communicate(timeout=0.1)
                break
            except subprocess.TimeoutExpired:
                if cancelled():
                    process.kill()
                    process.communicate()
                    raise CompileCancelled()
    output = output.decode(errors="replace").strip()
    if process.returncode == 0:
        logging.debug(output)
        return ""
    return output or f"idlc exited with code {process.returncode}"


def replace_path(message, path, replacement):
    """Replaces a path in a message of idlc, which writes it with slashes on Windows."""
    return message.replace(path, replacement).replace(path.replace("\\", "/"), replacement)


def compile_unit(unit, name, options, tools, destination_py, package, cancelled):
    """Compiles one file and returns the message of a failure."""
    command, generator = tools
    with tempfile.TemporaryDirectory() as folder:
        folder = os.path.realpath(folder)
        path = unit.path
        include_dirs = [*unit.include_dirs, *options.include_dirs]
        if unit.aliases:
            # Deep enough for includes with "..", which are relative to this folder then.
            aliases = os.path.join(folder, *["include"] * 9)
            os.makedirs(aliases)
            for include, file in unit.aliases.items():
                alias = os.path.normpath(os.path.join(aliases, include.replace("\\", "/")))
                if alias.startswith(os.path.join(folder, "")):
                    os.makedirs(os.path.dirname(alias), exist_ok=True)
                    shutil.copyfile(file, alias)
            include_dirs.append(aliases)
        if name != os.path.splitext(os.path.basename(path))[0]:
            path = os.path.join(folder, name + ".idl")
            shutil.copyfile(unit.path, path)
            include_dirs.insert(0, os.path.dirname(unit.path))

        arguments = ["-l", generator, "-o", os.path.normpath(destination_py), *options.arguments()]
        if package:
            arguments += ["-p", f"py-root-prefix={package}"]
        for include_dir in include_dirs:
            arguments += ["-I", os.path.normpath(include_dir)]
        arguments.append(os.path.normpath(path))
        logging.debug(f"Execute: {command} {' '.join(arguments)}")
        message = run_idlc(command, arguments, destination_py, cancelled)
        return replace_path(message, path, unit.path)


def replace_folder(new, target):
    """Replaces a folder. If this is interrupted, recover_folder restores the old one."""
    old = target + ".old"
    shutil.rmtree(old, ignore_errors=True)
    if os.path.isdir(target):
        os.rename(target, old)
    try:
        os.rename(new, target)
    except OSError:
        recover_folder(target)
        raise
    shutil.rmtree(old, ignore_errors=True)


def recover_folder(target):
    old = target + ".old"
    if os.path.isdir(old) and not os.path.isdir(target):
        os.rename(old, target)


def correct_package_names(package_dir, package):
    """Corrects the generated files where idlc does not handle py-root-prefix as needed.

    - Base classes from other modules have no prefix: it generates "class A(module.Base)", but
      only imports "package.module".
    - The names of typedefs have one, although they are part of the type information that other
      DDS applications receive.
    """
    for path in Path(package_dir).rglob("*.py"):
        if path.name == "__init__.py":
            continue
        original = path.read_text(encoding="utf-8")
        text = original.replace(f"types.typedef['{package}.", "types.typedef['")
        for module in set(re.findall(r"^class \w+\((?!idl\.Idl)(\w+)\.[\w.]+, typename=", text, re.MULTILINE)):
            # This form also works while the modules import each other.
            text = re.sub(rf"^import {package}\.{module}\b.*$", rf"\g<0>\nimport {package}.{module} as {module}",
                          text, count=1, flags=re.MULTILINE)
        if text != original:
            path.write_text(text, encoding="utf-8")


def compile_folder(folder, destination_py, options, tools, package, progress, cancelled):
    """Compiles all IDL files of a folder. Returns the messages of those that failed."""
    shutil.rmtree(destination_py, ignore_errors=True)
    package_dir = os.path.join(destination_py, package) if package else destination_py
    os.makedirs(package_dir)
    inside = os.path.join(folder, "")
    units = [unit for unit in IncludeResolver(find_idl_files([folder])).units() if unit.path.startswith(inside)]
    names = module_names(units)
    # If several files define the same type, the file that was imported last counts.
    units.sort(key=lambda unit: (os.stat(unit.path).st_mtime_ns, unit.name))
    messages = {}
    for index, unit in enumerate(units):
        progress(index / len(units))
        if cancelled():
            raise CompileCancelled()
        try:
            message = compile_unit(unit, names[unit.path], options, tools, package_dir, package, cancelled)
        except OSError as error:
            message = str(error)
        if message:
            if unit.missing:
                message = f"Included file not found: {', '.join(unit.missing)}\n{message}"
            messages[unit.path] = message
    if package:
        correct_package_names(package_dir, package)
    return messages


def compile_idl(sources, destination_py, destination_idl, options=IdlcOptions(),
                progress=lambda value: None, cancelled=lambda: False, package=""):
    """Adds the sources and the files they include to the stored IDL files, and compiles all of them.

    The types are generated in a new folder, which only replaces the old one at the end. So
    nothing remains of deleted types, and nothing changes if the import is cancelled. New files
    that fail are not added, and do not stop the others.
    """
    result = CompileResult()
    reserved = options.reserved()
    if reserved:
        result.errors[""] = f"These idlc arguments are set by CycloneDDS Insight: {' '.join(reserved)}"
        return result
    destination_idl, destination_py = os.path.abspath(destination_idl), os.path.abspath(destination_py)
    new_idl, new_py = destination_idl + ".new", destination_py + ".new"
    try:
        tools = find_idlc()
        units = IncludeResolver(sources, options.include_dirs, destination_idl).units()
        shutil.rmtree(new_idl, ignore_errors=True)
        if os.path.isdir(destination_idl):
            shutil.copytree(destination_idl, new_idl)
        else:
            os.makedirs(new_idl)

        # Path of the copy -> path of the file
        added = {}
        for unit in units:
            copy = os.path.join(new_idl, unit.name)
            try:
                os.makedirs(os.path.dirname(copy), exist_ok=True)
                shutil.copyfile(unit.path, copy)
                added[copy] = unit.path
            except OSError as error:
                result.errors[unit.path] = str(error)

        while added or not sources:
            logging.info(f"Compile the IDL files in '{new_idl}' ...")
            messages = compile_folder(new_idl, new_py, options, tools, package, progress, cancelled)
            failed = [copy for copy in added if copy in messages]
            for copy, message in messages.items():
                message = replace_path(message, copy, added.get(copy, copy))
                message = replace_path(message, new_idl, destination_idl)
                logging.error(f"Failed to compile '{added.get(copy, copy)}': {message}")
                if copy in added:
                    result.errors[added[copy]] = message
                else:
                    messages[copy] = message
            if not failed:
                result.broken = {os.path.relpath(copy, new_idl): message for copy, message in messages.items()}
                break
            # Without them, and with the earlier version of those that were imported before.
            for copy in failed:
                del added[copy]
                earlier = os.path.join(destination_idl, os.path.relpath(copy, new_idl))
                if os.path.isfile(earlier):
                    shutil.copy2(earlier, copy)
                else:
                    os.remove(copy)

        if not sources and result.broken:
            # Only the options were changed, but not all files compile with them.
            result.errors[""] = "\n".join(f"{name}: {message}" for name, message in result.broken.items())
            result.broken = {}
        elif added or not sources:
            replace_folder(new_idl, destination_idl)
            replace_folder(new_py, destination_py)
            result.applied = True
            result.compiled = len(added)
    except CompileCancelled:
        return CompileResult(cancelled=True)
    except (OSError, ImportError, IndexError) as error:
        logging.exception("The import failed")
        result.errors[""] = str(error)
    finally:
        for folder in (new_idl, new_py):
            shutil.rmtree(folder, ignore_errors=True)
    logging.info(f"Imported {result.compiled} IDL file(s), {len(result.errors)} failed.")
    return result
