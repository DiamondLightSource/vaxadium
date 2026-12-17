"""The 1D processing path: reduced patterns + scoring-shell simulations -> S(Q), G(r).

The data are 1D patterns that the reduction already corrected for polarisation,
solid angle, monitor and sensor efficiency (the reduced pattern contract,
``i15_1_processing_configuration.reduced_pattern``). The simulations are
g4diffsim scoring-shell files (:mod:`vaxadium.shell`). The physics is the same
as the 2D path's (:mod:`vaxadium.scaler`), in 1D (vaxadium plan §2.1, §2.4):

1. simulation: per (2θ, φ) bin, weight energies by R(E)/ε(E₀) and divide by
   the data's polarisation factor; subtract the container simulation attenuated
   by the sample, and correct for the sample's attenuation, per bin (each bin's
   own direction); average over the data's wedge; fit a smooth curve in 2θ;
2. data: subtract the background from sample and container, then the
   container attenuated by the sample; attenuation factors are the same
   transmission maps, averaged over the wedge;
3. scale: the same normalisation as the 2D path, with the gain from the
   Krogh-Moe sum solved exactly (everything is linear in 1/gain);
4. divide by <f²>, then top-hat and Fourier transform as before.

Lab frame (shared with g4diffsim and the contract): +z beam, +y up, +x along
the capillary (vaxadium's attenuators are cylinders along x).
"""

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
from scipy.interpolate import UnivariateSpline

from i15_1_processing_configuration.reduced_pattern import (
    ReducedPattern,
    from_eiger_correction,
)
from i15_1_processing_configuration.reduced_pattern import read as read_contract
from vaxadium import __version__
from vaxadium.build import (
    _differs,
    energy_kev,
    labelled_components,
    make_attenuator,
    make_beam,
)
from vaxadium.checks.results import WarningCollector, result_checks, summary_line
from vaxadium.configuration import (
    CONFIGKEYS,
    FORMFACTORKEYS,
    VaxadiumConfigurationError,
    defaultconfig,
)
from vaxadium.constants import PHYSICAL
from vaxadium.core.axis_generators import get_ai_params
from vaxadium.core.form_factors import sum_of_f2
from vaxadium.physics import (
    atom_number_density,
    efficiency_ratio,
    g0_minus_one,
    krogh_moe_sum_from_formula,
)
from vaxadium.scaler import ScaledResult
from vaxadium.shell import ShellSimulation
from vaxadium.utils.compat import trapezoid

logger = logging.getLogger(__name__)

PATTERN_SOURCES = ("reduced_pattern", "eiger_correction")


class OneDError(VaxadiumConfigurationError):
    """The 1D inputs are inconsistent or cannot be processed."""


def is_oned(cfg) -> bool:
    """Whether the configuration's sample data are reduced 1D patterns"""
    return cfg.sample.dataset.source_type in PATTERN_SOURCES


# ------------------------------------------------------------------- inputs


def read_patterns(dataset_cfg, label: str) -> List[ReducedPattern]:
    """The patterns a dataset refers to: the contract, or eiger-correction's
    pattern(s).h5; ``key``, if given, selects one entry by its label."""
    reader = {
        "reduced_pattern": read_contract,
        "eiger_correction": from_eiger_correction,
    }[dataset_cfg.source_type]
    try:
        patterns = reader(dataset_cfg.path)
    except Exception as e:
        raise OneDError(
            f"could not read the {label} patterns from {dataset_cfg.path}: {e}"
        ) from e
    if dataset_cfg.key:
        patterns = [p for p in patterns if p.label == dataset_cfg.key]
        if not patterns:
            raise OneDError(
                f"{dataset_cfg.path} has no entry {dataset_cfg.key!r} for the {label}"
            )
    return patterns


