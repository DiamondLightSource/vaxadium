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
    def __init__(self, data=None, pyfai=None, detector=None, beam=None):
        self.data = data
        self.pyfai = pyfai
        self.detector = detector
        self.beam = beam
    def preprocess(self, transmission_map):
        pass

    @property
    def solid_angle(self):
        return self.pyfai.solidAngleArray(absolute=True)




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
    def __init__(
            self,
            data = None,
            pyfai = None,
            detector = None,
            beam = None,
            detector_energies = None,
            number_of_photons = 0,
            ):
        super().__init__(data, pyfai, detector, beam)
        self.detector_eneergies = detector_energies

    def _configure(self):
        if self.data is None:
            #load some data
            pass
        if self.pyfai is None:
            #confiture the pyfair
            pass



        self.g4metadata = None # previously this was all fo the metadata from the simuilation; pixel sizes, energy, energies, number_of_photons,
        self.g4samplemetadata = None
        self.detector_information = None
        self.pixels = None
        self._omexpnmut = None



    #
    #-------8<-------[ Data Processing Methods ]-----------------------------
    #
    def do_detector_transmission_correction(self):
        """
        Corrects the data for the transmission of the sensor.
        For the case of data that is a function of energy, each energy is
        corrected individually.
        For the case of data that is not a function of energy, the _energy_ key
        from the g4metadata is used.
        """
        # check all the things we need are in place before starting
        assert self.data is not None, "data has not been read, run read()"
        assert self.azimuthal_integrator is not None, "An azimuthal integrator needs to be defined, run create_azimuthal_integrator()"
        assert all([t in self.detector_information.keys() for t in ['composition', 'density', 'thickness']]), "detector info needs to be defined"
        assert self.pixels is not None, "No pixels in the g4metadata"
        if self._omexpnmut is None:
            # find mu as a function of energy for the sensor
            if 'energies' in self.g4metadata:
                mass_attenuation = np.array([xraylib.CS_Photo_CP(self.detector_information['composition'], e) for e in self.g4metadata['energies']])
            else:
                mass_attenuation = xraylib.CS_Photo_CP(self.detector_information['composition'], self.g4metadata['energy'])
            mu = self.detector_information['density'] * mass_attenuation
            # find thickness as a function of pixel index
            cosa = np.fromfunction(self.azimuthal_integrator.cos_incidence,self.pixels,dtype=np.float32)
            thickness = self.detector_information['thickness'] / 10 / cosa

            # multiply it all together
            mut = np.outer(mu,thickness).reshape(len(mu),*thickness.shape)
            self._omexpnmut = 1 - np.exp(-mut)
        for i in range(self.data.shape[0]):
            self.data[i] = self.data[i] * self._omexpnmut

    def do_energy_integration(self):
        assert self.data is not None, "data has not been read, run read()"
        self.data = self.data.sum(tuple(range(self.data.ndim-2)))

    def do_solid_angle_correction(self):
        assert self.data is not None, "data has not been read, run read()"
        assert self.azimuthal_integrator is not None, "An azimuthal integrator needs to be defined, run create_azimuthal_integrator()"
        solid_angle = self.azimuthal_integrator.solidAngleArray(self.pixels,absolute=True)
        self.data = self.data/solid_angle

    def do_normalisation_to_incident_photons(self):
        assert self.data is not None, "data has not been read"
        self.data = self.data / self.g4metadata['number_of_photons']
    #
    #----------------8<-------------[ Sample Information Methods ]------------------
    #
    def get_number_of_samples(self):
        return self.nexusReader.discover_numberofsamples()
    def get_sample_information_by_sample_number(self,number):
        return self.nexusReader.read_g4samplemetadata('sample_{}'.format(number))
    def create_sample_dictionary(self):
        n = self.get_number_of_samples()
        samples = {}
        for i in range(n):
            s = self.get_sample_information_by_sample_number(i)
            # calc molar fractions from mass fractions
            atomic_weights = np.array([xraylib.AtomicWeight(xraylib.SymbolToAtomicNumber(e)) for e in s['atoms']])
            total_weight = atomic_weights.sum()
            s['molar_fractions'] = list(total_weight * np.array(s['mass_fractions']) / atomic_weights)
            samples[i] = s
        self.samples = samples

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
        self.simulations = simulations or []
        self.background = background
        if transmission_maps is None:
            #calculate the transmission maps
            pass
        self.transmission_maps = transmission_maps
        logging.info('Experiment object created')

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

