"""Top-level package for Vaxadium."""

__author__ = """Dean S. Keeble"""
__email__ = 'dean.keeble@diamond.ac.uk'
__version__ = '0.1.0'

import logging

# Create a custom logger
vlog = logging.getLogger(__name__)
vlog.setLevel(logging.DEBUG)

# Create handlers
c_handler = logging.StreamHandler()
c_handler.setLevel(logging.WARNING)

# Create formatters and add it to handlers
c_format = logging.Formatter('%(name)s - %(levelname)s - %(message)s')
c_handler.setFormatter(c_format)

# Add handlers to the logger
vlog.addHandler(c_handler)

from vaxadium.vaxadium import Scaler
