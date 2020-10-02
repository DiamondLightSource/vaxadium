import json
import logging
from pathlib import Path
from vaxadium.nexus.nxxpdf_nexus_reader import NxxpdfNexusReader
from vaxadium.nexus.geant4_nexus_reader import G4NexusReader
from vaxadium.nexus.serializers import nexus_serializer
from vaxadium.configuration import CKEYS, defaultconfig
from vaxadium.constants import KEYS
from vaxadium import vlog

logger = logging.getLogger(__name__)

def helper_function(config_filepath, nxxpdf_filepath):
    try:
        with open(Path(config_filepath).expanduser(), 'r') as f:
            config = json.load(f)
    except FileNotFoundError:
        print('config path wrong')
        raise
    nxxpdf = NxxpdfNexusReader()
    nxxpdf.read(nxxpdf_filepath)
    experiment = nexus_serializer.serialize(nxxpdf, 'experiment')
    simulations = []
    for i, data_collection in enumerate(experiment.data_collections):
        try:
            filepath = config[KEYS.SIMULATIONn_FILEPATH.format(i)]
        except KeyError:
            err = ('Cannot find path in supplied simulation config '
                   'file. Supplied config filepath:{}, expecting key:'
                   '{}').format(config_filepath, 
                                KEYS.SIMULATIONn_FILEPATH.format(i)
                                )
            logger.error(err) # where does this go? 
            raise
        sensor_params = data_collection.detector.sensor
        g4nxs = G4NexusReader()
        g4nxs.read(filepath)
        simulation = nexus_serializer.serialize(g4nxs, 'simulation')
        simulation.detector.apply_params(sensor_params)
        simulations += [simulation]
    experiment.simulations = simulations
    return experiment

