from typing import Optional

from pydantic import Field

from i15_1_processing_configuration.base import BaseConfigurator


class ContainerPointConfigurator(BaseConfigurator):
    """Which container data point is subtracted from one sample data point.

    In a temperature series each sample point gets the
    empty-container point nearest in measured temperature, which may come
    from another scan, or another day. The labels are the entries of the
    sample's and the (innermost) container's datasets.
    """

    sample: str = Field(
        description="The label of the sample data point",
        examples=["point_01_50C"],
    )
    container: str = Field(
        description="The label of the container data point subtracted from it",
        examples=["point_01_50C"],
    )
    sample_temperature: Optional[float] = Field(
        description="The measured temperature of the sample point",
        default=None,
        examples=[50.2],
    )
    container_temperature: Optional[float] = Field(
        description="The measured temperature of the container point",
        default=None,
        examples=[49.8],
    )
    temperature_units: str = Field(
        description="The units of the temperatures", default="degC", examples=["degC"]
    )

    @property
    def temperature_difference(self) -> Optional[float]:
        """Sample minus container temperature, if both are known"""
        if self.sample_temperature is None or self.container_temperature is None:
            return None
        return self.sample_temperature - self.container_temperature
