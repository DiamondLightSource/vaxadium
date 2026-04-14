from collections import namedtuple

import numpy as np
import pytest
from pyFAI.integrator.azimuthal import AzimuthalIntegrator

from vaxadium.configuration import AXISKEYS, LockedDict, defaultconfig
from vaxadium.constants import KEYS
from vaxadium.core.detector import Detector
from vaxadium.core.units import Q_
from vaxadium.io.outputs import Outputter
from vaxadium.io.serializers import (
    AttenuatorsSerializer,
    BeamSerializer,
    DetectorSerializer,
)
from vaxadium.scaler import ScaledResult
from vaxadium.transmission import Attenuator, Beam, TransmissionMap


################
#     Slow     #
################
def pytest_configure(config):
    config.addinivalue_line("markers", "slow:: mark test as slow")


def pytest_addoption(parser):
    parser.addoption(
        "--runslow", action="store_true", default=False, help="run slow tests"
    )


def pytest_collection_modifyitems(config, items):
    if config.getoption("--runslow"):
        # --runslow given in cli: do not skip slow tests
        return
    skip_slow = pytest.mark.skip(reason="need --runslow option to run")
    for item in items:
        if "slow" in item.keywords:
            item.add_marker(skip_slow)


################
#   Fixtures   #
################


@pytest.fixture
def material():
    return "SiO2"


@pytest.fixture
def density():
    return 2.25


@pytest.fixture
def sample(material, density):
    Sample = namedtuple("Sample", ["material", "density"])
    return Sample(material, density)


@pytest.fixture(scope="module")
def beam():
    return Beam(
        {
            KEYS.PRIMARY_BEAM_ENERGY: 76.6,
            KEYS.PRIMARY_BEAM_DIRECTION: [0.0, 0.0, 1.0],
            KEYS.PRIMARY_BEAM_ELLIPTICAL: True,
            KEYS.PRIMARY_BEAM_HALF_DIMENSIONS: (1.1, 1.2),
        }
    )


@pytest.fixture
def attenuator(beam, material, density):
    return Attenuator(
        {
            KEYS.SAMPLEn_RINNER.format(""): 0.15,
            KEYS.SAMPLEn_ROUTER.format(""): 0.25,
            KEYS.SAMPLEn_CHEMICAL_FORMULA.format(""): material,
            KEYS.SAMPLEn_DENSITY.format(""): density,
            KEYS.SAMPLEn_VOLUME_FRACTION.format(""): 1,
            KEYS.BEAM: beam,
        }
    )


@pytest.fixture(scope="module")
def transmission_map(beam):
    cap_in = 0.05  # cm
    cap_out = cap_in + 0.001  # cm
    roo2 = 0.5**0.5
    det = Detector(
        {
            KEYS.DETECTOR_DISTANCE: 234.0,
            KEYS.PIXEL_SIZES: (0.15, 0.15),  # mm
            KEYS.PIXEL_NUMBERS: (2880, 2880),
            KEYS.DETECTOR_ORIGIN: [305.0, 305.0, 234.0],  # mm
            KEYS.DETECTOR_UI: [-roo2, roo2, 0.0],
            KEYS.DETECTOR_UK: [0.0, 0.0, -1.0],
            KEYS.DETECTOR_THICKNESS: 0.5,  # mm
            KEYS.DETECTOR_MATERIAL: "CsI",
            KEYS.DETECTOR_DENSITY: 4.5,
        }
    )  # g/cm**3

    inner = Attenuator(
        {
            KEYS.SAMPLEn_RINNER.format(""): 0.0,
            KEYS.SAMPLEn_ROUTER.format(""): cap_in,
            KEYS.SAMPLEn_CHEMICAL_FORMULA.format(""): "LaB6",
            KEYS.SAMPLEn_DENSITY.format(""): 2.25,
            KEYS.SAMPLEn_VOLUME_FRACTION.format(""): 1,
            KEYS.BEAM: beam,
        }
    )

    outer = Attenuator(
        {
            KEYS.SAMPLEn_RINNER.format(""): cap_in,
            KEYS.SAMPLEn_ROUTER.format(""): cap_out,
            KEYS.SAMPLEn_CHEMICAL_FORMULA.format(""): "SiO2",
            KEYS.SAMPLEn_DENSITY.format(""): 2.5,
            KEYS.SAMPLEn_VOLUME_FRACTION.format(""): 1,
            KEYS.BEAM: beam,
        }
    )

    tmaps = TransmissionMap({"n_pixels": (30, 30)})
    return tmaps.calculate((inner, outer), beam, det)


@pytest.fixture(scope="module")
def blank_attenuator_serializer():
    a = AttenuatorsSerializer()
    a.start_object("test")
    a.add_property(KEYS.SOURCE_FILE, "test")
    a.add_property(KEYS.SAMPLE_NUMBER, 0)
    return a


