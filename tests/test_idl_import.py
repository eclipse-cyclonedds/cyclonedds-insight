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

"""Import of IDL files and folders: found includes, idlc options, loading in the
background and the model of the import dialog."""

import os
import sys
import threading
import time

import pytest
from PySide6.QtCore import QEventLoop, QSettings, QTimer, QUrl

from dds_access import idlc
from dds_access.idl_sources import IncludeResolver, find_idl_files, read_includes
from dds_access.idlc import IdlcOptions, compile_idl, module_name
from models.datamodel_model import idl_import_model
from models.datamodel_model.datamodel_model import DatamodelModel
from models.datamodel_model.idl_import_model import IdlImportModel
from module_handler import DataModelHandler
from utils.preset_io import PresetIo

TIME = "module %s { module msg { struct Time { long sec; unsigned long nanosec; }; }; };\n"
CLOCK = '#include "%s/msg/Time.idl"\nmodule %s { module msg { struct Clock { %s::msg::Time clock; }; }; };\n'


def write(folder, files):
    for name, text in files.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def wait_until(condition, timeout=20):
    end = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < end, "timeout"
        loop = QEventLoop()
        QTimer.singleShot(5, loop.quit)
        loop.exec()


@pytest.fixture
def root(tmp_path):
    # The path has a space, like the data folder of the application.
    folder = tmp_path.resolve() / "with space"
    folder.mkdir()
    return folder


@pytest.fixture
def handler(root):
    handler = DataModelHandler()
    handler.datamodel_dir = str(root / "datamodel")
    handler.destination_folder_idl = str(root / "datamodel" / "idl")
    handler.destination_folder_py = str(root / "datamodel" / "py")
    handler.errors = []
    handler.operationError.connect(handler.errors.append)
    yield handler
    handler.shutdown()
    handler._loader.unload(handler.destination_folder_py)
    if handler.destination_folder_py in sys.path:
        sys.path.remove(handler.destination_folder_py)


@pytest.fixture
def settings(tmp_path):
    """Neither reads nor changes the settings of the user."""
    class Settings(QSettings):
        def __init__(self):
            super().__init__(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)

    original = idl_import_model.QSettings
    idl_import_model.QSettings = Settings
    yield Settings
    idl_import_model.QSettings = original


@pytest.fixture
def model(handler, settings):
    model = IdlImportModel(handler)
    model.results = []
    model.rejections = []
    model.finished.connect(lambda failed, message: model.results.append((failed, message)))
    model.rejected.connect(model.rejections.append)
    yield model
    model.shutdown()


def import_paths(handler, *paths, options=IdlcOptions()):
    result = compile_idl(find_idl_files([str(path) for path in paths]), handler.destination_folder_py,
                         handler.destination_folder_idl, options)
    handler.loadModules()
    return result


def urls(*paths):
    return [QUrl.fromLocalFile(str(path)) for path in paths]


def names(model):
    return [model.data(model.index(row), model.NameRole) for row in range(model.count)]


# Sources and includes

def test_folder_is_searched_with_its_subfolders(root):
    write(root, {"b/two.idl": "", "a.IDL": "", "a.txt": "", ".git/hidden.idl": "", "b/c/three.idl": ""})

    sources = find_idl_files([str(root), str(root / "b" / "two.idl"), str(root / "a.txt")])

    assert [source.name for source in sources] == ["a.IDL", os.path.join("b", "two.idl"),
                                                   os.path.join("b", "c", "three.idl")]


def test_commented_includes_are_ignored(root):
    write(root, {"a.idl": '#include "a//b.idl"\n // #include "no.idl"\n/* x\n#include "no2.idl"\n*/ '
                          '#include <c.idl>\n  #  include "d.idl" // d\n'})
    assert read_includes(str(root / "a.idl")) == ["a//b.idl", "c.idl", "d.idl"]


