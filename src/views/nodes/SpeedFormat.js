.pragma library

/*
 * Copyright(c) 2024 Sven Trittler
 *
 * This program and the accompanying materials are made available under the
 * terms of the Eclipse Public License v. 2.0 which is available at
 * http://www.eclipse.org/legal/epl-2.0, or the Eclipse Distribution License
 * v. 1.0 which is available at
 * http://www.eclipse.org/org/documents/edl-v10.php.
 *
 * SPDX-License-Identifier: EPL-2.0 OR BSD-3-Clause
*/

const units = ["B/s", "KB/s", "MB/s", "GB/s", "TB/s", "PB/s"]

// An empty unit selects a suitable one for the value.
function format(bytesPerSecond, unit) {
    let index = units.indexOf(unit)
    if (index < 0)
        for (index = 0; index < units.length - 1 && bytesPerSecond >= Math.pow(1024, index + 1);)
            ++index
    return (bytesPerSecond / Math.pow(1024, index)).toFixed(2) + " " + units[index]
}
