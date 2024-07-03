from vaxadium.configurator.dataset import DatasetConfigurator


def test_beam_configurator_keys():
    c = DatasetConfigurator()
    desired_keys = {
        "source_type",
        "path",
        "key",
    }
    assert desired_keys == set(c.model_dump().keys())


def test_beam_configurator_default_values():
    c = DatasetConfigurator()
    assert c.source_type == "hdf5"
    assert c.path is None
    assert c.key is None
