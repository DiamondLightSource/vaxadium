from typing import Optional

from pydantic import BaseModel, Field, conlist


class BeamConfigurator(BaseModel, validate_assignment=True):
    direction: Optional[conlist(float, min_length=3, max_length=3)] = Field(
        description=("The direction of the beam in the laboratory coordinate system"),
        default=None,
    )
    energy: Optional[float] = Field(description="the energy of the beam", default=None)
    energy_units: str = Field(
        description="The units of energy",
        default="keV",
    )
    size: Optional[conlist(float, min_length=2, max_length=2)] = Field(
        description="The x,y size of the beam", default=None
    )
    size_units: str = Field(
        description="The units of the beam size",
        default="mm",
    )
    elliptical: bool = Field(
        description=("Whether the beam is elliptical (as opposed to rectangular)"),
        default=False,
    )
    normalisation: Optional[float] = Field(
        description=(
            "a normalisation factor for this beam. Useful for when different"
            " data collections used different beam intensities but"
            " no monitor is available."
        ),
        default=1.0,
    )
