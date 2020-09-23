import pytest
import numpy as np

from vaxadium.nexus.serializers import DummySerializer, BeamSerializer, DetectorSerializer, AttenuatorSerializer
from vaxadium.constants import KEYS
from vaxadium.transmission.beam import Beam
from vaxadium.core.detector import Detector
from vaxadium.transmission.attenuator import Attenuator
from vaxadium.core.units import Q_

def test_dummy_serializer():
    d= DummySerializer()
    d.start_object('test')
    d.add_property('test_property', 100)
    assert isinstance(d.get(), dict)
    assert all([x in d.get().keys() for x in ['from', 'test_property']])
    assert d.get()['test_property'] == 100

#---------------------------------------------------------------------------------------------------

def test_beam_serializer(beam_serializer):
    assert isinstance(beam_serializer.get(), Beam)

def test_beam_serializer_output_energy(beam_serializer):
    assert beam_serializer.get().energy == pytest.approx(100)

def test_beam_serializer_output_a(beam_serializer):
    assert beam_serializer.get().a == pytest.approx(1.)

def test_beam_serializer_output_b(beam_serializer):
    assert beam_serializer.get().b == pytest.approx(1.)

def test_beam_serializer_output_direction(beam_serializer):
    assert beam_serializer.get().direction == pytest.approx(np.array([0,0,1]))

def test_beam_serializer_output_elliptical(beam_serializer):
    beam = beam_serializer.get()
    assert beam.beam_x == beam.rectangular_beam_x

#---------------------------------------------------------------------------------------------------

def test_detector_serializer(detector_serializer):
    assert isinstance(detector_serializer.get(), Detector)

def test_detector_serializer_output_distance(detector_serializer):
    assert detector_serializer.get().distance == pytest.approx(250)

def test_detector_serializer_output_pixelsize(detector_serializer):
    assert detector_serializer.get().pixel_size == pytest.approx(np.array([1, 1]))

def test_detector_serializer_output_origin(detector_serializer):
    assert detector_serializer.get().origin == pytest.approx(np.array([0,0,0]))

def test_detector_serializer_output_ui(detector_serializer):
    assert detector_serializer.get().ui == pytest.approx(np.array([0,1,0]))

def test_detector_serializer_output_uk(detector_serializer):
    assert detector_serializer.get().uk == pytest.approx(np.array([0,0,1]))

def test_detector_serializer_output_thickness(detector_serializer):
    assert detector_serializer.get().thickness == pytest.approx(1)

def test_detector_serializer_output_material(detector_serializer):
    material = detector_serializer.get().material
    assert material == 'CsI'
    assert isinstance(material, str)

def test_detector_serializer_output_density(detector_serializer):
    density = detector_serializer.get().density
    assert density == pytest.approx(2)
    assert isinstance(density, float)

#---------------------------------------------------------------------------------------------------

def test_attenuator_serializer(blank_attenuator_serializer):
    attenuators = blank_attenuator_serializer.get()
    assert isinstance(attenuators, list)
    assert not attenuators

def test_single_attenuator_serializer_output_number(single_attenuator_serializer):
    assert len(single_attenuator_serializer.get()) == 1
    assert all(isinstance(x,Attenuator) for x in single_attenuator_serializer.get())

def test_single_attenuator_serializer_output_dimensions(single_attenuator_serializer):
    attenuator = single_attenuator_serializer.get()[0]
    assert attenuator.__r_inner__ == pytest.approx(0)
    assert attenuator.__r_outer__ == pytest.approx(0.05)

def test_single_attenuator_serializer_output_formula(single_attenuator_serializer):
    assert single_attenuator_serializer.get()[0].material == 'H2SO4'

def test_single_attenuator_serializer_output_density(single_attenuator_serializer):
    assert single_attenuator_serializer.get()[0].density == pytest.approx(1)

def test_double_attenuator_serializer_output_number(double_attenuator_serializer):
    assert len(double_attenuator_serializer.get()) == 2
    assert all(isinstance(x,Attenuator) for x in double_attenuator_serializer.get())

def test_double_attenuator_serializer_output_dimensions(double_attenuator_serializer):
    attenuators = double_attenuator_serializer.get()
    assert attenuators[0].__r_inner__ == pytest.approx(0)
    assert attenuators[0].__r_outer__ == pytest.approx(0.05)
    assert attenuators[1].__r_inner__ == pytest.approx(0.05)
    assert attenuators[1].__r_outer__ == pytest.approx(0.06)

def test_double_attenuator_serializer_output_formulae(double_attenuator_serializer):
    assert double_attenuator_serializer.get()[0].material == 'H2SO4'
    assert double_attenuator_serializer.get()[1].material == 'SiO2'

def test_double_attenuator_serializer_output_densities(double_attenuator_serializer):
    assert double_attenuator_serializer.get()[0].density == pytest.approx(1)
    assert double_attenuator_serializer.get()[1].density == pytest.approx(2.1)

#---------------------------------------------------------------------------------------------------






