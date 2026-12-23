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

from types import SimpleNamespace

from PySide6.QtCore import QModelIndex, QStringListModel, Qt

import pytest
from models import participant_model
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
        self.currentRequests = []

    def removeChild(self, parent, key):
        row = list(parent.childMap).index(key)
        self.beginRemoveRows(self.createIndex(parent.row(), 0, parent), row, row)
        parent.removeChild(row)
        self.endRemoveRows()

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


def test_removing_encloses_the_removal_of_the_filtered_rows(participants):
    source, proxy, domain = participants
    proxy.setFilter("circle")
    seen, changes = [], []
    proxy.rowsAboutToBeRemoved.connect(lambda *_: seen.append(proxy.removing))
    proxy.rowsRemoved.connect(lambda *_: seen.append(proxy.removing))
    proxy.sourceChanged.connect(lambda: changes.append(1))
    # The filter hides this one, the other one takes the domain with it.
    source.removeChild(domain, "Square")
    assert changes == [1] and seen == []
    source.removeChild(domain, "Circle")
    assert seen and all(seen) and not proxy.removing and names(proxy) == {}
    # Rows that the filter hides have not been removed.
    proxy.setFilter("")
    seen.clear()
    proxy.setFilter("nothing")
    assert seen and not any(seen)


def test_update_keeps_the_row_of_a_participant(monkeypatch):
    for name in ("Hostname", "AppName", "VendorName"):
        monkeypatch.setattr(participant_model, "get" + name, lambda p, name=name: getattr(p, name))

    def participant(key, app="app", vendor="old"):
        return SimpleNamespace(key=key, Hostname="host", AppName=app, VendorName=vendor)

    source = ParticipantSource(ParticipantTreeNode("Root"))
    source.addDomain(1)
    source.new_participant_slot(1, participant("a"))
    source.new_participant_slot(1, participant("b"))
    app = source.rootItem.childMap[1].childMap["host"].childMap["app"]
    source.insert(app.childMap["a"], "Topic", DisplayLayerEnum.TOPIC)
    removed, requests = [], []
    source.rowsRemoved.connect(lambda *_: removed.append(1))
    source.request_endpoints_by_participant_key_signal.connect(lambda *args: requests.append(args))

    update = participant("a", vendor="new")
    source.update_participant_slot(1, update)
    assert removed == [] and list(app.childMap) == ["a", "b"] and list(app.childMap["a"].childMap) == ["Topic"]
    assert app.itemData is update and app.childMap["a"].itemData is update
    assert app.childMap["b"].itemData is not update and source.vendorNames["a"] == "new"

    # Another process name moves it to another row.
    source.update_participant_slot(1, participant("a", app="other"))
    assert removed and len(requests) == 1
    assert {name: list(node.childMap) for name, node in source.rootItem.childMap[1].childMap["host"].childMap.items()} \
        == {"app": ["b"], "other": ["a"]}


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
