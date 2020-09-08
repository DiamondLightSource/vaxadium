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
        params[KEYS.PRIMARY_BEAM_ENERGY] = self._current_object[KEYS.PRIMARY_BEAM_ENERGY].to('keV').magnitude # keV
        params[KEYS.PRIMARY_BEAM_DIRECTION] = self._current_object[KEYS.PRIMARY_BEAM_DIRECTION]
        params[KEYS.PRIMARY_BEAM_ELLIPTICAL] = self._current_object[KEYS.PRIMARY_BEAM_ELLIPTICAL]
        params[KEYS.PRIMARY_BEAM_HALF_DIMENSIONS] = self._current_object[KEYS.PRIMARY_BEAM_HALF_DIMENSIONS].to('mm').magnitude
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
        params[KEYS.DETECTOR_DISTANCE] = self._current_object[KEYS.DETECTOR_DISTANCE].to('mm').magnitude # mm
        params[KEYS.PIXEL_SIZES] = self._current_object[KEYS.PIXEL_SIZES].to('mm').magnitude # mm
        params[KEYS.DETECTOR_ORIGIN] = self._current_object[KEYS.DETECTOR_ORIGIN].to('mm').magnitude # mm
        params[KEYS.DETECTOR_UI] = self._current_object[KEYS.DETECTOR_UI]
        params[KEYS.DETECTOR_UK] = self._current_object[KEYS.DETECTOR_UK]
        params[KEYS.DETECTOR_THICKNESS] = self._current_object[KEYS.DETECTOR_THICKNESS].to('mm').magnitude # mm
        params[KEYS.DETECTOR_MATERIAL] = self._current_object[KEYS.DETECTOR_MATERIAL]
        params[KEYS.DETECTOR_DENSITY] = self._current_object[KEYS.DETECTOR_DENSITY].to('g/cm³')
        return Detector(params)

class AttenuatorSerializer:
    def __init__(self):
        self._current_object = None
    def start_object(self, source):
        self._current_object = { 'from' : source }
    def add_property(self, name, value):
        self._current_object[name] = value
    def get(self):
        params = {}
        for i in range(self._current_object[KEYS.SAMPLE_NUMBER]):
            dimensions = self._current_object[KEYS.SAMPLEn_DIMENSIONS.format(i)] # TODO replace with Qpint when https://jira.diamond.ac.uk/browse/I15_1-1036
            params[KEYS.SAMPLEn_RINNER.format(i)] = 1e2 * dimensions[0]/2 # cm, radius
            params[KEYS.SAMPLEn_ROUTER.format(i)] = 1e2 * dimensions[1]/2 # cm, radius
            params[KEYS.SAMPLEn_CHEMICAL_FORMULA.format(i)] = self._current_object[KEYS.SAMPLEn_CHEMICAL_FORMULA.format(i)]
            params[KEYS.SAMPLEn_DENSITY.format(i)] = self._current_object[KEYS.SAMPLEn_DENSITY.format(i)]

        return [Attenuator(params, i) for i in range(self._current_object[KEYS.SAMPLE_NUMBER])]

