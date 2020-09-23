import numpy as np
import xraylib

from .nexus_reader import VanillaNexusReader
from ..constants import G4NXS, KEYS
from vaxadium.core.units import Q_

class G4NexusReader(VanillaNexusReader):
    def __init__(self):
        super().__init__(G4NXS)

    def _read(self):
        self.params[KEYS.PRIMARY_BEAM_HALF_X]  = self._read_node(self.nodes.PRIMARY_BEAM_HALF_X)
        self.params[KEYS.PRIMARY_BEAM_HALF_Y]  = self._read_node(self.nodes.PRIMARY_BEAM_HALF_Y)
        self.params[KEYS.DETECTOR_HALF_X] = self._read_node(self.nodes.DETECTOR_HALF_X)
        self.params[KEYS.DETECTOR_HALF_Y] = self._read_node(self.nodes.DETECTOR_HALF_Y)
        self.params[KEYS.PRIMARY_PHOTONS] = self._read_node(self.nodes.PRIMARY_PHOTONS)
        self.params[KEYS.DATA] = self._read_node(self.nodes.DATA)
        self.params[KEYS.SAMPLE_NUMBER] = self._get_number_of_members(self.nodes.SAMPLES)

        for i in range(self.params[KEYS.SAMPLE_NUMBER]):
            self.params[KEYS.SAMPLEn_ATOMS.format(i)] = self._read_node(self.nodes.SAMPLEn_ATOMS.format(i))
            self.params[KEYS.SAMPLEn_DIMENSIONS.format(i)] = self._read_node(self.nodes.SAMPLEn_DIMENSIONS.format(i))
            self.params[KEYS.SAMPLEn_DENSITY.format(i)] = self._read_node(self.nodes.SAMPLEn_DENSITY.format(i))
            self.params[KEYS.SAMPLEn_MASS_FRACTIONS.format(i)] = self._read_node(self.nodes.SAMPLEn_MASS_FRACTIONS.format(i))

    def addDetectorProperties(self, thickness=0.55, density=4.5, material='CsI'):
        self.params[KEYS.DETECTOR_THICKNESS] = Q_(thickness, 'mm')
        self.params[KEYS.DETECTOR_DENSITY] = Q_(density,'g/cm³')
        self.params[KEYS.DETECTOR_MATERIAL] = material

    def serialize(self, serializer):
        self._serialize_common(serializer, 'g4')
        dimensions_x = self.params[KEYS.PRIMARY_BEAM_HALF_X].to('m').magnitude
        dimensions_y = self.params[KEYS.PRIMARY_BEAM_HALF_Y].to('m').magnitude
        dimensions = Q_(np.asarray((dimensions_x, dimensions_y)), 'm')
        serializer.add_property(KEYS.PRIMARY_BEAM_HALF_DIMENSIONS, dimensions )

        data_shape = self.params[KEYS.DATA].magnitude[0].shape
        pixel_x = 2 * self.params[KEYS.DETECTOR_HALF_X].to('m').magnitude / data_shape[1]
        pixel_y = 2 * self.params[KEYS.DETECTOR_HALF_Y].to('m').magnitude / data_shape[0]
        pixel_sizes = Q_(np.asarray((pixel_x, pixel_y)), 'm')
        serializer.add_property(KEYS.PIXEL_SIZES, pixel_sizes)
        serializer.add_property(KEYS.PIXEL_NUMBERS, data_shape)

        origin_x = -self.params[KEYS.DETECTOR_HALF_X].to('m').magnitude
        origin_y = -self.params[KEYS.DETECTOR_HALF_Y].to('m').magnitude
        origin_z = self.params[KEYS.DETECTOR_DISTANCE].to('m').magnitude

        detector_origin = Q_(np.asarray((origin_x, origin_y, origin_z)), 'm')
        serializer.add_property(KEYS.DETECTOR_ORIGIN, detector_origin) # TODO bring this in from pyfai
        serializer.add_property(KEYS.DETECTOR_UI, (1., 0.,  0.)) # TODO bring this in from pyfai
        serializer.add_property(KEYS.DETECTOR_UK, (0., 0., -1.)) # TODO bring this in from pyfai
        try:
            serializer.add_property(KEYS.DETECTOR_THICKNESS, self.params[KEYS.DETECTOR_THICKNESS])
            serializer.add_property(KEYS.DETECTOR_MATERIAL, self.params[KEYS.DETECTOR_MATERIAL])
            serializer.add_property(KEYS.DETECTOR_DENSITY, self.params[KEYS.DETECTOR_DENSITY])
        except KeyError as e:
            print('Serialization failed. Possible no detector properties were added...?', e)
            raise
        serializer.add_property(KEYS.SAMPLE_NUMBER, self.params[KEYS.SAMPLE_NUMBER])
        for i in range(self.params[KEYS.SAMPLE_NUMBER]):
            serializer.add_property(KEYS.SAMPLEn_ATOMS.format(i), self.params[KEYS.SAMPLEn_ATOMS.format(i)])
            serializer.add_property(KEYS.SAMPLEn_DENSITY.format(i), self.params[KEYS.SAMPLEn_DENSITY.format(i)])
            serializer.add_property(KEYS.SAMPLEn_DIMENSIONS.format(i), self.params[KEYS.SAMPLEn_DIMENSIONS.format(i)])
            # need to convert list of atoms and mass fractions to chemical_formula
            atoms = self.params[KEYS.SAMPLEn_ATOMS.format(i)].astype(str)
            atomic_weights = [xraylib.AtomicWeight(xraylib.SymbolToAtomicNumber(x)) for x in atoms]
            molar_fractions = np.array([mass/weight for (weight, mass) in zip(atomic_weights, self.params[KEYS.SAMPLEn_MASS_FRACTIONS.format(i)].magnitude)])
            chemical_formula = ['{}{:.5f}'.format(sym,num) for (sym, num) in zip(atoms, molar_fractions/molar_fractions.min())]
            serializer.add_property(KEYS.SAMPLEn_CHEMICAL_FORMULA.format(i), ''.join(chemical_formula))
