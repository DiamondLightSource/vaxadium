"""Resolve a scan into an experiment description (experiment.toml).

The single compatibility layer between how a scan was collected and the
processing backends (vaxadium plan, decision 14): everything downstream reads
the experiment description and the reduced pattern contract files, never the
collection metadata.

What it takes from where:

- **sample**: composition, density, packing fraction and capillary code from
  the scan's metadata; the data from the scan's reduced pattern file;
- **container**: the capillary catalogue entry for that code (material,
  density, inner/outer diameter); the data from the Empty Capillary scan's
  reduced pattern file;
- **background**: the Air (empty instrument) scan's reduced pattern file;
- **beam and detector**: the energy, polarisation factor and sensor model from
  the sample's reduced pattern (what the data were corrected with); the
  distance from the goniometer calibration; the beam size is a default
  (vaxadium issue #61);
- **container points**: for a series, each sample point's container point is
  the one nearest in measured temperature (decision 13).

Explicit overrides win over the metadata. Nothing is guessed: whatever is still
missing is reported, all at once, in :class:`ResolverError`.
"""

import re
from dataclasses import dataclass, field
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional

from i15_1_processing_configuration.experiment import ExperimentConfiguration
from i15_1_processing_configuration.reduced_pattern import read as read_patterns
from i15_1_processing_configuration.resolve import bluesky
from i15_1_processing_configuration.resolve.capillaries import catalogue

#: The beam size used when the scan does not record it (mm, x then y)
DEFAULT_BEAM_SIZE = (1.0, 0.25)
#: Above this sample-container temperature difference a warning is given
MAX_TEMPERATURE_DIFFERENCE = 5.0
#: The auxiliary scans that are the container and the background
EMPTY_CAPILLARY, AIR = "Empty Capillary", "Air"


#: The reduction whose patterns are read: its folder in processed/<scan>/
REDUCTION = "self-correction"


def default_pattern_path(scan: Path) -> Path:
    """Where eiger-correction's reduced pattern for a scan is linked
    (i15-1-eiger-self-correction:
    processed/<scan>/self-correction/reduced_pattern.h5)"""
    return scan.parent / "processed" / scan.stem / REDUCTION / "reduced_pattern.h5"


@dataclass
class ScanToReduce:
    """A scan whose reduced pattern the experiment needs"""

    role: str  # "sample", "container" or "background"
    scan: Path
    filenumber: int
    reduced_pattern: Path

    @property
    def reduced(self) -> bool:
        return self.reduced_pattern.exists()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "role": self.role,
            "scan": str(self.scan),
            "filenumber": self.filenumber,
            "reduced_pattern": str(self.reduced_pattern),
            "reduced": self.reduced,
        }


@dataclass
class ScanList:
    """The scans found by :func:`scans`, and what stops a PDF being made
    from them (nothing stops them being reduced)"""

    scans: List[ScanToReduce] = field(default_factory=list)
    problems: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "scans": [s.to_dict() for s in self.scans],
            "problems": list(self.problems),
        }


class ResolverError(ValueError):
    """The experiment cannot be resolved; ``problems`` lists every reason."""

    def __init__(self, scan, problems: List[str]):
        self.problems = problems
        lines = "\n".join(f"  - {p}" for p in problems)
        super().__init__(f"cannot describe the experiment of {scan}:\n{lines}")


@dataclass
class Resolution:
    experiment: ExperimentConfiguration
    warnings: List[str] = field(default_factory=list)


