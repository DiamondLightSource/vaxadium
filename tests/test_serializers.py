import pytest

from grimpeur.nexus.serializers import BeamSerializer, DetectorSerializer, AttenuatorSerializer
from grimpeur.constants import KEYS
from grimpeur.transmission.beam import Beam

def test_beam_serializer():
    b = BeamSerializer()
    b.start_object('test')
    b.add_property(KEYS.PRIMARY_BEAM_ENERGY, 100)
    b.add_property(KEYS.PRIMARY_BEAM_DIRECTION, (0., 0., 1.))
    b.add_property(KEYS.PRIMARY_BEAM_DIMENSIONS, (1., 1.))
    assert isinstance(b.get(), Beam)


