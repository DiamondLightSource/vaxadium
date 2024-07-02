from pytest import approx

from vaxadium.configurator.beam import BeamConfigurator


def test_beam_configurator_keys():
    b = BeamConfigurator()
    desired_keys = {
        "direction",
        "energy",
        "energy_units",
        "size",
        "size_units",
        "elliptical",
        "normalisation",
    }

    assert desired_keys == set(b.dict().keys())


def test_beam_configurator_default_values():
    b = BeamConfigurator()
    assert b.direction is None
    assert b.energy is None
    assert b.energy_units == "keV"
    assert b.size is None
    assert b.size_units == "mm"
    assert b.elliptical is False
    assert b.normalisation == approx(1.0)
