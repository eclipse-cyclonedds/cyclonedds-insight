..
   Copyright(c) 2024 Sven Trittler

   This program and the accompanying materials are made available under the
   terms of the Eclipse Public License v. 2.0 which is available at
   http://www.eclipse.org/legal/epl-2.0, or the Eclipse Distribution License
   v. 1.0 which is available at
   http://www.eclipse.org/org/documents/edl-v10.php.

   SPDX-License-Identifier: EPL-2.0 OR BSD-3-Clause


Linux Installation
==================

There are two ways to install |var-project| on Linux: using linux artifact or the debian package.

Linux Artifact
--------------

1. Download the |var-project| Linux artifact for your architecture (x64 or arm64)
2. Extract the downloaded archive
3. Run the executable file `./'CycloneDDS Insight'` located in the extracted folder


Debian Package
--------------

1. Download the |var-project| debian package (.deb file, amd64 or arm64)
2. Install the package using the command:

.. code:: bash

  sudo apt install ./<package_name>.deb

3. After installation, you can run |var-project| from debians application menu or by executing `'CycloneDDS Insight'` from any terminal.
