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

"""The vendor of a participant comes from the first two bytes of its GUID."""

import unittest
from types import SimpleNamespace

from dds_access.dds_utils import (VENDOR_ID_MAP, getVendorName, getVendorShortName,
                                  isLikelyOpensplice, isVendorCycloneDDS)


def participant(vendor):
    """A participant whose GUID starts with the given vendor ID."""
    return SimpleNamespace(key=SimpleNamespace(bytes=bytes(vendor) + bytes(14)))


class VendorIdTest(unittest.TestCase):

    def test_known_vendors(self):
        for vendor, name, shortName in (
                ((0x01, 0x10), "Eclipse Cyclone DDS", "Cyclone"),
                ((0x01, 0x0F), "FastRTPS / FastDDS", "FastDDS"),
                ((0x01, 0x1A), "HDDS (High Performance DDS)", "HDDS"),
                ((0x01, 0x1B), "Zenzen DDS", "Zenzen"),
                ((0x01, 0x1C), "SmartDDS", "SmartDDS"),
                ((0x01, 0xF0), "ZeroDDS", "ZeroDDS")):
            with self.subTest(name=name):
                self.assertEqual(getVendorName(participant(vendor)), name)
                self.assertEqual(getVendorShortName(participant(vendor)), shortName)
                self.assertFalse(isLikelyOpensplice(participant(vendor)))

    def test_zerodds_is_not_shown_as_opensplice(self):
        zerodds = participant((0x01, 0xF0))

        self.assertNotEqual(getVendorShortName(zerodds), "OSPL")
        self.assertFalse(isVendorCycloneDDS(zerodds))

    def test_unknown_vendor_is_treated_as_opensplice(self):
        # OpenSplice participants do not always carry its vendor ID in the GUID.
        unknown = participant((0x02, 0x22))

        self.assertTrue(isLikelyOpensplice(unknown))
        self.assertEqual(getVendorShortName(unknown), "OSPL")

    def test_without_participant(self):
        self.assertEqual(getVendorName(None), "Unknown")
        self.assertEqual(getVendorShortName(None), "DDS")

    def test_every_entry_has_name_short_name_and_picture(self):
        for vendor, info in VENDOR_ID_MAP.items():
            with self.subTest(vendor=vendor):
                self.assertEqual(set(info), {"name", "short_name", "picture"})
                self.assertTrue(info["name"] and info["short_name"])


if __name__ == "__main__":
    unittest.main()
