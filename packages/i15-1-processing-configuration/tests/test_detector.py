import pytest
from pydantic import ValidationError

from i15_1_processing_configuration.detector import DetectorConfigurator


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
        "sensor_threshold",
        "sensor_threshold_units",
        "response",
        "pixel_size",
        "pixel_size_units",
        "charge_cloud",
        "charge_cloud_units",
        "threshold_noise",
        "threshold_noise_units",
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
    assert c.response == "counting"
    assert (c.pixel_size, c.pixel_size_units) == (75.0, "um")
    assert (c.charge_cloud, c.charge_cloud_units) == (10.0, "um")
    assert (c.threshold_noise, c.threshold_noise_units) == (1.0, "keV")


def test_detector_response_is_counting_or_absorption():
    assert DetectorConfigurator(response="absorption").response == "absorption"
    with pytest.raises(ValidationError):
        DetectorConfigurator(response="other")


def test_detector_has_no_shape_option():
    """The arc (cylindrical) detector was removed; only flat panels exist."""
    with pytest.raises(ValidationError):
        DetectorConfigurator(shape="flat")
