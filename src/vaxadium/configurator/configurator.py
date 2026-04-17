from pathlib import Path
from typing import Optional

import toml
from pydantic import Field

from vaxadium.configurator.base import BaseConfigurator
from vaxadium.configurator.beam import BeamConfigurator
from vaxadium.configurator.component import ComponentConfigurator
from vaxadium.configurator.dataset import DatasetConfigurator
from vaxadium.configurator.detector import DetectorConfigurator
from vaxadium.configurator.settings import SettingsConfigurator


class VxdmConfigurator(BaseConfigurator):
    beam: BeamConfigurator = BeamConfigurator()
    detector: DetectorConfigurator = DetectorConfigurator()
    settings: SettingsConfigurator = SettingsConfigurator()
    background: Optional[DatasetConfigurator] = Field(
        description="The background dataset",
        default=None,
    )
    sample: ComponentConfigurator = ComponentConfigurator()
    containers: list[ComponentConfigurator] = Field(
        description="a list of containers from innermost to outermost (probably)",
        default_factory=list,
    )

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
