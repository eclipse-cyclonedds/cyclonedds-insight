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

import json

from models.listener.sample_tree_model import SampleTreeModel


def payload(x):
    return json.dumps({"root": {"color": "RED", "position": {"x": x, "y": 2}}})


def labels(tree):
    return [row["fieldLabel"] for row in tree._rows]


def test_new_sample_keeps_expanded_nodes_and_updates_values():
    tree = SampleTreeModel()
    tree.scope = "reader"
    tree.payloadJson = payload(1)
    tree.toggle(0)
    tree.toggle(2)
    resets = []
    tree.modelReset.connect(lambda: resets.append(True))

    tree.payloadJson = payload(5)
    assert labels(tree) == ["root", "color", "position", "x", "y"]
    assert tree._rows[3]["fieldValue"] == "5"
    # A reset would discard the row under the pointer.
    assert not resets


def test_expansion_ends_with_another_reader_or_message():
    tree = SampleTreeModel()
    tree.payloadJson = payload(1)
    tree.toggle(0)
    tree.scope = "other"
    assert labels(tree) == ["root"]
    tree.toggle(0)
    tree.collapseAll()
    assert labels(tree) == ["root"]
