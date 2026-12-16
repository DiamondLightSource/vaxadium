from i15_1_processing_configuration.component import ComponentConfigurator
from i15_1_processing_configuration.dataset import DatasetConfigurator


def test_component_configurator_keys():
    c = ComponentConfigurator()
    desired_keys = {
        "name",
        "description",
        "formula",
        "density",
        "density_units",
        "volume_fraction",
        "dimensions",
        "dimensions_units",
        "shape",
        "beam",
        "detector",
        "dataset",
        "simulation",
    }

    assert desired_keys == set(c.model_dump().keys())


def test_component_configurator_default_values():
    c = ComponentConfigurator()
    assert c.name is None
    assert c.description is None
    assert c.formula is None
    assert c.density is None
    assert c.density_units == "g / cm³"
    assert c.volume_fraction is None
    assert c.dimensions is None
    assert c.dimensions_units == "mm"
    assert c.shape is None
    assert c.beam is None
    assert c.detector is None
    assert c.dataset == DatasetConfigurator()
    assert c.simulation == DatasetConfigurator()
