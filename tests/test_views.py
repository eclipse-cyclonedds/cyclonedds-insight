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

"""Opens the views of the application and checks that QML reports no problems."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent.parent
XSD = ROOT / "deps" / "cyclonedds" / "etc" / "cyclonedds.xsd"
LOOPBACK = """<CycloneDDS><Domain Id="any"><General>
<Interfaces><NetworkInterface address="127.0.0.1"/></Interfaces>
<AllowMulticast>false</AllowMulticast></General></Domain></CycloneDDS>"""


def run_tool(name, *arguments):
    code = f"from PySide6.scripts import pyside_tool; pyside_tool.{name}()"
    subprocess.run([sys.executable, "-c", code, *map(str, arguments)], check=True, capture_output=True, timeout=120)


def build_resources(target: Path):
    """Builds qrc_file.py like the run scripts, but without touching the sources."""
    tree = ElementTree.parse(ROOT / "resources.qrc")
    for entry in tree.iter("file"):
        name = entry.text
        entry.set("alias", name)
        if name == "cyclonedds.xsd":
            source = XSD
        elif name.endswith(".qm"):
            source = target / Path(name).name
            run_tool("lrelease", (ROOT / name).with_suffix(".ts"), "-qm", source)
        else:
            source = ROOT / name
        entry.text = str(source)
    tree.write(target / "resources.qrc")
    run_tool("rcc", target / "resources.qrc", "-o", target / "qrc_file.py")


class ViewsTest(unittest.TestCase):

    def test_views_open_without_problems(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            target = Path(folder)
            build_resources(target)
            report = target / "report.json"
            # macOS takes the home folder from CFFIXED_USER_HOME. With only HOME set, Qt would use the
            # data of the user in spite of its test mode.
            environment = dict(os.environ, HOME=folder, CFFIXED_USER_HOME=folder,
                               CYCLONEDDS_URI=LOOPBACK, QT_QPA_PLATFORM="offscreen")
            process = subprocess.run(
                [sys.executable, str(ROOT / "tests" / "open_views.py"), folder, folder, str(report)],
                env=environment, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
            self.assertTrue(report.exists(), process.stdout + process.stderr)
            result = json.loads(report.read_text(encoding="utf-8"))

        self.assertEqual(result["problems"], [])
        self.assertEqual(result["files"], len(list((ROOT / "src" / "views").rglob("*.qml"))))
        self.assertEqual(process.returncode, 0, process.stderr)


if __name__ == "__main__":
    unittest.main()