def check_complete(cfg) -> List[str]:
    """What is missing from ``cfg`` for the 1D path (no detector is needed:
    the reduction already handled it)"""
    problems = []

    def need(model, fields, where):
        for name in fields:
            if getattr(model, name) is None:
                problems.append(f"{where}.{name} is required")

    components = labelled_components(cfg)
    if len(components) > 2:
        problems.append("the 1D path supports one container at most")
    for label, component in components:
        where = "sample" if label == "sample" else "containers[0]"
        need(
            component,
            ["formula", "density", "volume_fraction", "dimensions", "shape"],
            where,
        )
        if component.shape not in (None, "cylinder"):
            problems.append(f"{where}.shape: only cylinders are supported")
        need(component.dataset, ["path"], f"{where}.dataset")
        if component.dataset.source_type != cfg.sample.dataset.source_type:
            problems.append(f"{where}.dataset.source_type must match the sample's")
        need(component.simulation, ["path"], f"{where}.simulation")
    need(cfg.background, ["path"], "background")
    if cfg.background.source_type != cfg.sample.dataset.source_type:
        problems.append("background.source_type must match the sample's")
    need(cfg.beam, ["direction", "energy", "size"], "beam")
    return problems


# --------------------------------------------------------- transmission maps


def transmission_maps(attenuators, beam, directions, pairs, n_voxels):
    """Mean transmission for scatterer i through attenuator j, for each
    (i, j) in ``pairs``, at each unit direction in ``directions`` [..., 3]."""
    for a in attenuators:
        a.add_beam(beam)
    maps = {}
    flat = directions.reshape(-1, 3)
    for i, j in pairs:
        scatterer = attenuators[i].get_scatterer(n_voxels)
        values = np.array(
            [
                scatterer.calculate_mean_transmission(attenuators[j], beam, d)
                for d in flat
            ]
        )
        maps[(i, j)] = values.reshape(directions.shape[:-1])
    return maps


# --------------------------------------------------------------- simulation


@dataclass
class SimulationCurve:
    """The simulated sample scattering, as the data were treated, averaged
    over the data's wedge: per steradian per incident photon, against 2θ."""

    two_theta: np.ndarray  # bin centres
    intensity: np.ndarray
    sigma: np.ndarray
    spline: UnivariateSpline
    edges: Tuple[float, float]  # the simulated 2θ range (outer bin edges)

    def covers(self, two_theta):
        return (two_theta >= self.edges[0]) & (two_theta <= self.edges[1])

    def __call__(self, two_theta):
        lo, hi = self.edges
        if np.nanmin(two_theta) < lo or np.nanmax(two_theta) > hi:
            raise OneDError(
                f"the data 2θ range {np.nanmin(two_theta):.2f}–"
                f"{np.nanmax(two_theta):.2f}°"
                f" is outside the simulated range {lo:.2f}–{hi:.2f}°"
            )
        return self.spline(two_theta)


def _treated(sim: ShellSimulation, pattern: ReducedPattern):
    """Intensity and variance per (2θ, azimuthal) bin, treated as the data
    were: R(E)/ε(E₀) per energy, divided by the data's polarisation factor."""
    response = None
    eff = pattern.applied.detector_efficiency
    if eff is not None:
        response = efficiency_ratio(
            eff.material, eff.density, eff.thickness, eff.energy, 1.0, eff.cross_section
        )
    f = pattern.applied.polarization_factor
    norm = sim.number_of_photons * sim.solid_angle[:, :, None]
    weights = np.ones(sim.energy.size) if response is None else response(sim.energy)
    intensity = (sim.counts / norm * weights).sum(axis=2)
    variance = (sim.counts / norm**2 * weights**2).sum(axis=2)  # Poisson
    if f is not None:
        p = sim.polarisation_factor(f)
        intensity, variance = intensity / p, variance / p**2
    return intensity, variance


