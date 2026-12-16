"""Reading detector data described by a DatasetConfigurator from hdf5 files.

A dataset's last two dimensions are the detector image; any leading dimensions are
scan dimensions, and each point in them is a frame.
"""

import logging
from pathlib import Path
from typing import Dict, Iterator, Tuple

import h5py
import numpy as np

from vaxadium.configuration import VaxadiumConfigurationError

logger = logging.getLogger(__name__)

DEFAULT_MASK_KEY = "/entry/mask/mask"


class DatasetError(VaxadiumConfigurationError):
    pass


def _open(path: Path, swmr: bool = False) -> h5py.File:
    try:
        return h5py.File(Path(path).expanduser(), "r", swmr=swmr)
    except OSError as e:
        raise DatasetError(f"could not open {path}: {e}") from e


def _get(f: h5py.File, key: str, min_ndim: int = 0) -> h5py.Dataset:
    try:
        node = f[key]
    except KeyError:
        raise DatasetError(f"there is no dataset at {key!r} in {f.filename}")
    if not isinstance(node, h5py.Dataset):
        raise DatasetError(f"{key!r} in {f.filename} is a group, not a dataset")
    if node.ndim < min_ndim:
        raise DatasetError(
            f"{key!r} in {f.filename} has {node.ndim} dimensions,"
            f" at least {min_ndim} are needed"
        )
    return node


def frame_shape(dataset) -> Tuple[int, int]:
    """The shape of one detector image in ``dataset``"""
    with _open(dataset.path) as f:
        return tuple(_get(f, dataset.key, min_ndim=2).shape[-2:])


def read_first_frame(dataset, label: str = "") -> np.ndarray:
    """Read the first detector image in ``dataset``, warning if there are more"""
    with _open(dataset.path) as f:
        node = _get(f, dataset.key, min_ndim=2)
        scan_shape = node.shape[:-2]
        n_frames = int(np.prod(scan_shape))
        if n_frames == 0:
            raise DatasetError(f"{dataset.key!r} in {dataset.path} has no frames")
        if n_frames > 1:
            logger.warning(
                f"{label or dataset.key}: {dataset.path} has {n_frames} frames,"
                " only the first is used"
            )
        return node[(0,) * len(scan_shape)]


def read_mask(dataset) -> np.ndarray:
    """Read a 2D pixel mask. The key defaults to /entry/mask/mask"""
    key = dataset.key or DEFAULT_MASK_KEY
    with _open(dataset.path) as f:
        mask = _get(f, key, min_ndim=2)[()]
    while mask.ndim > 2 and mask.shape[0] == 1:
        mask = mask[0]
    if mask.ndim != 2:
        raise DatasetError(
            f"the mask at {key!r} in {dataset.path} has shape {mask.shape};"
            " it should be a single 2D image"
        )
    return mask


def _axis_names(dataset, scan_rank: int):
    if dataset.axes:
        if len(dataset.axes) != scan_rank:
            raise DatasetError(
                f"{dataset.key!r} in {dataset.path} has {scan_rank} scan"
                f" dimension(s) but {len(dataset.axes)} axes were given"
            )
        names = {key.rstrip("/").split("/")[-1]: key for key in dataset.axes}
        if len(names) != len(dataset.axes):
            raise DatasetError(f"the axes {dataset.axes} do not have distinct names")
        return names
    if scan_rank == 1:
        return {"frame": None}
    return {f"frame_{d}": None for d in range(scan_rank)}


def _axis_values(f, names, scan_shape, refresh=False) -> Dict[str, np.ndarray]:
    """Arrays with the scan shape holding each axis' value at each frame"""
    values = {}
    for d, (name, key) in enumerate(names.items()):
        if key is None:
            raw = np.arange(scan_shape[d])
        else:
            node = _get(f, key)
            if refresh:
                node.refresh()
            raw = node[()]
        if raw.ndim == 1:
            # one value per point along this axis' scan dimension
            shape = [1] * len(scan_shape)
            shape[d] = raw.shape[0]
            raw = raw.reshape(shape)
        values[name] = raw
    return values


def _axis_at(values, slices) -> Dict[str, np.ndarray]:
    return {
        name: v[tuple(s if n > 1 else slice(0, 1) for s, n in zip(slices, v.shape))]
        for name, v in values.items()
    }


def iterate_frames(dataset, timeout: float = 10) -> Iterator[Tuple[dict, np.ndarray]]:
    """Yield ``(axis_values, frame)`` for every frame in ``dataset``.

    Each frame keeps its scan dimensions with length one, e.g. ``(1, ny, nx)`` for a
    1D scan, and ``axis_values`` maps each axis name to its value at that frame.
    If ``dataset.unique_keys`` is set the file is read live (SWMR) using the keys
    to follow frames as they are written.
    """
    swmr = dataset.unique_keys is not None
    with _open(dataset.path, swmr=swmr) as f:
        node = _get(f, dataset.key, min_ndim=2)
        scan_rank = node.ndim - 2
        names = _axis_names(dataset, scan_rank)

        if swmr:
            from swmr_tools import DataSource

            keys = _get(f, dataset.unique_keys)
            for frame in DataSource([keys], {dataset.key: node}, timeout=timeout):
                slices = frame.slice_metadata
                node.refresh()
                values = _axis_values(f, names, node.shape[:-2], refresh=True)
                yield _axis_at(values, slices), frame[dataset.key]
        else:
            scan_shape = node.shape[:-2]
            values = _axis_values(f, names, scan_shape)
            for index in np.ndindex(*scan_shape):
                slices = tuple(slice(i, i + 1) for i in index)
                yield _axis_at(values, slices), node[slices]
