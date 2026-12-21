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

"""Release builds update to a newer release, all other builds always to the
latest release; the release asset matches the platform the app runs on."""

import unittest

from PySide6.QtWidgets import QApplication

from models.updater_model import UpdaterModel, selectReleaseAsset

ASSETS = [{"name": name} for name in (
    "cyclonedds-insight-11.2.0-linux-x64.tar.gz",
    "cyclonedds-insight-11.2.0-linux-arm64.tar.gz",
    "cyclonedds-insight_11.2.0_amd64.deb",
    "cyclonedds-insight_11.2.0_arm64.deb",
    "cyclonedds-insight-11.2.0-macos-x64.tar.gz",
    "cyclonedds-insight-11.2.0-macos-arm64.tar.gz",
    "cyclonedds-insight-11.2.0-windows-x64.exe",
    "cyclonedds-insight-11.2.0-windows-arm64.exe",
)]


def assetFor(sysPlatform, machine, assets=ASSETS):
    asset = selectReleaseAsset(assets, sysPlatform, machine)
    return asset["name"] if asset else None


class SelectReleaseAssetTest(unittest.TestCase):

    def test_platform_and_architecture(self):
        for sysPlatform, machine, expected in (
            ("linux", "x86_64", "cyclonedds-insight-11.2.0-linux-x64.tar.gz"),
            ("linux", "aarch64", "cyclonedds-insight-11.2.0-linux-arm64.tar.gz"),
            ("darwin", "x86_64", "cyclonedds-insight-11.2.0-macos-x64.tar.gz"),
            ("darwin", "arm64", "cyclonedds-insight-11.2.0-macos-arm64.tar.gz"),
            ("win32", "AMD64", "cyclonedds-insight-11.2.0-windows-x64.exe"),
            ("win32", "ARM64", "cyclonedds-insight-11.2.0-windows-arm64.exe"),
        ):
            with self.subTest(sysPlatform=sysPlatform, machine=machine):
                self.assertEqual(assetFor(sysPlatform, machine), expected)

    def test_apple_silicon_falls_back_to_x64(self):
        assets = [a for a in ASSETS if "macos-arm64" not in a["name"]]
        self.assertEqual(assetFor("darwin", "arm64", assets),
                         "cyclonedds-insight-11.2.0-macos-x64.tar.gz")

    def test_no_matching_asset(self):
        assets = [a for a in ASSETS if "linux-arm64" not in a["name"]]
        self.assertIsNone(assetFor("linux", "aarch64", assets))

    def test_unknown_platform(self):
        with self.assertRaises(ValueError):
            selectReleaseAsset(ASSETS, "sunos5", "x86_64")


class UpdateCheckTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_checks_latest_release(self):
        model = UpdaterModel("11.1.1", True)
        self.assertTrue(model.latestBuildUrl.toString().endswith(
            "/eclipse-cyclonedds/cyclonedds-insight/releases/latest"))

    def test_release_build_updates_to_newer_release(self):
        model = UpdaterModel("11.1.1", True)
        for tag, expected in (
            ("11.1.1", ""),
            ("11.1.0", ""),
            ("11.1.2", "11.1.2"),
            ("11.10.0", "11.10.0"),
            ("12.0.0", "12.0.0"),
            ("v11.2.0", "v11.2.0"),
        ):
            with self.subTest(tag=tag):
                self.assertEqual(model.newerReleaseTag({"tag_name": tag}), expected)

    def test_other_builds_always_update_to_latest_release(self):
        model = UpdaterModel("11.1.1", False)
        for tag in ("11.1.1", "11.1.0", "11.2.0"):
            with self.subTest(tag=tag):
                self.assertEqual(model.newerReleaseTag({"tag_name": tag}), tag)

    def test_release_without_tag(self):
        model = UpdaterModel("11.1.1", True)
        with self.assertRaises(ValueError):
            model.newerReleaseTag({})


if __name__ == "__main__":
    unittest.main()
