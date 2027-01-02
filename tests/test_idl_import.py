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
import subprocess
import sys
import threading
import time

import pytest
from PySide6.QtCore import QCoreApplication, QThread, QSettings, QTimer, QUrl

from dds_access import idlc
from dds_access.idl_projects import new_project
from dds_access.idl_sources import IncludeResolver, find_idl_files, read_includes
from dds_access.idlc import IdlcOptions, compile_idl, module_name, replace_path
from models.datamodel_model.datamodel_model import DatamodelModel
from models.datamodel_model.datamodel_proxy_model import DatamodelProxyModel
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
        # Without a QEventLoop: deleting it while another thread uses Qt can block both forever.
        QCoreApplication.processEvents()
        time.sleep(0.005)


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
    handler.errors = []
    handler.operationError.connect(handler.errors.append)
    yield handler
    handler.shutdown()
    for project in handler.projects:
        handler._unload(project)
    sys.path[:] = [path for path in sys.path if not path.startswith(str(root))]


@pytest.fixture
def model(handler):
    model = IdlImportModel(handler)
    model.results = []
    model.rejections = []
    model.finished.connect(lambda failed, message: model.results.append((failed, message)))
    model.rejected.connect(model.rejections.append)
    yield model
    model.shutdown()


def import_paths(handler, *paths, options=IdlcOptions()):
    """Imports into the default project without a job."""
    result = compile_idl(find_idl_files([str(path) for path in paths]), py_dir(handler), idl_dir(handler), options)
    handler.loadModules()
    return result


def import_project(handler, name, *paths, options=IdlcOptions()):
    """Imports as the dialog does."""
    results = []
    handler.importFinished.connect(results.append)
    handler.importIdl(find_idl_files([str(path) for path in paths]), options, name)
    wait_until(lambda: results)
    handler.importFinished.disconnect(results.append)
    return results[0]


def py_dir(handler):
    return os.path.join(handler.datamodel_dir, "py")


def idl_dir(handler):
    return os.path.join(handler.datamodel_dir, "idl")


def stored(folder):
    return sorted(source.name for source in find_idl_files([str(folder)]))


def listed(model):
    """The rows of the list, with the types indented."""
    rows = []
    for row in range(model.rowCount()):
        index = model.index(row, 0)
        name = model.data(index, DatamodelModel.NameRole)
        rows.append(name if model.data(index, DatamodelModel.IsGroupRole) else "  " + name)
    return rows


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
    ("2d.idl", "_2d"), ("class.idl", "class_idl"), ("json.idl", "json_idl"), ("a/b/types.idl", "a_b_types"),
])
def test_module_names_are_valid(file, expected):
    assert module_name(file) == expected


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
    assert broken in result.errors[broken]


def test_idlc_is_stopped_or_tells_why_it_failed(tmp_path):
    def run(code, cancelled=lambda: False):
        return idlc.run_idlc(sys.executable, ["-c", code], str(tmp_path), cancelled)

    assert run("print('a warning')") == ""
    assert run("import sys; print('out'); print('err', file=sys.stderr); sys.exit(1)").split() in (["out", "err"], ["err", "out"])
    assert run("import sys; sys.exit(3)") == "idlc exited with code 3"
    assert idlc.run_idlc(str(tmp_path / "missing"), [], str(tmp_path), lambda: False)
    started = time.monotonic()
    with pytest.raises(idlc.CompileCancelled):
        run("import time; time.sleep(30)", lambda: True)
    assert time.monotonic() - started < 10


def test_paths_in_messages_are_replaced():
    copy, file = r"C:\Temp\x 1\a_b.idl", r"D:\my files\a-b.idl"
    for path in (copy, "C:/Temp/x 1/a_b.idl"):
        assert replace_path(f"{path}:1:39: syntax error", copy, file) == rf"{file}:1:39: syntax error"
    assert replace_path("/tmp/a_b.idl:1: error", "/tmp/a_b.idl", "/home/a-b.idl") == "/home/a-b.idl:1: error"


def test_one_broken_file_does_not_stop_the_others(root, handler):
    write(root, {"a.idl": "module part_a { struct A { long a } };\n", "b.idl": "module part_b { struct B { long b; }; };\n"})
    result = import_paths(handler, root)
    assert (list(result.errors), result.compiled) == ([str(root / "a.idl")], 1)
    assert list(handler.topLevelTypes) == ["part_b::B"]


def test_files_with_the_same_name_keep_all_types(root, handler):
    write(root, {"a/types.idl": "module same_t { struct A { long x; }; };\nstruct SameGlobalA { long x; };\n",
                 "b/types.idl": "module same_t { struct B { long x; }; };\nstruct SameGlobalB { long x; };\n",
                 "a_types.idl": "module same_t { struct C { long x; }; };\n"})
    expected = {"same_t::A", "same_t::B", "same_t::C", "SameGlobalA", "SameGlobalB"}

    assert import_paths(handler, root / "a", root / "b", root / "a_types.idl").errors == {}
    assert set(handler.topLevelTypes) == expected
    assert stored(idl_dir(handler)) == [os.path.join("a", "types.idl"), "a_types.idl", os.path.join("b", "types.idl")]

    # The names tell where the files come from.
    generated = sorted(os.listdir(os.path.join(py_dir(handler), "same_t")))
    assert [name for name in generated if "types" in name] == ["_a_types.py", "_a_types_2.py", "_b_types.py"]

    # Selected without the folder, it is still the same file.
    assert import_paths(handler, root / "b" / "types.idl").errors == {}
    assert set(handler.topLevelTypes) == expected
    assert len(stored(idl_dir(handler))) == 3


