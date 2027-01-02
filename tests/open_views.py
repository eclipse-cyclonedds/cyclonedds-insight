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

# Runs the real application and opens its views. Started by test_views.py in its
# own process, because src/main.py owns the QApplication and ends the process.

import json
import runpy
import sys
import traceback
from pathlib import Path
from threading import Event
from types import SimpleNamespace

SRC = Path(__file__).resolve().parent.parent / "src"
resources, work, report = sys.argv[1:4]
sys.argv = ["main.py", "--loglevel=WARNING"]
# The resources built by the test win over a possibly outdated src/qrc_file.py.
sys.path[0:1] = [resources, str(SRC)]

from PySide6 import QtQml
from PySide6.QtCore import (QDirIterator, QEventLoop, QMetaObject, QMimeData, QObject, QPoint, QPointF, QSettings,
                            QStandardPaths, Qt, QTimer, QtMsgType, QUrl, Q_ARG, Slot)
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QStandardItem, QStandardItemModel
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from cyclonedds.core import Policy, Qos
from cyclonedds.util import duration

import utils.logger_config as logger_config
from dds_access.datatypes.entity_type import EntityType
from dds_access.dds_data import DataEndpoint
from dds_access.idl_sources import find_idl_files
from dds_access.idlc import IdlcOptions
from models.statistics_model import VALUE_UNITS, StatisticsModel

# Neither read nor change the settings and files of the user.
QStandardPaths.setTestModeEnabled(True)
QSettings.setDefaultFormat(QSettings.IniFormat)
QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, work)

KEY = "01100000-0000-0000-0000-000000000000"
SUMMARY = {"name": "host", "applications": [], "addresses": [], "participants": 0}
result = {"files": 0, "opened": [], "problems": []}
step = "start"
engines = []


def problem(text):
    result["problems"].append(f"{step}: {text}")


# Deleting them while another thread uses Qt can block both threads forever.
event_loops = []


def wait(ms):
    loop = QEventLoop()
    event_loops.append(loop)
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


class LoggerConfig(logger_config.LoggerConfig):
    def qt_message_handler(self, mode, context, message):
        # Problems in QML carry the place in the file, those of Qt itself do not.
        if mode not in (QtMsgType.QtDebugMsg, QtMsgType.QtInfoMsg) and "src/views/" in message:
            problem(message)
        super().qt_message_handler(mode, context, message)


class Engine(QtQml.QQmlApplicationEngine):
    def load(self, url):
        engines.append(self)
        super().load(url)
        QTimer.singleShot(0, run)


logger_config.LoggerConfig = LoggerConfig
QtQml.QQmlApplicationEngine = Engine


def call(target, function, *arguments):
    if not QMetaObject.invokeMethod(target, function, *[Q_ARG("QVariant", value) for value in arguments]):
        problem(f"{function} is missing")
    wait(150)


def draw_lines(window):
    # Topics can have the names of what every JavaScript object has.
    names = ["constructor", "toString", "Square"]
    model = window.findChild(StatisticsModel)
    unit = next(iter(VALUE_UNITS))
    # The charts come from a Repeater, findChild() does not find those.
    items = [window.contentItem()]
    for item in items:
        items += item.childItems()
    chart = next(item for item in items if item.objectName() == "statisticsChart-" + unit)
    model._onData((model.aggregateBy, {unit: {name: 1 for name in names}}))
    # The view shows the charts with the first data, and draws them when they are visible.
    drawn = 0
    for _ in range(50):
        wait(100)
        drawn = chart.property("lineSeriesDict").property("size").toInt()
        if drawn == len(names):
            break
    if drawn != len(names):
        problem(f"{drawn} of {len(names)} lines are drawn")


class QosRecorder(QObject):
    """Takes the place of the model, to see what the dialog submits."""

    @Slot(int, str, str, int, QObject)
    def setQosSelection(self, domain_id, topic_name, topic_type, entity_type, qos_model):
        self.endpoint = (domain_id, topic_name, topic_type, entity_type)
        _, self.topic_qos, _, self.endpoint_qos = qos_model.toQos()


