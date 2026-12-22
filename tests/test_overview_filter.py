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

from PySide6.QtCore import QModelIndex, QStringListModel, Qt

import pytest
from models.overview_model.tree_filter_proxy_model import TreeFilterProxyModel
from models.overview_model.tree_model import TreeModel
from models.participant_model import DisplayLayerEnum, ParticipantTreeModel, ParticipantTreeNode
from models.participant_proxy_model import ParticipantProxyModel


class ParticipantSource(ParticipantTreeModel):
    """The participant tree without its connections to the DDS worker."""

    def __init__(self, root):
        super(ParticipantTreeModel, self).__init__()
        self.rootItem = root
        self.vendorNames = {}

    def insert(self, parent, key, layer):
        index = QModelIndex() if parent is self.rootItem else self.createIndex(parent.row(), 0, parent)
        row = parent.childCount()
        self.beginInsertRows(index, row, row)
        node = ParticipantTreeNode(key, layer, parent)
        parent.appendChild(key, node)
        self.endInsertRows()
        return node


def names(model, parent=QModelIndex()):
    return {model.getName(index): names(model, index)
            for index in (model.index(row, 0, parent) for row in range(model.rowCount(parent)))}


@pytest.fixture
def participants():
    root = ParticipantTreeNode("Root")
    source = ParticipantSource(root)
    proxy = ParticipantProxyModel()
    proxy.setSourceModel(source)
    domain = source.insert(root, "7", DisplayLayerEnum.DOMAIN)
    for topic in ("Square", "Circle"):
        node = source.insert(domain, topic, DisplayLayerEnum.TOPIC)
        source.insert(node, topic + "-endpoint-7", DisplayLayerEnum.READER)
    return source, proxy, domain


def test_filter_keeps_parents_and_children_of_a_match(participants):
    _, proxy, _ = participants
    proxy.setFilter("SQUARE")
    assert names(proxy) == {"7": {"Square": {"Square-endpoint-7": {}}}}
    proxy.setFilter("")
    assert set(names(proxy)["7"]) == {"Square", "Circle"}


def test_filter_text_is_literal_and_does_not_match_the_domain(participants):
    source, proxy, domain = participants
    source.insert(domain, "Other", DisplayLayerEnum.TOPIC)
    proxy.setFilter("7")
    assert set(names(proxy)["7"]) == {"Square", "Circle"}
    proxy.setFilter(".*")
    assert names(proxy) == {}


def test_match_added_later_shows_its_hidden_domain(participants):
    source, proxy, domain = participants
    proxy.setFilter("tri")
    assert names(proxy) == {}
    source.insert(domain, "Triangle", DisplayLayerEnum.TOPIC)
    assert names(proxy) == {"7": {"Triangle": {}}}


def test_proxy_maps_indexes_to_the_source(participants):
    _, proxy, _ = participants
    proxy.setFilter("circle")
    domain = proxy.index(0, 0)
    topic = proxy.index(0, 0, domain)
    endpoint = proxy.index(0, 0, topic)
    assert proxy.getIsRowDomain(domain) and proxy.getDomain(domain) == 7
    assert proxy.getIsTopic(topic) and proxy.getName(topic) == "Circle"
    assert proxy.getIsEndpoint(endpoint) and proxy.getEndpointTopicName(endpoint) == "Circle"
    assert proxy.getName(QModelIndex()) == ""


def test_topic_filter_accepts_text_while_typing():
    class Names(QStringListModel):
        def data(self, index, role=Qt.ItemDataRole.DisplayRole):
            return super().data(index, Qt.ItemDataRole.DisplayRole if role == TreeModel.DisplayRole else role)

    source = Names(["Square", "Circle"])
    proxy = TreeFilterProxyModel()
    proxy.setSourceModel(source)
    proxy.setFilter("sq")
    assert proxy.rowCount() == 1
    proxy.setFilter("")
    assert proxy.rowCount() == 2