def test_files_with_the_same_name_include_their_neighbour(root, handler):
    files = {}
    for name, size in (("a", 2), ("b", 3)):
        files[f"{name}/consts.idl"] = f"module near_{name} {{ const long MAX = {size}; }};\n"
        files[f"{name}/user_{name}.idl"] = (f'#include "consts.idl"\nmodule near_{name} '
                                            f"{{ struct U {{ long v[MAX]; }}; }};\n")
    write(root, files)

    result = import_paths(handler, *(root / name for name in files))

    assert (result.errors, result.broken) == ({}, {})
    assert [len(handler.getInitializedDataObj(f"near_{name}::U").v) for name in "ab"] == [2, 3]


def test_the_latest_import_of_a_type_counts(root, handler):
    write(root, {"a/one.idl": "struct LatestT { long a; };\n", "b/two.idl": "struct LatestT { long b; };\n"})
    for file, member in (("a/one.idl", "a"), ("b/two.idl", "b"), ("a/one.idl", "a")):
        import_paths(handler, root / file)
        assert list(handler.structMembers["LatestT"]) == [member]


def test_stored_files_are_found_by_a_path_that_is_not_normalized(root):
    """On Windows, the data folder has slashes and backslashes."""
    write(root, {"idl/Time.idl": "", "two/Clock.idl": '#include "elsewhere/Time.idl"\n'})
    sources = find_idl_files([str(root / "two")])
    units = IncludeResolver(sources, (), str(root) + "/two/../idl").units()
    # The stored file belongs to the project already.
    assert [unit.name for unit in units] == ["Clock.idl"]


# All files of a project are compiled together

def dependent_files(tag, size):
    return {f"{tag}/consts.idl": f"module {tag}_c {{ const long MAX = {size}; }};\n",
            f"{tag}/middle.idl": f'#include "consts.idl"\nmodule {tag}_m {{ typedef long Values[{tag}_c::MAX]; }};\n',
            f"{tag}/user.idl": f'#include "middle.idl"\nmodule {tag}_u {{ struct U {{ {tag}_m::Values v; '
                               f'long w[{tag}_c::MAX]; }}; }};\n',
            f"{tag}/other.idl": f"module {tag}_o {{ struct O {{ long x; }}; }};\n"}


def sizes(handler, tag):
    sample = handler.getInitializedDataObj(f"{tag}_u::U")
    return len(sample.v), len(sample.w)


def test_files_that_include_a_changed_file_are_compiled_again(root, handler):
    write(root, dependent_files("dep", 5))
    assert import_paths(handler, root).errors == {}
    assert sizes(handler, "dep") == (5, 5)

    write(root, dependent_files("dep", 9))
    # Selected without its folder this time
    result = import_paths(handler, root / "dep" / "consts.idl")

    assert (result.errors, result.broken, result.compiled) == ({}, {}, 1)
    assert sizes(handler, "dep") == (9, 9)


def test_project_does_not_need_the_original_files(root, handler):
    write(root, {"app/a.idl": '#include "../common/b.idl"\nmodule keep_a { struct A { keep_b::B b; }; };\n',
                 "common/b.idl": "module keep_b { struct B { long x; }; };\n",
                 "z.idl": "module keep_z { struct Z { long y; }; };\n"})
    import_paths(handler, root / "app" / "a.idl")
    (root / "app" / "a.idl").unlink()
    (root / "common" / "b.idl").unlink()

    result = import_paths(handler, root / "z.idl")

    assert (result.errors, result.broken) == ({}, {})
    assert set(handler.topLevelTypes) == {"keep_a::A", "keep_b::B", "keep_z::Z"}


def test_deleted_types_disappear(root, handler):
    write(root, {"del.idl": "module del_t { struct A { long x; }; struct B { long x; }; };\n"})
    import_paths(handler, root / "del.idl")
    write(root, {"del.idl": "module del_t { struct A { long x; }; };\n"})
    import_paths(handler, root / "del.idl")
    assert set(handler.topLevelTypes) == {"del_t::A"}


def test_failed_file_keeps_its_earlier_version(root, handler):
    write(root, dependent_files("brk", 5))
    import_paths(handler, root)
    consts = root / "brk" / "consts.idl"

    write(root, {"brk/consts.idl": "module brk_c { const long MAX = ; };\n",
                 "new.idl": "module brk_n { struct N { long x; }; };\n"})
    result = import_paths(handler, consts, root / "new.idl")

    assert (list(result.errors), result.broken, result.compiled) == ([str(consts)], {}, 1)
    assert sizes(handler, "brk") == (5, 5)
    assert handler.hasType("brk_n::N")