class Scaler:
    _f_handler = None

    def __init__(self, experiment=None, config_dict={}, config_filepath=None):
        self._log_message = None
        config_from_file = self.load_config_path(config_filepath)
        self.config = {**defaultconfig, **config_from_file, **config_dict}
        self.setup_logger(self.config[CKEYS.LOGFILE_PATH])
        logger.info('Scaler object constructed')

        if self._log_message is not None:
            logger.error(self._log_message)
            self._log_message = None

        for k,v in config_from_file.items():
            if k in config_dict:
                warn = ('Duplicate configuration supplied, key = {}. '
                        'Overwriting config file value ({}) with value from '
                        'dictionary ({})').format(k, v, config_dict[k])
                logger.warning(warn)
        self.experiment = experiment

    def __str__(self):
        i = 80
        line = '-'*i
        text = [line,'|{1:^{0}}|'.format(i-2, 'Vaxadium Scaler object'),line]
        text += ['Current Configuration:']
        for k,v in self.config.items():
            text += ['{:>20} : {}'.format(k,v)]
        text += [line]
        text += [str(self.experiment)]
        return '\n'.join(text)

    def load_config_path(self, config_path):
        try:
            with open(config_path, 'r') as f:
                config = json.load(f)
        except FileNotFoundError:
            self._log_message = 'Config file ({}) cannot be found'.format(config_path)
            config = {}
        except TypeError:
            config = {}
        return config

    @classmethod
    def setup_logger(self, filename):
        if self._f_handler is not None:
            logger.warning('a log file handler is already set up in this workspace.')
        elif filename is not None:
            path = Path(filename).expanduser().absolute()
            f_handler = logging.FileHandler(path, mode='w')
            f_handler.setLevel(logging.DEBUG)
            f_format = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
            f_handler.setFormatter(f_format)
            vlog.addHandler(f_handler)
            self._f_handler = f_handler

    @property
    def n(self):
        raise NotImplementedError
        if KEYS.SAMPLE_NUMBER in self.nxxpdf.params.keys():
            return self.nxxpdf.params[KEYS.SAMPLE_NUMBER]
        else:
            return 0


    def get_simulations(self):
        """
        inspect nxs file, look for number of data files involved in total and therfore number of sims required
        inspect config for paths to those sims
        for each sim not present, serialise into a mac and run (need to consider an mpi call here? raise NotImplementedError!

        for eachi simliation result found following that, make a g4nxswrapperthing
        
        hmmm. feels clunky, since the information for which simuilation nxs file to use is in the supplied config and not in the nxxpdf
        furthermore this makes the nxxpdf object critical and we're keen to make it accessible for data not stored in this format. 
        so makle an EXPERIMENT class whcih can be serialized from the nxs, or created by the user.
        what does this class need to do? 
            * have a list of components (not sure what class they are at this point - basically an attenuator?
                > each component has a simulation object
                    - each simulation object 
        
        so how would one construct this experiment object from interactive mode or a json? 
        experiment
        """
        """
        for sim in sims_required:
            # try and find the relevant information in the configuration for this simulation
            try:
                pass
        """

    def preprocess(self):
        """
        is going to do fitting, absorption correction calcs, ....
        for simulation in self.simulations:
            preprocessor = g4preprocessor()
            preprocessor.process(simulation)
        for experiment in self.experiments:
            preprocessor = nxxpdfpreprocessor()
            preprocessor.process(experiment)
        """
        pass
    def iterate_scaling(self):
        """
        dot he famous loop
        """
        pass
    def postprocess(self):
        """
        final scaling, integration, top hat, lorch, ft...
        """
        pass
    def save_output(self):
        pass

    def scale(self):
        """ the top level method. This is going to spell out step by step the
        methods that are going to be used. should take the form of sekf.this and seld.that()
        all of the config will be in the .config object.

        for the moment, we will spoof the database with our own mini version? (will need ispby
        instance codes) for both transmission map paths and simulationS capital s to emphasise
        we need this to find the simulation of the container

        """
        self.get_simulations()
        self.get_nxs_files()
        self.preprocess()
        self.iterate_scaling()
        self.postprocess()
        self.save_output()














    def load_config(self, config_filepath):
        with open(config_filepath, 'r') as f:
            self.config = json.load(f)
    def load_experimental(self, experimental_filepath):
        self.exp = NxxpdfNexusReader()
        self.exp.read(experimental_filepath)
    def load_simulation(self, simulation_filepath):
        self.sim = G4NexusReader()
        self.sim.read(simulation_filepath)
    def pre_process(self):
        #pre processes everything?
        pass
    def extract_geant4(self):
        pass
        #call extract on the
    def scale(self):
        # the preprocessor corrects for the non ideal detector,
        g4_pre_processor = G4PreProcessor()
        g4_pre_processor.process(self.sim)

        g4_extractor = G4Extractor()

        """
        The main processing instruction
        what does this need to do, and what does it need to do it?

        step 1 - create all the objects we're going to need
        ---------------------------------------------------
        o simulation transmission maps (thin wrapper which opens a nexus file and gets the data)
        o simulation data (thin wrapper on output from g4diffsims in our case)
          - load the data
          - correct for non-ideal detector
            > needs an aximuthal integrator to get incidence angle
            > needs detector thickness, composition, density for mu
          - do an energy integration (nothing else needed) - assumption here is that we can just subtract container sim from sample.
          - correct for solid angle (needs ai)
          - correct for incident photons (divides by intenal number)
        o experiment data (wrapper on i15-1-12345.preprocessedindawn.nxs)
          - load the calibration and make an ai and form the detector correction
          - get the data (recalling that it might be multidimensional and we'll basically apply the same thing to everything)
          - provide canonical chemical formula (but interface so interactive user can override)
            > mehtod to calculate the KM sum
            > method to calculate the sum of the f**2s
            > method to calculate rho
            > method to calculate g0-1

        step 2 - Do the extraction from the simulation
        ----------------------------------------------
        o correct the container simulation for attenuation and subtract from sample simulation [extract_geant4.py:490]
          - needs the simulation transmission maps object
          - needs the _n_ simulations (actually pretty sure we only support 1 container at this stage at this stage)
        o fit a function to the sim data
          - needs a function
          - needs the data from above
          - needs tth, chi, r from the ai above
        o extrapolate fit onto real detector geometry
          - needs instrument ai

        step 3 - pre-process the experimental data
        ------------------------------------------
        o subtract the background scattering from the sample and container scattering
          - data have already been normalised, etc. this is straightforward
        o correct the container data for attenuation in the sample and subtract from the sample scattering
          - needs the experimetnal transmission map object
        o convert to per-atom scattering
          - needs atom number desnity, calc from formula+mass_density -> xraylib -> mols per m3 -> atoms per m3 [run.py:510]

        step 4 - iterate the scaling (climb the mountain)
        -------------------------------------------------
        o keep the attenuation correction close to hand
        o scale the experimental data by the "new" scale factor
        o subtract the per-atom-sim data from the per-atom-exp data
        o correct the result by the attenuation correction and the detector efficiency correction
          - detector correction should be calculated when the ai is made
        o integrate to 1d
          - requires experiment.ai
        o calculate the qsq integral, the k_m sum, alter the gain as required
          - needs density and composition for km (km should be calculated at file parsing)

        step 5 - post-process the scaled data
        -------------------------------------
        o divide by the sum of the square iof the form factors or is that the square of the sum (this should be done when parsing the file)
          - requires composition and q

        step 6 - our love is reciprocal
        -------------------------------
        o define the r-range
        o crop the data at qmax and do the top hat processing
        o lorch FT (s(q) -> h(r) -> g(r) -> d(r)















        The same thing, but for the calculation of the maps. This code won't live here but whatever

        step 1 - collect the classes we need


        step 2 - (when does this happpen? - when the file is on disk? you've already wreitten a thing which open the i15-1-12345.nxs file and
                 spaffs a bunch of stuff into json files. But we need the calibration, and saving that in a json file to just try and parse it
                 sounds like shit to me. So the thing that creates the transmission map needs to know the real calibration, which we'll just
                 open directly from the file. The simultion doesn't need that (in fact, it's better that every simulation is comparable so
                 should not just be done from the file but shiould be done against the same config every time.
                 so from a zocalo perspective, step 1 is open the file and get the json file, which allows this step and the simulation to
                 take place simulataneously

                 but this _also_ feels like shit

                 why open the file to grab metadata twice in a row

                 i guess we need different things shrug

                 so this opens the file, make an ai from the calibration, and constructs the attenuators, and gets the beam energy and size,
                 and does it, and saves it in a file how much overlap is there?



        """
        pass

