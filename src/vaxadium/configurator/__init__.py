from vaxadium.configurator.beam import BeamConfigurator
from vaxadium.configurator.component import ComponentConfigurator
from vaxadium.configurator.configurator import VxdmConfigurator
from vaxadium.configurator.dataset import DatasetConfigurator
from vaxadium.configurator.detector import DetectorConfigurator
from vaxadium.configurator.settings import SettingsConfigurator

__all__ = [
    "BeamConfigurator",
    "ComponentConfigurator",
    "DatasetConfigurator",
    "DetectorConfigurator",
    "SettingsConfigurator",
    "VxdmConfigurator",
]

example_config = VxdmConfigurator.from_examples()
beam = BeamConfigurator.from_examples()
sample = ComponentConfigurator.from_examples()
container = ComponentConfigurator.from_examples()
dataset = DatasetConfigurator.from_examples()

example_config.beam = beam
sample.dataset = dataset
sample.simulation = dataset
container.dataset = dataset
container.simulation = dataset

detector = DetectorConfigurator.from_examples()

example_config.sample = sample
example_config.containers = [container]
example_config.background = dataset
example_config.detector = detector
