from pathlib import Path
from typing import Literal, Optional

from pydantic import Field, NonNegativeFloat, PositiveFloat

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
    response: Literal["counting", "absorption"] = Field(
        description=(
            "How the detector's counting of a photon depends on its energy."
            " counting: a photon-counting pixel model (fluorescence escape and"
            " charge sharing near the threshold; needs sensor_threshold)."
            " absorption: every photon stopped in the sensor above the threshold"
            " is counted (vaxadium's v1)"
        ),
        default="counting",
        examples=["counting", "absorption"],
    )
    pixel_size: PositiveFloat = Field(
        description="The pixel pitch, for the counting response",
        default=75.0,
        examples=[75.0, 55.0],
    )
    pixel_size_units: LengthUnit = Field(
        description="The units of the pixel pitch", default="um", examples=["um"]
    )
    charge_cloud: NonNegativeFloat = Field(
        description=(
            "The Gaussian width (σ) of the charge cloud a photon makes in the"
            " sensor, electron ranges included, for the counting response. The"
            " default, 8 µm, reproduces DECTRIS's quantum efficiency of the"
            " EIGER2 CdTe (750 µm, threshold at half the energy; Donath et al.,"
            " J. Synchrotron Rad. 30, 723 (2023), Fig. 3) to about 1% from 40 to"
            " 100 keV. Not yet measured at I15-1"
        ),
        default=8.0,
        examples=[8.0],
    )
    charge_cloud_units: LengthUnit = Field(
        description="The units of the charge cloud width",
        default="um",
        examples=["um"],
    )
    threshold_noise: NonNegativeFloat = Field(
        description=(
            "The rms spread of the threshold (noise and pixel-to-pixel"
            " dispersion), for the counting response"
        ),
        default=1.0,
        examples=[1.0],
    )
    threshold_noise_units: EnergyUnit = Field(
        description="The units of the threshold noise", default="keV", examples=["keV"]
    )
