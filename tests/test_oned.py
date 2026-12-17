"""The 1D path: reduced patterns + scoring-shell simulations -> S(Q), G(r)."""

import logging

import h5py
import numpy as np
import pytest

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
    OutputConfigurator,
    SettingsConfigurator,
    VxdmConfigurator,
)
from vaxadium.core.axis_generators import get_ai_params
from vaxadium.core.form_factors import sum_of_f2
from vaxadium.oned import OneDError, OneDRunner, is_oned
from vaxadium.physics import krogh_moe_sum_from_formula
from vaxadium.runner import run_configuration
from vaxadium.simulation import SimulationError
from vaxadium.utils.compat import trapezoid

from .shell_files import solid_angles, write_shell_file

# a coarse shell grid keeps the transmission maps quick
TTH_EDGES = np.arange(0.0, 122.0, 2.0)
PHI_EDGES = np.arange(0.0, 46.0, 15.0)
E_EDGES = np.arange(0.0, 81.0, 2.0)
DATA_TTH = np.arange(0.525, 100.0, 0.05)
APPLIED = AppliedCorrections(
    polarization_factor=0.95,
    solid_angle=True,
    monitor=True,
    detector_efficiency=DetectorEfficiency("CdTe", 1.0, 5.85, 76.69, "total"),
)


def _shell(
    path, scale, density, role_densities=None, photons=10**12, tth_edges=TTH_EDGES
):
    """A smooth, polarised simulated intensity, all elastic"""
    centres = lambda e: 0.5 * (e[:-1] + e[1:])  # noqa: E731
    tth, phi = np.meshgrid(centres(tth_edges), centres(PHI_EDGES), indexing="ij")
    t, p = np.radians(tth), np.radians(phi)
    pol = 0.5 * (1 + np.cos(t) ** 2 - 0.95 * (2 * np.sin(p) ** 2 - 1) * np.sin(t) ** 2)
    intensity = scale * 1e-3 * (1 + 0.5 * np.exp(-tth / 30)) * pol
    counts = np.zeros((tth.shape[0], tth.shape[1], E_EDGES.size - 1))
    counts[:, :, 38] = np.rint(
        intensity * solid_angles(tth_edges, PHI_EDGES, True) * photons
    )
    densities = role_densities or {"container": 2.2, "sample": density}
    components = [
        dict(
            name="Capillary",
            role="container",
            material="silica",
            density=densities["container"],
            atoms=["Si", "O"],
            fractions=[0.47, 0.53],
            dims=[0.39, 0.5, 20.0, 0.0, 6.283],
        ),
        dict(
            name="Sample",
            role="sample",
            material="sample",
            density=densities["sample"],
            atoms=["Si", "O"],
            fractions=[0.47, 0.53],
            dims=[0.0, 0.39, 20.0, 0.0, 6.283],
        ),
    ]
    return write_shell_file(
        path,
        counts,
        tth_edges,
        PHI_EDGES,
        E_EDGES,
        fold=True,
        photons=photons,
        components=components,
    )


def _pattern(label, values, setpoint=None, **kwargs):
    return ReducedPattern(
        two_theta=DATA_TTH,
        intensity=values,
        sigma=np.full(DATA_TTH.size, 0.01),
        wavelength=12.398419843320026 / 76.69,
        phi_max=kwargs.pop("phi_max", 15.0),
        side="up",
        applied=kwargs.pop("applied", APPLIED),
        label=label,
        setpoint=setpoint,
        **kwargs,
    )


def _data(scale=1.0, offset=0.0):
    q = 4 * np.pi * np.sin(np.radians(DATA_TTH) / 2) / (12.398419843320026 / 76.69)
    sample = scale * (10 + 5 * np.exp(-q / 10)) + offset
    container = np.full(q.size, scale * 2.0 + offset)
    background = np.full(q.size, scale * 0.5 + offset)
    return sample, container, background


