"""Reduced 1D patterns: the boundary between reduction and PDF backends.

Reduction software (eiger-correction now, others later) writes these; PDF
backends (vaxadium, pdfgetx3, ...) read them. Each pattern says what was
measured *and which corrections were already applied*, so no backend applies
one twice. The layout is ``i15-1-reduced-pattern`` 1.0, specified in
``docs/reduced-pattern.md`` in this package.

Until eiger-correction writes this format itself, :func:`from_eiger_correction`
reads its current ``pattern.h5`` / ``patterns.h5``.

Only numpy and h5py are needed.
"""

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import h5py
import numpy as np

DEFINITION = "i15-1-reduced-pattern"
CONTRACT_VERSION = "1.0"
SIDES = ("up", "down", "both")

# hc in keV Å
_HC_KEV_ANGSTROM = 12.398419843320026


class PatternFormatError(ValueError):
    """Not a reduced pattern (or eiger-correction file) that can be read."""


@dataclass
class DetectorEfficiency:
    """The sensor efficiency model the data were divided by, at one energy."""

    material: str
    thickness: float  # mm
    density: float  # g/cm3
    energy: float  # keV
    cross_section: str = "total"  # "total" or "photo"


@dataclass
class AppliedCorrections:
    """What the reduction already did. Backends must not repeat these."""

    polarization_factor: Optional[float] = None  # f divided out; None = not
    solid_angle: bool = False
    monitor: bool = False
    detector_efficiency: Optional[DetectorEfficiency] = None


@dataclass
class ReducedPattern:
    two_theta: np.ndarray  # deg, bin centres
    intensity: np.ndarray
    sigma: np.ndarray  # NaN where there is no data
    wavelength: float  # Å
    phi_max: float = 90.0  # deg: half-width of the wedge about the vertical plane
    side: str = "both"  # "up", "down" or "both"
    applied: AppliedCorrections = field(default_factory=AppliedCorrections)
    provenance: Dict[str, str] = field(default_factory=dict)
    label: str = "entry"
    setpoint: Optional[Tuple[float, str]] = None  # (value, units)
    measured: Optional[Tuple[float, str]] = None  # (value, units), e.g. temperature

    def __post_init__(self):
        self.two_theta = np.asarray(self.two_theta, dtype=float)
        self.intensity = np.asarray(self.intensity, dtype=float)
        self.sigma = np.asarray(self.sigma, dtype=float)
        if not (self.two_theta.shape == self.intensity.shape == self.sigma.shape):
            raise ValueError("two_theta, intensity and sigma must have the same shape")
        if self.side not in SIDES:
            raise ValueError(f"side must be one of {SIDES}, not {self.side!r}")
        if not 0 < self.phi_max <= 90:
            raise ValueError(f"phi_max must be in (0, 90] deg, not {self.phi_max}")

    @property
    def energy(self) -> float:
        """keV"""
        return _HC_KEV_ANGSTROM / self.wavelength

    @property
    def q(self) -> np.ndarray:
        """Å⁻¹ at the bin centres"""
        return 4 * np.pi * np.sin(np.radians(self.two_theta) / 2) / self.wavelength

    @property
    def valid(self) -> np.ndarray:
        """bins with data"""
        return np.isfinite(self.intensity) & np.isfinite(self.sigma)


# ---------------------------------------------------------------- contract I/O


