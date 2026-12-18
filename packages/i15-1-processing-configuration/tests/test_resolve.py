"""The experiment resolver, on the metadata of real I15-1 scans (tests/data/bluesky)."""

import json
import shutil
from pathlib import Path

import h5py
import numpy as np
import pytest

from i15_1_processing_configuration import ExperimentConfiguration
from i15_1_processing_configuration.reduced_pattern import (
    AppliedCorrections,
    DetectorEfficiency,
    ReducedPattern,
    write,
)
from i15_1_processing_configuration.resolve import (
    DEFAULT_BEAM_SIZE,
    ResolverError,
    catalogue,
    resolve,
    scans,
)
from i15_1_processing_configuration.resolve.cli import main, parse_overrides

DATA = Path(__file__).parent / "data" / "bluesky"
SAMPLE, SERIES, BARE = "i15-1-100243", "i15-1-100245", "i15-1-100614"
#: the auxiliary scans the sample scans refer to
EMPTY_CAPILLARY, AIR = "i15-1-100221", "i15-1-100219"
EFFICIENCY = DetectorEfficiency("CdTe", 0.75, 5.85, 76.69, "total", 38.35)


def _pattern(label, measured=None):
    tth = np.linspace(1.0, 100.0, 50)
    return ReducedPattern(
        two_theta=tth,
        intensity=np.ones(tth.size),
        sigma=np.full(tth.size, 0.01),
        wavelength=12.398419843320026 / 76.69,
        phi_max=22.5,
        side="up",
        applied=AppliedCorrections(
            polarization_factor=0.95,
            solid_angle=True,
            monitor=True,
            detector_efficiency=EFFICIENCY,
        ),
        label=label,
        measured=None if measured is None else (measured, "degC"),
    )


def _reduce(visit, scan, patterns):
    """What i15-1-eiger-self-correction links for a scan"""
    path = visit / "processed" / scan / "self-correction" / "reduced_pattern.h5"
    path.parent.mkdir(parents=True, exist_ok=True)
    write(path, patterns)
    return path


@pytest.fixture
def visit(tmp_path):
    for scan in (SAMPLE, SERIES, BARE):
        shutil.copy(DATA / f"{scan}.nxs", tmp_path)
    _reduce(tmp_path, SAMPLE, [_pattern("entry")])
    _reduce(tmp_path, AIR, [_pattern("entry")])
    return tmp_path


def test_a_single_point_scan(visit):
    _reduce(visit, EMPTY_CAPILLARY, [_pattern("entry")])
    result = resolve(visit / f"{SAMPLE}.nxs")
    e = result.experiment
    assert (e.sample.formula, e.sample.density, e.sample.volume_fraction) == (
        "LaMgCuO",
        7.0,
        0.5,
    )
    assert e.sample.name == "cuprate 1"
    # the sample fills the fq1.5 capillary's bore
    assert e.sample.dimensions == pytest.approx([0.0, 1.3, 40.0])
    (capillary,) = e.containers
    assert (capillary.formula, capillary.density) == ("SiO2", pytest.approx(2.2))
    assert capillary.dimensions == pytest.approx([1.3, 1.5, 40.0])
    assert capillary.volume_fraction == 1.0

    # the data
    def pattern(scan):  # the run's file (no links here, so the same path)
        return (visit / "processed" / scan / "self-correction").resolve() / (
            "reduced_pattern.h5"
        )

    assert e.sample.dataset.path == pattern(SAMPLE)
    assert e.sample.dataset.source_type == "reduced_pattern"
    assert capillary.dataset.path == pattern(EMPTY_CAPILLARY)
    assert e.background.path == pattern(AIR)
    # beam and detector as the data were corrected
    assert e.beam.energy == pytest.approx(76.69)
    assert e.beam.polarization == pytest.approx(0.95)
    assert e.beam.size == pytest.approx(list(DEFAULT_BEAM_SIZE))
    assert e.detector.distance == pytest.approx(251.965, abs=1e-3)
    assert e.detector.sensor_threshold == pytest.approx(38.35)
    assert e.detector.sensor_thickness == pytest.approx(0.75)
    assert e.container_points == []
    # where it came from
    assert e.provenance["framework"] == "bluesky"
    assert e.provenance["capillary"] == "fq1.5"
    assert "default" in e.provenance["beam_size"]
    assert e.provenance["empty_capillary_scan"].endswith(f"{EMPTY_CAPILLARY}.nxs")
    # a bare element list is used, with a warning
    assert any("LaMgCuO" in w for w in result.warnings)