def expect(what, actual, expected):
    if actual != expected:
        problem(f"{what} is {actual} instead of {expected}")


def child_item(item, name):
    items = [item]
    for item in items:
        if item.objectName() == name:
            return item
        items += item.childItems()
    raise LookupError(name)


def submit_qos(window):
    dialog = window.findChild(QObject, "createEndpointDialog")
    model, recorder = dialog.property("model"), QosRecorder()
    dialog.setProperty("model", recorder)

    def submit():
        call(dialog, "open")
        call(dialog.findChild(QObject, "createEndpointButton"), "clicked")

    for entity_type in (3, 4):
        call(dialog, "setType", "Module::Type", entity_type)
        submit()
        expect("the endpoint", recorder.endpoint, (0, "Module_Type", "Module::Type", entity_type))
        expect("the reliability", recorder.endpoint_qos[Policy.Reliability], Policy.Reliability.BestEffort)
        expect("changed", dialog.property("changed"), False)

    # Only the policy of the endpoint changes, not the one of the topic with the same name.
    reliability = child_item(child_item(dialog.property("contentItem"), "qosReliability"), "qosChoiceBox")
    QMetaObject.invokeMethod(reliability, "activated", Q_ARG(int, 1))
    expect("changed", dialog.property("changed"), True)
    expect("the shown reliability", reliability.property("currentText"), "Reliable")
    submit()
    expect("the reliability", recorder.endpoint_qos[Policy.Reliability], Policy.Reliability.Reliable(100_000_000))
    expect("the reliability of the topic", recorder.topic_qos[Policy.Reliability], Policy.Reliability.BestEffort)
    # Typing changes the value of the field, but does not emit valueModified.
    latency = child_item(child_item(dialog.property("contentItem"), "qosLatencyBudget"), "qosSpinBox")
    latency.setProperty("value", 25)
    submit()
    expect("the typed latency", recorder.endpoint_qos[Policy.LatencyBudget], Policy.LatencyBudget(25 * 10**9))
    properties = child_item(dialog.property("contentItem"), "qosProperties")
    for row, name in enumerate(("a", "b")):
        call(child_item(properties, "qosAddButton"), "clicked")
        call(properties, "change", row, "propertyKey", name)
        call(properties, "change", row, "propertyValue", "value")
    submit()
    for name in ("a", "b"):
        expect("the property", recorder.endpoint_qos[Policy.Property(name, "")], Policy.Property(name, "value"))
    call(dialog.findChild(QObject, "qosModel"), "reset")
    expect("changed after the reset", dialog.property("changed"), False)
    expect("the shown reliability after the reset", reliability.property("currentText"), "BestEffort")

    # A copied QoS is shown, is submitted and does not stay for the next endpoint.
    writers, readers = QObject(), QObject()
    readers.endpoints = {}
    deadline = Policy.Deadline(1_500_000)
    writers.endpoints = {"key": DataEndpoint(SimpleNamespace(key="key", qos=Qos(deadline)), EntityType.WRITER)}
    call(dialog, "setQosSources", writers, readers, "")
    source_box = child_item(dialog.property("contentItem"), "qosSourceBox")

    def select_source(index):
        source_box.setProperty("currentIndex", index)
        QMetaObject.invokeMethod(source_box, "activated", Q_ARG(int, index))
        wait(150)

    expect("changed before a source is selected", dialog.property("changed"), False)
    expect("the source before one is selected", source_box.property("currentIndex"), 0)
    select_source(1)
    expect("the source", "key" in child_item(dialog.property("contentItem"), "qosSourceLabel").property("text"), True)
    submit()
    expect("the copied deadline", recorder.endpoint_qos[Policy.Deadline], deadline)
    field = child_item(dialog.property("contentItem"), "qosDeadline")
    number, unit = child_item(field, "qosSpinBox"), child_item(field, "qosUnitBox")
    expect("the copied number", (number.property("value"), unit.property("currentText")), (1500, "µs"))
    QMetaObject.invokeMethod(unit, "activated", Q_ARG(int, 0))
    number.setProperty("value", 5)
    submit()
    expect("the deadline in seconds", recorder.endpoint_qos[Policy.Deadline], Policy.Deadline(5 * 10**9))
    call(dialog.findChild(QObject, "qosModel"), "reset")
    expect("the source after the reset", source_box.property("currentIndex"), 0)
    expect("the number after the reset", (number.property("value"), unit.property("currentText")), (2, "s"))
    select_source(1)
    select_source(0)
    submit()
    expect("the default deadline", recorder.endpoint_qos[Policy.Deadline], Policy.Deadline(duration(infinite=True)))
    call(dialog, "setQosSources", writers, readers, "key")
    submit()
    expect("the deadline of the clicked endpoint", recorder.endpoint_qos[Policy.Deadline], deadline)
    expect("the source of the clicked endpoint", source_box.property("currentIndex"), 1)
    # The dialog starts with the first type, also if the user selected another one last time.
    type_box = child_item(dialog.property("contentItem"), "typeComboBox")
    for _ in range(2):
        call(dialog, "setTypes", 0, "topic", ["A", "B"], 4)
        expect("the type", (type_box.property("currentText"), dialog.property("topicType")), ("A", "A"))
        type_box.setProperty("currentIndex", 1)
        expect("the selected type", dialog.property("topicType"), "B")
    call(dialog, "setType", "Module::Type", 4)
    expect("changed for the next endpoint", dialog.property("changed"), False)
    dialog.setProperty("model", model)


