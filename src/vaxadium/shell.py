"""g4diffsim scoring-shell simulations (format ``g4diffsim-shell`` 1.x).

The format is specified in g4diffsim's ``docs/shell-output-format.md``. A shell
file histograms scattered photons by direction (2θ, φ or azimuth) and energy,
independently of any detector. This module reads one and turns it into what
vaxadium needs (vaxadium plan §2.4):

1. intensity per steradian per incident photon, per (2θ, φ, E) bin;
2. weighted per energy by the detector response ratio R(E)/ε(E₀), because the
   data were corrected as if every photon had the beam energy E₀;
3. divided by pyFAI's polarisation factor P(2θ, χ; f) per (2θ, φ) bin, exactly
   as the data were (so components that do not follow P are treated the same
   way in both);
4. summed over energy, and averaged over the measured azimuthal wedge.

Lab frame (shared with g4diffsim): +z along the beam, +y up, +x horizontal;
the beam is polarised along +x. φ is the angle out of the vertical (y–z) plane;
the unfolded azimuth is atan2(x, y), from +y towards +x.
"""

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional

import h5py
import numpy as np

from vaxadium.core.units import Q_

DEFINITION = "g4diffsim-shell"
SUPPORTED_MAJOR = "1"


class ShellFormatError(ValueError):
    """Not a g4diffsim-shell file that vaxadium can read."""


@dataclass
class ShellComponent:
    """One placed volume of the simulation (sample, container or other)."""

    name: str
    role: str
    material_name: str
    density: float  # g/cm3
    atoms: List[str]
    mass_fractions: np.ndarray
    shape: str
    dimensions: np.ndarray  # mm, as given in the macro
    position: np.ndarray  # mm
    rotation: np.ndarray  # deg


