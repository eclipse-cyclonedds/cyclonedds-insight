"""
 * Copyright(c) 2024 Sven Trittler
 *
 * This program and the accompanying materials are made available under the
 * terms of the Eclipse Public License v. 2.0 which is available at
 * http://www.eclipse.org/legal/epl-2.0, or the Eclipse Distribution License
 * v. 1.0 which is available at
 * http://www.eclipse.org/org/documents/edl-v10.php.
 *
 * SPDX-License-Identifier: EPL-2.0 OR BSD-3-Clause
"""

from PySide6.QtCore import QSortFilterProxyModel
from PySide6.QtCore import Property, Signal, Slot
from models.datamodel_model.datamodel_model import DatamodelModel


class DatamodelProxyModel(QSortFilterProxyModel):
    """Filters the types by a text and hides those of collapsed projects."""

    collapsedChanged = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._filter = ""
        self._collapsed = set()
        # Projects with a type or a name that contains the text
        self._matching = set()

    def setSourceModel(self, model):
        super().setSourceModel(model)
        model.rowsInserted.connect(self._sourceChanged)
        model.rowsRemoved.connect(self._sourceChanged)
        model.groupsChanged.connect(self._groupsChanged)
        self._groupsChanged()

    @Slot()
    def _sourceChanged(self):
        if self._filter:
            self.setFilter(self._filter)

    @Slot()
    def _groupsChanged(self):
        """Collapses deactivated projects, so that they do not open when they are activated again."""
        states = self.sourceModel().activeStates()
        self._setCollapsed({group for group, active in states.items() if not active or group in self._collapsed})

    def _setCollapsed(self, collapsed):
        if collapsed != self._collapsed:
            self._collapsed = collapsed
            self.collapsedChanged.emit()
            self.invalidateFilter()

    @Slot(str)
    def setFilter(self, text):
        self._filter = text.lower()
        model = self.sourceModel()
        self._matching = {
            model.data(index, DatamodelModel.ProjectRole)
            for index in (model.index(row) for row in range(model.rowCount()))
            if self._filter in model.data(index, DatamodelModel.NameRole).lower()} if self._filter else set()
        self.invalidateFilter()

    @Property(list, notify=collapsedChanged)
    def collapsed(self):
        return sorted(self._collapsed)

    @Slot(str)
    def toggleCollapsed(self, project):
        # A deactivated project has nothing to show and stays collapsed.
        if self.sourceModel().activeStates().get(project, False):
            self._setCollapsed(self._collapsed ^ {project})

    @Slot(int, result=int)
    def groupRow(self, row):
        """Returns the row of the project to which the type in a row belongs."""
        return next((group for group in range(min(row, self.rowCount() - 1), -1, -1)
                     if self.data(self.index(group, 0), DatamodelModel.IsGroupRole)), -1)

    def filterAcceptsRow(self, source_row, source_parent):
        model = self.sourceModel()
        index = model.index(source_row, 0, source_parent)
        project = model.data(index, DatamodelModel.ProjectRole)
        if model.data(index, DatamodelModel.IsGroupRole):
            return not self._filter or project in self._matching
        if self._filter:
            # Also shows what is found in a collapsed project.
            return self._filter in model.data(index, DatamodelModel.NameRole).lower()
        return project not in self._collapsed
