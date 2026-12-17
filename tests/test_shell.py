from pathlib import Path

import h5py
import numpy as np
import pytest

from vaxadium.physics import detector_efficiency, efficiency_ratio
from vaxadium.shell import ShellFormatError, ShellSimulation

from .shell_files import solid_angles, write_shell_file

TTH = np.arange(2.0, 121.0, 1.0)  # 118 bins
PHI = np.arange(0.0, 46.0, 5.0)  # 9 bins, folded
AZ = np.arange(-180.0, 181.0, 5.0)  # 72 bins, unfolded
E = np.arange(0.0, 81.0, 2.0)  # 40 bins


def _centres(edges):
    return 0.5 * (edges[:-1] + edges[1:])


def _p(tth_deg, phi_deg, f):
    """pyFAI's polarisation factor with χ from +x: cos 2χ = 2 sin²φ − 1"""
    tth, phi = np.radians(tth_deg), np.radians(phi_deg)
    return 0.5 * (
        1 + np.cos(tth) ** 2 - f * (2 * np.sin(phi) ** 2 - 1) * np.sin(tth) ** 2
    )


def _counts_from(intensity_fn, az_edges, fold, photons, energy_bin):
    """Exact expected counts for an intensity per sr per photon, all in one
    energy bin"""
    omega = solid_angles(TTH, az_edges, fold)
    tth, az = np.meshgrid(_centres(TTH), _centres(az_edges), indexing="ij")
    phi = az if fold else np.where(np.abs(az) <= 90, np.abs(az), 180 - np.abs(az))
    counts = np.zeros((TTH.size - 1, az_edges.size - 1, E.size - 1))
    counts[:, :, energy_bin] = np.rint(intensity_fn(tth, phi) * omega * photons)
    return counts


@pytest.fixture
def folded(tmp_path):
    counts = np.random.default_rng(0).integers(
        0, 10, (TTH.size - 1, PHI.size - 1, E.size - 1)
    )
    write_shell_file(tmp_path / "s.nxs", counts, TTH, PHI, E, fold=True, photons=5000)
    return ShellSimulation.read(tmp_path / "s.nxs"), counts


# --- reading


def test_read(folded):
    sim, counts = folded
    assert sim.counts.shape == (118, 9, 40)
    np.testing.assert_array_equal(sim.counts, counts)
    assert sim.fold and sim.number_of_photons == 5000
    assert sim.incident_energy == pytest.approx(76.69)
    assert sim.polarization_degree == pytest.approx(0.95)
    assert sim.radius == pytest.approx(251.9)
    assert [c.role for c in sim.components] == ["container", "sample"]
    assert sim.sample.name == "Sample"
    assert sim.sample.density == pytest.approx(2.36)  # 'g/cm3' as g4diffsim writes it
    assert sim.sample.atoms == ["La", "B"]
    assert sim.format_version == "1.0"
    np.testing.assert_allclose(sim.two_theta[[0, -1]], [2.5, 119.5])


def test_units_are_converted(tmp_path):
    counts = np.zeros((TTH.size - 1, PHI.size - 1, E.size - 1))
    write_shell_file(
        tmp_path / "s.nxs", counts, TTH, PHI, E, radius=25.19, radius_units="cm"
    )
    assert ShellSimulation.read(tmp_path / "s.nxs").radius == pytest.approx(251.9)


@pytest.mark.parametrize(
    "definition, version", [("something-else", "1.0"), ("g4diffsim-shell", "2.0")]
)
def test_unsupported_files_are_refused(tmp_path, definition, version):
    counts = np.zeros((TTH.size - 1, PHI.size - 1, E.size - 1))
    write_shell_file(
        tmp_path / "s.nxs", counts, TTH, PHI, E, definition=definition, version=version
    )
    with pytest.raises(ShellFormatError):
        ShellSimulation.read(tmp_path / "s.nxs")


def test_old_flat_simulations_are_refused(tmp_path):
    with h5py.File(tmp_path / "old.nxs", "w") as f:
        f.create_dataset("entry/diffraction/data/data", data=np.zeros((2, 2, 2)))
    with pytest.raises(ShellFormatError, match="not a g4diffsim-shell"):
        ShellSimulation.read(tmp_path / "old.nxs")


# --- intensity


