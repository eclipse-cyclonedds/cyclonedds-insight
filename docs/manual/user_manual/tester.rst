..
   Copyright(c) 2024 Sven Trittler

   This program and the accompanying materials are made available under the
   terms of the Eclipse Public License v. 2.0 which is available at
   http://www.eclipse.org/legal/epl-2.0, or the Eclipse Distribution License
   v. 1.0 which is available at
   http://www.eclipse.org/org/documents/edl-v10.php.

   SPDX-License-Identifier: EPL-2.0 OR BSD-3-Clause


Tester
======

The tester can be used to simulate DDS data flow in the system.

General
-------

1. From the data model list on the left select the desired topic and create a writer
2. The "Tester" tab opens with the new writer selected as soon as it is ready
3. Enter the data to be sent and press "write"

.. image:: ../_static/images/tester.png

Presets
-------

To quickly test data flow, presets can be used to create multiple writers with predefined data.
Use the "Import" and "Export" buttons to share presets between different |var-project| instances.
Exporting a single sequence also includes every referenced writer with its
configuration and all message data in the same file. Each writer is included once.

Record/Replay exports can also be imported through the Tester's normal Import
button to edit their messages, writers and sequences. The file format is shared
with the Replay tab. Recording writers are hidden by default, leaving the imported
sequence visible. Hidden writers remain available for sequence playback and editing.

Opening the preset selector shows a search field above the list. The list is filtered while
typing and shows the presets whose name contains all entered words, in any order. Select an
entry with a click, or with the arrow keys and Enter. Escape closes the list without changing
the selection.

Use Preset actions > Hide preset to remove a preset from the selector. Enable
Show hidden presets to include hidden entries (shown in italics), then select an
entry and use Unhide preset to make it visible permanently. This also works if
all presets are hidden. Hiding a writer does not stop it.

Exports preserve each preset's hidden state. The export option Hide exported
presets on import marks every exported preset, including sequence dependencies,
as hidden without changing the current session. Export all includes hidden
presets. Older files without a ``hidden`` flag are imported visibly. The dedicated
Replay tab keeps its recording separate from Tester presets.

Import and export show a loading view immediately while the file is processed.
Wait for completion before editing presets or starting playback. An import only
selects the recorded sequence after it succeeds. For large imports, message
editors are prepared when opened; all messages and sequence steps are retained.

Replay
------

Click **Replay** at the top right of the window to open a new replay tab named after
the recording file. Each import opens its own tab; no replay tab is shown before
an import succeeds.
Loading never sends messages.
Play sends the recording in order, preserving Write/Dispose operations. Stop cancels subsequent steps; the current DDS operation is
allowed to finish. Progress shows completed steps. Playback starts from the
beginning each time.

Below the playback controls, the tab lists every step of the selected sequence
with its message, a Dispose marker where applicable, and the time at which it
is sent after playback starts. During playback the current step is highlighted and the
list follows it. Uncheck a step, or click its row, to skip it; the checkbox in
the list header selects or clears all steps. Steps cannot be changed while
playback is running.

Timing selects how far apart the steps are sent. Fixed interval, the default,
sends the checked steps a set number of milliseconds apart (100 ms unless
changed). Original timing reproduces the recorded intervals; skipped steps keep
their place in the recorded timeline, so the time between the remaining steps
matches the recording.

Play first creates any of the recording's writers that are not running yet and
then pauses for half a second before sending, so that DDS discovery can
connect them to readers. When all writers are already running, playback starts
immediately. If a file contains several sequences, select
the sequence to play. Playback controls and loading are disabled while a current
DDS operation is finishing. A failed import keeps the previous recording.

Each replay tab has its own writers and does not add presets to the Tester.
Close a replay tab using its small X. Closing stops playback, waits for any
current DDS operation to finish, and releases that tab's writers. Other replay
tabs remain open. Clearing Tester presets does not remove Replay writers. To edit
the same recording, import the file with the Tester's Import button.

Sequences
---------

Use Edit sequence to add and remove steps. Each step references message data and
has its own Write or Dispose operation and a delay in milliseconds. The delay is
the time since the preceding step. Move steps up or down to change their order;
their operation, delay and selection move with them. The same message can be used
in several steps with different operations. Imported recording delays preserve
the recorded receive-time gaps. New steps and older string-based sequences use
zero delay by default.

Select steps with their checkboxes or use Select all / Deselect all. Choose
Use sequence delays to honor the stored delays, or Fixed interval to use one
interval for every selected step without changing the stored values. The first
selected step is sent immediately. In sequence-delay mode, delays from skipped
steps remain part of the gap between selected steps.

Play prepares any required writers and executes the selected steps. The current
step is highlighted and progress is shown below the editor. Stop cancels later
steps, while any current DDS operation finishes before another playback can
start. Editing is disabled during preparation and playback. Each step also has
a send button that executes it immediately, independently of the selection.
Prepared writers remain active and are reused by subsequent playback.

Large sequences are prepared in short batches so Stop remains available during
preparation. DDS endpoint initialization, message conversion and sending run on
the DDS worker; replay does not build message editors on the GUI thread.

Enable Repeat before pressing Play to run the selected steps continuously. Repeat
is off by default and does not affect a step's individual send button. Each pass
uses the same writers, operations and timing settings. The fixed interval also
applies between passes. With sequence delays, the first step's delay and any
skipped leading or trailing delays are retained between passes. Progress resets
for each pass. Stop cancels repetition after any current DDS operation finishes.

The individual Write, Dispose and Unregister buttons on a writer still execute
the selected action explicitly.

Sequence JSON
-------------

The complete steps are stored in ``sequence_steps``. The ``sequence_items`` string
list is generated from Write steps only, so older Tester versions execute those
writes and skip Dispose steps. New versions use ``sequence_steps`` whenever that
field exists, even if empty. Older presets containing only ``sequence_items`` are
converted to Write steps with zero delays. Unknown extra step properties are
preserved when editing, duplicating and exporting sequences.

This example writes a message, waits 250 ms and disposes the same instance::

    "sequence_items": ["msg-1"],
    "sequence_steps": [
        {"message_id": "msg-1", "operation": "write", "delay_ms": 0},
        {"message_id": "msg-1", "operation": "dispose", "delay_ms": 250}
    ]
