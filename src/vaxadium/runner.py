import dataclasses
import json
import logging
from pathlib import Path

from vaxadium.build import build_configuration, build_experiment
from vaxadium.checks import run_diagnostics_checks
from vaxadium.configuration import CONFIGKEYS, VaxadiumConfigurationError, defaultconfig
from vaxadium.configurator import VxdmConfigurator
from vaxadium.io.datasets import iterate_frames
from vaxadium.io.outputs import default_outputs
from vaxadium.oned import is_oned, run_with_report
from vaxadium.processors import FourierTransformer, TopHatter
from vaxadium.scaler import ScaledResultsCollection, scale_experiment

logger = logging.getLogger(__name__)


class ExperimentRunner:
    def __init__(
        self,
        experiment,
        configuration,
        sample_dataset,
        n_pixels_for_tmaps=20,
        n_voxels_for_tmaps=64,
    ):
        """
        experiment: an Experiment whose sample data collection has no data yet
        configuration: the processing configuration dictionary
        sample_dataset: a DatasetConfigurator describing the sample frames
        """
        self.experiment = experiment
        self.configuration = {**defaultconfig, **configuration}
        self.sample_dataset = sample_dataset
        self.n_pixels_for_tmaps = n_pixels_for_tmaps
        self.n_voxels_for_tmaps = n_voxels_for_tmaps
        self._output_filepath = None
        # fresh copies: the outputters hold on to the file they last wrote to
        self._outputs = [dataclasses.replace(o) for o in default_outputs]
        self._diagnostics_filepath = ""
        self._diagnostics_results = list()
        self._preprocessed = False

    @classmethod
    def from_configurator(cls, cfg):
        runner = cls(
            build_experiment(cfg),
            build_configuration(cfg),
            cfg.sample.dataset,
            cfg.settings.transmission_map_pixels,
            cfg.settings.transmission_map_voxels,
        )
        if cfg.output.filepath is not None:
            runner.set_output_file(cfg.output.filepath)
        runner.set_diagnostics_file(cfg.output.diagnostics_filepath)
        return runner

    @classmethod
    def from_toml(cls, filepath):
        return cls.from_configurator(VxdmConfigurator.from_toml(filepath))

    @property
    def mask(self):
        return self.experiment.mask

    def set_output_file(self, filepath):
        """output filepath will be a nxs file in which everything will be saved."""
        self._output_filepath = Path(filepath)

    def set_diagnostics_file(self, filepath):
        """json file in which the diagnostics will be saved."""
        if filepath:
            self._diagnostics_filepath = Path(filepath)

    def do_diagnostics_checks(self):
        """run checkers against the current experiment, then dump contents into file"""
        logger.debug("running diagnostics")
        diagnostics_header = {
            "level": -1,
            "filepath": str(self.sample_dataset.path),
        }
        self._diagnostics_results = [diagnostics_header] + run_diagnostics_checks(
            self.experiment
        )
        logger.debug(self._diagnostics_results)
        if self._diagnostics_filepath:
            logger.debug(
                "attempting to write diagnostics to file {}".format(
                    self._diagnostics_filepath
                )
            )
            with open(self._diagnostics_filepath, "w") as f:
                f.write(json.dumps(self._diagnostics_results, indent=4))

    def _format_diagnostics_results(self, verbose=False):
        icons = ["✓", "!!", "XXX"]
        lines = []
        for t in self._diagnostics_results:
            if t["level"] == -1:
                continue
            if verbose:
                lines.append(
                    "{:5} | {:100} \n{}".format(
                        icons[t["level"]], t["text"], t["summary"]
                    )
                )
            else:
                lines.append("{:5} | {:100}".format(icons[t["level"]], t["text"]))
        return lines

    def print_diagnostics_results(self, verbose=False):
        lines = self._format_diagnostics_results(verbose)
        for line in lines:
            print(line)

    def log_diagnostics_results(self, verbose=False):
        lines = self._format_diagnostics_results(verbose)
        for line in lines:
            logger.info(line)

    def prepare_to_run(self, force=False):
        """
        prepare to call run. This mostly involves getting the extracted numbers,
        calculating the tmaps, etc every axtion of this function is checked by an
        assert in the scale_experimebnt fuicntions (it should not be, obvs)

        recall that the thing you want to fit is the sample sim, having been
        correcrted for detector effects and photoins and solid angle, having had the
        equivalent capillary sim subtracted from it. should perhaps
        also correct the simulation for self-attenuation before extraction...
        #TODO think about this!
        """
        self.experiment.calc_transmission_maps(
            n_pixels=self.n_pixels_for_tmaps,
            n_voxels=self.n_voxels_for_tmaps,
            falsify=False,
        )
        self.experiment.do_simulation_preprocess()
        self.experiment.do_simulation_container_subtraction(force=force)
        self.experiment.do_simulation_extraction()
        self.experiment.do_background_preprocess()
        new_qmax_inst = self.experiment.validate_qmax_inst_against_mask(
            self.configuration
        )
        if new_qmax_inst:
            self.configuration[CONFIGKEYS.QMAX_INST] = new_qmax_inst
        self._preprocessed = True

    def run(self):
        logger.info("running...")
        if not self._preprocessed:
            logger.debug("preprocessing required")
            self.prepare_to_run()
        scaled_results = ScaledResultsCollection(self.configuration)
        self.procs = prepare_procs(scaled_results)

        # if there's an output file, save each point as we go
        save_as_we_go = self._output_filepath is not None
        if save_as_we_go:
            scaled_results._setup_writing(self._output_filepath, self._outputs, True)

        for axis, data in iterate_frames(self.sample_dataset):
            logger.info(axis)
            # drop the length-one scan dimensions: the experiment works on 2D images
            frame = data.reshape(data.shape[-2:])
            self.experiment.data_collections[0].set_raw_data(frame)
            scaled_experiment = scale_experiment(self.experiment, self.configuration)
            [x(scaled_experiment) for x in self.procs]
            scaled_results.add_scaled_experiment(axis, scaled_experiment, save_as_we_go)
            scaled_results.process()

        logger.info("running complete.")
        if self._diagnostics_filepath != "":
            try:
                logger.info("running diagnostics...")
                self.do_diagnostics_checks()
            except Exception as e:
                logger.error("there was an error running the diagnostics")
                logger.error(e)
        return scaled_results

    def change_sample_composition(self, composition):
        self.experiment.components[0].material = composition
        self._preprocessed = False


def prepare_procs(collection):
    logger.debug("preparing processors from {}.".format(collection))
    top_hatter = TopHatter.from_collection(collection)
    transformer = FourierTransformer.from_collection(collection)
    return [top_hatter, transformer]


def run_configuration(cfg):
    """Build, run and write the results for a configuration. Returns the results."""
    if cfg.output.filepath is None:
        raise VaxadiumConfigurationError("no output file has been given")
    if is_oned(cfg):
        # reduced 1D patterns: the 1D path (vaxadium.oned)
        results = run_with_report(cfg, build_configuration(cfg))
        results.write(
            cfg.output.filepath,
            outputs=[dataclasses.replace(o) for o in default_outputs],
        )
        return results
    runner = ExperimentRunner.from_configurator(cfg)
    results = runner.run()
    results._write()
    results._close_nxs_file()
    return results
