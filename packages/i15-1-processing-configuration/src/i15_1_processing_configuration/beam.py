from typing import Annotated, Optional

from pydantic import Field, PositiveFloat, field_validator

from i15_1_processing_configuration.base import BaseConfigurator, EnergyUnit, LengthUnit


class BeamConfigurator(BaseConfigurator):
    direction: Optional[Annotated[list[float], Field(min_length=3, max_length=3)]] = (
        Field(
            description=(
                "The direction of the beam in the laboratory coordinate system"
            ),
            default=None,
            examples=[(0, 0, 1), (-1, 0, 0)],
        )
    )
    energy: Optional[PositiveFloat] = Field(
        description="the energy of the beam", default=None, examples=[76.69, 65, 40]
    )
    energy_units: EnergyUnit = Field(
        description="The units of energy", default="keV", examples=["keV"]
    )
    size: Optional[
        Annotated[list[PositiveFloat], Field(min_length=2, max_length=2)]
    ] = Field(
        description="The x,y size of the beam",
        default=None,
        examples=[(0.7, 0.1), (0.01, 0.01)],
    )
    size_units: LengthUnit = Field(
        description="The units of the beam size", default="mm", examples=["mm", "um"]
    )
    elliptical: bool = Field(
        description=("Whether the beam is elliptical (as opposed to rectangular)"),
        default=False,
        examples=[False, True],
    )
    normalisation: PositiveFloat = Field(
        description=(
            "a normalisation factor for this beam. Useful for when different"
            " data collections used different beam intensities but"
            " no monitor is available."
        ),
        default=1.0,
        examples=[1.0, 0.000001],
    )
    polarization: float = Field(
        description=(
            "The degree of linear polarization f of the beam (pyFAI's"
            " polarisation factor), horizontal. 1.0 is wholly polarized, 0 is"
            " unpolarised. An instrument property: the same f is used for the"
            " data, the simulation and the processing"
        ),
        default=0.95,
        ge=0.0,
        le=1.0,
        examples=[0.95, 0.0],
    )

    @field_validator("direction")
    @classmethod
    def _direction_is_not_zero(cls, v):
        if v is not None and not any(v):
            raise ValueError("beam direction cannot be the zero vector")
        return v
