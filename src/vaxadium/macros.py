"""g4diffsim scoring-shell macros written from the experiment configuration.

One source of truth for the sample: the composition, density, geometry, beam,
polarisation and shell radius in the macros come from the same configuration
that processes the data, and the shell binning from its ``[simulation]``
section. Write them with ``vxdm-macros``; run them with g4diffsim.

One macro per component that has data: the volumes in the beam when that
component was measured. Containers are listed inner to outer, so

- ``sample.mac``: the sample and every container;
- ``container1.mac``: every container (the empty container);
- ``container2.mac``: containers 2 onwards, and so on.

Conventions (g4diffsim's ``docs/shell-output-format.md``; vaxadium plan §2.3):

- lab frame: +z along the beam, +y up, +x horizontal; the beam is polarised
  along +x, and scatters in the vertical (y–z) plane;
- cylinders lie along x: G4Tubs is built along z and rotated 90° about y.
  vaxadium gives [inner diameter, outer diameter, length]; G4Tubs takes the
  inner radius, outer radius and **half**-length;
- plates are boxes aligned with the lab axes; G4Box takes **half**-lengths;
- each volume's density is its density × volume fraction (the packing), so the
  simulation scatters and attenuates as the packed powder does;
- the shell radius is the sample–detector distance, so the sample's finite size
  shifts 2θ as it does on the detector.

The number of photons and the random seeds are not in the macro: they are
arguments to g4diffsim's runner.
"""

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import xraydb

from vaxadium import __version__
from vaxadium.build import _config_location, labelled_components
from vaxadium.configuration import VaxadiumConfigurationError
from vaxadium.configurator.simulation import whole_bins
from vaxadium.core.units import Q_

#: The beam's polarisation direction (vertical-scattering geometry, decision 8)
POLARIZATION_DIRECTION = (1.0, 0.0, 0.0)
#: The beam direction the shell's angles are defined about
BEAM_DIRECTION = (0.0, 0.0, 1.0)

_COMPONENT_FIELDS = ["formula", "density", "volume_fraction", "dimensions", "shape"]
_DIVIDER = "#" + "-" * 59


class MacroError(VaxadiumConfigurationError):
    """The configuration cannot be turned into a g4diffsim macro."""


@dataclass
class _Volume:
    label: str
    role: str
    formula: str
    density: float  # g/cm³, × volume fraction
    shape: str
    dimensions: np.ndarray  # mm, as configured

    @property
    def material(self) -> str:
        return f"{self.label}_material"

    def solid(self) -> str:
        if self.shape == "cylinder":
            inner, outer, length = self.dimensions
            return (
                f"/sample/G4VSolid/cylinder {self.label}"
                f"  {_n(inner / 2)}  {_n(outer / 2)}  {_n(length / 2)}  mm 0. 360. deg"
            )
        x, y, z = self.dimensions / 2
        return f"/sample/G4VSolid/box {self.label}  {_n(x)}  {_n(y)}  {_n(z)}  mm"

    def rotation(self) -> str:
        angles = "0.0 90.0 0.0" if self.shape == "cylinder" else "0.0 0.0 0.0"
        return f"/sample/G4VPhysicalVolume/rotation {self.label}  {angles} deg"

    def half_extents(self) -> np.ndarray:
        """Half the size along the lab x, y and z axes (mm)"""
        if self.shape == "cylinder":
            _, outer, length = self.dimensions
            return np.array([length / 2, outer / 2, outer / 2])
        return self.dimensions / 2


def macro_labels(cfg) -> List[str]:
    """The labels of the components a macro is written for"""
    return [label for label, _ in labelled_components(cfg)]