def test_file_that_does_not_compile_anymore_is_reported(root, handler):
    write(root, dependent_files("old", 5))
    import_paths(handler, root)
    write(root, {"old/consts.idl": "module old_c { const long OTHER = 5; };\n"})

    result = import_project(handler, "Default project", root / "old" / "consts.idl")

    assert result.errors == {}
    assert set(result.broken) == {os.path.join("old", "middle.idl"), os.path.join("old", "user.idl")}
    assert not handler.hasType("old_u::U")
    # They come back when the file is corrected.
    write(root, dependent_files("old", 6))
    import_project(handler, "Default project", root / "old" / "consts.idl")
    assert sizes(handler, "old") == (6, 6)


def test_import_of_the_released_version_is_the_default_project(root, handler):
    """It stored all files in one folder and named the generated files after them."""
    write(root / "datamodel", {
        "idl/Time.idl": TIME % "rel_time", "idl/Clock.idl": CLOCK % ("rel_time", "rel_clock", "rel_time"),
        "py/rel_time/__init__.py": "from ._Time import Old\n__all__ = ['Old']\n",
        "py/rel_time/_Time.py": "from dataclasses import dataclass\nimport cyclonedds.idl as idl\n"
                                "import cyclonedds.idl.types as types\n\n@dataclass\n"
                                "class Old(idl.IdlStruct, typename='rel_time.Old'):\n    x: types.int32\n"})
    model = DatamodelModel({}, handler)
    handler.loadModules()
    assert listed(model) == ["Default project", "  rel_time::Old"]
    # Active, although that version saved no settings for it
    assert saved_settings() == {} and handler.getProject("Default project").active

    write(root, {"more.idl": "module rel_more { struct M { long x; }; };\n"})
    result = import_project(handler, "Default project", root / "more.idl")

    assert (result.errors, result.broken, handler.errors) == ({}, {}, [])
    assert set(handler.topLevelTypes) == {"rel_time::msg::Time", "rel_clock::msg::Clock", "rel_more::M"}


def test_interrupted_replacement_is_undone(root, handler):
    write(root, {"i.idl": "module intr_t { struct A { long x; }; };\n"})
    import_paths(handler, root / "i.idl")
    os.rename(py_dir(handler), py_dir(handler) + ".old")
    handler.loadModules()
    assert handler.hasType("intr_t::A")


def test_types_without_a_module_can_be_used_in_a_project(root, handler):
    write(root, {"glob/a.idl": "struct GlobBase { long b1; };\n",
                 "glob/b.idl": '#include "a.idl"\nmodule glob_t { struct A { GlobBase base; }; };\n'})
    import_project(handler, "glob", root / "glob")
    sample = handler.getInitializedDataObj("glob_t::A")
    assert type(sample).deserialize(sample.serialize()) == sample


# Projects

ROBOT = {"robot/geo/pos.idl": "module geo { enum Kind { K1, K2 }; typedef sequence<long> Longs; "
                              "struct Pos { long x1; }; union Un switch(long) { case 1: long l1; case 2: Pos p1; }; };\n"
                              "struct Base { long b1; };\n",
         "robot/car.idl": '#include "geo/pos.idl"\nmodule app { struct Car { geo::Pos where; sequence<geo::Pos> many; '
                          "geo::Pos arr[2]; geo::Longs ls; @optional geo::Pos op; geo::Kind kk; geo::Un uu; "
                          "sequence<geo::Kind> kinds; }; };\n"}


def test_types_of_a_project_work_like_those_of_the_default_one(root, handler):
    write(root, ROBOT)
    expected = {"geo::Pos", "geo::Un", "Base", "app::Car"}
    trees = {}
    descriptions = {}

    def tree(node):
        return (node.itemName, str(node.itemTypeName), node.itemRole if hasattr(node, "itemRole") else None,
                str(node.itemArrayTypeName), [tree(child) for child in node.childItems])

    for name in ("Default project", "robot"):
        assert import_project(handler, name, root / "robot").errors == {}
        assert (set(handler.topLevelTypes), handler.errors) == (expected, [])
        # What other DDS applications receive about the types
        for typeName in expected:
            description = handler.getType(typeName).__idl__
            description.fill_type_data()
            descriptions.setdefault(typeName, []).append(description._xt_bytedata)
        missing = set()
        trees[name] = tree(handler.getRootNode("app::Car", missing))
        assert missing == set()
        sample = handler.getInitializedDataObj("app::Car")
        assert type(sample).__idl_typename__ == "app.Car"
        assert type(sample).deserialize(sample.serialize()).serialize() == sample.serialize()
        payload = handler.sampleToJson("app::Car", sample)
        assert handler.sampleToJson("app::Car", handler.sampleFromJson("app::Car", payload["root"]
                                                                       if "root" in payload else payload)) == payload
        assert "idlprj_" not in str(payload)
        assert handler.removeProject(name)
        assert handler.count() == 0

    assert trees["robot"] == trees["Default project"]
    assert "idlprj_" not in str(trees)
    for first, second in descriptions.values():
        assert first == second
        assert b"idlprj_" not in b"".join(second)


