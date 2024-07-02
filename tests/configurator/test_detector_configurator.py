from vaxadium.configurator.detector import DetectorConfigurator


def test_detector_configurator_keys():
    d = DetectorConfigurator()
    desired_keys = {
        "poni_filepath",
        "distance",
        "distance_units",
        "sensor_material",
        "sensor_density",
        "sensor_density_units",
        "sensor_thickness",
        "sensor_thickness_units",
        "shape",
    }

    assert desired_keys == set(d.dict().keys())


def test_detector_configurator_default_values():
    d = DetectorConfigurator()
    assert d.poni_filepath is None
    assert d.distance is None
    assert d.distance_units == "mm"
    assert d.sensor_material is None
    assert d.sensor_density is None
    assert d.sensor_density_units == "g / cm³"
    assert d.sensor_thickness is None
    assert d.sensor_thickness_units == "mm"
    assert d.shape == "flat"
