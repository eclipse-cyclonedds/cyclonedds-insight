..
   Copyright(c) 2024 Sven Trittler

   This program and the accompanying materials are made available under the
   terms of the Eclipse Public License v. 2.0 which is available at
   http://www.eclipse.org/legal/epl-2.0, or the Eclipse Distribution License
   v. 1.0 which is available at
   http://www.eclipse.org/org/documents/edl-v10.php.

   SPDX-License-Identifier: EPL-2.0 OR BSD-3-Clause


Split View
==========

Split view allows the Details, Nodes, Statistics, Tester, and Listener
views to be displayed side by side. This is useful when data should be written and observed
at the same time, or when statistics and endpoint details need to remain
visible.

Using Split View
----------------

1. Open the tab that should be the first pane.
2. Select the split view button on the right side of the tab bar.
3. Select another tab to add it as an additional pane.
4. Select further tabs to add more panes, or select an included tab again to
   remove it.
5. Drag the separators between the panes to adjust their widths.
6. Select the split view button again to exit split mode.

The final pane cannot be removed while split mode is active. Exit split mode to
return to the normal single-tab view.

Each imported recording opens its own replay tab, which can be added to split
mode like the other views. Place a replay tab beside Listener to play a recording
and observe the resulting DDS messages at the same time.

The ``Ctrl+6`` shortcut can also be used to enable or disable split mode.

.. image:: ../_static/images/split_view.png
