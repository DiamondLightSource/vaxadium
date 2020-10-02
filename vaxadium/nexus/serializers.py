from vaxadium.transmission import Beam
from vaxadium.transmission import Attenuator
from vaxadium.core.detector import Detector
from vaxadium.constants import KEYS
from vaxadium.g4diffsim.macros import (G4BeamMacro, G4DetectorMacro, G4MaterialsMacro, 
        G4PhysicsMacro, G4SampleMacro, G4BeamMacro, G4WorldMacro)
from vaxadium.experiment import Background, Simulation, DataCollection, Experiment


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
        elif format == 'g4diffsim':
            return Geant4MacrosSerializer()
        elif format == 'experiment':
            return ExperimentSerializer()
        elif format == 'simulation':
            return SimulationSerializer()
        else:
            raise ValueError(format)

factory = SerializerFactory()
nexus_serializer = NexusSerializer()

class DummySerializer:
    def __init__(self):
        self._current_object = None
    def start_object(self, source):
        self._current_object = { 'from' : source }
    def add_property(self, name, value):
        self._current_object[name] = value
    def get(self):
        return self._current_object

class BeamSerializer(DummySerializer):
    def get(self):
        params = {}
        params[KEYS.PRIMARY_BEAM_ENERGY] = self._current_object[KEYS.PRIMARY_BEAM_ENERGY].to('keV').magnitude # keV
        params[KEYS.PRIMARY_BEAM_DIRECTION] = self._current_object[KEYS.PRIMARY_BEAM_DIRECTION]
        params[KEYS.PRIMARY_BEAM_ELLIPTICAL] = self._current_object[KEYS.PRIMARY_BEAM_ELLIPTICAL]
        params[KEYS.PRIMARY_BEAM_HALF_DIMENSIONS] = self._current_object[KEYS.PRIMARY_BEAM_HALF_DIMENSIONS].to('mm').magnitude
        return Beam(params)

class DetectorSerializer(DummySerializer):
    def get(self):
        params = {}
        params[KEYS.DETECTOR_DISTANCE] = self._current_object[KEYS.DETECTOR_DISTANCE].to('mm').magnitude # mm
        params[KEYS.PIXEL_SIZES] = self._current_object[KEYS.PIXEL_SIZES].to('mm').magnitude # mm
        params[KEYS.DETECTOR_ORIGIN] = self._current_object[KEYS.DETECTOR_ORIGIN].to('mm').magnitude # mm
        params[KEYS.DETECTOR_UI] = self._current_object[KEYS.DETECTOR_UI]
        params[KEYS.DETECTOR_UK] = self._current_object[KEYS.DETECTOR_UK]
        if KEYS.DETECTOR_THICKNESS in self._current_object.keys():
            params[KEYS.DETECTOR_THICKNESS] = self._current_object[KEYS.DETECTOR_THICKNESS].to('mm').magnitude # mm
        if KEYS.DETECTOR_MATERIAL in self._current_object.keys():
            params[KEYS.DETECTOR_MATERIAL] = str(self._current_object[KEYS.DETECTOR_MATERIAL])
        if KEYS.DETECTOR_DENSITY in self._current_object.keys():
            params[KEYS.DETECTOR_DENSITY] = self._current_object[KEYS.DETECTOR_DENSITY].to('g/cm³').magnitude
        return Detector(params)

class AttenuatorSerializer(DummySerializer):
    def get(self):
        params = {}
        for i in range(self._current_object[KEYS.SAMPLE_NUMBER]):
            dimensions = self._current_object[KEYS.SAMPLEn_DIMENSIONS.format(i)].to('cm').magnitude/2
            params[KEYS.SAMPLEn_RINNER.format(i)] = dimensions[0] # cm, radius
            params[KEYS.SAMPLEn_ROUTER.format(i)] = dimensions[1]# cm, radius
            params[KEYS.SAMPLEn_CHEMICAL_FORMULA.format(i)] = self._current_object[KEYS.SAMPLEn_CHEMICAL_FORMULA.format(i)]
            params[KEYS.SAMPLEn_DENSITY.format(i)] = self._current_object[KEYS.SAMPLEn_DENSITY.format(i)].to('g / cm ** 3').magnitude

        return [Attenuator(params, i) for i in range(self._current_object[KEYS.SAMPLE_NUMBER])]

class Geant4MacrosSerializer(DummySerializer):
    def get(self):
        world = G4WorldMacro()
        physics = G4PhysicsMacro()
        materials = G4MaterialsMacro()
        beam = G4BeamMacro()
        samples = G4SampleMacro()
        detector = G4DetectorMacro()

        for i in range(self._current_object[KEYS.SAMPLE_NUMBER]):
            sample_name = self._current_object[KEYS.SAMPLEn_NAME.format(i)] + '_{}'.format(i)
            material_name = sample_name + '_material'
            materials.addMaterial(
                    material_name,
                    self._current_object[KEYS.SAMPLEn_ATOMS.format(i)],
                    self._current_object[KEYS.SAMPLEn_DENSITY.format(i)].to('g / cm ** 3').magnitude,
                    self._current_object[KEYS.SAMPLEn_MASS_FRACTIONS.format(i)]
                    )
            samples.addSample(
                    sample_name,
                    list(self._current_object[KEYS.SAMPLEn_DIMENSIONS.format(i)].to('mm').magnitude),
                    material_name
                    )
        pb_energy = self._current_object[KEYS.PRIMARY_BEAM_ENERGY].to('keV').magnitude
        pb_half_x, pb_half_y = self._current_object[KEYS.PRIMARY_BEAM_HALF_DIMENSIONS].to('mm').magnitude
        beam.addBeam(
                2000,
                2 * pb_energy,
                pb_energy,
                pb_half_x,
                pb_half_y
                )
        detector.addDiffractionDetector(
                20, #distance in cm
                101,
                101,
                [51., 51., 0.01],
                1000,
                80.
                )

        return [world, beam, physics, materials, samples, detector]

class SimulationSerializer(DummySerializer):
    def get(self):
        data = self._current_object[KEYS.DATA].magnitude
        pyfai = None
        detector = DetectorSerializer.get(self)
        beam = BeamSerializer.get(self)
        simulation = Simulation(data, pyfai, detector, beam)
        return simulation

class DataCollectionSerializer(DummySerializer):
    def get(self):
        data_collections = []
        for i in range(self._current_object[KEYS.SAMPLE_NUMBER]):
            data = self._current_object[KEYS.SAMPLEn_DATA.format(i)].magnitude
            pyfai = None
            detector = DetectorSerializer.get(self)
            beam = BeamSerializer.get(self)
            data_collection = [DataCollection(data, pyfai, detector, beam)]
            data_collections += data_collection
        return data_collections

class BackgroundSerializer(DummySerializer):
    def get(self):
        background = Background(
                self._current_object[KEYS.BACKGROUND_DATA].magnitude
                )
        return background

class ExperimentSerializer(DummySerializer):
    def get(self):
        attenuators = AttenuatorSerializer.get(self)
        data_collections = DataCollectionSerializer.get(self)
        background = BackgroundSerializer.get(self)
        return Experiment(attenuators, data_collections, None, background, None)
