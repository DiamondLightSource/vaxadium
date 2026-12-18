"""The counting response of a photon-counting pixel (R(E) v2)."""

import logging
from types import SimpleNamespace

import numpy as np
import pytest

from vaxadium.build import counting_settings
from vaxadium.counting import CountingModel
from vaxadium.physics import detector_efficiency, efficiency_ratio

EIGER = ("CdTe", 5.85, 0.75, 38.35)  # material, density, thickness (mm), threshold
FAST = {"photons": 4000}  # enough for the trends tested here


def test_absorption_only_reproduces_the_absorption_model():
    model = CountingModel(*EIGER, photons=20000, absorption_only=True)
    energy = np.array([40.0, 50.0, 60.0, 70.0, 76.69])
    for cos_a in (1.0, 0.7):
        expected = detector_efficiency("CdTe", 5.85, 0.75, energy, cos_a)
        # binomial standard error at 20000 photons is at most 0.0035
        np.testing.assert_allclose(model.response(energy, cos_a), expected, atol=0.01)
    assert model.response(37.0) == 0.0  # below the threshold


def test_the_ratio_is_one_at_the_beam_energy():
    ratio = CountingModel(*EIGER, **FAST).ratio(76.69)
    assert ratio(76.69) == pytest.approx(1.0)
    assert ratio(30.0) == 0.0


def test_fluorescence_escape_loses_photons_below_threshold_plus_cd_k_alpha():
    """Without charge sharing or noise, a photon whose Cd Kα (23.2 keV)
    escapes its pixel is lost below 38.35 + 23.2 = 61.5 keV and still counted
    above: the response jumps there (and again at the Te lines)"""
    model = CountingModel(*EIGER, charge_cloud_um=0.0, threshold_noise_kev=0.0, **FAST)
    below, above = model.response([58.0, 70.0])
    eps = detector_efficiency("CdTe", 5.85, 0.75, np.array([58.0, 70.0]))
    assert below / eps[0] < 0.65  # about half the absorbed photons lose their K X-ray
    assert above / eps[1] > 0.9


def test_counting_is_far_below_absorption_just_above_the_threshold():
    """v1 counts nearly every 46 keV photon (relative to E0); the counting
    model only a fraction: fluorescence escape and charge sharing"""
    counting = efficiency_ratio(*EIGER[:3], 76.69, threshold_kev=38.35, counting=FAST)
    absorption = efficiency_ratio(*EIGER[:3], 76.69, threshold_kev=38.35)
    assert counting(46.0) < 0.6 * absorption(46.0)
    # close to the beam energy the two agree to a few percent
    assert counting(75.0) == pytest.approx(absorption(75.0), rel=0.05)


def test_the_same_model_gives_the_same_response():
    a = CountingModel(*EIGER, **FAST, seed=3).response([45.0, 65.0])
    b = CountingModel(*EIGER, **FAST, seed=3).response([45.0, 65.0])
    np.testing.assert_array_equal(a, b)


def test_the_counting_response_needs_the_threshold():
    with pytest.raises(ValueError, match="threshold"):
        efficiency_ratio(*EIGER[:3], 76.69, counting=FAST)


def _detector(**kwargs):
    base = dict(
        response="counting",
        sensor_threshold=38.35,
        pixel_size=0.075,
        pixel_size_units="mm",
        charge_cloud=12.0,
        charge_cloud_units="um",
        threshold_noise=800.0,
        threshold_noise_units="eV",
    )
    return SimpleNamespace(**{**base, **kwargs})


def test_counting_settings_in_canonical_units():
    assert counting_settings(_detector()) == pytest.approx(
        {"pixel_size_um": 75.0, "charge_cloud_um": 12.0, "threshold_noise_kev": 0.8}
    )


def test_counting_settings_none_for_absorption_or_without_threshold(caplog):
    assert counting_settings(_detector(response="absorption")) is None
    with caplog.at_level(logging.WARNING):
        assert counting_settings(_detector(sensor_threshold=None)) is None
    assert "threshold is unknown" in caplog.text


