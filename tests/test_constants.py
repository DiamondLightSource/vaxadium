import pytest

from vaxadium.constants import PHYSICAL


def test_electron_radius():
    assert PHYSICAL.ELECTRON_RADIUS.to("m").magnitude == pytest.approx(2.8179403227e-15)


def test_speed_of_light():
    assert PHYSICAL.SPEED_OF_LIGHT.to("m/s").magnitude == pytest.approx(299792458)


def test_planck():
    assert PHYSICAL.PLANCK_CONSTANT.to("m**2 kg / s").magnitude == pytest.approx(
        6.62607004e-34
    )


def test_avagadro():
    assert PHYSICAL.AVAGADRO.magnitude == pytest.approx(6.02214076e23)
