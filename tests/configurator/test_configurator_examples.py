import pytest
from pydantic import BaseModel

import vaxadium.configurator

# the top level models are made of sub-tables, which have no examples
TOP_LEVEL = ["ExperimentConfiguration", "VxdmConfigurator"]

c = [
    name
    for name in vaxadium.configurator.__all__
    if isinstance(getattr(vaxadium.configurator, name), type)
    and issubclass(getattr(vaxadium.configurator, name), BaseModel)
    and name not in TOP_LEVEL
]


@pytest.mark.parametrize("conf", c)
def test_there_are_examples(conf):
    x = getattr(vaxadium.configurator, conf)
    for k, v in x.model_fields.items():
        assert v.examples is not None


@pytest.mark.parametrize("conf", c + TOP_LEVEL)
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
