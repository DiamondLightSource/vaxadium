from grimpeur.transmission import Beam
from grimpeur.transmission import Attenuator
from grimpeur.core.detector import Detector
from grimpeur.constants import KEYS

class NexusSerializer:
    def serialize(self, serializable, format):
        serializer = factory.get_serializer(format)
        serializable.serialize(serializer)
        return serializer.get()

class SerializerFactory:
    def get_serializer(self, format):
        if format == 'beam':
            return BeamSerializer()
        elif format == 'detector':
            return DetectorSerializer()
        elif format == 'attenuator':
            return AttenuatorSerializer()
        elif format == 'dummy':
            return DummySerializer()
        else:
            raise ValueError(format)

factory = SerializerFactory()


class DummySerializer:
    def __init__(self):
        self._current_object = None
    def start_object(self, source):
        self._current_object = { 'from' : source }
    def add_property(self, name, value):
        self._current_object[name] = value
    def get(self):
        return self._current_object

class BeamSerializer:
    def __init__(self):
        self._current_object = None
    def start_object(self, source):
        self._current_object = { 'from' : source }
    def add_property(self, name, value):
        self._current_object[name] = value
    def get(self):
        return Beam(self._current_object)

class DetectorSerializer:
    def __init__(self):
        self._current_object = None
    def start_object(self, source):
        self._current_object = { 'from' : source }
    def add_property(self, name, value):
        self._current_object[name] = value
    def get(self):
        return Detector(self._current_object)

class AttenuatorSerializer:
    def __init__(self):
        self._current_object = None
    def start_object(self, source):
        self._current_object = { 'from' : source }
    def add_property(self, name, value):
        self._current_object[name] = value
    def get(self):
        return [Attenuator(self._current_object, i) for i in range(self._current_object[KEYS.SAMPLE_NUMBER])]

