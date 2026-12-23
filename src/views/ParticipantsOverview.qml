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
    id: participantsOverview
    proxy: participantModelProxy
    isTopic: index => participantModelProxy.getIsTopic(index)

    // Keeps the numbers of an open host or process up to date.
    Connections {
        target: participantModelProxy
        function onSourceChanged() {
            if (!summaryTimer.running)
                summaryTimer.start()
        }
    }
    Timer {
        id: summaryTimer
        interval: 500
        onTriggered: {
            const index = participantsOverview.selectionModel.currentIndex
            if (childView && childView === participantsOverview.details
                    && (participantModelProxy.getIsHost(index) || participantModelProxy.getIsProcess(index)))
                childView.summary = participantModelProxy.getNodeSummary(index)
        }
    }

    delegate: EntityTreeRow {
        kind: model.is_domain ? "domain"
              : model.is_host ? "host"
              : model.is_process ? "process"
              : model.is_participant ? "participant"
              : model.is_topic ? "topic" : "endpoint"
        text: model.is_domain ? qsTrId("entity.domain.value").arg(model.display)
              : model.is_reader ? qsTrId("entity.reader.label.value").arg(model.display)
              : model.is_writer ? qsTrId("entity.writer.label.value").arg(model.display)
              : model.display ?? ""
    }

    onRowSelected: index => {
        console.log("Selection changed to:", index);
        const domainId = participantModelProxy.getDomain(index)
        const name = participantModelProxy.getName(index)
        if (participantModelProxy.getIsRowDomain(index)) {
            showDomainView(domainId)
        } else if (participantModelProxy.getIsHost(index)) {
            showHostView(domainId, participantModelProxy.getNodeSummary(index))
        } else if (participantModelProxy.getIsProcess(index)) {
            showProcessView(domainId, participantModelProxy.getNodeSummary(index))
        } else if (participantModelProxy.getIsParticipant(index)) {
            showParticipantView(domainId, name, participantModelProxy.getVendorName(index))
        } else if (participantModelProxy.getIsTopic(index)) {
            showTopicEndpointView(domainId, name)
        } else if (participantModelProxy.getIsEndpoint(index)) {
            showEndpointView(domainId, name, participantModelProxy.getEndpointTopicName(index), participantModelProxy.getIsWriter(index))
        } else {
            console.log("Nothing found, clear view.")
            clearView()
        }
    }
    onDomainRemovalRequested: domainId => sideView.requestDomainRemoval(domainId)
    onEndpointRequested: (domainId, topicName, entityType) => createEndpointForTopic(domainId, topicName, entityType)
}
