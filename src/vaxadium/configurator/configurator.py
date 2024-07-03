from pydantic import BaseModel

from vaxadium.configurator import BeamConfigurator, DetectorConfigurator


class VxdmConfigurator(BaseModel, validate_assignment=True):
    beam: BeamConfigurator = BeamConfigurator()
    detector: DetectorConfigurator = DetectorConfigurator()
