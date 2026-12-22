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

"""Compares two discovered endpoints and explains why they do not exchange data."""

from PySide6.QtCore import Property, QModelIndex, QSortFilterProxyModel, Signal, Slot


class PresetFilterModel(QSortFilterProxyModel):
    """Maps rows for QML, which selects presets by their row."""

    def __init__(self, source, filterRole):
        super().__init__(source)
        self.setFilterRole(filterRole)
        self.setSourceModel(source)

    @Slot(int, result=int)
    def sourceRow(self, row):
        return self.mapToSource(self.index(row, 0)).row()

    @Slot(int, result=int)
    def visibleRow(self, row):
        return self.mapFromSource(self.sourceModel().index(row, 0)).row()


class PresetVisibilityModel(PresetFilterModel):
    """Leaves out the hidden presets unless they should be shown."""

    showHiddenChanged = Signal()

    def __init__(self, source):
        self._showHidden = False
        super().__init__(source, source.HiddenRole)

    @Property(bool, notify=showHiddenChanged)
    def showHidden(self):
        return self._showHidden

    @showHidden.setter
    def showHidden(self, value):
        if self._showHidden != value:
            self._showHidden = value
            self.invalidateFilter()
            self.showHiddenChanged.emit()

    def filterAcceptsRow(self, row, parent=QModelIndex()):
        return self._showHidden or not self.sourceModel().index(row, 0, parent).data(self.filterRole())


class PresetSearchModel(PresetFilterModel):
    """Finds presets whose name contains all words of the search, in any order."""

    searchTextChanged = Signal()

    def __init__(self, source, nameRole):
        self._searchText = ""
        self._words = []
        super().__init__(source, nameRole)

    @Property(str, notify=searchTextChanged)
    def searchText(self):
        return self._searchText

    @searchText.setter
    def searchText(self, value):
        if self._searchText == value:
            return
        self._searchText = value
        words = value.casefold().split()
        if words != self._words:
            self._words = words
            self.invalidateFilter()
        self.searchTextChanged.emit()

    def filterAcceptsRow(self, row, parent=QModelIndex()):
        if not self._words:
            return True
        name = (self.sourceModel().index(row, 0, parent).data(self.filterRole()) or "").casefold()
        return all(word in name for word in self._words)
