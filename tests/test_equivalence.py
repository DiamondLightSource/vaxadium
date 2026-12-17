"""1D-vs-2D equivalence (vaxadium plan, Phase 3b tests; §2.6).

One set of Eiger frames is processed twice: by the 2D path, over every pixel,
and by the 1D path, from a pattern reduced from the same frames over the
vertical wedge as eiger-correction does (divided per pixel by ε and P,
solid-angle corrected). Both use the same shell simulation.

For an isotropic sample the two must agree: every correction is either per
pixel (2D) or per wedge-averaged bin (1D), and they differ only in second
order (the attenuation's small variation across the detector). Texture, an
intensity that depends on φ, must break the agreement, since the 2D path
sees the whole detector and the 1D path only the wedge: that is the
anisotropy the sub-wedge check upstream exists to catch.
"""

import numpy as np
from pyFAI.detectors import detector_factory
from pyFAI.integrator.azimuthal import AzimuthalIntegrator

from i15_1_processing_configuration.reduced_pattern import (
    AppliedCorrections,
    DetectorEfficiency,
    ReducedPattern,
)
from i15_1_processing_configuration.reduced_pattern import write as write_patterns
from vaxadium.configurator import (
    BeamConfigurator,
    ComponentConfigurator,
    DatasetConfigurator,
    DetectorConfigurator,
    OutputConfigurator,
    SettingsConfigurator,
    VxdmConfigurator,
)
from vaxadium.physics import detector_efficiency
from vaxadium.runner import run_configuration
from vaxadium.simulation import pixel_phi

from .conftest import write_frames
from .shell_files import solid_angles, write_shell_file

ENERGY = 76.69
WAVELENGTH = 12.398419843320026 / ENERGY  # Å
F = 0.95
SENSOR = ("CdTe", 5.85, 1.0)  # material, density g/cm³, thickness mm
PHI_MAX = 15.0
#: The 1D path corrects the wedge-averaged pattern for the wedge-averaged
#: attenuation and uses R/ε at normal incidence; the 2D path does both per
#: pixel. For this thin, weakly absorbing sample that difference is small.
TOLERANCE = 1e-4
SIM_TTH = np.arange(0.0, 30.5, 0.5)
SIM_PHI = np.arange(0.0, 91.0, 15.0)
SIM_E = np.arange(0.0, 79.0, 2.0)


def _ai():
    """A real Eiger2 CdTe 500k, 250 mm away, just above the beam (vertical
    scattering), turned slightly"""
    return AzimuthalIntegrator(
        dist=0.25,
        poni1=-0.005,
        poni2=0.0385,
        rot1=0.02,
        wavelength=WAVELENGTH * 1e-10,
        detector=detector_factory("Eiger2CdTe_500k"),
    )


def _q(tth_deg):
    return 4 * np.pi * np.sin(np.radians(tth_deg) / 2) / WAVELENGTH


def _sample(tth_deg, phi_deg, texture=0.0):
    """A smooth sample signal with some structure. ``texture`` makes the
    structure depend on φ, as preferred orientation would: a φ dependence
    the same at every Q is only a scale, which the normalisation absorbs."""
    q = _q(tth_deg)
    structure = 3 * np.sin(2.5 * q) / (1 + q)
    return (
        10
        + 5 * np.exp(-q / 6)
        + structure * (1 + texture * np.cos(np.radians(2 * phi_deg)))
    )


