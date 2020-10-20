import logging
from copy import deepcopy

import numpy as np
import xraylib
from pyFAI.azimuthalIntegrator import AzimuthalIntegrator

from .nexus_reader import VanillaNexusReader
from ..constants import  J15NXS, KEYS
from vaxadium.core.units import Q_

logger = logging.getLogger(__name__)

class NexusDataIterator:
    def __init__(self, nxs):
        self._nxs = nxs
        self._index = 0
    def __next__(self):
        if self._nxs.n_points == 0:
            logger.warn('Iterating over nxs handler with no data points')
        if self._index < self._nxs.n_points:
            result = self._nxs.read_data(self._index)
            self._index += 1
            return result
        raise StopIteration

class NxxpdfNexusReader(VanillaNexusReader):
    def __init__(self):
        super().__init__(J15NXS)
        self.n_points = 0

    def __iter__(self):
        return NexusDataIterator(self)

    def read_data(self, frame=0):
        logger.info('loading data slice {} from {}'.format(frame, self.filename))
        self._open(self.filename)
        data = self.f[self.nodes.DATA][frame]
        self._close()
        return data

    def _read_axes(self, address):
        return axes

    def _read(self):
        try: 
            n_points = len(self._read_node(self.nodes.UNIQUE_KEYS).magnitude)
        except TypeError:
            n_points = 1
        self.n_points = n_points

        hack = self._read_node(self.nodes.PRIMARY_BEAM_EXTENT)

        self.params[KEYS.PRIMARY_BEAM_EXTENT]  = Q_(hack.magnitude, 'um') # TODO https://jira.diamond.ac.uk/browse/I15_1-1030
        self.params[KEYS.PIXEL_SIZE_SLOW] = self._read_node(self.nodes.PIXEL_SIZE_SLOW)
        self.params[KEYS.PIXEL_SIZE_FAST] = self._read_node(self.nodes.PIXEL_SIZE_FAST)
        self.params[KEYS.DETECTOR_THICKNESS] = self._read_node(self.nodes.DETECTOR_THICKNESS)
        #TODO https://jira.diamond.ac.uk/browse/I15_1-1033
        self.params[KEYS.DETECTOR_DENSITY] = Q_(4.5, 'g/cm³')
        self.params[KEYS.DETECTOR_MATERIAL] = self._read_node(self.nodes.DETECTOR_MATERIAL)
        self.params[KEYS.BACKGROUND_FILEPATH] = self._read_node(self.nodes.BACKGROUND_FILEPATH)
        # Read the sample
        self.params[KEYS.SAMPLEn_CHEMICAL_FORMULA.format(0)] = self._read_node(self.nodes.SAMPLE_CHEMICAL_FORMULA)
        hack = self._read_node(self.nodes.SAMPLE_DENSITY)
        self.params[KEYS.SAMPLEn_DENSITY.format(0)] = Q_(hack.magnitude, 'g/cm³') # TODO https://jira.diamond.ac.uk/browse/I15_1-1040

        self.params[KEYS.SAMPLEn_NAME.format(0)] = self._read_node(self.nodes.SAMPLE_NAME)
        self.params[KEYS.SAMPLEn_DESCRIPTION.format(0)] = self._read_node(self.nodes.SAMPLE_DESCRIPTION)
        self.params[KEYS.SAMPLEn_VOLUME_FRACTION.format(0)] = self._read_node(self.nodes.SAMPLE_VOLUME_FRACTION)
        # Read the number of linked files by inspecting members of the containers group
        self.params[KEYS.SAMPLE_NUMBER] = self._get_number_of_members(self.nodes.CONTAINERS) # one container is background; sample is not container
        for i in range(1, self.params[KEYS.SAMPLE_NUMBER]):
            self.params[KEYS.SAMPLEn_FILEPATH] = self._read_node(self.nodes.CONTAINERn_FILEPATH.format(i))
            self.params[KEYS.SAMPLEn_CHEMICAL_FORMULA.format(i)] = self._read_node(self.nodes.CONTAINERn_CHEMICAL_FORMULA.format(i))
            hack = self._read_node(self.nodes.CONTAINERn_DENSITY.format(i)) # https://jira.diamond.ac.uk/browse/I15_1-1040
            self.params[KEYS.SAMPLEn_DENSITY.format(i)] = Q_(hack.magnitude, 'g/cm³') # https://jira.diamond.ac.uk/browse/I15_1-1040
            self.params[KEYS.SAMPLEn_NAME.format(i)] = self._read_node(self.nodes.CONTAINERn_NAME.format(i))
            self.params[KEYS.SAMPLEn_DESCRIPTION.format(i)] = self._read_node(self.nodes.CONTAINERn_DESCRIPTION.format(i))
            self.params[KEYS.SAMPLEn_VOLUME_FRACTION.format(i)] = self._read_node(self.nodes.CONTAINERn_VOLUME_FRACTION.format(i))
            # TODO this hack required until https://jira.diamond.ac.uk/browse/I15_1-1036 is resolved
            # self.params[KEYS.SAMPLEn_DIMENSIONS.format(i)] = self._read_node(self.nodes.CONTAINERn_DIMENSIONS.format(i))
            dimensions = self._read_node(self.nodes.CONTAINERn_DIMENSIONS.format(i))
            self.params[KEYS.SAMPLEn_DIMENSIONS.format(i)] = Q_(dimensions.magnitude, units='mm')
            # read the container data
            self.params[KEYS.SAMPLEn_DATA.format(i)] = self._read_node(self.nodes.SAMPLEn_DATA.format(i))

        # read the background data
        self.params[KEYS.BACKGROUND_DATA] = self._read_node(self.nodes.BACKGROUND_DATA)

        # configure the pyfai 
        self.params[KEYS.DETECTOR_PONI_FILEPATH] = '/home/fer45166/pyfai/i15-1-34228-pe2-v3.poni' # TODO make processing chain which inserts this
        self.pyfai.load(self.params[KEYS.DETECTOR_PONI_FILEPATH])
        self.params[KEYS.PIXEL_NUMBERS] = self._read_node(self.nodes.PIXEL_NUMBERS)

    def serialize(self, serializer):
        self._serialize_common(serializer, 'j15')
        serializer.add_property(KEYS.PRIMARY_BEAM_HALF_DIMENSIONS, self.params[KEYS.PRIMARY_BEAM_EXTENT]/2)
        pixel_size_x = self.params[KEYS.PIXEL_SIZE_FAST].to('m').magnitude
        pixel_size_y = self.params[KEYS.PIXEL_SIZE_SLOW].to('m').magnitude
        pixel_sizes = Q_(np.asarray((pixel_size_x, pixel_size_y)), 'm')
        serializer.add_property(KEYS.PIXEL_SIZES, pixel_sizes)

        # probably something like self.pyfai.position_array()[0,0] for origin
        # and then self.pyfai.rotation_matrix() for ui, uk
        detector_origin = Q_(np.asarray((0.305, 0.305, 0.234)), 'm')
        serializer.add_property(KEYS.DETECTOR_ORIGIN, detector_origin) # TODO bring this in from pyfai
        serializer.add_property(KEYS.DETECTOR_UI, (-0.707, 0.707, 0)) # TODO bring this in from pyfai
        serializer.add_property(KEYS.DETECTOR_UK, (0., 0., -1.)) # TODO bring this in from pyfai

        serializer.add_property(KEYS.DETECTOR_THICKNESS, self.params[KEYS.DETECTOR_THICKNESS])
        serializer.add_property(KEYS.DETECTOR_MATERIAL, self.params[KEYS.DETECTOR_MATERIAL])
        serializer.add_property(KEYS.DETECTOR_DENSITY, self.params[KEYS.DETECTOR_DENSITY])

        serializer.add_property(KEYS.SAMPLE_NUMBER, self.params[KEYS.SAMPLE_NUMBER])

        for i in range(self.params[KEYS.SAMPLE_NUMBER]):
            for keyn in [KEYS.SAMPLEn_CHEMICAL_FORMULA,
                         KEYS.SAMPLEn_DENSITY,
                         KEYS.SAMPLEn_NAME,
                         KEYS.SAMPLEn_VOLUME_FRACTION,
                         KEYS.SAMPLEn_DESCRIPTION]:
                key = keyn.format(i)
                serializer.add_property(key, self.params[key])
            if i == 0:
                # the special case of the sample, which has no dimensions currently in the nexus file
                dimensions = deepcopy(self.params[KEYS.SAMPLEn_DIMENSIONS.format(1)])
                dimensions.magnitude[0] = 0
            else:
                dimensions = deepcopy(self.params[KEYS.SAMPLEn_DIMENSIONS.format(i)])[[1,0,2]]# j15 dim order is outer, inner, length
            serializer.add_property(KEYS.SAMPLEn_DIMENSIONS.format(i),dimensions ) 
            xrl_compound = xraylib.CompoundParser(self.params[KEYS.SAMPLEn_CHEMICAL_FORMULA.format(i)])
            atoms = [xraylib.AtomicNumberToSymbol(x) for x in xrl_compound['Elements']]
            mass_fractions = xrl_compound['massFractions']
            serializer.add_property(KEYS.SAMPLEn_ATOMS.format(i), atoms)
            serializer.add_property(KEYS.SAMPLEn_MASS_FRACTIONS.format(i), mass_fractions)

            #and the data
            #serializer.add_property(KEYS.SAMPLEn_DATA.format(i), self.params[KEYS.SAMPLEn_DATA.format(i)])
        # and the background data

        serializer.add_property(KEYS.BACKGROUND_DATA, self.params[KEYS.BACKGROUND_DATA])
        serializer.add_property(KEYS.PIXEL_NUMBERS, tuple(self.params[KEYS.PIXEL_NUMBERS].magnitude))

