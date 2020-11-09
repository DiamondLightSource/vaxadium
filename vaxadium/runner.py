import numpy as np
import json
import logging
from pathlib import Path
import time

from vaxadium.transmission.transmission_map import TransmissionMap
from vaxadium.io.nxxpdf_nexus_reader import NxxpdfNexusReader
from vaxadium.io.geant4_nexus_reader import G4NexusReader
from vaxadium.g4diffsim import fitting
from vaxadium.io import nexus_serializer, SERIALIZERS
from vaxadium.scaler import scale_experiment, ScaledExperimentCollection
from vaxadium.experiment import Experiment
from vaxadium.configuration import defaultconfig, CKEYS
logger = logging.getLogger(__name__)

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
        """
        1. open the json file, get the contents
        2. load the simulation nxs files and serialize into Simulations
        3. try and load the background and serialize into a Background
        4. try and load the container and serialize into a DataCollection
        5. try and serialize the sample.nxs into a datacollection
            a. we want to be able to do this even if no data are written
            b. will we know how big this is going to be ?
            c. sort out the transmission maps at this stage
            keep the nxs file handler around, you'll need it later
        5. look at the unique keys and wait until the first frame is ready (whatever the fuck that means)
        6. Once it's ready, add that data to the data_collection object
        7. now you have everything you need to make a Experiment  object, so make it
        8. THE LAST THREE POINTS WILL LOOK LIKE THIS:
        for (i0data, pe2data) in ExperimentRunner.nxs:
            experiment = ExperimentRunner.create(i0data, pe2data)
            scaled_data = scaler.scale(experiment) <- scaled_data here is a custom class
            scaled_results.append(scaled_data))

        for experiment in experimentRunner:
            scaled_data = scalar.scale(experiment)
            scaled_data.make_a_pdf()

        """
        # this was what you wrote fort the from_config method
        #open the json file
        #for sim* in keys serialize file into sims Simulation(data,pyfai,detector,beam,detector_energies,number_of_photons)
        #for dc* in keys serialize fileinto dcs DataCollection(data=None, pyfai=None, detector=None, beam=None)
        # move sensor params from one det t'other
        # constreuct experiment
        self.nxs = nxs_file
        self.simulations = simulations
        self.background = background
        self.data_collections = data_collections
        self.components = components
        self.transmission_maps = transmission_maps
        self.user_configuration = config
        self.user_configuration = {**defaultconfig, **config}
        self.experiment = None

    @classmethod
    def from_configuration_dictionary(cls, config):
        runner = cls()
        try:
            bkg_fp = config[CKEYS.BACKGROUND]
        except KeyError:
            logger.error('No background found in config')
        bkg_nxs = NxxpdfNexusReader()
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

        # now construct the user configuration dict by combining the defaults
        # with the user_configuration dict in config
        runner.user_configuration = {**defaultconfig, **config[CKEYS.USER_CONFIG]}

        runner.construct_experiment()

        return runner

    @classmethod
    def from_json(cls, filepath):
        filepath = Path(filepath)
        try:
            with open(filepath.expanduser().absolute(), 'r') as f:
                config = json.load(f)
        except FileNotFoundError as e:
            print('config path wrong')
            logger.error('could not open config file {}'.format(filepath)+ str(e))
            raise
        return cls.from_configuration_dictionary(config)

    @property
    def n_points(self):
        return self.nxs.n_points

    def configure(self, json_filepath=None):
        print('WHAT ARE YOU FOING HERE YOU DONT BNELOWN HERE')
    def construct_experiment(self):
        self.experiment = Experiment(
                self.components,
                self.data_collections,
                self.simulations,
                self.background,
                None
                )
        self._preprocessed = False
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
        dc_nxs = NxxpdfNexusReader()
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
        sim_nxs = G4NexusReader()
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
        scaled_results = ScaledExperimentCollection()
        for axisn, axisv, data in self.nxs:
            self.experiment.data_collections[0].set_raw_data(data)
            #self.experiment.do_experimental_preprocess()
            #self.experiment.do_experimental_container_subtraction()
            scaled_experiment = scale_experiment(self.experiment, self.user_configuration)
            axis = {k:v for k,v in zip(axisn,[axisv])}
            scaled_results.add_scaled_experiment(axis, scaled_experiment)
            scaled_results.process()

        logger.info('running complete!')
        return scaled_results

    def change_sample_composition(self, composition):
        self.experiment.components[0].material = composition
        self._preprocessed = False
