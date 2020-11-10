'''
Created on 18 Apr 2019

@author: Timothy Spain
9th Nov 2020: this produces something that looks a lot like gudrun <F**2>
'''
import xraylib
import math
import numpy as np

def sum_of_f2(q, material):
    atom_data = xraylib.CompoundParser(material)
    sum_squared_fs = 0*q
    sum_fs_squared = 0*q
    q_xraylib = q / (4*math.pi)
    # Iterate over atoms
    for i in range(atom_data["nElements"]):
        fraction = atom_data["nAtoms"][i]/atom_data["nAtomsAll"]
        z = atom_data["Elements"][i]
    # Iterate over momentum transfer
        for j in range(len(sum_fs_squared)):
            f = xraylib.FF_Rayl(z, q_xraylib[j])
            sum_squared_fs[j] += fraction * np.square(f)
            sum_fs_squared[j] += fraction * f

    return sum_fs_squared*sum_fs_squared, sum_squared_fs