def write(path, patterns: List[ReducedPattern]) -> Path:
    """Write patterns (one NXentry each, named by label) to an
    i15-1-reduced-pattern file, via a .tmp file and a rename."""
    path = Path(path)
    labels = [p.label for p in patterns]
    if len(set(labels)) != len(labels):
        raise ValueError(f"pattern labels must be unique: {labels}")
    tmp = path.with_name(path.name + ".tmp")
    with h5py.File(tmp, "w") as f:
        f.attrs["default"] = patterns[0].label
        for p in patterns:
            e = _group(f, p.label, "NXentry")
            e.attrs["default"] = "pattern"
            _str(e, "definition", DEFINITION)
            _str(e, "contract_version", CONTRACT_VERSION)

            data = _group(e, "pattern", "NXdata")
            data.attrs["signal"] = "intensity"
            data.attrs["axes"] = ["two_theta"]
            _ds(data, "two_theta", p.two_theta, "deg")
            _ds(data, "q", p.q, "1/angstrom")
            _ds(data, "intensity", p.intensity)
            _ds(data, "sigma", p.sigma)

            beam = _group(e, "instrument/beam", "NXbeam")
            _ds(beam, "wavelength", p.wavelength, "angstrom")
            _ds(beam, "energy", p.energy, "keV")

            az = _group(e, "azimuth", "NXcollection")
            _ds(az, "phi_max", p.phi_max, "deg")
            _str(az, "side", p.side)

            a = _group(e, "applied", "NXcollection")
            if p.applied.polarization_factor is not None:
                _ds(a, "polarization_factor", p.applied.polarization_factor)
            _ds(a, "solid_angle", p.applied.solid_angle)
            _ds(a, "monitor", p.applied.monitor)
            eff = p.applied.detector_efficiency
            if eff is not None:
                g = _group(a, "detector_efficiency", "NXcollection")
                _str(g, "material", eff.material)
                _ds(g, "thickness", eff.thickness, "mm")
                _ds(g, "density", eff.density, "g/cm**3")
                _ds(g, "energy", eff.energy, "keV")
                _str(g, "cross_section", eff.cross_section)

            prov = _group(e, "provenance", "NXcollection")
            for key, value in p.provenance.items():
                _str(prov, key, value)

            if p.setpoint is not None or p.measured is not None:
                point = _group(e, "data_point", "NXcollection")
                if p.setpoint is not None:
                    _ds(point, "setpoint", p.setpoint[0], p.setpoint[1])
                if p.measured is not None:
                    _ds(point, "measured", p.measured[0], p.measured[1])
    os.replace(tmp, path)
    return path


def read(path) -> List[ReducedPattern]:
    """Every pattern in an i15-1-reduced-pattern file, in file order."""
    path = Path(path)
    with h5py.File(path, "r") as f:
        entries = [
            name
            for name in f
            if _attr(f[name], "NX_class") == "NXentry" and "definition" in f[name]
        ]
        if not entries:
            raise PatternFormatError(f"{path}: no {DEFINITION} entries")
        return [_read_entry(f[name], name, path) for name in entries]


def _read_entry(e, label, path) -> ReducedPattern:
    definition = _text(e["definition"][()])
    version = _text(e["contract_version"][()])
    if definition != DEFINITION:
        raise PatternFormatError(f"{path}:{label}: definition {definition!r}")
    if version.split(".")[0] != CONTRACT_VERSION.split(".")[0]:
        raise PatternFormatError(f"{path}:{label}: contract version {version}")
    data, a = e["pattern"], e["applied"]
    _expect_units(data["two_theta"], "deg")
    _expect_units(e["instrument/beam/wavelength"], "angstrom")
    eff = None
    if "detector_efficiency" in a:
        g = a["detector_efficiency"]
        eff = DetectorEfficiency(
            material=_text(g["material"][()]),
            thickness=float(g["thickness"][()]),
            density=float(g["density"][()]),
            energy=float(g["energy"][()]),
            cross_section=_text(g["cross_section"][()]),
        )
    point = e.get("data_point")
    return ReducedPattern(
        two_theta=data["two_theta"][()],
        intensity=data["intensity"][()],
        sigma=data["sigma"][()],
        wavelength=float(e["instrument/beam/wavelength"][()]),
        phi_max=float(e["azimuth/phi_max"][()]),
        side=_text(e["azimuth/side"][()]),
        applied=AppliedCorrections(
            polarization_factor=(
                float(a["polarization_factor"][()])
                if "polarization_factor" in a
                else None
            ),
            solid_angle=bool(a["solid_angle"][()]),
            monitor=bool(a["monitor"][()]),
            detector_efficiency=eff,
        ),
        provenance={k: _text(v[()]) for k, v in e["provenance"].items()},
        label=label,
        setpoint=_valued(point, "setpoint"),
        measured=_valued(point, "measured"),
    )


# ------------------------------------------- eiger-correction (pre-contract)