def search_log(window):
    view = child_item(window.contentItem(), "logView")
    text = child_item(view, "logTextArea")
    call(view, "logClear")
    for line in ("First alpha", "beta", "Second alpha"):
        call(view, "addLog", line)
    call(view, "search", "ALPHA")
    expect("the found lines", text.property("text"), "First alpha\nSecond alpha")
    call(view, "addLog", "gamma")
    call(view, "addLog", "Third alpha")
    expect("the lines during a search", text.property("text"), "First alpha\nSecond alpha\nThird alpha")
    call(view, "search", "nothing")
    expect("the hint without matches", child_item(view, "logHint").property("visible"), True)
    call(view, "search", "")
    expect("all lines", text.property("text"), "First alpha\nbeta\nSecond alpha\ngamma\nThird alpha")
    # Old output is removed from both texts, so that a search finds what is shown.
    call(view, "addLog", "x" * int(view.property("maxLength")))
    expect("the kept lines", text.property("text"), view.property("logText"))
    expect("removed", text.property("text").startswith("Previous output was removed."), True)
    call(view, "logClear")
    expect("the hint without messages", child_item(view, "logHint").property("visible"), True)


def show_rows(window, list_name, **values):
    """Shows a row in a list whose model is empty without other DDS applications."""
    view = child_item(window.contentItem(), list_name)
    before = view.property("model")
    model = QStandardItemModel(view)
    model.setItemRoleNames({256 + index: role.encode() for index, role in enumerate(values)})
    item = QStandardItem()
    for index, value in enumerate(values.values()):
        item.setData(value, 256 + index)
    model.appendRow(item)
    view.setProperty("model", model)
    wait(150)
    expect(f"the number of rows in {list_name}", view.property("count"), 1)
    return lambda: view.setProperty("model", before)