@pytest.mark.parametrize("layout, selected", [
    # The folder with all packages, or one above it
    ({"time": "{t}/msg/Time.idl", "clock": "{c}/msg/Clock.idl"}, ["."]),
    ({"time": "share/{t}/msg/Time.idl", "clock": "share/{c}/msg/Clock.idl"}, ["."]),
    # Both files, only the file that includes the other, only its folder
    ({"time": "{t}/msg/Time.idl", "clock": "{c}/msg/Clock.idl"}, ["{c}/msg/Clock.idl", "{t}/msg/Time.idl"]),
    ({"time": "{t}/msg/Time.idl", "clock": "{c}/msg/Clock.idl"}, ["{c}/msg/Clock.idl"]),
    ({"time": "{t}/msg/Time.idl", "clock": "{c}/msg/Clock.idl"}, ["{c}"]),
    # Packages in different places
    ({"time": "x/{t}/msg/Time.idl", "clock": "y/{c}/msg/Clock.idl"}, ["y/{c}/msg/Clock.idl", "x/{t}/msg/Time.idl"]),
    # Both files in one folder, without the folders of the include
    ({"time": "Time.idl", "clock": "Clock.idl"}, ["Clock.idl", "Time.idl"]),
], ids=["folder", "folder-above", "files", "one-file", "package", "different-places", "flat"])
def test_issue_23_files_with_dependencies(root, handler, request, layout, selected):
    """https://github.com/eclipse-cyclonedds/cyclonedds-insight/issues/23"""
    tag = request.node.callspec.id.replace("-", "_")
    t, c = f"time_{tag}", f"clock_{tag}"
    write(root / "src", {layout["time"].format(t=t, c=c): TIME % t, layout["clock"].format(t=t, c=c): CLOCK % (t, c, t)})

    result = import_paths(handler, *(root / "src" / path.format(t=t, c=c) for path in selected))

    assert result.errors == {}
    assert handler.errors == []
    assert set(handler.topLevelTypes) == {f"{t}::msg::Time", f"{c}::msg::Clock"}
    sample = handler.getInitializedDataObj(f"{c}::msg::Clock")
    assert sample.clock.sec == 0
    assert type(sample).deserialize(sample.serialize()) == sample


def test_files_of_an_earlier_import_can_be_included(root, handler):
    write(root / "one", {"early_time/msg/Time.idl": TIME % "early_time"})
    write(root / "two", {"Clock.idl": CLOCK % ("early_time", "late_clock", "early_time")})
    assert import_paths(handler, root / "one").errors == {}

    result = import_paths(handler, root / "two")

    assert (result.errors, result.compiled) == ({}, 1)
    assert handler.hasType("late_clock::msg::Clock")


def test_include_folder_option(root, handler):
    write(root, {"lib/deep/x_time/msg/Time.idl": TIME % "x_time",
                 "app/Clock.idl": CLOCK % ("x_time", "x_clock", "x_time")})

    failed = import_paths(handler, root / "app")
    assert "x_time/msg/Time.idl" in failed.errors[str(root / "app" / "Clock.idl")]
    assert handler.count() == 0

    options = IdlcOptions(include_dirs=(str(root / "lib" / "deep"),))
    assert import_paths(handler, root / "app", options=options).errors == {}
    assert handler.hasType("x_time::msg::Time")


def test_include_that_leaves_the_folder(root, handler):
    write(root, {"app/a.idl": '#include "../common/b.idl"\nmodule up_a { struct A { up_b::B b; }; };\n',
                 "common/b.idl": "module up_b { struct B { long x; }; };\n"})
    assert import_paths(handler, root / "app" / "a.idl").errors == {}
    assert set(handler.topLevelTypes) == {"up_a::A", "up_b::B"}


def test_includes_in_a_circle_end(root):
    write(root, {"a.idl": '#include "b.idl"\n', "b.idl": '#include "a.idl"\n'})
    units = IncludeResolver(find_idl_files([str(root / "a.idl")])).units()
    assert [unit.name for unit in units] == ["a.idl", "b.idl"]


@pytest.mark.parametrize("file, expected", [
    ("Types.idl", "Types"), ("my-types.idl", "my_types"), ("my types.v2.idl", "my_types_v2"),
    ("2d.idl", "_2d"), ("class.idl", "class_idl"), ("json.idl", "json_idl"),
])
def test_module_names_are_valid(file, expected):
    assert module_name("/folder/" + file) == expected


def test_file_names_that_python_does_not_allow(root, handler):
    write(root, {"my-types v2.idl": '#include "other.idl"\nmodule odd_name { struct S { odd_other::O o; }; };\n',
                 "other.idl": "module odd_other { struct O { long x; }; };\n",
                 "broken-file.idl": "module odd_broken { struct S { long a } };\n"})

    result = import_paths(handler, root)

    assert set(handler.topLevelTypes) == {"odd_name::S", "odd_other::O"}
    # The message names the file of the user, not the copy.
    broken = str(root / "broken-file.idl")
    assert list(result.errors) == [broken]
    assert "broken_file" not in result.errors[broken]