def test_a_series_gets_container_points_by_measured_temperature(visit):
    _reduce(
        visit, SERIES, [_pattern("point_01_40C", 40.2), _pattern("point_02_50C", 50.1)]
    )
    _reduce(
        visit,
        EMPTY_CAPILLARY,
        [_pattern("c_30C", 30.0), _pattern("c_45C", 45.0), _pattern("c_60C", 60.0)],
    )
    result = resolve(visit / f"{SERIES}.nxs")
    points = {p.sample: p for p in result.experiment.container_points}
    assert points["point_01_40C"].container == "c_45C"
    assert points["point_02_50C"].container == "c_45C"
    assert points["point_02_50C"].temperature_difference == pytest.approx(5.1)
    # 5.1 degrees is above the default limit of 5
    assert any("point_02_50C" in w and "5.1 degrees" in w for w in result.warnings)
    assert not any("point_01_40C" in w for w in result.warnings)


def test_series_points_without_temperatures_are_refused(visit):
    _reduce(visit, SERIES, [_pattern("p1"), _pattern("p2")])
    _reduce(visit, EMPTY_CAPILLARY, [_pattern("c1"), _pattern("c2")])
    with pytest.raises(ResolverError, match="no measured\\s+temperature"):
        resolve(visit / f"{SERIES}.nxs")


def test_everything_missing_is_listed_at_once(visit):
    with pytest.raises(ResolverError) as e:
        resolve(visit / f"{BARE}.nxs")
    text = str(e.value)
    for missing in (
        "sample composition",
        "sample density",
        "packing fraction",
        "capillary is not recorded",
        "'Empty Capillary'",
        "'Air'",
        f"{BARE}/self-correction/reduced_pattern.h5 does not exist",
    ):
        assert missing in text


def test_overrides_fill_what_is_missing(visit):
    _reduce(visit, BARE, [_pattern("entry")])
    with pytest.raises(ResolverError) as e:
        resolve(
            visit / f"{BARE}.nxs",
            {"sample": {"formula": "La2CuO4", "density": 7.0, "volume_fraction": 0.5}},
            capillary="bs1.0",
        )
    # the auxiliary scans are not overridden here, so they are still missing
    assert "'Air'" in str(e.value) and "composition" not in str(e.value)


def test_a_capillary_override_and_dimensions_follow(visit):
    _reduce(visit, EMPTY_CAPILLARY, [_pattern("entry")])
    result = resolve(visit / f"{SAMPLE}.nxs", capillary="bs1.0")
    e = result.experiment
    assert e.containers[0].formula.startswith("Si0.798B0.221")
    assert e.sample.dimensions == pytest.approx([0.0, 0.78, 40.0])
    assert e.provenance["capillary"] == "bs1.0 (override)"
    assert any("empty capillary scan's is fq1.5" in w for w in result.warnings)


def test_an_unknown_capillary_lists_the_catalogue(visit):
    _reduce(visit, EMPTY_CAPILLARY, [_pattern("entry")])
    with pytest.raises(ResolverError, match="'xx9.9' is not in the catalogue.*fq1.5"):
        resolve(visit / f"{SAMPLE}.nxs", capillary="xx9.9")
    # a capillary given in full needs no catalogue entry
    result = resolve(
        visit / f"{SAMPLE}.nxs",
        {
            "containers": {
                "0": {"formula": "SiO2", "density": 2.2, "dimensions": [0.5, 0.7, 30]}
            }
        },
        capillary="xx9.9",
    )
    assert result.experiment.sample.dimensions == pytest.approx([0.0, 0.5, 30.0])


def test_the_catalogue():
    tubes = catalogue()
    assert len(tubes) == 12
    assert tubes["fq3.17"].dimensions == (2.9, 3.17, 40.0)
    assert tubes["pi2.0"].formula == "C22H10N2O5"
    for tube in tubes.values():
        inner, outer, _ = tube.dimensions
        assert inner < outer
        # the number in the code is the outer diameter
        assert outer == pytest.approx(float(tube.code[2:]))


def test_only_bluesky_scans(tmp_path):
    with h5py.File(tmp_path / "gda.nxs", "w") as f:
        f["entry/title"] = "a GDA scan"
    with pytest.raises(ValueError, match="not written by bluesky"):
        resolve(tmp_path / "gda.nxs")


def test_parse_overrides():
    assert parse_overrides(
        ["sample.formula=La2CuO4", "beam.size=[0.5, 0.2]", "containers.0.density=2.2"]
    ) == {
        "sample": {"formula": "La2CuO4"},
        "beam": {"size": [0.5, 0.2]},
        "containers": {"0": {"density": 2.2}},
    }
    with pytest.raises(ValueError, match="KEY=VALUE"):
        parse_overrides(["sample.formula"])


