import pytest

import numpy as np

from vaxadium.physics import g0_minus_one, atom_number_density, krogh_moe_sum, krogh_moe_sum_from_formula, kronecker_delta, thomson_dscs

def test_g0_minus_one():
    assert g0_minus_one('H') == pytest.approx(1)
    assert g0_minus_one('H10') == pytest.approx(1)
    assert g0_minus_one('HHe') == pytest.approx(9/5)

def test_atom_number_density():
    assert atom_number_density('C', 12.01) == pytest.approx(6.022e23 * 1e6, rel=1e-3)
    assert atom_number_density('W', 19.3) == pytest.approx(6.319449e+28)
    assert atom_number_density('H', 4)/atom_number_density('C', 4) == pytest.approx(12.01/1.01)
    assert atom_number_density('H2O', 0.99820) == pytest.approx(33.3679e27 * 3, rel=1e-3)

def test_krogh_moe_sum():
    assert krogh_moe_sum(1e30, [(6,1)]) == pytest.approx(-2 * 6**2 * np.pi**2)
    assert krogh_moe_sum(1e30, [(6,0.2), (1, 0.8)]) == pytest.approx(-(6*6*0.2*0.2 + 2*6*0.8*0.2 + 0.8*0.8 ) * np.pi * np.pi * 2)

def test_krogh_moe_sum_from_formula():
    assert krogh_moe_sum_from_formula(19.943, 'C') == pytest.approx(-2 * 6**2 * np.pi**2, rel=1e-3)
    assert krogh_moe_sum_from_formula(10, 'Nb3O7') == pytest.approx(krogh_moe_sum(atom_number_density('Nb3O7',10), [(41,0.3), (8,0.7)]))

@pytest.mark.parametrize("i,j,result",[(0,0,1),
                                       (0,1,0),
                                       (10,12,0),
                                       (-1,-1,1)])
def test_kronecker_delta(i,j,result):
    assert kronecker_delta(i,j) == result

@pytest.mark.parametrize("theta, phi, result",[(0, 0, 0.07940),
                                               (np.pi, np.pi, 0.07940),
                                               (np.pi/2, 0, 0.00),
                                               (1, 2, (1-np.sin(1)*np.sin(1)*np.cos(2)*np.cos(2))*0.07940)])
def test_thomson_dscs_single_point(theta, phi, result):
    assert thomson_dscs(theta, phi) == pytest.approx(result, rel = 1e-4)

def test_thomson_dscs():
    x = np.arange(0,5,0.1)
    assert thomson_dscs(x,0) == pytest.approx(0.0794 * (1-np.sin(x)**2), rel=1e-3)
