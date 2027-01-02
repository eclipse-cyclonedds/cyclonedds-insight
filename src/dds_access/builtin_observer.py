"""
 * Copyright(c) 2024 Sven Trittler
 *
 * This program and the accompanying materials are made available under the
 * terms of the Eclipse Public License v. 2.0 which is available at
 * http://www.eclipse.org/legal/epl-2.0, or the Eclipse Distribution License
 * v. 1.0 which is available at
 * http://www.eclipse.org/org/documents/edl-v10.php.
 *
 * SPDX-License-Identifier: EPL-2.0 OR BSD-3-Clause
"""

import sys
from loguru import logger as logging
from queue import Queue
from threading import Event
from PySide6.QtCore import QThread
from cyclonedds import core, builtin, internal
from cyclonedds.util import duration
from cyclonedds.builtin import DcpsEndpoint, DcpsParticipant, DcpsTopic
from cyclonedds.core import Qos, Policy
from cyclonedds.topic import Topic
from cyclonedds.sub import Subscriber, DataReader
from dds_access.datatypes.ospl import kernelModule
from dds_access.datatypes.ospl.utils import from_ospl
from typing import Tuple
from dds_access.domain_participant_factory import DomainParticipantFactory
from dds_access.datatypes.entity_type import EntityType


IGNORE_TOPICS = [
                # DDS-Spec
                "DCPSParticipant", "DCPSPublication", "DCPSSubscription",
                # OSPL-BuiltIn-Topics
                "CMParticipant", "CMDataReader", "CMDataWriter", "CMSubscriber", "CMPublisher",
                "DCPSTopic", "DCPSType", "DCPSHeartbeat", "DCPSCandMCommand", "DCPSDelivery"]


class BuiltInDataItem():

    def __init__(self):
        # Participants
        self.new_participants: Tuple[int, DcpsParticipant] = []
        self.remove_participants: Tuple[int, DcpsParticipant] = []
        self.update_participants: Tuple[int, DcpsParticipant] = []

        # Topics
        self.new_topics: Tuple[int, DcpsTopic] = []

        # Endpoints
        self.new_endpoints: Tuple[int, DcpsEndpoint, EntityType] = []
        self.remove_endpoints: Tuple[int, DcpsEndpoint] = []


