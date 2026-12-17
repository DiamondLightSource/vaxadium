"""The I15-1 capillary catalogue (capillaries.toml): code -> container."""

import re
import tomllib
from dataclasses import dataclass
from importlib.resources import files
from typing import Dict, Tuple


@dataclass(frozen=True)
class Capillary:
    code: str
    material: str
    formula: str
    density: float  # g/cm³
    dimensions: Tuple[
        float, float, float
    ]  # inner diameter, outer diameter, length (mm)


def catalogue() -> Dict[str, Capillary]:
    """Every capillary in the catalogue, by code"""
    data = tomllib.loads(
        files("i15_1_processing_configuration.resolve")
        .joinpath("capillaries.toml")
        .read_text()
    )
    result = {}
    for code, size in data["sizes"].items():
        family = re.match(r"[a-z]+", code).group(0)
        material = data[family]
        result[code] = Capillary(
            code=code,
            material=material["material"],
            formula=material["formula"],
            density=float(material["density"]),
            dimensions=tuple(float(x) for x in size),
        )
    return result
