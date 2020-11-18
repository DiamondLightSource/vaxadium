import pytest

import numpy as np

from pyFAI.azimuthalIntegrator import AzimuthalIntegrator
from pyFAI import units as pyFAIunits

from vaxadium.core.axis_generators import generate_axis, get_pyfai_range_npts

def test_similarity_to_pyfai(ai):
    """ we rely on being able to generate the pyfai Q axis ourselves """

    start = 0
    stop = 10
    step = 0.1

    ours = generate_axis(start, stop, step)

    pyfai_range, pyfai_npts =get_pyfai_range_npts(start, stop, step) 

    theirs, _ = ai.integrate1d(np.ones(ai.detector.shape), pyfai_npts, radial_range=pyfai_range)

    np.testing.assert_allclose(theirs, ours, rtol=1e-6)

