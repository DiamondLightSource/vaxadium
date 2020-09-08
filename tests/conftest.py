import pytest

from grimpeur.transmission import Beam
from grimpeur.transmission import Attenuator
from grimpeur.core.detector import Detector
from grimpeur.transmission import TransmissionMap
from grimpeur.constants import KEYS
from grimpeur.nexus.serializers import DummySerializer, AttenuatorSerializer

################
### Fixtures ###
################

@pytest.fixture
def material():
    return 'SiO2'

@pytest.fixture
def density():
    return 2.25

@pytest.fixture(scope='module')
def beam():
    return Beam({KEYS.PRIMARY_BEAM_ENERGY: 76.6,
                 KEYS.PRIMARY_BEAM_DIRECTION: [0., 0., 1.], 
                 KEYS.PRIMARY_BEAM_ELLIPTICAL: True, 
                 KEYS.PRIMARY_BEAM_HALF_DIMENSIONS:(1.1, 1.2)})

@pytest.fixture
def attenuator(beam, material, density):
    return Attenuator({KEYS.SAMPLEn_RINNER.format(''):0.15,
                        KEYS.SAMPLEn_ROUTER.format(''):0.25,
                        KEYS.SAMPLEn_CHEMICAL_FORMULA.format(''): material,
                        KEYS.SAMPLEn_DENSITY.format(''): density,
                        KEYS.BEAM: beam})

@pytest.fixture(scope='module')
def transmission_map(beam):
    cap_in = 0.05 # cm
    cap_out = cap_in + 0.001 # cm
    roo2 = 0.5**0.5
    det = Detector({KEYS.DETECTOR_DISTANCE: 234.,
                    KEYS.PIXEL_SIZES: (.15, .15), # mm
                    KEYS.PIXEL_NUMBERS: (2880, 2880),
                    KEYS.DETECTOR_ORIGIN: [305., 305., 234.], # mm
                    KEYS.DETECTOR_UI: [-roo2, roo2, 0.],
                    KEYS.DETECTOR_UK: [0., 0., -1.],
                    KEYS.DETECTOR_THICKNESS: 0.5, # mm
                    KEYS.DETECTOR_MATERIAL: "CsI",
                    KEYS.DETECTOR_DENSITY: 4.5}) # g/cm³

    inner = Attenuator({KEYS.SAMPLEn_RINNER.format(''):0.0,
                        KEYS.SAMPLEn_ROUTER.format(''):cap_in,
                        KEYS.SAMPLEn_CHEMICAL_FORMULA.format(''): 'LaB6',
                        KEYS.SAMPLEn_DENSITY.format(''):2.25,
                        KEYS.BEAM: beam})

    outer = Attenuator({KEYS.SAMPLEn_RINNER.format(''):cap_in,
                        KEYS.SAMPLEn_ROUTER.format(''):cap_out,
                        KEYS.SAMPLEn_CHEMICAL_FORMULA.format(''): 'SiO2',
                        KEYS.SAMPLEn_DENSITY.format(''):2.5,
                        KEYS.BEAM: beam})

    tmaps = TransmissionMap({"n_pixels": (30, 30)})
    return tmaps.calculate((inner, outer), beam, det)

@pytest.fixture
def dummy_serializer():
    d = DummySerializer()
    d.start_object('test')
    d.add_property('test_property', 100)
    return d

@pytest.fixture
def attenuator_serializer():
    a = AttenuatorSerializer()
    a.start_object('test')
    a.add_property(KEYS.SAMPLE_NUMBER, 0)
    return a