def test_one_broken_file_does_not_stop_the_others(root, handler):
    write(root, {"a.idl": "module part_a { struct A { long a } };\n", "b.idl": "module part_b { struct B { long b; }; };\n"})
    result = import_paths(handler, root)
    assert (list(result.errors), result.compiled) == ([str(root / "a.idl")], 1)
    assert list(handler.topLevelTypes) == ["part_b::B"]


# Options

def test_default_arguments():
    assert IdlcOptions().arguments() == ["-x", "final", "-f", "case-sensitive"]


def test_all_arguments():
    options = IdlcOptions("mutable", False, True, True, True, ("A", "B=1"), (), '-t -W "no-eof-newline"')
    assert options.arguments() == ["-x", "mutable", "-n", "true", "-f", "keylist", "-f", "legacy-union-member-ids",
                                   "-D", "A", "-D", "B=1", "-t", "-W", "no-eof-newline"]


def test_options_change_the_types(root, handler):
    write(root, {"opt.idl": "module opt_types {\nstruct A { long x; };\n@topic struct B { long y; };\n"
                            "#ifdef EXTRA\n@topic struct C { long z; };\n#endif\n};\n"})
    options = IdlcOptions(extensibility="appendable", nested=True, defines=("EXTRA",))

    assert import_paths(handler, root, options=options).errors == {}

    assert set(handler.topLevelTypes) == {"opt_types::B", "opt_types::C"}
    assert handler.getType("opt_types::B").__idl_annotations__["extensibility"] == "appendable"


@pytest.mark.parametrize("additional", ["-o /tmp", "-l c", "-t -E", "-ofolder", "-p x"])
def test_reserved_arguments_are_refused(root, handler, additional):
    write(root, {"r.idl": "module reserved_t { struct A { long x; }; };\n"})
    result = import_paths(handler, root, options=IdlcOptions(additional=additional))
    assert list(result.errors) == [""]
    assert not os.path.exists(handler.destination_folder_py)


def test_unknown_argument_is_reported(root, handler):
    write(root, {"u.idl": "module unknown_t { struct A { long x; }; };\n"})
    result = import_paths(handler, root, options=IdlcOptions(additional="-f nonsense"))
    assert "nonsense" in result.errors[str(root / "u.idl")]


# Loading

def test_importing_a_changed_file_replaces_the_type(root, handler):
    write(root, {"c.idl": "module change_t { struct A { long x; }; struct Keep { A a; }; };\n"})
    import_paths(handler, root / "c.idl")
    handler.getInitializedDataObj("change_t::Keep").serialize()

    # The same size and probably the same second, which Python's cache does not notice.
    write(root, {"c.idl": "module change_t { struct A { char x; }; struct Keep { A a; }; };\n"})
    import_paths(handler, root / "c.idl")

    assert handler.count() == 2
    assert handler.getInitializedDataObj("change_t::Keep").a.x == "\0"


def test_unchanged_types_stay_the_same(root, handler):
    """Open readers and writers use these classes."""
    write(root, {"a.idl": "module stay_t { struct A { long x; }; };\n",
                 "b.idl": "module stay_t { struct B { long x; }; module sub { struct C { long y; }; }; };\n"})
    import_paths(handler, root / "a.idl")
    before = handler.getType("stay_t::A")

    import_paths(handler, root)

    assert set(handler.topLevelTypes) == {"stay_t::A", "stay_t::B", "stay_t::sub::C"}
    assert handler.getType("stay_t::A") is before


def test_topic_that_becomes_nested_is_removed(root, handler):
    write(root, {"n.idl": "module nest_t { struct A { long x; }; @topic struct B { long y; }; };\n"})
    model = DatamodelModel({}, handler)
    resets = []
    model.modelReset.connect(lambda: resets.append(True))
    import_paths(handler, root)
    assert model.rowCount() == 2

    import_paths(handler, root, options=IdlcOptions(nested=True))

    assert [model.data(model.index(row), model.NameRole) for row in range(model.rowCount())] == ["nest_t::B"]
    assert resets == [True]


