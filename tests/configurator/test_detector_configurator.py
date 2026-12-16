from vaxadium.configurator.detector import DetectorConfigurator


def test_detector_configurator_keys():
    c = DetectorConfigurator()
    desired_keys = {
        "poni_filepath",
        "mask",
        "distance",
        "distance_units",
        "sensor_material",
        "sensor_density",
        "sensor_density_units",
        "sensor_thickness",
        "sensor_thickness_units",
        "shape",
    }

    assert desired_keys == set(c.model_dump().keys())


def test_detector_configurator_default_values():
    c = DetectorConfigurator()
    assert c.poni_filepath is None
    assert c.mask is None
    assert c.distance is None
    assert c.distance_units == "mm"
    assert c.sensor_material is None
    assert c.sensor_density is None
    assert c.sensor_density_units == "g / cm³"
    assert c.sensor_thickness is None
    assert c.sensor_thickness_units == "mm"
    assert c.shape == "flat"
