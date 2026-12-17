"""Diagnostics of the processed results (decision 12: report, never tune).

vaxadium has no knobs to make a bad result look good: no container or
background scale, no fudge factors. Instead these checks say when a result
should not be trusted, and why. They never change the result and never stop
the run.

Each check returns an entry in the format of the other diagnostics checks
(:class:`vaxadium.checks.basechecker.Checker`): ``level`` 0 (fine), 1 (look at
this) or 2 (do not trust the result), ``header``, ``text`` and ``summary``,
plus ``point`` (which sample point, if per point) and ``values`` (the numbers
behind the verdict, for scripts).

The limits are fixed here, not configurable: they decide what is reported,
not what is computed.
"""

import logging
from typing import Dict, List, Optional, Sequence

import numpy as np

from vaxadium.core.fourier import FT_qtor

#: Where S(Q) should have reached 1: the top fifth of the measured Q range
HIGH_Q_FRACTION = 0.2
#: |mean S(Q) − 1| there (before the top-hat, which would hide it)
HIGH_Q_LIMITS = (0.05, 0.2)
#: RMS departure of D(r) from −4πρ₀r below rmin, relative to 4πρ₀·rmin,
#: before the top-hat (a hard-sphere model with Q to 30 Å⁻¹ gives 1.6%)
LOW_R_LIMITS = (0.1, 0.3)
#: Fraction of points more than 3σ below zero after the subtractions
#: (0.13% expected by chance)
NEGATIVE_LIMITS = (0.01, 0.1)
NEGATIVE_SIGMA = 3.0
#: Relative spread (max/min − 1) of the gain across the points of a series,
#: whose relative scale is fixed by I0 (decision 11)
GAIN_SPREAD_LIMITS = (0.05, 0.2)


def _level(value: float, limits: Sequence[float]) -> int:
    if not np.isfinite(value):
        return 2
    return int(value > limits[0]) + int(value > limits[1])


def _entry(header, level, text, summary, values, point=None) -> dict:
    return {
        "level": level,
        "header": header,
        "text": text,
        "summary": summary,
        "point": point,
        "values": {k: _plain(v) for k, v in values.items()},
    }


def _plain(v):
    if isinstance(v, (np.floating, np.integer)):
        return v.item()
    if isinstance(v, np.ndarray):
        return v.tolist()
    return v


def high_q_limit(result, point=None) -> dict:
    """S(Q) should tend to 1 at high Q. A residual offset means the
    normalisation, a subtraction or the simulation is off; the top-hat would
    hide it in the final S(Q), so the check is on S(Q) before it."""
    q, s_minus_1 = np.asarray(result.q_inst), np.asarray(result.dscs)
    lo = q[-1] - HIGH_Q_FRACTION * (q[-1] - q[0])
    window = q >= lo
    mean = float(np.mean(s_minus_1[window]))
    slope = float(np.polyfit(q[window], s_minus_1[window], 1)[0])
    level = _level(abs(mean), HIGH_Q_LIMITS)
    q_range = f"{lo:.1f}–{q[-1]:.1f} Å⁻¹"
    text = (
        f"S(Q) tends to 1 at high Q (mean S(Q) − 1 = {mean:+.3f}, {q_range})"
        if level == 0
        else f"S(Q) does not tend to 1 at high Q: mean S(Q) − 1 = {mean:+.3f}"
        f" over {q_range}"
    )
    summary = (
        f"mean S(Q) − 1 over {q_range}: {mean:+.4f} (limits ±{HIGH_Q_LIMITS[0]},"
        f" ±{HIGH_Q_LIMITS[1]}); slope {slope:+.2e} Å. Before the top-hat."
    )
    values = {"q_min": lo, "q_max": q[-1], "mean_s_minus_1": mean, "slope": slope}
    return _entry("High-Q limit of S(Q)", level, text, summary, values, point)