def test_clear_allows_a_different_type_with_the_same_name(root, handler):
    write(root, {"c.idl": "module clear_t { struct A { long x; }; };\n"})
    import_paths(handler, root / "c.idl")
    assert handler.clear()
    assert handler.count() == 0

    write(root, {"c.idl": "module clear_t { struct A { string s; }; };\n"})
    import_paths(handler, root / "c.idl")

    assert list(handler.structMembers["clear_t::A"]) == ["s"]


def test_name_of_an_application_module_is_reported(root, handler):
    write(root, {"u.idl": "module utils { struct A { long x; }; };\n"})
    import utils
    import_paths(handler, root)
    assert handler.count() == 0
    assert "'utils'" in handler.errors[0]
    assert sys.modules["utils"] is utils


# Background

def test_loading_runs_in_the_background(root, handler):
    write(root, {f"f{index}.idl": f"module bg_load {{ struct T{index} {{ long x; }}; }};\n" for index in range(5)})
    result = compile_idl(find_idl_files([str(root)]), handler.destination_folder_py, handler.destination_folder_idl)
    assert result.errors == {}
    model = DatamodelModel({}, handler)
    threads, loading, inserted = [], [], []
    load = handler._loader.load
    handler._loader.load = lambda *arguments: threads.append(threading.current_thread()) or load(*arguments)
    handler.isLoadingSignal.connect(loading.append)
    model.rowsInserted.connect(lambda parent, first, last: inserted.append((first, last, threading.current_thread())))

    model.loadModules()

    assert (model.loading, model.rowCount()) == (True, 0)
    wait_until(lambda: not model.loading)
    assert loading == [True, False]
    assert model.progress == 1.0
    # The types are loaded by the job, but the model changes in the thread of the user interface.
    assert threads[0] is not threading.main_thread()
    assert inserted == [(0, 4, threading.main_thread())]


def test_what_needs_types_waits_for_them(root, handler):
    write(root, {"w.idl": "module bg_wait { struct A { long x; }; };\n"})
    compile_idl(find_idl_files([str(root)]), handler.destination_folder_py, handler.destination_folder_idl)
    model = DatamodelModel({}, handler)
    created, requested, presets = [], [], []
    model.createEndpoint = lambda *arguments: created.append(arguments)
    model.requestDataType.disconnect()
    model.requestDataType.connect(lambda *arguments: requested.append(arguments))
    presetIo = PresetIo()
    presetIo.whenReady = handler.whenLoaded

    model.loadModules()
    model.handleEndpointCreation("id", 0, "topic", "bg_wait::A", None, None)
    presetIo.start("import", lambda progress, check: handler.hasType("bg_wait::A"),
                   lambda result, error: presets.append(result))
    assert created == []
    wait_until(lambda: presets)

    assert presets == [True]
    assert created[0][3] is handler.getType("bg_wait::A")
    # The type is known after loading, so it is not requested from the network.
    assert requested == []


def test_import_during_loading_is_done_afterwards(root, handler, model):
    write(root, {"q.idl": "module bg_queue { struct A { long x; }; };\n"})
    handler.startLoading()
    model.addUrls(urls(root / "q.idl"))
    model.start()
    wait_until(lambda: model.results)
    assert model.results == [(0, "")]
    assert handler.hasType("bg_queue::A")


def test_the_event_loop_runs_during_a_large_import(root, handler, model):
    write(root, {f"p{index % 10}/T{index}.idl":
                 f"module bg_large{index % 10} {{ struct T{index} {{ long x; string s; sequence<double> v; }}; }};\n"
                 for index in range(150)})
    model.addUrls(urls(root))
    wait_until(lambda: not model.scanning)
    ticks = []
    timer = QTimer()
    timer.timeout.connect(lambda: ticks.append(time.monotonic()))
    timer.start(5)

    model.start()
    wait_until(lambda: model.results, timeout=60)

    assert (model.results, handler.count()) == ([(0, "")], 150)
    longest = max(after - before for before, after in zip(ticks, ticks[1:]))
    # Generous for busy build machines, on the UI thread it was one gap for everything.
    assert longest < 0.5


