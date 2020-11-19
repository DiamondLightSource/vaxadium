"""Various constants used across the package.
Constants are loosely defined as anything which is required in more than one
place. In this file, they are organised into "Physical" and "Implementation".

Physical constants are usually numbers that represent a physical thing.

Implementation constants are things like group paths within nexus files, as
defined by the relevant nexus file definitions.
"""
from vaxadium.core.units import Q_

# Physical Constants
class PHYSICAL:
    ELECTRON_RADIUS = Q_(2.8179403227e-15, 'm')
    SPEED_OF_LIGHT = Q_(299792458, 'm / s')
    PLANK_CONSTANT = Q_(6.62607004e-34, 'm**2 kg / s')
    AVAGADRO = Q_(6.02214076e23)

class KEYS:
    DATA = 'data'
    BEAM = 'beam'
    PRIMARY_BEAM_ENERGY = 'primary_beam_energy'
    PRIMARY_BEAM_WAVELENGTH = 'primary_beam_wavelength'
    PRIMARY_BEAM_DIRECTION = 'primary_beam_direction'
    PRIMARY_BEAM_ELLIPTICAL = 'primary_beam_elliptical'
    PRIMARY_BEAM_HALF_X = 'primary_beam_halfx'
    PRIMARY_BEAM_HALF_Y = 'primary_beam_halfy'
    PRIMARY_BEAM_HALF_DIMENSIONS = 'primary_beam_half_dimensions'
    PRIMARY_PHOTONS = 'primary_photons'
    PRIMARY_BEAM_EXTENT = 'primary_beam_extent'
    DETECTOR_HALF_X = 'detector_half_x'
    DETECTOR_HALF_Y = 'detector_half_y'
    DETECTOR_DISTANCE = 'detector_distance'
    DETECTOR_ENERGY_BINS = 'detector_energy_bins'
    DETECTOR_ORIGIN = 'detector_origin'
    DETECTOR_THICKNESS = 'detector_thickness'
    DETECTOR_MATERIAL = 'detector_material'
    DETECTOR_DENSITY = 'detector_density'
    DETECTOR_UI = 'detector_ui'
    DETECTOR_UK = 'detector_uk'
    DETECTOR_PONI1 = 'detector_poni1'
    DETECTOR_PONI2 = 'detector_poni2'
    DETECTOR_ROT1 = 'detector_rot1'
    DETECTOR_ROT2 = 'detector_rot2'
    DETECTOR_ROT3 = 'detector_rot3'
    DETECTOR_PONI_FILEPATH = 'detector_poni_filepath'
    DETECTOR_PYFAI_DIST = 'detector_pyfai_dist'
    PIXEL_NUMBERS = 'pixel_numbers'
    PIXEL_SIZES = 'pixel_sizes'
    PIXEL_SIZE_FAST = 'pixel_size_fast'
    PIXEL_SIZE_SLOW = 'pixel_size_slow'
    SAMPLE_NUMBER = 'number_of_samples'
    SAMPLEn_ATOMS = 'sample{}_atoms'
    SAMPLEn_CHEMICAL_FORMULA = 'sample{}_formula'
    SAMPLEn_DENSITY = 'sample{}_density'
    SAMPLEn_HALF_DIMENSIONS = 'sample{}_half_dimensions'
    SAMPLEn_DIMENSIONS = 'sample{}_dimensions'
    SAMPLEn_MASS_FRACTIONS = 'sample{}_mass_fractions'
    SAMPLEn_MATERIAL_NAME = 'sample{}_material_name'
    SAMPLEn_NAME = 'sample{}_name'
    SAMPLEn_RINNER = 'sample{}_rinner'
    SAMPLEn_ROUTER = 'sample{}_router'
    SAMPLEn_DESCRIPTION = 'sample{}_description'
    SAMPLEn_VOLUME_FRACTION = 'sample{}_volume_fraction'
    SAMPLEn_FILEPATH = 'sample{}_filepath'
    BACKGROUND_FILEPATH = 'background_filepath'
    BACKGROUND_DATA = 'background_data'
    SAMPLEn_DATA = 'sample{}_data'
    SIMULATIONn_FILEPATH = 'simulation{}_filepath'
    SOURCE_FILE = 'source_file_path'
    AXES_NAMES = 'axes_names'
    AXES_VALUES = 'axes_values'
    ATTENUATOR_TRANSMISSION = 'attenuator_transmission'

