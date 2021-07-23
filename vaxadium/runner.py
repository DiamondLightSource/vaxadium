import json
from dataclasses import dataclass
import logging
from pathlib import Path
import time
import numpy as np

from vaxadium.transmission.transmission_map import TransmissionMap
from vaxadium.io.nexus_reader import NxxpdfReader, NexusReaderPyFAISample, NexusReaderPyFAI
from vaxadium.constants import NEWG4NEXUSKEYS, NEWNXXPDFNEXUSKEYS, NEWNXXPDFNEXUSKEYSBKG
from vaxadium.g4diffsim import fitting
from vaxadium.io.serializer_factory import nexus_serializer, SERIALIZERS
from vaxadium.scaler import scale_experiment, ScaledResultsCollection
from vaxadium.experiment import Experiment
from vaxadium.configuration import defaultconfig, CKEYS
from vaxadium.processors import TopHatter, FourierTransformer
from vaxadium.io.outputs import default_outputs

logger = logging.getLogger(__name__)

def get_config_from_file(filepath):
    filepath = Path(filepath)
    try:
        with open(filepath.expanduser().absolute(), 'r') as f:
            config = json.load(f)
            return config
    except FileNotFoundError as e:
        print('config path wrong')
        logger.error('could not open config file {}'.format(filepath)+ str(e))
        return {}

