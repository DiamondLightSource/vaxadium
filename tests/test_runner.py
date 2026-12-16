import logging

import h5py
import pytest

from vaxadium import cli_dls, cli_vaxadium
from vaxadium.configuration import VaxadiumConfigurationError
from vaxadium.configurator import VxdmConfigurator
from vaxadium.runner import ExperimentRunner, run_configuration

from .conftest import TEMPERATURES


@pytest.fixture
def isolated_logging(tmp_path, monkeypatch):
    """The console scripts add handlers to the root logger and vxdm-run writes
    vaxadium.log in the working directory; keep both out of the way"""
    monkeypatch.chdir(tmp_path)
    root = logging.getLogger()
    handlers, level = list(root.handlers), root.level
    yield
    for handler in root.handlers[:]:
        if handler not in handlers:
            handler.close()
            root.removeHandler(handler)
    root.setLevel(level)


def _assert_results_written(path):
    with h5py.File(path, "r") as f:
        assert "vaxadium" in f


def test_runner_from_configurator(experiment_config):
    runner = ExperimentRunner.from_configurator(experiment_config)
    assert runner.n_pixels_for_tmaps == 4
    assert runner.n_voxels_for_tmaps == 8
    assert runner._output_filepath == experiment_config.output.filepath
    assert runner._diagnostics_filepath == ""
    assert runner.sample_dataset == experiment_config.sample.dataset
    assert runner.mask.shape == (40, 40)


def test_runner_from_toml(experiment_config, tmp_path):
    config_file = tmp_path / "config.toml"
    experiment_config.to_toml(config_file)
    runner = ExperimentRunner.from_toml(config_file)
    assert runner.sample_dataset == experiment_config.sample.dataset


def test_run_processes_every_frame(experiment_config):
    experiment_config.output.filepath = None
    results = ExperimentRunner.from_configurator(experiment_config).run()
    assert len(results.results) == len(TEMPERATURES)
    assert [a["temperature"].item() for a in results.axis_values] == TEMPERATURES


def test_run_configuration_writes_results(experiment_config):
    run_configuration(experiment_config)
    _assert_results_written(experiment_config.output.filepath)


def test_run_configuration_needs_an_output_file(experiment_config):
    experiment_config.output.filepath = None
    with pytest.raises(VaxadiumConfigurationError, match="no output file"):
        run_configuration(experiment_config)


def test_run_writes_diagnostics(experiment_config, tmp_path):
    experiment_config.output.diagnostics_filepath = tmp_path / "diagnostics.json"
    run_configuration(experiment_config)
    assert (tmp_path / "diagnostics.json").exists()


def test_live_reading_gives_the_same_results(experiment_config):
    experiment_config.output.filepath = None
    complete = ExperimentRunner.from_configurator(experiment_config).run()
    experiment_config.sample.dataset.unique_keys = "/entry/diamond_scan/keys/uniqueKeys"
    live = ExperimentRunner.from_configurator(experiment_config).run()
    assert len(live.results) == len(complete.results)
    for a, b in zip(live.axis_values, complete.axis_values):
        assert a["temperature"] == b["temperature"]


# vxdm-run


def test_vxdm_run(experiment_config, tmp_path, isolated_logging):
    config_file = tmp_path / "config.toml"
    experiment_config.to_toml(config_file)
    assert cli_vaxadium.main(["-c", str(config_file)]) == 0
    _assert_results_written(experiment_config.output.filepath)


def test_vxdm_run_output_overrides_the_configuration(
    experiment_config, tmp_path, isolated_logging
):
    config_file = tmp_path / "config.toml"
    experiment_config.to_toml(config_file)
    output = tmp_path / "elsewhere.nxs"
    assert cli_vaxadium.main(["-c", str(config_file), "-o", str(output)]) == 0
    _assert_results_written(output)
    assert not experiment_config.output.filepath.exists()


def test_vxdm_run_without_an_output_file(experiment_config, tmp_path, isolated_logging):
    experiment_config.output.filepath = None
    config_file = tmp_path / "config.toml"
    experiment_config.to_toml(config_file)
    with pytest.raises(SystemExit) as e:
        cli_vaxadium.main(["-c", str(config_file)])
    assert e.value.code == 2


def test_vxdm_run_with_an_incomplete_configuration(tmp_path, isolated_logging, caplog):
    config_file = tmp_path / "config.toml"
    VxdmConfigurator().to_toml(config_file)
    with caplog.at_level(logging.ERROR):
        code = cli_vaxadium.main(["-c", str(config_file), "-o", "out.nxs"])
    assert code == 1
    assert "beam.energy is required" in caplog.text


def test_vxdm_run_with_an_invalid_configuration(tmp_path, isolated_logging, caplog):
    config_file = tmp_path / "config.toml"
    config_file.write_text("[detector]\nshapee = 'arc'\n")
    with caplog.at_level(logging.ERROR):
        assert cli_vaxadium.main(["-c", str(config_file), "-o", "out.nxs"]) == 1
    assert "detector.shapee" in caplog.text


def test_vxdm_run_with_a_missing_configuration(tmp_path, isolated_logging, caplog):
    with caplog.at_level(logging.ERROR):
        assert cli_vaxadium.main(["-c", "missing.toml", "-o", "out.nxs"]) == 1
    assert "could not read the configuration" in caplog.text


# vxdm-dls


def test_vxdm_dls_takes_sample_files_from_the_command_line(
    experiment_config, tmp_path, isolated_logging
):
    sample_data = experiment_config.sample.dataset.path
    sample_sim = experiment_config.sample.simulation.path
    # the beamline configuration does not know the sample files
    experiment_config.sample.dataset.path = None
    experiment_config.sample.simulation.path = None
    config_file = tmp_path / "config.toml"
    experiment_config.to_toml(config_file)
    output = tmp_path / "dls.nxs"
    args = ["-c", str(config_file), "-o", str(output), "-l", str(tmp_path / "x.log")]
    args += ["-n", str(sample_data), "-s", str(sample_sim)]
    assert cli_dls.main(args) == 0
    _assert_results_written(output)
    assert (tmp_path / "x.log").exists()


def test_vxdm_dls_reports_failures(experiment_config, tmp_path, isolated_logging):
    config_file = tmp_path / "config.toml"
    experiment_config.to_toml(config_file)
    args = ["-c", str(config_file), "-o", "out.nxs", "-l", "x.log"]
    args += ["-n", "missing.nxs", "-s", "missing_sim.nxs"]
    assert cli_dls.main(args) == 1
