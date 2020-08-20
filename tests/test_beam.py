'''
Created on 14 Mar 2019

@author: Timothy Spain, timothy.spain@diamond.ac.uk
'''
import unittest
import numpy as np
from grimpeur.transmission.beam import Beam

class Test(unittest.TestCase):

    def test_beam_shape(self):
        dx = 0.1
        dy = 0.2
        beam = Beam({"energy": 76.6, "direction": np.array([0., 0., 1.]), "elliptical":True, "dimensions":(dx, dy)})
        self.assertNotEqual(beam.beam_x(dy-0.02), 2*dx, "Beam shape looks rectangular")

if __name__ == "__main__":
    #import sys;sys.argv = ['', 'Test.test_beam_shape']
    unittest.main()