@dataclass
class ShellSimulation:
    counts: np.ndarray  # uint64 [2θ, φ|azimuth, E]
    two_theta_edges: np.ndarray  # deg
    azimuthal_edges: np.ndarray  # deg; φ if fold, else azimuth
    energy_edges: np.ndarray  # keV
    solid_angle: np.ndarray  # sr [2θ, φ|azimuth], includes the fold factor
    fold: bool
    number_of_photons: int
    incident_energy: float  # keV
    incident_direction: np.ndarray
    polarization_degree: float
    polarization_direction: np.ndarray
    radius: float  # mm
    components: List[ShellComponent]
    macro: str = ""
    diagnostics: Dict[str, int] = field(default_factory=dict)
    format_version: str = ""
    path: Optional[Path] = None

    # ------------------------------------------------------------------ reading

    @classmethod
    def read(cls, path) -> "ShellSimulation":
        """Read a g4diffsim-shell file, converting every value to the units
        used here from its ``units`` attribute."""
        path = Path(path)
        with h5py.File(path, "r") as f:
            _check_format(f, path)
            e = f["entry"]
            shell = e["shell"]
            fold = bool(e["instrument/shell/fold"][()])
            azimuthal = "phi" if fold else "azimuth"
            beam = e["instrument/beam"]
            return cls(
                counts=shell["counts"][()].astype(np.uint64),
                two_theta_edges=_in(shell["two_theta"], "deg"),
                azimuthal_edges=_in(shell[azimuthal], "deg"),
                energy_edges=_in(shell["energy"], "keV"),
                solid_angle=_in(shell["solid_angle"], "sr"),
                fold=fold,
                number_of_photons=int(e["simulation/number_of_photons"][()]),
                incident_energy=float(_in(beam["incident_energy"], "keV")),
                incident_direction=np.asarray(beam["incident_direction"][()], float),
                polarization_degree=float(beam["polarization_degree"][()]),
                polarization_direction=np.asarray(
                    beam["polarization_direction"][()], float
                ),
                radius=float(_in(e["instrument/shell/radius"], "mm")),
                components=[
                    _component(e["sample"][name]) for name in _ordered(e["sample"])
                ],
                macro=_str(e["simulation/macro"][()]),
                diagnostics={k: int(v[()]) for k, v in e["diagnostics"].items()},
                format_version=_str(e["format_version"][()]),
                path=path,
            )

    # --------------------------------------------------------------- geometry

    @property
    def two_theta(self) -> np.ndarray:
        """2θ bin centres (deg)"""
        return 0.5 * (self.two_theta_edges[:-1] + self.two_theta_edges[1:])

    @property
    def azimuthal(self) -> np.ndarray:
        """φ (folded) or azimuth (unfolded) bin centres (deg)"""
        return 0.5 * (self.azimuthal_edges[:-1] + self.azimuthal_edges[1:])

    @property
    def energy(self) -> np.ndarray:
        """energy bin centres (keV)"""
        return 0.5 * (self.energy_edges[:-1] + self.energy_edges[1:])

    @property
    def phi(self) -> np.ndarray:
        """φ, the angle out of the vertical plane, of each azimuthal bin
        centre (deg). The same as ``azimuthal`` when folded."""
        if self.fold:
            return self.azimuthal
        return _fold_phi(self.azimuthal)

    def directions(self) -> np.ndarray:
        """Unit scattering directions at the (2θ, azimuthal) bin centres, in the
        lab frame, shape [2θ, azimuthal, 3]. Folded bins use the upper +x
        quadrant; the other three are mirror images with the same attenuation
        for a sample symmetric about the beam."""
        tth = np.radians(self.two_theta)[:, None]
        # φ (folded) and the azimuth (unfolded) are both measured from +y
        # towards +x, so one formula serves both
        a = np.radians(self.azimuthal)[None, :]
        sin_tth = np.sin(tth)
        return np.stack(
            np.broadcast_arrays(
                sin_tth * np.sin(a), sin_tth * np.cos(a), np.cos(tth) + 0 * a
            ),
            axis=-1,
        )

    # -------------------------------------------------------------- intensity

    def polarisation_factor(self, factor: Optional[float] = None) -> np.ndarray:
        """pyFAI's polarisation factor P(2θ, χ; f) at the (2θ, azimuthal) bin
        centres, with χ measured from the polarisation direction (+x):
        cos 2χ = 2 sin²φ − 1. ``factor`` defaults to the simulated beam's f."""
        f = self.polarization_degree if factor is None else factor
        tth = np.radians(self.two_theta)[:, None]
        cos_2chi = 2 * np.sin(np.radians(self.phi))[None, :] ** 2 - 1
        return 0.5 * (1 + np.cos(tth) ** 2 - f * cos_2chi * np.sin(tth) ** 2)

    def per_steradian(self) -> np.ndarray:
        """Scattered photons per steradian per incident photon, [2θ, az, E]"""
        return self.counts / (self.number_of_photons * self.solid_angle[:, :, None])

    def intensity(
        self,
        response: Optional[Callable[[np.ndarray], np.ndarray]] = None,
        polarization_factor: Optional[float] = None,
        divide_polarisation: bool = True,
    ) -> np.ndarray:
        """Intensity per steradian per incident photon, [2θ, azimuthal], treated
        as the data were (vaxadium plan §2.4):

        - ``response(E_keV)`` weights each energy bin, e.g. R(E)/ε(E₀) from
          :func:`vaxadium.physics.efficiency_ratio`; None means no weighting;
        - divided by P(2θ, χ; f) when ``divide_polarisation``, with f the
          polarisation the *data* were corrected for (``polarization_factor``),
          defaulting to the simulated beam's.
        """
        per_bin = self.per_steradian()
        if response is not None:
            per_bin = per_bin * np.asarray(response(self.energy), float)[None, None, :]
        result = per_bin.sum(axis=2)
        if divide_polarisation:
            result = result / self.polarisation_factor(polarization_factor)
        return result

    def in_wedge(self, phi_max: float) -> np.ndarray:
        """Which azimuthal bins lie within φ ≤ ``phi_max`` (deg), the wedge the
        data were integrated over. Only whole bins count; when folded,
        ``phi_max`` must fall on a bin edge."""
        if self.fold:
            edges = self.azimuthal_edges
            if not np.any(np.isclose(edges, phi_max)):
                raise ValueError(
                    f"phi_max {phi_max} deg is not a φ bin edge {list(edges)}"
                )
            inside = edges[1:] <= phi_max + 1e-9
        else:
            # a bin straddling 0 or ±180 has φ from 0 up to its larger edge
            lo, hi = self.azimuthal_edges[:-1], self.azimuthal_edges[1:]
            inside = np.maximum(_fold_phi(lo), _fold_phi(hi)) <= phi_max + 1e-9
        if not inside.any():
            raise ValueError(f"no azimuthal bins within phi_max {phi_max} deg")
        return inside

    def wedge_average(self, values: np.ndarray, phi_max: float) -> np.ndarray:
        """Solid-angle weighted mean of ``values`` [2θ, azimuthal] over the bins
        within φ ≤ ``phi_max`` (deg), i.e. the wedge the data were integrated
        over (see :meth:`in_wedge`)."""
        inside = self.in_wedge(phi_max)
        weights = self.solid_angle[:, inside]
        return (values[:, inside] * weights).sum(axis=1) / weights.sum(axis=1)

    @property
    def sample(self) -> Optional[ShellComponent]:
        return next((c for c in self.components if c.role == "sample"), None)


