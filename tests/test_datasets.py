import logging

import h5py
import numpy as np
import pytest

from vaxadium.configurator import DatasetConfigurator
from vaxadium.io import datasets
from vaxadium.io.datasets import DatasetError

from .conftest import write_frames, write_mask

SHAPE = (4, 5)
KEY = "/entry/data"


def _frames(*scan_shape):
    """frames whose first pixel holds their flat frame index"""
    n = int(np.prod(scan_shape))
    data = np.zeros((n, *SHAPE))
    data[:, 0, 0] = np.arange(n)
    return data.reshape(*scan_shape, *SHAPE)


def _dataset(path, **kwargs):
    return DatasetConfigurator(path=path, key=KEY, **kwargs)


def test_frame_shape(tmp_path):
    f = write_frames(tmp_path / "d.nxs", _frames(3), key=KEY)
    assert datasets.frame_shape(_dataset(f)) == SHAPE


def test_read_first_frame_of_a_single_image(tmp_path):
    f = write_frames(tmp_path / "d.nxs", np.ones(SHAPE), key=KEY)
    assert datasets.read_first_frame(_dataset(f)).shape == SHAPE


def test_read_first_frame_warns_if_there_are_more(tmp_path, caplog):
    f = write_frames(tmp_path / "d.nxs", _frames(2, 3), key=KEY)
    with caplog.at_level(logging.WARNING):
        frame = datasets.read_first_frame(_dataset(f), "background")
    assert frame.shape == SHAPE
    assert frame[0, 0] == 0
    assert "background" in caplog.text and "6 frames" in caplog.text


def test_read_first_frame_without_a_warning_for_one_frame(tmp_path, caplog):
    f = write_frames(tmp_path / "d.nxs", _frames(1), key=KEY)
    with caplog.at_level(logging.WARNING):
        datasets.read_first_frame(_dataset(f))
    assert caplog.text == ""


def test_missing_file_is_reported(tmp_path):
    with pytest.raises(DatasetError, match="could not open"):
        datasets.frame_shape(_dataset(tmp_path / "missing.nxs"))


def test_missing_key_is_reported(tmp_path):
    f = write_frames(tmp_path / "d.nxs", _frames(3), key=KEY)
    with pytest.raises(DatasetError, match="no dataset at '/entry/nope'"):
        datasets.frame_shape(DatasetConfigurator(path=f, key="/entry/nope"))


def test_group_instead_of_dataset_is_reported(tmp_path):
    f = write_frames(tmp_path / "d.nxs", _frames(3), key=KEY)
    with pytest.raises(DatasetError, match="is a group"):
        datasets.frame_shape(DatasetConfigurator(path=f, key="/entry"))


def test_one_dimensional_data_is_reported(tmp_path):
    f = write_frames(tmp_path / "d.nxs", np.arange(5), key=KEY)
    with pytest.raises(DatasetError, match="at least 2 are needed"):
        datasets.frame_shape(_dataset(f))


def test_read_mask_uses_the_default_key(tmp_path):
    mask = np.eye(*SHAPE, dtype=np.uint8)
    f = write_mask(tmp_path / "mask.nxs", mask)
    np.testing.assert_array_equal(datasets.read_mask(DatasetConfigurator(path=f)), mask)


def test_read_mask_drops_leading_single_dimensions(tmp_path):
    mask = np.eye(*SHAPE, dtype=np.uint8)
    f = write_mask(tmp_path / "mask.nxs", mask[None, None], key="/m")
    assert datasets.read_mask(DatasetConfigurator(path=f, key="/m")).shape == SHAPE


def test_read_mask_rejects_a_stack_of_masks(tmp_path):
    f = write_mask(tmp_path / "mask.nxs", np.zeros((2, *SHAPE)), key="/m")
    with pytest.raises(DatasetError, match="single 2D image"):
        datasets.read_mask(DatasetConfigurator(path=f, key="/m"))


def test_iterate_frames_labels_by_index_without_axes(tmp_path):
    f = write_frames(tmp_path / "d.nxs", _frames(3), key=KEY)
    out = list(datasets.iterate_frames(_dataset(f)))
    assert [frame.shape for _, frame in out] == [(1, *SHAPE)] * 3
    assert [frame[0, 0, 0] for _, frame in out] == [0, 1, 2]
    assert [axis["frame"].tolist() for axis, _ in out] == [[0], [1], [2]]


