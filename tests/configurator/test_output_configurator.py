from vaxadium.configurator.output import OutputConfigurator


def test_output_configurator_keys():
    c = OutputConfigurator()
    assert {"filepath", "diagnostics_filepath"} == set(c.model_dump().keys())


def test_output_configurator_default_values():
    c = OutputConfigurator()
    assert c.filepath is None
    assert c.diagnostics_filepath is None
