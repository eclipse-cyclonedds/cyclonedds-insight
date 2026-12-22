..
   Copyright(c) 2024 Sven Trittler

   This program and the accompanying materials are made available under the
   terms of the Eclipse Public License v. 2.0 which is available at
   http://www.eclipse.org/legal/epl-2.0, or the Eclipse Distribution License
   v. 1.0 which is available at
   http://www.eclipse.org/org/documents/edl-v10.php.

   SPDX-License-Identifier: EPL-2.0 OR BSD-3-Clause


Node View
=========

The Nodes tab gives an overview of the current DDS system. It shows the hosts, domains and
applications, and how they are connected.

1. Open the "Nodes" tab in the main window
2. Optionally select a single domain in the domain menu
3. Click "Start" to show the graph, and "Stop" to end it

The graph keeps its state while another tab is shown.

Controls
--------

- The domain menu shows all domains or a single one
- "View" contains rarely changed options: "Hide self" hides the |var-project| application node, and
  the size and the spacing of the nodes can be adjusted
- "Speeds" contains "Show Speeds", which displays the sent and received data rates between the nodes, as
  well as their unit and update interval. The speeds are only available for Cyclone DDS endpoints which
  have enabled Internal/MonitorPort
- "Statistics" opens a panel that compares the nodes by participants, endpoints and topics. With "Show
  Speeds" it also shows the sent and received data rates of each node. Select "Sent" or "Received" to list
  the nodes with the highest data rate first. Clicking a node opens the panel
  at this node
- The buttons in the lower right corner change the zoom, and "Fit" shows the whole graph

Click a node to highlight its connections. Right-click a node to hide it. As long as nodes are hidden,
the toolbar has a button to show them again.

.. image:: ../_static/images/graph_overview.png
