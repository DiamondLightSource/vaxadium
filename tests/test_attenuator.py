# -*- coding: utf-8 -*-
'''
Created on 11 Mar 2019

@author: Timothy Spain, timothy.spain@diamond.ac.uk
'''
import math
import unittest
import numpy as np

import xraylib

from grimpeur.transmission.attenuator import Attenuator
from grimpeur.transmission.beam import Beam


class Test(unittest.TestCase):

    material = "SiO2"
    density = 2.25
    beam_energy = 76.6
    '''
    Semicircular Path tests
    '''
    def test_semicircular_path_upstream(self):
        self.semicircular_path_check(20., np.array([-20., 12.]), 0.)

    def test_semicircular_path_above(self):
        self.semicircular_path_check(20., np.array([12., 25]), 0.)

    def test_semicircular_path_downstream(self):
        self.semicircular_path_check(20., np.array([25, 12.]), 32.)

    def test_semicircular_path_inside(self):
        self.semicircular_path_check(20., np.array([5., 12.]), 21.)

    def semicircular_path_check(self, r, coords, target):
        self.assertEqual(Attenuator.semicircular_path(r, coords), target)

    '''
    Path length tests. coordinates are (y, z), with z beam distance along the beam
    '''
    def test_path_length_upstream(self):
        self.path_length_check(self.get_example_attenuator(), np.array([0.15, -0.30]), 0.)

    def test_path_length_above(self):
        self.path_length_check(self.get_example_attenuator(), np.array([0.30, 0.15]), 0.)

    def test_path_length_inside1(self):
        self.path_length_check(self.get_example_attenuator(), np.array([0.20, 0.07]), 0.22)

    def test_path_length_downstream1(self):
        self.path_length_check(self.get_example_attenuator(), np.array([0.20, 0.30]), 0.30)

    def test_path_length_inside_up(self):
        self.path_length_check(self.get_example_attenuator(), np.array([0.07, -0.20]), 0.04)

    def test_path_length_within(self):
        self.path_length_check(self.get_example_attenuator(), np.array([0.07, 0.07]), 0.24-0.0176**0.5)

    def test_path_length_inside_down(self):
        self.path_length_check(self.get_example_attenuator(), np.array([0.07, 0.20]), 0.24-0.0176**0.5 + 0.20 - 0.0176**0.5)

    def path_length_check(self, attenuator, coords, target):
        self.assertAlmostEqual(attenuator.path_length_canon(coords), target, delta = 1e-6)

    # Unaligned beam test
    def test_path_length_2d(self):
        att = self.get_example_attenuator()
        ali_path = att.path_length_2d(np.array([0., 0.07, 0.20]), np.array([0., 0.0, 1.0]))
        rot_path = att.path_length_2d(np.array([0., -0.176, -0.118]), np.array([0., -0.6, -0.8]))
        self.assertAlmostEqual(ali_path, rot_path, delta = 1e-6)

    # Transmission calculation test
    # Along the beam
    def test_half_trans_beam(self):
        att = self.get_example_attenuator()
        coords = np.array([0., 0.07, 0.20])
        beam_dir = np.array([0., 0.0, 1.0])
        ali_path = att.path_length_2d(coords, beam_dir)
        mu = xraylib.CS_Total_CP(self.material, self.beam_energy) * self.density
        target_trans = math.exp(-mu * ali_path)

        ht = att.half_trans(coords, beam_dir)

        self.assertAlmostEqual(ht, target_trans, delta=1e-6)

    # In plane scattering
    def test_half_trans_inplane(self):
        att = self.get_example_attenuator()
        coords = np.array([0., -0.176, -0.118])
        beam_dir = np.array([0., -0.6, -0.8])
        rot_path = att.path_length_2d(coords, beam_dir)
        mu = xraylib.CS_Total_CP(self.material, self.beam_energy) * self.density
        target_trans = math.exp(-mu * rot_path)

        ht = att.half_trans(coords, beam_dir)

        self.assertAlmostEqual(ht, target_trans, delta=1e-6)

    # Out of plane scattering
    def test_half_trans_outplane(self):
        att = self.get_example_attenuator()
        coords = np.array([0., -0.176, -0.118])
        beam_dir = np.array([-8./17., -9./17., -12./17.])
        in_plane_dir = np.array([0, -3./5., -4./5.])
        in_plane_path = att.path_length_2d(coords, in_plane_dir)
        mu = xraylib.CS_Total_CP(self.material, self.beam_energy) * self.density
        sec_factor = 1/((9./17)**2 + (12./17)**2)**0.5

        target_trans = math.exp(-mu * in_plane_path * sec_factor)

        ht = att.half_trans(coords, beam_dir)
        self.assertAlmostEqual(ht, target_trans, delta=1e-6)

    # Full scattering test
    def test_transmission(self):
        att = self.get_example_attenuator()
        coords = np.array([0., -0.176, -0.118])
        beam_dir = np.array([0., 0.0, 1.0])
        scattering_dir = np.array([8./17., 9./17., 12./17.])
        mu = xraylib.CS_Total_CP(self.material, self.beam_energy) * self.density

        in_plane_dir = np.array([0, -3./5., -4./5.])
        in_plane_path = att.path_length_2d(coords, in_plane_dir)
        sec_factor = 1/((9./17)**2 + (12./17)**2)**0.5

        out_trans = math.exp(-mu * in_plane_path * sec_factor)

        beam_path = att.path_length_2d(coords, beam_dir)
        beam_trans = math.exp(-mu * beam_path)

        target_trans = out_trans * beam_trans

        trans = att.transmission(coords, beam_dir, scattering_dir)

        self.assertAlmostEqual(trans, target_trans, delta=1e-6)


    def get_example_attenuator(self):
        beam = Beam({"direction": np.array([0., 0., 1.]), "energy": self.beam_energy, "dimensions": (0.7, 0.7)})
        return Attenuator({"r_inner":0.15, "r_outer":0.25, "material": self.material, "density": self.density, "beam": beam})

if __name__ == "__main__":
    #import sys;sys.argv = ['', 'Test.testName']
    unittest.main()
