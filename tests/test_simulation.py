"""The simulated sample scattering shared by both paths (vaxadium.simulation)."""

import numpy as np
import pytest

from i15_1_processing_configuration import ComponentConfigurator
from vaxadium.build import make_attenuator, make_beam
from vaxadium.configurator import BeamConfigurator
from vaxadium.physics import efficiency_ratio
from vaxadium.shell import ShellSimulation
from vaxadium.simulation import (
    ShellModel,
    SimulationError,
    corrected,
    cos_nodes,
    pixel_phi,
    simulation_maps,
    treated,
)

from .shell_files import solid_angles, write_shell_file

TTH = np.arange(0.0, 62.0, 2.0)
PHI = np.arange(0.0, 91.0, 30.0)
E = np.arange(0.0, 81.0, 2.0)
SENSOR = ("CdTe", 5.85, 1.0)


def _sim(path, phi_slope=0.0, inelastic=0.0, fold=True, photons=10**13):
    centres = lambda e: 0.5 * (e[:-1] + e[1:])  # noqa: E731
    tth, phi = np.meshgrid(centres(TTH), centres(PHI), indexing="ij")
    expected = 1e-3 * (1 + np.exp(-tth / 20)) * (1 + phi_slope * phi / 90)
    expected *= solid_angles(TTH, PHI, True) * photons
    counts = np.zeros(tth.shape + (E.size - 1,))
    counts[..., 38] = np.rint((1 - inelastic) * expected)
    counts[..., 25] = np.rint(inelastic * expected)  # ~51 keV
    write_shell_file(
        path,
        counts,
        TTH,
        PHI,
        E,
        fold=fold,
        photons=photons,
        components=[
            dict(
                name="sample",
                role="sample",
                material="sample",
                density=1.32,
                atoms=["Si", "O"],
                fractions=[0.4674, 0.5326],
                dims=[0.0, 0.39, 20.0, 0.0, 6.283],
            )
        ],
    )
    return ShellSimulation.read(path)


def _attenuators():
    return [
        make_attenuator(
            ComponentConfigurator(
                formula="SiO2",
                density=1.32,
                volume_fraction=1.0,
                shape="cylinder",
                dimensions=(0.0, 0.78, 40.0),
            )
        )
    ]


def _beam():
    return make_beam(
        BeamConfigurator(direction=(0, 0, 1), energy=76.69, size=(0.7, 0.1))
    )


def _model(sim, nodes=(1.0,), sensor=SENSOR):
    return ShellModel(sim, None, _attenuators(), _beam(), 4, 0.95, sensor, nodes)


def _expected(sim, cos_alpha=1.0, sensor=SENSOR):
    """Per (2θ, φ) bin, as ShellModel builds it before smoothing"""
    response = efficiency_ratio(*sensor, sim.incident_energy, cos_alpha, "total")
    cols = np.ones(sim.azimuthal.size, bool)
    maps = simulation_maps(sim, _attenuators(), _beam(), 4, cols)
    return corrected(treated(sim, 0.95, response), None, maps)[0]


def test_at_the_bin_centres_the_model_is_the_corrected_simulation(tmp_path):
    sim = _sim(tmp_path / "s.nxs", phi_slope=0.5)
    model = _model(sim)
    tth, phi = np.meshgrid(sim.two_theta[2:-2], sim.azimuthal, indexing="ij")
    values = model(tth, phi, np.ones_like(tth))
    np.testing.assert_allclose(values, _expected(sim)[2:-2], rtol=2e-3)


def test_phi_is_interpolated_between_centres_and_flat_beyond(tmp_path):
    sim = _sim(tmp_path / "s.nxs", phi_slope=0.5)
    model = _model(sim)
    tth = np.full(4, 31.0)
    lo, mid, hi = sim.azimuthal  # 15, 45, 75
    values = model(tth, np.array([0.0, lo, 30.0, 90.0]), np.ones(4))
    at = model(np.full(3, 31.0), np.array([lo, mid, hi]), np.ones(3))
    assert values[0] == pytest.approx(at[0])  # flat below the first centre
    assert values[2] == pytest.approx(0.5 * (at[0] + at[1]))
    assert values[3] == pytest.approx(at[2])  # flat beyond the last centre


def test_the_sensor_response_follows_the_angle_of_incidence(tmp_path):
    sim = _sim(tmp_path / "s.nxs", inelastic=0.3)
    model = _model(sim, nodes=(0.8, 1.0))
    tth = np.full(3, 31.0)
    phi = np.full(3, 45.0)
    at_08, at_09, at_10 = model(tth, phi, np.array([0.8, 0.9, 1.0]))
    j = 1  # the φ = 45° column
    i = np.argmin(np.abs(sim.two_theta - 31.0))
    for value, c in ((at_08, 0.8), (at_10, 1.0)):
        assert value == pytest.approx(_expected(sim, c)[i, j], rel=3e-3)
    assert at_09 == pytest.approx(0.5 * (at_08 + at_10))
    # lower-energy photons are relatively better detected at normal incidence
    assert at_10 > at_08


