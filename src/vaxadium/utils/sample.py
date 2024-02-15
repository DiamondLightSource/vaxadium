import logging

import numpy as np
import xraylib

logger = logging.getLogger(__name__)


def convert_mass_fractions_to_formula(atoms, mass_fractions):
    logging.debug(
        "convert mass fractions to formula: {}; {}".format(atoms, mass_fractions)
    )
    atomic_weights = [
        xraylib.AtomicWeight(xraylib.SymbolToAtomicNumber(x)) for x in atoms
    ]
    molar_fractions = np.array(
        [mass / weight for (weight, mass) in zip(atomic_weights, mass_fractions)]
    )
    formula = [
        "{}{:.5f}".format(sym, num)
        for (sym, num) in zip(atoms, molar_fractions / molar_fractions.min())
    ]
    return formula


def convert_formula_to_mass_fractions(formula):
    xrl_compound = xraylib.CompoundParser(formula)
    atoms = [xraylib.AtomicNumberToSymbol(x) for x in xrl_compound["Elements"]]
    mass_fractions = xrl_compound["massFractions"]
    return atoms, mass_fractions