def resolve(
    scan,
    overrides: Optional[Mapping[str, Any]] = None,
    *,
    capillary: Optional[str] = None,
    pattern_path: Callable[[Path], Path] = default_pattern_path,
    max_temperature_difference: float = MAX_TEMPERATURE_DIFFERENCE,
) -> Resolution:
    """The experiment of ``scan`` (a NeXus file), as an
    :class:`ExperimentConfiguration`.

    ``overrides`` is a nested mapping in the experiment's own layout (e.g.
    ``{"sample": {"formula": "La2CuO4"}}``), applied over what the metadata
    gives; ``capillary`` overrides the capillary code.
    """
    scan = Path(scan)
    meta = bluesky.read_scan(scan)
    problems: List[str] = []
    warnings: List[str] = []
    provenance: Dict[str, str] = {
        "resolver": f"i15-1-processing-configuration {_version()}",
        "framework": meta.framework,
        "scan": str(scan),
    }
    overrides = overrides or {}

    # the data: reduced pattern files of the scan and its auxiliary scans
    sample_file = pattern_path(scan)
    container_scan = meta.auxiliary.get(EMPTY_CAPILLARY)
    air_scan = meta.auxiliary.get(AIR)
    container_file = pattern_path(container_scan.path) if container_scan else None
    background_file = pattern_path(air_scan.path) if air_scan else None
    for kind, aux in ((EMPTY_CAPILLARY, container_scan), (AIR, air_scan)):
        if aux is not None:
            provenance[f"{kind.lower().replace(' ', '_')}_scan"] = str(aux.path)
    samples = _patterns(sample_file, "sample", problems)
    containers = _patterns(container_file, "container", problems)
    _patterns(background_file, "background", problems)

    # the container: the capillary catalogue
    code = capillary or meta.capillary
    tube = catalogue().get(code) if code else None
    if code:
        provenance["capillary"] = code + (" (override)" if capillary else "")
    if container_scan and container_scan.capillary and code:
        if container_scan.capillary != code:
            warnings.append(
                f"the sample's capillary is {code} but the empty capillary"
                f" scan's is {container_scan.capillary}"
            )

    # beam and detector, as the data were corrected
    first = samples[0] if samples else None
    applied = first.applied if first else None
    efficiency = applied.detector_efficiency if applied else None
    beam: Dict[str, Any] = {
        "direction": [0.0, 0.0, 1.0],
        "energy": first.energy if first else meta.beam_energy_kev,
        "size": list(DEFAULT_BEAM_SIZE),
    }
    provenance["beam_size"] = (
        f"default {DEFAULT_BEAM_SIZE[0]} x {DEFAULT_BEAM_SIZE[1]} mm"
        " (not recorded in the scan; vaxadium issue #61)"
    )
    if applied and applied.polarization_factor is not None:
        beam["polarization"] = applied.polarization_factor
    detector: Dict[str, Any] = {}
    if meta.distance_mm is not None:
        detector["distance"] = meta.distance_mm
    if efficiency is not None:
        detector.update(
            sensor_material=efficiency.material,
            sensor_density=efficiency.density,
            sensor_thickness=efficiency.thickness,
        )
        if efficiency.threshold is not None:
            detector["sensor_threshold"] = efficiency.threshold

    formula = meta.composition
    if formula and _bare_element_list(formula):
        warnings.append(
            f"the composition {formula!r} looks like a list of elements without"
            " stoichiometry; it is used as written (vaxadium issue #58)"
        )
    inner = tube.dimensions[0] if tube else None
    experiment: Dict[str, Any] = {
        "beam": beam,
        "detector": detector,
        "sample": {
            "name": meta.sample_name,
            "formula": formula,
            "density": meta.density,
            "volume_fraction": meta.packing_fraction,
            "shape": "cylinder",
            "dimensions": [0.0, inner, tube.dimensions[2]] if tube else None,
            "dataset": {"source_type": "reduced_pattern", "path": _run(sample_file)},
        },
        "containers": [
            {
                "name": f"{tube.code} {tube.material} capillary" if tube else None,
                "formula": tube.formula if tube else None,
                "density": tube.density if tube else None,
                "volume_fraction": 1.0,
                "shape": "cylinder",
                "dimensions": list(tube.dimensions) if tube else None,
                "dataset": {
                    "source_type": "reduced_pattern",
                    "path": _run(container_file),
                },
            }
        ],
        "background": {"source_type": "reduced_pattern", "path": _run(background_file)},
    }
    if overrides:
        provenance["overrides"] = ", ".join(sorted(_flatten(overrides)))
    experiment = _merge(experiment, overrides)
    # the sample fills the (possibly overridden) capillary's bore
    container = experiment["containers"][0] if experiment["containers"] else {}
    if experiment["sample"].get("dimensions") is None and container.get("dimensions"):
        inner, _, length = container["dimensions"]
        experiment["sample"]["dimensions"] = [0.0, inner, length]

    problems += _missing(experiment, code, tube, container_scan, air_scan)
    points, more, unmatched = _container_points(
        samples, containers, max_temperature_difference
    )
    warnings += more
    problems += unmatched
    if points:
        experiment["container_points"] = points
    if problems:
        raise ResolverError(scan, problems)
    if warnings:
        provenance["warnings"] = " | ".join(warnings)
    experiment["provenance"] = provenance
    return Resolution(ExperimentConfiguration.model_validate(experiment), warnings)


