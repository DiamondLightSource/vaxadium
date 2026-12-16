import pytest

import vaxadium.configurator

c = [
    x
    for x in dir(vaxadium.configurator)
    if not x.startswith("_") and not x.islower() and x != "VxdmConfigurator"
]


@pytest.mark.parametrize("conf", c)
def test_there_are_examples(conf):
    x = getattr(vaxadium.configurator, conf)
    for k, v in x.model_fields.items():
        assert v.examples is not None


@pytest.mark.parametrize("conf", c + ["VxdmConfigurator"])
def test_from_examples_builds_a_valid_model(conf):
    model = getattr(vaxadium.configurator, conf)
    built = model.from_examples()
    assert isinstance(built, model)
    # every example that is valid on its own is used
    for name, field in model.model_fields.items():
        if field.examples and name in built.model_fields_set:
            assert (
                getattr(built, name)
                == model.model_validate({name: field.examples[0]}).__dict__[name]
            )