class ExperimentRunner:
    def __init__(self,
                 nxs_file = None,
                 simulations = [],
                 background = None,
                 data_collections = [],
                 components = [],
                 transmission_maps = [],
                 config = {}
                 ):
        self.nxs = nxs_file
        self.simulations = simulations
        self.background = background
        self.data_collections = data_collections
        self.components = components
        self.transmission_maps = transmission_maps
        self.configuration = {**defaultconfig, **config}
        self.experiment = None
        self._output_filepath = None
        self._outputs = default_outputs

    @classmethod
    def from_configuration_dictionary(cls, config):
        runner = cls(config=config.get('configuration', {}))
        try:
            bkg_fp = config[CKEYS.BACKGROUND]
        except KeyError:
            logger.error('No background found in config')
        bkg_nxs = NexusReaderPyFAI(NEWNXXPDFNEXUSKEYSBKG)
        bkg_nxs.read(bkg_fp)
        runner.background = nexus_serializer.serialize(bkg_nxs,SERIALIZERS.BACKGROUND)

        # get the sample paths from the config
        runner.nxs = runner._add_dc_and_sim(config[CKEYS.SAMPLE], CKEYS.SAMPLE)

        # Now count the container nxs files and retrieve info
        for i in range(10):
            for k,v in config.items():
                if str(i) in k:
                    try:
                        _ = runner._add_dc_and_sim(v,k,True)
                    except KeyError as e:
                        logger.error('Could not read data for key {}'.format(k) + str(e))

        runner.construct_experiment()

        return runner

    @classmethod
    def from_json(cls, filepath):
        config = get_config_from_file(filepath)
        return cls.from_configuration_dictionary(config)

    @property
    def n_points(self):
        return self.nxs.n_points

    def construct_experiment(self):
        self.experiment = Experiment(
                self.components,
                self.data_collections,
                self.simulations,
                self.background,
                None
                )
        self._preprocessed = False

    def set_output_file(self, output_filepath):
        """output filepath will be a nxs file in which everything will be saved. """
        self._output_filepath = Path(output_filepath)

    def _add_dc_and_sim(self, dict_of_paths, k='', load_data=False):
        """ This method exists so that the similation and data collection can
        be added together. This is necessary because the sim has no concept of
        detector efficiency and therefore sensor material, density, etc. This
        method copies the sensor info from the dc and applies it to the sim.
        """
        sensor = {}
        # get the dc filepath from the dixt
        try:
            dc_fp = dict_of_paths[CKEYS.DATACOLLECTION]
        except KeyError:
            logger.error('no "dc" key in {}'.format(k))

        logger.info('Getting data collection metadata from ' + str(dc_fp))

        # construct nxs reader
        dc_nxs = NxxpdfReader(NEWNXXPDFNEXUSKEYS)
        dc_nxs.read(dc_fp)

        #serialize nxs reader into components and then data collections
        try:
            self.components += [nexus_serializer.serialize(dc_nxs,SERIALIZERS.ATTENUATORS)[0]]
        except IndexError:
            logger.error('Incomplete sample metadata in {}'.format(dc_fp))
        try:
            dc = nexus_serializer.serialize(dc_nxs,SERIALIZERS.DATACOLLECTIONS)[0]
            if load_data:
                dc.set_raw_data(dc_nxs.read_data())
            dc.name = k
            sensor = dc.detector.sensor
            self.data_collections += [dc]
        except IndexError:
            logger.error('Incomplete data collection metadata in {}'.format(dc_fp))

        #get the sim filepath from the dict
        try:
            sim_fp = dict_of_paths[CKEYS.SIMULATION]
        except KeyError:
            logger.error('no "sim" key in {}'.format(k))

        logger.info('Getting simulation data from ' + str(sim_fp))

        #construct nxs reader
        sim_nxs = NexusReaderPyFAISample(NEWG4NEXUSKEYS)
        sim_nxs.read(sim_fp)

        #serialize into simulation object
        try:
            sim = nexus_serializer.serialize(sim_nxs, SERIALIZERS.SIMULATION)
            sim.detector.apply_params(sensor)
            self.simulations += [sim]
        except Exception as e:
            logger.error('There was an uncaught error reading the simulation data from {}: {}'.format(sim_fp, e))

        return dc_nxs

    def prepare_to_run(self):
        #prepare to call run. This mostly involves getting the extracted numbers, calculating the tmaps, etc
        #every axtion of this function is checked by an assert in the scale_experimebnt fuicntions

        #recall that the thing you want to fit is the sample sim, having been correcrted for detector effects
        # and photoins and solid angle, having had the equivalent capillary sim subtracted from it. should perhaps
        # also correct the simulation for self-attenuation before extraction... #TODO think about this!

        self.experiment.calc_transmission_maps(n_pixels=20, falsify=False)
        self.experiment.do_simulation_preprocess()
        self.experiment.do_simulation_container_subtraction()
        self.experiment.do_simulation_extraction()
        self.experiment.do_background_preprocess()
        self._preprocessed = True

    def run(self):
        logger.info('running...')
        if self.experiment is None:
            logger.warning('no experiment constructed, creating..')
            self.construct_experiment()
        if not self._preprocessed:
            logger.debug('preprocessing required')
            self.prepare_to_run()
        scaled_results = ScaledResultsCollection(self.configuration)
        self.procs = prepare_procs(scaled_results)

        if self._output_filepath is not None:
            # then we save each point as we go
            save_as_we_go = True
            #set up the file writer
            scaled_results._setup_writing(self._output_filepath, self._outputs, True)
        else:
            save_as_we_go = False

        print(save_as_we_go)

        for axisn, axisv, data in self.nxs:
            self.experiment.data_collections[0].set_raw_data(data)
            scaled_experiment = scale_experiment(self.experiment, self.configuration)
            [x(scaled_experiment) for x in self.procs]
            axis = {k:v for k,v in zip(axisn,[axisv])}
            scaled_results.add_scaled_experiment(axis, scaled_experiment, save_as_we_go)
            scaled_results.process()

        logger.info('running complete!')
        return scaled_results

    def change_sample_composition(self, composition):
        self.experiment.components[0].material = composition
        self._preprocessed = False

def prepare_procs(collection):
    logger.debug('preparing processors from {}.'.format(collection))
    top_hatter = TopHatter.from_collection(collection)
    transformer = FourierTransformer.from_collection(collection)
    return [top_hatter, transformer]
