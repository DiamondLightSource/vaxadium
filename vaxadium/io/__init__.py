from vaxadium.io.serializers import (DummySerializer, BeamSerializer,
        DetectorSerializer, AttenuatorSerializer, AttenuatorsSerializer,
        Geant4MacrosSerializer, ExperimentSerializer, SimulationSerializer,
        PyFAISerializer, DataCollectionSerializer, BackgroundSerializer)

class NexusSerializer:
    def serialize(self, serializable, format):
        serializer = factory.get_serializer(format)
        serializable.serialize(serializer)
        return serializer.get()

class SerializerFactory:
    def __init__(self):
        self._creators = {}
    def register_format(self, format, creator):
        self._creators[format.lower()] = creator
    def get_serializer(self, format):
        creator = self._creators[format.lower()]
        if not creator:
            raise ValueError(format)
        return creator()

class SERIALIZERS:
    BEAM = 'beam'
    DETECTOR = 'detector'
    ATTENUATORS = 'attenuators'
    ATTENUATOR = 'attenuator'
    DUMMY = 'dummy'
    G4DIFFSIM = 'g4diffsim'
    EXPERIMENT = 'experiment'
    SIMULATION = 'simulation'
    PYFAI = 'pyfai'
    DATACOLLECTION = 'datacollection'
    BACKGROUND = 'background'


factory = SerializerFactory()
factory.register_format(SERIALIZERS.BEAM, BeamSerializer)
factory.register_format(SERIALIZERS.DETECTOR, DetectorSerializer)
factory.register_format(SERIALIZERS.ATTENUATORS, AttenuatorsSerializer)
factory.register_format(SERIALIZERS.ATTENUATOR, AttenuatorSerializer)
factory.register_format(SERIALIZERS.DUMMY, DummySerializer)
factory.register_format(SERIALIZERS.G4DIFFSIM, Geant4MacrosSerializer)
factory.register_format(SERIALIZERS.EXPERIMENT, ExperimentSerializer)
factory.register_format(SERIALIZERS.SIMULATION, SimulationSerializer)
factory.register_format(SERIALIZERS.PYFAI, PyFAISerializer)
factory.register_format(SERIALIZERS.DATACOLLECTION, DataCollectionSerializer)
factory.register_format(SERIALIZERS.BACKGROUND, BackgroundSerializer)

nexus_serializer = NexusSerializer()
