from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field


class DetectorConfigurator(BaseModel, validate_assignment=True):
    poni_filepath: Optional[Path] = Field(
        description="The path to the poni file", default=None
    )
    distance: Optional[float] = Field(
        description="The sample to detector distance", default=None
    )
    distance_units: Optional[str] = Field(
        description="The units the distance are measured in", default="mm"
    )
    sensor_material: Optional[str] = Field(
        description="The chemical formula of the sensor", default=None
    )
    sensor_density: Optional[float] = Field(
        description="The density of the sensor", default=None
    )
    sensor_density_units: Optional[str] = Field(
        description="The units the density is measured in", default="g / cm³"
    )
    sensor_thickness: Optional[float] = Field(
        description="The thickness of the sensor", default=None
    )
    sensor_thickness_units: Optional[str] = Field(
        description="The units of the thickness", default="mm"
    )
    shape: Optional[str] = Field(
        description="The shape of the detector", default="flat"
    )
