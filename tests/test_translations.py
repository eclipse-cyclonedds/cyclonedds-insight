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

"""Checks that the translation catalogs match the texts that the application uses."""

import re
import unittest
from pathlib import Path
from xml.etree import ElementTree

SRC = Path(__file__).resolve().parent.parent / "src"
# Put together from the id of the theme.
DYNAMIC = "settings.theme."


def catalog(path):
    return {message.get("id"): (message.findtext("translation") or "").strip()
            for message in ElementTree.parse(path).iter("message")}


class TranslationsTest(unittest.TestCase):

    def setUp(self):
        files = [path for suffix in ("*.qml", "*.py") for path in SRC.rglob(suffix) if path.name != "qrc_file.py"]
        self.source = "\n".join(path.read_text(encoding="utf-8") for path in files)
        self.catalogs = {path.stem: catalog(path) for path in SRC.glob("translations/*.ts")}

    def test_used_texts_are_translated_in_every_language(self):
        used = {text for text in re.findall(r'\bq(?:s|t)TrId\(\s*"([^"]+)"', self.source) if text != DYNAMIC}
        self.assertEqual(len(self.catalogs), 6)
        self.assertGreater(len(used), 100)
        for name, texts in self.catalogs.items():
            with self.subTest(name):
                self.assertEqual(sorted(text for text in used if not texts.get(text)), [])

    def test_catalogs_have_no_unused_texts(self):
        for name, texts in self.catalogs.items():
            with self.subTest(name):
                self.assertEqual(sorted(text for text in texts
                                        if f'"{text}"' not in self.source and not text.startswith(DYNAMIC)), [])


if __name__ == "__main__":
    unittest.main()
