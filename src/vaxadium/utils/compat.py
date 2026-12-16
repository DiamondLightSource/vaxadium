"""Compatibility with different versions of dependencies."""

import numpy as np

# numpy 2.0 renamed trapz to trapezoid, and later versions removed trapz
trapezoid = getattr(np, "trapezoid", None) or np.trapz
