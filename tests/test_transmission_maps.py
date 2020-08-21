# -*- coding: utf-8 -*-
'''
Created on 20 Mar 2019

@author: Timothy Spain, timothy.spain@diamond.ac.uk
'''
import unittest
import numpy as np
# import matplotlib.pyplot as plt
import pytest

from grimpeur.transmission.attenuator import Attenuator
from grimpeur.transmission.beam import Beam
from grimpeur.core.detector import Detector
from grimpeur.transmission.transmission_map import TransmissionMap
"""
class Test(unittest.TestCase):
    def testMapMaking(self):
        beam = Beam({"energy": 76.6, "direction": np.array([0., 0., 1.]), "dimensions": (0.7, 0.7)})
        cap_in = 0.05 # cm
        cap_out = cap_in + 0.001 # cm
        roo2 = 0.5**0.5
        det = Detector({"distance": 234., "pixel_size": (.15, .15), # mm
                        "n_pixels": (2880, 2880),
                        "origin": np.array([305., 305., 234.]), # mm
                        "ui": np.array([-roo2, roo2, 0.]),
                        "uk": np.array([0., 0., -1.]),
                        "thickness": 0.5, # mm
                        "material": "CsI", "density": 4.5}) # g/cm³
        inner = Attenuator({"r_inner": 0., "r_outer": cap_in, "material": "LaB6", "density": 2.25, "beam": beam})
        outer = Attenuator({"r_inner": cap_in, "r_outer": cap_out, "material": "SiO2", "density": 2.5, "beam": beam})

        tmaps = TransmissionMap({"n_pixels": (30, 30)})
        maps = tmaps.calculate((inner, outer), beam, det)

        self.assertSequenceEqual(maps.shape, (2, 2, 2880, 2880), "Output has the incorrect shape")

        # Transmission for one diameter of LaB6 is 0.511
        self.assertLess(maps[0,0,0,28], 0.6, "Straight-through sample self absorption should be less than 0.6")
        self.assertGreater(maps[0,0,0,28], 0.4, "Straight-through sample self absorption should be more than 0.4")


if __name__ == "__main__":
    #import sys;sys.argv = ['', 'Test.testMapMaking']
    unittest.main()
"""


def test_shape_of_map(transmission_map):
    assert transmission_map.shape == (2,2,2880,2880)

def test_transmission_is_low_enough(transmission_map):
    assert transmission_map[0,0,0,28] < 0.6

def test_transmission_is_high_enough(transmission_map):
    assert transmission_map[0,0,0,28] >0.4
