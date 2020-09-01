"""Various constants used across the package.
Constants are loosely defined as anything which is required in more than one
place. In this file, they are organised into "Physical" and "Implementation".

Physical constants are usually numbers that represent a physical thing.

Implementation constants are things like group paths within nexus files, as
defined by the relevant nexus file definitions.
"""

# Physical Constants
class physical:
    ELECTRON_RADIUS = 2.8179403227e-15


class dawn:
    DAWN_DATA = '/entry/result/data'
"""
class samplejson:
    # keys for the samples.json dict
    NAME = 'name'
    ATOMS = 'atoms'
    MASS_FRACTIONS = 'mass_fractions'
    DENSITY = 'density'
    MATERIAL_NAME = 'material_name'
    DIMENSIONS = 'dimensions'
    FORMULA = 'formula'
"""
class KEYS:
    DATA = 'data'
    BEAM = 'beam'
    PRIMARY_BEAM_ENERGY = 'primary_beam_energy'
    PRIMARY_BEAM_DIRECTION = 'primary_beam_direction'
    PRIMARY_BEAM_ELLIPTICAL = 'primary_beam_elliptical'
    PRIMARY_BEAM_HALF_X = 'primary_beam_halfx'
    PRIMARY_BEAM_HALF_Y = 'primary_beam_halfy'
    PRIMARY_BEAM_DIMENSIONS = 'primary_beam_dimensions'
    PRIMARY_PHOTONS = 'primary_photons'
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
    PIXEL_NUMBERS = 'pixel_numbers'
    PIXEL_SIZES = 'pixel_sizes'
    SAMPLE_NUMBER = 'number_of_samples'
    SAMPLEn_ATOMS = 'sample{}_atoms'
    SAMPLEn_CHEMICAL_FORMULA = 'sample{}_atoms'
    SAMPLEn_DENSITY = 'sample{}_density'
    SAMPLEn_DIMENSIONS = 'sample{}_dimensions'
    SAMPLEn_MASS_FRACTIONS = 'sample{}_mass_fractions'
    SAMPLEn_MATERIAL_NAME = 'sample{}_material_name'
    SAMPLEn_NAME = 'sample{}_name'
    SAMPLEn_RINNER = 'sample{}_rinner'
    SAMPLEn_ROUTER = 'sample{}_router'



class J15NXS:
    PRIMARY_BEAM_ENERGY = '/entry/sample/beam/incident_energy'
    DETECTOR_DISTANCE = '/entry/instrument/pe2AD/distance'
    PIXEL_SIZE_X = '/entry/instrument/pe2AD/detector_module/fast_pixel_direction'
    PIXEL_SIZE_Y = '/entry/instrument/pe2AD/detector_module/slow_pixel_direction'
    PIXEL_NUMBERS = '/entry/instrument/pe2AD/detector_module/data_size'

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






#class simnxs:
 #   ROOT = '/entry/sample/'
 #   CONTAINERS ='containers/'
 #   CONTAINER = [ROOT+'containers/container_{}/'.format(x) for x in range(9)]
 #   FORMULA     = 'chemical_formula'
 #   DENSITY     = 'density'
 #   VOLUME      = 'volume_fraction'
 #   NAME        = 'name'
 #   DIMENSIONS  = 'shape/size'
