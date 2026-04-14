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