def scans(
    scan, *, pattern_path: Callable[[Path], Path] = default_pattern_path
) -> ScanList:
    """The scans whose reduced patterns :func:`resolve` will read: the sample,
    its empty capillary and its air scan, in that order, with where each
    reduced pattern belongs and whether it is there yet.

    Only the scan's metadata is read, so this can run before any reduction
    (reduce these, then resolve). Reduction needs no metadata, so what can be
    found is always listed: a missing auxiliary scan, metadata that cannot be
    read or a scan name without a number goes in ``problems`` (what will stop
    the experiment being resolved), not raised.
    """
    scan = Path(scan)
    result = ScanList()
    found = [("sample", scan)]
    try:
        meta = bluesky.read_scan(scan)
    except ValueError as e:
        result.problems.append(f"the auxiliary scans cannot be found: {e}")
    else:
        for role, kind in (("container", EMPTY_CAPILLARY), ("background", AIR)):
            aux = meta.auxiliary.get(kind)
            if aux is None:
                result.problems.append(f"no {kind!r} scan is recorded with the sample")
            else:
                found.append((role, aux.path))
    for role, path in found:
        number = _filenumber(path)
        if number is None:
            result.problems.append(
                f"the {role} scan {path} has no scan number in its name"
            )
            continue
        result.scans.append(ScanToReduce(role, path, number, pattern_path(path)))
    return result


# ---------------------------------------------------------------- pieces


def _run(path: Optional[Path]) -> Optional[Path]:
    """A reduced pattern as the run that wrote it, not the link to the latest
    run, so the experiment records exactly which reduction it used"""
    if path is None or not Path(path).exists():
        return path
    return Path(path).resolve()


def _filenumber(path: Path) -> Optional[int]:
    """The scan number in a scan's name, e.g. 100243 for i15-1-100243.nxs"""
    match = re.search(r"(\d+)$", path.stem)
    return int(match.group(1)) if match else None


def _patterns(path: Optional[Path], label: str, problems: List[str]):
    if path is None:
        return []
    if not Path(path).exists():
        problems.append(
            f"the {label} reduced pattern {path} does not exist: reduce that scan"
            " first (eiger-correction)"
        )
        return []
    try:
        return read_patterns(path)
    except Exception as e:  # noqa: BLE001 (report every input problem)
        problems.append(f"the {label} reduced pattern {path} cannot be read: {e}")
        return []