def test_cli_writes_experiment_toml(visit, capsys):
    _reduce(visit, EMPTY_CAPILLARY, [_pattern("entry")])
    out = visit / "experiment.toml"
    args = [str(visit / f"{SAMPLE}.nxs"), "-o", str(out)]
    assert main(args + ["--set", "sample.formula=La2CuO4"]) == 0
    e = ExperimentConfiguration.from_toml(out)
    assert e.sample.formula == "La2CuO4"
    assert e.provenance["overrides"] == "sample.formula"
    assert main(args) == 1  # will not overwrite
    assert main(args + ["--force"]) == 0
    assert "LaMgCuO" in capsys.readouterr().err  # the bare-list warning
    assert main([str(visit / f"{BARE}.nxs"), "-o", str(visit / "x.toml")]) == 1


def test_scans_to_reduce_need_no_reduced_patterns(tmp_path):
    shutil.copy(DATA / f"{SAMPLE}.nxs", tmp_path)
    found = scans(tmp_path / f"{SAMPLE}.nxs")
    assert found.problems == []
    assert [(s.role, s.scan.stem, s.filenumber) for s in found.scans] == [
        ("sample", SAMPLE, 100243),
        ("container", EMPTY_CAPILLARY, 100221),
        ("background", AIR, 100219),
    ]
    for s in found.scans:
        assert (
            s.reduced_pattern
            == (tmp_path / "processed" / s.scan.stem / "self-correction")
            / "reduced_pattern.h5"
        )
        assert not s.reduced
    _reduce(tmp_path, AIR, [_pattern("entry")])
    assert [s.reduced for s in scans(tmp_path / f"{SAMPLE}.nxs").scans] == [
        False,
        False,
        True,
    ]


def test_scans_lists_what_it_can_and_the_problems(visit, tmp_path):
    # no auxiliary scans recorded: the sample can still be reduced
    found = scans(visit / f"{BARE}.nxs")
    assert [s.role for s in found.scans] == ["sample"]
    assert any("'Empty Capillary'" in p for p in found.problems)
    assert any("'Air'" in p for p in found.problems)
    # not written by bluesky: likewise
    with h5py.File(tmp_path / "i15-1-7.nxs", "w") as f:
        f["entry/title"] = "a GDA scan"
    found = scans(tmp_path / "i15-1-7.nxs")
    assert [(s.role, s.filenumber) for s in found.scans] == [("sample", 7)]
    assert "not written by bluesky" in found.problems[0]


def test_the_experiment_records_the_run_not_the_latest_link(visit):
    """i15-1-eiger-self-correction links processed/<scan>/self-correction/
    reduced_pattern.h5 to its run directory: the experiment names the run"""
    _reduce(visit, EMPTY_CAPILLARY, [_pattern("entry")])
    link = visit / "processed" / SAMPLE / "self-correction" / "reduced_pattern.h5"
    run = visit / "processed" / "workflows" / SAMPLE / "run-1" / "self-correction"
    run.mkdir(parents=True)
    link.rename(run / "reduced_pattern.h5")
    link.symlink_to(run / "reduced_pattern.h5")
    e = resolve(visit / f"{SAMPLE}.nxs").experiment
    assert e.sample.dataset.path == (run / "reduced_pattern.h5").resolve()


def test_cli_lists_scans_as_json(visit, capsys):
    assert main([str(visit / f"{SAMPLE}.nxs"), "--scans"]) == 0
    listed = json.loads(capsys.readouterr().out)
    assert listed["problems"] == []
    assert [s["role"] for s in listed["scans"]] == ["sample", "container", "background"]
    assert listed["scans"][0] == {
        "role": "sample",
        "scan": str(visit / f"{SAMPLE}.nxs"),
        "filenumber": 100243,
        "reduced_pattern": str(
            visit / "processed" / SAMPLE / "self-correction" / "reduced_pattern.h5"
        ),
        "reduced": True,
    }
    assert [s["reduced"] for s in listed["scans"]] == [True, False, True]
    out = visit / "scans.json"
    args = [str(visit / f"{SAMPLE}.nxs"), "--scans", "-o", str(out)]
    assert main(args) == 0
    assert json.loads(out.read_text()) == listed
    assert main(args) == 1  # will not overwrite
    assert main(args + ["--force"]) == 0
    # problems are listed and warned about, not a failure
    assert main([str(visit / f"{BARE}.nxs"), "--scans"]) == 0
    captured = capsys.readouterr()
    assert [s["role"] for s in json.loads(captured.out)["scans"]] == ["sample"]
    assert "warning: no 'Air'" in captured.err
    assert main([str(visit / "missing.nxs"), "--scans"]) == 1
