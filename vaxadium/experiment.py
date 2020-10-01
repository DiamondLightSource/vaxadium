import logging

logger = logging.getLogger(__name__)

class Component:
    """
    A component object describes a part of the sample. so a powder in
    a capillary is two components, the powder, and the capillary.

    the canonical "SAMPLE" is just the Component the user is interested in
    Every component has EXACTLY one:
        * attenuator object for doing absorption

    we use this wrapper instead of the attenuator directly for extensibility purposes
    """
    def __init__(self,  attenuator):
        self.attenuator = attenuator

class DataCollection:
    """
    A datacollection is essentially a thin API object which either comes from a nxs file or
    is manually constructed by the user. A data_collection has EXACTLY one:
        * dataset
        * pyFAI
    """
    def __init__(self, data=None, pyfai=None):
        self.data = data
        self.pyfai = pyfai
    def preprocess(self, transmission_map):
        pass

class Simulation(DataCollection):
    """
    The simulation needs to be able to do everything the satacollection can do 
    but also needs to manage the extraction process

    A wrapper class for a geant4 simulation. Not the same as the nexus reader
    which exclusievly reads the file and parses the info.
    this is a higher level wrapper which acts as an inteface to the g4 reader,
    but also handles the creation of a simulation which is not available.
    also does the preprocees maths, the attenutaion correction, the interpolation, etc
    A simulation has n components (ie g4 components) in it. hmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmm

    def __init__(self, data=None):
        self.data = data
    def preprocess(self):
        pass
    """
    def __init__(self, data=None, pyfai=None):
        super().__init__(data,pyfai)
        self.energy_bins = energy_bins
        self.what_else_needs_to_go_here = None # TODO START WORK HERE. IS THIS DONE IN 
    def extract(self):
        pass


class Background:
    def __init__(self, data):
        self.data = data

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
        logging.info('Experiment object created')

    def __str__(self):
        return 'this is the output from the experiment object, at some stage it can also call __str__ on the sub objects'

    @property
    def n(self):
         return len(self.data_collections)