def shell_macro(cfg, label: str) -> str:
    """The g4diffsim macro that simulates component ``label`` (``sample`` or
    ``container<n>``) as it was measured"""
    components = labelled_components(cfg)
    labels = [name for name, _ in components]
    if label not in labels:
        raise MacroError(f"no component {label!r}; expected one of {labels}")
    measured = dict(components)[label]
    problems = _problems(cfg, components, measured)
    if problems:
        lines = "\n".join(f"  - {p}" for p in problems)
        raise MacroError(f"cannot write the {label} macro:\n{lines}")

    first = labels.index(label)
    in_beam = components[first:] if label != "sample" else components
    volumes = [_volume(name, c) for name, c in in_beam]
    _check_no_overlap(volumes)

    beam = cfg.beam_for(measured)
    energy = Q_(beam.energy, beam.energy_units).to("keV").magnitude
    half_beam = Q_(np.asarray(beam.size), beam.size_units).to("mm").magnitude / 2
    radius = _shell_radius(cfg.detector_for(measured))
    extents = np.max([v.half_extents() for v in volumes], axis=0)
    start = radius / 2
    if extents[2] >= start:
        raise MacroError(
            f"the components reach {extents[2]:g} mm upstream, beyond the beam's"
            f" start {start:g} mm before the sample (half the {radius:g} mm"
            " shell radius)"
        )
    world = 1.1 * max(radius, float(extents.max()))
    sim = cfg.simulation
    energy_max = (math.floor(energy / sim.energy_step) + 1) * sim.energy_step
    whole_bins("energy", energy_max, sim.energy_step)

    lines = [
        f"# g4diffsim scoring-shell macro for the {label}, written by vaxadium"
        f" {__version__} (vxdm-macros).",
        "# Regenerate it from the configuration rather than editing it.",
        "",
        _DIVIDER,
        "# The world: vacuum, containing the scoring shell",
        "",
        f"/world/halfdimensions {_n(world / 10)}  {_n(world / 10)}"
        f"  {_n(world / 10)}  cm",
        "/world/material G4_Galactic",
        "",
        _DIVIDER,
        "# The primary beam",
        "",
        "/beam/bins 2000",
        "/beam/maxenergy 175  keV",
        "/beam/gps false",
        f"/beam/energy/mono {_n(energy)}  keV",
        f"/beam/momentum {_vector(BEAM_DIRECTION)}",
        "/beam/pos/auto false",
        f"/beam/pos/centre 0.0  0.0  {_n(-start)}  mm",
        f"/beam/pos/halfx {_n(half_beam[0])}  mm",
        f"/beam/pos/halfy {_n(half_beam[1])}  mm",
        "/beam/particle gamma",
        f"/beam/polarization/degree {_n(beam.polarization)}",
        f"/beam/polarization/direction {_vector(POLARIZATION_DIRECTION)}",
        "",
        _DIVIDER,
        "# Physics",
        "",
        "/physics/gamma/livermore/photoelectric True",
        "/physics/gamma/livermore/comptonscattering True",
        "/physics/gamma/livermore/rayleighscattering True",
        "/physics/gamma/fluorescence True",
        "/physics/gamma/refraction False",
        "",
        _DIVIDER,
        "# Materials: density × volume fraction, mass fractions from the formula",
        "",
    ]
    for v in volumes:
        fractions = mass_fractions(v.formula)
        lines.append(f"# {v.label}: {v.formula}")
        lines.append(
            f"/materials/define/compound {v.material}  {len(fractions)}"
            f"  {_n(v.density)}  g/cm3"
        )
        for element, fraction in fractions.items():
            lines.append(
                f"/materials/addto/compound {v.material}  {element}"
                f"  {_n(100 * fraction)}  %"
            )
        lines.append("")
    lines += [
        _DIVIDER,
        "# The volumes (half-lengths and radii), all centred on the beam",
        "",
    ]
    for v in volumes:
        colour = "blue" if v.role == "sample" else "red"
        lines += [
            v.solid(),
            f"/sample/G4LogicalVolume/material {v.label}  {v.material}",
            f"/sample/G4LogicalVolume/colour {v.label}  {colour}",
            f"/sample/G4VPhysicalVolume/position {v.label}  0.0 0.0 0.0 mm",
            v.rotation(),
            f"/sample/role {v.label} {v.role}",
            "",
        ]
    lines += [
        _DIVIDER,
        "# The scoring shell (g4diffsim docs/shell-output-format.md)",
        "",
        f"/detector/shell/radius {_n(radius)} mm",
        "/detector/shell/centre 0 0 0 mm",
        f"/detector/shell/twotheta {_n(sim.two_theta_min)} {_n(sim.two_theta_max)}"
        f" {_n(sim.two_theta_step)} deg",
        f"/detector/shell/phi 0 {_n(sim.phi_max)} {_n(sim.phi_step)} deg",
        f"/detector/shell/fold {'true' if sim.fold else 'false'}",
        f"/detector/shell/energy 0 {_n(energy_max)} {_n(sim.energy_step)} keV",
    ]
    return "\n".join(lines) + "\n"


def write_macros(cfg, directory, overwrite: bool = False) -> Dict[str, Path]:
    """Write ``<label>.mac`` for every component into ``directory``. Nothing is
    written unless every macro can be."""
    directory = Path(directory)
    check_wedges(cfg)
    texts = {label: shell_macro(cfg, label) for label in macro_labels(cfg)}
    paths = {label: directory / f"{label}.mac" for label in texts}
    existing = [str(p) for p in paths.values() if p.exists()]
    if existing and not overwrite:
        raise FileExistsError(f"already exist: {', '.join(existing)}")
    directory.mkdir(parents=True, exist_ok=True)
    for label, path in paths.items():
        path.write_text(texts[label])
    return paths