def _missing(experiment, code, tube, container_scan, air_scan) -> List[str]:
    """What the merged description still lacks, with how to supply it"""
    problems = []
    sample = experiment["sample"]
    for name, hint in (
        ("formula", "the sample composition"),
        ("density", "the sample density (g/cm³)"),
        ("volume_fraction", "the packing fraction"),
    ):
        if sample.get(name) is None:
            problems.append(f"{hint} is not recorded: give sample.{name}")
    container = experiment["containers"][0] if experiment["containers"] else {}
    if container.get("dimensions") is None or container.get("formula") is None:
        if code is None:
            problems.append(
                "the capillary is not recorded: give its code, or"
                " containers.0.{formula, density, dimensions}"
            )
        elif tube is None:
            problems.append(
                f"capillary {code!r} is not in the catalogue"
                f" ({', '.join(sorted(catalogue()))}): give a known code, or"
                " containers.0.{formula, density, dimensions}"
            )
    if container_scan is None:
        problems.append(f"no {EMPTY_CAPILLARY!r} scan is recorded with the sample")
    if air_scan is None:
        problems.append(f"no {AIR!r} (empty instrument) scan is recorded")
    if experiment["beam"].get("energy") is None:
        problems.append("the beam energy is not known: give beam.energy (keV)")
    return problems


def _container_points(samples, containers, max_difference):
    """For a series: each sample point's container point, nearest in measured
    temperature. None when there is one of each (nothing to choose)."""
    if not samples or not containers:
        return None, [], []
    if len(samples) == 1 and len(containers) == 1:
        return None, [], []
    warnings = []
    temperatures = [(_temperature(c), c) for c in containers]
    known = [(t, c) for t, c in temperatures if t is not None]
    points = []
    for s in samples:
        ts = _temperature(s)
        if len(containers) == 1:
            c, tc = containers[0], _temperature(containers[0])
        elif ts is None or not known:
            return (
                None,
                warnings,
                [
                    f"sample point {s.label} or the container points have no measured"
                    " temperature to match them by: give container_points"
                ],
            )
        else:
            tc, c = min(known, key=lambda tcp: abs(tcp[0] - ts))
        point = {"sample": s.label, "container": c.label}
        if ts is not None:
            point["sample_temperature"] = ts
        if tc is not None:
            point["container_temperature"] = tc
        if ts is not None and tc is not None and abs(ts - tc) > max_difference:
            warnings.append(
                f"{s.label} ({ts:.1f}) is {abs(ts - tc):.1f} degrees from its"
                f" nearest container point {c.label} ({tc:.1f})"
            )
        points.append(point)
    return points, warnings, []


def _temperature(pattern) -> Optional[float]:
    """The measured temperature of a pattern's data point, else its setpoint"""
    for value in (pattern.measured, pattern.setpoint):
        if value is not None:
            return float(value[0])
    return None


def _bare_element_list(formula: str) -> bool:
    """e.g. "LaMgCuO": three or more elements, none with a count"""
    parts = re.findall(r"([A-Z][a-z]?)([0-9.]*)", formula)
    return len(parts) >= 3 and all(count in ("", "1") for _, count in parts)


def _merge(base: Dict[str, Any], overrides: Mapping[str, Any]) -> Dict[str, Any]:
    """``overrides`` over ``base``, recursively; list items by index, given
    as a mapping keyed by position (e.g. {"containers": {"0": {...}}})"""
    result = dict(base)
    for key, value in overrides.items():
        current = result.get(key)
        if isinstance(current, list) and isinstance(value, Mapping):
            items = list(current)
            for index, item in value.items():
                i = int(index)
                items[i] = _merge(items[i], item) if isinstance(item, Mapping) else item
            result[key] = items
        elif isinstance(current, dict) and isinstance(value, Mapping):
            result[key] = _merge(current, value)
        else:
            result[key] = value
    return result


def _flatten(mapping: Mapping[str, Any], prefix: str = "") -> List[str]:
    keys = []
    for key, value in mapping.items():
        name = f"{prefix}{key}"
        if isinstance(value, Mapping):
            keys += _flatten(value, name + ".")
        else:
            keys.append(name)
    return keys


def _version() -> str:
    try:
        return version("i15-1-processing-configuration")
    except PackageNotFoundError:  # pragma: no cover
        return "unknown"
