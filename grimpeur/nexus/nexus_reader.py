"""
A glorious class which when initiated opens a nexus file and grabs everything
 you ever wanted and more, and returns a dictionary (of dictionaries in some
 cases).

  * Used by the transmission classes to get what is requiered to calculate
    the maps

  * Used by the g4diffsim caller to get the information it requires

  * Used by the g4diffsim post processor to open the simulation result

"""
from functools import singledispatch
from copy import deepcopy
import h5py
import numpy as np
import xraylib
from pint import UnitRegistry

from ..constants import G4NXS, J15NXS, KEYS
from grimpeur.core.units import convert_units

ureg = UnitRegistry()
ureg.define("percent = [fraction]; offset: 0 = %")
Qpint = ureg.Quantity

@singledispatch
def get_units(arg):
    return arg
@get_units.register
def _(arg: bytes):
    return arg.decode()

@singledispatch
def get_value(arg):
    return arg
@get_value.register
def _(arg:np.ndarray):
    if len(arg) == 1:
        return arg[0]
    else:
        return arg

class VanillaNexusReader(object):
    def __init__(self, nodes):
        self.f = None
        self.params = {}
        self.nodes = nodes
    def _open(self, filename):
        try:
            self.f = h5py.File(filename, 'r')
        except:
            print('File could not be opened')
            raise
    def _close(self):
        self.f.close()
    def _read(self):
        pass
    def _read_common(self):
        self.params[KEYS.PRIMARY_BEAM_ENERGY] = self._read_node(self.nodes.PRIMARY_BEAM_ENERGY)
        self.params[KEYS.DETECTOR_DISTANCE] = self._read_node(self.nodes.DETECTOR_DISTANCE)
    def _serialize_common(self,serializer, source):
        serializer.start_object(source)
        serializer.add_property(KEYS.PRIMARY_BEAM_DIRECTION,  [0,0,1])
        serializer.add_property(KEYS.PRIMARY_BEAM_ELLIPTICAL,  False)
        serializer.add_property(KEYS.PRIMARY_BEAM_ENERGY, self.params[KEYS.PRIMARY_BEAM_ENERGY])
        serializer.add_property(KEYS.DETECTOR_DISTANCE, self.params[KEYS.DETECTOR_DISTANCE])
    def read(self, filename):
        self._open(filename)
        self._read_common()
        self._read()
        self._close()
    def _read_node(self, address):
        node = self.f[address]
        value = get_value(node[()])
        if 'units' in node.attrs.keys():
            units = get_units(node.attrs['units'])
            return Qpint(value, units )
        elif isinstance(value, str):
            return value
        else:
            return Qpint(value, None)
    def _get_number_of_members(self, address):
        return len(self.f[address].keys())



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
        self.params[KEYS.DETECTOR_THICKNESS] = Qpint(thickness, 'mm')
        self.params[KEYS.DETECTOR_DENSITY] = Qpint(density,'g/cm³')
        self.params[KEYS.DETECTOR_MATERIAL] = Qpint([material], None)

    def serialize(self, serializer):
        self._serialize_common(serializer, 'g4')
        dimensions_x = self.params[KEYS.PRIMARY_BEAM_HALF_X].to('m').magnitude
        dimensions_y = self.params[KEYS.PRIMARY_BEAM_HALF_Y].to('m').magnitude
        dimensions = Qpint(np.asarray((dimensions_x, dimensions_y)), 'm')
        serializer.add_property(KEYS.PRIMARY_BEAM_HALF_DIMENSIONS, dimensions )

        data_shape = self.params[KEYS.DATA].magnitude[0].shape
        pixel_x = 2 * self.params[KEYS.DETECTOR_HALF_X].to('m').magnitude / data_shape[1]
        pixel_y = 2 * self.params[KEYS.DETECTOR_HALF_Y].to('m').magnitude / data_shape[0]
        pixel_sizes = Qpint(np.asarray((pixel_x, pixel_y)), 'm')
        serializer.add_property(KEYS.PIXEL_SIZES, pixel_sizes)
        serializer.add_property(KEYS.PIXEL_NUMBERS, data_shape)
        detector_origin = Qpint(np.asarray((0.305, 0.305, 0.234)), 'm')
        serializer.add_property(KEYS.DETECTOR_ORIGIN, detector_origin) # TODO bring this in from pyfai
        serializer.add_property(KEYS.DETECTOR_UI, (-0.707, 0.707, 0)) # TODO bring this in from pyfai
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


