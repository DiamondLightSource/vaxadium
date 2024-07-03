from pydantic import BaseModel

from vaxadium.configurator.beam import BeamConfigurator
from vaxadium.configurator.detector import DetectorConfigurator


class VxdmConfigurator(BaseModel, validate_assignment=True):
    beam: BeamConfigurator = BeamConfigurator()
    detector: DetectorConfigurator = DetectorConfigurator()
