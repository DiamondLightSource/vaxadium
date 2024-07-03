from typing import Optional

from pydantic import BaseModel, Field, conlist

from vaxadium.configurator.beam import BeamConfigurator
from vaxadium.configurator.component import ComponentConfigurator
from vaxadium.configurator.detector import DetectorConfigurator
from vaxadium.configurator.settings import SettingsConfigurator


class VxdmConfigurator(BaseModel, validate_assignment=True):
    beam: BeamConfigurator = BeamConfigurator()
    detector: DetectorConfigurator = DetectorConfigurator()
    settings: SettingsConfigurator = SettingsConfigurator()
    sample: ComponentConfigurator = ComponentConfigurator()
    containers: Optional[conlist(ComponentConfigurator)] = Field(
        description="a list of containers from innermost to outermost (probably)",
        default_factory=list,
    )
