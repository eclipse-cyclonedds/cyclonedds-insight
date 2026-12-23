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

import re
from pathlib import Path

import pytest
from PySide6.QtCore import QUrl
from PySide6.QtGui import QColor, QPalette
from PySide6.QtQml import QQmlComponent, QQmlEngine
from PySide6.QtWidgets import QApplication

from utils.qml_utils import QmlUtils

SRC = Path(__file__).parent.parent / "src"
VIEWS = SRC / "views"
CONSTANTS = (VIEWS / "Constants.qml").read_text(encoding="utf-8")
# Every color with its light value, dark value and the entry of a theme it uses.
PICKED = re.findall(r"readonly property color (\w+): pick\(([^,]+), ([^,]+), \"(\w+)\"\)", CONSTANTS)

OPTIONAL = {"name", "field", "titleBar", "titleBarText", "bevelLight", "bevelDark"}


@pytest.fixture(scope="module")
def singletons(application):
    engine = QQmlEngine()
    component = QQmlComponent(engine)
    component.setData(b"""
        import QtQml
        QtObject {
            property var constants: Constants
            property var themes: Themes.all
        }
    """, QUrl.fromLocalFile(str(VIEWS / "Test.qml")))
    root = component.create()
    assert root is not None, component.errorString()
    themes = root.property("themes")
    yield root.property("constants"), themes.toVariant() if hasattr(themes, "toVariant") else themes
    root.deleteLater()
    application.processEvents()


def test_themes_have_the_same_valid_colors(singletons):
    _, themes = singletons
    assert [theme["id"] for theme in themes] == ["contrast", "synthwave", "aurora", "popart", "bubblegum", "classicgray"]
    for theme in themes:
        assert theme.keys() - OPTIONAL == themes[0].keys()
        assert all(QColor(value).isValid() for name, value in theme.items()
                   if name not in ("id", "name", "dark"))


def test_constants_follow_the_mode_and_the_theme(singletons):
    constants, themes = singletons
    assert len(PICKED) > 90

    def color(text):
        return constants.property("accentBlue") if text == "accentBlue" else QColor(text.strip('"'))

    for theme in [None, *themes]:
        constants.setProperty("themeId", theme["id"] if theme else "")
        for dark in (False, True):
            constants.setProperty("darkMode", dark)
            for name, light_value, dark_value, entry in PICKED:
                expected = QColor(theme[entry]) if theme else color(dark_value if dark else light_value)
                assert constants.property(name) == expected, (name, theme, dark)
    constants.setProperty("themeId", "")
    constants.setProperty("darkMode", False)


def test_only_themes_with_bevels_have_square_corners(singletons):
    constants, themes = singletons
    for theme in [None, *themes]:
        constants.setProperty("themeId", theme["id"] if theme else "")
        bevels = bool(theme and theme["id"] == "classicgray")
        assert constants.property("bevels") == bevels
        assert constants.property("cardRadius") == (0 if bevels else 8)
        assert constants.property("controlRadius") == (0 if bevels else 6)
        if bevels:
            assert {"bevelLight", "bevelDark"} <= theme.keys()
            assert constants.property("editorColor") == QColor(theme["field"])
    constants.setProperty("themeId", "")


def test_functions_use_existing_entries(singletons):
    _, themes = singletons
    assert set(re.findall(r"theme\?\.(\w+)", CONSTANTS)) - themes[0].keys() <= OPTIONAL
    assert set(re.findall(r"theme\.(\w+)", CONSTANTS)) <= themes[0].keys()


def test_themes_have_a_name_or_are_translated(singletons):
    _, themes = singletons
    for catalog in (SRC / "translations").glob("*.ts"):
        text = catalog.read_text(encoding="utf-8")
        for theme in themes:
            # Exactly one of them, so that no unused translation is left.
            translated = f'<message id="settings.theme.{theme["id"]}">' in text
            assert translated != bool(theme.get("name")), (catalog.name, theme["id"])


def test_colors_are_only_defined_centrally():
    for view in VIEWS.rglob("*.qml"):
        # The Shapes demo draws the shapes in the colors their names stand for.
        if view.name not in ("Constants.qml", "Themes.qml", "ShapesDemoView.qml"):
            assert not re.search(r'"#[0-9a-fA-F]{3,8}"', view.read_text(encoding="utf-8")), view.name


def test_standard_controls_get_the_theme_and_the_system_colors_back(singletons):
    _, themes = singletons
    utils = QmlUtils.__new__(QmlUtils)
    utils._hasThemeColors = False
    before = QApplication.palette().color(QPalette.ColorRole.Window)

    utils.setThemeColors(themes[2])
    assert QApplication.palette().color(QPalette.ColorRole.Window) == QColor(themes[2]["background"])
    assert QApplication.palette().color(QPalette.ColorRole.Base) == QColor(themes[2]["background"])
    utils.setThemeColors(themes[-1])
    assert QApplication.palette().color(QPalette.ColorRole.Base) == QColor(themes[-1]["field"])
    utils.setThemeColors({})
    assert QApplication.palette().color(QPalette.ColorRole.Window) == before


def test_views_that_use_the_constants_import_them():
    missing = []
    for path in VIEWS.rglob("*.qml"):
        text = path.read_text(encoding="utf-8")
        if path.parent != VIEWS and "Constants." in text and not re.search(r'^import "(qrc:/src/views|\.\.)"', text, re.M):
            missing.append(path.name)
    assert missing == []


def test_cards_and_tooltips_use_the_shared_elements():
    # Otherwise they would miss the edges of a theme.
    for path in VIEWS.rglob("*.qml"):
        text = path.read_text(encoding="utf-8")
        if path.name != "ThemedToolTip.qml":
            assert not re.search(r"^\s*ToolTip \{", text, re.M), path.name
        if path.name != "Card.qml":
            for block in re.findall(r"Rectangle \{\n((?:.*\S.*\n)+)", text):
                is_card = re.search(r"^\s+color: (\w+\.surfaceColor|Constants\.cardBackgroundColor\(.*)$", block, re.M)
                assert not (is_card and "radius: Constants.cardRadius" in block and "border.width: 1\n" in block), \
                    path.name
