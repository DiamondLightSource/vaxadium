from typing import Literal, Optional

from pydantic import (
    Field,
    NonNegativeFloat,
    PositiveFloat,
    PositiveInt,
    model_validator,
)

from vaxadium.configurator.base import BaseConfigurator


class SettingsConfigurator(BaseConfigurator):
    qmax_inst: PositiveFloat = Field(
        description="Initial maxiumum value of Q used for normalisation",
        default=30.0,
        examples=[30.0, 12.5],
    )
    rmin: NonNegativeFloat = Field(
        description=(
            "The r value (in Ångstroms) below which"
            " top hat filtering will be applied"
        ),
        default=1.0,
        examples=[1.0, 0.6],
    )
    qstep: PositiveFloat = Field(
        description="The Q step size", default=0.02, examples=[0.02, 0.01]
    )
    qmin: NonNegativeFloat = Field(
        description="The minimum Q value to use", default=0.0, examples=[0.0]
    )
    qmax: PositiveFloat = Field(
        description="The maximum Q value to use in the FT",
        default=25.0,
        examples=[25.0],
    )
    gain: PositiveFloat = Field(
        description="The scale factor for this experiment", default=1.0, examples=[1.0]
    )
    gain_result: Optional[float] = Field(description="", default=None, examples=[-1])
    iterations: PositiveInt = Field(
        description="The number of iterations to use in refining the gain",
        default=10,
        examples=[10, 100],
    )
    lorch_width: PositiveFloat = Field(
        description="The width of the Lorch function in Ångstroms",
        default=0.001,
        examples=[0.001, 0.08],
    )
    tophat_width: PositiveFloat = Field(
        description="The width of the tophat in inverse Ångstroms",
        default=4.0,
        examples=[4.0, 3.0],
    )
    rmin_ft: NonNegativeFloat = Field(
        description="The minimum r (in Ångstroms) to calculate the PDF to",
        default=0.025,
        examples=[0.025],
    )
    rmax: PositiveFloat = Field(
        description="The maximum r (in Ångstroms) to calculate the PDF to",
        default=25.0,
        examples=[25.0, 50.0],
    )
    rstep: PositiveFloat = Field(
        description="The r step size", default=0.025, examples=[0.025]
    )
    form_factor_normalisation: Literal["sum_of_squares", "square_of_sums"] = Field(
        description=(
            "Whether to use the squared sum of the form factors [square_of_sums]"
            " or the sum of the squared form factors [sum_of_squares]"
            " for the normalisation"
        ),
        default="sum_of_squares",
        examples=["sum_of_squares", "square_of_sums"],
    )
    transmission_map_pixels: PositiveInt = Field(
        description=(
            "The number of detector pixels (per axis) used when calculating"
            " transmission maps"
        ),
        default=20,
        examples=[20, 50],
    )
    transmission_map_voxels: PositiveInt = Field(
        description=(
            "The number of sample voxels (per axis) used when calculating"
            " transmission maps"
        ),
        default=64,
        examples=[64, 128],
    )

    @model_validator(mode="after")
    def _check_ranges(self):
        if not self.qmin < self.qmax:
            raise ValueError(
                f"qmin ({self.qmin}) must be less than qmax ({self.qmax})."
                f" {_ORDER_ADVICE.format(low='qmin', high='qmax')}"
            )
        if not self.qmax <= self.qmax_inst:
            raise ValueError(
                f"qmax ({self.qmax}) cannot exceed qmax_inst ({self.qmax_inst})."
                f" {_ORDER_ADVICE.format(low='qmax', high='qmax_inst')}"
            )
        if not self.rmin_ft < self.rmax:
            raise ValueError(
                f"rmin_ft ({self.rmin_ft}) must be less than rmax ({self.rmax})."
                f" {_ORDER_ADVICE.format(low='rmin_ft', high='rmax')}"
            )
        return self


_ORDER_ADVICE = (
    "To raise both, set {high} first; to lower both, set {low} first;"
    " or change them together with update({low}=..., {high}=...)."
)
