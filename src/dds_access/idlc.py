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
import shutil
import sys
import tempfile
from dataclasses import dataclass, field

from loguru import logger as logging
from PySide6.QtCore import QProcess

from dds_access.idl_sources import IncludeResolver, parts_of

EXTENSIBILITIES = ("final", "appendable", "mutable")
# These decide what is generated and where to, which Insight relies on.
RESERVED_ARGUMENTS = ("-l", "-o", "-b", "-p", "-E", "-S", "-h", "-v")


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
        return arguments + QProcess.splitCommand(self.additional)

    def reserved(self):
        """Returns the additional arguments that would break the import."""
        return [argument for argument in QProcess.splitCommand(self.additional)
                if argument[:2] in RESERVED_ARGUMENTS]


@dataclass
class CompileResult:
    compiled: int = 0
    cancelled: bool = False
    # Path of the file ("" for all) -> message
    errors: dict = field(default_factory=dict)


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


def module_name(path):
    """Returns the name for the generated file, which idlc takes from the IDL file."""
    stem = os.path.splitext(os.path.basename(path))[0]
    name = "".join(character if character.isalnum() or character == "_" else "_" for character in stem)
    if not name.isidentifier():
        name = "_" + name
    if keyword.iskeyword(name) or name in sys.stdlib_module_names:
        name += "_idl"
    return name


def run_idlc(command, arguments, folder, cancelled):
    process = QProcess()
    process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
    process.setWorkingDirectory(folder)
    process.start(command, arguments)
    if not process.waitForStarted():
        return process.errorString()
    while process.state() != QProcess.ProcessState.NotRunning:
        process.waitForFinished(100)
        if cancelled():
            process.kill()
            process.waitForFinished()
            raise CompileCancelled()
    output = bytes(process.readAll()).decode(errors="replace").strip()
    if process.exitStatus() == QProcess.ExitStatus.NormalExit and process.exitCode() == 0:
        logging.debug(output)
        return ""
    return output or f"idlc exited with code {process.exitCode()}"


def compile_unit(unit, options, tools, destination_py, cancelled):
    """Compiles one file and returns the message of a failure."""
    command, generator = tools
    with tempfile.TemporaryDirectory() as folder:
        folder = os.path.realpath(folder)
        path = unit.path
        include_dirs = list(unit.include_dirs)
        for include, file in unit.aliases.items():
            alias = os.path.join(folder, "include", *parts_of(include))
            os.makedirs(os.path.dirname(alias), exist_ok=True)
            shutil.copyfile(file, alias)
        if unit.aliases:
            include_dirs.append(os.path.join(folder, "include"))
        name = module_name(path)
        if name != os.path.splitext(os.path.basename(path))[0]:
            path = os.path.join(folder, name + ".idl")
            shutil.copyfile(unit.path, path)
            include_dirs.insert(0, os.path.dirname(unit.path))

        arguments = ["-l", generator, "-o", os.path.normpath(destination_py), *options.arguments()]
        for include_dir in include_dirs:
            arguments += ["-I", os.path.normpath(include_dir)]
        arguments.append(os.path.normpath(path))
        logging.debug(f"Execute: {command} {' '.join(arguments)}")
        message = run_idlc(command, arguments, destination_py, cancelled)
        return message.replace(path, unit.path)


def store_source(unit, destination_idl):
    """Keeps a copy of the file, so that later imports can include it."""
    target = os.path.join(destination_idl, unit.name)
    try:
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copyfile(unit.path, target)
    except OSError as error:
        logging.warning(f"Could not keep a copy of '{unit.path}': {error}")


def compile_idl(sources, destination_py, destination_idl, options=IdlcOptions(),
                progress=lambda value: None, cancelled=lambda: False):
    """Compiles the sources and the files they include. Failures do not stop the others."""
    result = CompileResult()
    reserved = options.reserved()
    if reserved:
        result.errors[""] = f"These idlc arguments are set by CycloneDDS Insight: {' '.join(reserved)}"
        return result
    try:
        tools = find_idlc()
        os.makedirs(destination_py, exist_ok=True)
        units = IncludeResolver(sources, options.include_dirs, destination_idl).units()
    except (OSError, ImportError, IndexError) as error:
        result.errors[""] = str(error)
        return result

    logging.info(f"Compile {len(units)} IDL file(s) ...")
    for index, unit in enumerate(units):
        progress(index / len(units))
        if cancelled():
            result.cancelled = True
            break
        try:
            message = compile_unit(unit, options, tools, destination_py, cancelled)
        except CompileCancelled:
            result.cancelled = True
            break
        except OSError as error:
            message = str(error)
        if message:
            if unit.missing:
                message = f"Included file not found: {', '.join(unit.missing)}\n{message}"
            logging.error(f"Failed to compile '{unit.path}': {message}")
            result.errors[unit.path] = message
        else:
            result.compiled += 1
            store_source(unit, destination_idl)
    logging.info(f"Compiled {result.compiled} IDL file(s), {len(result.errors)} failed.")
    return result