def test_cancel_keeps_what_is_compiled(root, handler, model, monkeypatch):
    write(root, {f"f{index}.idl": f"module bg_cancel {{ struct T{index} {{ long x; }}; }};\n" for index in range(5)})
    compile_unit = idlc.compile_unit
    compiled = []

    def cancel_after_two(unit, *arguments):
        compiled.append(unit.name)
        message = compile_unit(unit, *arguments)
        if len(compiled) == 2:
            model.cancel()
        return message

    monkeypatch.setattr(idlc, "compile_unit", cancel_after_two)
    model.addUrls(urls(*sorted(root.glob("*.idl"))))
    model.start()
    wait_until(lambda: not model.importing)

    assert set(handler.topLevelTypes) == {"bg_cancel::T0", "bg_cancel::T1"}
    # The files stay in the list, to import them after all.
    assert model.count == 5
    assert model.results == []


def test_shutdown_during_import(root, handler, model):
    write(root, {f"f{index}.idl": f"module bg_quit {{ struct T{index} {{ long x; }}; }};\n" for index in range(100)})
    model.addUrls(urls(*root.glob("*.idl")))
    model.start()
    job = handler._job
    handler.shutdown()
    assert job.isFinished()
    handler.startLoading()
    assert not handler.isLoading


# Dialog model

def test_files_and_folders_are_listed(root, model):
    write(root, {"a.idl": "", "sub/b.idl": "", "c.txt": "", "empty/d.txt": ""})
    model.addUrls(urls(root / "a.idl", root / "c.txt"))
    assert (names(model), model.rejections) == (["a.idl"], [1])

    model.addUrls(urls(root))
    model.addUrls(urls(root / "empty"))
    assert model.scanning
    wait_until(lambda: not model.scanning)

    assert names(model) == ["a.idl", os.path.join("sub", "b.idl")]
    assert model.rejections == [1, 1]
    model.remove(0)
    assert names(model) == [os.path.join("sub", "b.idl")]
    model.clear()
    assert model.count == 0


def test_remote_urls_are_rejected(model):
    model.addUrls([QUrl("https://example.com/a.idl")])
    assert (model.count, model.rejections) == (0, [1])


def test_failed_files_stay_with_their_message(root, handler, model):
    write(root, {"good.idl": "module dlg_good { struct A { long x; }; };\n",
                 "bad.idl": '#include "missing/x.idl"\nmodule dlg_bad { struct A { long x; }; };\n'})
    model.addUrls(urls(root / "good.idl", root / "bad.idl"))
    model.start()
    assert model.importing
    wait_until(lambda: model.results)

    assert model.results == [(1, "")]
    assert names(model) == ["bad.idl"]
    assert "missing/x.idl" in model.data(model.index(0), model.ErrorRole)
    assert handler.hasType("dlg_good::A")

    write(root, {"missing/x.idl": "module dlg_x { struct X { long x; }; };\n"})
    model.start()
    wait_until(lambda: len(model.results) == 2)
    assert model.results[1] == (0, "")
    assert model.count == 0
    assert handler.hasType("dlg_bad::A")


def test_failed_include_is_added_to_the_list(root, model):
    write(root, {"a.idl": '#include "b.idl"\nmodule inc_a { struct A { long x; }; };\n', "b.idl": "module inc_b {\n"})
    model.addUrls(urls(root / "a.idl"))
    model.start()
    wait_until(lambda: model.results)
    assert names(model) == ["a.idl", "b.idl"]


def test_options_are_saved(root, handler, settings, model):
    assert model.optionsAreDefault
    model.extensibility = "appendable"
    model.caseSensitive = False
    model.nested = True
    model.defines = "-DA B=2"
    model.addIncludeDir(QUrl.fromLocalFile(str(root)))
    model.addIncludeDir(QUrl.fromLocalFile(str(root)))
    model.additional = "-t"

    other = IdlImportModel(handler)

    folder = os.path.normpath(str(root))
    assert other.includeDirs == [folder]
    assert other.options() == model.options() == IdlcOptions(
        "appendable", False, True, defines=("A", "B=2"), include_dirs=(folder,), additional="-t")
    assert other.command == f'idlc -x appendable -n true -D A -D B=2 -t -I "{folder}"'
    other.removeIncludeDir(0)
    assert other.includeDirs == []
    other.resetOptions()
    assert other.optionsAreDefault
    assert IdlImportModel(handler).optionsAreDefault


def test_reserved_arguments_stop_the_import(root, model):
    write(root, {"a.idl": ""})
    model.addUrls(urls(root / "a.idl"))
    model.additional = "-o /tmp"
    assert model.reservedArguments == "-o"
    model.start()
    assert not model.importing
