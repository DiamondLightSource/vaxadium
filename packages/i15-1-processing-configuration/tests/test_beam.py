from pytest import approx

from i15_1_processing_configuration.beam import BeamConfigurator


def test_beam_configurator_keys():
    c = BeamConfigurator()
    desired_keys = {
        "direction",
        "energy",
        "energy_units",
        "size",
        "size_units",
        "elliptical",
        "normalisation",
        "polarization",
    }

    assert desired_keys == set(c.model_dump().keys())


def test_beam_configurator_default_values():
    c = BeamConfigurator()
    assert c.direction is None
    assert c.energy is None
    assert c.energy_units == "keV"
    assert c.size is None
    assert c.size_units == "mm"
    assert c.elliptical is False
    assert c.normalisation == approx(1.0)