def simulation_curve(
    sample_sim: ShellSimulation,
    container_sim: Optional[ShellSimulation],
    sim_attenuators,
    beam,
    pattern: ReducedPattern,
    n_voxels: int,
) -> SimulationCurve:
    """The sample's simulated scattering, container subtracted and corrected
    for the sample's attenuation per bin, averaged over the data's wedge and
    smoothed in 2θ."""
    phi_max = pattern.phi_max
    cols = sample_sim.in_wedge(phi_max)
    directions = sample_sim.directions()[:, cols]
    pairs = [(0, 0), (0, 1), (1, 0)] if container_sim is not None else [(0, 0)]
    t = transmission_maps(sim_attenuators, beam, directions, pairs, n_voxels)

    i_s, v_s = (x[:, cols] for x in _treated(sample_sim, pattern))
    if container_sim is not None:
        _same_grid(sample_sim, container_sim)
        i_c, v_c = (x[:, cols] for x in _treated(container_sim, pattern))
        att = t[(0, 0)] * t[(0, 1)]
        corrected = (i_s - t[(1, 0)] * i_c) / att
        variance = (v_s + t[(1, 0)] ** 2 * v_c) / att**2
    else:
        corrected, variance = i_s / t[(0, 0)], v_s / t[(0, 0)] ** 2

    w = sample_sim.solid_angle[:, cols]
    intensity = (corrected * w).sum(1) / w.sum(1)
    sigma = np.sqrt((variance * w**2).sum(1)) / w.sum(1)
    edges = (
        float(sample_sim.two_theta_edges[0]),
        float(sample_sim.two_theta_edges[-1]),
    )
    return SimulationCurve(
        sample_sim.two_theta,
        intensity,
        sigma,
        _smooth(sample_sim.two_theta, intensity, sigma),
        edges,
    )


def _smooth(x, y, sigma) -> UnivariateSpline:
    """A cubic smoothing spline with chi² ≈ number of points: the simulation's
    shape without its Monte Carlo noise. Empty bins get the largest σ."""
    ok = np.isfinite(y) & np.isfinite(sigma)
    if ok.sum() < 8:
        raise OneDError("too few simulated 2θ bins with counts to fit")
    s = np.where(
        sigma[ok] > 0, sigma[ok], np.max(sigma[ok][sigma[ok] > 0], initial=1.0)
    )
    return UnivariateSpline(x[ok], y[ok], w=1 / s, k=3, s=ok.sum())


def _same_grid(a: ShellSimulation, b: ShellSimulation):
    for name in ("two_theta_edges", "azimuthal_edges", "energy_edges"):
        if not np.allclose(getattr(a, name), getattr(b, name)):
            raise OneDError(
                f"the sample and container simulations have different {name}"
            )
    if a.fold != b.fold:
        raise OneDError("one simulation is folded and the other is not")


# --------------------------------------------------------------------- data


def check_patterns(sample: ReducedPattern, others: Dict[str, ReducedPattern]):
    """The sample, container and background patterns must be directly
    comparable: same 2θ grid, energy, wedge and corrections."""
    for name, p in others.items():
        if p.two_theta.shape != sample.two_theta.shape or not np.allclose(
            p.two_theta, sample.two_theta
        ):
            raise OneDError(
                f"the {name} pattern is on a different 2θ grid from the sample's"
            )
        if _differs(p.energy, sample.energy):
            raise OneDError(
                f"the {name} energy {p.energy:.3f} keV differs from the"
                f" sample's {sample.energy:.3f} keV"
            )
        if (p.phi_max, p.side) != (sample.phi_max, sample.side):
            raise OneDError(f"the {name} azimuthal wedge differs from the sample's")
        if p.applied != sample.applied:
            raise OneDError(
                f"the {name} pattern had different corrections applied"
                " from the sample's"
            )


def _interp_q(q_data, values, q):
    """values at the data's q, on the processing q grid (NaN outside the data)"""
    ok = np.isfinite(values)
    out = np.interp(q, q_data[ok], values[ok], left=np.nan, right=np.nan)
    return out


