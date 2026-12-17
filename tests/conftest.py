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


##########################
#  Experiment files      #
##########################

# square: TransmissionMap.upscale_maps only works for square detectors
FRAME_SHAPE = (40, 40)
PIXEL_SIZE = 2e-4  # m
ENERGY_KEV = 76.69
TEMPERATURES = [300.0, 350.0, 400.0]


def _wavelength_m(energy_kev):
    return 12.398419843320026 / energy_kev * 1e-10


def write_poni(path, shape=FRAME_SHAPE, wavelength=_wavelength_m(ENERGY_KEV)):
    from pyFAI.detectors import Detector as PDetector

    ai = AzimuthalIntegrator(
        dist=0.25,
        poni1=0.004,
        poni2=0.005,
        rot1=0.01,
        rot2=-0.02,
        rot3=0.0,
        wavelength=wavelength,
        detector=PDetector(pixel1=PIXEL_SIZE, pixel2=PIXEL_SIZE, max_shape=shape),
    )
    ai.save(str(path))
    return path


def write_frames(path, frames, key="/entry/pe2AD/data", axes=None, unique_keys=None):
    """frames has shape scan_shape + FRAME_SHAPE"""
    import h5py

    with h5py.File(path, "w", libver="latest") as f:
        f[key] = frames
        for axis_key, values in (axes or {}).items():
            f[axis_key] = values
        if unique_keys is not None:
            scan_shape = frames.shape[:-2]
            f[unique_keys] = np.arange(1, np.prod(scan_shape) + 1).reshape(
                *scan_shape, 1, 1
            )
    return path


def write_mask(path, mask, key="/entry/mask/mask"):
    import h5py

    with h5py.File(path, "w") as f:
        f[key] = mask
    return path


SIM_TTH_EDGES = np.linspace(0.0, 4.0, 17)  # covers the fixture detector
SIM_PHI_EDGES = np.arange(0.0, 91.0, 15.0)
SIM_ENERGY_EDGES = np.arange(0.0, 81.0, 2.0)


def write_simulation(
    path, name, energy_kev=ENERGY_KEV, seed=0, polarization=0.95, sample=True
):
    """A g4diffsim-shell file (tests/shell_files.py) covering the fixture
    detector: a smooth, mostly elastic pattern with Poisson noise. ``sample``
    False leaves out the sample (an empty-container simulation)."""
    from .shell_files import solid_angles, write_shell_file

    rng = np.random.default_rng(seed)
    centres = lambda e: 0.5 * (e[:-1] + e[1:])  # noqa: E731
    tth, _ = np.meshgrid(centres(SIM_TTH_EDGES), centres(SIM_PHI_EDGES), indexing="ij")
    photons = 10**9
    expected = (
        (1e-1 if sample else 2e-2)  # ∫ q² sim > |k_m| over the fixture q range
        * (1 + 0.3 * np.exp(-tth))
        * solid_angles(SIM_TTH_EDGES, SIM_PHI_EDGES, True)
        * photons
    )
    counts = np.zeros(expected.shape + (SIM_ENERGY_EDGES.size - 1,))
    elastic = int(energy_kev // 2)
    counts[..., elastic] = rng.poisson(0.9 * expected)
    counts[..., elastic - 5] = rng.poisson(0.1 * expected)  # inelastic
    components = [
        dict(
            name="capillary",
            role="container",
            material="silica",
            density=2.2,
            atoms=["Si", "O"],
            fractions=[0.4674, 0.5326],
            dims=[0.39, 0.5, 20.0, 0.0, 6.283],
        )
    ]
    if sample:
        components.append(
            dict(
                name=name,
                role="sample",
                material="sample",
                density=2.2 * 0.6,
                atoms=["Si", "O"],
                fractions=[0.4674, 0.5326],
                dims=[0.0, 0.39, 20.0, 0.0, 6.283],
            )
        )
    return write_shell_file(
        path,
        counts,
        SIM_TTH_EDGES,
        SIM_PHI_EDGES,
        SIM_ENERGY_EDGES,
        fold=True,
        photons=photons,
        energy_kev=energy_kev,
        polarization=polarization,
        components=components,
    )


@pytest.fixture
def experiment_config(tmp_path):
    """A complete VxdmConfigurator whose files all exist in tmp_path"""
    from vaxadium.configurator import (
        BeamConfigurator,
        ComponentConfigurator,
        DatasetConfigurator,
        DetectorConfigurator,
        OutputConfigurator,
        SettingsConfigurator,
        VxdmConfigurator,
    )

    rng = np.random.default_rng(1)
    n = len(TEMPERATURES)
    sample_data = write_frames(
        tmp_path / "sample.nxs",
        100 + rng.random((n, *FRAME_SHAPE)),
        axes={"/entry/pe2AD/temperature": TEMPERATURES},
        unique_keys="/entry/diamond_scan/keys/uniqueKeys",
    )
    container_data = write_frames(
        tmp_path / "container.nxs", 10 + rng.random((1, *FRAME_SHAPE))
    )
    background_data = write_frames(
        tmp_path / "background.nxs", 1 + rng.random((1, *FRAME_SHAPE))
    )
    mask = np.zeros(FRAME_SHAPE, dtype=np.uint8)
    mask[:, :2] = 1
    mask_file = write_mask(tmp_path / "mask.nxs", mask)

    return VxdmConfigurator(
        beam=BeamConfigurator(direction=(0, 0, 1), energy=ENERGY_KEV, size=(0.7, 0.1)),
        detector=DetectorConfigurator(
            poni_filepath=write_poni(tmp_path / "calibration.poni"),
            mask=DatasetConfigurator(path=mask_file),
            sensor_material="CdTe",
            sensor_density=5.85,
            sensor_thickness=1.0,
        ),
        settings=SettingsConfigurator(
            transmission_map_pixels=4, transmission_map_voxels=8
        ),
        sample=ComponentConfigurator(
            name="sample",
            formula="SiO2",
            density=2.2,
            volume_fraction=0.6,
            shape="cylinder",
            dimensions=(0.0, 0.78, 40.0),
            dataset=DatasetConfigurator(
                path=sample_data,
                key="/entry/pe2AD/data",
                axes=["/entry/pe2AD/temperature"],
            ),
            simulation=DatasetConfigurator(
                path=write_simulation(tmp_path / "sample_sim.nxs", "sample")
            ),
        ),
        containers=[
            ComponentConfigurator(
                name="capillary",
                formula="SiO2",
                density=2.2,
                volume_fraction=1.0,
                shape="cylinder",
                dimensions=(0.78, 1.0, 40.0),
                dataset=DatasetConfigurator(
                    path=container_data, key="/entry/pe2AD/data"
                ),
                simulation=DatasetConfigurator(
                    path=write_simulation(
                        tmp_path / "capillary_sim.nxs",
                        "capillary",
                        seed=2,
                        sample=False,
                    )
                ),
            )
        ],
        background=DatasetConfigurator(path=background_data, key="/entry/pe2AD/data"),
        output=OutputConfigurator(filepath=tmp_path / "results.nxs"),
    )
