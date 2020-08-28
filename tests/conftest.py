import pytest

from grimpeur.transmission import Beam
from grimpeur.transmission import Attenuator
from grimpeur.core.detector import Detector
from grimpeur.transmission import TransmissionMap
from grimpeur.constants import KEYS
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
    return Beam({KEYS.PRIMARY_BEAM_ENERGY: 76.6,KEYS.PRIMARY_BEAM_DIRECTION: [0., 0., 1.], KEYS.PRIMARY_BEAM_ELLIPTICAL:True, KEYS.PRIMARY_BEAM_DIMENSIONS:(1.1, 1.2)})

@pytest.fixture
def attenuator(beam, material, density):
    return Attenuator({"r_inner":0.15, "r_outer":0.25, "material": material, "density": density, "beam": beam})

@pytest.fixture(scope='module')
def transmission_map(beam):
    cap_in = 0.05 # cm
    cap_out = cap_in + 0.001 # cm
    roo2 = 0.5**0.5
    det = Detector({"distance": 234., "pixel_size": (.15, .15), # mm
                    "n_pixels": (2880, 2880),
                    "origin": [305., 305., 234.], # mm
                    "ui": [-roo2, roo2, 0.],
                    "uk": [0., 0., -1.],
                    "thickness": 0.5, # mm
                    "material": "CsI", "density": 4.5}) # g/cm³
    inner = Attenuator({"r_inner": 0., "r_outer": cap_in, "material": "LaB6", "density": 2.25, "beam": beam})
    outer = Attenuator({"r_inner": cap_in, "r_outer": cap_out, "material": "SiO2", "density": 2.5, "beam": beam})

    tmaps = TransmissionMap({"n_pixels": (30, 30)})
    return tmaps.calculate((inner, outer), beam, det)
