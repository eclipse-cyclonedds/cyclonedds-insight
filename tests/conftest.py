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

import os
import sys

import pytest

# Tests must not need a display, also on headless CI agents.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(scope="session", autouse=True)
def application():
    """One application for all tests, because colors need more than a QCoreApplication."""
    from PySide6.QtWidgets import QApplication

    yield QApplication.instance() or QApplication([])

    # Qt aborts the process if a thread is still running at its end.
    if "dds_access.dds_data" in sys.modules:
        sys.modules["dds_access.dds_data"].DdsData().join_observer()
