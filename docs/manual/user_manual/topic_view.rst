..
   Copyright(c) 2024 Sven Trittler

   This program and the accompanying materials are made available under the
   terms of the Eclipse Public License v. 2.0 which is available at
   http://www.eclipse.org/legal/epl-2.0, or the Eclipse Distribution License
   v. 1.0 which is available at
   http://www.eclipse.org/org/documents/edl-v10.php.

   SPDX-License-Identifier: EPL-2.0 OR BSD-3-Clause


Topic View
==========

This view is the default view when starting |var-project|, it shows all discovered DDS Topics in the sidebar on the left side.
By selecting a Topic, the main area under "details" shows information about the selected Topic, including topic name, type, publishers, subscribers, partitions.
Each datareader and datawriter shows its process, host, addresses, key and partitions. Click a partition to
mark all matching readers and writers. Point at the info button to preview all information including the QoS
settings, or click the reader or writer to open it in a window.

Right-click a reader or writer to create a reader or writer for the selected
topic. The creation dialog uses the topic's discovered types. It starts with the
QoS of the endpoint, including its partitions. Policies that the endpoint does not announce have
their default value, and **Reset all** returns to the defaults. For endpoints added
through Listener or Tester, the menu also offers **Delete endpoint**. Deleting an
endpoint here also removes it from Listener or Tester, including writer sequence
references. Endpoints from the Shapes demo or other applications cannot be deleted.

If you open the creation dialog for a topic instead, it starts with the default QoS. Select one
of the topic's endpoints under **Use QoS of** to use its QoS, or **Default** to return to the
default values. The policies on the **Topic** tab stay as they are. Endpoints with the same QoS
share one entry.

The creation dialog lists the QoS policies with the most used ones first. Policies that
differ from their default are highlighted. The arrow next to a policy resets it, **Reset all**
resets every policy.

Endpoints that |var-project| itself has created, in Listener, Tester or the Shapes demo,
have a violet accent and a **This process** badge.
These markers are also visible without hovering. QoS mismatch warnings remain
visible independently of the ownership markers.

Compare two endpoints
---------------------

If a reader receives no data, compare it with the writer. Select **Compare** at the top right and click the two
endpoints, or right-click an endpoint, select **Compare with…** and click the second one. The second endpoint can
be in another topic or domain; select it in the sidebar in between.

The window tells whether the two match and, if not, which settings prevent it. The table shows the differences,
with the causes in red on top; clear **Only differences** to see all values. If the types differ, the window says
so in yellow: the endpoints then only match if the types are compatible, which Insight cannot check. Data also needs a working
network, and a reader with durability Volatile only gets data written after the two have matched. The window shows
the endpoints as they were when you selected them.

.. image:: ../_static/images/cyclonedds-insight.png

Automatic domain discovery
--------------------------

Open the **+** menu next to **Domains** in the sidebar and select **Automatically discover domains**
to open the discovery popup. Choose **Start search** to begin. The search
checks each domain ID from 0 to 232 once, in ascending order, with up to eight
domains checked at once. Each domain is observed for up to 3.8 seconds; a
found domain finishes immediately.
The first participant starts immediately; only the initial group of up to eight
participants starts one second apart. After this startup, free slots are refilled
immediately. Existing probes keep running during startup. A full search takes
roughly two minutes, depending on DDS setup and cleanup time. Already joined domains are skipped.
Progress and results stay in the popup, leaving the topic and participant views
unchanged. The progress bar counts every finished check, including domains
without a response. There is no second pass or hidden work after 233 / 233. The full range has 233 domain
IDs. Already joined domains are counted as completed immediately: for example,
two connected domains start at 2 of 233 and are not probed again.

The popup dims the background, like the Add domain window. Choose **Hide**,
press Escape, or click outside to dismiss it while the search continues in the
background.
Reopen it from the same menu to see its progress and results. The stop icon to
the right of the progress bar stops the search. The elapsed time beside the bar
continues while the popup is hidden and freezes when the search ends. Starting
a new search resets it to 00:00.

Only newly found, unjoined domains appear in the results list. Joined
domains disappear from the list and remain counted in the progress. Use a row's
**Join** button for one domain. **Join all** requests all currently found unjoined
domains.

Joining briefly pauses an active search and releases its temporary participants.
The search then continues automatically, keeping its progress and results.
Domains are joined one at a time, waiting for native initialization before
advancing. Initialization failures are reported in the error center. Discovery never
joins every result automatically.

A domain without a response may still be active, for example when its network
peers are unreachable or discovery is delayed. There is no overall time limit:
the search checks the full range unless you choose **Stop**. If a probe fails, the popup shows an incomplete search and
the error center lists the affected domain IDs and available DDS diagnostics.
You can retry the search or add a known domain ID explicitly.
