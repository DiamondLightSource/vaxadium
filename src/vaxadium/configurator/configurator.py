from pydantic import BaseModel

from vaxadium.configurator.beam import BeamConfigurator
from vaxadium.configurator.detector import DetectorConfigurator
from vaxadium.configurator.settings import SettingsConfigurator


class VxdmConfigurator(BaseModel, validate_assignment=True):
    beam: BeamConfigurator = BeamConfigurator()
    detector: DetectorConfigurator = DetectorConfigurator()
    settings: SettingsConfigurator = SettingsConfigurator()
