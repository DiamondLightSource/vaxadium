"""Resolve a scan into an experiment description (experiment.toml): the one
layer that reads collection metadata (vaxadium plan, decision 14)."""

from i15_1_processing_configuration.resolve.capillaries import Capillary, catalogue
from i15_1_processing_configuration.resolve.resolver import (
    DEFAULT_BEAM_SIZE,
    Resolution,
    ResolverError,
    default_pattern_path,
    resolve,
)

__all__ = [
    "DEFAULT_BEAM_SIZE",
    "Capillary",
    "Resolution",
    "ResolverError",
    "catalogue",
    "default_pattern_path",
    "resolve",
]
