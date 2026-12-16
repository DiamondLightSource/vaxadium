from typing import Annotated, Literal, Optional

from pydantic import Field, NonNegativeFloat, PositiveFloat, model_validator

from i15_1_processing_configuration.base import (
    BaseConfigurator,
    DensityUnit,
    LengthUnit,
)
from i15_1_processing_configuration.beam import BeamConfigurator
from i15_1_processing_configuration.dataset import DatasetConfigurator
from i15_1_processing_configuration.detector import DetectorConfigurator


class ComponentConfigurator(BaseConfigurator):
    name: Optional[str] = Field(
        description="The name of this sample, used for labelling",
        default=None,
        examples=["my_sample", "silica capillary"],
    )
    description: Optional[str] = Field(
        description="A more in depth description of this component",
        default=None,
        examples=["some longer description of this component"],
    )
    formula: Optional[str] = Field(
        description="The chemical formula of this material",
        default=None,
        examples=["PbTiO3", "C8H10N4O2", "Cu(NO3)2"],
    )
    density: Optional[PositiveFloat] = Field(
        description="The crystallographic density of this material",
        default=None,
        examples=[3.14, 19.34, 1.04],
    )
    density_units: DensityUnit = Field(
        description="The units of the density", default="g / cm³", examples=["g / cm³"]
    )
    volume_fraction: Optional[float] = Field(
        description=(
            "The volume fraction of this material, i.e. how well packed"
            " it is. A liquid is 1, a very fluffy powder might be as low as 0.1"
        ),
        default=None,
        gt=0.0,
        le=1.0,
        examples=[1.0, 0.4],
    )
    dimensions: Optional[
        Annotated[list[NonNegativeFloat], Field(min_length=3, max_length=3)]
    ] = Field(
        description=(
            "The dimensions of this component. For cylinders this is"
            " [inner diameter, outer diameter, length]; for plates"
            " it's [x,y,z] in the lab coordinate system"
        ),
        default=None,
        examples=[(0.78, 1.0, 40.0)],
    )
    dimensions_units: LengthUnit = Field(
        description="The units of the dimensions", default="mm", examples=["mm"]
    )
    shape: Optional[Literal["cylinder", "plate"]] = Field(
        description='The shape, one of "cylinder" or "plate"',
        default=None,
        examples=["cylinder", "plate"],
    )
    beam: Optional[BeamConfigurator] = Field(
        description=(
            "Overrides to the top level beam for this component. Only the"
            " fields given here are overridden; everything else is inherited."
            " Leave unset to use the top level beam as is."
        ),
        default=None,
        examples=[BeamConfigurator(energy=65.3)],
    )
    detector: Optional[DetectorConfigurator] = Field(
        description=(
            "Overrides to the top level detector for this component. Only the"
            " fields given here are overridden; everything else is inherited."
            " Leave unset to use the top level detector as is."
        ),
        default=None,
        examples=[DetectorConfigurator(distance=1000)],
    )
    dataset: DatasetConfigurator = Field(
        description="Where the measured data for this component comes from",
        default_factory=DatasetConfigurator,
        examples=[DatasetConfigurator(path="/path/to/data.nxs", key="/entry/data")],
    )
    simulation: DatasetConfigurator = Field(
        description="Where the simulation (from g4diffsim) of this component is",
        default_factory=DatasetConfigurator,
        examples=[DatasetConfigurator(path="/path/to/simulation.nxs")],
    )

    @model_validator(mode="after")
    def _check_dimensions_for_shape(self):
        if self.dimensions is None:
            return self
        if self.shape == "cylinder":
            inner, outer, length = self.dimensions
            if not inner < outer:
                raise ValueError(
                    "cylinder inner diameter must be less than outer diameter"
                )
            if length <= 0:
                raise ValueError("cylinder length must be positive")
        elif self.shape == "plate" and not all(self.dimensions):
            raise ValueError("plate dimensions must all be positive")
        return self
