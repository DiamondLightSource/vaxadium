import numpy as np
import json
import logging
from pathlib import Path
import time

from vaxadium.transmission.transmission_map import TransmissionMap
from vaxadium.io.nxxpdf_nexus_reader import NxxpdfNexusReader
from vaxadium.g4diffsim import fitting
from vaxadium.data_descriptors import Background, DataCollection, Simulation
logger = logging.getLogger(__name__)

class TopHatter:
    def __init__(self):
        pass

class FourierTransformer:
    def __init__(self):
        pass


class ScaledExperiment:
    """ A ScaledExperiment is the holder of the result from a single Experiment.
        it has a differential scattering cross section ready for further maths fun.
        It can be passed to the top-hatter fucntion, etc.
        """
    def __init__(self, q, dscs, rho, g0_minus_1):
        self.q = q
        self.dscs = dscs
        self.rho = rho
        self.g0_minus_1 = g0_minus_1
        self.tophatter = TopHatter()
        self.fourier_transformer = FourierTransformer()

    def tophat(self):
        pass

    def fourier_transform(self):
        pass

class ScaledExperimentCollection:
    """ 
    A ScaledExperimentCollection is a col,ection of scaled experiments and is invoked
    when an experiment runner creates more than one Experiment.
    It provides a useful way of tracking axis data, and for applying axis-dependant processing
    where requried.

    It also has a nxs saver, so the results can be inspected/updated as the fields are updated.

    """
    def __init__(self):
        self.save_filepath = ''
        self.experiments = []
        
    def save(self, filepath=None):
        """
        goes through the memebers and gets the data sets, and saves them to the nxs file
        probbaly in swmr mode?

        this is going to get called at the end of every iteration in the runner

        shoudl ALSO save out a txt file (and in fact can do this forst!)
        """

    def add_scaled_experiment(self, scaled, slice=0):
        #do some things
        self.experiments.append(scaled)
        # probably call (exp.tophat for exp in self.experiments) etc. etc. etc. 

        self.save()




class Experiment:
    """
    A thin, lightweight description of the experiment. either comes from a
    nexus file via a serializefr factory, or made manually

    is it anything more than just a tuple of components?
    yes! it has the background in there. and possibly some other things....?
    well. what links the experiment? The componennts. And what do the components give?
    the transmission maps.


    TO BE EXPLICIT:
    an experiment is multiple data collections by definition, since there's a basckground etc
    so each (what was componment) is actually a data collection?


    """
    def __init__(self, components, data_collections, simulations, background, transmission_maps=None):
        """ the zeroth component is the  innermost. therfore a sample with no container will be :
            components = [powder]
            data_collections = [sample]
        and with 1:
            components = [powder, capillary
            data_colelctions = [sample, empty cap]
        etc.
        """
        self.components = components
        self.data_collections = data_collections
        self.simulations = simulations
        self.background = background
        if transmission_maps is None:
            #calculate the transmission maps
            pass
        self.transmission_maps = transmission_maps
        self.tmaps_sims = None
        self.tmaps_exps = None
        self.simulated_result = None
        self.experimental_result = None
        logging.info('Experiment object created')

    @classmethod
    def from_config(cls, json_file_path):
        #return cls()
        pass

    def __str__(self):
        i = 50
        line = '-'*i
        text = [line,'|{1:^{0}}|'.format(i-2, 'Vaxadium Experiment'),line]
        text += ['Data Collections: {}'.format(len(self.data_collections))]
        text += ['Components: {}'.format(len(self.components))]
        text += ['Simulations: {}'.format(len(self.simulations))]
        text += [line]
        return '\n'.join(text)

    @property
    def n(self):
         return len(self.data_collections)

    @staticmethod
    def _map_transmission(sims_or_dcs, components, n_pixels, falsify=False):
        tmaps_obj = TransmissionMap({"n_pixels" : [n_pixels, n_pixels]})
        t = sims_or_dcs[0]
        [component.add_beam(t.beam) for component in components]
        if not falsify:
            maps = tmaps_obj.calculate(components, t.beam, t.detector).transpose((0,1,3,2))
        else:
            a = np.ones((2,2))
            b = np.ones(t.detector.n_pixels)
            maps = a[...,None, None] * b[None, None, ...]
        return maps

    def calc_transmission_maps(self, n_pixels=50, falsify=False):
        t0 = time.time()
        self.tmaps_sims = self._map_transmission(
                self.simulations,
                self.components,
                n_pixels,
                falsify,
                )
        self.tmaps_exps = self._map_transmission(
                self.data_collections,
                self.components,
                n_pixels,
                falsify,
                )
        proc_time = (time.time()-t0)*1000
        logger.info('Transmission maps calculated in {:6.4f} ms'.format(proc_time))

    def do_preprocess(self):
        for s in self.simulations:
            s.preprocess()
        for d in self.data_collections:
            d.preprocess()

    @staticmethod
    def _subtract_containers(sims_or_dcs, maps):
        container_attenuation_correction = maps[1, 0]
        return (sims_or_dcs[0].data
                - container_attenuation_correction * sims_or_dcs[1].data)

    def do_container_subtraction(self):
        t0 = time.time()
        self.simulated_result = self._subtract_containers(
                self.simulations,
                self.tmaps_sims
                )
        self.experimental_result = self._subtract_containers(
                self.data_collections,
                self.tmaps_exps
                )
        proc_time = (time.time()-t0)*1000
        logger.info('Containers subtracted in {:6.4f} ms'.format(proc_time))

    def do_simulation_extraction(self, function = 'standard'):
        self.extractor = fitting.Extraction.from_library(function)
        self.extractor.fit(self.simulations[0].tth_chi_r, self.simulated_result)
        logger.info('Simulation extraction complete. ' + str(self.extractor))

    d
