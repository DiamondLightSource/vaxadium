import math

import numpy as np
import xraydb

from vaxadium.constants import PHYSICAL


def g0_minus_one(chemical_formula):
    material_dict = xraydb.chemparse(chemical_formula)
    numerator = 0.0
    denominator = 0.0
    for label, number in material_dict.items():
        z = xraydb.atomic_number(label)
        increment = number * z
        numerator += increment
        denominator += increment**2
    return numerator**2 / denominator


def atom_number_density(chemical_formula, mass_density):
    material_dict = xraydb.chemparse(chemical_formula)
    total_atoms = sum([x for x in material_dict.values()])
    molar_mass = sum([xraydb.atomic_mass(x) * v for x, v in material_dict.items()])
    mol_per_cm3 = mass_density / molar_mass
    mol_per_m3 = mol_per_cm3 * 1e6
    atoms_per_m3 = PHYSICAL.AVAGADRO.magnitude * mol_per_m3 * total_atoms
    return atoms_per_m3


def krogh_moe_sum_from_formula(mass_density, chemical_formula, delta=0.0):
    number_density = atom_number_density(chemical_formula, mass_density)
    material_dict = xraydb.chemparse(chemical_formula)
    total_atoms = float(sum([x for x in material_dict.values()]))
    fractions = {xraydb.atomic_number(k): v for k, v in material_dict.items()}
    summation = 0.0

    for zi, ci in fractions.items():
        for zj, cj in fractions.items():
            summation += (
                (2 - kronecker_delta(zi, zj))
                * ci
                * cj
                * (-zi * zj + delta)
                / total_atoms**2
            )
            if zi == zj:
                break

    km = 2 * math.pi * math.pi * number_density * summation / 1e30
    return km


def kronecker_delta(i, j):
    return 1 if (i == j) else 0


def polarization_correction(ai, factor, shape=None):
    """Polarisation factor P(2θ, χ; f) for every pixel.

    The Thomson cross-section of a partially polarised beam is r_e² · P, with
    P = ½[1 + cos²2θ − f·cos2χ·sin²2θ] (χ = 0 along the polarisation
    direction). Dividing by this once converts to electron units.
    """
    return ai.polarization(shape=shape, factor=factor)


def detector_efficiency(
    material,
    density,
    thickness_mm,
    energy_kev,
    cos_incidence=1.0,
    cross_section="total",
):
    """Fraction of photons stopped in a sensor: 1 − exp(−μ(E) t / cos α).

    Beer–Lambert, as eiger-correction applies at the beam energy. ``density``
    in g/cm³; ``cross_section`` is "total" or "photo" (xraydb's ``kind``), and
    must match how the data were corrected. ``energy_kev`` and
    ``cos_incidence`` broadcast against each other.
    """
    energy_ev = np.asarray(energy_kev, dtype=float) * 1000
    mu = np.vectorize(
        lambda e: (
            xraydb.material_mu(material, e, density, kind=cross_section)
            if e > 0
            else np.inf
        )  # zero energy: absorbed at once
    )(
        energy_ev
    )  # 1/cm
    path_cm = thickness_mm / 10 / np.asarray(cos_incidence, dtype=float)
    return 1 - np.exp(-mu * path_cm)


def efficiency_ratio(
    material,
    density,
    thickness_mm,
    beam_energy_kev,
    cos_incidence=1.0,
    cross_section="total",
    threshold_kev=None,
    counting=None,
):
    """R(E)/ε(E₀) as a function of energy (keV), for weighting a simulation's
    energy bins (vaxadium plan §2.4).

    The data were divided by the sensor efficiency at the beam energy E₀, as if
    every photon had that energy. A photon of energy E is really counted with
    probability R(E). Weighting the simulation by R(E)/ε(E₀) puts it on the same
    footing as the data. With R the same Beer–Lambert model as ε (v1), the
    ratio is exactly 1 at E₀; only the energy dependence (e.g. Compton, at
    lower energy, is detected more efficiently) remains.

    ``threshold_kev``, the detector's lower energy threshold: photons below
    it are not counted at all, so R(E) = 0 there.

    ``counting`` (v2): the pixel's settings for
    :class:`vaxadium.counting.CountingModel` (``pixel_size_um``,
    ``charge_cloud_um``, ``threshold_noise_kev``). R then includes fluorescence
    escape and charge sharing near the threshold, and the weighting is
    R(E, α)/R(E₀, α): 1 at E₀, the absolute counting efficiency at E₀ being
    the data's normalisation. It needs ``threshold_kev``. Without it (v1), R is
    the same Beer–Lambert model as ε with a sharp cut at the threshold.
    """
    if counting is not None:
        if threshold_kev is None:
            raise ValueError("the counting response needs the detector threshold")
        from vaxadium.counting import CountingModel

        model = CountingModel(
            material,
            float(density),
            float(thickness_mm),
            float(threshold_kev),
            **counting,
        )
        return model.ratio(beam_energy_kev, float(np.mean(cos_incidence)))

    eps0 = detector_efficiency(
        material, density, thickness_mm, beam_energy_kev, cos_incidence, cross_section
    )

    def ratio(energy_kev):
        result = (
            detector_efficiency(
                material,
                density,
                thickness_mm,
                energy_kev,
                cos_incidence,
                cross_section,
            )
            / eps0
        )
        if threshold_kev is not None:
            result = np.where(np.asarray(energy_kev) < threshold_kev, 0.0, result)
        return result

    return ratio
