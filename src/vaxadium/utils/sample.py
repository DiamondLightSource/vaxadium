import logging

import numpy as np
import xraydb

logger = logging.getLogger(__name__)


def convert_mass_fractions_to_formula(atoms, mass_fractions):
    logging.debug(
        "convert mass fractions to formula: {}; {}".format(atoms, mass_fractions)
    )
    atomic_weights = [xraydb.atomic_mass(x) for x in atoms]
    molar_fractions = np.array(
        [mass / weight for (weight, mass) in zip(atomic_weights, mass_fractions)]
    )
    formula = [
        "{}{:.5f}".format(sym, num)
        for (sym, num) in zip(atoms, molar_fractions / molar_fractions.min())
    ]
    return formula


def convert_formula_to_mass_fractions(chemical_formula):
    material_dict = xraydb.chemparse(chemical_formula)
    mass_dict = {k: xraydb.atomic_mass(k) * v for k, v in material_dict.items()}
    total_mass = sum([v for k, v in mass_dict.items()])
    mass_fraction_dict = {k: v / total_mass for k, v in mass_dict.items()}
    return [x for x in zip(*mass_fraction_dict.items())]
