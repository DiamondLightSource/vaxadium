from importlib.metadata import version

import vaxadium


def test_version_matches_installed_metadata():
    """__version__ comes from hatch-vcs, not a hard-coded string."""
    assert vaxadium.__version__ == version("vaxadium")
