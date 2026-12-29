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

from PySide6.QtCore import Qt, QModelIndex, QAbstractListModel, Qt, QByteArray
from PySide6.QtCore import QObject, Signal, Slot, QThread
from loguru import logger as logging
import typing
import time
import uuid
from dds_access.dispatcher import DispatcherThread
from dds_access.dds_data import DdsData
from dds_access import dds_utils
from dds_access.qos_provider_utils import (
    get_qos_provider_keys,
    load_qos_from_provider,
)
from cyclonedds.core import Qos, Policy
from cyclonedds.util import duration
from dds_access.datatypes.entity_type import EntityType
from module_handler import DataModelHandler
from dds_access.datatypes import ishape
from cyclonedds import core

from cyclonedds.topic import Topic
from cyclonedds.pub import Publisher, DataWriter
from cyclonedds.sub import Subscriber, DataReader
from cyclonedds.domain import DomainParticipant
from cyclonedds.core import SampleState, ViewState, InstanceState
import math
import random


class ShapesDemoModel(QAbstractListModel):

    NameRole = Qt.UserRole + 1
    QosRole = Qt.UserRole + 2

    shapeUpdateSignale = Signal(str, str, str, int, int, int, float, int, bool, bool)
    qosProviderError = Signal(str)

    def __init__(self, parent=typing.Optional[QObject]) -> None:
        super().__init__()
        self.parent = parent
        self.domain_participants = {}
        self.threads = []
        self.publishInfos = None
        self.subscribeInfos = None

    def getParticipant(self, domain_id):
        if domain_id not in self.domain_participants:
            self.domain_participants[domain_id] = DomainParticipant(domain_id)

        return self.domain_participants[domain_id] 

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole) -> typing.Any:
        if not index.isValid():
            return None
        row = index.row()

        thread = self.threads[row][1]
        endpTypeName = "Reader"
        color = ""
        if isinstance(thread, ShapeDynamicThread):
            endpTypeName = "Writer"
            color = thread.color

        if role == self.NameRole:
            return f"{endpTypeName} {self.threads[row][1].topic_name} {color}"
        elif role == self.QosRole:
            split = ""
            threadQos = thread.topicQos + thread.pubSubQos + thread.endpQos
            for idx, q in enumerate(threadQos):
                split += "  " + str(q)
                if idx < len(threadQos) - 1:
                    split += "\n"
            return split
        return None

    def roleNames(self) -> typing.Dict[int, QByteArray]:
        return {
            self.NameRole: b'name',
            self.QosRole: b'qos'
        }

    def rowCount(self, index: QModelIndex = QModelIndex()) -> int:
        return len(self.threads)

    @Slot(int)
    def removeItem(self, index):
        if index >= 0 and index < len(self.threads):
            self.beginRemoveRows(QModelIndex(), index, index)
            self.threads[index][1].stop()
            self.threads[index][1].wait()
            del self.threads[index]
            self.endRemoveRows()

    @Slot(str, str, int, int, float, int, int)
    def setPublishInfos(self, shapeType: str, color: str, size: int, speed: int, rotation: float, rotationSpeed: int, fillKind: int):
        self.publishInfos = (shapeType, color, size, speed, rotation, rotationSpeed, fillKind)

    def publish(self, qos, domain_id):
        (shapeTypeRaw, colorRaw, size, speed, rotation, rotationSpeed, fillKind) = self.publishInfos

        if shapeTypeRaw == "<<ALL>>":
            shapeTypes = ["Circle", "Square", "Triangle"]
        else:
            shapeTypes = [shapeTypeRaw]

        self.beginResetModel()

        for shapeType in shapeTypes:
            if colorRaw == "<<ALL>>":
                colors = ["Red", "Blue", "Green", "Yellow", "Orange", "Cyan", "Magenta", "Purple", "Gray", "Black"]
            else:
                colors = [colorRaw]

            for color in colors:
                id = str(uuid.uuid4())
                writerShapeThread = ShapeDynamicThread(
                    self.getParticipant(domain_id), qos, shapeType, color.upper(), size, speed, rotation, rotationSpeed, fillKind)
                writerShapeThread.onData.connect(self.onData, Qt.ConnectionType.QueuedConnection)
                writerShapeThread.start()

                self.threads.append((id, writerShapeThread))

        self.endResetModel()

    @Slot(str)
    def setSubscribeInfos(self, shapeType: str):
        self.subscribeInfos = (shapeType)

    def subscibe(self, qos, domain_id):
        (shapeTypeRaw) = self.subscribeInfos

        if shapeTypeRaw == "<<ALL>>":
            shapeTypes = ["Circle", "Square", "Triangle"]
        else:
            shapeTypes = [shapeTypeRaw]

        self.beginResetModel()

        for shapeType in shapeTypes:
            id = str(uuid.uuid4())
            dsp = ShapeDispatcherThread(self.getParticipant(domain_id), shapeType, ishape.ShapeTypeExtended, qos, self.parent)
            dsp.onData.connect(self.onData, Qt.ConnectionType.QueuedConnection)
            dsp.start()
            self.threads.append((id, dsp))

        self.endResetModel()

    @Slot(str, str, object, bool, bool)
    def onData(self, id: str, topicName: str, data: ishape.ShapeTypeExtended, disposed: bool, fromDds: bool):
        if disposed:
            self.shapeUpdateSignale.emit(id, "", "", -1, -1, -1, 0.0, 0, disposed, fromDds)
        else:
            if isinstance(data.fillKind, ishape.ShapeFillKind):
                data.fillKind = data.fillKind.value
            self.shapeUpdateSignale.emit(id, topicName, data.color, data.x, data.y, data.shapesize, data.angle, data.fillKind, disposed, fromDds)

    def stop(self):
        for (id, thread) in self.threads:
            logging.debug("Stopping shape thread: " + id)
            thread.stop()
            thread.wait()

    @Slot(int, str, str, int, QObject)
    def setQosSelection(self, domain_id, topic_name, topic_type, entityTypeInteger, qosModel):
        logging.debug("set qos" + str(domain_id) + " " + str(topic_name) + " " + str(topic_type))
        qos = qosModel.toQos()
        entityType = EntityType(entityTypeInteger)

        if entityType == EntityType.WRITER:
            self.publish(qos, domain_id)
        elif entityType == EntityType.READER:
            self.subscibe(qos, domain_id)

    @Slot(int, str, str, int, str, str, result=bool)
    def setQosProviderSelection(
            self, domain_id, topic_name, topic_type, entityTypeInteger,
            file_path, profile_key):
        try:
            entityType = EntityType(entityTypeInteger)
            qos = load_qos_from_provider(
                file_path, profile_key, entityType
            )
            if entityType == EntityType.WRITER:
                self.publish(qos, domain_id)
            elif entityType == EntityType.READER:
                self.subscibe(qos, domain_id)
            return True
        except Exception as error:
            message = f"Failed to load QoS provider: {error}"
            logging.error(message)
            self.qosProviderError.emit(message)
            return False

    @Slot(str, int, result=list)
    def getQosProviderKeys(self, file_path, entityTypeInteger):
        return get_qos_provider_keys(
            file_path, EntityType(entityTypeInteger)
        )

    @Slot()
    def pause(self):
        for (_, thread) in self.threads:
            thread.pause()

    @Slot()
    def resume(self):
        for (_, thread) in self.threads:
            thread.resume()

