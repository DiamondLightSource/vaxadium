import pytest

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
    b.add_property(KEYS.PRIMARY_BEAM_ENERGY, 100)
    b.add_property(KEYS.PRIMARY_BEAM_DIRECTION, (0., 0., 1.))
    b.add_property(KEYS.PRIMARY_BEAM_HALF_DIMENSIONS, (1., 1.))
    b.add_property(KEYS.PRIMARY_BEAM_ELLIPTICAL, False)
    assert isinstance(b.get(), Beam)

def test_detector_serializer():
    d = DetectorSerializer()
    d.start_object('test')
    d.add_property(KEYS.DETECTOR_DISTANCE, 0.25)
    d.add_property(KEYS.PIXEL_SIZES, (0.001, 0.001))
    d.add_property(KEYS.DETECTOR_ORIGIN, (0,0,0))
    d.add_property(KEYS.DETECTOR_UI,  (0,1,0))
    d.add_property(KEYS.DETECTOR_UK,  (0,0,1))
    d.add_property(KEYS.DETECTOR_THICKNESS, 0.001)
    d.add_property(KEYS.DETECTOR_MATERIAL, 'CsI')
    d.add_property(KEYS.DETECTOR_DENSITY, 2)
    assert isinstance(d.get(), Detector)

def test_attenuator_serializer_list_output(attenuator_serializer):
    assert isinstance(attenuator_serializer.get(), list)

def test_attenuator_serializer_outputs(attenuator_serializer):
    attenuator_serializer.add_property(KEYS.SAMPLE_NUMBER, 1)
    attenuator_serializer.add_property(KEYS.SAMPLEn_RINNER.format(0), 0.0)
    attenuator_serializer.add_property(KEYS.SAMPLEn_ROUTER.format(0), 1.0)
    attenuator_serializer.add_property(KEYS.SAMPLEn_ATOMS.format(0), ['C'])
    attenuator_serializer.add_property(KEYS.SAMPLEn_DENSITY.format(0), 1.0)
    assert len(attenuator_serializer.get()) == 1
    assert isinstance(attenuator_serializer.get()[0], Attenuator)

def test_attenuator_serializer_outputs_multiple(attenuator_serializer):
    attenuator_serializer.add_property(KEYS.SAMPLE_NUMBER, 2)
    attenuator_serializer.add_property(KEYS.SAMPLEn_RINNER.format(0), 0.0)
    attenuator_serializer.add_property(KEYS.SAMPLEn_ROUTER.format(0), 1.0)
    attenuator_serializer.add_property(KEYS.SAMPLEn_ATOMS.format(0), ['C'])
    attenuator_serializer.add_property(KEYS.SAMPLEn_DENSITY.format(0), 1.0)

    attenuator_serializer.add_property(KEYS.SAMPLEn_RINNER.format(1), 1.0)
    attenuator_serializer.add_property(KEYS.SAMPLEn_ROUTER.format(1), 1.2)
    attenuator_serializer.add_property(KEYS.SAMPLEn_ATOMS.format(1), ['Si', 'O'])
    attenuator_serializer.add_property(KEYS.SAMPLEn_DENSITY.format(1), 1.0)
    assert len(attenuator_serializer.get()) == 2
    assert all([isinstance(x, Attenuator) for x in attenuator_serializer.get()])
