"""vaxadium.toml can take the experiment from a shared experiment file."""

import h5py
import pytest
from pydantic import ValidationError

from vaxadium.configurator import VxdmConfigurator
from vaxadium.runner import run_configuration

EXPERIMENT = """\
[beam]
energy = 76.69
polarization = 0.95

[sample]
name = "sample"
formula = "SiO2"

[sample.beam]
energy = 65.6

[sample.dataset]
path = "data/sample.nxs"
key = "/entry/data"
"""


@pytest.fixture
def experiment_file(tmp_path):
    folder = tmp_path / "experiment"
    folder.mkdir()
    path = folder / "experiment.toml"
    path.write_text(EXPERIMENT)
    return path


def test_experiment_comes_from_the_experiment_file(experiment_file, tmp_path):
    config = tmp_path / "vaxadium.toml"
    config.write_text(
        'experiment_file = "experiment/experiment.toml"\n\n[settings]\nqmax = 30\n'
    )
    cfg = VxdmConfigurator.from_toml(config)
    assert cfg.experiment_file == experiment_file
    assert cfg.sample.formula == "SiO2"
    assert cfg.settings.qmax == 30
    # paths in the experiment file are relative to the experiment file
    assert cfg.sample.dataset.path == experiment_file.parent / "data/sample.nxs"
    # overrides stay partial
    beam = cfg.beam_for(cfg.sample)
    assert beam.energy == pytest.approx(65.6)
    assert beam.polarization == pytest.approx(0.95)


@pytest.mark.parametrize("section", ["beam", "sample", "background"])
def test_experiment_sections_cannot_also_be_given_inline(
    experiment_file, tmp_path, section
):
    text = f'experiment_file = "{experiment_file}"\n\n[{section}]\n'
    with pytest.raises(ValidationError, match="give the experiment in one place"):
        VxdmConfigurator.from_toml_string(text, base_dir=tmp_path)


def test_missing_experiment_file_is_an_error(tmp_path):
    with pytest.raises(FileNotFoundError):
        VxdmConfigurator.from_toml_string(
            'experiment_file = "nope.toml"\n', base_dir=tmp_path
        )


def test_writing_leaves_the_experiment_in_its_own_file(experiment_file, tmp_path):
    cfg = VxdmConfigurator(experiment_file=experiment_file)
    text = cfg.to_toml()
    assert text.startswith("# vaxadium configuration file.")
    for section in ("[beam]", "[sample]", "[[containers]]", "[background]"):
        assert section not in text
    assert "[settings]" in text and "[output]" in text
    path = tmp_path / "vaxadium.toml"
    cfg.to_toml(path)
    assert VxdmConfigurator.from_toml(path).sample == cfg.sample


def test_combined_file_is_still_written_in_full(experiment_file):
    text = VxdmConfigurator.from_toml(experiment_file).to_toml()
    assert "[sample]" in text and "[settings]" in text


def test_split_configuration_runs_like_a_combined_one(experiment_config, tmp_path):
    """The same run, with the experiment written to its own file"""
    experiment_path = tmp_path / "experiment.toml"
    experiment_config.experiment().to_toml(experiment_path)
    config_path = tmp_path / "vaxadium.toml"
    VxdmConfigurator(
        experiment_file=experiment_path,
        settings=experiment_config.settings,
        output=experiment_config.output,
    ).to_toml(config_path)

    split = VxdmConfigurator.from_toml(config_path)
    assert split.experiment() == experiment_config.experiment()
    run_configuration(split)
    with h5py.File(split.output.filepath, "r") as f:
        assert "vaxadium" in f


def test_simulations_come_from_the_simulation_directory(experiment_file, tmp_path):
    config = tmp_path / "vaxadium.toml"
    config.write_text(
        'experiment_file = "experiment/experiment.toml"\n\n'
        '[simulation]\ndirectory = "sims"\n'
    )
    cfg = VxdmConfigurator.from_toml(config)
    # named as vxdm-macros names the macros, relative to this file
    assert cfg.sample.simulation.path == tmp_path / "sims/sample.nxs"
    # and not written into vaxadium.toml's experiment
    assert "sims/sample.nxs" not in cfg.to_toml()
