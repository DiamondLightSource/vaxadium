from typing import Annotated, Optional

from pydantic import BaseModel, Field


class BeamConfigurator(BaseModel, validate_assignment=True):
    direction: Optional[Annotated[list[float], Field(min_length=3, max_length=3)]] = (
        Field(
            description=(
                "The direction of the beam in the laboratory coordinate system"
            ),
            default=None,
            examples=[(0, 0, 1), (-1, 0, 0)],
        )
    )
    energy: Optional[float] = Field(
        description="the energy of the beam", default=None, examples=[76.69, 65, 40]
    )
    energy_units: str = Field(
        description="The units of energy", default="keV", examples=["keV"]
    )
    size: Optional[Annotated[list[float], Field(min_length=2, max_length=2)]] = Field(
        description="The x,y size of the beam",
        default=None,
        examples=[(0.7, 0.1), (0.01, 0.01)],
    )
    size_units: str = Field(
        description="The units of the beam size", default="mm", examples=["mm", "yards"]
    )
    elliptical: bool = Field(
        description=("Whether the beam is elliptical (as opposed to rectangular)"),
        default=False,
        examples=[False, True],
    )
    normalisation: Optional[float] = Field(
        description=(
            "a normalisation factor for this beam. Useful for when different"
            " data collections used different beam intensities but"
            " no monitor is available."
        ),
        default=1.0,
        examples=[1.0, 0.000001],
    )
    polarization: Optional[float] = Field(
        description=(
            "The degree of polarization of the beam."
            " A polarization of 1.0 is wholly polarized, 0 is unpolarised"
        ),
        default=0.9,
        examples=[0.9, 0.0],
    )