def low_r(result, rmin: float, point=None) -> dict:
    """Below the shortest interatomic distance (rmin), D(r) = 4πρ₀r(g(r) − 1)
    must follow −4πρ₀r. Judged on the data *before* the top-hat: the top-hat
    forces the final D(r) there (it stays within ~5% whatever the data), so
    only the data before it show an offset or a slowly varying background
    that the top-hat then removed. The final departure is reported too."""
    r = np.asarray(result.r)
    below = (r > 0) & (r < rmin)
    rho = result.rho
    if not below.any():
        return _entry(
            "Low-r D(r)",
            1,
            f"no r below rmin ({rmin} Å) to check",
            "",
            {"rmin": rmin},
            point,
        )
    rb = r[below]
    line = -4 * np.pi * rho * rb
    scale = 4 * np.pi * rho * rmin
    h_raw = FT_qtor(result.q_inst, result.dscs, rho, rb) / result.g0_minus_1
    raw = 4 * np.pi * rho * rb * h_raw
    final = np.asarray(result.dofr)[below]
    dev_raw = float(np.sqrt(np.mean((raw - line) ** 2)) / scale)
    dev = float(np.sqrt(np.mean((final - line) ** 2)) / scale)
    level = _level(dev_raw, LOW_R_LIMITS)
    text = (
        f"D(r) follows −4πρ₀r below {rmin} Å (RMS departure {dev_raw:.1%}"
        " before the top-hat)"
        if level == 0
        else f"D(r) departs from −4πρ₀r below {rmin} Å by {dev_raw:.0%} (RMS)"
        " before the top-hat, which removed it: an offset or slowly varying"
        " error in S(Q)"
    )
    summary = (
        f"RMS departure from −4πρ₀r for r < {rmin} Å, relative to 4πρ₀·rmin"
        f" = {scale:.3g} Å⁻²: before the top-hat {dev_raw:.2%}, final {dev:.2%}"
        f" (limits {LOW_R_LIMITS[0]:.0%}, {LOW_R_LIMITS[1]:.0%}, before the"
        " top-hat)."
    )
    values = {"rmin": rmin, "rms_departure_raw": dev_raw, "rms_departure": dev}
    return _entry("Low-r D(r)", level, text, summary, values, point)


def negative_after_subtraction(
    q: np.ndarray, value: np.ndarray, sigma: np.ndarray, point=None
) -> dict:
    """The sample's scattering after the background and container
    subtractions cannot be negative. Significantly negative points mean an
    over-subtraction: a wrong I0, transmission, or container."""
    ok = np.isfinite(value) & np.isfinite(sigma) & (sigma > 0)
    z = value[ok] / sigma[ok]
    negative = z < -NEGATIVE_SIGMA
    fraction = float(negative.mean()) if z.size else float("nan")
    level = _level(fraction, NEGATIVE_LIMITS)
    q_neg = q[ok][negative]
    where = (
        f" ({q_neg.min():.2f}–{q_neg.max():.2f} Å⁻¹, worst {z.min():.1f}σ)"
        if negative.any()
        else ""
    )
    text = (
        "No significantly negative intensity after the subtractions"
        if level == 0
        else f"{fraction:.1%} of the points are significantly negative after"
        f" the subtractions{where}"
    )
    summary = (
        f"{int(negative.sum())} of {z.size} points below −{NEGATIVE_SIGMA:g}σ"
        f"{where} (limits {NEGATIVE_LIMITS[0]:.0%}, {NEGATIVE_LIMITS[1]:.0%})."
    )
    values = {
        "fraction": fraction,
        "count": int(negative.sum()),
        "points": int(z.size),
        "lowest_sigma": float(z.min()) if z.size else None,
    }
    return _entry(
        "Negative intensity after subtraction", level, text, summary, values, point
    )


def gain_spread(gains: Sequence[float]) -> dict:
    """The points of a series share I0-anchored scales, so their gains should
    agree."""
    gains = np.asarray(gains, float)
    spread = float(gains.max() / gains.min() - 1)
    level = _level(spread, GAIN_SPREAD_LIMITS)
    text = (
        f"The gains of the {gains.size} points agree (spread {spread:.1%})"
        if level == 0
        else f"The gains of the {gains.size} points differ by {spread:.1%}"
    )
    summary = (
        f"gain min {gains.min():.4g}, max {gains.max():.4g}"
        f" (limits {GAIN_SPREAD_LIMITS[0]:.0%}, {GAIN_SPREAD_LIMITS[1]:.0%})."
    )
    values = {"gains": gains, "spread": spread}
    return _entry("Gain across the series", level, text, summary, values)


def result_checks(results, rmin: float, labels: Optional[List[str]] = None):
    """Every check of a ScaledResultsCollection, per point and across points"""
    entries = []
    for i, result in enumerate(results.results):
        point = labels[i] if labels else i
        entries.append(high_q_limit(result, point))
        entries.append(low_r(result, rmin, point))
        subtracted = getattr(result, "subtracted", None)
        if subtracted is not None:
            entries.append(negative_after_subtraction(*subtracted, point=point))
    gains = [getattr(r, "gain", None) for r in results.results]
    if len(gains) > 1 and all(g is not None for g in gains):
        entries.append(gain_spread(gains))
    return entries


class WarningCollector(logging.Handler):
    """Collects the warnings logged during a run, so that they reach the
    report as well as the log"""

    def __init__(self):
        super().__init__(level=logging.WARNING)
        self.records: List[logging.LogRecord] = []

    def emit(self, record):
        self.records.append(record)

    def entries(self) -> List[dict]:
        return [
            _entry(
                "Run warning",
                1,
                r.getMessage(),
                f"logged by {r.name}",
                {"logger": r.name},
            )
            for r in self.records
        ]


def summary_line(entries: List[dict]) -> Dict[str, int]:
    """How many entries at each level"""
    counts = {"ok": 0, "warning": 0, "error": 0}
    for e in entries:
        counts[("ok", "warning", "error")[e["level"]]] += 1
    return counts