class ShapeDynamicThread(QThread):

    onData = Signal(str, str, object, bool, bool)

    def __init__(self, domainParticipant, qos, shapeType: str, color: str, size: int, speed: int, rotation: float, rotationSpeed, fillKind, parent=None):
        super().__init__()
        self.running = False
        self.paused = False
        self.domain_participant = domainParticipant
        (dpQps, topicQos, pubSubQos, endpQos) = qos
        self.dpQps = dpQps
        self.topicQos = topicQos
        self.pubSubQos = pubSubQos
        self.endpQos = endpQos
        self.topic_name = shapeType
        self.color = color
        self.size = size
        self.speed = speed
        self.rotation = rotation
        self.rotationSpeed = rotationSpeed
        self.fillKind = ishape.ShapeFillKind(fillKind)
        self.dataType = ishape.ShapeTypeExtended
        self.id = str(uuid.uuid4())

    def run(self):
        self.running = True
        shape = ishape.ShapeTypeExtended(self.color, 0, 0, self.size, self.fillKind, self.rotation)
        widthBound = 266
        heightBound = 234
        angle = random.uniform(0.1, 1.0)
        alpha = random.uniform(0.1, 1.0)

        try:
            topic = Topic(self.domain_participant, self.topic_name, self.dataType, self.topicQos)
            publisher = Publisher(self.domain_participant, self.pubSubQos)
            writer = DataWriter(publisher, topic, self.endpQos)

            if self.rotationSpeed > 0 and shape.angle == 0:
                shape.angle = 1

            while self.running:
                time.sleep(0.04)

                if self.paused:
                    continue

                shape.x = round(shape.x + self.speed * math.cos(angle))
                shape.y = round(shape.y + self.speed * math.sin(angle))

                if shape.x <= 0:
                    angle = -alpha if self.flip() else alpha
                    shape.x = 0
                elif shape.x >= widthBound:
                    angle = -alpha if self.flip() else math.pi - alpha
                    shape.x = widthBound
                elif shape.y <= 0:
                    angle = -alpha if self.flip() else math.pi - alpha
                    shape.y = 0
                elif shape.y >= heightBound:
                    angle = -alpha if self.flip() else math.pi + alpha
                    shape.y = heightBound

                if self.rotationSpeed > 0:
                    shape.angle = (shape.angle + self.rotationSpeed) % 360

                self.onData.emit(self.id, self.topic_name, shape, False, False)
                try:
                    writer.write(shape)
                except Exception as e:
                    logging.error(f"Error while writing Shape: {e}")

        except Exception as e:
            logging.error(f"Error in ShapeDynamicThread: {e}")

        self.onData.emit(self.id, self.topic_name, shape, True, False)

    def flip(self):
        return random.random() <= 0.5

    def stop(self):
        self.running = False

    @Slot()
    def pause(self):
        self.paused = True

    @Slot()
    def resume(self):
        self.paused = False