def test_an_elastic_simulation_barely_depends_on_the_incidence(tmp_path):
    """Only through the elastic bin's centre (77 keV) not being E₀ exactly"""
    sim = _sim(tmp_path / "s.nxs")
    model = _model(sim, nodes=(0.8, 1.0))
    a, b = model(np.full(2, 31.0), np.full(2, 45.0), np.array([0.8, 1.0]))
    assert a == pytest.approx(b, rel=2e-3)


def test_pixels_outside_the_simulation_are_refused(tmp_path):
    sim = _sim(tmp_path / "s.nxs")
    model = _model(sim)
    with pytest.raises(SimulationError, match="2θ"):
        model(np.array([65.0]), np.array([10.0]), np.ones(1))


def test_the_simulation_must_reach_the_detectors_phi(tmp_path):
    sim = _sim(tmp_path / "s.nxs")
    model = _model(sim)
    model.phi_max = 30.0
    with pytest.raises(SimulationError, match="phi_max"):
        model.check_coverage(np.array([10.0]), np.array([40.0]))


def test_an_unfolded_simulation_is_refused(tmp_path):
    sim = _sim(tmp_path / "s.nxs")
    sim.fold = False
    with pytest.raises(SimulationError, match="folded"):
        _model(sim)


@pytest.mark.parametrize(
    "chi, phi", [(0, 90), (90, 0), (-90, 0), (180, 90), (45, 45), (-135, 45)]
)
def test_pixel_phi(chi, phi):
    """pyFAI's χ is measured from the polarisation direction (+x); φ is the
    angle out of the vertical plane"""
    assert pixel_phi(np.radians(chi)) == pytest.approx(phi)


def test_cos_nodes():
    assert list(cos_nodes(np.array([0.9, 1.0]), 3)) == pytest.approx([0.9, 0.95, 1.0])
    assert len(cos_nodes(np.full(5, 1.0))) == 1


def _with_fluorescence(path, fluorescence):
    """_sim's elastic pattern plus a line at ~31 keV (energy bin 15)"""
    centres = lambda e: 0.5 * (e[:-1] + e[1:])  # noqa: E731
    tth, _ = np.meshgrid(centres(TTH), centres(PHI), indexing="ij")
    photons = 10**13
    expected = 1e-3 * (1 + np.exp(-tth / 20)) * solid_angles(TTH, PHI, True) * photons
    counts = np.zeros(tth.shape + (E.size - 1,))
    counts[..., 38] = np.rint(expected)
    counts[..., 15] = np.rint(fluorescence * expected)
    write_shell_file(path, counts, TTH, PHI, E, fold=True, photons=photons)
    return ShellSimulation.read(path)


def test_photons_below_the_threshold_are_not_in_the_treated_simulation(tmp_path):
    from i15_1_processing_configuration.reduced_pattern import (
        AppliedCorrections,
        DetectorEfficiency,
        ReducedPattern,
    )
    from vaxadium.oned import data_treatment

    with_line = _with_fluorescence(tmp_path / "a.nxs", 0.3)
    without = _with_fluorescence(tmp_path / "b.nxs", 0.0)
    pattern = ReducedPattern(
        two_theta=np.array([1.0, 2.0]),
        intensity=np.ones(2),
        sigma=np.ones(2),
        wavelength=0.16167,
        applied=AppliedCorrections(
            polarization_factor=0.95,
            detector_efficiency=DetectorEfficiency(
                *SENSOR[:1], 0.75, 5.85, 76.69, "total", 38.35
            ),
        ),
    )
    f, response = data_treatment(pattern)
    np.testing.assert_allclose(
        treated(with_line, f, response)[0], treated(without, f, response)[0]
    )
    # without a threshold the line would be counted
    no_cut = DetectorEfficiency("CdTe", 0.75, 5.85, 76.69, "total")
    pattern.applied.detector_efficiency = no_cut
    f, response = data_treatment(pattern)
    assert np.all(treated(with_line, f, response)[0] > treated(without, f, response)[0])


def test_the_2d_model_drops_photons_below_the_threshold(tmp_path):
    with_line = _with_fluorescence(tmp_path / "a.nxs", 0.3)
    without = _with_fluorescence(tmp_path / "b.nxs", 0.0)

    def model(sim):
        return ShellModel(
            sim, None, _attenuators(), _beam(), 4, 0.95, SENSOR, (1.0,), 38.35
        )

    tth, phi, cos = np.full(3, 31.0), np.array([10.0, 45.0, 80.0]), np.ones(3)
    np.testing.assert_allclose(
        model(with_line)(tth, phi, cos), model(without)(tth, phi, cos)
    )
