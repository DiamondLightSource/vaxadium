import numpy as np
import pytest
import xraydb

from vaxadium.physics import (
    atom_number_density,
    g0_minus_one,
    krogh_moe_sum_from_formula,
    kronecker_delta,
    thomson_dscs,
)


def test_g0_minus_one():
    assert g0_minus_one("H") == pytest.approx(1)
    assert g0_minus_one("H10") == pytest.approx(1)
    assert g0_minus_one("HHe") == pytest.approx(9 / 5)


def test_atom_number_density():
    assert atom_number_density("C", 12.01) == pytest.approx(6.022e23 * 1e6, rel=1e-3)
    assert atom_number_density("W", 19.3) == pytest.approx(6.319e28, 1e-3)
    assert atom_number_density("H", 4) / atom_number_density("C", 4) == pytest.approx(
        xraydb.atomic_mass("C") / xraydb.atomic_mass("H")
    )
    assert atom_number_density("H2O", 0.99820) == pytest.approx(33.3679e27 * 3, 1e-3)


def test_krogh_moe_sum_from_formula():
    assert krogh_moe_sum_from_formula(19.943, "C") == pytest.approx(
        -2 * 6**2 * np.pi**2, rel=1e-3
    )
    # obviously this is the answer: -ci * cj * delta * zi * zj / num_atoms ** 3
    summation = (
        (-1 * 1 * 1 * 82.0 * 82.0 / 9)
        + (-2 * 1 * 2 * 8 * 82 / 9)
        + (-2 * 2 * 1 * 8 * 8 / 9)
    )
    assert krogh_moe_sum_from_formula(13.2399208, "PbO2") == pytest.approx(
        2 * np.pi**2 * 0.1 * summation
    )


@pytest.mark.parametrize("i,j,result", [(0, 0, 1), (0, 1, 0), (10, 12, 0), (-1, -1, 1)])
def test_kronecker_delta(i, j, result):
    assert kronecker_delta(i, j) == result


@pytest.mark.parametrize(
    "theta, phi, result",
    [
        (0, 0, 1.0),
        (np.pi, np.pi, 1.0),
        (np.pi / 2, 0, 0.00),
        (1, 2, (1 - np.sin(1) * np.sin(1) * np.cos(2) * np.cos(2))),
    ],
)
def test_thomson_dscs_single_point(theta, phi, result):
    assert thomson_dscs(theta, phi) == pytest.approx(result, rel=1e-4)


def test_thomson_dscs():
    x = np.arange(0, 5, 0.1)
    assert thomson_dscs(x, 0) == pytest.approx((1 - np.sin(x) ** 2), rel=1e-3)
