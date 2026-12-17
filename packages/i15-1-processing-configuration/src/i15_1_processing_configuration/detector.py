from pathlib import Path
from typing import Optional

from pydantic import Field, PositiveFloat

from i15_1_processing_configuration.base import (
    BaseConfigurator,
    DensityUnit,
    EnergyUnit,
    LengthUnit,
)
from i15_1_processing_configuration.dataset import DatasetConfigurator


class DetectorConfigurator(BaseConfigurator):
    poni_filepath: Optional[Path] = Field(
        description="The path to the poni file",
        default=None,
        examples=["/path/to/calibration.poni"],
    )
    mask: Optional[DatasetConfigurator] = Field(
        description=(
            "Where to find the pixel mask for this detector, if there is one."
            " Non-zero pixels are masked. The key defaults to /entry/mask/mask"
        ),
        default=None,
        examples=[
            DatasetConfigurator(path="/path/to/mask.nxs", key="/entry/mask/mask")
        ],
    )
    distance: Optional[PositiveFloat] = Field(
        description="The sample to detector distance",
        default=None,
        examples=[250, 1000],
    )
    distance_units: LengthUnit = Field(
        description="The units the distance are measured in",
        default="mm",
        examples=["mm", "m"],
    )
    sensor_material: Optional[str] = Field(
        description="The chemical formula of the sensor",
        default=None,
        examples=["CdTe", "Si"],
    )
    sensor_density: Optional[PositiveFloat] = Field(
        description="The density of the sensor", default=None, examples=[5.85, 2.33]
    )
    sensor_density_units: DensityUnit = Field(
        description="The units the density is measured in",
        default="g / cm³",
        examples=["g / cm³"],
    )
    sensor_thickness: Optional[PositiveFloat] = Field(
        description="The thickness of the sensor", default=None, examples=[0.5]
    )
    sensor_thickness_units: LengthUnit = Field(
        description="The units of the thickness", default="mm", examples=["mm", "um"]
    )
    sensor_threshold: Optional[PositiveFloat] = Field(
        description=(
            "The detector's lower energy threshold: photons below it are not"
            " counted (an EIGER usually sets half the beam energy)"
        ),
        default=None,
        examples=[38.35],
    )
    sensor_threshold_units: EnergyUnit = Field(
        description="The units of the threshold", default="keV", examples=["keV"]
    )
