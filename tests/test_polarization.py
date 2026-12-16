"""Polarisation must be divided out exactly once, using the configured factor.

The Thomson cross-section of a partially polarised beam is r_e^2 * P(2θ, χ; f),
with P equal to pyFAI's polarisation factor. Converting to electron units
therefore divides by P once.
"""

import numpy as np
import pytest
from pyFAI.integrator.azimuthal import AzimuthalIntegrator

from vaxadium.configuration import CONFIGKEYS
from vaxadium.constants import DATAKEYS as DKEYS
from vaxadium.physics import polarization_correction
from vaxadium.scaler import iterate

SHAPE = (60, 80)  # deliberately non-square


@pytest.fixture
def integrator():
    ai = AzimuthalIntegrator(
        dist=0.2,
        # Beam just off one edge, so the panel covers a wedge in χ rather than a
        # full quadrant. Over a symmetric quadrant the f-dependent cos2χ term
        # averages away, which would hide a wrong polarisation factor.
        poni1=-0.03,
        poni2=0.16,
        pixel1=4e-3,
        pixel2=4e-3,
    )
    ai.detector.max_shape = SHAPE
    ai.wavelength = 1.6e-11
    return ai


def _two_theta_chi(ai):
    return ai.center_array(SHAPE, unit="2th_rad"), ai.center_array(
        SHAPE, unit="chi_rad"
    )


@pytest.mark.parametrize("factor", [0.0, 0.5, 0.95, 1.0])
def test_polarization_correction_matches_thomson_cross_section(integrator, factor):
    """P(2θ, χ; f) = ½[1 + cos²2θ − f·cos2χ·sin²2θ] (χ = 0 along the polarisation)."""
    tth, chi = _two_theta_chi(integrator)
    expected = 0.5 * (
        1 + np.cos(tth) ** 2 - factor * np.cos(2 * chi) * np.sin(tth) ** 2
    )
    result = polarization_correction(integrator, factor, SHAPE)
    assert result.shape == SHAPE
    np.testing.assert_allclose(result, expected, rtol=1e-6)


def test_fully_polarised_limit_is_the_old_thomson_term(integrator):
    """f = 1 reproduces 1 − sin²2θ·cos²χ, so the χ convention is unchanged."""
    tth, chi = _two_theta_chi(integrator)
    np.testing.assert_allclose(
        polarization_correction(integrator, 1.0, SHAPE),
        1 - np.sin(tth) ** 2 * np.cos(chi) ** 2,
        rtol=1e-6,
        atol=1e-12,
    )


class _Sample:
    @staticmethod
    def path_length_canon(_direction):
        return 100.0  # makes the gain divisor gain * 5 * 1


class _DataCollection:
    def __init__(self, ai, data):
        self.pyfai = ai
        self._data = {DKEYS.SUBCAP: data}


class _Experiment:
    def __init__(self, ai, data):
        self.dc = _DataCollection(ai, data)
        self.sample = _Sample()
        self.mask = None


@pytest.mark.parametrize("factor", [0.5, 0.95])
def test_iterate_divides_polarisation_out_exactly_once(integrator, factor):
    """An isotropic signal scattered by a polarised beam must come back flat."""
    polarization = polarization_correction(integrator, factor, SHAPE)
    level = 3.0
    data = level * polarization  # isotropic signal × Thomson polarisation
    experiment = _Experiment(integrator, data)
    ones = np.ones(SHAPE)
    npts = 50
    radial_range = (6.5, 37.0)
    q = np.linspace(*radial_range, npts)

    _, numerator, _ = iterate(
        1,
        experiment,
        0.2,  # gain * 5 * path/100 == 1, so the data are not rescaled
        q,
        np.zeros(SHAPE),  # no simulated component to subtract
        ones,  # detector transmission correction
        ones,  # sample attenuation correction
        polarization,
        0.0,
        {CONFIGKEYS.POLARIZATION: factor},
        npts,
        radial_range,
    )

    populated = np.isfinite(numerator) & (numerator != 0)
    assert populated.sum() > npts // 2
    np.testing.assert_allclose(numerator[populated], level, rtol=1e-3)