def scale_pattern(
    sample: ReducedPattern,
    container: Optional[ReducedPattern],
    background: ReducedPattern,
    simulation: SimulationCurve,
    data_t: Dict[Tuple[int, int], np.ndarray],
    sample_attenuator,
    configuration: dict,
) -> ScaledResult:
    """One sample pattern to a ScaledResult on the processing q grid, with the
    same normalisation as the 2D path (scaler.scale_experiment)."""
    tth = sample.two_theta
    subcap = sample.intensity - background.intensity
    if container is not None:
        t = data_t[(1, 0)]
        subcap = subcap - t * (container.intensity - background.intensity)
        attenuation = data_t[(0, 0)] * data_t[(0, 1)]
        # s − (1 − t)·b − t·c
        variance = (
            sample.sigma**2
            + (1 - t) ** 2 * background.sigma**2
            + t**2 * container.sigma**2
        )
    else:
        attenuation = data_t[(0, 0)]
        variance = sample.sigma**2 + background.sigma**2
    # for the diagnostics, before anything is left out
    subtracted = (sample.q, subcap.copy(), np.sqrt(variance))

    # the simulation in electron units per atom, as Experiment.do_interpolation
    material, density = sample_attenuator.material, sample_attenuator.density
    length_m = sample_attenuator.path_length_canon([0, 0, 100]) / 100
    rho = atom_number_density(material, density)
    valid = np.isfinite(subcap)
    # data outside the simulated 2θ range cannot be processed: below it they
    # count as missing (zero, like behind the beamstop), above it as no data
    below_sim = valid & (tth < simulation.edges[0])
    if below_sim.any():
        logger.warning(
            f"{below_sim.sum()} data points below the simulated 2θ range"
            f" ({simulation.edges[0]:g}°, q {sample.q[below_sim].max():.2f} Å⁻¹)"
            " are not"
            " used: lower /detector/shell/twotheta in the simulation to keep them"
        )
    valid &= simulation.covers(tth)
    subcap = np.where(valid, subcap, np.nan)
    sim = np.full_like(tth, np.nan)
    sim[valid] = (
        simulation(tth[valid])
        / length_m
        / rho
        / (PHYSICAL.ELECTRON_RADIUS**2).magnitude
    )

    q, _, _ = get_ai_params(
        configuration[CONFIGKEYS.QMIN],
        configuration[CONFIGKEYS.QMAX_INST],
        configuration[CONFIGKEYS.QSTEP],
    )
    q_data = sample.q
    q_lo, q_hi = np.nanmin(q_data[valid]), np.nanmax(q_data[valid])
    if q[-1] > q_hi:
        raise OneDError(
            f"qmax_inst ({q[-1]:.2f} Å⁻¹) is beyond the data, which end at"
            f" {q_hi:.2f} Å⁻¹: reduce qmax_inst"
        )
    # subcap / (gain·5·L) / attenuation − sim. The simulation is already
    # corrected for its own attenuation (simulation_curve), so it is not
    # divided by the data's attenuation again
    a = _interp_q(q_data, subcap / (5 * length_m) / attenuation, q)
    b = _interp_q(q_data, sim, q)
    # below the lowest measured q (beamstop), zero, as the 2D path's empty bins
    below = q < q_lo
    if below.any():
        logger.info(f"{below.sum()} q bins below the data ({q_lo:.3f} Å⁻¹) set to zero")
        a[below], b[below] = 0.0, 0.0
    if not (np.isfinite(a).all() and np.isfinite(b).all()):
        raise OneDError("the data have gaps (NaN) inside the processing q range")
    # Krogh-Moe: ∫ numerator q² dq = k_m, with numerator = a/gain − b
    k_m = krogh_moe_sum_from_formula(density, material)
    big_a, big_b = trapezoid(a * q**2, x=q), trapezoid(b * q**2, x=q)
    gain = big_a / (k_m + big_b)
    if not np.isfinite(gain) or gain <= 0:
        raise OneDError(
            f"the Krogh-Moe normalisation gives a non-physical gain ({gain})"
        )
    numerator = a / gain - b
    logger.info(
        f"gain {gain:.6g}; ∫ numerator q² dq ="
        f" {trapezoid(numerator * q**2, x=q):.6g} (k_m {k_m:.6g})"
    )

    fsquared = configuration[CONFIGKEYS.FSQUARED]
    foq = sum_of_f2(q, material, fsquared)
    g0 = g0_minus_one(material) if fsquared == FORMFACTORKEYS.SQUAREOFSUMS else 1
    result = ScaledResult(q, numerator / foq, rho / 1e30, g0)
    result.gain = gain
    result.subtracted = subtracted
    return result