def from_eiger_correction(path) -> List[ReducedPattern]:
    """Read eiger-correction's ``pattern.h5`` (one pattern) or ``patterns.h5``
    (one per data point; points skipped for lack of beam have no entry).

    Uses the ``merged_2theta`` group, and maps ``physical_corrections`` to
    ``applied``: pyFAI polarisation factor, absolute solid angle, I0 monitor,
    and xraylib total-cross-section Beer–Lambert sensor efficiency at the beam
    energy. The azimuthal wedge, a pyFAI χ range, must be centred on ±90°
    (the vertical plane) to be expressed as φ_max.
    """
    path = Path(path)
    with h5py.File(path, "r") as f:
        if _attr(f, "schema") == "eiger_processed_v1" and "entry" in f:
            entries = [("entry", f["entry"])]
        else:
            entries = [
                (name, f[name])
                for name in f
                if name != "summary"
                and _attr(f[name], "NX_class") == "NXentry"
                and "merged_2theta" in f[name]
            ]
        if not entries:
            raise PatternFormatError(f"{path}: not an eiger-correction pattern(s) file")
        source = _attr(f, "source_scan") or ""
        return [_from_eiger_entry(e, label, path, source) for label, e in entries]


def _from_eiger_entry(e, label, path, source) -> ReducedPattern:
    group = e["merged_2theta"]
    if _attr(group, "unit") not in ("2th_deg", None):
        raise PatternFormatError(
            f"{path}:{label}: merged_2theta unit {_attr(group, 'unit')}"
        )
    phys = e["physical_corrections"].attrs
    lo_hi = json.loads(_attr(e["calibration"], "azimuth_range_deg_json") or "null")
    phi_max, side = _wedge_from_chi(lo_hi, path, label)
    point = e.get("data_point")
    measured = None
    if point is not None and "measured_mean" in point:
        measured = (
            float(point["measured_mean"][()]),
            _attr(point["measured_mean"], "units") or "",
        )
    return ReducedPattern(
        two_theta=group["two_theta_deg"][()],
        intensity=group["intensity"][()],
        sigma=group["sigma"][()],
        wavelength=float(phys["wavelength_m"]) * 1e10,
        phi_max=phi_max,
        side=side,
        applied=AppliedCorrections(
            polarization_factor=float(phys["polarization_factor"]),
            solid_angle=bool(phys.get("absolute_solid_angle", True)),
            monitor=True,  # eiger-correction always normalises by I0
            detector_efficiency=DetectorEfficiency(
                material=_text(phys["material"]),
                thickness=float(phys["sensor_thickness_m"]) * 1000,
                density=float(phys["density_g_cm3"]),
                energy=float(phys["energy_kev"]),
                cross_section="total",  # xraylib CS_Total_CP
            ),
        ),
        provenance={
            "producer": "eiger-correction",
            "producer_format": "eiger_processed_v1",
            "source": str(source),
            "converted_from": str(path),
        },
        label=label,
        setpoint=_valued(point, "setpoint"),
        measured=measured,
    )


def _wedge_from_chi(lo_hi, path, label):
    """pyFAI χ range (deg) -> (φ_max, side). None means every azimuth."""
    if lo_hi is None:
        return 90.0, "both"
    lo, hi = (float(x) for x in lo_hi)
    centre = 0.5 * (lo + hi)
    if not np.isclose(abs(centre), 90.0, atol=1e-6):
        raise PatternFormatError(
            f"{path}:{label}: azimuth wedge χ {lo}–{hi}° is not centred on the "
            "vertical plane (χ = ±90°), so it has no φ_max"
        )
    # The sign of χ = ±90° says up or down only for a given detector
    # orientation; folded simulations treat both alike.
    return 0.5 * (hi - lo), ("up" if centre > 0 else "down")


# --------------------------------------------------------------------- helpers


def _text(value) -> str:
    if isinstance(value, bytes):
        return value.decode()
    if isinstance(value, np.ndarray) and value.shape == ():
        return _text(value[()])
    return str(value)


def _attr(obj, name):
    value = obj.attrs.get(name)
    return None if value is None else _text(value)


def _group(parent, name, nx_class):
    g = parent.require_group(name)
    g.attrs["NX_class"] = nx_class
    return g


def _ds(group, name, value, units=None):
    ds = group.create_dataset(name, data=value)
    if units:
        ds.attrs["units"] = units
    return ds


def _str(group, name, value):
    return group.create_dataset(name, data=str(value), dtype=h5py.string_dtype())


def _expect_units(ds, units):
    got = _attr(ds, "units")
    if got != units:
        raise PatternFormatError(f"{ds.name}: units {got!r}, expected {units!r}")


def _valued(group, name):
    if group is None or name not in group:
        return None
    return (float(group[name][()]), _attr(group[name], "units") or "")