def _shell(path):
    """An isotropic simulation (once P is divided out), mostly elastic"""
    centres = lambda e: 0.5 * (e[:-1] + e[1:])  # noqa: E731
    tth, phi = np.meshgrid(centres(SIM_TTH), centres(SIM_PHI), indexing="ij")
    t, p = np.radians(tth), np.radians(phi)
    pol = 0.5 * (1 + np.cos(t) ** 2 - F * (2 * np.sin(p) ** 2 - 1) * np.sin(t) ** 2)
    photons = 10**13
    expected = 1e-3 * (1 + 0.5 * np.exp(-_q(tth) / 6)) * pol
    expected *= solid_angles(SIM_TTH, SIM_PHI, True) * photons
    counts = np.zeros(tth.shape + (SIM_E.size - 1,))
    counts[..., int(ENERGY // 2)] = np.rint(0.95 * expected)
    counts[..., int(ENERGY // 2) - 6] = np.rint(0.05 * expected)  # inelastic
    write_shell_file(
        path,
        counts,
        SIM_TTH,
        SIM_PHI,
        SIM_E,
        fold=True,
        photons=photons,
        energy_kev=ENERGY,
        polarization=F,
        components=[
            dict(
                name="sample",
                role="sample",
                material="sample",
                density=2.2 * 0.6,
                atoms=["Si", "O"],
                fractions=[0.4674, 0.5326],
                dims=[0.0, 0.39, 20.0, 0.0, 6.283],
            )
        ],
    )
    return path


def _frames(ai, texture=0.0):
    """Sample and background frames: isotropic intensities × the per-pixel
    factors a detector applies (P, ε at the pixel's incidence, solid angle).
    ``texture`` adds a φ dependence to the sample."""
    tth = np.degrees(ai.twoThetaArray())
    phi = pixel_phi(ai.chiArray())
    d1, d2 = np.indices(ai.detector.shape)
    eps = detector_efficiency(*SENSOR, ENERGY, ai.cos_incidence(d1, d2))
    per_pixel = ai.polarization(factor=F) * eps * ai.solidAngleArray(absolute=True)
    sample = _sample(tth, phi, texture)
    return 1e9 * sample * per_pixel, 1e9 * 0.5 * per_pixel, eps


def _reduce(ai, frame, eps, label):
    """What eiger-correction writes: the vertical wedge, divided per pixel by
    ε and P, solid-angle corrected"""
    phi = pixel_phi(ai.chiArray())
    up = np.sin(ai.chiArray()) > 0
    outside = ~((phi <= PHI_MAX) & up)
    result = ai.integrate1d(
        frame / eps,
        800,
        unit="2th_deg",
        correctSolidAngle=True,
        polarization_factor=F,
        mask=outside,
    )
    tth, intensity = result.radial, result.intensity
    ok = result.count > 0 if hasattr(result, "count") else intensity > 0
    return ReducedPattern(
        two_theta=tth,
        intensity=np.where(ok, intensity, np.nan),
        sigma=np.where(ok, 1e-6 * np.abs(intensity) + 1e-12, np.nan),
        wavelength=WAVELENGTH,
        phi_max=PHI_MAX,
        side="up",
        applied=AppliedCorrections(
            polarization_factor=F,
            solid_angle=True,
            monitor=True,
            detector_efficiency=DetectorEfficiency(
                SENSOR[0], SENSOR[2], SENSOR[1], ENERGY, "total"
            ),
        ),
        label=label,
    )


def _configs(tmp_path, texture=0.0):
    ai = _ai()
    ai.save(str(tmp_path / "eiger.poni"))
    sample, background, eps = _frames(ai, texture)
    sim = _shell(tmp_path / "sim.nxs")
    key = "/entry/eiger/data"
    write_frames(tmp_path / "sample.nxs", sample[None], key=key)
    write_frames(tmp_path / "background.nxs", background[None], key=key)
    write_patterns(tmp_path / "sample_1d.nxs", [_reduce(ai, sample, eps, "s")])
    write_patterns(tmp_path / "background_1d.nxs", [_reduce(ai, background, eps, "b")])

    def config(dataset, background_dataset, out):
        return VxdmConfigurator(
            beam=BeamConfigurator(
                direction=(0, 0, 1), energy=ENERGY, size=(0.7, 0.1), polarization=F
            ),
            detector=DetectorConfigurator(
                poni_filepath=tmp_path / "eiger.poni",
                sensor_material=SENSOR[0],
                sensor_density=SENSOR[1],
                sensor_thickness=SENSOR[2],
            ),
            settings=SettingsConfigurator(
                qmin=0.0,
                qmax_inst=6.8,
                qmax=6.5,
                transmission_map_pixels=4,
                transmission_map_voxels=4,
            ),
            sample=ComponentConfigurator(
                name="sample",
                formula="SiO2",
                density=2.2,
                volume_fraction=0.6,
                shape="cylinder",
                dimensions=(0.0, 0.78, 40.0),
                dataset=dataset,
                simulation=DatasetConfigurator(path=sim),
            ),
            background=background_dataset,
            output=OutputConfigurator(filepath=tmp_path / out),
        )

    two_d = config(
        DatasetConfigurator(path=tmp_path / "sample.nxs", key=key),
        DatasetConfigurator(path=tmp_path / "background.nxs", key=key),
        "results_2d.nxs",
    )
    one_d = config(
        DatasetConfigurator(
            source_type="reduced_pattern", path=tmp_path / "sample_1d.nxs"
        ),
        DatasetConfigurator(
            source_type="reduced_pattern", path=tmp_path / "background_1d.nxs"
        ),
        "results_1d.nxs",
    )
    return two_d, one_d


def _difference(tmp_path, texture):
    two_d, one_d = _configs(tmp_path, texture)
    r2 = run_configuration(two_d).results[0]
    r1 = run_configuration(one_d).results[0]
    q = r1.q_inst
    measured = (q > 1.5) & (q < 6.8)  # inside the data and qmax_inst
    return np.max(np.abs(r1.dscs[measured] - r2.dscs[measured])), r1, r2


def test_isotropic_data_give_the_same_result_in_1d_and_2d(tmp_path):
    difference, r1, r2 = _difference(tmp_path, texture=0.0)
    assert difference < TOLERANCE
    np.testing.assert_allclose(r1.q_inst, r2.q_inst)


def test_texture_breaks_the_agreement(tmp_path):
    difference, _, _ = _difference(tmp_path, texture=0.5)
    assert difference > 10 * TOLERANCE
