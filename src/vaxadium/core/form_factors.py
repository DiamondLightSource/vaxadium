"""
Created on 18 Apr 2019

@author: Timothy Spain
9th Nov 2020: this produces something that looks a lot like gudrun <F**2>
"""

import math

import numpy as np
import xraydb

from vaxadium.configuration import FORMFACTORKEYS, VaxadiumConfigurationError


def sum_of_f2(q, chemical_formula, mode="sum_of_squares"):
    material_dict = xraydb.chemparse(chemical_formula)
    total_atoms = float(sum([x for x in material_dict.values()]))
    fractions = {
        xraydb.atomic_number(k): v / total_atoms for k, v in material_dict.items()
    }
    sum_squared_fs = 0 * q
    sum_fs = 0 * q
    q_xraylib = q / (4 * math.pi)

    # Iterate over atoms
    for z, fraction in fractions.items():
        f = xraydb.f0(z, q_xraylib)
        sum_squared_fs += fraction * np.square(f)
        sum_fs += fraction * f

    if mode == FORMFACTORKEYS.SUMOFSQUARES:
        result = sum_squared_fs
    elif mode == FORMFACTORKEYS.SQUAREOFSUMS:
        result = sum_fs * sum_fs
    else:
        raise VaxadiumConfigurationError(f"Unrecognised normalisation mode: {mode}")

    return result
