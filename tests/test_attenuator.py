import math

import pytest
import xraydb

from vaxadium.constants import KEYS
from vaxadium.transmission.attenuator import Attenuator


# Test semicircular_path class function
def test_semicircular_path_upstream():
    assert Attenuator.semicircular_path(20.0, [-20.0, 12.0]) == 0.0


def test_semicircular_path_above():
    assert Attenuator.semicircular_path(20.0, [12.0, 25]) == 0.0


def test_semicircular_path_downstream():
    assert Attenuator.semicircular_path(20.0, [25, 12.0]) == 32.0


def test_semicircular_path_inside():
    assert Attenuator.semicircular_path(20.0, [5.0, 12.0]) == 21.0


# Path length tests. coordinates are (y, z), with z beam distance along the beam
def test_path_length_upstream(attenuator):
    assert attenuator.path_length_canon([0.15, -0.30]) == pytest.approx(0.0)


def test_path_length_above(attenuator):
    assert attenuator.path_length_canon([0.30, 0.15]) == pytest.approx(0.0)


def test_path_length_inside1(attenuator):
    assert attenuator.path_length_canon([0.20, 0.07]) == pytest.approx(0.22)


def test_path_length_downstream1(attenuator):
    assert attenuator.path_length_canon([0.20, 0.30]) == pytest.approx(0.30)


def test_path_length_inside_up(attenuator):
    assert attenuator.path_length_canon([0.07, -0.20]) == pytest.approx(0.04)


def test_path_length_within(attenuator):
    assert attenuator.path_length_canon([0.07, 0.07]) == pytest.approx(
        0.24 - 0.0176**0.5
    )


def test_path_length_inside_down(attenuator):
    assert attenuator.path_length_canon([0.07, 0.20]) == pytest.approx(
        0.24 - 0.0176**0.5 + 0.20 - 0.0176**0.5
    )


# Unaligned beam test
def test_path_length_2d(attenuator):
    ali_path = attenuator.path_length_2d([0.0, 0.070, 0.200], [0.0, 0.0, 1.0])
    rot_path = attenuator.path_length_2d([0.0, -0.176, -0.118], [0.0, -0.6, -0.8])
    assert ali_path == pytest.approx(rot_path)


# Transmission calculation test; along the beam and in the plane
@pytest.mark.parametrize(
    "coords,beam_dir",
    [
        ([0.0, 0.07, 0.20], [0.0, 0.00, 1.00]),
        ([0.0, -0.176, -0.118], [0.0, -0.600, -0.800]),
    ],
)
def test_half_trans_beam(attenuator, beam, material, density, coords, beam_dir):
    ali_path = attenuator.path_length_2d(coords, beam_dir)
    mu = xraydb.material_mu(material, beam.energy * 1000, density)
    target_trans = math.exp(-mu * ali_path)
    ht = attenuator.half_trans(coords, beam_dir)

    assert ht == pytest.approx(target_trans)


# Out of plane scattering
def test_half_trans_outplane(attenuator, material, beam, density):
    coords = [0.0, -0.176, -0.118]
    beam_dir = [-8.0 / 17.0, -9.0 / 17.0, -12.0 / 17.0]
    in_plane_dir = [0.0, -3.0 / 5.0, -4.0 / 5.0]
    in_plane_path = attenuator.path_length_2d(coords, in_plane_dir)
    mu = xraydb.material_mu(material, beam.energy * 1000, density)
    sec_factor = 1 / ((9.0 / 17) ** 2 + (12.0 / 17) ** 2) ** 0.5

    target_trans = math.exp(-mu * in_plane_path * sec_factor)

    ht = attenuator.half_trans(coords, beam_dir)
    assert ht == pytest.approx(target_trans)


# Full scattering test
def test_transmission(attenuator, material, beam, density):
    coords = [0.0, -0.176, -0.118]
    beam_dir = [0.0, 0.0, 1.0]
    scattering_dir = [8.0 / 17.0, 9.0 / 17.0, 12.0 / 17.0]
    mu = xraydb.material_mu(material, beam.energy * 1000, density)

    in_plane_dir = [0.0, -3.0 / 5.0, -4.0 / 5.0]
    in_plane_path = attenuator.path_length_2d(coords, in_plane_dir)
    sec_factor = 1 / ((9.0 / 17) ** 2 + (12.0 / 17) ** 2) ** 0.5

    out_trans = math.exp(-mu * in_plane_path * sec_factor)

    beam_path = attenuator.path_length_2d(coords, beam_dir)
    beam_trans = math.exp(-mu * beam_path)

    target_trans = out_trans * beam_trans

    trans = attenuator.transmission(coords, beam_dir, scattering_dir)
    assert trans == pytest.approx(target_trans, 1e-5)


# test chemical formula works correctly
def test_chemical_formula_parsing(beam):
    attenuator1 = Attenuator(
        {
            KEYS.SAMPLEn_RINNER.format(""): 0.0,
            KEYS.SAMPLEn_ROUTER.format(""): 1.0,
            KEYS.SAMPLEn_CHEMICAL_FORMULA.format(""): "LaB6",
            KEYS.SAMPLEn_DENSITY.format(""): 2.25,
            KEYS.SAMPLEn_VOLUME_FRACTION.format(""): 1,
            KEYS.BEAM: beam,
        }
    )
    attenuator2 = Attenuator(
        {
            KEYS.SAMPLEn_RINNER.format(""): 0.0,
            KEYS.SAMPLEn_ROUTER.format(""): 1.0,
            KEYS.SAMPLEn_CHEMICAL_FORMULA.format(""): "La4B24",
            KEYS.SAMPLEn_DENSITY.format(""): 2.25,
            KEYS.SAMPLEn_VOLUME_FRACTION.format(""): 1,
            KEYS.BEAM: beam,
        }
    )
    assert attenuator1.mu == pytest.approx(attenuator2.mu)
