import numpy as np
import xraylib
import logging
import time

from vaxadium.transmission.transmission_map import TransmissionMap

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

    @property
    def chi(self):
        return self.pyfai.chiArray()

    @property
    def tth(self):
        return self.pyfai.twoThetaArray()

    @property
    def r(self):
        return self.pyfai.rArray()

    @property
    def detector_transmission(self):
        return self.calc_detector_transmission_correction().squeeze()

    def calc_detector_transmission_correction(self, energy = None, detector = None):
        if energy is None:
            energy = [self.beam.energy]
        detector = detector or self.detector
        #this method is a placeholder replacement for the Detector.transmission_from_origin(76.69)
        # which is sloooooooooooow #TODO tidy this up! 
        (d1,d2) = (np.arange(d) for d in detector.n_pixels)
        x,y = np.meshgrid(d1,d2)
        mu = np.array([xraylib.CS_Photo_CP(detector.material, e)/10 for e in energy]) * detector.density
        result = np.exp(-mu[..., None, None] * detector.thickness/self.pyfai.cos_incidence(y, x)[None, ...])
        return result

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
        self.detector_energies = detector_energies
        self.number_of_photons = number_of_photons
        self._preprocessed = False

    @property
    def detector_transmission(self):
        return self.calc_detector_transmission_correction(self.detector_energies)

    def preprocess(self):
        t0 = time.time()
        self.processed = (
                self.data 
                * (1-self.detector_transmission) 
                / self.solid_angle 
                / self.number_of_photons
                ).sum(0)
        proc_time = (time.time()-t0)*1000
        logger.info('Simulation preprocessed in {:6.4f} ms'.format(proc_time))

    def extract_parameters(self, function):
        # parameterise the processed data
        



        
    







    #
    #-------8<-------[ Data Processing Methods ]-----------------------------
    #
    def do_detector_transmission_correction(self):
        """
        Corrects the data for the transmission of the sensor.
        For the case of data that is a function of energy, each energy is
        corrected individually.
        """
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

    def calc_transmission_maps(self):
        #need to make the g4 set from the list of simulations, and the nx 
        # ones from the data_collections
        tmaps_obj = TransmissionMap({"n_pixels" : [50, 50]})
        maps = []
        for t in [self.simulations[0], self.data_collections[0]]:
            [a.add_beam(t.beam) for a in self.components]
            maps += [tmaps_obj.calculate(self.components, t.beam, t.detector).transpose((0,1,3,2))]
        return maps

    def do_container_subtraction(self):
        raise NotImplementedError
        # below two lines are what it once was. Make it clever. 
        container_attenuation_correction = maps[1, 0]
        subcap_g4 = (sample_g4 - container_attenuation_correction * capill_g4)


    def do_simulation_extraction(self):
        """ Extract the parameters from the simulation[0]
        Dean, this is obviously an experiment level thing, as it requires access
        to multiple simulations... ? _DOES IT THOUYGH_

        """
        raise NotImplementedError
        from vaxadium.g4diffsim.fitting import n_rotated_exponentials
        # this line down copied from old vvvvvvvvvv
        subcap_g4 = (sample_g4 - container_attenuation_correction * capill_g4)
        
        data = subcap_g4[0].ravel() 
        the_function = someexpos_rot3
        # plt.imshow(someexpos((g4_tth,g4_chi,g4_r),0,1,10,10).reshape(101,101))
        try: 
            popt_sam, _ = opt.curve_fit(the_function,(g4_tth,g4_chi,g4_r),data, p0 = [0.0005,1.0]+[1e0,10,10]*1+[1e-2,1e3,1e3]*2+[1e-2,1e2,1e2]*2, bounds = (0,1e6))
            #popt_sam, _ = opt.curve_fit(the_function,(g4_tth,g4_chi,g4_r),data, p0 = [0.005,1e-1,200.,200.,]+[1e-1,1e5,1e5]*1+[1e-2,1e3,1e3]*4, bounds = (0,1e6))
            #popt_sam, _ = opt.curve_fit(someexpos_rot2,(g4_tth,g4_chi,g4_r),data, p0 = [0.001]+[0.05,1.e2,1.e2]*5, bounds = (0,1e4))
            #popt_sam, _ = opt.curve_fit(lorentz4_rot,(g4_tth,g4_chi,g4_r),data, p0 = [0.1,0.1,0.1]*4+[0.001], bounds = (-5,100))
        except RuntimeError:
            print ("refinement did not converge, retrying with tighter limits")
            popt_sam, _ = opt.curve_fit(the_function,(g4_tth,g4_chi,g4_r),data, p0 = [0.000001]+[0.01,1.e3,1.e3]*5, bounds = (0,1e7))
            #popt_sam, _ = opt.curve_fit(lorentz4_rot,(g4_tth,g4_chi,g4_r),data, p0 = [0.1,0.,0.1]*4+[0.001], bounds = (-5,10))
        
        #data_fitted = lorentz4_rot((g4_tth, g4_chi, g4_r), *popt_sam)
        data_fitted = the_function((g4_tth, g4_chi, g4_r), *popt_sam)
        ss_res = np.square(data-data_fitted).sum()
        mean_val = np.mean(data)
        ss_tot = np.square(data - mean_val).sum()
        R_squared = 1 - ss_res/ss_tot
        print (popt_sam[0])
        print (popt_sam[1])
        for i in range(len(popt_sam)/3):
            print("{:6.3e} {:6.3e} {:6.3e}".format(popt_sam[3*i+2],popt_sam[3*i+3],popt_sam[3*i+4])) 
        print ("R-squared for this function is %3.6f" % float(R_squared))








