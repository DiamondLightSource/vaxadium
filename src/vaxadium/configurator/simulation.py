from pathlib import Path
from typing import Optional

from pydantic import Field, NonNegativeFloat, PositiveFloat, model_validator

from i15_1_processing_configuration import BaseConfigurator


class SimulationConfigurator(BaseConfigurator):
    """How the g4diffsim scoring shell is binned, for the macros vaxadium writes
    (``vxdm-macros``). Everything else in a macro (materials, geometry, beam,
    polarisation, shell radius) comes from the experiment.

    The binning is free to be generous: photons outside it are counted in the
    simulation's diagnostics, not simulated twice. The fit in 2θ is smooth, so
    coarse bins are enough.

    ``directory`` says where the simulations are, by the same names as the
    macros: ``<label>.nxs`` for ``<label>.mac``.
    """

    directory: Optional[Path] = Field(
        description=(
            "Where the merged g4diffsim simulations are, one per macro written"
            " by vxdm-macros: sample.nxs for sample.mac, container1.nxs for"
            " container1.mac, and so on. Fills in every component's simulation"
            " path that is not given. Relative paths are relative to this file"
        ),
        default=None,
        examples=["simulations"],
    )

    two_theta_min: NonNegativeFloat = Field(
        description="The lowest 2θ scored, in degrees",
        default=0.0,
        examples=[0.0, 2.0],
    )
    two_theta_max: PositiveFloat = Field(
        description=(
            "The highest 2θ scored, in degrees. Data beyond it are left out of"
            " the 1D path"
        ),
        default=150.0,
        le=180.0,
        examples=[150.0, 120.0],
    )
    two_theta_step: PositiveFloat = Field(
        description="The 2θ bin width, in degrees",
        default=1.0,
        examples=[1.0, 0.5],
    )
    phi_max: PositiveFloat = Field(
        description=(
            "The largest φ (angle out of the vertical scattering plane) scored,"
            " in degrees. It must reach the data's wedge, and the data's"
            " phi_max must fall on a bin edge"
        ),
        default=45.0,
        le=90.0,
        examples=[45.0, 15.0],
    )
    phi_step: PositiveFloat = Field(
        description=(
            "The φ bin width, in degrees (the azimuth bin width if not folded)."
            " The data's phi_max must be a multiple of it: the default suits"
            " eiger-correction's ±22.5° wedge"
        ),
        default=2.5,
        examples=[2.5, 7.5],
    )
    fold: bool = Field(
        description=(
            "Fold the four mirror-symmetric quadrants into φ. Turn it off only"
            " to check the symmetry"
        ),
        default=True,
        examples=[True, False],
    )
    energy_step: PositiveFloat = Field(
        description=(
            "The energy bin width, in keV. Bins run from 0 to just above the"
            " beam energy"
        ),
        default=1.0,
        examples=[1.0, 2.0],
    )

    @model_validator(mode="after")
    def _whole_bins(self):
        if not self.two_theta_min < self.two_theta_max:
            raise ValueError(
                f"two_theta_min ({self.two_theta_min}) must be less than"
                f" two_theta_max ({self.two_theta_max})"
            )
        whole_bins("2θ", self.two_theta_max - self.two_theta_min, self.two_theta_step)
        whole_bins("φ", self.phi_max, self.phi_step)
        return self


def whole_bins(name: str, span: float, step: float) -> int:
    """The number of bins of width ``step`` in ``span``, which g4diffsim
    requires to be whole"""
    bins = span / step
    n = round(bins)
    if n < 1 or abs(bins - n) > 1e-6 * bins:
        raise ValueError(
            f"the {name} range ({span:g}) must be a whole number of"
            f" bin widths ({step:g})"
        )
    return n
