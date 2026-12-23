/*
 * Copyright(c) 2026 Sven Trittler
 *
 * This program and the accompanying materials are made available under the
 * terms of the Eclipse Public License v. 2.0 which is available at
 * http://www.eclipse.org/legal/epl-2.0, or the Eclipse Distribution License
 * v. 1.0 which is available at
 * http://www.eclipse.org/org/documents/edl-v10.php.
 *
 * SPDX-License-Identifier: EPL-2.0 OR BSD-3-Clause
*/

import QtQuick

import "qrc:/src/views"

// Framed area for related content, also the background of popups. Use it instead of
// a plain Rectangle, so that every theme gets the edges it wants.
Rectangle {
    radius: Constants.cardRadius
    color: Constants.cardBackgroundColor(rootWindow.isDarkMode)
    border.width: 1
    border.color: Constants.designBorderColor(rootWindow.isDarkMode)

    Bevel {}
}
