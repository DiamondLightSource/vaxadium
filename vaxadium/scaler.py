import json
import logging
from pathlib import Path

import numpy as np

from vaxadium.io.nxxpdf_nexus_reader import NxxpdfNexusReader
from vaxadium.io.geant4_nexus_reader import G4NexusReader
from vaxadium.configuration import CONFIGKEYS
from vaxadium.physics import g0_minus_one, atom_number_density
from vaxadium.constants import DATAKEYS as DKEYS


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
    def __init__(self):
        self.tophatter = TopHatter()
        self.fourier_transformer = FourierTransformer()
        self.experiments = []
        self.axis_values = []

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
        pass

    def add_scaled_experiment(self, axis_value, scaled):
        assert isinstance(axis_value, dict), 'axis_value should be a dict'
        #do some things
        self.axis_values.append(axis_value)
        self.experiments.append(scaled)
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
    #this function requires that the experiment has been suitably preprocessed.
    #we check that here before proceeding.
    if experiment.tmaps_exps is None:
        raise illDefinedExperimentException('no tmaps_exps on experiment')
    if experiment.extractor is None:
        raise illDefinedExperimentException('no extractor object on experiment')
    if experiment.extractor.r_squared is None:
        raise illDefinedExperimentException('no successful extractor on experiment')

    #interpolate simulation data onto experiment detector
    interpolated = experiment.do_interpolation()

    # we need q and dscs in order to make scaled experiment
    q = np.arange(user_configuration[CONFIGKEYS.QMIN],
                  user_configuration[CONFIGKEYS.QMAX_INST],
                  user_configuration[CONFIGKEYS.QSTEP]
                  )

    # normalise by flux
    #TODO either read the i0 from the file along with the data, or accept a configuration key for this
    for dc in experiment.all_data_collections:
        dc.apply(lambda x: x/dc.beam.normalisation, DKEYS.NORMIO)

    # normalise to solid angle
    for dc in experiment.all_data_collections:
        dc.apply(lambda x: x/dc.solid_angle, DKEYS.SOLID_ANGLE)

    # subtract empty beamline from all data collections
    for dc in experiment.data_collections:
        dc.apply(lambda x: x-experiment.background.data, DKEYS.SUBBAK)

    # calculate / get the transmission maps? and formulate corrections
    container_attenuation_correction = experiment.tmaps_exps[1,0]
    sample_attenuation_correction = experiment.tmaps_exps[0,0] * experiment.tmaps_exps[0,1]

    # subtract capillary from sample
    dcs = experiment.data_collections
    subcap = dcs[0].data - dcs[1].data * container_attenuation_correction
    dcs[0].set_new_data(subcap, DKEYS.SUBCAP)

    # scale the interpolated so that it becomes a differential scattering cross
    # section.
    #TODO why is this being done here... could it be done earlier? 
    sample_length_m = -experiment.components[0].path_length_canon([0,0,100]) / 100
    sample_density_atoms_per_cubic_metre = 



    # generically prepare for iteration

    # ITERATE

    #    scale the subcap

    #    subtract the interpolated from the data

    #    correct for detector transmission

    #    correct for sample attenuation

    #    integrate to 1d

    #    qsq integral 

    #    correct the previous scale factor

    scaled = ScaledExperiment.from_experiment(q, experiment.data_collections[0].data, experiment)

    return scaled



