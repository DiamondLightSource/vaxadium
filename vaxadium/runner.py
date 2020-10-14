import numpy as np
import json
import logging
from pathlib import Path
import time

from vaxadium.transmission.transmission_map import TransmissionMap
from vaxadium.io.nxxpdf_nexus_reader import NxxpdfNexusReader
from vaxadium.g4diffsim import fitting
from vaxadium.io import nexus_serializer, SERIALIZERS
logger = logging.getLogger(__name__)

class ExperimentRunner:
    def __init__(self, json_filepath):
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
        self.json_filepath = Path(json_filepath)
    def open_config(self, json_filepath=None):
        json_fp = json_filepath or self.json_filepath
        try:
            with open(json_fp.expanduser().absolute(), 'r') as f:
                self.config = json.load(f)
        except FileNotFoundError as e:
            print('config path wrong')
            logger.error('could not open config file {}'.format(json_fp)+ str(e))
            raise

        try:
            bkg_fp = self.config['background']
            bkg_nxs = NxxpdfNexusReader()
            bkg_nxs.read(bkg_fp)
            self.bkg = nexus_serializer.serialize(bkg_nxs,SERIALIZERS.BACKGROUND)
            self.bkg.data = bkg_nxs.read_data()
        except KeyError:
            logger.warning('No background found in config file')

        try:
            sam_fp = self.config['sample']['dc']
            sam_nxs = NxxpdfNexusReader()
            sam_nxs.read(sam_fp)
            self.components = [nexus_serializer.serialize(sam_nxs,SERIALIZERS.ATTENUATORS)[0]]
            self.data_collections = [nexus_serializer.serialize(sam_nxs,SERIALIZERS.DATACOLLECTION)[0]]
        except KeyError as e:
            logger.warning('No sample found in config file' + str(e))


    #experiment def __init__(self, components, data_collections, simulations, background, transmission_maps=None):