@pytest.fixture(scope="module")
def single_attenuator_serializer():
    a = AttenuatorsSerializer()
    a.start_object("test")
    a.add_property(KEYS.SOURCE_FILE, "test")
    a.add_property(KEYS.SAMPLE_NUMBER, 1)
    a.add_property(KEYS.SAMPLEn_DIMENSIONS.format(0), Q_((1.0, 0.0, 40), units="mm"))
    a.add_property(KEYS.SAMPLEn_CHEMICAL_FORMULA.format(0), "H2SO4")
    a.add_property(KEYS.SAMPLEn_DENSITY.format(0), Q_("1.0 Mg/m**3"))
    a.add_property(KEYS.SAMPLEn_VOLUME_FRACTION.format(0), 1.0)
    return a


@pytest.fixture(scope="module")
def double_attenuator_serializer():
    a = AttenuatorsSerializer()
    a.start_object("test")
    a.add_property(KEYS.SOURCE_FILE, "test")
    a.add_property(KEYS.SAMPLE_NUMBER, 2)
    a.add_property(KEYS.SAMPLEn_DIMENSIONS.format(0), Q_((1.0, 0.0, 40), units="mm"))
    a.add_property(KEYS.SAMPLEn_CHEMICAL_FORMULA.format(0), "H2SO4")
    a.add_property(KEYS.SAMPLEn_DENSITY.format(0), Q_("1.0 g/cm**3"))
    a.add_property(KEYS.SAMPLEn_VOLUME_FRACTION.format(0), 1.0)

    a.add_property(KEYS.SAMPLEn_DIMENSIONS.format(1), Q_((1.2, 1.0, 40), units="mm"))
    a.add_property(KEYS.SAMPLEn_CHEMICAL_FORMULA.format(1), "SiO2")
    a.add_property(KEYS.SAMPLEn_DENSITY.format(1), Q_("2.1 g/cm**3"))
    a.add_property(KEYS.SAMPLEn_VOLUME_FRACTION.format(1), 1.0)
    return a


@pytest.fixture
def beam_serializer(scope="module"):
    b = BeamSerializer()
    b.start_object("test")
    b.add_property(KEYS.SOURCE_FILE, "test")
    b.add_property(KEYS.PRIMARY_BEAM_ENERGY, Q_("100keV"))
    b.add_property(KEYS.PRIMARY_BEAM_DIRECTION, (0.0, 0.0, 1.0))
    b.add_property(KEYS.PRIMARY_BEAM_HALF_DIMENSIONS, Q_((1.0, 1.0), "mm"))
    b.add_property(KEYS.PRIMARY_BEAM_ELLIPTICAL, False)
    return b


@pytest.fixture
def detector_serializer(scope="module"):
    d = DetectorSerializer()
    d.start_object("test")
    d.add_property(KEYS.SOURCE_FILE, "test")
    d.add_property(KEYS.DETECTOR_DISTANCE, Q_("0.25m"))
    d.add_property(KEYS.PIXEL_NUMBERS, (2880, 2880))
    d.add_property(KEYS.PIXEL_SIZES, Q_((0.001, 0.001), "m"))
    d.add_property(KEYS.DETECTOR_ORIGIN, Q_((0, 0, 0), "m"))
    d.add_property(KEYS.DETECTOR_UI, (0, 1, 0))
    d.add_property(KEYS.DETECTOR_UK, (0, 0, 1))
    d.add_property(KEYS.DETECTOR_THICKNESS, Q_(1, "mm"))
    d.add_property(KEYS.DETECTOR_MATERIAL, "CsI")
    d.add_property(KEYS.DETECTOR_DENSITY, Q_("2g/cm**3"))
    return d


@pytest.fixture
def locked_dict():
    return LockedDict(defaultconfig)


@pytest.fixture
def ai():
    config = {}
    config["poni_version"] = 2
    config["detector"] = "detector"
    config["detector_config"] = {
        "pixel1": 0.01,
        "pixel2": 0.01,
        "max_shape": [100, 100],
    }
    ai = AzimuthalIntegrator().set_config(config)
    ai.set_wavelength(0.1)
    return ai


@pytest.fixture
def scaled_result():
    q = np.arange(0, 20, 0.01)
    sofq = np.sin(q)
    rho = 0.1
    g0_minus_1 = 2
    scaled = ScaledResult(q, sofq, rho, g0_minus_1)
    # add sofq explicitly
    scaled.sofq = sofq
    return scaled


@pytest.fixture
def outputter_without_txt():
    return Outputter(AXISKEYS.Q, "Å⁻¹", "sofq", False)


@pytest.fixture
def outputter_with_txt():
    return Outputter(AXISKEYS.Q, "Å⁻¹", "sofq", True)
