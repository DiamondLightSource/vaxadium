from typing import Optional

from pydantic import Field

from vaxadium.configurator.base import BaseConfigurator


class SettingsConfigurator(BaseConfigurator):
    qmax_inst: float = Field(
        description="Initial maxiumum value of Q used for normalisation",
        default=30.0,
        examples=[30.0, 12.5],
    )
    rmin: float = Field(
        description=(
            "The r value (in Ångstroms) below which"
            " top hat filtering will be applied"
        ),
        default=1.0,
        examples=[1.0, 0.6],
    )
    qstep: float = Field(
        description="The Q step size", default=0.02, examples=[0.02, 0.01]
    )
    qmin: float = Field(
        description="The minimum Q value to use", default=0.0, examples=[0.0]
    )
    qmax: float = Field(
        description="The maximum Q value to use in the FT",
        default=25.0,
        examples=[25.0],
    )
    gain: float = Field(
        description="The scale factor for this experiment", default=1.0, examples=[1.0]
    )
    gain_result: Optional[float] = Field(description="", default=None, examples=[-1])
    iterations: int = Field(
        description="The number of iterations to use in refining the gain",
        default=10,
        examples=[10, 100],
    )
    lorch_width: float = Field(
        description="The width of the Lorch function in Ångstroms",
        default=0.001,
        examples=[0.001, 0.08],
    )
    tophat_width: float = Field(
        description="The width of the tophat in inverse Ångstroms",
        default=4.0,
        examples=[4.0, 3.0],
    )
    rmin_ft: float = Field(
        description="The minimum r (in Ångstroms) to calculate the PDF to",
        default=0.025,
        examples=[0.025],
    )
    rmax: float = Field(
        description="The maximum r (in Ångstroms) to calculate the PDF to",
        default=25.0,
        examples=[25.0, 50.0],
    )
    rstep: float = Field(description="The r step size", default=0.025, examples=[0.025])
    form_factor_normalisation: str = Field(
        description=(
            "Whether to use the squared sum of the form factors [square_of_sums]"
            " or the sum of the squared form factors [sum_of_squares]"
            " for the normalisation"
        ),
        default="sum_of_squares",
        examples=["sum_of_squares"],
    )