class BuiltInObserver(QThread):

    def __init__(self, domain_id: int, queue: Queue, on_ready, on_failure):
        """on_ready() and on_failure(detail) are called in this thread."""
        super().__init__()
        self.domain_id = domain_id
        self.queue = queue
        self.on_ready = on_ready
        self.on_failure = on_failure
        self.running = False
        self.guardCondition = None
        self._stop_requested = Event()

    def stop(self):
        self._stop_requested.set()
        self.running = False
        guard = self.guardCondition
        if guard is not None:
            try:
                guard.set(True)
            except Exception:
                logging.exception("Builtin observer domain {}: could not wake observer during shutdown",
                                  self.domain_id)

    def run(self):
        logging.info(f"builtin_observer({self.domain_id}) ...")
        self.running = not self._stop_requested.is_set()
        retry_delay = 1
        try:
            while self.running:
                try:
                    self._run_session()
                    break
                except Exception as error:
                    if self._stop_requested.is_set():
                        break
                    logging.exception(
                        "Builtin observer domain {}: initialization/session failed; retrying in {} seconds. "
                        "Check DDS configuration and Local Network permission if this persists.",
                        self.domain_id, retry_delay)
                    self.on_failure(str(error))
                finally:
                    self.guardCondition = None

                # Wait outside the exception handler so failed session objects
                # and their traceback can be released before retrying.
                if self._stop_requested.wait(retry_delay):
                    break
                retry_delay = min(retry_delay * 2, 10)
        finally:
            self.running = False
            self.guardCondition = None
            logging.info(f"builtin_observer({self.domain_id}) ... DONE")

    def _run_session(self):
        participant = DomainParticipantFactory.get_participant(self.domain_id)
        with participant as domain_participant:

            waitset = core.WaitSet(domain_participant)

            self.guardCondition = core.GuardCondition(domain_participant)
            waitset.attach(self.guardCondition)

            rdp = builtin.BuiltinDataReader(domain_participant, builtin.BuiltinTopicDcpsParticipant)
            rcp = core.ReadCondition(
                rdp, core.SampleState.Any | core.ViewState.Any | core.InstanceState.Any)
            waitset.attach(rcp)

            rdw = builtin.BuiltinDataReader(domain_participant, builtin.BuiltinTopicDcpsPublication)
            rcw = core.ReadCondition(
                rdw, core.SampleState.Any | core.ViewState.Any | core.InstanceState.Any)
            waitset.attach(rcw)

            rdr = builtin.BuiltinDataReader(domain_participant, builtin.BuiltinTopicDcpsSubscription)
            rcr = core.ReadCondition(
                rdr, core.SampleState.Any | core.ViewState.Any | core.InstanceState.Any)
            waitset.attach(rcr)

            if internal.feature_topic_discovery:
                rdt = builtin.BuiltinDataReader(domain_participant, builtin.BuiltinTopicDcpsTopic)
                rct = core.ReadCondition(rdt, core.SampleState.Any | core.ViewState.Any | core.InstanceState.Any)
                waitset.attach(rct)

            # OpenSplice-BuiltIn
            sys.modules["kernelModule"] = kernelModule
            ospl_qos = Qos(
                Policy.Ownership.Shared,
                Policy.Durability.TransientLocal,
                Policy.Reliability.Reliable(max_blocking_time=duration(milliseconds=0)),
                Policy.History.KeepAll,
                Policy.Partition(partitions=["__BUILT-IN PARTITION__"]),
                Policy.EntityName(name="CMParticipantReader"),
                Policy.DataRepresentation(use_cdrv0_representation=True, use_xcdrv2_representation=False))
            ospl_topic = Topic(domain_participant, "CMParticipant", kernelModule.v_participantCMInfo, qos=ospl_qos)
            ospl_subscriber = Subscriber(domain_participant, qos=ospl_qos)
            ospl_reader = DataReader(ospl_subscriber, ospl_topic, qos=ospl_qos)
            ospl_read_condition = core.ReadCondition(ospl_reader, core.SampleState.Any | core.ViewState.Any | core.InstanceState.Any)
            waitset.attach(ospl_read_condition)

            self.on_ready()
            while self.running:

                amount_triggered = 0
                try:
                    amount_triggered = waitset.wait(duration(infinite=True))
                except Exception:
                    if self.running:
                        logging.exception("Builtin observer domain {}: wait failed; retrying", self.domain_id)
                        self.msleep(100)
                    continue
                if not self.running:
                    break
                if amount_triggered == 0:
                    continue

                dataItem = BuiltInDataItem()

                try:
                    for p in rdp.take(condition=rcp):
                        if p.sample_info.sample_state == core.SampleState.NotRead and p.sample_info.instance_state == core.InstanceState.Alive:
                            logging.trace(str(p))
                            dataItem.new_participants.append((self.domain_id, p))
                        elif p.sample_info.instance_state == core.InstanceState.NotAliveDisposed:
                            dataItem.remove_participants.append((self.domain_id, p))

                    for pub in rdw.take(condition=rcw):
                        if pub.sample_info.sample_state == core.SampleState.NotRead and pub.sample_info.instance_state == core.InstanceState.Alive:
                            if pub.topic_name not in IGNORE_TOPICS:
                                logging.trace(str(pub))
                                dataItem.new_endpoints.append((self.domain_id, pub, EntityType.WRITER))
                        elif pub.sample_info.instance_state == core.InstanceState.NotAliveDisposed:
                            dataItem.remove_endpoints.append((self.domain_id, pub))

                    for sub in rdr.take(condition=rcr):
                        if sub.sample_info.sample_state == core.SampleState.NotRead and sub.sample_info.instance_state == core.InstanceState.Alive:
                            if sub.topic_name not in IGNORE_TOPICS:
                                logging.trace(str(sub))
                                dataItem.new_endpoints.append((self.domain_id, sub, EntityType.READER))
                        elif sub.sample_info.instance_state == core.InstanceState.NotAliveDisposed:
                            dataItem.remove_endpoints.append((self.domain_id, sub))

                    if internal.feature_topic_discovery:
                        for topic in rdt.take(condition=rct):
                            if topic.sample_info.sample_state == core.SampleState.NotRead and topic.sample_info.instance_state == core.InstanceState.Alive:
                                if topic.topic_name not in IGNORE_TOPICS:
                                    logging.trace(str(topic))
                                    dataItem.new_topics.append((self.domain_id, topic))
                            elif topic.sample_info.instance_state == core.InstanceState.NotAliveDisposed:
                                pass # topics are automatically removed when last endpoint is gone

                    for ospl_participant in ospl_reader.take(condition=ospl_read_condition):
                        if ospl_participant.sample_info.sample_state == core.SampleState.NotRead and ospl_participant.sample_info.instance_state == core.InstanceState.Alive:
                            p_update = from_ospl(ospl_participant)
                            if p_update:
                                dataItem.update_participants.append((self.domain_id, p_update))

                except Exception:
                    if self.running:
                        logging.exception("Builtin observer domain {}: discovery read failed; skipping this cycle",
                                          self.domain_id)
                        self.msleep(100)
                finally:
                    # take() consumes samples: preserve successful reads even if a
                    # later reader or sample conversion fails in the same cycle.
                    if any(vars(dataItem).values()):
                        self.queue.put(dataItem)
