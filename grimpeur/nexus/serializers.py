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
        params = {}
        params[KEYS.PRIMARY_BEAM_ENERGY] = 1e-3 * self._current_object[KEYS.PRIMARY_BEAM_ENERGY] # keV
        params[KEYS.PRIMARY_BEAM_DIRECTION] = self._current_object[KEYS.PRIMARY_BEAM_DIRECTION]
        params[KEYS.PRIMARY_BEAM_ELLIPTICAL] = self._current_object[KEYS.PRIMARY_BEAM_ELLIPTICAL]
        params[KEYS.PRIMARY_BEAM_DIMENSIONS] = tuple(1e3 * x for x in self._current_object[KEYS.PRIMARY_BEAM_DIMENSIONS]) # mm
        return Beam(params)

class DetectorSerializer:
    def __init__(self):
        self._current_object = None
    def start_object(self, source):
        self._current_object = { 'from' : source }
    def add_property(self, name, value):
        self._current_object[name] = value
    def get(self):
        params = {}
        params[KEYS.DETECTOR_DISTANCE] = 1e3 * self._current_object[KEYS.DETECTOR_DISTANCE] # mm
        params[KEYS.PIXEL_SIZES] = tuple(1e3 * x for x in self._current_object[KEYS.PIXEL_SIZES]) # mm
        params[KEYS.DETECTOR_ORIGIN] = tuple(1e3 * x for x in self._current_object[KEYS.DETECTOR_ORIGIN]) # mm
        params[KEYS.DETECTOR_UI] = self._current_object[KEYS.DETECTOR_UI]
        params[KEYS.DETECTOR_UK] = self._current_object[KEYS.DETECTOR_UK]
        params[KEYS.DETECTOR_THICKNESS] = self._current_object[KEYS.DETECTOR_THICKNESS] # mm
        params[KEYS.DETECTOR_MATERIAL] = self._current_object[KEYS.DETECTOR_MATERIAL]
        params[KEYS.DETECTOR_DENSITY] = self._current_object[KEYS.DETECTOR_DENSITY]
        return Detector(params)

class AttenuatorSerializer:
    def __init__(self):
        self._current_object = None
    def start_object(self, source):
        self._current_object = { 'from' : source }
    def add_property(self, name, value):
        self._current_object[name] = value
    def get(self):
        return [Attenuator(self._current_object, i) for i in range(self._current_object[KEYS.SAMPLE_NUMBER])]