def test_per_steradian_normalisation(tmp_path):
    level = 1e-4  # photons per sr per incident photon, isotropic
    counts = _counts_from(lambda tth, phi: level + 0 * tth, PHI, True, 1e14, 38)
    write_shell_file(tmp_path / "s.nxs", counts, TTH, PHI, E, photons=10**14)
    sim = ShellSimulation.read(tmp_path / "s.nxs")
    np.testing.assert_allclose(sim.per_steradian().sum(axis=2), level, rtol=1e-5)


@pytest.mark.parametrize("fold, az", [(True, PHI), (False, AZ)])
def test_polarisation_is_divided_out(tmp_path, fold, az):
    """A polarised isotropic scatterer comes back flat after dividing by P,
    folded or not."""
    f = 0.95
    counts = _counts_from(lambda tth, phi: 1e-4 * _p(tth, phi, f), az, fold, 1e14, 38)
    write_shell_file(
        tmp_path / "s.nxs",
        counts,
        TTH,
        az,
        E,
        fold=fold,
        photons=10**14,
        polarization=f,
    )
    sim = ShellSimulation.read(tmp_path / "s.nxs")
    np.testing.assert_allclose(sim.intensity(), 1e-4, rtol=1e-5)
    # without dividing, the polarisation shape is still there
    assert np.ptp(sim.intensity(divide_polarisation=False)) > 1e-5


def test_polarisation_uses_the_datas_factor(tmp_path):
    counts = _counts_from(
        lambda tth, phi: 1e-4 * _p(tth, phi, 0.95), PHI, True, 1e14, 38
    )
    write_shell_file(tmp_path / "s.nxs", counts, TTH, PHI, E, photons=10**14)
    sim = ShellSimulation.read(tmp_path / "s.nxs")
    flat = sim.intensity(polarization_factor=0.95)
    other = sim.intensity(polarization_factor=0.8)
    np.testing.assert_allclose(flat, 1e-4, rtol=1e-5)
    assert not np.allclose(other, 1e-4, rtol=1e-3)


def test_energy_response_weights_each_bin(tmp_path):
    counts = np.zeros((TTH.size - 1, PHI.size - 1, E.size - 1))
    counts[:, :, 38] = 100  # 76–78 keV (elastic)
    counts[:, :, 33] = 50  # 66–68 keV (Compton)
    write_shell_file(tmp_path / "s.nxs", counts, TTH, PHI, E, photons=10**6)
    sim = ShellSimulation.read(tmp_path / "s.nxs")
    weights = {77.0: 1.0, 67.0: 2.0}
    response = lambda energy: np.array(
        [weights.get(e, 0.0) for e in energy]
    )  # noqa: E731
    got = sim.intensity(response=response, divide_polarisation=False)
    expected = (100 * 1.0 + 50 * 2.0) / (10**6 * sim.solid_angle)
    np.testing.assert_allclose(got, expected)


# --- wedge average


def test_wedge_average_is_solid_angle_weighted(folded):
    sim, _ = folded
    values = np.tile(np.arange(9.0), (118, 1))  # value = φ bin index
    w = sim.solid_angle[:, :3]
    expected = (values[:, :3] * w).sum(1) / w.sum(1)
    np.testing.assert_allclose(sim.wedge_average(values, phi_max=15.0), expected)


def test_wedge_average_needs_a_bin_edge(folded):
    sim, _ = folded
    with pytest.raises(ValueError, match="not a φ bin edge"):
        sim.wedge_average(np.ones((118, 9)), phi_max=22.5)


def test_unfolded_wedge_matches_folded(tmp_path):
    """The same isotropic-per-φ intensity averaged over a 45° wedge gives the
    same answer from folded and unfolded files."""
    shape = lambda tth, phi: 1e-4 * (1 + 0.3 * np.cos(np.radians(phi)))  # noqa: E731
    results = []
    for fold, az in ((True, PHI), (False, AZ)):
        counts = _counts_from(shape, az, fold, 1e14, 38)
        write_shell_file(
            tmp_path / f"{fold}.nxs", counts, TTH, az, E, fold=fold, photons=10**14
        )
        sim = ShellSimulation.read(tmp_path / f"{fold}.nxs")
        results.append(
            sim.wedge_average(sim.intensity(divide_polarisation=False), 45.0)
        )
    np.testing.assert_allclose(results[0], results[1], rtol=1e-5)