def move_handle(window):
    """The cursor of the line between two panes, also beside it and beyond the smallest size of a pane."""
    handle = child_item(window.contentItem(), "sidebarResizeHandle")
    button, keys = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
    start = handle.mapToScene(QPointF(handle.width() / 2, handle.height() + 2)).toPoint()

    def expect_cursor(text, position, shape):
        QTest.mouseMove(window, position)
        wait(50)
        expect(text, window.cursor().shape(), shape)

    expect_cursor("the cursor away from the line", start - QPoint(0, 40), Qt.CursorShape.ArrowCursor)
    expect_cursor("the cursor beside the line", start, Qt.CursorShape.SplitVCursor)
    QTest.mousePress(window, button, keys, start)
    for y in (start.y() - 50, 5, window.height() - 5):
        expect_cursor(f"the cursor of the moved line at {y}", QPoint(start.x(), y), Qt.CursorShape.SplitVCursor)
    QTest.mouseMove(window, start)
    QTest.mouseRelease(window, button, keys, start)
    expect_cursor("the cursor after moving the line", start - QPoint(0, 40), Qt.CursorShape.ArrowCursor)


def browse_types(window, types):
    """Goes through the data model with the mouse and the arrow keys."""
    def expect_row(text, name, count):
        expect(f"the row after {text}", types.property("currentItem").property("name"), name)
        expect(f"the rows after {text}", types.property("count"), count)

    def press(key, name, count):
        QTest.keyClick(window, key)
        wait(50)
        expect_row(key.name, name, count)

    count = types.property("count")
    first = next(item for item in types.property("contentItem").childItems() if item.property("index") == 0)
    QTest.mouseClick(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                     first.mapToScene(QPointF(60, first.height() / 2)).toPoint())
    wait(50)
    # The click has collapsed the project with its only type.
    expect_row("a click", "Default project", count - 1)
    press(Qt.Key.Key_Right, "Default project", count)
    press(Qt.Key.Key_Right, "views::Other", count)
    press(Qt.Key.Key_Down, "idl files", count)
    press(Qt.Key.Key_Up, "views::Other", count)
    press(Qt.Key.Key_Left, "Default project", count)
    press(Qt.Key.Key_Left, "Default project", count - 1)
    press(Qt.Key.Key_Left, "Default project", count - 1)
    press(Qt.Key.Key_Return, "Default project", count)


def wait_for_dialog(dialog):
    """It is open after its animation, which not all styles have."""
    for _ in range(50):
        if dialog.property("opened"):
            break
        wait(50)