def test_iterate_frames_with_an_axis(tmp_path):
    f = write_frames(
        tmp_path / "d.nxs",
        _frames(3),
        key=KEY,
        axes={"/entry/temperature": [300.0, 350.0, 400.0]},
    )
    ds = _dataset(f, axes=["/entry/temperature"])
    axes = [axis for axis, _ in datasets.iterate_frames(ds)]
    assert [a["temperature"].tolist() for a in axes] == [[300.0], [350.0], [400.0]]


def test_iterate_frames_over_a_2d_scan_with_1d_axes(tmp_path):
    f = write_frames(
        tmp_path / "d.nxs",
        _frames(2, 3),
        key=KEY,
        axes={"/entry/x": [0.0, 1.0], "/entry/y": [10.0, 20.0, 30.0]},
    )
    ds = _dataset(f, axes=["/entry/x", "/entry/y"])
    out = list(datasets.iterate_frames(ds))
    assert [frame.shape for _, frame in out] == [(1, 1, *SHAPE)] * 6
    assert [frame[0, 0, 0, 0] for _, frame in out] == list(range(6))
    labels = [(a["x"].item(), a["y"].item()) for a, _ in out]
    assert labels == [(x, y) for x in (0.0, 1.0) for y in (10.0, 20.0, 30.0)]


def test_iterate_frames_over_a_2d_scan_with_full_axes(tmp_path):
    x = np.array([[0.0, 0.1, 0.2], [1.0, 1.1, 1.2]])
    f = write_frames(tmp_path / "d.nxs", _frames(2, 3), key=KEY, axes={"/x": x})
    ds = _dataset(f, axes=["/x", "/x2"])
    with h5py.File(f, "a") as h:
        h["/x2"] = x * 10
    out = list(datasets.iterate_frames(ds))
    assert [a["x"].item() for a, _ in out] == x.ravel().tolist()
    assert [a["x2"].item() for a, _ in out] == (x * 10).ravel().tolist()


def test_iterate_frames_over_a_2d_scan_without_axes(tmp_path):
    f = write_frames(tmp_path / "d.nxs", _frames(2, 3), key=KEY)
    out = list(datasets.iterate_frames(_dataset(f)))
    labels = [(a["frame_0"].item(), a["frame_1"].item()) for a, _ in out]
    assert labels == [(i, j) for i in range(2) for j in range(3)]


def test_iterate_frames_over_a_single_image(tmp_path):
    f = write_frames(tmp_path / "d.nxs", np.ones(SHAPE), key=KEY)
    out = list(datasets.iterate_frames(_dataset(f)))
    assert len(out) == 1
    assert out[0][0] == {}
    assert out[0][1].shape == SHAPE


def test_wrong_number_of_axes_is_reported(tmp_path):
    f = write_frames(tmp_path / "d.nxs", _frames(2, 3), key=KEY, axes={"/x": [0, 1]})
    with pytest.raises(DatasetError, match="2 scan dimension.* but 1 axes"):
        list(datasets.iterate_frames(_dataset(f, axes=["/x"])))


def test_axes_with_the_same_name_are_reported(tmp_path):
    f = write_frames(
        tmp_path / "d.nxs",
        _frames(2, 3),
        key=KEY,
        axes={"/a/x": [0, 1], "/b/x": [0, 1, 2]},
    )
    with pytest.raises(DatasetError, match="distinct names"):
        list(datasets.iterate_frames(_dataset(f, axes=["/a/x", "/b/x"])))


@pytest.mark.parametrize("scan_shape", [(3,), (2, 3)])
def test_live_reading_gives_the_same_frames_as_reading_a_complete_file(
    tmp_path, scan_shape
):
    axes = {f"/entry/axis{d}": np.arange(n) * 1.5 for d, n in enumerate(scan_shape)}
    f = write_frames(
        tmp_path / "d.nxs",
        _frames(*scan_shape),
        key=KEY,
        axes=axes,
        unique_keys="/entry/keys",
    )
    complete = _dataset(f, axes=list(axes))
    live = _dataset(f, axes=list(axes), unique_keys="/entry/keys")
    expected = list(datasets.iterate_frames(complete))
    got = list(datasets.iterate_frames(live, timeout=1))
    assert len(got) == len(expected) == int(np.prod(scan_shape))
    for (axis_e, frame_e), (axis_g, frame_g) in zip(expected, got):
        np.testing.assert_array_equal(frame_g, frame_e)
        assert axis_g.keys() == axis_e.keys()
        for k in axis_e:
            np.testing.assert_array_equal(axis_g[k], axis_e[k])