def test_inheritance_across_modules_in_a_project(root, handler):
    write(root, {
        "inh/a_base.idl": "module inh_b { struct B { @key long id; }; module sub { struct S { long s1; }; }; };\n",
        "inh/b_user.idl": '#include "a_base.idl"\nmodule inh_u { struct U : inh_b::B { long u1; }; '
                          "struct V : inh_b::sub::S { long v1; }; struct W : U { long w1; }; };\n",
        # The modules use each other as base.
        "inh/c_more.idl": '#include "b_user.idl"\nmodule inh_b { struct C : inh_u::U { long c1; }; };\n'})
    expected = {"inh_u::U": ["id", "u1"], "inh_u::V": ["s1", "v1"], "inh_u::W": ["id", "u1", "w1"],
                "inh_b::C": ["id", "u1", "c1"]}
    for name in ("Default project", "inh"):
        result = import_project(handler, name, root / "inh")
        assert (result.errors, result.broken, handler.errors) == ({}, {}, [])
        assert set(handler.topLevelTypes) == {*expected, "inh_b::B", "inh_b::sub::S"}
        for typeName, members in expected.items():
            sample = handler.getInitializedDataObj(typeName)
            assert list(vars(sample)) == members
            assert type(sample).deserialize(sample.serialize()) == sample
        handler.removeProject(name)


def test_projects_can_have_the_same_modules_and_options_of_their_own(root, handler):
    write(root, {"one/x.idl": "module shared_m { struct A { long a1; }; };\n",
                 "two/x.idl": "module shared_m { struct B { long b1; }; };\n"})
    import_project(handler, "one", root / "one", options=IdlcOptions(extensibility="appendable"))
    import_project(handler, "My  second/project", root / "two")
    model = DatamodelModel({}, handler)

    assert listed(model) == ["My  second/project", "  shared_m::B", "one", "  shared_m::A"]
    assert handler.getType("shared_m::A").__idl_annotations__["extensibility"] == "appendable"
    assert handler.getType("shared_m::B").__idl_annotations__["extensibility"] == "final"
    assert sorted(os.listdir(os.path.join(handler.datamodel_dir, "projects"))) == sorted(
        project.id for project in handler.projects)

    # The same after a start
    other = DataModelHandler()
    other.datamodel_dir = handler.datamodel_dir
    assert [project.name for project in other.projects] == ["My  second/project", "one"]
    assert other.getProject("ONE").options.extensibility == "appendable"


def restarted(handler):
    """Returns a handler that reads the projects again, like after a start of the application."""
    other = DataModelHandler()
    other.datamodel_dir = handler.datamodel_dir
    other.errors = []
    other.operationError.connect(other.errors.append)
    other.loadModules()
    return other


def saved_settings():
    settings = QSettings()
    settings.beginGroup("idlProjects")
    return {key: settings.value(key) for key in settings.allKeys()}


@pytest.mark.parametrize("options", [
    IdlcOptions(),
    IdlcOptions("appendable", False, True, True, True, ("ONE",), ("/a folder, or two",), "-t"),
    IdlcOptions(defines=("A", 'B="x, y"', "C=1"), include_dirs=("/one", "C:\\two")),
])
def test_settings_of_a_project_are_kept(root, handler, options):
    write(root, {"a.idl": "module kept_t { struct A { long x; }; };\n"})
    project = new_project(handler.datamodel_dir, "My System: v1 ä")
    os.makedirs(project.idl_dir)
    project.options = options
    project.active = False
    project.save()
    QSettings().sync()

    read, = restarted(handler).projects
    assert (read.id, read.name, read.active, read.options) == (project.id, "My System: v1 ä", False, options)


def test_only_changed_options_are_saved(root, handler):
    write(root, {"a.idl": "module set_t { struct A { long x; }; };\n"})
    import_project(handler, "My System", root / "a.idl", options=IdlcOptions(extensibility="appendable"))
    id = handler.getProject("My System").id
    # Both define the type differently, so only one can be active.
    handler.setProjectActive("My System", False)
    import_project(handler, "Default project", root / "a.idl")
    assert {key: str(value).lower() for key, value in saved_settings().items()} == {
        f"{id}/name": "my system", f"{id}/active": "false",
        f"{id}/options/extensibility": "appendable", "default/active": "true"}

    # An option that is the default again is not saved anymore.
    import_project(handler, "My System", root / "a.idl")
    assert f"{id}/options/extensibility" not in saved_settings()

    handler.removeProject("My System")
    assert list(saved_settings()) == ["default/active"]
    handler.clear()
    assert saved_settings() == {}


def test_ids_do_not_depend_on_the_names(root, handler):
    write(root, {"a.idl": "module sim_t { struct A { long x; }; };\n"})
    for name in ("a b", "a-b", "Default", "???"):
        import_project(handler, name, root / "a.idl")
    removed = handler.getProject("a b").id
    handler.removeProject("a b")
    import_project(handler, "a b", root / "a.idl")
    found = [(project.name, project.id) for project in handler.projects]
    # Sorted by name
    assert [name for name, _ in found] == ["???", "a b", "a-b", "Default"]
    assert len({removed, "default", *(id for _, id in found)}) == 6

    other = restarted(handler)
    assert [(project.name, project.id) for project in other.projects] == found
    assert other.errors == [] and other.hasType("sim_t::A")


