from vaxadium.checks.basechecker import Checker
from vaxadium.checks.calibration import CalibrationChecker
from vaxadium.checks.data import (
    AbsoluteIntensityChecker,
    DataOverlapChecker,
    DataSimilarityChecker,
    PercentageSignalChecker,
)
from vaxadium.checks.sample import SampleChecker

__all__ = [
    "CalibrationChecker",
    "AbsoluteIntensityChecker",
    "DataOverlapChecker",
    "DataSimilarityChecker",
    "PercentageSignalChecker",
    "SampleChecker",
]


def run_diagnostics_checks(experiment):
    return [x().check(experiment) for x in Checker.__subclasses__()]
