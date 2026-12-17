"""vaxadium's sensor efficiency agrees with eiger-correction's (plan §2.2).

The data are divided by eiger-correction's efficiency at the beam energy
(xraylib CS_Total_CP, Beer–Lambert at each pixel's incidence, through pyFAI's
calc_transmission), and vaxadium weights the simulation by its own
R(E)/ε(E₀) (:func:`vaxadium.physics.detector_efficiency`, xraydb). The two
are separate implementations of one model, recorded in the contract's
``applied/detector_efficiency``; a mismatch at E₀ would scale the subtracted
simulation against the data. This test pins the agreement.
"""

import numpy as np
import pytest
from pyFAI.detectors import detector_factory
from pyFAI.integrator.azimuthal import AzimuthalIntegrator

from vaxadium.physics import detector_efficiency

xraylib = pytest.importorskip("xraylib")

#: The I15-1 EIGER2 X CdTe 500K sensor
MATERIAL, DENSITY, THICKNESS_MM = "CdTe", 5.85, 0.75
ENERGIES = (40.0, 65.6, 76.69)  # the I15-1 energies


def eiger_correction_efficiency(energy_kev, cos_incidence=1.0):
    """eiger-correction's model (PhysicalModel): mu from xraylib's total
    cross-section, t0 = exp(-mu t), and 1 - t0**(1/cos(alpha)) per pixel"""
    cross_section = np.vectorize(lambda e: xraylib.CS_Total_CP(MATERIAL, float(e)))
    mu = cross_section(energy_kev) * DENSITY  # 1/cm
    t0 = np.exp(-mu * THICKNESS_MM / 10)
    return 1 - t0 ** (1 / np.asarray(cos_incidence, dtype=float))


@pytest.mark.parametrize("energy", ENERGIES)
@pytest.mark.parametrize("cos_incidence", [1.0, 0.9, 0.7])
def test_the_efficiencies_agree(energy, cos_incidence):
    ours = detector_efficiency(
        MATERIAL, DENSITY, THICKNESS_MM, energy, cos_incidence, "total"
    )
    assert float(ours) == pytest.approx(
        float(eiger_correction_efficiency(energy, cos_incidence)), rel=1e-4
    )


def test_they_agree_across_the_simulated_energies():
    """R(E) weights every simulated energy bin, so the models should agree
    away from E₀ too"""
    energies = np.linspace(20.0, 80.0, 61)
    ours = detector_efficiency(MATERIAL, DENSITY, THICKNESS_MM, energies, 1.0)
    np.testing.assert_allclose(ours, eiger_correction_efficiency(energies), rtol=1e-3)


def test_pyfai_transmission_is_oblique_beer_lambert():
    """eiger-correction's per-pixel absorption is
    calc_transmission(t0) * (1 - t0); that is 1 - exp(-mu t / cos(alpha))"""
    ai = AzimuthalIntegrator(
        dist=0.25,
        poni1=-0.1,  # the point of normal incidence far off the sensor
        poni2=0.0385,
        wavelength=12.398419843320026 / 76.69 * 1e-10,
        detector=detector_factory("Eiger2CdTe_500k"),
    )
    shape = ai.detector.shape
    t0 = 1 - float(eiger_correction_efficiency(76.69))
    absorption = ai.calc_transmission(t0, shape=shape) * (1 - t0)
    d1, d2 = np.indices(shape)
    cos_alpha = ai.cos_incidence(d1, d2)
    assert cos_alpha.min() < 0.95  # the test covers oblique incidence
    np.testing.assert_allclose(
        absorption,
        detector_efficiency(MATERIAL, DENSITY, THICKNESS_MM, 76.69, cos_alpha),
        rtol=1e-4,
    )