def test_project_without_settings_is_active(root, handler):
    write(root, {"a.idl": "module lost_t { struct A { long x; }; };\n"})
    import_project(handler, "My System", root / "a.idl", options=IdlcOptions(extensibility="mutable"))
    QSettings().clear()
    other = restarted(handler)
    project, = other.projects
    assert (project.name, project.active, project.options) == (project.id, True, IdlcOptions())
    assert other.hasType("lost_t::A")

    # The user can give it a name again.
    assert other.renameProject(project.id, "My System")
    assert [(project.name, project.active) for project in restarted(other).projects] == [("My System", True)]


def test_unusable_settings_are_ignored(root, handler):
    write(root, {"a.idl": "module bad_t { struct A { long x; }; };\n"})
    import_project(handler, "My System", root / "a.idl")
    id = handler.projects[0].id
    QSettings().setValue(f"idlProjects/{id}/name", " ")
    QSettings().setValue(f"idlProjects/{id}/options/extensibility", "nonsense")
    project, = restarted(handler).projects
    assert (project.name, project.options) == (id, IdlcOptions())


def test_renamed_project(root, handler):
    write(root, {"a.idl": "module ren_t { struct A { long x; }; };\n"})
    model = DatamodelModel({}, handler)
    for name in ("Default project", "a", "b"):
        import_project(handler, name, root / "a.idl")
    id = handler.getProject("a").id
    cls = handler.getType("ren_t::A")

    for name, newName in (("a", ""), ("a", " "), ("a", "B"), ("a", "default project"), ("Default project", "b"), ("?", "x")):
        assert not model.canRenameProject(name, newName)
        model.renameProject(name, newName)
    assert [project.name for project in handler.projects] == ["Default project", "a", "b"]

    # Only upper and lower case differ
    model.renameProject("a", "A")
    model.renameProject("A", " z: new ")
    assert [project.name for project in handler.projects] == ["Default project", "b", "z: new"]
    assert [row for row in listed(model) if not row.startswith(" ")] == ["Default project", "b", "z: new"]
    # Only the name changes
    assert handler.getProject("z: new").id == id and handler.getType("ren_t::A") is cls
    assert restarted(handler).getProject("z: new").id == id


def test_deactivated_project(root, handler):
    write(root, {"off/a.idl": "module off_t { struct A { long x; }; };\n"})
    import_project(handler, "off", root / "off")
    import_project(handler, "Default project", root / "off")
    model = DatamodelModel({}, handler)
    # A type that both have is listed once.
    assert listed(model) == ["Default project", "  off_t::A", "off"]

    assert handler.setProjectActive("Default project", False)
    assert listed(model) == ["Default project", "off", "  off_t::A"]
    assert handler.setProjectActive("off", False)
    assert listed(model) == ["Default project", "off"]
    assert not handler.hasType("off_t::A")
    # Existing readers and writers still find it.
    assert handler.getInitializedDataObj("off_t::A").x == 0

    handler.loadModules()
    assert listed(model) == ["Default project", "off"]
    assert handler.setProjectActive("off", True)
    wait_until(lambda: not handler.isLoading)
    assert listed(model) == ["Default project", "off", "  off_t::A"]


def test_different_types_with_the_same_name_deactivate_the_project(root, handler):
    write(root, {"v1/a.idl": "module conf_t { struct A { long x; }; struct Same { long s1; }; };\n",
                 "v2/a.idl": "module conf_t { struct A { long x; long y; }; struct Same { long s1; }; };\n"})
    import_project(handler, "v1", root / "v1")
    import_project(handler, "v2", root / "v2")

    assert not handler.getProject("v2").active
    assert len(handler.errors) == 1
    assert list(handler.structMembers["conf_t::A"]) == ["x"]

    # Possible when the other one is not active
    handler.setProjectActive("v1", False)
    handler.setProjectActive("v2", True)
    wait_until(lambda: not handler.isLoading)
    assert list(handler.structMembers["conf_t::A"]) == ["x", "y"]
    assert len(handler.errors) == 1


def test_removed_project(root, handler):
    write(root, {"rm/a.idl": "module rm_t { struct A { long x; }; };\n",
                 "keep.idl": "module rm_keep { struct K { long x; }; };\n"})
    import_project(handler, "rm", root / "rm")
    import_project(handler, "Default project", root / "keep.idl")

    assert handler.removeProject("rm")
    assert set(handler.topLevelTypes) == {"rm_keep::K"}
    assert os.listdir(os.path.join(handler.datamodel_dir, "projects")) == []

    # Another type with the same name afterwards
    write(root, {"rm/a.idl": "module rm_t { struct A { string s; }; };\n"})
    import_project(handler, "rm", root / "rm")
    assert list(handler.structMembers["rm_t::A"]) == ["s"]
    # The folder of the default project contains the others.
    assert handler.removeProject("Default project")
    assert set(handler.topLevelTypes) == {"rm_t::A"}


def test_failed_import_leaves_no_project(root, handler):
    write(root, {"bad.idl": "module nope_t { struct A { long x } };\n"})
    assert not import_project(handler, "nope", root / "bad.idl").applied
    assert handler.projects == []
    assert os.listdir(os.path.join(handler.datamodel_dir, "projects")) == []


