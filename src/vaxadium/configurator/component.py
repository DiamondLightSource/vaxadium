from typing import Annotated, Optional

from pydantic import BaseModel, Field

from vaxadium.configurator.beam import BeamConfigurator
from vaxadium.configurator.dataset import DatasetConfigurator
from vaxadium.configurator.detector import DetectorConfigurator


class ComponentConfigurator(BaseModel, validate_assignment=True):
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
    density: Optional[float] = Field(
        description="The crystallographic density of this material",
        default=None,
        examples=[3.14, 19.34, 1.04],
    )
    density_units: Optional[str] = Field(
        description="The units of the density", default="g / cm³", examples=["g / cm³"]
    )
    volume_fraction: Optional[float] = Field(
        description=(
            "The volume fraction of this material, i.e. how well packed"
            " it is. A liquid is 1, a very fluffy powder might be as low as 0.1"
        ),
        default=None,
        examples=[1.0, 0.4],
    )
    dimensions: Optional[Annotated[list[float], Field(min_length=3, max_length=3)]] = (
        Field(
            description=(
                "The dimensions of this component. For cylinders this is"
                " [inner diameter, outer diameter, length]; for plates"
                " it's [x,y,z] in the lab coordinate system"
            ),
            default=None,
            examples=[(0.78, 1.0, 40.0)],
        )
    )
    dimensions_units: Optional[str] = Field(
        description="The units of the dimensions", default=None, examples=["mm"]
    )
    shape: Optional[str] = Field(
        description='The shape, one of "cylinder" or "plate"',
        default=None,
        examples=["flat", "cylinder"],
    )
    beam: Optional[BeamConfigurator] = Field(
        description=(
            "The beam specifications for this component if they"
            " differ from the top level beam"
        ),
        default=None,
        examples=["BeamConfigurator(energy=65.3)"],
    )
    detector: Optional[DetectorConfigurator] = Field(
        description=(
            "The detector specifications for this component if"
            " they differ from the top level detector"
        ),
        default=None,
        examples=["detector things"],
    )
    dataset: Optional[DatasetConfigurator] = Field(
        description="Where the experimental data is going to come from",
        default_factory=DatasetConfigurator,
        examples=["some words here"],
    )
    simulation: Optional[DatasetConfigurator] = Field(
        description="Where the simulation data is going to come from",
        default=None,
        examples=["/path/to/simulation.nxs"],
    )
