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

from models.graph_model import GraphStatisticThread


def test_paused_graph_does_not_poll():
    thread = GraphStatisticThread()
    thread.pollIntervalSeconds = 0
    polls = []
    thread.pollData = lambda: polls.append(1)
    thread.paused = True
    thread.start()
    thread.msleep(300)
    assert polls == []
    thread.paused = False
    thread.msleep(300)
    thread.stop()
    assert thread.wait(2000)
    assert polls
