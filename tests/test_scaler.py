from collections import namedtuple
import pytest

from vaxadium.experiment import Experiment
from vaxadium.scaler import ScaledResult

def test_scaled_result_from_experiment(sample):
    e = Experiment([sample],[],[],[])
    scaled = ScaledResult.from_experiment(None, None, e)
    assert isinstance(scaled, ScaledResult)





