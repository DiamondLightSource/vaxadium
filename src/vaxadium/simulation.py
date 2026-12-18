"""The simulated sample scattering, from g4diffsim scoring-shell files, for
both processing paths (vaxadium plan §2.3, §2.4).

For each (2θ, φ) bin of the shell:

1. the intensity per steradian per incident photon, with each energy weighted
   by the sensor's R(E)/ε(E₀) and divided by the data's polarisation factor,
   i.e. treated as the data were (:func:`treated`);
2. the container simulation, attenuated by the sample, subtracted, and the
   result corrected for the sample's attenuation, per bin, in the bin's own
   direction (:func:`corrected`). The attenuation is the simulation's own:
   the simulated density, from the file (:func:`simulated_attenuators`).

The result is the sample's scattering without attenuation, in the data's
units. The 1D path averages it over the data's wedge and fits a smooth curve
in 2θ (:mod:`vaxadium.oned`). The 2D path fits a smooth curve in 2θ for each
φ bin and interpolates every pixel in φ and in its incidence angle on the
sensor (:class:`ShellModel`).
"""

import logging
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np
from scipy.interpolate import UnivariateSpline

from vaxadium.configuration import VaxadiumConfigurationError
from vaxadium.physics import efficiency_ratio
from vaxadium.shell import ShellSimulation

logger = logging.getLogger(__name__)

#: A relative difference above which two values that should agree differ
_TOLERANCE = 1e-3


class SimulationError(VaxadiumConfigurationError):
    """The simulations cannot be used with these data."""


def _differs(a: float, b: float) -> bool:
    return abs(a - b) > _TOLERANCE * max(abs(a), abs(b))


# ------------------------------------------------------------------ checks


def check_simulations(sims: Dict[str, ShellSimulation], energy: float, f: float):
    """Every simulation must be at the beam energy (keV) and polarisation f
    (decision 10), and sample and container on the same grid"""
    for name, sim in sims.items():
        if _differs(sim.incident_energy, energy):
            raise SimulationError(
                f"the {name} energy {sim.incident_energy:.3f} keV differs from the"
                f" beam's {energy:.3f} keV"
            )
        if abs(sim.polarization_degree - f) > 1e-6:
            raise SimulationError(
                f"the {name} has polarisation f = {sim.polarization_degree:g} but"
                f" the beam's is {f:g}; f must be the same everywhere"
            )
    sims = list(sims.values())
    for other in sims[1:]:
        same_grid(sims[0], other)


def same_grid(a: ShellSimulation, b: ShellSimulation):
    for name in ("two_theta_edges", "azimuthal_edges", "energy_edges"):
        if not np.allclose(getattr(a, name), getattr(b, name)):
            raise SimulationError(
                f"the sample and container simulations have different {name}"
            )
    if a.fold != b.fold:
        raise SimulationError("one simulation is folded and the other is not")


def simulated_attenuators(sample_sim: ShellSimulation, components, make_attenuator):
    """Attenuators for ``components`` [(label, ComponentConfigurator)] with
    the densities that were actually simulated (from the sample simulation's
    components), so that the simulation's attenuation is corrected for what
    was simulated. A configured density × volume fraction that differs is
    reported."""
    by_role = {c.role: c for c in sample_sim.components}
    result = []
    for label, component in components:
        role = "sample" if label == "sample" else "container"
        simulated = by_role.get(role)
        if simulated is None:
            raise SimulationError(
                f"the sample simulation has no component with role {role!r}"
            )
        configured = make_attenuator(component)
        expected = configured.density * configured.volume_fraction
        if _differs(simulated.density, expected):
            logger.warning(
                f"the {role} was simulated at {simulated.density:.4g} g/cm³ but the"
                f" configuration gives {expected:.4g} g/cm³"
                " (density × volume fraction);"
                " the simulation's attenuation uses the simulated density"
            )
        result.append(
            make_attenuator(
                component.model_copy(
                    update={
                        "density": simulated.density,
                        "density_units": "g / cm³",
                        "volume_fraction": 1.0,
                    }
                )
            )
        )
    return result


# ------------------------------------------------------------ the treatment


