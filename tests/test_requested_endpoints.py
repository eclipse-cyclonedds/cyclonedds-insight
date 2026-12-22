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

from types import SimpleNamespace

from cyclonedds.core import Qos
from dds_access.datatypes.entity_type import EntityType
from models.datamodel_model.datamodel_model import DatamodelModel


def make_model(entity_type, requested):
    opened = []
    model = SimpleNamespace(
        pendingEndpoints={"m1": (0, "topic", "type", (Qos(), Qos(), Qos(), Qos()), entity_type)},
        _requestedEndpoints=set(requested),
        newWriterSignal=SimpleNamespace(emit=lambda *_: None),
        newReaderSignal=SimpleNamespace(emit=lambda *_: None),
        requestedEndpointCreated=SimpleNamespace(emit=opened.append),
        endpointFailed=SimpleNamespace(emit=lambda *_: None),
        operationError=SimpleNamespace(emit=lambda *_: None),
    )
    return model, opened


def test_requested_endpoints_are_announced_once_with_their_kind():
    for entity_type, is_writer in ((EntityType.READER, False), (EntityType.WRITER, True)):
        model, opened = make_model(entity_type, {"m1"})
        DatamodelModel.endpointCreated(model, "m1")
        assert opened == [is_writer]
        assert not model._requestedEndpoints


def test_restarted_and_imported_endpoints_are_not_announced():
    model, opened = make_model(EntityType.READER, set())
    DatamodelModel.endpointCreated(model, "m1")
    assert opened == []


def test_failed_endpoint_is_forgotten():
    model, opened = make_model(EntityType.READER, {"m1"})
    DatamodelModel.endpointCreationFailed(model, "m1", "failed")
    assert opened == [] and not model._requestedEndpoints
