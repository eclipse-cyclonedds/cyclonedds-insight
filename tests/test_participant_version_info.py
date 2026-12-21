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

"""The version a participant sent in discovery, as shown in its detail view."""

import unittest
from contextlib import contextmanager
from types import SimpleNamespace
from unittest import mock

from cyclonedds import core

from dds_access import dds_utils
from dds_access.dds_utils import getParticipantVersionInfo

CYCLONE = (0x01, 0x10)


class GetParticipantVersionInfoTest(unittest.TestCase):

    def patchParticipant(self, participant):
        @contextmanager
        def get_participant(_domainId):
            yield participant
        return mock.patch.object(dds_utils.DomainParticipantFactory, "get_participant", get_participant)

    def versionInfo(self, vendorId=CYCLONE, protocolVersion=(2, 5), version="h/11.1.1/Linux/Linux"):
        """A participant whose version info has the fields of the cyclonedds ParticipantVersionInfo."""
        info = SimpleNamespace(vendor_id=vendorId, protocol_version=protocolVersion, version=version)
        return SimpleNamespace(get_participant_version_info=mock.Mock(return_value=info))

    def test_returns_vendor_and_version(self):
        participant = self.versionInfo()
        with self.patchParticipant(participant):
            self.assertEqual(getParticipantVersionInfo(0, "guid"), {
                "vendorName": "Eclipse Cyclone DDS",
                "vendorShortName": "Cyclone",
                "vendorPicture": "qrc:/res/images/cyclonedds.png",
                "version": "h/11.1.1/Linux/Linux",
                "protocolVersion": "2.5",
            })
        participant.get_participant_version_info.assert_called_once_with("guid")

    def test_vendor_from_announced_vendor_id(self):
        """OpenSplice GUIDs do not start with its vendor id, the announced vendor id tells."""
        with self.patchParticipant(self.versionInfo(vendorId=(0x01, 0x02))):
            info = getParticipantVersionInfo(0, "guid")
        self.assertEqual((info["vendorName"], info["vendorShortName"]), ("OpenSplice DDS", "OSPL"))

    def test_unknown_vendor_id(self):
        with self.patchParticipant(self.versionInfo(vendorId=(0x7F, 0x7F))):
            info = getParticipantVersionInfo(0, "guid")
        self.assertEqual((info["vendorName"], info["vendorShortName"], info["vendorPicture"]), ("", "", ""))

    def test_no_version_and_no_protocol_version(self):
        with self.patchParticipant(self.versionInfo(protocolVersion=(0, 0), version=None)):
            info = getParticipantVersionInfo(0, "guid")
        self.assertEqual((info["version"], info["protocolVersion"]), ("", ""))

    def test_bindings_without_support(self):
        with self.patchParticipant(SimpleNamespace()):
            self.assertIsNone(getParticipantVersionInfo(0, "guid"))

    def test_participant_not_found(self):
        error = core.DDSException(-60, "not found")
        participant = SimpleNamespace(get_participant_version_info=mock.Mock(side_effect=error))
        with self.patchParticipant(participant):
            self.assertIsNone(getParticipantVersionInfo(0, "guid"))


if __name__ == "__main__":
    unittest.main()
