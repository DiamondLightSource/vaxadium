"""Configuration shared by the I15-1 total scattering processing backends.

:class:`ExperimentConfiguration` describes what was measured (beam, detector,
sample, containers, background). It is read and written as a documented TOML
file, with a JSON schema that editors can use for completion and validation.
Processing backends (e.g. vaxadium) add their own settings on top.
"""

from i15_1_processing_configuration.base import (
    BaseConfigurator,
    DensityUnit,
    EnergyUnit,
    LengthUnit,
    merge_override,
)
from i15_1_processing_configuration.beam import BeamConfigurator
from i15_1_processing_configuration.component import ComponentConfigurator
from i15_1_processing_configuration.container_point import ContainerPointConfigurator
from i15_1_processing_configuration.dataset import DatasetConfigurator
from i15_1_processing_configuration.detector import DetectorConfigurator
from i15_1_processing_configuration.experiment import ExperimentConfiguration

__all__ = [
    "BaseConfigurator",
    "BeamConfigurator",
    "ComponentConfigurator",
    "DatasetConfigurator",
    "DensityUnit",
    "DetectorConfigurator",
    "EnergyUnit",
    "ExperimentConfiguration",
    "LengthUnit",
    "ContainerPointConfigurator",
    "merge_override",
]
