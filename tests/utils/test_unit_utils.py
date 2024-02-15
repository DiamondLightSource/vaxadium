import pytest

from vaxadium.utils import convert_to_unit


def test_convert_to_unit_simple_lengths():
    assert convert_to_unit(10.0, "mm", "mm") == pytest.approx(10.0)
    assert convert_to_unit(10.0, "mm", "cm") == pytest.approx(1.0)
    assert convert_to_unit(1.0, "cm", "mm") == pytest.approx(10.0)