def _config(
    tmp_path, scale=1.0, offset=0.0, container=True, points=1, sim_density=1.32
):
    s, c, b = _data(scale, offset)
    sample_patterns = [
        _pattern(
            f"point_{i:02d}",
            s * (1 + 0.01 * i),
            setpoint=(50.0 * (i + 1), "degC") if points > 1 else None,
        )
        for i in range(points)
    ]
    write_patterns(tmp_path / "sample.nxs", sample_patterns)
    write_patterns(tmp_path / "container.nxs", [_pattern("entry", c)])
    write_patterns(tmp_path / "background.nxs", [_pattern("entry", b)])
    _shell(tmp_path / "sample_sim.nxs", 1.0, sim_density)
    _shell(tmp_path / "container_sim.nxs", 0.2, sim_density)

    pattern = lambda name: DatasetConfigurator(
        source_type="reduced_pattern", path=tmp_path / name
    )  # noqa: E731
    containers = []
    if container:
        containers = [
            ComponentConfigurator(
                name="capillary",
                formula="SiO2",
                density=2.2,
                volume_fraction=1.0,
                shape="cylinder",
                dimensions=(0.78, 1.0, 40.0),
                dataset=pattern("container.nxs"),
                simulation=DatasetConfigurator(path=tmp_path / "container_sim.nxs"),
            )
        ]
    return VxdmConfigurator(
        beam=BeamConfigurator(direction=(0, 0, 1), energy=76.69, size=(0.7, 0.1)),
        settings=SettingsConfigurator(
            qmax_inst=30.0, qmax=25.0, transmission_map_voxels=4
        ),
        sample=ComponentConfigurator(
            name="sample",
            formula="SiO2",
            density=2.2,
            volume_fraction=0.6,
            shape="cylinder",
            dimensions=(0.0, 0.78, 40.0),
            dataset=pattern("sample.nxs"),
            simulation=DatasetConfigurator(path=tmp_path / "sample_sim.nxs"),
        ),
        containers=containers,
        background=pattern("background.nxs"),
        output=OutputConfigurator(filepath=tmp_path / "results.nxs"),
    )


def _run(cfg):
    from vaxadium.build import build_configuration

    return OneDRunner(cfg, build_configuration(cfg)).run()


# --- the physics


def test_is_oned(tmp_path):
    assert is_oned(_config(tmp_path))


def test_krogh_moe_sum_is_satisfied_exactly(tmp_path):
    cfg = _config(tmp_path)
    (result,) = _run(cfg).results
    q, _, _ = get_ai_params(
        cfg.settings.qmin, cfg.settings.qmax_inst, cfg.settings.qstep
    )
    numerator = result.dscs * sum_of_f2(q, "SiO2", "sum_of_squares")
    k_m = krogh_moe_sum_from_formula(2.2, "SiO2")
    assert trapezoid(numerator * q**2, x=q) == pytest.approx(k_m, rel=1e-9)
    assert np.isfinite(result.dscs).all() and result.gain > 0


