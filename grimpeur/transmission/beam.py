'''
Created on 8 Mar 2019

@author: Timothy Spain, timothy.spain@diamond.ac.uk
'''
import math

class Beam(object):
    '''
    Represents a beam in the context of transmission maps
    '''


    def __init__(self, params):
        '''
        Extracts 'energy' (in keV) and direction (unit 3-vector) from params
        '''
        self.energy = params["energy"]
        self.direction = params["direction"]
        if ("elliptical" in params and params["elliptical"]):
            self.beam_x = self.elliptical_beam_x
        else:
            self.beam_x = self.rectangular_beam_x
        (self.a, self.b) = params["dimensions"]

    def elliptical_beam_x(self, y):
        if (y < self.b):
            x = 2 * self.a * math.sqrt(1 - y**2/self.b**2)
        else:
            x = 0.
        return x

    def rectangular_beam_x(self, y):
        if (math.fabs(y) < self.b):
            x = 2 * self.a
        else:
            x = 0.
        return x
