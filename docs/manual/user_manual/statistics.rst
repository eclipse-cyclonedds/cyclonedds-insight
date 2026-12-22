..
   Copyright(c) 2024 Sven Trittler

   This program and the accompanying materials are made available under the
   terms of the Eclipse Public License v. 2.0 which is available at
   http://www.eclipse.org/legal/epl-2.0, or the Eclipse Distribution License
   v. 1.0 which is available at
   http://www.eclipse.org/org/documents/edl-v10.php.

   SPDX-License-Identifier: EPL-2.0 OR BSD-3-Clause


Statistics
==========

|var-project-short| includes a integration with |var-core-project-short| statistics interface.
This allows you to view real-time statistics about the DDS system like

- Sent bytes
- Received bytes
- Sent and received bytes per second
- Samples per second
- Samples that the application has not read yet
- How often and how long writers were blocked by slow readers
- Discarded bytes
- Retransmitted bytes, total retransmissions and samples that could no longer be retransmitted
- Acknowledgements
- Total reliable readers
- and more...

This feature is specific to |var-core-project-short| and is not available for other DDS implementations.
All |var-core-project-short| based applications in the DDS system need to have statistics enabled to gather complete data.
To enable statistics in |var-core-project-short| applications, enable the "Internal/MonitorPort" in the XML configuration file of each application.

General
-------

1. Navigate to the "Statistics" tab in the main view
2. Choose the time range and how the data is grouped (domain, host, process, participant, topic or writer)
3. Select "Start"

Grouped by writer, the values of readers are listed for each reader. Discarded bytes are listed for the
process that discarded them, or for the writer that sent them when grouped by writer.

All endpoints are requested at the same time, so that one that does not answer does not delay the others.
"Endpoints" shows how many of them answer and lists the others with the reason. Short interruptions are bridged with
the last known values. After about 15 seconds, or three update intervals if that is longer, the values of the
endpoint are missing in the charts, also in the sums of its topics, hosts and domains, until it answers again.

"Unit" sets the unit of all values in bytes and bytes per second, from B to PB (1 KB is 1024 B). "Automatic" selects a suitable
one for each chart and each value.

The tip below a chart explains how to interpret its values, for example what it means when a value keeps growing.

"Values" below a chart opens a table with the latest values, the largest first. Click "Name" or
"Value" to sort by that column and click again to reverse the order, for example
to find the writers that send the most or the least data. The eye hides or shows a
line in this chart only, the eye in the heading does so for all of its lines, and
the dot changes the color in all charts. "Export CSV" saves the data of
that chart, always in bytes or bytes per second.

To compare charts, drag them next to each other by their title. The eye at the top right of a chart
hides it, "Charts" selects which charts are shown;
the fewer there are, the more width each of them gets. Hidden charts continue to collect data. "Reset order"
restores the original order.

The button at the top right of a chart enlarges it to the whole view. Click it again or
press Escape to return to all charts.

"Marker" adds a named line to all charts at the current time. The menu at the
right end of the toolbar contains the update interval, the size of the charts and
the option to remove all markers. The charts are arranged side by side as far as
the width allows.

.. image:: ../_static/images/statistics.png