def treated(
    sim: ShellSimulation,
    f: Optional[float],
    response: Optional[Callable[[np.ndarray], np.ndarray]],
) -> Tuple[np.ndarray, np.ndarray]:
    """Intensity and variance per (2θ, azimuthal) bin, per steradian per
    incident photon, treated as the data were: each energy weighted by
    ``response(E)`` (R(E)/ε(E₀); None for no weighting), and divided by the
    polarisation factor with the data's ``f`` (None: not divided)."""
    norm = sim.number_of_photons * sim.solid_angle[:, :, None]
    weights = np.ones(sim.energy.size) if response is None else response(sim.energy)
    intensity = (sim.counts / norm * weights).sum(axis=2)
    variance = (sim.counts / norm**2 * weights**2).sum(axis=2)  # Poisson
    if f is not None:
        p = sim.polarisation_factor(f)
        intensity, variance = intensity / p, variance / p**2
    return intensity, variance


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


def pairs_for(has_container: bool):
    """The transmission pairs needed: the sample through itself and the
    container, and the container through the sample"""
    return [(0, 0), (0, 1), (1, 0)] if has_container else [(0, 0)]


def simulation_maps(sample_sim, sim_attenuators, beam, n_voxels, cols):
    """The simulation's own transmission at the centre of each (2θ, azimuthal)
    bin in the columns ``cols``"""
    directions = sample_sim.directions()[:, cols]
    pairs = pairs_for(len(sim_attenuators) > 1)
    return transmission_maps(sim_attenuators, beam, directions, pairs, n_voxels)


def corrected(sample, container, maps) -> Tuple[np.ndarray, np.ndarray]:
    """The sample's scattering, container subtracted and corrected for
    attenuation, per bin: ``sample`` and ``container`` are (intensity,
    variance) from :func:`treated` (container None if there is none), and
    ``maps`` from :func:`simulation_maps`."""
    i_s, v_s = sample
    if container is None:
        t = maps[(0, 0)]
        return i_s / t, v_s / t**2
    i_c, v_c = container
    att = maps[(0, 0)] * maps[(0, 1)]
    t = maps[(1, 0)]
    return (i_s - t * i_c) / att, (v_s + t**2 * v_c) / att**2


def smooth(x, y, sigma) -> UnivariateSpline:
    """A cubic smoothing spline with chi² ≈ number of points: the simulation's
    shape without its Monte Carlo noise. Empty bins get the largest σ."""
    ok = np.isfinite(y) & np.isfinite(sigma)
    if ok.sum() < 8:
        raise SimulationError("too few simulated 2θ bins with counts to fit")
    s = np.where(
        sigma[ok] > 0, sigma[ok], np.max(sigma[ok][sigma[ok] > 0], initial=1.0)
    )
    return UnivariateSpline(x[ok], y[ok], w=1 / s, k=3, s=ok.sum())


# ------------------------------------------------------------------- 2D


