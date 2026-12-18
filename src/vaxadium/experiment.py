import logging
import time

import numpy as np
from pyFAI import units as pyFAIunits
from scipy.interpolate import RectBivariateSpline

from vaxadium.configuration import CONFIGKEYS
from vaxadium.constants import PHYSICAL
from vaxadium.core.axis_generators import get_ai_params
from vaxadium.physics import atom_number_density
from vaxadium.simulation import (
    ShellModel,
    cos_nodes,
    pairs_for,
    pixel_phi,
    transmission_maps,
)

logger = logging.getLogger(__name__)


class Experiment:
    """
    A thin, lightweight description of the experiment. either comes from a
    nexus file via a serializefr factory, or made manually

    is it anything more than just a tuple of components?
    yes! it has the background in there. and possibly some other things....?
    well. what links the experiment? The componennts. And what do the components give?
    the transmission maps.


    TO BE EXPLICIT:
    an experiment is multiple data collections by definition, since there's a
    basckground etc so each (what was componment) is actually a data collection?


    """

    def __init__(
        self,
        components,
        data_collections,
        simulations,
        background,
        transmission_maps=None,
        mask=None,
        sim_attenuators=None,
        sensor_threshold=None,
        counting=None,
    ):
        """the zeroth component is the  innermost. therfore a sample with no container
        will be :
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
            # calculate the transmission maps
            pass
        self.transmission_maps = transmission_maps
        # the simulations' own attenuators, at the simulated densities
        self.sim_attenuators = sim_attenuators
        # the detector's lower energy threshold (keV), or None
        self.sensor_threshold = sensor_threshold
        # the counting response's pixel settings (R(E) v2), or None (v1)
        self.counting = counting
        self.tmaps_exps = None
        self.shell_model = None
        self.experimental_result = None
        self._gain = 0  # the last gain, for reference
        self.mask = mask
        logging.info("Experiment object created")

    @classmethod
    def from_config(cls, json_file_path):
        # return cls()
        pass

    def __str__(self):
        i = 50
        line = "-" * i
        text = [line, "|{1:^{0}}|".format(i - 2, "Vaxadium Experiment"), line]
        text += ["Data Collections: {}".format(len(self.data_collections))]
        text += ["Components: {}".format(len(self.components))]
        text += ["Simulations: {}".format(len(self.simulations))]
        text += [line]
        return "\n".join(text)

    def __eq__(self, other):
        """
        two experiments are declared as equal if:
           1) the components are the same
           2) the simulations are the same
        """
        if type(self) is type(other):
            try:
                sims = [a == b for a, b in zip(self.simulations, other.simulations)]
                comp = [a == b for a, b in zip(self.components, other.components)]
                bools = sims + comp
                logger.debug(
                    "comparison of {} and {} --> {}".format(
                        self.__repr__(), other.__repr__(), bools
                    )
                )
                return all(bools)
            except IndexError:
                return False
        else:
            return False

    @property
    def n(self):
        return len(self.data_collections)

    @property
    def detector_shape(self):
        return self.data_collections[0].detector.n_pixels

    @property
    def all_data_collections(self):
        return [self.background] + self.data_collections

    def _data_transmission(self, n_pixels, n_voxels):
        """Transmission maps for the data, [scatterer, attenuator, rows, cols]:
        calculated on a coarse grid of pixels, in each pixel's direction (from
        pyFAI, as the simulation's are from the shell), and interpolated to
        every pixel. Pairs that are not needed are 1."""
        ai = self.dc.pyfai
        shape = ai.detector.shape
        coarse = [
            (np.arange(n) + 0.5) * size / n - 0.5
            for n, size in zip(
                (min(n_pixels, shape[0]), min(n_pixels, shape[1])), shape
            )
        ]
        d1, d2 = np.meshgrid(*coarse, indexing="ij")
        z, y, x = ai.calc_pos_zyx(d1=d1, d2=d2, corners=False)
        directions = np.stack((x, y, z), axis=-1)
        directions /= np.linalg.norm(directions, axis=-1, keepdims=True)
        n = len(self.components)
        maps = transmission_maps(
            self.components, self.dc.beam, directions, pairs_for(n > 1), n_voxels
        )
        rows, cols = (np.arange(m) for m in shape)
        result = np.ones((n, n) + tuple(shape))
        for (i, j), coarse_map in maps.items():
            kx, ky = (min(3, len(c) - 1) for c in coarse)
            if kx == 0 or ky == 0:
                result[i, j] = coarse_map.mean()
                continue
            spline = RectBivariateSpline(*coarse, coarse_map, kx=kx, ky=ky)
            result[i, j] = spline(rows, cols)
        return result

    @property
    def sample(self):
        return self.components[0]

    @property
    def dc(self):
        return self.data_collections[0]

    def calc_transmission_maps(self, n_pixels=50, n_voxels=64):
        t0 = time.time()
        self.tmaps_exps = self._data_transmission(n_pixels, n_voxels)
        proc_time = (time.time() - t0) * 1000
        logger.info("Transmission maps calculated in {:6.1f} ms".format(proc_time))

    @staticmethod
    def _do_preprocess(list_of_things_to_preprocess):
        for thing in list_of_things_to_preprocess:
            thing.preprocess()

    def do_experimental_preprocess(self):
        raise DeprecationWarning
        self._do_preprocess(self.data_collections)

    def do_background_preprocess(self, set_pyfai=True):
        if set_pyfai:
            logger.debug("overwriting background pyfai with dc0")
            self.background.pyfai = self.data_collections[0].pyfai

    @staticmethod
    def _subtract_containers(sims_or_dcs, maps, also_correct_attenuation=False):
        if len(sims_or_dcs) == 1:
            logger.debug("no container to subtract...")
            if also_correct_attenuation:
                return sims_or_dcs[0].data / maps[0, 0]
            else:
                return sims_or_dcs[0].data
        else:
            container_attenuation_correction = maps[1, 0]
            thing = (
                sims_or_dcs[0].data
                - container_attenuation_correction * sims_or_dcs[1].data
            )
            if also_correct_attenuation:
                return thing / maps[0, 0] / maps[0, 1]
            else:
                return thing

    def do_experimental_container_subtraction(self):
        raise NotImplementedError
        self.experimental_result = self._subtract_containers(
            self.data_collections, self.tmaps_exps
        )
        logger.info("experimental container subtraction complete")

    def pixel_angles(self):
        """2θ (deg), φ out of the vertical plane (deg) and the cosine of the
        angle of incidence on the sensor, for every pixel of the sample's
        detector"""
        dc = self.dc
        tth = np.degrees(dc.tth)
        phi = pixel_phi(dc.chi)
        return tth, phi, dc.cos_incidence

    def prepare_simulation(self, polarization_factor, n_voxels=64):
        """The simulated sample scattering as a smooth function of each
        pixel's 2θ, φ and angle of incidence (:class:`ShellModel`)"""
        tth, phi, cos_alpha = self.pixel_angles()
        sensor = self.dc.detector
        container = self.simulations[1] if len(self.simulations) > 1 else None
        self.shell_model = ShellModel(
            self.simulations[0],
            container,
            self.sim_attenuators,
            self.dc.beam,
            n_voxels,
            polarization_factor,
            (sensor.material, sensor.density, sensor.thickness),
            cos_nodes(cos_alpha),
            self.sensor_threshold,
            self.counting,
        )
        self.shell_model.check_coverage(tth[self._unmasked], phi[self._unmasked])
        logger.info("simulation model prepared")

    @property
    def _unmasked(self):
        if self.mask is None:
            return np.ones(self.detector_shape, bool)
        return self.mask == 0

    def do_interpolation(self):
        """The simulated sample scattering at every pixel, in electron units
        per atom (the data's units after the gain), without attenuation and
        with the data's ε(E₀) and polarisation already divided out"""
        tth, phi, cos_alpha = self.pixel_angles()
        unmasked = self._unmasked
        interpolated = np.zeros(tth.shape)
        interpolated[unmasked] = self.shell_model(
            tth[unmasked], phi[unmasked], cos_alpha[unmasked]
        )
        # per atom of the sample as simulated: density × volume fraction
        sample = self.components[0]
        sample_length_m = sample.path_length_canon([0, 0, 100]) / 100  # cm -> m
        simulated_density = self.sim_attenuators[0].density
        sample_rho = atom_number_density(sample.material, simulated_density)
        scaled = (
            interpolated
            / sample_length_m
            / sample_rho
            / (PHYSICAL.ELECTRON_RADIUS**2).magnitude
        )
        return scaled.reshape(self.detector_shape)

    def validate_qmax_inst_against_mask(self, configuration):
        """Check that the mask does not leave us with empty histogram bins
        return None for no change or a new QMAX_INST if nexessary"""

        if self.mask is None:
            return None

        dummy_data = np.ones(self.dc.pyfai.detector.max_shape)
        q, ai_range, ai_npts = get_ai_params(
            configuration[CONFIGKEYS.QMIN],
            configuration[CONFIGKEYS.QMAX_INST],
            configuration[CONFIGKEYS.QSTEP],
        )
        r = self.dc.pyfai.integrate1d(
            dummy_data,
            ai_npts,
            radial_range=ai_range,
            unit=pyFAIunits.Q_A,
            mask=self.mask,
            correctSolidAngle=False,
        )
        last_nonempty_bin_reversed_idx = np.nonzero(r.count[::-1])[0][0]
        if last_nonempty_bin_reversed_idx == 0:
            # then there's no zeros at the end and we're good to go
            return None
        else:
            first_empty_bin_idx = ai_npts - last_nonempty_bin_reversed_idx - 1
            # find the q matching the mask limit
            new_qmax_inst = q[first_empty_bin_idx - 1]
            logger.info(
                "setting qmax_inst to {} to match mask limits".format(new_qmax_inst)
            )
            return new_qmax_inst
