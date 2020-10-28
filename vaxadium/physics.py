import numpy as np
import xraylib
from vaxadium.constants import physical

def g0_minus_one(material):
    atom_data = xraylib.CompoundParser(material)
    numerator = 0.
    denominator = 0.
    for i in range(atom_data["nElements"]):
        stoich = atom_data["nAtoms"][i]
        z = atom_data["Elements"][i]
        increment = stoich * z
        numerator += increment
        denominator += increment**2

    val = numerator**2 / denominator
    return val

def atom_number_density(formula, mass_density):
    data = xraylib.CompoundParser(formula)
    total_atoms = np.sum(data["nAtoms"])
    mol_per_cm3 = mass_density / data["molarMass"]
    mol_per_m3  = mol_per_cm3 * 1e6
    atoms_per_m3 = physical.AVAGADRO * mol_per_m3 * total_atoms
    return atoms_per_m3