def import_idl(window):
    """Drops a folder on the window and imports it, first with an error in a file."""
    step_folder = Path(work) / "idl files"
    (step_folder / "sub").mkdir(parents=True)
    good, bad = step_folder / "good.idl", step_folder / "sub" / "bad.idl"
    good.write_text("module views { struct Good { long x; }; };\n")
    bad.write_text("module views { struct Bad { long x } };\n")

    dialog = window.findChild(QObject, "idlImportDialog")
    content = dialog.property("contentItem")
    types = child_item(window.contentItem(), "dataModelList")
    call(child_item(window.contentItem(), "importDataTypesButton"), "clicked")
    wait_for_dialog(dialog)
    expect("the dialog", dialog.property("opened"), True)
    expect("the import button", child_item(content, "startIdlImport").property("enabled"), False)
    call(dialog, "close")

    data = QMimeData()
    data.setUrls([QUrl.fromLocalFile(str(step_folder))])
    position = QPoint(window.width() // 2, window.height() // 2)
    actions, buttons, keys = Qt.DropAction.CopyAction, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
    QApplication.sendEvent(window, QDragEnterEvent(position, actions, data, buttons, keys))
    QApplication.sendEvent(window, QDropEvent(position.toPointF(), actions, data, buttons, keys))
    wait_for_dialog(dialog)
    wait(300)
    files = child_item(content, "idlFileList")
    expect("the dialog after the drop", dialog.property("opened"), True)
    expect("the dropped files", files.property("count"), 2)
    project = child_item(content, "idlProjectName")
    expect("the field for a new project", project.property("visible"), True)
    expect("the project named after the folder", project.property("text"), "idl files")
    expect("the choice without a project", child_item(content, "idlProjectMode").property("visible"), False)

    call(child_item(content, "idlOptionsHeader"), "toggle")
    height = window.height()
    window.setHeight(480)
    wait(300)
    options = child_item(content, "idlOptions")
    bottom = options.mapToItem(content, QPointF(0, options.height())).y()
    button = child_item(content, "startIdlImport")
    top = button.mapToItem(content, QPointF(0, 0)).y()
    expect("the options above the buttons in a small window", bottom <= top <= content.height() - button.height(), True)
    window.setHeight(height)
    QMetaObject.invokeMethod(child_item(content, "idlExtensibility"), "activated", Q_ARG(int, 1))
    additional = child_item(content, "idlAdditional")
    additional.setProperty("text", "-o /tmp")
    QMetaObject.invokeMethod(additional, "textEdited")
    expect("the reserved arguments", child_item(content, "idlReserved").property("visible"), True)
    expect("the button with them", child_item(content, "startIdlImport").property("enabled"), False)
    additional.setProperty("text", "-t")
    QMetaObject.invokeMethod(additional, "textEdited")
    expect("the command", child_item(content, "idlCommand").property("text"),
           "idlc -x appendable -f case-sensitive -t")

    call(child_item(content, "startIdlImport"), "clicked")
    for _ in range(50):
        if files.property("count") == 1:
            break
        wait(100)
    expect("the dialog with a failed file", dialog.property("opened"), True)
    expect("the failed files", files.property("count"), 1)
    expect("the message", child_item(content, "idlImportMessage").property("visible"), True)
    # The project and its type
    expect("the imported types", types.property("count"), 2)

    bad.write_text("module views { struct Bad { long x; }; };\n")
    late = step_folder / "late.idl"
    late.write_text("module views { struct Late { long x; }; };\n")
    # Without waiting, as this import is done quickly.
    QMetaObject.invokeMethod(child_item(content, "startIdlImport"), "clicked")
    expect("the running import", child_item(content, "startIdlImport").property("visible"), False)
    call(dialog, "addUrls", [QUrl.fromLocalFile(str(late))])
    for _ in range(50):
        if files.property("count") == 1:
            break
        wait(100)
    wait(300)
    expect("the dialog with a file added during the import", dialog.property("opened"), True)
    expect("the file added during the import", files.property("count"), 1)
    expect("the project of the added file", child_item(content, "idlProject").property("currentText"), "idl files")
    expect("the choice of an existing project", child_item(content, "idlProjectMode").property("currentIndex"), 1)
    expect("the hidden name", project.property("visible"), False)
    call(child_item(content, "startIdlImport"), "clicked")
    for _ in range(50):
        if not dialog.property("opened"):
            break
        wait(100)
    expect("the dialog after the import", dialog.property("opened"), False)
    expect("all imported types", types.property("count"), 4)
    call(child_item(types, "toggleProject"), "clicked")
    wait(200)
    expect("the deactivated project", types.property("count"), 1)
    handler = types.property("model").sourceModel().dataModelHandler
    QMetaObject.invokeMethod(child_item(types, "toggleProject"), "clicked")
    # The list would flicker if it showed every short loading.
    expect("loading", handler.isLoading, True)
    expect("the progress of a short loading", child_item(window.contentItem(), "dataModelLoading").isVisible(), False)
    expect("the switch during a short loading", child_item(types, "toggleProject").property("enabled"), True)
    for _ in range(50):
        if not handler.isLoading:
            break
        wait(100)
    wait(100)
    expect("the activated project, which stays collapsed", types.property("count"), 1)
    types.property("model").toggleCollapsed("idl files")
    wait(100)
    expect("the opened project", types.property("count"), 4)
    progress, switch = child_item(window.contentItem(), "dataModelLoading"), child_item(types, "toggleProject")
    for _ in range(2):
        release = Event()
        handler._start(lambda job: (None, [] if release.wait(10) else []))
        wait(600)
        expect("the progress of a long loading", (progress.isVisible(), switch.property("enabled")), (True, False))
        release.set()
        for _ in range(50):
            if not handler.isLoading:
                break
            wait(100)
        wait(100)
        expect("the progress after a long loading", (progress.isVisible(), switch.property("enabled")), (False, True))
    other = Path(work) / "other.idl"
    other.write_text("module views { struct Other { long x; }; };\n")
    handler.importIdl(find_idl_files([str(other)]), IdlcOptions(), "Default project")
    for _ in range(50):
        if not handler.isLoading:
            break
        wait(100)
    expect("both projects", [project.name for project in handler.projects], ["Default project", "idl files"])
    browse_types(window, types)
    popup = window.findChild(QObject, "renameProjectPopup")
    call(popup, "openProject", "idl files")
    wait(100)
    field, button = (popup.findChild(QObject, name) for name in ("renameProjectName", "renameProjectButton"))
    field.setProperty("text", "Default project")
    expect("the button for a name that is taken", button.property("enabled"), False)
    field.setProperty("text", "My System")
    expect("the button for a new name", button.property("enabled"), True)
    call(button, "clicked")
    wait(200)
    expect("the closed popup", popup.property("opened"), False)
    rows = [item.property("name") for item in types.property("contentItem").childItems() if item.property("isProject")]
    expect("the renamed project", "My System" in rows and "idl files" not in rows, True)
    call(child_item(content, "resetIdlOptions"), "clicked")
    expect("the command after the reset", child_item(content, "idlCommand").property("text"),
           "idlc -x final -f case-sensitive")


def open_views():
    global step
    engine = engines[0]

    step = "compile"
    files = QDirIterator(":/src/views", ["*.qml"], flags=QDirIterator.IteratorFlag.Subdirectories)
    while files.hasNext():
        component = QtQml.QQmlComponent(engine, QUrl("qrc" + files.next()))
        result["files"] += 1
        if component.isError():
            problem(component.errorString())

    window = engine.rootObjects()[0]
    pages = ["openShapesDemo", "openConfigEditor", "openLogs", "openSettings", "openAbout", "openHome"]
    for page in pages:
        step = page
        call(window, page)
        if page == "openLogs":
            search_log(window)
        if page == "openShapesDemo":
            show_rows(window, "manageList", name="Square", qos="Qos()")()
        result["opened"].append(page)

    overview = window.findChild(object, "overview")
    for tab in range(5):
        step = f"tab {tab}"
        call(overview, "showTab", tab)
        result["opened"].append(step)
    step = "tester hint"
    call(overview, "showTab", 3)
    expect("the hint without presets", child_item(window.contentItem(), "testerHint").property("visible"), True)
    step = "data types"
    show_rows(window, "dataModelList", name="Module::Type", isGroup=False, project="", active=True, typeCount=0)()
    result["opened"].append(step)
    step = "resize handle"
    move_handle(window)
    result["opened"].append(step)
    step = "import idl"
    import_idl(window)
    result["opened"].append(step)
    step = "chart lines"
    call(overview, "showTab", 2)
    draw_lines(window)
    result["opened"].append(step)
    call(overview, "showTab", 0)

    details = [
        ("showDomainView", 0),
        ("showHostView", 0, SUMMARY),
        ("showProcessView", 0, SUMMARY),
        ("showParticipantView", 0, KEY, "Vendor"),
        ("showEndpointView", 0, KEY, "Topic", True),
        ("showTopicEndpointView", 0, "Topic"),
        # Opens the dialog with the quality of service.
        ("createEndpointForTopic", 0, "Topic", 3),
    ]
    for function, *arguments in details:
        step = function
        call(overview, function, *arguments)
        if overview.property("childView") is None:
            problem("the view was not created")
        result["opened"].append(function)

    step = "submit qos"
    submit_qos(window)
    result["opened"].append(step)

    step = "openProblems"
    call(window, "openProblems")
    result["opened"].append(step)


def run():
    global step
    try:
        open_views()
    except Exception as error:
        problem(repr(error))
        traceback.print_exc()
    step = "quit"
    # The report comes first, so that it exists even if quitting fails.
    Path(report).write_text(json.dumps(result), encoding="utf-8")
    QApplication.quit()


runpy.run_path(str(SRC / "main.py"), run_name="__main__")
