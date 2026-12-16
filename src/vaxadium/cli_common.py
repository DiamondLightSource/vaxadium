"""Shared pieces of the console scripts that run vaxadium."""

import logging
import traceback

from pydantic import ValidationError

from vaxadium.configuration import VaxadiumException
from vaxadium.runner import run_configuration


def run_and_report(cfg):
    """Run ``cfg``, logging any error. Returns a process exit code."""
    try:
        run_configuration(cfg)
    except (VaxadiumException, ValidationError) as e:
        logging.error(f"A {type(e).__name__} occurred:\n{e}")
        return 1
    except Exception as e:
        logging.error(traceback.format_exc())
        logging.error(e)
        return 1
    return 0


def load_configuration(filepath):
    """Read a configuration file, logging any error. Returns None on failure."""
    from vaxadium.configurator import VxdmConfigurator

    try:
        return VxdmConfigurator.from_toml(filepath)
    except (OSError, ValueError) as e:
        # ValueError covers both TOML syntax errors and pydantic ValidationErrors
        logging.error(f"could not read the configuration {filepath}:\n{e}")
        return None
