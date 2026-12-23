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

import json
from types import SimpleNamespace

import pytest
from cyclonedds.core import Policy, Qos
from PySide6.QtCore import QUrl

from models.selection_details import participant_details_model
from models.selection_details.participant_details_model import ParticipantDetailsModel
from test_monitor_poller import Monitor, waitFor


def createModel(*properties):
    model = ParticipantDetailsModel()
    model.received = []
    model.failures = []
    model.monitorDataReceived.connect(model.received.append)
    model.monitorFailed.connect(lambda address, error: model.failures.append((address, error)))
    model.requestIds.add("1")
    model.receive_participant("1", SimpleNamespace(qos=Qos(*(Policy.Property(*item) for item in properties))))
    return model


def createModelFor(monitor):
    return createModel(("__DebugMonitor", "tcp/127.0.0.1:%d" % monitor.address[1]),
                       ("__ProcessName", "/opt/my app"), ("__Pid", "42"))


def test_no_monitor():
    model = createModel(("__ProcessName", "app"))
    assert not model.hasMonitor
    model.requestMonitorData()
    assert not model.monitorLoading


def test_data_is_requested_once_and_saved(tmp_path):
    monitor = Monitor("a")
    model = createModelFor(monitor)
    assert model.hasMonitor
    model.requestMonitorData()
    model.requestMonitorData() # A second click while it is loading.
    assert model.monitorLoading
    waitFor(lambda: model.received)
    assert not model.monitorLoading and model.failures == [] and len(monitor.requests) == 1
    assert model.received[0].startswith("my_app_42_") and model.received[0].endswith(".json")

    file = tmp_path / "with space.json"
    assert model.saveMonitorData(QUrl.fromLocalFile(str(file)))
    assert json.loads(file.read_text(encoding="utf-8"))["participants"][0]["guid"] == "a"
    # It can be requested again.
    model.requestMonitorData()
    waitFor(lambda: len(model.received) == 2)

    errors = []
    model.operationError.connect(errors.append)
    assert not model.saveMonitorData(QUrl.fromLocalFile(str(tmp_path / "missing" / "a.json")))
    assert len(errors) == 1


@pytest.mark.parametrize("mode, error", [("hanging", "timeout"), ("closed", "unreachable"), ("nonsense", "invalid")])
def test_failures_are_reported(monkeypatch, mode, error):
    if mode == "hanging":
        # Not for the closed port, which Windows only reports after about two seconds.
        monkeypatch.setattr(participant_details_model, "ANSWER_TIMEOUT", 0.3)
    monitor = Monitor("a", mode)
    if mode == "closed":
        monitor.server.close()
    model = createModelFor(monitor)
    model.requestMonitorData()
    waitFor(lambda: model.failures)
    assert model.failures == [("127.0.0.1:%d" % monitor.address[1], error)]
    assert model.received == [] and not model.monitorLoading
