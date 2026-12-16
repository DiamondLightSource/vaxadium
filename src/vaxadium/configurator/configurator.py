from pathlib import Path
from typing import List

import toml
from pydantic import Field

from vaxadium.configurator.base import BaseConfigurator, merge_override
from vaxadium.configurator.beam import BeamConfigurator
from vaxadium.configurator.component import ComponentConfigurator
from vaxadium.configurator.dataset import DatasetConfigurator
from vaxadium.configurator.detector import DetectorConfigurator
from vaxadium.configurator.output import OutputConfigurator
from vaxadium.configurator.settings import SettingsConfigurator


class VxdmConfigurator(BaseConfigurator):
    beam: BeamConfigurator = Field(
        description="The beam used for every component unless overridden",
        default_factory=BeamConfigurator,
    )
    detector: DetectorConfigurator = Field(
        description="The detector used for every component unless overridden",
        default_factory=DetectorConfigurator,
    )
    settings: SettingsConfigurator = Field(
        description="Processing settings",
        default_factory=SettingsConfigurator,
    )
    sample: ComponentConfigurator = Field(
        description="The sample",
        default_factory=ComponentConfigurator,
    )
    containers: List[ComponentConfigurator] = Field(
        description="a list of containers from innermost to outermost (probably)",
        default_factory=list,
    )
    background: DatasetConfigurator = Field(
        description="Where the background (empty instrument) data comes from",
        default_factory=DatasetConfigurator,
    )
    output: OutputConfigurator = Field(
        description="Where the results are written",
        default_factory=OutputConfigurator,
    )

    @property
    def components(self) -> List[ComponentConfigurator]:
        """The sample followed by the containers"""
        return [self.sample, *self.containers]

    def beam_for(self, component: ComponentConfigurator) -> BeamConfigurator:
        """The top level beam with any overrides from ``component`` applied"""
        return merge_override(self.beam, component.beam)

    def detector_for(self, component: ComponentConfigurator) -> DetectorConfigurator:
        """The top level detector with any overrides from ``component`` applied"""
        return merge_override(self.detector, component.detector)

    @classmethod
    def from_toml(cls, path):
        path = Path(path)
        with open(path, "r") as f:
            data = toml.load(f)
        return cls.model_validate(data)

    def to_toml(self, path):
        path = Path(path)
        with open(path, "w") as f:
            toml.dump(self.model_dump(mode="json", exclude_none=True), f)