class J15NXS:
    PRIMARY_BEAM_ENERGY = '/entry/sample/beam/incident_energy'
    PRIMARY_BEAM_EXTENT = '/entry/sample/beam/extent'
    DATA = '/entry/pe2AD/data'
    DETECTOR_DISTANCE = '/entry/instrument/pe2AD/distance'
    PIXEL_SIZE_FAST = '/entry/instrument/pe2AD/detector_module/fast_pixel_direction'
    PIXEL_SIZE_SLOW = '/entry/instrument/pe2AD/detector_module/slow_pixel_direction'
    DETECTOR_THICKNESS = '/entry/instrument/pe2AD/sensor_thickness'
    DETECTOR_MATERIAL = '/entry/instrument/pe2AD/sensor_material'
    DETECTOR_DENSITY = '/entry/instrument/pe2AD/sensor_density'
    DETECTOR_PONI_FILEPATH = '/entry/instrument/pe2AD/poni_file_path'
    CONTAINERS = '/entry/sample/containers'
    BACKGROUND_FILEPATH = '/entry/sample/containers/container_0/file_name'
    CONTAINERn_FILEPATH = '/entry/sample/containers/container_{}/file_name'
    SAMPLE_CHEMICAL_FORMULA = '/entry/sample/chemical_formula'
    SAMPLE_DENSITY = '/entry/sample/density'
    SAMPLE_DESCRIPTION = '/entry/sample/description'
    SAMPLE_NAME = '/entry/sample/name'
    SAMPLE_VOLUME_FRACTION = '/entry/sample/volume_fraction'
    SAMPLE_DIMENSIONS = '/entry/sample/shape/size'
    CONTAINERn_CHEMICAL_FORMULA = '/entry/sample/containers/container_{}/chemical_formula'
    CONTAINERn_DENSITY = '/entry/sample/containers/container_{}/density'
    CONTAINERn_DESCRIPTION = '/entry/sample/containers/container_{}/description'
    CONTAINERn_NAME = '/entry/sample/containers/container_{}/name'
    CONTAINERn_VOLUME_FRACTION = '/entry/sample/containers/container_{}/packing_fraction'
    CONTAINERn_DIMENSIONS = '/entry/sample/containers/container_{}/shape/size'
    PIXEL_NUMBERS = '/entry/instrument/pe2AD/detector_module/data_size'
    BACKGROUND_DATA = '/entry/sample/containers/container_0/reference_measurement/pe2AD/data'
    SAMPLEn_DATA = '/entry/sample/containers/container_{}/reference_measurement/pe2AD/data'
    UNIQUE_KEYS = '/entry/solstice_scan/keys/uniqueKeys'
    PIXEL_NUMBERS = '/entry/instrument/pe2AD/detector_module/data_size'
    DETECTOR_FOR_AXES = '/entry/pe2AD'
    ATTENUATOR_TRANSMISSION = '/entry/instrument/experimental_hutch/f2/attenuator_transmission'

class G4NXS:
    PRIMARY_BEAM_ENERGY = '/entry/diffraction/instrument/energy'
    DETECTOR_DISTANCE = '/entry/diffraction/instrument/distance'
    PRIMARY_BEAM_HALF_X = '/entry/diffraction/instrument/beam_half_x'
    PRIMARY_BEAM_HALF_Y = '/entry/diffraction/instrument/beam_half_y'
    PRIMARY_PHOTONS = '/entry/diffraction/instrument/number_of_photons'
    DETECTOR_HALF_X = '/entry/diffraction/instrument/detector_half_x'
    DETECTOR_HALF_Y = '/entry/diffraction/instrument/detector_half_y'
    DETECTOR_ENERGY_BINS = '/entry/diffraction/data/energy'
    DATA = '/entry/diffraction/data/data'
    SAMPLES = '/entry/diffraction/sample'
    SAMPLEn_ATOMS = '/entry/diffraction/sample/sample_{}/atoms'
    SAMPLEn_DENSITY = '/entry/diffraction/sample/sample_{}/density'
    SAMPLEn_DIMENSIONS = '/entry/diffraction/sample/sample_{}/dimensions'
    SAMPLEn_MASS_FRACTIONS = '/entry/diffraction/sample/sample_{}/mass_fractions'
    SAMPLEn_MATERIAL_NAME = '/entry/diffraction/sample/sample_{}/material_name'
    SAMPLEn_NAME = '/entry/diffraction/sample/sample_{}/name'

class DATAKEYS:
    RAW = 'raw'
    NORMIO = 'normalised_to_io'
    SOLID_ANGLE = 'solid_angle_corrected'
    SUBBAK = 'background_subtracted'
    SUBCAP = 'capillary_subtracted'
    SUBSIM = 'simulation_subtracted'



from dataclasses import dataclass
from typing import Any

@dataclass
class Nex:
    name : str
    address : str
    default_value : Any = None
    default_unit : str = ''
    def __post_init__(self):
        pass

class NexusKeyGroup:
    @classmethod
    def get(cls):
        [v.apply_name(k.lower()) for k,v in vars(cls).items() if isinstance(v,NexusNode2)]
        return [v for k,v in vars(cls).items() if not k.startswith('_')]

class NEWNEXUSKEYS(NexusKeyGroup):
    PRIMARY_BEAM_ENERGY = Nex('primary_beam_energy', '/entry/sample/beam/incident_energy')
    PRIMARY_BEAM_EXTENT = Nex('primary_beam_extent', '/entry/sample/beam/extent')
    CONTAINERn_CHEMICAL_FORMULA = Nex('container{}_chemical_formula', '/entry/sample/containers/container_{}/chemical_formula')