def test_1d_data_treatment_uses_the_counting_response(caplog):
    from i15_1_processing_configuration.reduced_pattern import (
        AppliedCorrections,
        DetectorEfficiency,
        ReducedPattern,
    )
    from vaxadium.oned import data_treatment

    pattern = ReducedPattern(
        two_theta=np.array([1.0, 2.0]),
        intensity=np.ones(2),
        sigma=np.ones(2),
        wavelength=0.16167,
        applied=AppliedCorrections(
            polarization_factor=0.95,
            detector_efficiency=DetectorEfficiency(
                "CdTe", 0.75, 5.85, 76.69, "total", 38.35
            ),
        ),
    )
    _, v1 = data_treatment(pattern)
    _, v2 = data_treatment(pattern, {**FAST, "charge_cloud_um": 10.0})
    assert v2(76.69) == pytest.approx(1.0)
    assert v2(46.0) < 0.6 * v1(46.0)
    # no threshold recorded: the counting model cannot be used, v1 is
    pattern.applied.detector_efficiency = DetectorEfficiency(
        "CdTe", 0.75, 5.85, 76.69, "total"
    )
    with caplog.at_level(logging.WARNING):
        _, fallback = data_treatment(pattern, FAST)
    assert fallback(46.0) == pytest.approx(v1(46.0), rel=0.05)
    assert "record no detector threshold" in caplog.text


def _line_sim(path, line):
    """Elastic scattering (76–78 keV) plus a 46–48 keV line, above the
    threshold, ``line`` times as strong"""
    from vaxadium.shell import ShellSimulation

    from .shell_files import solid_angles, write_shell_file
    from .test_simulation import PHI, TTH, E

    centres = lambda e: 0.5 * (e[:-1] + e[1:])  # noqa: E731
    tth, _ = np.meshgrid(centres(TTH), centres(PHI), indexing="ij")
    expected = 1e-3 * (1 + np.exp(-tth / 20)) * solid_angles(TTH, PHI, True) * 1e13
    counts = np.zeros(tth.shape + (E.size - 1,))
    counts[..., 38] = np.rint(expected)
    counts[..., 23] = np.rint(line * expected)
    write_shell_file(path, counts, TTH, PHI, E, fold=True, photons=10**13)
    return ShellSimulation.read(path)


def test_2d_model_counts_a_line_above_the_threshold_less(tmp_path):
    from vaxadium.simulation import ShellModel

    from .test_simulation import _attenuators, _beam

    with_line = _line_sim(tmp_path / "a.nxs", 0.3)
    without = _line_sim(tmp_path / "b.nxs", 0.0)
    pixels = (np.full(3, 31.0), np.array([10.0, 45.0, 80.0]), np.ones(3))

    def line_part(counting):
        def model(sim):
            sensor = ("CdTe", 5.85, 0.75)
            return ShellModel(
                sim,
                None,
                _attenuators(),
                _beam(),
                4,
                0.95,
                sensor,
                (1.0,),
                38.35,
                counting,
            )

        return model(with_line)(*pixels) - model(without)(*pixels)

    v1, v2 = line_part(None), line_part(FAST)
    assert np.all(v1 > 0)
    assert np.all(v2 < 0.6 * v1)


@pytest.mark.parametrize("energy, dectris", [(40.0, 70), (60.0, 73), (100.0, 43)])
def test_default_charge_cloud_reproduces_dectris_quantum_efficiency(energy, dectris):
    """The EIGER2 CdTe's quantum efficiency with the threshold at half the
    energy (Donath et al., J. Synchrotron Rad. 30, 723 (2023), Fig. 3, read to
    about ±2%) from the default 8 µm charge cloud"""
    model = CountingModel("CdTe", 5.85, 0.75, energy / 2, photons=20000)
    nodes, values = model.table(1.0, top_kev=energy + 1)
    assert 100 * np.interp(energy, nodes, values) == pytest.approx(dectris, abs=3)
