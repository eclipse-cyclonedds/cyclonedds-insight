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

import QtQuick

import "qrc:/src/views/elements"

EntityTree {
    proxy: treeModelProxy
    isTopic: index => treeModelProxy.getIsRowTopic(index)

    delegate: EntityTreeRow {
        kind: model.is_domain ? "domain" : "topic"
        text: model.is_domain ? qsTrId("entity.domain.value").arg(model.display) : model.display ?? ""
        hasWarning: !!model.has_qos_mismatch
    }

    onRowSelected: index => {
        console.log("Selection changed to:", index);
        if (treeModelProxy.getIsRowDomain(index)) {
            showDomainView(treeModelProxy.getDomain(index))
        } else if (treeModelProxy.getIsRowTopic(index)) {
            showTopicEndpointView(treeModelProxy.getDomain(index), treeModelProxy.getName(index))
        } else {
            console.log("Nothing found, clear view.")
            clearView()
        }
    }
    onDomainRemovalRequested: domainId => sideView.requestDomainRemoval(domainId)
    onEndpointRequested: (domainId, topicName, entityType) => createEndpointForTopic(domainId, topicName, entityType)
}
