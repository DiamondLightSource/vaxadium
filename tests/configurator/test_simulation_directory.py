"""[simulation] directory names each component's simulation as vxdm-macros
names its macro: <label>.nxs for <label>.mac."""

from pathlib import Path

from vaxadium.configurator import VxdmConfigurator
from vaxadium.macros import macro_labels

CONFIG = """\
[sample]
formula = "SiO2"

[[containers]]
formula = "SiO2"

[[containers]]
formula = "C22H10N2O5"

[containers.simulation]
path = "/elsewhere/kapton.nxs"

[simulation]
directory = "sims"
"""


def test_unset_simulation_paths_follow_the_macro_labels(tmp_path):
    config = tmp_path / "vaxadium.toml"
    config.write_text(CONFIG)
    cfg = VxdmConfigurator.from_toml(config)
    assert macro_labels(cfg) == ["sample", "container1", "container2"]
    assert cfg.sample.simulation.path == tmp_path / "sims/sample.nxs"
    assert cfg.containers[0].simulation.path == tmp_path / "sims/container1.nxs"
    # a path given explicitly is kept
    assert cfg.containers[1].simulation.path == Path("/elsewhere/kapton.nxs")


def test_no_directory_leaves_simulation_paths_unset(tmp_path):
    cfg = VxdmConfigurator.from_toml_string('[sample]\nformula = "SiO2"\n')
    assert cfg.sample.simulation.path is None
