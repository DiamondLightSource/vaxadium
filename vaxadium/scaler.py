import json
import logging
from pathlib import Path

import numpy as np

from vaxadium.io.nxxpdf_nexus_reader import NxxpdfNexusReader
from vaxadium.io.geant4_nexus_reader import G4NexusReader
from vaxadium.io import nexus_serializer
from vaxadium.configuration import CONFIGKEYS
from vaxadium.physics import g0_minus_one, atom_number_density
logger = logging.getLogger(__name__)


class TopHatter:
    def __init__(self):
        pass

class FourierTransformer:
    def __init__(self):
        pass


class ScaledExperiment:
    """
    A ScaledExperiment is the holder of the result from a single Experiment.
    it has a differential scattering cross section ready for further maths fun.
    """
    def __init__(self, q, dscs, rho, g0_minus_1):
        self.q = q
        self.dscs = dscs
        self.rho = rho
        self.g0_minus_1 = g0_minus_1

    @classmethod
    def from_experiment(cls, q, dscs, experiment):
        #calculate rho and g0_minus_1 from the expeiment object
        sample = experiment.components[0]
        rho = atom_number_density(sample.material, sample.density)
        g0 = g0_minus_one(sample.material)
        return cls(q, dscs, rho, g0)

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
    def __init__(self, n_points, save_filepath='', experiments=[]):
        self.n_points = n_points
        self.save_filepath = save_filepath
        self.experiments = experiments
        self.tophatter = TopHatter()
        self.fourier_transformer = FourierTransformer()

    @property
    def data(self):
        return None # TODO can a property setter be useed as a clever way of adding results?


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

    def process(self, slice=None):
        """
        process runs the experiments in scaled through the as-defined process
        updates self.sofq, self.dofr, etc.
        """
        pass

class illDefinedExperimentException(Exception):
    pass

def scale_experiment(experiment, user_configuration):
    #do something to the experiment
    # (scale it, dickhead)

    #this function requires that the experiment has been suitably preprocessed.
    #we chgeck that here before proceeding.
    if experiment.tmaps_exps is None:
        raise illDefinedExperimentException('no tmaps_exps on experiment')
    if experiment.extractor is None:
        raise illDefinedExperimentException('no extractor object on experiment')
    if experiment.extractor.r_squared is None:
        raise illDefinedExperimentException('no successful extractor on experiment')

    #interpolate simulation data onto experiment detector
    interpolated = experiment.extractor.interpolate(
            experiment.data_collections[0].tth_chi_r
            )

    # we need q and dscs in order to make scaled experiment
    q = np.arange(user_configuration[CONFIGKEYS.QMIN],
                  user_configuration[CONFIGKEYS.QMAX_INST],
                  user_configuration[CONFIGKEYS.QSTEP]
            )

    scaled = ScaledExperiment.from_experiment(q, dscs, experiment)

    return scaled






def helper_function(config_filepath, nxxpdf_filepath):
    raise DeprecationWarning
    logging.info('helper function assembling experiment from configuration:'
                 ' {} and nxs file {}'.format(config_filepath, nxxpdf_filepath)
                 )
    try:
        with open(Path(config_filepath).expanduser(), 'r') as f:
            config = json.load(f)
    except FileNotFoundError as e:
        print('config path wrong')
        logger.error('config path wrong, {}'.format(config_filepath) + str(e))
        raise
    nxxpdf = NxxpdfNexusReader()
    nxxpdf.read(nxxpdf_filepath)
    experiment = nexus_serializer.serialize(nxxpdf, 'experiment')
    simulations = []
    for i, data_collection in enumerate(experiment.data_collections):
        try:
            filepath = config[CKEYS.COMPONENTn_SIMULATION_FILEPATH.format(i)]
        except KeyError:
            err = ('Cannot find path in supplied simulation config '
                   'file. Supplied config filepath:{}, expecting key:'
                   '{}').format(config_filepath,
                                CKEYS.COMPONENTn_SIMULATION_FILEPATH.format(i)
                                )
            logger.error(err)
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
    """
    The scaler object takes an experiment object and scales it.
    One good question could be why this is an object and not a fucntion...?
    The output is a scaled experiment. so it sounds like a function.

    or a ScaledExperiment with a factory classmthod?
    """

    def __init__(self, experiment=None, config_dict={}, config_filepath=None):
        raise DeprecationWarning
        self._log_message = None
        config_from_file = self.load_config_path(config_filepath)
        self.config = {**defaultconfig, **config_from_file, **config_dict}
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

    def preprocess(self):
        """
        is going to do fitting, absorption correction calcs, ....
        for simulation in self.simulations:
            simulation.preprocess()
        #now do the conmtainer subtreaction with the absorption correction
        # finally, extract the parameters from the resulting dataset

        for data_colelction in self.data_collections:
            data_colelction.preprocess()
        #now do the conmtainer subtreaction with the absorption correction
        # finally, extrapolate the simulated parameters onto the experiemnt coords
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
            > method to calculate te rho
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

