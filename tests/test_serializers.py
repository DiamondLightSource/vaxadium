import pytest

from pint import UnitRegistry
Q_ = UnitRegistry().Quantity

from grimpeur.nexus.serializers import DummySerializer, BeamSerializer, DetectorSerializer, AttenuatorSerializer
from grimpeur.constants import KEYS
from grimpeur.transmission.beam import Beam
from grimpeur.core.detector import Detector
from grimpeur.transmission.attenuator import Attenuator

def test_dummy_serializer_output_type(dummy_serializer):
    assert isinstance(dummy_serializer.get(), dict)

def test_dummy_serializer_output(dummy_serializer):
    assert all([x in dummy_serializer.get().keys() for x in ['from', 'test_property']])

def test_beam_serializer():
    b = BeamSerializer()
    b.start_object('test')
    b.add_property(KEYS.PRIMARY_BEAM_ENERGY, Q_('100keV'))
    b.add_property(KEYS.PRIMARY_BEAM_DIRECTION, (0., 0., 1.))
    b.add_property(KEYS.PRIMARY_BEAM_HALF_DIMENSIONS, Q_((1., 1.), 'mm'))
    b.add_property(KEYS.PRIMARY_BEAM_ELLIPTICAL, False)
    assert isinstance(b.get(), Beam)

def test_detector_serializer():
    d = DetectorSerializer()
    d.start_object('test')
    d.add_property(KEYS.DETECTOR_DISTANCE, Q_('0.25m'))
    d.add_property(KEYS.PIXEL_SIZES, Q_((0.001, 0.001), 'm'))
    d.add_property(KEYS.DETECTOR_ORIGIN, Q_((0,0,0), 'm'))
    d.add_property(KEYS.DETECTOR_UI,  (0,1,0))
    d.add_property(KEYS.DETECTOR_UK,  (0,0,1))
    d.add_property(KEYS.DETECTOR_THICKNESS, Q_(1, 'mm'))
    d.add_property(KEYS.DETECTOR_MATERIAL, 'CsI')
    d.add_property(KEYS.DETECTOR_DENSITY, Q_('2g/cm**3'))
    assert isinstance(d.get(), Detector)

def test_attenuator_serializer_list_output(attenuator_serializer):
    assert isinstance(attenuator_serializer.get(), list)

def test_attenuator_serializer_outputs(attenuator_serializer):
    attenuator_serializer.add_property(KEYS.SAMPLE_NUMBER, 1)
    attenuator_serializer.add_property(KEYS.SAMPLEn_DIMENSIONS.format(0), Q_((0.0, 1.0, 40)))
    attenuator_serializer.add_property(KEYS.SAMPLEn_CHEMICAL_FORMULA.format(0), 'H2SO4')
    attenuator_serializer.add_property(KEYS.SAMPLEn_DENSITY.format(0), Q_('1.0 g/cm**3'))
    assert len(attenuator_serializer.get()) == 1
    assert isinstance(attenuator_serializer.get()[0], Attenuator)

def test_attenuator_serializer_outputs_multiple(attenuator_serializer):
    attenuator_serializer.add_property(KEYS.SAMPLE_NUMBER, 2)
    attenuator_serializer.add_property(KEYS.SAMPLEn_DIMENSIONS.format(0), Q_((0.0, 1.0, 40)))
    attenuator_serializer.add_property(KEYS.SAMPLEn_CHEMICAL_FORMULA.format(0), 'H2SO4')
    attenuator_serializer.add_property(KEYS.SAMPLEn_DENSITY.format(0), Q_('1.0 g/cm**3'))

    attenuator_serializer.add_property(KEYS.SAMPLEn_DIMENSIONS.format(1), Q_((1.0, 1.2, 40)))
    attenuator_serializer.add_property(KEYS.SAMPLEn_CHEMICAL_FORMULA.format(1), 'SiO2')
    attenuator_serializer.add_property(KEYS.SAMPLEn_DENSITY.format(1), Q_('2.1 g/cm**3'))
    assert len(attenuator_serializer.get()) == 2
    assert all([isinstance(x, Attenuator) for x in attenuator_serializer.get()])