def test_options_of_a_project_can_be_changed_without_files(root, handler, model):
    write(root, {"optp/a.idl": "module optp_t { struct A { long x; }; };\n"})
    import_project(handler, "optp", root / "optp")
    model.setCreateProject(False)
    model.setProject("optp")
    assert not model.canStart
    model.extensibility = "mutable"
    assert model.canStart
    model.start()
    wait_until(lambda: model.results)
    assert model.results == [(0, "")]
    assert handler.getType("optp_t::A").__idl_annotations__["extensibility"] == "mutable"

    # Options that do not work change nothing.
    model.setCreateProject(False)
    model.setProject("optp")
    model.additional = "-f nonsense"
    model.start()
    wait_until(lambda: len(model.results) == 2)
    assert "nonsense" in model.results[1][1]
    assert handler.getProject("optp").options == IdlcOptions(extensibility="mutable")
    assert handler.hasType("optp_t::A")


def test_finished_jobs_are_deleted_at_once(root, handler, model):
    """Deleting them later, while the next job was running, crashed now and then."""
    write(root, {"j/a.idl": "module job_t { struct A { long x; }; };\n"})
    jobs = []
    handler.importFinished.connect(lambda result: jobs.append(len(handler.findChildren(QThread))))
    import_project(handler, "j", root / "j")
    assert jobs == [0]
    model.addUrls(urls(root / "j"))
    wait_until(lambda: not model.scanning)
    assert (model.count, model.findChildren(QThread)) == (1, [])


def test_only_changed_rows_are_replaced(root, handler):
    write(root, {"r1/a.idl": "module row_a { struct A { long x; }; };\n",
                 "r2/b.idl": "module row_b { struct B { long x; }; };\n"})
    model = DatamodelModel({}, handler)
    changes = []
    model.modelReset.connect(lambda: changes.append("reset"))
    model.rowsInserted.connect(lambda parent, first, last: changes.append(("+", first, last)))
    model.rowsRemoved.connect(lambda parent, first, last: changes.append(("-", first, last)))
    import_project(handler, "r1", root / "r1")
    import_project(handler, "r2", root / "r2")
    handler.setProjectActive("r1", False)
    assert changes == [("+", 0, 1), ("+", 2, 3), ("-", 1, 1)]
    assert [model.data(model.index(row), model.CountRole) for row in (0, 1)] == [0, 1]
    assert [model.data(model.index(row), model.ActiveRole) for row in (0, 1)] == [False, True]


def test_list_is_collapsed_and_searched(root, handler):
    write(root, {"s1/a.idl": "module find_a { struct Apple { long x; }; };\n",
                 "s2/b.idl": "module find_b { struct Berry { long x; }; };\n"})
    model = DatamodelModel({}, handler)
    proxy = DatamodelProxyModel()
    proxy.setSourceModel(model)
    import_project(handler, "s1", root / "s1")
    proxy.toggleCollapsed("s1")
    import_project(handler, "s2", root / "s2")
    assert listed(proxy) == ["s1", "s2", "  find_b::Berry"]
    assert [proxy.groupRow(row) for row in range(-1, 4)] == [-1, 0, 1, 1, 1]
    assert proxy.collapsed == ["s1"]
    # The search also looks into collapsed projects.
    proxy.setFilter("APPLE")
    assert listed(proxy) == ["s1", "  find_a::Apple"]
    write(root, {"s3/c.idl": "module find_c { struct Pineapple { long x; }; };\n"})
    import_project(handler, "s3", root / "s3")
    assert listed(proxy) == ["s1", "  find_a::Apple", "s3", "  find_c::Pineapple"]
    proxy.setFilter("")
    proxy.toggleCollapsed("s1")
    assert len(listed(proxy)) == 6


def test_activated_project_stays_collapsed(root, handler):
    write(root, {"c1/a.idl": "module fold_a { struct A { long x; }; };\n",
                 "c2/b.idl": "module fold_b { struct B { long x; }; };\n"})
    model = DatamodelModel({}, handler)
    proxy = DatamodelProxyModel()
    proxy.setSourceModel(model)
    import_project(handler, "c1", root / "c1")
    import_project(handler, "c2", root / "c2")
    everything = ["c1", "  fold_a::A", "c2", "  fold_b::B"]
    assert listed(proxy) == everything

    handler.setProjectActive("c1", False)
    # A click on the deactivated project does not open it later.
    proxy.toggleCollapsed("c1")
    handler.setProjectActive("c1", True)
    wait_until(lambda: not handler.isLoading)
    assert handler.hasType("fold_a::A")
    assert listed(proxy) == ["c1", "c2", "  fold_b::B"]
    proxy.toggleCollapsed("c1")
    assert listed(proxy) == everything

    # A new project with the name of a removed one is open.
    handler.setProjectActive("c1", False)
    handler.removeProject("c1")
    assert proxy.collapsed == []
    import_project(handler, "c1", root / "c1")
    assert listed(proxy) == everything