def test_result_does_not_depend_on_the_data_scale(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    (a,) = _run(_config(tmp_path / "a")).results
    (b,) = _run(_config(tmp_path / "b", scale=3.0)).results
    np.testing.assert_allclose(a.dscs, b.dscs, rtol=1e-9)
    assert b.gain == pytest.approx(3 * a.gain)


def test_a_common_background_cancels(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    (a,) = _run(_config(tmp_path / "a")).results
    (b,) = _run(_config(tmp_path / "b", offset=4.0)).results
    np.testing.assert_allclose(a.dscs, b.dscs, rtol=1e-9)


def test_without_a_container(tmp_path):
    (result,) = _run(_config(tmp_path, container=False)).results
    assert np.isfinite(result.dscs).all()


def test_simulated_density_is_used_and_a_mismatch_is_reported(tmp_path, caplog):
    with caplog.at_level(logging.WARNING):
        runner = OneDRunner(_config(tmp_path, sim_density=1.0), {})
    assert "simulated at 1 g/cm³" in caplog.text
    assert runner.sim_attenuators[0].density == pytest.approx(1.0)
    assert runner.sim_attenuators[0].volume_fraction == 1.0
    # the data's attenuation uses the configuration: 2.2 × 0.6
    assert runner.attenuators[0].density * runner.attenuators[
        0
    ].volume_fraction == pytest.approx(1.32)


def test_data_below_the_simulated_range_are_left_out(tmp_path, caplog):
    """The shell's default 2θ minimum is 2°; data from 0.5° still process,
    with the points below 2° treated like those behind the beamstop."""
    cfg = _config(tmp_path)
    edges = np.arange(2.0, 122.0, 2.0)
    _shell(tmp_path / "sample_sim.nxs", 1.0, 1.32, tth_edges=edges)
    _shell(tmp_path / "container_sim.nxs", 0.2, 1.32, tth_edges=edges)
    with caplog.at_level(logging.WARNING):
        (result,) = _run(cfg).results
    assert "below the simulated 2θ range (2°" in caplog.text
    assert np.isfinite(result.dscs).all()
    q, _, _ = get_ai_params(
        cfg.settings.qmin, cfg.settings.qmax_inst, cfg.settings.qstep
    )
    numerator = result.dscs * sum_of_f2(q, "SiO2", "sum_of_squares")
    k_m = krogh_moe_sum_from_formula(2.2, "SiO2")
    assert trapezoid(numerator * q**2, x=q) == pytest.approx(k_m, rel=1e-9)


# --- multi-point and output


def test_multiple_points_and_written_output(tmp_path):
    cfg = _config(tmp_path, points=3)
    results = run_configuration(cfg)
    assert results.n == 3
    assert [float(a["setpoint"]) for a in results.axis_values] == [50.0, 100.0, 150.0]
    with h5py.File(cfg.output.filepath, "r") as f:
        for name in ("sofq", "dofr", "gofr"):
            data = f[f"vaxadium/{name}/{name}"][()]
            assert data.shape[0] == 3 and np.isfinite(data).all()


# --- refusals


def test_different_grids_are_refused(tmp_path):
    cfg = _config(tmp_path)
    _, _, b = _data()
    p = ReducedPattern(
        DATA_TTH[:-1],
        b[:-1],
        np.full(DATA_TTH.size - 1, 0.01),
        12.398419843320026 / 76.69,
        15.0,
        "up",
        APPLIED,
    )
    write_patterns(tmp_path / "background.nxs", [p])
    with pytest.raises(OneDError, match="different 2θ grid"):
        OneDRunner(cfg, {})


def test_different_corrections_are_refused(tmp_path):
    cfg = _config(tmp_path)
    write_patterns(
        tmp_path / "background.nxs",
        [_pattern("entry", _data()[2], applied=AppliedCorrections())],
    )
    with pytest.raises(OneDError, match="different corrections"):
        OneDRunner(cfg, {})


def test_qmax_inst_beyond_the_data_is_refused(tmp_path):
    cfg = _config(tmp_path)
    cfg.settings.update(qmax_inst=70.0, qmax=65.0)
    with pytest.raises(OneDError, match="qmax_inst"):
        _run(cfg)


def test_energy_mismatch_is_refused(tmp_path):
    cfg = _config(tmp_path)
    cfg.beam.energy = 65.6
    with pytest.raises(SimulationError, match="energy"):
        OneDRunner(cfg, {})


def test_a_multi_point_container_needs_a_key(tmp_path):
    cfg = _config(tmp_path)
    c = _data()[1]
    write_patterns(
        tmp_path / "container.nxs",
        [
            _pattern("point_01", c, setpoint=(50.0, "degC")),
            _pattern("point_02", c, setpoint=(100.0, "degC")),
        ],
    )
    with pytest.raises(OneDError, match="choose one with dataset.key"):
        OneDRunner(cfg, {})
    cfg.containers[0].dataset.key = "point_02"
    OneDRunner(cfg, {})


def test_incomplete_configuration_lists_problems(tmp_path):
    cfg = _config(tmp_path)
    cfg.sample.simulation.path = None
    with pytest.raises(OneDError, match="sample.simulation.path is required"):
        OneDRunner(cfg, {})


def test_a_simulation_polarisation_mismatch_is_refused(tmp_path):
    cfg = _config(tmp_path)
    cfg.beam.polarization = 0.9
    with pytest.raises(
        SimulationError, match="polarisation f = 0.95 but the beam's is 0.9"
    ):
        OneDRunner(cfg, {})


def test_a_data_polarisation_mismatch_is_refused(tmp_path):
    cfg = _config(tmp_path)
    applied = AppliedCorrections(
        polarization_factor=0.9,
        solid_angle=True,
        monitor=True,
        detector_efficiency=APPLIED.detector_efficiency,
    )
    s, c, b = _data()
    for name, values in (("sample", s), ("container", c), ("background", b)):
        write_patterns(
            tmp_path / f"{name}.nxs", [_pattern("entry", values, applied=applied)]
        )
    with pytest.raises(OneDError, match="sample data's correction has polarisation"):
        OneDRunner(cfg, {})


def test_a_container_simulation_energy_mismatch_is_refused(tmp_path):
    cfg = _config(tmp_path)
    with h5py.File(tmp_path / "container_sim.nxs", "r+") as f:
        f["entry/instrument/beam/incident_energy"][()] = 65.6
    with pytest.raises(SimulationError, match="container simulation energy"):
        OneDRunner(cfg, {})


@pytest.mark.parametrize(
    "attenuation, packing", [(1.0, 1.0), (0.8, 1.0), (0.5, 1.0), (0.8, 0.6)]
)
def test_the_attenuation_and_packing_are_corrected_once(attenuation, packing):
    """An attenuation-free simulation F(Q) and data A·F(Q)·(1 + i(Q)) give
    back i(Q) whatever A: the simulation, already corrected for its own
    attenuation, must not be divided by the data's attenuation as well.
    A powder packed to a volume fraction is simulated at density × volume
    fraction (vxdm-macros), so its simulation is per atom of that density."""
    from scipy.interpolate import UnivariateSpline

    from vaxadium.build import make_attenuator
    from vaxadium.configuration import CONFIGKEYS, defaultconfig
    from vaxadium.constants import PHYSICAL
    from vaxadium.oned import SimulationCurve, scale_pattern
    from vaxadium.physics import atom_number_density

    wavelength = 12.398419843320026 / 76.69
    to_q = lambda t: 4 * np.pi * np.sin(np.radians(t) / 2) / wavelength  # noqa
    sample = ComponentConfigurator(
        formula="SiO2",
        density=2.2,
        volume_fraction=packing,
        shape="cylinder",
        dimensions=(0.0, 0.78, 40.0),
    )
    attenuator = make_attenuator(sample)
    simulated = make_attenuator(
        sample.model_copy(update={"density": 2.2 * packing, "volume_fraction": 1.0})
    )
    length = attenuator.path_length_canon([0, 0, 100]) / 100
    rho = atom_number_density("SiO2", 2.2)
    # atoms in the beam per unit area, × r_e²: the simulation's and the data's
    per_atom = length * packing * rho * (PHYSICAL.ELECTRON_RADIUS**2).magnitude

    def i_true(q):  # h(r) = −1 below 1.5 Å
        q = np.where(q == 0, 1e-9, q)
        return (
            -4
            * np.pi
            * rho
            / 1e30
            * (np.sin(1.5 * q) - 1.5 * q * np.cos(1.5 * q))
            / q**3
        )

    sim_tth = np.arange(0.25, 150.0, 0.5)
    sim = per_atom * sum_of_f2(to_q(sim_tth), "SiO2", "sum_of_squares")
    curve = SimulationCurve(
        sim_tth, sim, sim * 0, UnivariateSpline(sim_tth, sim, s=0), (0.0, 150.0)
    )
    tth = np.arange(0.5, 150.0, 0.05)
    q_data = to_q(tth)
    measured = (
        1e3
        * attenuation
        * per_atom
        * sum_of_f2(q_data, "SiO2", "sum_of_squares")
        * (1 + i_true(q_data))
    )

    def pattern(values):
        return ReducedPattern(
            two_theta=tth,
            intensity=values,
            sigma=np.full(tth.size, 1e-6),
            wavelength=wavelength,
            phi_max=15.0,
            side="up",
            label="x",
        )

    configuration = {**defaultconfig, CONFIGKEYS.QMAX_INST: 30.0, CONFIGKEYS.QMAX: 25.0}
    result = scale_pattern(
        pattern(measured),
        None,
        pattern(0 * measured),
        curve,
        {(0, 0): np.full(tth.size, attenuation)},
        attenuator,
        simulated,
        configuration,
    )
    q = result.q_inst
    inside = (q > 2) & (q < 28)
    np.testing.assert_allclose(result.dscs[inside], i_true(q[inside]), atol=2e-3)


# --- container points (a temperature series)


def _two_containers(tmp_path):
    """A container file with two points that differ"""
    c = _data()[1]
    write_patterns(
        tmp_path / "container.nxs",
        [_pattern("c_low", c), _pattern("c_high", 1.3 * c)],
    )


def test_each_sample_point_gets_its_own_container_point(tmp_path):
    from i15_1_processing_configuration import ContainerPointConfigurator

    cfg = _config(tmp_path, points=2)
    _two_containers(tmp_path)
    cfg.container_points = [
        ContainerPointConfigurator(sample="point_00", container="c_high"),
        ContainerPointConfigurator(sample="point_01", container="c_low"),
    ]
    results = _run(cfg)

    # each point as if its container point were the only one
    c = _data()[1]
    for i, (label, values) in enumerate((("c_high", 1.3 * c), ("c_low", c))):
        reference = _config(tmp_path, points=2)  # writes its own container file
        write_patterns(tmp_path / "container.nxs", [_pattern(label, values)])
        np.testing.assert_allclose(
            results.results[i].dscs, _run(reference).results[i].dscs, rtol=1e-12
        )


def test_container_points_must_match_the_sample_points(tmp_path):
    from i15_1_processing_configuration import ContainerPointConfigurator

    cfg = _config(tmp_path, points=2)
    _two_containers(tmp_path)
    cfg.container_points = [
        ContainerPointConfigurator(sample="point_00", container="c_missing")
    ]
    with pytest.raises(OneDError) as e:
        OneDRunner(cfg, {})
    assert "'point_01' has no container point" in str(e.value)
    assert "c_missing" in str(e.value)
