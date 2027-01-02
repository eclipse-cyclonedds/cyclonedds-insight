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
3. Select "New project" and enter a name, or select "Existing project" to add the files to it.
   The name of an added folder is suggested
4. Press "Import"

The import runs in the background. With "Continue in background" the dialog closes and the
progress is shown in the "Data Model" section. Imported types are kept and loaded again
with the next start.

Files that cannot be compiled stay in the list together with the message of the compiler.
All other files are imported.

Every import compiles all files of the project again, so that all types match when a file
has changed. An import that is cancelled does not change the project.

Projects
--------

The types are grouped by project, for example one for each system you work with. Everything that
was imported before there were projects is in the "Default project", as
are single files that you import without choosing a project. You can rename it like any other project.

* Click on a project to collapse or expand it
* Use the up and down arrow keys to move through the list. The right arrow key expands a project
  or goes to its first type, the left one collapses it or goes from a type to its project
* Use the switch to deactivate or activate a project. The types of a deactivated project are
  not listed and not loaded at the next start, but its files are kept. Existing readers and
  writers continue to work. An activated project stays collapsed until you click on it
* The menu of a project adds IDL files to it, renames it or removes it

Two projects can have modules with the same name. Types with the same name have to be the same
in all active projects. If they differ, the project that was activated or imported last is
deactivated, and a message names these types.

To use several versions of the same data model, import each one into its own project, for example
"v1" and "v2". To change the version, turn off the active project first, then turn on the other
one. Create the readers and writers again afterwards, as existing ones keep their type.

Types that were not imported but received from another DDS application are listed below
"From the network".

Included files
--------------

Files that are included by the selected files are found and imported automatically, if they are

* next to the including file, or below one of the folders above it, for example
  ``builtin_interfaces/msg/Time.idl`` for ``share/rosgraph_msgs/msg/Clock.idl`` in ``share``
* among the other files of the import, even if the folders of the include do not exist
* part of an earlier import into the same project

For all others, add the folder that the include is relative to under "Include folders" in the
options of the compiler.

Options of the compiler
-----------------------

The options of ``idlc`` can be changed below the list of files. Each project has its own options,
which apply to all of its files. They are saved with the project, and "Reset options" restores the
defaults. To change only the options, choose the project, change them and press "Import" without
adding any files.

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

Existing readers and writers keep the previous type, create them again to use the new one.
