from pytest import approx

from vaxadium.configurator import (
    BeamConfigurator,
    ComponentConfigurator,
    DatasetConfigurator,
    DetectorConfigurator,
    OutputConfigurator,
    SettingsConfigurator,
    VxdmConfigurator,
)


def test_vxdm_configurator_keys():
    c = VxdmConfigurator()
    desired_keys = {
        "beam",
        "detector",
        "settings",
        "simulation",
        "sample",
        "containers",
        "background",
        "container_points",
        "provenance",
        "output",
        "experiment_file",
    }
    assert desired_keys == set(c.model_dump().keys())


def test_vxdm_configurator_default_values():
    c = VxdmConfigurator()
    assert c.beam == BeamConfigurator()
    assert c.detector == DetectorConfigurator()
    assert c.settings == SettingsConfigurator()
    assert c.sample == ComponentConfigurator()
    assert c.containers == []
    assert c.background == DatasetConfigurator()
    assert c.output == OutputConfigurator()


def test_vxdm_configurator_has_descriptions():
    for name, field in VxdmConfigurator.model_fields.items():
        assert field.description, name


def test_components_is_sample_then_containers():
    sample = ComponentConfigurator(name="sample")
    caps = [ComponentConfigurator(name="inner"), ComponentConfigurator(name="outer")]
    c = VxdmConfigurator(sample=sample, containers=caps)
    assert [x.name for x in c.components] == ["sample", "inner", "outer"]


def test_component_without_overrides_inherits_top_level():
    c = VxdmConfigurator(
        beam=BeamConfigurator(energy=76.69, polarization=0.95),
        detector=DetectorConfigurator(distance=250),
    )
    assert c.beam_for(c.sample) == c.beam
    assert c.detector_for(c.sample) == c.detector
    # it's a copy, not the same object
    assert c.beam_for(c.sample) is not c.beam


def test_component_override_only_replaces_fields_that_were_set():
    c = VxdmConfigurator(
        beam=BeamConfigurator(energy=76.69, polarization=0.95, size=(0.7, 0.1)),
        sample=ComponentConfigurator(beam=BeamConfigurator(energy=65.0)),
    )
    beam = c.beam_for(c.sample)
    assert beam.energy == approx(65.0)
    # not reset to the BeamConfigurator default of 0.9
    assert beam.polarization == approx(0.95)
    assert beam.size == approx([0.7, 0.1])


def test_override_without_units_inherits_top_level_units():
    c = VxdmConfigurator(
        detector=DetectorConfigurator(distance=1.0, distance_units="m"),
        sample=ComponentConfigurator(detector=DetectorConfigurator(distance=0.5)),
    )
    d = c.detector_for(c.sample)
    assert d.distance == approx(0.5)
    assert d.distance_units == "m"


def test_overrides_read_from_a_dict_only_count_given_keys():
    c = VxdmConfigurator.model_validate(
        {
            "beam": {"energy": 76.69, "polarization": 0.5},
            "containers": [{"name": "capillary", "beam": {"energy": 40}}],
        }
    )
    beam = c.beam_for(c.containers[0])
    assert beam.energy == approx(40)
    assert beam.polarization == approx(0.5)


def test_overrides_do_not_modify_the_top_level():
    c = VxdmConfigurator(
        beam=BeamConfigurator(energy=76.69),
        sample=ComponentConfigurator(beam=BeamConfigurator(energy=65.0)),
    )
    c.beam_for(c.sample)
    assert c.beam.energy == approx(76.69)
