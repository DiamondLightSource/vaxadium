import h5py
import numpy as np
import pytest

from i15_1_processing_configuration.reduced_pattern import (
    AppliedCorrections,
    DetectorEfficiency,
    PatternFormatError,
    ReducedPattern,
    read,
    write,
)

TTH = np.arange(0.0125, 90.0, 0.025)


def _pattern(label="entry", **kwargs):
    intensity = np.linspace(1, 2, TTH.size)
    sigma = np.full(TTH.size, 0.01)
    intensity[:10] = sigma[:10] = np.nan  # no data at the lowest angles
    defaults = dict(
        two_theta=TTH,
        intensity=intensity,
        sigma=sigma,
        wavelength=0.16167,
        phi_max=22.5,
        side="up",
        applied=AppliedCorrections(
            polarization_factor=0.95,
            solid_angle=True,
            monitor=True,
            detector_efficiency=DetectorEfficiency("CdTe", 1.0, 5.85, 76.69, "total"),
        ),
        provenance={"producer": "test"},
        label=label,
    )
    defaults.update(kwargs)
    return ReducedPattern(**defaults)


# --- the contract


def test_round_trip(tmp_path):
    p = _pattern()
    write(tmp_path / "p.nxs", [p])
    (r,) = read(tmp_path / "p.nxs")
    np.testing.assert_array_equal(r.two_theta, p.two_theta)
    np.testing.assert_array_equal(r.intensity, p.intensity)  # NaN preserved
    np.testing.assert_array_equal(r.sigma, p.sigma)
    assert r.wavelength == pytest.approx(0.16167)
    assert (r.phi_max, r.side) == (22.5, "up")
    assert r.applied == p.applied
    assert r.provenance == {"producer": "test"}
    assert r.label == "entry" and r.setpoint is None
    assert not (tmp_path / "p.nxs.tmp").exists()


def test_the_threshold_round_trips_and_older_files_still_read(tmp_path):
    efficiency = DetectorEfficiency("CdTe", 0.75, 5.85, 76.69, "total", 38.35)
    p = _pattern(
        applied=AppliedCorrections(
            polarization_factor=0.95,
            solid_angle=True,
            monitor=True,
            detector_efficiency=efficiency,
        )
    )
    write(tmp_path / "p.nxs", [p])
    (r,) = read(tmp_path / "p.nxs")
    assert r.applied.detector_efficiency.threshold == pytest.approx(38.35)
    # a 1.0 file has no threshold, and reads with None
    write(tmp_path / "old.nxs", [_pattern()])
    with h5py.File(tmp_path / "old.nxs", "r+") as f:
        del f["entry/contract_version"]
        f["entry/contract_version"] = "1.0"
    (old,) = read(tmp_path / "old.nxs")
    assert old.applied.detector_efficiency.threshold is None


def test_multiple_points(tmp_path):
    points = [
        _pattern("point_01_50C", setpoint=(50.0, "degC"), measured=(49.8, "degC")),
        _pattern("point_02_100C", setpoint=(100.0, "degC"), measured=(100.3, "degC")),
    ]
    write(tmp_path / "p.nxs", points)
    read_back = read(tmp_path / "p.nxs")
    assert [p.label for p in read_back] == ["point_01_50C", "point_02_100C"]
    assert read_back[1].setpoint == (100.0, "degC")
    assert read_back[1].measured == (100.3, "degC")


def test_no_corrections_applied(tmp_path):
    write(tmp_path / "p.nxs", [_pattern(applied=AppliedCorrections())])
    (r,) = read(tmp_path / "p.nxs")
    assert r.applied.polarization_factor is None
    assert r.applied.detector_efficiency is None
    assert not r.applied.solid_angle and not r.applied.monitor


def test_derived_quantities():
    p = _pattern()
    assert p.energy == pytest.approx(76.69, rel=1e-4)
    q = 4 * np.pi * np.sin(np.radians(90.0) / 2) / 0.16167
    assert _pattern(two_theta=np.array([90.0]), intensity=[1.0], sigma=[1.0]).q[
        0
    ] == pytest.approx(q)
    assert p.valid.sum() == TTH.size - 10


@pytest.mark.parametrize(
    "kwargs, match",
    [
        (dict(side="sideways"), "side"),
        (dict(phi_max=0.0), "phi_max"),
        (dict(phi_max=91.0), "phi_max"),
        (dict(sigma=np.ones(3)), "same shape"),
    ],
)
def test_validation(kwargs, match):
    with pytest.raises(ValueError, match=match):
        _pattern(**kwargs)


def test_duplicate_labels_refused(tmp_path):
    with pytest.raises(ValueError, match="unique"):
        write(tmp_path / "p.nxs", [_pattern("a"), _pattern("a")])


def test_other_files_refused(tmp_path):
    with h5py.File(tmp_path / "x.nxs", "w") as f:
        f.create_group("entry").attrs["NX_class"] = "NXentry"
    with pytest.raises(PatternFormatError):
        read(tmp_path / "x.nxs")