# ---------------------------------------------------------------------- helpers


def _fold_phi(azimuth_deg):
    """φ, the angle out of the vertical plane (deg), of an azimuth atan2(x, y)"""
    a = np.abs(np.asarray(azimuth_deg, dtype=float))
    return np.where(a <= 90, a, 180 - a)


def _str(value) -> str:
    return value.decode() if isinstance(value, bytes) else str(value)


def _check_format(f, path):
    try:
        definition = _str(f["entry/definition"][()])
        version = _str(f["entry/format_version"][()])
    except KeyError:
        raise ShellFormatError(f"{path}: not a g4diffsim-shell file") from None
    if definition != DEFINITION:
        raise ShellFormatError(f"{path}: definition {definition!r}, not {DEFINITION!r}")
    if version.split(".")[0] != SUPPORTED_MAJOR:
        raise ShellFormatError(
            f"{path}: format version {version}; vaxadium reads {SUPPORTED_MAJOR}.x"
        )


def _pint_units(units: str) -> str:
    """Accept the common shorthand for powers, e.g. 'g/cm3' -> 'g/cm**3',
    which pint would otherwise read as an unknown unit 'cm3'."""
    return re.sub(r"(?<=[A-Za-z])([23])\b", r"**\1", units)


def _in(dataset, units: str) -> np.ndarray:
    """A dataset's value converted to ``units`` using its own units attribute."""
    try:
        own = _pint_units(_str(dataset.attrs["units"]))
    except KeyError:
        raise ShellFormatError(f"{dataset.name} has no units attribute") from None
    return np.asarray(Q_(dataset[()], own).to(units).magnitude, dtype=float)


def _ordered(group) -> List[str]:
    """component_0, component_1, ... in placement order"""
    return sorted(group, key=lambda name: int(name.rsplit("_", 1)[1]))


def _component(g) -> ShellComponent:
    return ShellComponent(
        name=_str(g["name"][()]),
        role=_str(g["role"][()]),
        material_name=_str(g["material_name"][()]),
        density=float(_in(g["density"], "g/cm**3")),
        atoms=[_str(a) for a in g["atoms"][()]],
        mass_fractions=np.asarray(g["mass_fractions"][()], float),
        shape=_str(g["shape"][()]),
        dimensions=_in(g["dimensions"], "mm"),
        position=_in(g["position"], "mm"),
        rotation=_in(g["rotation"], "deg"),
    )
