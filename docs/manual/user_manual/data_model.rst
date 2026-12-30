..
   Copyright(c) 2026 Sven Trittler

   This program and the accompanying materials are made available under the
   terms of the Eclipse Public License v. 2.0 which is available at
   http://www.eclipse.org/legal/epl-2.0, or the Eclipse Distribution License
   v. 1.0 which is available at
   http://www.eclipse.org/org/documents/edl-v10.php.

   SPDX-License-Identifier: EPL-2.0 OR BSD-3-Clause


Data model
==========

The "Data Model" section on the left lists the data types that are available as topics.
Readers and writers for them can be created with a click on a type.

Importing IDL files
-------------------

1. Press "+" in the "Data Model" section, or drop IDL files or folders on the window
2. Add files with "Add files..." or all IDL files of a folder and its subfolders with "Add folder..."
3. Press "Import"

The import runs in the background. With "Continue in background" the dialog closes and the
progress is shown in the "Data Model" section. Imported types are kept and loaded again
with the next start.

Files that cannot be compiled stay in the list together with the message of the compiler.
All other files are imported.

Included files
--------------

Files that are included by the selected files are found and imported automatically, if they are

* next to the including file, or below one of the folders above it, for example
  ``builtin_interfaces/msg/Time.idl`` for ``share/rosgraph_msgs/msg/Clock.idl`` in ``share``
* among the other files of the import, even if the folders of the include do not exist
* part of an earlier import

For all others, add the folder that the include is relative to under "Include folders" in the
options of the compiler.

Options of the compiler
-----------------------

The options of ``idlc`` can be changed below the list of files. They are saved for the next
import, and "Reset options" restores the defaults.

.. list-table::
   :header-rows: 1

   * - Option
     - Argument
   * - Default extensibility
     - ``-x final``, ``-x appendable`` or ``-x mutable``
   * - Case-sensitive names
     - ``-f case-sensitive``
   * - Only types with @topic are topics
     - ``-n true``
   * - Always use #pragma keylist
     - ``-f keylist``
   * - Legacy member IDs for unions
     - ``-f legacy-union-member-ids``
   * - Macros
     - ``-D``, separated by spaces
   * - Include folders
     - ``-I``
   * - Additional arguments
     - Any other argument, except those that decide what is generated and where to
       (``-l``, ``-o``, ``-b``, ``-p``, ``-E``, ``-S``, ``-h`` and ``-v``)

To change the options of types that are imported already, import their files again. Existing
readers and writers keep the previous type, create them again to use the new one.
