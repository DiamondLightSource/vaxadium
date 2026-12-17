import logging

import numpy as np

from vaxadium.constants import DATAKEYS as DKEYS
from vaxadium.physics import detector_efficiency

logger = logging.getLogger(__name__)


class LABELS:
    RAW = "raw"
    PREPROCESSED = "preprocessed"


class Component:
    """
    A component object describes a part of the sample. so a powder in
    a capillary is two components, the powder, and the capillary.

    the canonical "SAMPLE" is just the Component the user is interested in
    Every component has EXACTLY one:
        * attenuator object for doing absorption

    we use this wrapper instead of the attenuator directly for extensibility purposes
    """

    def __init__(self, attenuator):
        self.attenuator = attenuator


class DataHolder:
    def __init__(self, data=None, name=""):
        self.set_raw_data(data)
        self.name = name

    @property
    def data(self):
        return self._data[self._current_data_label]

    def set_raw_data(self, data):
        self._data = {}
        self.set_new_data(data, DKEYS.RAW)

    def reset_data(self):
        self._data = {DKEYS.RAW: self._data[DKEYS.RAW]}
        self._current_data_label = DKEYS.RAW

    def set_new_data(self, data, label):
        if label in self._data.keys():
            logger.debug(
                "Overwriting data with label {} in {}".format(label, self.name)
            )
        self._data[label] = data
        self._current_data_label = label

    def apply(self, function, new_label=None):
        new_label = new_label or function.__name__
        if new_label in self._data.keys():
            logger.debug(
                "Data label {} already exists in {}, aborting this apply call".format(
                    new_label, self.name
                )
            )
            return
        new_data = function(self.data)
        self.set_new_data(new_data, new_label)


class DataCollection(DataHolder):
    """
    A datacollection is essentially a thin API object which either comes from a nxs
    file or is manually constructed by the user. A data_collection has EXACTLY one:
        * dataset
        * pyFAI
        * transmission map detector
        * beam
    """

    def __init__(self, data=None, pyfai=None, detector=None, beam=None, name=None):
        super().__init__(data, name)
        self.pyfai = pyfai
        self.detector = detector
        self.beam = beam
        self.preprocessed = None
        self.name = name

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
    def cos_incidence(self):
        """The cosine of each pixel's angle of incidence on the sensor, at the
        pixel centres, [rows, columns] like the data"""
        d1, d2 = np.indices(self.pyfai.detector.shape)  # pyFAI pixel coordinates
        return self.pyfai.cos_incidence(d1, d2)

    @property
    def tth_chi_r(self):
        return (self.tth, self.chi, self.r)

    @property
    def detector_transmission(self):
        return self.calc_detector_transmission_correction().squeeze()

    def calc_detector_transmission_correction(self, energy=None, detector=None):
        """The fraction of photons at the beam energy (or ``energy``, keV) that
        pass through the sensor without being stopped, per pixel, at each
        pixel's angle of incidence: exp(−μ t / cos α)
        (:func:`vaxadium.physics.detector_efficiency`)"""
        energy = self.beam.energy if energy is None else energy
        detector = detector or self.detector
        try:
            material, density = detector.material, detector.density
        except AttributeError as e:
            logger.error("likely that no sensor properties set on detector" + str(e))
            raise
        return 1 - detector_efficiency(
            material, density, detector.thickness, energy, self.cos_incidence
        )

    def _already_preprocessed(self, label):
        if (
            self._current_data_label == LABELS.PREPROCESSED
            and not label == LABELS.PREPROCESSED
        ):
            logger.debug(
                "you are trying to preprocess already preprocessed "
                "data. The call to preprocess has been ignored. Override "
                "this behaviour by explicitly including preprocessed label "
            )
            already_preprocessed = True
        else:
            already_preprocessed = False
        return already_preprocessed

    def preprocess(self, label=None):
        if not self._already_preprocessed(label):
            label = label or self._current_data_label
            self._data[LABELS.PREPROCESSED] = (
                self._data[label] / self.beam.normalisation / self.solid_angle
            )
            self._current_data_label = LABELS.PREPROCESSED


class Background:
    def __init__(self, data=None):
        self.data = data
