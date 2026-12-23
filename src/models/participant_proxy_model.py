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

from PySide6.QtCore import QModelIndex, Qt, Slot
from models.overview_model.entity_proxy_model import EntityProxyModel
from models.participant_model import ParticipantTreeModel


class ParticipantProxyModel(EntityProxyModel):
    """Filters the participant tree by text, keeping the parents and children of each match."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFilterRole(ParticipantTreeModel.DisplayRole)
        self.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.setRecursiveFilteringEnabled(True)
        self.setAutoAcceptChildRows(True)

    @Slot(str)
    def setFilter(self, text):
        self.setFilterFixedString(text)

    def filterAcceptsRow(self, sourceRow, sourceParent):
        # A matching domain ID would accept everything in that domain.
        if not sourceParent.isValid() and self.filterRegularExpression().pattern():
            return False
        return super().filterAcceptsRow(sourceRow, sourceParent)

    @Slot(QModelIndex, result=bool)
    def getIsRowDomain(self, index: QModelIndex):
        return self.sourceModel().getIsRowDomain(self.mapToSource(index))

    @Slot(QModelIndex, result=bool)
    def getIsHost(self, index: QModelIndex):
        return self.sourceModel().getIsHost(self.mapToSource(index))

    @Slot(QModelIndex, result=bool)
    def getIsProcess(self, index: QModelIndex):
        return self.sourceModel().getIsProcess(self.mapToSource(index))

    @Slot(QModelIndex, result=bool)
    def getIsParticipant(self, index: QModelIndex):
        return self.sourceModel().getIsParticipant(self.mapToSource(index))

    @Slot(QModelIndex, result=bool)
    def getIsTopic(self, index: QModelIndex):
        return self.sourceModel().getIsTopic(self.mapToSource(index))

    @Slot(QModelIndex, result=bool)
    def getIsEndpoint(self, index: QModelIndex):
        return self.sourceModel().getIsEndpoint(self.mapToSource(index))

    @Slot(QModelIndex, result=bool)
    def getIsWriter(self, index: QModelIndex):
        return self.sourceModel().getIsWriter(self.mapToSource(index))

    @Slot(QModelIndex, result=int)
    def getDomain(self, index: QModelIndex):
        return self.sourceModel().getDomain(self.mapToSource(index))

    @Slot(QModelIndex, result=str)
    def getName(self, index: QModelIndex):
        return self.sourceModel().getName(self.mapToSource(index))

    @Slot(QModelIndex, result=str)
    def getEndpointTopicName(self, index: QModelIndex):
        return self.sourceModel().getEndpointTopicName(self.mapToSource(index))

    @Slot(QModelIndex, result=str)
    def getVendorName(self, index: QModelIndex):
        return self.sourceModel().getVendorName(self.mapToSource(index))

    @Slot(QModelIndex, result="QVariantMap")
    def getNodeSummary(self, index: QModelIndex):
        return self.sourceModel().getNodeSummary(self.mapToSource(index))