class J15NexusReader(VanillaNexusReader):
    def __init__(self):
        super().__init__(J15NXS)

    def _read(self):
        hack = self._read_node(self.nodes.PRIMARY_BEAM_EXTENT)

        self.params[KEYS.PRIMARY_BEAM_EXTENT]  = Qpint(hack, 'um') # TODO https://jira.diamond.ac.uk/browse/I15_1-1030
        self.params[KEYS.PIXEL_SIZE_SLOW] = self._read_node(self.nodes.PIXEL_SIZE_SLOW)
        self.params[KEYS.PIXEL_SIZE_FAST] = self._read_node(self.nodes.PIXEL_SIZE_FAST)
        self.params[KEYS.DETECTOR_THICKNESS] = self._read_node(self.nodes.DETECTOR_THICKNESS)
        #TODO https://jira.diamond.ac.uk/browse/I15_1-1033
        self.params[KEYS.DETECTOR_DENSITY] = Qpint(4.5, 'g/cm³')
        self.params[KEYS.DETECTOR_MATERIAL] = self._read_node(self.nodes.DETECTOR_MATERIAL)
        self.params[KEYS.BACKGROUND_FILEPATH] = self._read_node(self.nodes.BACKGROUND_FILEPATH)[0]
        # Read the sample
        self.params[KEYS.SAMPLEn_CHEMICAL_FORMULA.format(0)] = self._read_node(self.nodes.SAMPLE_CHEMICAL_FORMULA)
        self.params[KEYS.SAMPLEn_DENSITY.format(0)] = self._read_node(self.nodes.SAMPLE_DENSITY)
        self.params[KEYS.SAMPLEn_NAME.format(0)] = self._read_node(self.nodes.SAMPLE_NAME)
        self.params[KEYS.SAMPLEn_DESCRIPTION.format(0)] = self._read_node(self.nodes.SAMPLE_DESCRIPTION)
        self.params[KEYS.SAMPLEn_VOLUME_FRACTION.format(0)] = self._read_node(self.nodes.SAMPLE_VOLUME_FRACTION)
        # Read the containers
        self.params[KEYS.SAMPLE_NUMBER] = self._get_number_of_members(self.nodes.CONTAINERS) # one container is background; sample is not container
        for i in range(1, self.params[KEYS.SAMPLE_NUMBER]):
            self.params[KEYS.SAMPLEn_CHEMICAL_FORMULA.format(i)] = self._read_node(self.nodes.CONTAINERn_CHEMICAL_FORMULA.format(i))
            self.params[KEYS.SAMPLEn_DENSITY.format(i)] = self._read_node(self.nodes.CONTAINERn_DENSITY.format(i))
            self.params[KEYS.SAMPLEn_NAME.format(i)] = self._read_node(self.nodes.CONTAINERn_NAME.format(i))
            self.params[KEYS.SAMPLEn_DESCRIPTION.format(i)] = self._read_node(self.nodes.CONTAINERn_DESCRIPTION.format(i))
            self.params[KEYS.SAMPLEn_VOLUME_FRACTION.format(i)] = self._read_node(self.nodes.CONTAINERn_VOLUME_FRACTION.format(i))
            self.params[KEYS.SAMPLEn_DIMENSIONS.format(i)] = self._read_node(self.nodes.CONTAINERn_DIMENSIONS.format(i))



    def serialize(self, serializer):
        self._serialize_common(serializer, 'j15')
        serializer.add_property(KEYS.PRIMARY_BEAM_HALF_DIMENSIONS, self.params[KEYS.PRIMARY_BEAM_EXTENT]/2)
        pixel_size_x = self.params[KEYS.PIXEL_SIZE_FAST].to('m').magnitude
        pixel_size_y = self.params[KEYS.PIXEL_SIZE_SLOW].to('m').magnitude
        pixel_sizes = Qpint(np.asarray((pixel_size_x, pixel_size_y)), 'm')
        serializer.add_property(KEYS.PIXEL_SIZES, pixel_sizes)

        detector_origin = Qpint(np.asarray((0.305, 0.305, 0.234)), 'm')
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
                dimensions[0] = 0
            else:
                dimensions = deepcopy(self.params[KEYS.SAMPLEn_DIMENSIONS.format(i)])[[1,0,2]]# j15 dim order is outer, inner, length
            serializer.add_property(KEYS.SAMPLEn_DIMENSIONS.format(i),dimensions ) 
            xrl_compound = xraylib.CompoundParser(self.params[KEYS.SAMPLEn_CHEMICAL_FORMULA.format(i)])
            atoms = [xraylib.AtomicNumberToSymbol(x) for x in xrl_compound['Elements']]
            serializer.add_property(KEYS.SAMPLEn_ATOMS.format(i), atoms)

            """
            serializer.add_property(KEYS.SAMPLEn_ATOMS.format(i), self.params[KEYS.SAMPLEn_ATOMS.format(i)])
            serializer.add_property(KEYS.SAMPLEn_DENSITY.format(i), self.params[KEYS.SAMPLEn_DENSITY.format(i)][0])
            dimensions = convert_units(self.params[KEYS.SAMPLEn_DIMENSIONS.format(i)], 'm')
            serializer.add_property(KEYS.SAMPLEn_DIMENSIONS.format(i), dimensions)
            # also need to add r_inner r_outer for attenuator
            serializer.add_property(KEYS.SAMPLEn_RINNER.format(i), dimensions[0]/10)
            serializer.add_property(KEYS.SAMPLEn_ROUTER.format(i), dimensions[1]/10)
            # need to convert list of atoms and mass fractions to chemical_formula
            atoms = self.params[KEYS.SAMPLEn_ATOMS.format(i)][0].astype(str)
            atomic_weights = [xraylib.AtomicWeight(xraylib.SymbolToAtomicNumber(x)) for x in atoms]
            molar_fractions = np.array([mass/weight for (weight, mass) in zip(atomic_weights, self.params[KEYS.SAMPLEn_MASS_FRACTIONS.format(i)][0])])
            chemical_formula = ['{}{:.5f}'.format(sym,num) for (sym, num) in zip(atoms, molar_fractions/molar_fractions.min())]
            serializer.add_property(KEYS.SAMPLEn_CHEMICAL_FORMULA.format(i), ''.join(chemical_formula))


    def __init__(self,
                 filepath = None,
                 nodes = None)
        self.data = None
        self.filepath = filepath
        self.nodes = nodes
        self.f = None

    def open(self):
        # check there is a filepath
        if self.filepath is None:
            print("No Filepath")
            return
        # check there is not a file open already
        if self.f is not None:
            if self.f.id:
                print('I already have a file open')
        # open the file
        try:
            self.f = h5py.File(self, 'r')
        except Exception as e:
            print ('file could not be opened  ',e )
            return

    def _check_file_open(self):
        if not self.f.id:
            raise Exception('File is not open')

    def get_pyfai(self):
        pyfai = pyFAI.Azimu

    def get_transmission_detector(self):
        n = self.nodes
        distance = f[n.DISTANCE]
        pixel_x



    def get_transmission_samples(self):
        pass

    def get_transmission_beam(self):
        pass







    def get_instrument(self):
        self._check_file_open()
        self._check_node_is_not_none(self.instrument_node)

        instrument = {}
        instument['energy'] = self.f[PATHFROMSOMWEJERE]
        self.instrument = instrument

    def get_data(self):
        self._check_file_open()
        self._check_node_is_not_none(self.dataset_node)

    def get_samples(self):
        self._check_file_open()
        self._check_node_is_not_none(self.sample_node)

class G4DiffSimNexusReader(NexusReader):
    def __init__(self, filename):

        super().__init__(filename,)


class J15NexusReader(NexusReader):

class ProcessedJ15NexusReader(NexusReader):




    def set_filename(self, filename):
        self.filename = filename

    def set_dataset_name(self, dataset_name):
        self.dataset_name = dataset_name

    def set_g4metadata_name(self, g4metadata_name):
        self.g4metadata_name = g4metadata_name+'/' if g4metadata_name[-1] != '/' else g4metadata_name

    def set_g4samplegroup_name(self,g4samplegroup_name):
        self.g4samplegroup_name = g4samplegroup_name+'/' if g4samplegroup_name[-1] != '/' else g4samplegroup_name

    def read(self, filename = None, dataset_name = None):
        if (filename == None):
            filename = self.filename
        if (dataset_name == None):
            dataset_name = self.dataset_name
        # Open the file read-only
        with h5py.File(filename, 'r') as f:
            data = f[dataset_name][()]
        return data

    def read_g4metadata(self,filename = None, g4metadata_name = None):
        if (filename == None):
            filename = self.filename
        if (g4metadata_name != None):
            self.set_g4metadata_name(g4metadata_name)
        g4metadata_name = self.g4metadata_name
        with h5py.File(filename, 'r') as f:
            metadata={}
            for key in ['distance','detector_half_x','detector_half_y','energy', 'beam_half_x', 'beam_half_y']:
                NXdata = f[g4metadata_name+key]
                metadata[key] = [NXdata[()], NXdata.attrs['units']]
            # now the number of pixels. Assume metadata and photons are at the same level in the tree
            metadata['pixel_number_y'], metadata['pixel_number_x'] = f[self.dataset_name].shape[-2:]
            energies = f[self.dataset_name.replace('data/data','data/energy')][()]
            metadata['energies'] = list(energies)
            metadata['n_energies'] = len(energies)
            metadata['energies_max'] = float(energies.max())
            metadata['number_of_photons'] = int(f[g4metadata_name+'number_of_photons'][()])

        return metadata

    def discover_numberofsamples(self,filename=None, g4samplegroup_name=None):
        if (filename == None):
            filename = self.filename
        if (g4samplegroup_name != None):
            self.set_g4samplegroup_name(g4samplegroup_name)
        g4samplegroup_name = self.g4samplegroup_name
        with h5py.File(filename, 'r') as f:
            n = len([i for i in f[g4samplegroup_name].keys() if 'sample' in i])
            return n

    def read_g4samplemetadata(self, sample_name, filename=None, g4samplegroup_name=None ):
        if (filename == None):
            filename = self.filename
        if (g4samplegroup_name != None):
            self.set_g4samplegroup_name(g4samplegroup_name)
        sample_name = sample_name+'/' if sample_name[-1] != '/' else sample_name
        this_sample_name = self.g4samplegroup_name+sample_name
        with h5py.File(filename, 'r') as f:
            metadata={}
            metadata['atoms'] = list(f[this_sample_name+'atoms'][()].astype(str))
            metadata['density'] = f[this_sample_name+'density'][()]
            metadata['dimensions'] = list(f[this_sample_name+'dimensions'][()])
            metadata['mass_fractions'] = list(f[this_sample_name+'mass_fractions'][()])
            metadata['material_name'] = f[this_sample_name+'material_name'][()].decode()
            metadata['name'] = f[this_sample_name+'name'][()].decode()
        return metadata



"""