def test_default_project_is_renamed(root, handler, model):
    write(root, {"a.idl": "module def_a { struct A { long x; }; };\n",
                 "b.idl": "module def_b { struct B { long x; }; };\n",
                 "c.idl": "module def_c { struct C { long x; }; };\n"})
    import_project(handler, "Default project", root / "a.idl")
    import_project(handler, "a", root / "b.idl")
    assert handler.renameProject("Default project", "robot")
    assert saved_settings()["default/name"] == "robot"

    # It is still the first one, the one for single files, and at the same place.
    handler = restarted(handler)
    assert [(project.name, project.id == "default") for project in handler.projects] == [("robot", True), ("a", False)]
    assert handler.hasType("def_a::A")
    model = IdlImportModel(handler)
    model.addUrls(urls(root / "c.idl"))
    assert (model.project, model.createProject) == ("robot", False)

    # Another project can have the old name without getting into its files.
    import_project(handler, "Default project", root / "c.idl")
    assert [project.name for project in handler.projects] == ["robot", "a", "Default project"]
    assert handler.getProject("Default project").id != "default"
    assert os.listdir(handler.getProject("robot").idl_dir) == ["a.idl"]

    # The original name is not saved, and without settings the project has it again.
    assert handler.removeProject("Default project")
    assert handler.renameProject("robot", "Default project")
    assert "default/name" not in saved_settings()
    assert handler.renameProject("Default project", "robot")
    QSettings().remove("idlProjects")
    assert restarted(handler).projects[0].name == "Default project"


def test_dialog_suggests_the_project(root, handler, model):
    write(root, {"arm/a.idl": "module sug_t { struct A { long x; }; };\n", "b.idl": "", "leg/c.idl": ""})
    assert (model.projects, model.project, model.createProject) == ([], "Default project", True)
    model.addUrls(urls(root / "b.idl"))
    assert model.project == "Default project"
    model.clear()
    model.addUrls(urls(root / "arm"))
    wait_until(lambda: not model.scanning)
    assert (model.project, model.createProject) == ("arm", True)
    model.extensibility = "appendable"
    model.start()
    wait_until(lambda: model.results)
    assert model.projects == ["arm"]

    # The next time, the project and its options are used again.
    model.addUrls(urls(root / "arm"))
    wait_until(lambda: not model.scanning)
    assert (model.project, model.createProject, model.extensibility) == ("arm", False, "appendable")

    # Other files get a project of their own, unless the user selected one.
    model.clear()
    model.addUrls(urls(root / "leg"))
    wait_until(lambda: not model.scanning)
    assert (model.project, model.createProject, model.extensibility) == ("leg", True, "final")
    model.setCreateProject(False)
    assert (model.project, model.extensibility) == ("arm", "appendable")


def test_new_project_needs_a_name_of_its_own(root, handler, model):
    write(root, {"v1/msgs/a.idl": "module own_t { struct A { long x; }; };\n",
                 "v2/msgs/a.idl": "module own_t { struct A { long x; long y; }; };\n"})
    import_project(handler, "msgs", root / "v1" / "msgs")
    # Without files, there is nothing to suggest.
    model.setCreateProject(True)
    assert (model.project, model.canStart) == ("", False)

    model.addUrls(urls(root / "v2" / "msgs"))
    wait_until(lambda: not model.scanning)
    assert (model.project, model.projectExists, model.canStart) == ("msgs 2", False, True)
    model.setProject("MSGS")
    assert (model.projectExists, model.canStart) == (True, False)
    model.setProject(" ")
    assert (model.project, model.projectExists, model.canStart) == ("", False, False)
    model.setProject("v2 ")
    assert (model.project, model.canStart) == ("v2", True)
    model.start()
    wait_until(lambda: model.results)
    assert model.projects == ["msgs", "v2"]


def test_failed_files_stay_in_the_new_project(root, handler, model):
    write(root, {"mix/a.idl": "module mix_t { struct A { long x; }; };\n", "mix/bad.idl": "module mix_t {\n"})
    model.addUrls(urls(root / "mix"))
    wait_until(lambda: not model.scanning)
    model.setProject("Mine")
    model.start()
    wait_until(lambda: model.results)
    assert names(model) == ["bad.idl"]
    assert (model.project, model.createProject, model.projectExists, model.canStart) == ("Mine", False, False, True)