class ShellModel:
    """The simulated sample scattering at any detector pixel, for the 2D path.

    Per pixel it is the shell's treated, corrected intensity (see the module
    docstring) at the pixel's 2θ and φ, with R(E)/ε(E₀) at the pixel's angle of
    incidence on the sensor. For each cosine-of-incidence node, a smooth curve
    in 2θ is fitted to each φ column; a pixel is interpolated linearly in φ
    between column centres (held flat beyond the first and last centre, as
    the folded φ is mirror-symmetric at 0) and in cos α between nodes.

    The simulation must be folded, and must cover every pixel's 2θ and φ.
    """

    def __init__(
        self,
        sample_sim: ShellSimulation,
        container_sim: Optional[ShellSimulation],
        sim_attenuators,
        beam,
        n_voxels: int,
        polarization_factor: float,
        sensor: Optional[Tuple[str, float, float]],
        cos_nodes: Sequence[float],
        threshold_kev: Optional[float] = None,
        counting: Optional[dict] = None,
    ):
        if not sample_sim.fold:
            raise SimulationError(
                "the 2D path needs a folded simulation (/detector/shell/fold true)"
            )
        if container_sim is not None:
            same_grid(sample_sim, container_sim)
        self.sim = sample_sim
        self.two_theta_range = (
            float(sample_sim.two_theta_edges[0]),
            float(sample_sim.two_theta_edges[-1]),
        )
        self.phi_max = float(sample_sim.azimuthal_edges[-1])
        self.phi = sample_sim.azimuthal
        self.cos_nodes = np.asarray(cos_nodes, float)
        cols = np.ones(self.phi.size, bool)
        maps = simulation_maps(sample_sim, sim_attenuators, beam, n_voxels, cols)
        energy = sample_sim.incident_energy

        # splines[node][column]
        self.splines: List[List[UnivariateSpline]] = []
        for c in self.cos_nodes:
            response = None
            if sensor is not None:
                material, density, thickness = sensor
                response = efficiency_ratio(
                    material,
                    density,
                    thickness,
                    energy,
                    c,
                    "total",
                    threshold_kev,
                    counting,
                )
            s = treated(sample_sim, polarization_factor, response)
            k = (
                treated(container_sim, polarization_factor, response)
                if container_sim is not None
                else None
            )
            intensity, variance = corrected(s, k, maps)
            self.splines.append(
                [
                    smooth(
                        sample_sim.two_theta,
                        intensity[:, j],
                        np.sqrt(variance[:, j]),
                    )
                    for j in range(self.phi.size)
                ]
            )

    def check_coverage(self, two_theta, phi):
        """Every pixel must lie inside the simulated 2θ and φ ranges"""
        lo, hi = self.two_theta_range
        problems = []
        if np.nanmin(two_theta) < lo or np.nanmax(two_theta) > hi:
            problems.append(
                f"the detector covers 2θ {np.nanmin(two_theta):.2f}–"
                f"{np.nanmax(two_theta):.2f}° but the simulation"
                f" {lo:g}–{hi:g}° (/detector/shell/twotheta)"
            )
        if np.nanmax(phi) > self.phi_max + 1e-9:
            problems.append(
                f"the detector reaches φ {np.nanmax(phi):.2f}° out of the"
                f" vertical plane but the simulation only {self.phi_max:g}°"
                " (/detector/shell/phi; [simulation] phi_max)"
            )
        if problems:
            raise SimulationError("; ".join(problems))

    @staticmethod
    def _weights(x, nodes):
        """Linear interpolation weights of ``x`` between ``nodes``, held flat
        beyond the ends: [len(nodes), *x.shape]"""
        if len(nodes) == 1:
            return np.ones((1,) + np.shape(x))
        index = np.interp(x, nodes, np.arange(len(nodes)))
        return np.clip(
            1
            - np.abs(
                index[None, ...]
                - np.arange(len(nodes)).reshape((-1,) + (1,) * np.ndim(x))
            ),
            0,
            None,
        )

    def __call__(self, two_theta, phi, cos_alpha) -> np.ndarray:
        """The simulated intensity at pixels with these 2θ (deg), φ (deg, out
        of the vertical plane, 0–90) and cosines of incidence on the sensor"""
        two_theta = np.asarray(two_theta, float)
        self.check_coverage(two_theta, phi)
        w_phi = self._weights(np.asarray(phi, float), self.phi)
        w_cos = self._weights(np.asarray(cos_alpha, float), self.cos_nodes)
        result = np.zeros_like(two_theta)
        for k, node in enumerate(self.splines):
            if not w_cos[k].any():
                continue
            for j, spline in enumerate(node):
                w = w_cos[k] * w_phi[j]
                inside = w > 0
                if inside.any():
                    result[inside] += w[inside] * spline(two_theta[inside])
        return result


def cos_nodes(cos_alpha, n: int = 4) -> np.ndarray:
    """``n`` cosine-of-incidence nodes spanning the pixels' range (one if the
    range is negligible)"""
    lo, hi = float(np.nanmin(cos_alpha)), float(np.nanmax(cos_alpha))
    if hi - lo < 1e-4:
        return np.array([0.5 * (lo + hi)])
    return np.linspace(lo, hi, n)


def pixel_phi(chi_rad) -> np.ndarray:
    """φ, the angle out of the vertical scattering plane (deg), from pyFAI's
    χ, which is measured from the polarisation direction (+x): the projected
    direction is (cos χ, sin χ), so φ = atan2(|cos χ|, |sin χ|)."""
    return np.degrees(np.arctan2(np.abs(np.cos(chi_rad)), np.abs(np.sin(chi_rad))))