# --- directions


@pytest.mark.parametrize("fold, az", [(True, PHI), (False, AZ)])
def test_directions(tmp_path, fold, az):
    counts = np.zeros((TTH.size - 1, az.size - 1, E.size - 1))
    write_shell_file(tmp_path / "s.nxs", counts, TTH, az, E, fold=fold)
    sim = ShellSimulation.read(tmp_path / "s.nxs")
    d = sim.directions()
    assert d.shape == (118, az.size - 1, 3)
    np.testing.assert_allclose(np.linalg.norm(d, axis=-1), 1.0)
    np.testing.assert_allclose(
        np.degrees(np.arccos(d[..., 2])), sim.two_theta[:, None] + 0 * d[..., 2]
    )
    # φ is the angle out of the vertical plane
    rho = np.hypot(d[..., 0], d[..., 1])
    phi = np.degrees(np.arcsin(np.abs(d[..., 0]) / rho))
    np.testing.assert_allclose(phi, sim.phi[None, :] + 0 * phi, atol=1e-9)


# --- detector response


def test_nothing_is_counted_below_the_threshold():
    plain = efficiency_ratio("CdTe", 5.85, 0.75, 76.69)
    cut = efficiency_ratio("CdTe", 5.85, 0.75, 76.69, threshold_kev=38.35)
    energies = np.array([20.0, 33.0, 38.0, 38.35, 50.0, 76.69])
    np.testing.assert_array_equal(cut(energies)[:3], 0.0)
    np.testing.assert_allclose(cut(energies)[3:], plain(energies)[3:])
    assert float(cut(76.69)) == pytest.approx(1.0)


def test_efficiency_ratio_is_one_at_the_beam_energy():
    ratio = efficiency_ratio("CdTe", 5.85, 1.0, 76.69)
    assert ratio(np.array([76.69]))[0] == pytest.approx(1.0)


def test_compton_is_detected_more_efficiently_than_elastic():
    """1 mm CdTe: lower energies (above the K edges) are stopped more often"""
    ratio = efficiency_ratio("CdTe", 5.85, 1.0, 76.69)
    r67, r40 = ratio(np.array([67.0, 40.0]))
    assert 1.05 < r67 < 1.15
    assert r40 > r67


def test_oblique_incidence_increases_efficiency():
    normal = detector_efficiency("CdTe", 5.85, 1.0, 76.69)
    oblique = detector_efficiency("CdTe", 5.85, 1.0, 76.69, cos_incidence=0.5)
    assert oblique > normal
    assert detector_efficiency("CdTe", 5.85, 1.0, 76.69, cross_section="photo") < normal


# --- real files from g4diffsim's smoke test (tests/data/shell/README.md)

REAL = Path(__file__).parent / "data" / "shell"


def test_real_files_read_and_agree():
    folded = ShellSimulation.read(REAL / "folded.nxs")
    unfolded = ShellSimulation.read(REAL / "unfolded.nxs")
    for sim in (folded, unfolded):
        assert sim.format_version == "1.0"
        assert sim.number_of_photons == 20000
        assert sim.incident_energy == pytest.approx(76.69)
        assert sim.polarization_degree == pytest.approx(0.95)
        assert [(c.name, c.role) for c in sim.components] == [
            ("Capillary", "container"),
            ("Sample", "sample"),
        ]
        assert sim.sample.density == pytest.approx(2.36)
        assert sim.diagnostics["unscattered"] == 10722
    # solid angles cover exactly the scored part of the sphere
    span = np.cos(np.radians(2)) - np.cos(np.radians(120))
    assert folded.solid_angle.sum() == pytest.approx(4 * (np.pi / 4) * span)
    assert unfolded.solid_angle.sum() == pytest.approx(2 * np.pi * span)
    # same seed, same photons: unfolded = folded + what fell outside φ ≤ 45°
    assert (
        unfolded.counts.sum() == folded.counts.sum() + folded.diagnostics["outside_phi"]
    )
    # and the measured-wedge averages agree exactly
    ratio = efficiency_ratio("CdTe", 5.85, 1.0, 76.69)
    np.testing.assert_allclose(
        folded.wedge_average(folded.intensity(response=ratio), 45.0),
        unfolded.wedge_average(unfolded.intensity(response=ratio), 45.0),
        rtol=1e-12,
    )
