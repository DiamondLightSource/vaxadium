import pytest

from vaxadium.transmission.attenuator import Attenuator
from vaxadium.transmission.beam import Beam
from vaxadium.core.detector import Detector
from vaxadium.transmission.transmission_map import TransmissionMap

@pytest.mark.slow
def test_shape_of_map(transmission_map):
    assert transmission_map.shape == (2,2,2880,2880)

@pytest.mark.slow
def test_transmission_is_low_enough(transmission_map):
    assert transmission_map[0,0,0,28] < 0.6

@pytest.mark.slow
def test_transmission_is_high_enough(transmission_map):
    assert transmission_map[0,0,0,28] >0.4
