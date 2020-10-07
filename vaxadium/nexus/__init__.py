from vaxadium.nexus.serializers import (DummySerializer, BeamSerializer,
        DetectorSerializer, AttenuatorSerializer, Geant4MacrosSerializer,
        ExperimentSerializer, SimulationSerializer, PyFAISerializer)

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
    ATTENUATOR = 'attenuator'
    DUMMY = 'dummy'
    G4DIFFSIM = 'g4diffsim'
    EXPERIMENT = 'experiment'
    SIMULATION = 'simulation'
    PYFAI = 'pyfai'

factory = SerializerFactory()
factory.register_format(SERIALIZERS.BEAM, BeamSerializer)
factory.register_format(SERIALIZERS.DETECTOR, DetectorSerializer)
factory.register_format(SERIALIZERS.ATTENUATOR, AttenuatorSerializer)
factory.register_format(SERIALIZERS.DUMMY, DummySerializer)
factory.register_format(SERIALIZERS.G4DIFFSIM, Geant4MacrosSerializer)
factory.register_format(SERIALIZERS.EXPERIMENT, ExperimentSerializer)
factory.register_format(SERIALIZERS.SIMULATION, SimulationSerializer)
factory.register_format(SERIALIZERS.PYFAI, PyFAISerializer)

nexus_serializer = NexusSerializer()
