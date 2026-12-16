import math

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