def test_switch_between_two_versions(root, handler):
    write(root, {"v1/a.idl": "module ver_t { struct Pos { long x; }; struct A { Pos p; }; };\n",
                 "v2/a.idl": "module ver_t { struct Pos { long x; long y; }; struct A { Pos p; string name; }; };\n"})
    import_project(handler, "v1", root / "v1")
    handler.setProjectActive("v1", False)
    assert not handler.hasType("ver_t::A")
    import_project(handler, "v2", root / "v2")

    for name, members, position in (("v2", ["p", "name"], ["x", "y"]), ("v1", ["p"], ["x"]),
                                    ("v2", ["p", "name"], ["x", "y"])):
        for project in ("v1", "v2"):
            handler.setProjectActive(project, False)
        assert not handler.hasType("ver_t::A")
        handler.setProjectActive(name, True)
        wait_until(lambda: not handler.isLoading)
        # Everything uses the active version, also the types within a type.
        assert handler.hasType("ver_t::A")
        assert list(handler.getType("ver_t::A").__annotations__) == members
        assert list(handler.structMembers["ver_t::A"]) == members
        sample = handler.getInitializedDataObj("ver_t::A")
        assert list(vars(sample.p)) == position
        assert type(sample) is handler.getType("ver_t::A")
        assert type(sample).deserialize(sample.serialize()) == sample
        assert len(handler.getRootNode("ver_t::A").childItems) == len(members)
    assert handler.errors == []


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
    assert not os.path.exists(py_dir(handler))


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
    import_paths(handler, root)
    assert model.rowCount() == 3

    import_paths(handler, root, options=IdlcOptions(nested=True))

    assert listed(model) == ["Default project", "  nest_t::B"]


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
    result = compile_idl(find_idl_files([str(root)]), py_dir(handler), idl_dir(handler))
    assert result.errors == {}
    model = DatamodelModel({}, handler)
    threads, loading, inserted = [], [], []
    load = handler._loadProjects
    handler._loadProjects = lambda *arguments: threads.append(threading.current_thread()) or load(*arguments)
    handler.isLoadingSignal.connect(loading.append)
    model.rowsInserted.connect(lambda parent, first, last: inserted.append((first, last, threading.current_thread())))

    model.loadModules()

    assert (model.loading, model.rowCount()) == (True, 1)
    wait_until(lambda: not model.loading)
    assert loading == [True, False]
    assert model.progress == 1.0
    # The types are loaded by the job, but the model changes in the thread of the user interface.
    assert threads[0] is not threading.main_thread()
    assert inserted == [(1, 5, threading.main_thread())]


def test_what_needs_types_waits_for_them(root, handler):
    write(root, {"w.idl": "module bg_wait { struct A { long x; }; };\n"})
    compile_idl(find_idl_files([str(root)]), py_dir(handler), idl_dir(handler))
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


def test_cancel_during_loading_stops_the_waiting_import(root, handler, model):
    write(root, {"cq.idl": "module bg_cancel_queue { struct A { long x; }; };\n"})
    handler.startLoading()
    model.addUrls(urls(root / "cq.idl"))
    model.start()
    model.cancel()
    assert not model.importing
    wait_until(lambda: not handler.isLoading)
    assert handler.count() == 0
    assert (names(model), model.results) == (["cq.idl"], [])

    model.start()
    wait_until(lambda: model.results)
    assert handler.hasType("bg_cancel_queue::A")


def test_files_added_during_an_import_stay_in_the_list(root, handler, model):
    write(root, {"first.idl": "module add_first { struct A { long x; }; };\n",
                 "late.idl": "module add_late { struct A { long x; }; };\n"})
    model.addUrls(urls(root / "first.idl"))
    model.start()
    model.addUrls(urls(root / "late.idl"))
    wait_until(lambda: model.results)
    assert names(model) == ["late.idl"]

    model.start()
    wait_until(lambda: len(model.results) == 2)
    assert model.count == 0
    assert set(handler.topLevelTypes) == {"add_first::A", "add_late::A"}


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


def test_cancel_changes_nothing(root, handler, model, monkeypatch):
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

    assert handler.count() == 0
    assert not os.path.exists(idl_dir(handler))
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


def test_options_of_the_dialog(root, handler, model):
    assert model.optionsAreDefault
    model.extensibility = "appendable"
    model.caseSensitive = False
    model.nested = True
    model.defines = "-DA B=2"
    model.addIncludeDir(QUrl.fromLocalFile(str(root)))
    model.addIncludeDir(QUrl.fromLocalFile(str(root)))
    model.additional = "-t"

    folder = os.path.normpath(str(root))
    assert model.includeDirs == [folder]
    assert model.options() == IdlcOptions(
        "appendable", False, True, defines=("A", "B=2"), include_dirs=(folder,), additional="-t")
    assert model.command == f'idlc -x appendable -n true -D A -D B=2 -t -I "{folder}"'
    model.removeIncludeDir(0)
    assert model.includeDirs == []
    model.resetOptions()
    assert model.optionsAreDefault


def test_reserved_arguments_stop_the_import(root, model):
    write(root, {"a.idl": ""})
    model.addUrls(urls(root / "a.idl"))
    model.additional = "-o /tmp"
    assert model.reservedArguments == "-o"
    model.start()
    assert not model.importing


def test_the_model_can_be_imported_without_qprocess():
    """Qt for iOS does not have it, and main.py imports the model on every platform."""
    code = ("import sys, types\n"
            "import PySide6.QtCore as core\n"
            "class Core(types.ModuleType):\n"
            "    def __getattr__(self, name):\n"
            "        if name == 'QProcess':\n"
            "            raise AttributeError(name)\n"
            "        return getattr(core, name)\n"
            "sys.modules['PySide6.QtCore'] = Core('PySide6.QtCore')\n"
            "import utils.platform_utils as platform\n"
            "platform.IS_MOBILE = True\n"
            "from models.datamodel_model.idl_import_model import IdlImportModel\n"
            "from dds_access.idlc import IdlcOptions\n"
            "assert IdlcOptions(additional='-t').reserved() == []\n")
    source = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
    result = subprocess.run([sys.executable, "-c", code], env={**os.environ, "PYTHONPATH": source},
                            capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr
