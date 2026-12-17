import json

import h5py
import numpy as np
import pytest

from i15_1_processing_configuration.reduced_pattern import (
    AppliedCorrections,
    DetectorEfficiency,
    PatternFormatError,
    ReducedPattern,
    from_eiger_correction,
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


# --- eiger-correction's current files


def _eiger_entry(e, chi_range, temperature=None):
    g = e.create_group("merged_2theta")
    g.attrs["unit"] = "2th_deg"
    intensity = np.linspace(5, 3, TTH.size)
    intensity[:4] = np.nan
    g.create_dataset("two_theta_deg", data=TTH)
    g.create_dataset("intensity", data=intensity)
    g.create_dataset("sigma", data=np.sqrt(np.abs(intensity)) / 100)
    q = e.create_group("merged_q")
    q.attrs["unit"] = "q_A^-1"
    cal = e.create_group("calibration")
    cal.attrs["azimuth_range_deg_json"] = json.dumps(chi_range)
    phys = e.create_group("physical_corrections")
    for name, value in {
        "polarization_factor": 0.95,
        "density_g_cm3": 6.2,
        "energy_kev": 76.69,
        "sensor_thickness_m": 0.001,
        "material": "CdTe",
        "orientation": 3,
        "wavelength_m": 1.6167e-11,
        "absolute_solid_angle": True,
    }.items():
        phys.attrs[name] = value
    if temperature is not None:
        point = e.create_group("data_point")
        point.attrs["NX_class"] = "NXcollection"
        sp = point.create_dataset("setpoint", data=temperature)
        sp.attrs["units"] = "degC"
        m = point.create_dataset("measured_mean", data=temperature + 0.4)
        m.attrs["units"] = "degC"


def test_eiger_single_pattern(tmp_path):
    path = tmp_path / "pattern.h5"
    with h5py.File(path, "w") as f:
        f.attrs["schema"] = "eiger_processed_v1"
        f.attrs["source_scan"] = "/dls/i15-1/data/2026/cm1/i15-1-100.nxs"
        _eiger_entry(f.create_group("entry"), [67.5, 112.5])
    (p,) = from_eiger_correction(path)
    assert p.wavelength == pytest.approx(0.16167)
    assert (p.phi_max, p.side) == (22.5, "up")
    assert p.applied.polarization_factor == pytest.approx(0.95)
    assert p.applied.solid_angle and p.applied.monitor
    assert p.applied.detector_efficiency == DetectorEfficiency(
        "CdTe", 1.0, 6.2, 76.69, "total"
    )
    assert p.provenance["producer"] == "eiger-correction"
    assert p.provenance["source"].endswith("i15-1-100.nxs")
    assert np.isnan(p.intensity[:4]).all() and p.valid.sum() == TTH.size - 4
    # and it can be written as the contract
    write(tmp_path / "contract.nxs", [p])
    assert read(tmp_path / "contract.nxs")[0].applied == p.applied


def test_eiger_multi_point(tmp_path):
    path = tmp_path / "patterns.h5"
    with h5py.File(path, "w") as f:
        f.attrs["default"] = "summary"
        f.create_group("summary").attrs["NX_class"] = "NXentry"
        for label, t in (("point_01_50C", 50.0), ("point_03_150C", 150.0)):
            e = f.create_group(label)
            e.attrs["NX_class"] = "NXentry"
            _eiger_entry(e, [67.5, 112.5], temperature=t)
        # point_02 had no beam: no entry
    points = from_eiger_correction(path)
    assert [p.label for p in points] == ["point_01_50C", "point_03_150C"]
    assert points[1].setpoint == (150.0, "degC")
    assert points[1].measured == (pytest.approx(150.4), "degC")


@pytest.mark.parametrize(
    "chi, expected",
    [
        ([67.5, 112.5], (22.5, "up")),
        ([-112.5, -67.5], (22.5, "down")),
        ([45.0, 135.0], (45.0, "up")),
        (None, (90.0, "both")),
    ],
)
def test_eiger_wedge_conversion(tmp_path, chi, expected):
    path = tmp_path / "pattern.h5"
    with h5py.File(path, "w") as f:
        f.attrs["schema"] = "eiger_processed_v1"
        _eiger_entry(f.create_group("entry"), chi)
    (p,) = from_eiger_correction(path)
    assert (p.phi_max, p.side) == expected


def test_eiger_off_vertical_wedge_refused(tmp_path):
    path = tmp_path / "pattern.h5"
    with h5py.File(path, "w") as f:
        f.attrs["schema"] = "eiger_processed_v1"
        _eiger_entry(f.create_group("entry"), [-22.5, 22.5])
    with pytest.raises(PatternFormatError, match="not centred on the vertical"):
        from_eiger_correction(path)
