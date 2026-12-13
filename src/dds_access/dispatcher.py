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

from loguru import logger as logging
import datetime
import time
from PySide6.QtCore import qtTrId, Signal, Slot, QThread
from cyclonedds import core
from cyclonedds.util import duration
from cyclonedds.core import SampleState, ViewState, InstanceState
from cyclonedds.topic import Topic
from cyclonedds.sub import Subscriber, DataReader
from cyclonedds.pub import Publisher, DataWriter
from cyclonedds.internal import InvalidSample
from dds_access.dds_listener import DdsListener
from threading import Lock, Event
from queue import SimpleQueue, Empty
from utils.sequence_utils import SequenceMessage
from dds_access.domain_participant_factory import DomainParticipantFactory
from dds_access.datatypes.entity_type import EntityType


class DispatcherThread(QThread):

    onData = Signal(
        str, str, str, bool, str, str, str, str, str, int, str, str, str, str, object
    )
    sequenceWritten = Signal(str, bool, str)
    endpointCreated = Signal(str)
    endpointCreationFailed = Signal(str, str)

    @staticmethod
    def _format_sample_timing(sample_info, received_timestamp_ns):
        source_timestamp_ns = sample_info.source_timestamp

        if source_timestamp_ns <= 0:
            return "-", "-"

        source_time = datetime.datetime.fromtimestamp(
            source_timestamp_ns / 1_000_000_000,
            tz=datetime.timezone.utc
        ).astimezone()
        readable_timestamp = source_time.isoformat(timespec="milliseconds")

        elapsed_ns = received_timestamp_ns - source_timestamp_ns
        if elapsed_ns >= 1_000_000_000:
            elapsed = f"{elapsed_ns / 1_000_000_000:.3f} s"
        elif elapsed_ns >= 1_000_000:
            elapsed = f"{elapsed_ns / 1_000_000:.3f} ms"
        elif elapsed_ns >= 1_000:
            elapsed = f"{elapsed_ns / 1_000:.3f} us"
        elif elapsed_ns >= 0:
            elapsed = f"{elapsed_ns} ns"
        else:
            elapsed = "unavailable (source clock is ahead)"

        return readable_timestamp, elapsed

    def __init__(self, id: str, domain_id: int, topic_name: str, topic_type, qos, entityType, parent=None):
        super().__init__(parent)
        self.listener = DdsListener()
        self.domain_id = domain_id
        self.domain_participant = None
        self.guardCondition = None
        self.running = False
        self.readerData = []
        self.writerIdsByHandle = {}
        self.writerParticipantIdsByHandle = {}
        self.writerData = {}
        self.endpointCommands = SimpleQueue()
        self.sequenceCommands = SimpleQueue()
        self._sequenceHandler = None
        self._sequenceTypeSnapshot = None
        self.endpointGuids = {}
        self.mutex = Lock()
        self.dpSetUpDone = Event()
        self._stopRequested = Event()

        # initial endpoint
        self.entityType = entityType
        self.topic_name = topic_name
        self.topic_type = topic_type
        self.qos = qos
        self.id = id

    @Slot(str, object)
    def write(self, id, data):
        if id in self.writerData:
            logging.debug(f"Write {id} {data}")
            (_, writer, _) = self.writerData[id]
            writer.write(data)
            logging.debug("Write ... DONE")

    @Slot(str, object)
    def writeSequence(self, id, data):
        self.sequenceCommands.put((id, "write", data))
        if self.guardCondition is not None:
            self.guardCondition.set(True)

    @Slot(str, object)
    def disposeSequence(self, id, data):
        self.sequenceCommands.put((id, "dispose", data))
        if self.guardCondition is not None:
            self.guardCondition.set(True)

    def _drainSequenceCommands(self):
        # DDS writes run in run(), not in slots on the QThread's UI-thread QObject.
        while True:
            try:
                id, operation, data = self.sequenceCommands.get_nowait()
            except Empty:
                break
            try:
                if id not in self.writerData:
                    raise RuntimeError(qtTrId("listener.error.writer"))
                writer = self.writerData[id][1]
                if isinstance(data, SequenceMessage):
                    if self._sequenceTypeSnapshot is not data.type_snapshot:
                        from module_handler import DataModelHandler
                        self._sequenceHandler = DataModelHandler.fromTypeSnapshot(data.type_snapshot)
                        self._sequenceTypeSnapshot = data.type_snapshot
                    data = self._sequenceHandler.sampleFromJson(data.topic_type, data.root)
                if operation == "dispose":
                    writer.dispose(data)
                else:
                    writer.write(data)
                self.sequenceWritten.emit(id, True, "")
            except Exception as error:
                self.sequenceWritten.emit(id, False, str(error))

    @Slot(str, object)
    def dispose(self, id, data):
        if id in self.writerData:
            logging.debug(f"Dispose {id} {data}")
            (_, writer, _) = self.writerData[id]
            writer.dispose(data)
            logging.debug("Dispose ... DONE")

    @Slot(str, object)
    def unregisterInstance(self, id, data):
        if id in self.writerData:
            logging.debug(f"Unregister {id} {data}")
            (_, writer, _) = self.writerData[id]
            writer.unregister_instance(data)
            logging.debug("Unregister ... DONE")

    @Slot()
    def deleteAllWriters(self):
        logging.info(f"Delete all writers")  
        for id in self.writerData:
            self.endpointGuids.pop(id, None)
        self.writerData.clear()

    def deleteWriter(self, id: str):
        if id in self.writerData:
            logging.info(f"Delete writer {id}")
            self.endpointGuids.pop(id, None)
            del self.writerData[id]

    @Slot()
    def deleteAllReaders(self):
        logging.info(f"Delete all readers")
        self.guardCondition.set(True)
        for id, tp, sub, rd, readCondition in self.readerData:
            logging.info(f"Delete reader {id} ({tp.name})")
            self.endpointGuids.pop(id, None)
            self.waitset.detach(readCondition)
            del rd
            del sub
            del tp
        self.readerData.clear()
        self.guardCondition.set(False)

    @Slot(str)
    def deleteReader(self, _id: str):
        for i, (readerId, tp, sub, rd, readCondition) in enumerate(self.readerData):
            if readerId == _id:
                logging.info(f"Delete reader {_id} ({tp.name})")
                self.endpointGuids.pop(_id, None)
                self.guardCondition.set(True)
                self.waitset.detach(readCondition)
                del rd
                del sub
                del tp
                del self.readerData[i]
                self.guardCondition.set(False)
                break

    @Slot()
    def addEndpoint(self, id: str, topic_name: str, topic_type, qos, entity_type: EntityType):
        self.endpointCommands.put((id, topic_name, topic_type, qos, entity_type))
        if self.guardCondition is not None:
            self.guardCondition.set(True)

    def _drainEndpointCommands(self):
        while True:
            try:
                command = self.endpointCommands.get_nowait()
            except Empty:
                return
            self._createEndpoint(*command)

    def _createEndpoint(self, id, topic_name, topic_type, qos, entity_type):
        logging.info(f"Add endpoint {id} {topic_name} ...")
        _, topicQos, pubSubQos, endpQos = qos
        try:
            topic = Topic(self.domain_participant, topic_name, topic_type, listener=self.listener, qos=topicQos)

            if entity_type == EntityType.READER:
                subscriber = Subscriber(self.domain_participant, qos=pubSubQos, listener=self.listener)
                reader = DataReader(subscriber, topic, qos=endpQos, listener=self.listener)
                readCondition = core.ReadCondition(reader, SampleState.Any | ViewState.Any | InstanceState.Any)
                self.waitset.attach(readCondition)
                self.readerData.append((id, topic, subscriber, reader, readCondition))
                self.endpointGuids[id] = str(reader.guid)

            elif entity_type == EntityType.WRITER:
                publisher = Publisher(self.domain_participant, qos=pubSubQos, listener=self.listener)
                writer = DataWriter(publisher, topic, qos=endpQos, listener=self.listener)
                self.writerData[id] = (publisher, writer, topic_name)
                self.endpointGuids[id] = str(writer.guid)

            logging.info(f"Add endpoint {topic_name} ... Success")
            self.endpointCreated.emit(id)

        except Exception as e:
            message = f"Failed to create endpoint '{topic_name}': {e}"
            logging.error(message)
            self.endpointCreationFailed.emit(id, message)

    def endpointIdForGuid(self, guid: str):
        # Only endpoints created by this dispatcher can be managed by the UI.
        return next((id for id, key in tuple(self.endpointGuids.items()) if key == guid), "")

    def run(self):
        self.dpSetUpDone.clear()
        try:
            with DomainParticipantFactory.get_participant(self.domain_id) as domain_participant:
                if self._stopRequested.is_set():
                    return
                logging.info(f"Worker thread for domain({str(self.domain_id)}) ...")
                self.running = True
                self.domain_participant = domain_participant
                self.waitset = core.WaitSet(self.domain_participant)
                self.guardCondition = core.GuardCondition(self.domain_participant)
                self.waitset.attach(self.guardCondition)
                logging.info(f"Worker thread is set up domain({str(self.domain_id)})")

                self._createEndpoint(self.id, self.topic_name, self.topic_type, self.qos, self.entityType)

                self.dpSetUpDone.set()

                while self.running and not self._stopRequested.is_set():
                    self.guardCondition.set(False)
                    self._drainEndpointCommands()
                    self._drainSequenceCommands()
                    if not self.running:
                        break
                    amount_triggered = 0
                    try:
                        amount_triggered = self.waitset.wait(duration(infinite=True))
                    except Exception as error:
                        logging.error(f"DDS wait failed in domain {self.domain_id}: {error}")
                    if amount_triggered == 0:
                        continue

                    for (_id, topic, _, readItem, condItem) in self.readerData:
                        try:
                            # Take one sample so a decode failure cannot discard a
                            # batch of otherwise valid samples with it.
                            samples = readItem.take(N=1, condition=condItem)
                            if not samples:
                                continue

                            received_timestamp_ns = time.time_ns()
                            received_monotonic_ns = time.monotonic_ns()
                            received_time = datetime.datetime.fromtimestamp(
                                received_timestamp_ns / 1_000_000_000,
                                tz=datetime.timezone.utc
                            ).astimezone()

                            for sample in samples:
                                logging.trace(f"Received sample: {str(sample)}")
                                sample_data = (
                                    f"{str(sample.key_sample)}"
                                    if isinstance(sample, InvalidSample)
                                    else str(sample)
                                )
                                source_timestamp, transmission_time = self._format_sample_timing(
                                    sample.sample_info,
                                    received_timestamp_ns
                                )
                                publication_handle = sample.sample_info.publication_handle
                                writer_id = self.writerIdsByHandle.get(publication_handle, "-")
                                writer_participant_id = self.writerParticipantIdsByHandle.get(
                                    publication_handle, ""
                                )
                                try:
                                    publication = readItem.get_matched_publication_data(publication_handle)
                                    if publication is not None:
                                        writer_id = str(publication.key)
                                        writer_participant_id = str(publication.participant_key)
                                        self.writerIdsByHandle[publication_handle] = writer_id
                                        self.writerParticipantIdsByHandle[publication_handle] = \
                                            writer_participant_id
                                except Exception:
                                    pass
                                received_timestamp = received_time.isoformat(timespec="milliseconds")
                                self.onData.emit(
                                    _id,
                                    sample_data,
                                    str(sample.sample_info),
                                    sample.sample_info.valid_data,
                                    source_timestamp,
                                    transmission_time,
                                    received_timestamp,
                                    writer_id,
                                    str(readItem.guid),
                                    self.domain_id,
                                    writer_participant_id,
                                    str(topic.typename),
                                    str(topic.name),
                                    str(sample.sample_info.instance_handle),
                                    {"sample": sample.key_sample if isinstance(sample, InvalidSample) else sample,
                                     "received_monotonic_ns": received_monotonic_ns,
                                     "publication_handle": publication_handle,
                                     "domain_id": self.domain_id,
                                     "operation": "write" if sample.sample_info.valid_data else
                                     "dispose" if sample.sample_info.instance_state == InstanceState.NotAliveDisposed else None}
                                )
                        except Exception as error:
                            logging.error(
                                f"DDS receive failed in domain {self.domain_id}, "
                                f"reader {_id}, topic '{topic.name}': {error}"
                            )

                    _id = None
                    readItem = None
                    condItem = None

                logging.info(f"Worker thread for domain({str(self.domain_id)}) ... DONE")
        except Exception as error:
            phase = "run" if self.dpSetUpDone.is_set() else "initialize"
            message = f"Failed to {phase} DDS domain {self.domain_id}: {error}"
            logging.error(message)
            self.endpointCreationFailed.emit(self.id, message)
            while True:
                try:
                    command = self.endpointCommands.get_nowait()
                except Empty:
                    break
                self.endpointCreationFailed.emit(command[0], message)
        finally:
            # The conversion handler is created and destroyed on this DDS worker.
            self._sequenceHandler = None
            self._sequenceTypeSnapshot = None
            self.running = False
            self.dpSetUpDone.set()

    def stop(self):
        logging.info(f"Request to stop worker thread for domain({str(self.domain_id)})")
        self._stopRequested.set()
        self.running = False
        if self.guardCondition is not None:
            self.guardCondition.set(True)

    def isSetUpDone(self) -> bool:
        return self.dpSetUpDone.is_set()
