import pytest

from vaxadium.configurator.settings import SettingsConfigurator


def test_settings_configurator():
    c = SettingsConfigurator()
    desired_keys = {
        "qmax_inst",
        "rmin",
        "qstep",
        "qmin",
        "qmax",
        "gain",
        "gain_result",
        "iterations",
        "lorch_width",
        "tophat_width",
        "rmin_ft",
        "rmax",
        "rstep",
        "form_factor_normalisation",
        "transmission_map_pixels",
        "transmission_map_voxels",
    }

    assert desired_keys == set(c.model_dump().keys())


def test_settings_configurator_default_values():
    c = SettingsConfigurator()
    assert c.qmax_inst == pytest.approx(30.0)
    assert c.rmin == pytest.approx(1.0)
    assert c.qstep == pytest.approx(0.02)
    assert c.qmin == pytest.approx(0.0)
    assert c.qmax == pytest.approx(25.0)
    assert c.gain == pytest.approx(1.0)
    assert c.gain_result is None
    assert c.iterations == pytest.approx(10)
    assert c.lorch_width == pytest.approx(0.001)
    assert c.tophat_width == pytest.approx(4.0)
    assert c.rmin_ft == pytest.approx(0.025)
    assert c.rmax == pytest.approx(25.0)
    assert c.rstep == pytest.approx(0.025)
    assert c.form_factor_normalisation == "sum_of_squares"
    assert c.transmission_map_pixels == 20
    assert c.transmission_map_voxels == 64
