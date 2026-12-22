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

"""An endpoint model tells when every endpoint of its request has arrived.

The topic context menu waits for this before it opens the create endpoint
dialog, so the dialog is offered every type of the topic.
"""

import os
import socket
import unittest
from types import SimpleNamespace
from unittest import mock

from PySide6.QtCore import QCoreApplication, QObject, Signal

from dds_access import dds_data
from dds_access.dds_data import DataEndpoint
from dds_access.datatypes.entity_type import EntityType
from models import endpoint_model


def _real_dds_data_class():
    # DdsData is wrapped by the singleton decorator; use the class itself so
    # the test does not start the builtin receiver thread.
    return next(cell.cell_contents for cell in dds_data.DdsData.__closure__
                if isinstance(cell.cell_contents, type))


class FakeDdsData(QObject):
    new_endpoint_signal = Signal(str, int, DataEndpoint)
    endpoints_request_done_signal = Signal(str)
    removed_endpoint_signal = Signal(int, str)
    no_more_mismatch_in_topic_signal = Signal(int, str)
    publish_mismatch_signal = Signal(int, str, list)

    requestEndpointsSlot = _real_dds_data_class().requestEndpointsSlot

    def __init__(self, domains):
        super().__init__()
        self.the_domains = domains


def domain_with_endpoints(*type_names):
    endpoints = {}
    for i, type_name in enumerate(type_names):
        endpoint = SimpleNamespace(key=f"key-{i}", topic_name="Square",
                                   type_name=type_name, qos={})
        endpoints[f"key-{i}"] = DataEndpoint(endpoint, EntityType.WRITER)
    return SimpleNamespace(getEndpoints=lambda topic, entity_type: endpoints)


def deliver_queued_signals():
    # The request and each answer are queued signals: one round each.
    for _ in range(3):
        QCoreApplication.processEvents()


class EndpointModelLoadedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QCoreApplication.instance() or QCoreApplication([])

    def create_model(self, domains):
        fake = FakeDdsData(domains)
        with mock.patch.object(endpoint_model.dds_data, "DdsData", return_value=fake):
            model = endpoint_model.EndpointModel()
        loaded = []
        model.endpointsLoadedSignal.connect(lambda: loaded.append(model.getAllTopicTypes()))
        return model, loaded

    def test_loaded_after_all_endpoints_arrived(self):
        model, loaded = self.create_model({0: domain_with_endpoints("ShapeType", "OtherType")})

        model.setDomainId(0, "Square", EntityType.WRITER.value)
        self.assertFalse(model.isEndpointsLoaded())

        deliver_queued_signals()

        self.assertTrue(model.isEndpointsLoaded())
        self.assertEqual(len(loaded), 1)
        self.assertEqual(sorted(loaded[0]), ["OtherType", "ShapeType"])

    def test_loaded_without_endpoints_or_domain(self):
        model, loaded = self.create_model({})

        model.setDomainId(7, "Square", EntityType.READER.value)
        deliver_queued_signals()

        self.assertTrue(model.isEndpointsLoaded())
        self.assertEqual(loaded, [[]])

    def test_new_request_resets_loaded(self):
        model, loaded = self.create_model({0: domain_with_endpoints("ShapeType")})

        model.setDomainId(0, "Square", EntityType.WRITER.value)
        deliver_queued_signals()
        model.setDomainId(0, "Circle", EntityType.WRITER.value)

        self.assertFalse(model.isEndpointsLoaded())

    def test_done_signal_of_old_request_is_ignored(self):
        model, loaded = self.create_model({0: domain_with_endpoints("ShapeType")})

        model.setDomainId(0, "Square", EntityType.WRITER.value)
        model.endpoints_request_done_slot("an-older-request")

        self.assertFalse(model.isEndpointsLoaded())
        self.assertEqual(loaded, [])

    def test_only_endpoints_of_this_process_are_marked_as_own(self):
        model, _ = self.create_model({7: domain_with_endpoints("A", "B", "C")})
        model.setDomainId(7, "Square", EntityType.WRITER.value)
        deliver_queued_signals()

        host, pid = socket.gethostname(), str(os.getpid())
        processes = {"key-0": (host, pid), "key-1": (host, pid + "0"), "key-2": ("other-" + host, pid)}
        for key, process in processes.items():
            model.endpoints[key].participant = process
        with mock.patch.object(endpoint_model, "getHostname", lambda p: p[0]), \
                mock.patch.object(endpoint_model, "getProperty", lambda p, names: p[1]):
            own = [model.data(model.index(row, 0), model.IsOwnProcessRole) for row in range(3)]
        self.assertEqual(own, [True, False, False])

if __name__ == "__main__":
    unittest.main()