# -------------------------------------------------------------------- runner


class OneDRunner:
    """Runs the 1D path for a configuration whose data are reduced patterns."""

    def __init__(self, cfg, configuration: dict):
        problems = check_complete(cfg)
        if problems:
            lines = "\n".join(f"  - {p}" for p in problems)
            raise OneDError(
                f"the configuration is incomplete for the 1D path:\n{lines}"
            )
        self.cfg = cfg
        self.configuration = {**defaultconfig, **configuration}
        self.n_voxels = cfg.settings.transmission_map_voxels

        components = labelled_components(cfg)
        self.has_container = len(components) == 2
        self.samples = read_patterns(cfg.sample.dataset, "sample")
        self.container = (
            self._single(
                read_patterns(cfg.containers[0].dataset, "container"), "container"
            )
            if self.has_container
            else None
        )
        self.background = self._single(
            read_patterns(cfg.background, "background"), "background"
        )
        for s in self.samples:
            check_patterns(
                s,
                {
                    "background": self.background,
                    **({"container": self.container} if self.container else {}),
                },
            )

        self.beam = make_beam(cfg.beam_for(cfg.sample))
        self.attenuators = [make_attenuator(c) for _, c in components]
        self.sample_sim = ShellSimulation.read(cfg.sample.simulation.path)
        self.container_sim = (
            ShellSimulation.read(cfg.containers[0].simulation.path)
            if self.has_container
            else None
        )
        self.sim_attenuators = self._simulated_attenuators(components)
        self._check_beam()

    @staticmethod
    def _single(patterns, label):
        if len(patterns) != 1:
            raise OneDError(
                f"the {label} must be one pattern, but {len(patterns)} were found:"
                f" {[p.label for p in patterns]}; choose one with dataset.key"
            )
        return patterns[0]

    def _simulated_attenuators(self, components):
        """Attenuators with the densities that were actually simulated (from the
        sample simulation's components), so the simulation's attenuation is
        corrected for what was simulated."""
        by_role = {c.role: c for c in self.sample_sim.components}
        result = []
        for (label, component), attenuator in zip(components, self.attenuators):
            role = "sample" if label == "sample" else "container"
            simulated = by_role.get(role)
            if simulated is None:
                raise OneDError(
                    f"the sample simulation has no component with role {role!r}"
                )
            expected = attenuator.density * attenuator.volume_fraction
            if _differs(simulated.density, expected):
                logger.warning(
                    f"the {role} was simulated at {simulated.density:.4g} g/cm³ but the"
                    f" configuration gives {expected:.4g} g/cm³"
                    " (density × volume fraction);"
                    " the simulation's attenuation uses the simulated density"
                )
            copy = make_attenuator(
                component.model_copy(
                    update={
                        "density": simulated.density,
                        "density_units": "g / cm³",
                        "volume_fraction": 1.0,
                    }
                )
            )
            result.append(copy)
        return result

    def _check_beam(self):
        """The simulations and the data must share the configured beam energy
        and polarisation f: f is an instrument property, used once and
        identically everywhere (decision 10), so a mismatch is an error."""
        beam_cfg = self.cfg.beam_for(self.cfg.sample)
        beam, f = energy_kev(beam_cfg), beam_cfg.polarization
        sims = [("sample simulation", self.sample_sim)]
        if self.container_sim is not None:
            sims.append(("container simulation", self.container_sim))
        energies = [(name, s.incident_energy) for name, s in sims]
        energies.append(("sample data", self.samples[0].energy))
        for name, e in energies:
            if _differs(e, beam):
                raise OneDError(
                    f"the {name} energy {e:.3f} keV differs from the beam's"
                    f" {beam:.3f} keV"
                )
        factors = [(name, s.polarization_degree) for name, s in sims]
        patterns = [("sample", p) for p in self.samples] + [
            ("container", self.container),
            ("background", self.background),
        ]
        factors += [
            (f"{name} data's correction", p.applied.polarization_factor)
            for name, p in patterns
            if p is not None and p.applied.polarization_factor is not None
        ]
        for name, value in factors:
            if abs(value - f) > 1e-6:
                raise OneDError(
                    f"the {name} has polarisation f = {value:g} but the beam's"
                    f" is {f:g}; f must be the same everywhere"
                )

    def run(self):
        from vaxadium.runner import prepare_procs
        from vaxadium.scaler import ScaledResultsCollection

        first = self.samples[0]
        simulation = simulation_curve(
            self.sample_sim,
            self.container_sim,
            self.sim_attenuators,
            self.beam,
            first,
            self.n_voxels,
        )
        # data attenuation: the same maps, averaged over the wedge, at the data's 2θ
        cols = self.sample_sim.in_wedge(first.phi_max)
        directions = self.sample_sim.directions()[:, cols]
        pairs = [(0, 0), (0, 1), (1, 0)] if self.has_container else [(0, 0)]
        maps = transmission_maps(
            self.attenuators, self.beam, directions, pairs, self.n_voxels
        )
        w = self.sample_sim.solid_angle[:, cols]
        data_t = {
            pair: np.interp(
                first.two_theta, self.sample_sim.two_theta, (m * w).sum(1) / w.sum(1)
            )
            for pair, m in maps.items()
        }

        results = ScaledResultsCollection(self.configuration)
        procs = prepare_procs(results)
        for i, pattern in enumerate(self.samples):
            scaled = scale_pattern(
                pattern,
                self.container,
                self.background,
                simulation,
                data_t,
                self.attenuators[0],
                self.configuration,
            )
            for proc in procs:
                proc(scaled)
            axis = {"index": np.array(i)}
            if pattern.setpoint is not None:
                axis = {"setpoint": np.array(pattern.setpoint[0])}
            results.add_scaled_experiment(axis, scaled)
        self.simulation = simulation
        return results


