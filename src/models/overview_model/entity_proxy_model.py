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

from PySide6.QtCore import Property, QSortFilterProxyModel, Signal


class EntityProxyModel(QSortFilterProxyModel):
    """Base of the filtered trees in the sidebar, which tells the view about changes of the source."""

    # Also emitted for rows that the filter hides.
    sourceChanged = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._removing = False

    @Property(bool)
    def removing(self):
        """True while rows vanish, when Qt moves the selection of a vanished row to its neighbour."""
        return self._removing

    def setSourceModel(self, model):
        # The slots run in this order, so the flag encloses the removal in this model.
        model.rowsAboutToBeRemoved.connect(self._startRemoving)
        super().setSourceModel(model)
        model.rowsRemoved.connect(self._stopRemoving)
        for signal in (model.rowsInserted, model.rowsRemoved, model.dataChanged):
            signal.connect(self._emitSourceChanged)

    def _startRemoving(self, *_):
        self._removing = True

    def _stopRemoving(self, *_):
        self._removing = False

    def _emitSourceChanged(self, *_):
        self.sourceChanged.emit()
