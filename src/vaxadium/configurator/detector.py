from pathlib import Path
from typing import Optional

from pydantic import Field

from vaxadium.configurator.base import BaseConfigurator


class DetectorConfigurator(BaseConfigurator):
    poni_filepath: Optional[Path] = Field(
        description="The path to the poni file",
        default=None,
        examples=["/path/to/calibration.poni"],
    )
    distance: Optional[float] = Field(
        description="The sample to detector distance",
        default=None,
        examples=[250, 1000],
    )
    distance_units: Optional[str] = Field(
        description="The units the distance are measured in",
        default="mm",
        examples=["mm", "yards"],
    )
    sensor_material: Optional[str] = Field(
        description="The chemical formula of the sensor",
        default=None,
        examples=["CdTe", "Si"],
    )
    sensor_density: Optional[float] = Field(
        description="The density of the sensor", default=None, examples=[5.4, 1.0]
    )
    sensor_density_units: Optional[str] = Field(
        description="The units the density is measured in",
        default="g / cm³",
        examples=["g / cm³"],
    )
    sensor_thickness: Optional[float] = Field(
        description="The thickness of the sensor", default=None, examples=[0.5]
    )
    sensor_thickness_units: Optional[str] = Field(
        description="The units of the thickness", default="mm", examples=["mm", "um"]
    )
    shape: Optional[str] = Field(
        description="The shape of the detector",
        default="flat",
        examples=["flat", "arc"],
    )
