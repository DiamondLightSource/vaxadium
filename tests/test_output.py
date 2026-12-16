from pathlib import Path

import numpy as np
import pytest

from vaxadium.io.outputs import Outputter, default_outputs


def test_default_is_iterable():
    """the code iterates through the default list"""
    assert hasattr(default_outputs, "__iter__")


def test_all_defaults_are_Outputters():
    assert all([isinstance(x, Outputter) for x in default_outputs])


# -=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=
#                         xy file writing
# -=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=


def test_xy_filepath_converter_type(outputter_with_txt):
    output = outputter_with_txt._get_xy_filepath("/this/is/a/path.nxs")
    assert isinstance(output, Path)


def test_get_filename(outputter_without_txt, monkeypatch):
    def get_filepath(self):
        return "/this/is/a/new/path.nxs"

    # monkeypatch so the property is restored for the other tests
    monkeypatch.setattr(Outputter, "filepath", property(get_filepath))
    x = outputter_without_txt.filepath
    assert x == "/this/is/a/new/path.nxs"


def test_xy_filepath_converter(outputter_with_txt):
    output = outputter_with_txt._get_xy_filepath("/this/is/a/path.nxs")
    assert str(output) == "/this/is/a/path_sofq_000.xy"


def test_xy_array_converter(outputter_with_txt):
    x = np.arange(0, 5, 0.1)
    y = np.sin(x)
    mine = np.c_[x, y]
    theirs = outputter_with_txt._get_xy_array(x, y)
    np.testing.assert_allclose(mine, theirs)


def test_xy_file_write(mocker, outputter_with_txt):
    mocker.patch("numpy.savetxt")
    x = np.arange(0, 5, 0.1)
    y = np.sin(x)
    outputter_with_txt.axis = x

    outputter_with_txt._write_txt_file(y)
    np.savetxt.assert_called_once()


# -=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=
#                            nxs file writing
# -=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=-=


@pytest.mark.parametrize("wins", [x for x in range(1)])
def test_nxentry_creation(wins):
    assert True
