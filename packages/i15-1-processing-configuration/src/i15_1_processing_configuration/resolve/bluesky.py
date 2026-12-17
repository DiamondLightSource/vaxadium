"""Read the experiment metadata of an I15-1 scan written by bluesky.

Everything comes from ``entry/plan_metadata`` (the plan's metadata, as the
experiment and sample databases supplied it). Every field is optional here:
what is missing is reported by the resolver, not guessed.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Optional

import h5py
import numpy as np

PLAN = "entry/plan_metadata"
#: Present in every scan bluesky writes (the package versions it used)
MARKER = f"{PLAN}/versions/bluesky"


@dataclass
class AuxiliaryScan:
    """A scan the sample's plan refers to: the empty capillary, the air
    (empty instrument) or the standard sample"""

    kind: str
    path: Path
    capillary: Optional[str] = None
    contents: Optional[str] = None


@dataclass
class ScanMetadata:
    path: Path
    framework: str
    plan_name: Optional[str] = None
    sample_name: Optional[str] = None
    composition: Optional[str] = None
    density: Optional[float] = None  # g/cm³, as entered
    packing_fraction: Optional[float] = None
    capillary: Optional[str] = None
    beam_energy_kev: Optional[float] = None
    distance_mm: Optional[float] = None
    auxiliary: Dict[str, AuxiliaryScan] = field(default_factory=dict)

    @property
    def name(self) -> str:
        return self.path.stem


def is_bluesky(f: h5py.File) -> bool:
    return MARKER in f


def read_scan(path) -> ScanMetadata:
    """The experiment metadata of a bluesky-written scan"""
    path = Path(path)
    with h5py.File(path, "r") as f:
        if not is_bluesky(f):
            raise ValueError(
                f"{path} was not written by bluesky (no {MARKER}); other"
                " collection frameworks (GDA) are not supported yet"
            )
        sample = f"{PLAN}/sample_info/data"
        return ScanMetadata(
            path=path,
            framework="bluesky",
            plan_name=_text(f, f"{PLAN}/plan_name"),
            sample_name=_text(f, f"{PLAN}/sample_info/name"),
            composition=_text(f, f"{sample}/composition"),
            density=_number(f, f"{sample}/density"),
            packing_fraction=_number(f, f"{sample}/packing_fraction"),
            capillary=_text(f, f"{sample}/capillary"),
            beam_energy_kev=_number(
                f, f"{PLAN}/experiment_definition/data/beam_energy"
            ),
            distance_mm=_distance_mm(f),
            auxiliary=_auxiliary(f, path),
        )


def _auxiliary(f, scan_path: Path) -> Dict[str, AuxiliaryScan]:
    group = f.get(f"{PLAN}/auxiliary_scans")
    if group is None:
        return {}
    result = {}
    for kind, g in group.items():
        filepath, filename = _text(g, "filepath"), _text(g, "filename")
        if filepath and Path(filepath).exists():
            path = Path(filepath)
        elif filename:
            # the same visit, wherever it is mounted
            path = scan_path.parent / filename
        elif filepath:
            path = Path(filepath)
        else:
            continue
        result[kind] = AuxiliaryScan(
            kind=kind,
            path=path,
            capillary=_text(g, "pin/capillary"),
            contents=_text(g, "pin/contents"),
        )
    return result


def _distance_mm(f) -> Optional[float]:
    """The sample-detector distance from the goniometer calibration: the
    parameter named "dist" (m)"""
    raw = _text(f, f"{PLAN}/geometry_calibration")
    if not raw:
        return None
    try:
        calibration = json.loads(raw)
        names = calibration["param_names"]
        return 1000 * float(calibration["param"][names.index("dist")])
    except (ValueError, KeyError, TypeError, IndexError):
        return None


def _text(f, key) -> Optional[str]:
    if key not in f:
        return None
    value = f[key][()]
    if isinstance(value, np.ndarray):
        if value.size != 1:
            return None
        value = value.ravel()[0]
    if isinstance(value, bytes):
        value = value.decode()
    value = str(value).strip()
    return value or None


def _number(f, key) -> Optional[float]:
    if key not in f:
        return None
    try:
        value = float(np.asarray(f[key][()]).ravel()[0])
    except (ValueError, TypeError, IndexError):
        return None
    return value if np.isfinite(value) else None