class ShapeDispatcherThread(QThread):

    onData = Signal(str, str, object, bool, bool)

    def __init__(self, domainParticipant, topic_name: str, topic_type, qos, parent=None):
        super().__init__()
        self.domain_participant = domainParticipant
        self.running = False
        self.paused = False
        self.topic_name = topic_name
        self.topic_type = topic_type
        (dpQps, topicQos, pubSubQos, endpQos) = qos
        self.dpQps = dpQps
        self.topicQos = topicQos
        self.pubSubQos = pubSubQos
        self.endpQos = endpQos

    def run(self):
        self.running = True

        # Spawn placeholder
        placeHolderId = str(uuid.uuid4())
        placeholderShape = ishape.ShapeTypeExtended("lightgray", random.randint(50, 300), random.randint(50, 300), 30, ishape.ShapeFillKind.SOLID_FILL, 0)
        self.onData.emit(placeHolderId, self.topic_name, placeholderShape, False, False)
        placeholderVisible: bool = True
        createdShapeIds = set()

        try:
            topic = Topic(self.domain_participant, self.topic_name, self.topic_type, self.topicQos)
            subscriber = Subscriber(self.domain_participant, self.pubSubQos)
            reader = DataReader(subscriber, topic, self.endpQos)

            while self.running:
                time.sleep(0.04)

                if self.paused:
                    continue

                count_per_instance = {}
                try:
                    samples = reader.read(dds_utils.MAX_SAMPLE_SIZE)

                    if placeholderVisible:
                        if len(samples) > 0:
                            placeholderVisible = False
                            self.onData.emit(placeHolderId, self.topic_name, None, True, False)

                    for sample in samples:
                        if not self.running:
                            break

                        instance_handle = str(sample.sample_info.instance_handle)
                        if instance_handle in count_per_instance:
                            count_per_instance[instance_handle] += 1
                        else:
                            count_per_instance[instance_handle] = 0

                        if sample.sample_info.instance_state == core.InstanceState.Alive and sample.sample_info.valid_data:
                            id = f"{str(reader.guid)}_{self.topic_name}_{instance_handle}_{str(count_per_instance[instance_handle])}"
                            createdShapeIds.add(id)
                            self.onData.emit(id, topic.get_name(), sample, False, True)

                except Exception as e:
                    logging.error(str(e))
        except Exception as e:
            logging.error(str(e))

        if placeholderVisible:
            self.onData.emit(placeHolderId, self.topic_name, None, True, False)

        for id in createdShapeIds:
            self.onData.emit(id, self.topic_name, None, True, False)

    def stop(self):
        self.running = False

    @Slot()
    def pause(self):
        self.paused = True

    @Slot()
    def resume(self):
        self.paused = False
