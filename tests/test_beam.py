'''
Created on 14 Mar 2019

@author: Timothy Spain, timothy.spain@diamond.ac.uk
'''
import pytest

from grimpeur.transmission.beam import Beam


def test_beam_x_function(beam):
    assert beam.beam_x == beam.elliptical_beam_x

def test_beam_shape(beam):
    "test that the width of an elliptical beam is not equal to the width at an arbitrary point"
    assert beam.beam_x(beam.b - 0.001) != 2*beam.a
    "check that the width of an elliptical beam does not equal the width at a different point"
    assert beam.beam_x(0.01) != beam.beam_x(0.02)
