from i15_1_processing_configuration.dataset import DatasetConfigurator


def test_dataset_configurator_keys():
    c = DatasetConfigurator()
    desired_keys = {
        "source_type",
        "path",
        "key",
        "axes",
        "unique_keys",
    }
    assert desired_keys == set(c.model_dump().keys())


def test_dataset_configurator_default_values():
    c = DatasetConfigurator()
    assert c.source_type == "hdf5"
    assert c.path is None
    assert c.key is None
    assert c.axes == []
    assert c.unique_keys is None