# ---------------------------------------------------------------- diagnostics

#: Loggers whose warnings during a run go into the report
_REPORTED_LOGGERS = ("vaxadium", "i15_1_processing_configuration")


def report_path(cfg) -> Path:
    """Where the diagnostics go: output.diagnostics_filepath, else next to the
    results as <results>.diagnostics.json"""
    if cfg.output.diagnostics_filepath is not None:
        return Path(cfg.output.diagnostics_filepath)
    return Path(cfg.output.filepath).with_suffix(".diagnostics.json")


def run_with_report(cfg, configuration: dict):
    """Run the 1D path and write its diagnostics report (decision 12): the
    warnings logged during the run and the checks of every result. Problems
    are reported, never tuned away; the report does not change the result."""
    collector = WarningCollector()
    loggers = [logging.getLogger(name) for name in _REPORTED_LOGGERS]
    for lg in loggers:
        lg.addHandler(collector)
    try:
        runner = OneDRunner(cfg, configuration)
        results = runner.run()
    finally:
        for lg in loggers:
            lg.removeHandler(collector)

    rmin = runner.configuration[CONFIGKEYS.RMIN]
    labels = [p.label for p in runner.samples]
    checks = result_checks(results, rmin, labels)
    entries = collector.entries() + checks
    for e in checks:
        if e["level"] > 0:
            where = f" [{e['point']}]" if e["point"] is not None else ""
            logger.warning(f"{e['header']}{where}: {e['text']}")
    header = {
        "level": -1,
        "filepath": str(cfg.sample.dataset.path),
        "vaxadium_version": __version__,
        "counts": summary_line(entries),
    }
    path = report_path(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps([header] + entries, indent=2, ensure_ascii=False))
    counts = header["counts"]
    logger.info(
        f"diagnostics written to {path}: {counts['error']} errors,"
        f" {counts['warning']} warnings, {counts['ok']} fine"
    )
    results.diagnostics = entries
    return results
