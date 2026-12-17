"""Diagnostics of the processed results: report, never tune (decision 12)."""

import json
import logging

import numpy as np
import pytest

from vaxadium.checks.results import (
    WarningCollector,
    gain_spread,
    high_q_limit,
    low_r,
    negative_after_subtraction,
    summary_line,
)
from vaxadium.configuration import CONFIGKEYS, defaultconfig
from vaxadium.core.axis_generators import generate_axis
from vaxadium.runner import prepare_procs, run_configuration
from vaxadium.scaler import ScaledResult, ScaledResultsCollection

from .test_oned import _config, _data, _pattern, write_patterns

RHO, SIGMA = 0.07, 1.5  # atoms/Å³, hard-sphere diameter (Å)


def _processed(extra=lambda q: 0.0 * q):
    """A hard-sphere S(Q) − 1 (h(r) = −1 below SIGMA, 0 above), plus ``extra``,
    through the top-hat and Fourier transform"""
    cfg = dict(defaultconfig)
    cfg[CONFIGKEYS.QMAX_INST], cfg[CONFIGKEYS.QMAX] = 30.0, 25.0
    q = generate_axis(
        cfg[CONFIGKEYS.QMIN], cfg[CONFIGKEYS.QMAX_INST], cfg[CONFIGKEYS.QSTEP]
    )
    qs = np.where(q == 0, 1e-9, q)
    model = (
        -4
        * np.pi
        * RHO
        * (np.sin(qs * SIGMA) - qs * SIGMA * np.cos(qs * SIGMA))
        / qs**3
    )
    result = ScaledResult(q, model + extra(q), RHO, 1.0)
    for proc in prepare_procs(ScaledResultsCollection(cfg)):
        proc(result)
    return result, cfg[CONFIGKEYS.RMIN]


def test_a_good_result_passes():
    result, rmin = _processed()
    assert high_q_limit(result)["level"] == 0
    check = low_r(result, rmin)
    assert check["level"] == 0
    assert check["values"]["rms_departure_raw"] < 0.03


def test_an_offset_fails_high_q_and_low_r():
    result, rmin = _processed(lambda q: 0.1 + 0 * q)
    high = high_q_limit(result, point="p")
    assert high["level"] == 1 and high["point"] == "p"
    assert high["values"]["mean_s_minus_1"] == pytest.approx(0.1, abs=0.01)
    assert "does not tend to 1" in high["text"]
    assert low_r(result, rmin)["level"] == 2


def test_a_slow_background_is_caught_at_low_r_although_the_top_hat_removed_it():
    result, rmin = _processed(lambda q: 0.3 * np.exp(-q / 5))
    assert high_q_limit(result)["level"] == 0
    check = low_r(result, rmin)
    assert check["level"] == 2
    # the final D(r) looks fine: the top-hat forced it
    assert check["values"]["rms_departure"] < 0.1



def test_no_r_below_rmin_is_reported():
    result, _ = _processed()
    assert low_r(result, 0.0)["level"] == 1


def test_negative_after_subtraction():
    q = np.linspace(1, 20, 1000)
    sigma = np.full(q.size, 1.0)
    good = np.full(q.size, 5.0)
    assert negative_after_subtraction(q, good, sigma)["level"] == 0
    bad = good.copy()
    bad[800:] = -10.0  # over-subtracted at high q
    check = negative_after_subtraction(q, bad, sigma, point="p")
    assert check["level"] == 2
    assert check["values"]["count"] == 200
    assert "Å⁻¹" in check["text"]
    # chance excursions are not a problem
    noisy = np.random.default_rng(1).normal(0.0, 1.0, q.size) + 1.0
    assert negative_after_subtraction(q, noisy, sigma)["level"] == 0


def test_gain_spread():
    assert gain_spread([100.0, 102.0])["level"] == 0
    assert gain_spread([100.0, 110.0])["level"] == 1
    assert gain_spread([100.0, 150.0])["level"] == 2


def test_entries_are_json():
    result, rmin = _processed()
    entries = [high_q_limit(result), low_r(result, rmin), gain_spread([1.0, 1.0])]
    json.dumps(entries)
    assert summary_line(entries) == {"ok": 3, "warning": 0, "error": 0}


def test_warning_collector():
    collector = WarningCollector()
    log = logging.getLogger("vaxadium.test")
    log.addHandler(collector)
    try:
        log.info("not this")
        log.warning("this")
    finally:
        log.removeHandler(collector)
    (entry,) = collector.entries()
    assert entry["level"] == 1 and entry["text"] == "this"


# --- the 1D path writes the report


def _report(path):
    header, *entries = json.loads(path.read_text())
    assert header["level"] == -1
    return header, entries


def test_the_1d_path_writes_a_report_next_to_the_results(tmp_path):
    cfg = _config(tmp_path, points=2)
    results = run_configuration(cfg)
    header, entries = _report(tmp_path / "results.diagnostics.json")
    assert header["counts"] == summary_line(entries)
    per_point = {(e["header"], e["point"]) for e in entries if e["point"]}
    for point in ("point_00", "point_01"):
        for check in (
            "High-Q limit of S(Q)",
            "Low-r D(r)",
            "Negative intensity after subtraction",
        ):
            assert (check, point) in per_point
    assert any(e["header"] == "Gain across the series" for e in entries)
    assert results.diagnostics == entries


def test_the_report_goes_where_configured(tmp_path):
    cfg = _config(tmp_path)
    cfg.output.diagnostics_filepath = tmp_path / "reports" / "d.json"
    run_configuration(cfg)
    assert (tmp_path / "reports" / "d.json").exists()
    assert not (tmp_path / "results.diagnostics.json").exists()


def test_run_warnings_reach_the_report(tmp_path):
    cfg = _config(tmp_path, sim_density=2.0)  # differs from 2.2 × 0.6
    run_configuration(cfg)
    _, entries = _report(tmp_path / "results.diagnostics.json")
    warnings = [e for e in entries if e["header"] == "Run warning"]
    assert any("simulated at" in e["text"] for e in warnings)


def test_an_over_subtracted_container_is_reported_not_corrected(tmp_path, caplog):
    cfg = _config(tmp_path)
    container = np.full(_data()[1].size, 10.5)  # gain still > 0
    write_patterns(tmp_path / "container.nxs", [_pattern("entry", container)])
    with caplog.at_level(logging.WARNING):
        run_configuration(cfg)
    _, entries = _report(tmp_path / "results.diagnostics.json")
    (negative,) = [
        e for e in entries if e["header"] == "Negative intensity after subtraction"
    ]
    assert negative["level"] == 2
    assert "significantly negative" in caplog.text