def check_wedges(cfg) -> None:
    """The data's azimuthal wedges must fall on the simulation's φ bin edges
    (and within its φ range), or processing fails after the simulations have
    run: checked here, before simulating, for every reduced pattern dataset
    that can be read"""
    from i15_1_processing_configuration.reduced_pattern import read

    sim = cfg.simulation
    datasets = [("sample", cfg.sample.dataset)]
    datasets += [(f"containers.{i}", c.dataset) for i, c in enumerate(cfg.containers)]
    datasets.append(("background", cfg.background))
    wedges = set()
    for _, d in datasets:
        if d is None or d.source_type != "reduced_pattern" or not Path(d.path).exists():
            continue
        wedges |= {p.phi_max for p in read(d.path)}
    problems = []
    for phi_max in sorted(wedges):
        if phi_max > sim.phi_max + 1e-9:
            problems.append(
                f"the data's wedge (phi_max {phi_max:g}°) is beyond the simulated"
                f" φ range (simulation.phi_max {sim.phi_max:g}°)"
            )
        elif (
            sim.fold
            and abs(phi_max / sim.phi_step - round(phi_max / sim.phi_step)) > 1e-6
        ):
            problems.append(
                f"the data's wedge (phi_max {phi_max:g}°) is not a φ bin edge of"
                f" the simulation (simulation.phi_step {sim.phi_step:g}°): choose"
                f" a phi_step that divides {phi_max:g}"
            )
    if problems:
        raise MacroError("; ".join(problems))


def mass_fractions(formula: str) -> Dict[str, float]:
    """Mass fraction of each element in ``formula``, in formula order"""
    try:
        atoms = xraydb.chemparse(formula)
        masses = {el: n * xraydb.atomic_mass(el) for el, n in atoms.items()}
    except Exception as e:
        raise MacroError(f"cannot parse the formula {formula!r}: {e}") from e
    total = sum(masses.values())
    return {el: m / total for el, m in masses.items()}


# --------------------------------------------------------------------- helpers


def _problems(cfg, components, measured) -> List[str]:
    problems = []
    for label, c in components:
        where = _config_location(label)
        problems += [
            f"{where}.{name} is required"
            for name in _COMPONENT_FIELDS
            if getattr(c, name) is None
        ]
    beam = cfg.beam_for(measured)
    problems += [
        f"beam.{name} is required"
        for name in ("energy", "size")
        if getattr(beam, name) is None
    ]
    if beam.direction is not None and not np.allclose(
        np.asarray(beam.direction, float) / np.linalg.norm(beam.direction),
        BEAM_DIRECTION,
    ):
        problems.append(
            f"beam.direction is {tuple(beam.direction)}: the shell is defined"
            f" about a beam along {BEAM_DIRECTION}"
        )
    if beam.elliptical:
        problems.append("beam.elliptical: g4diffsim's beam is rectangular")
    detector = cfg.detector_for(measured)
    if detector.distance is None and detector.poni_filepath is None:
        problems.append(
            "detector.distance or detector.poni_filepath is required"
            " (the shell radius)"
        )
    return problems


def _volume(label, component) -> _Volume:
    density = Q_(component.density, component.density_units).to("g / cm³").magnitude
    return _Volume(
        label=label,
        role="sample" if label == "sample" else "container",
        formula=component.formula,
        density=density * component.volume_fraction,
        shape=component.shape,
        dimensions=Q_(
            np.asarray(component.dimensions, float), component.dimensions_units
        )
        .to("mm")
        .magnitude,
    )


def _check_no_overlap(volumes: List[_Volume]):
    """Coaxial cylinders must nest without overlapping (touching is fine)"""
    tubes: List[Tuple[float, float, str]] = sorted(
        (v.dimensions[0] / 2, v.dimensions[1] / 2, v.label)
        for v in volumes
        if v.shape == "cylinder"
    )
    for (_, outer, a), (inner, _, b) in zip(tubes, tubes[1:]):
        if outer > inner * (1 + 1e-9):
            raise MacroError(
                f"{a} (outer radius {outer:g} mm) overlaps {b} (inner radius"
                f" {inner:g} mm)"
            )


def _shell_radius(detector) -> float:
    """The sample–detector distance (mm): the configured distance, else the
    poni file's"""
    if detector.distance is not None:
        return Q_(detector.distance, detector.distance_units).to("mm").magnitude
    import pyFAI

    try:
        return pyFAI.load(str(detector.poni_filepath)).dist * 1e3
    except Exception as e:
        raise MacroError(
            f"could not read the distance from {detector.poni_filepath}: {e}"
        ) from e


def _n(value: float) -> str:
    """A number for a macro: enough digits, no trailing noise"""
    return f"{float(value):.10g}"


def _vector(v) -> str:
    return "  ".join(_n(x) for x in v)
