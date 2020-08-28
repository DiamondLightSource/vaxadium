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

class samplejson:
    """keys for the samples.json dict"""
    NAME = 'name'
    ATOMS = 'atoms'
    MASS_FRACTIONS = 'mass_fractions'
    DENSITY = 'density'
    MATERIAL_NAME = 'material_name'
    DIMENSIONS = 'dimensions'
    FORMULA = 'formula'

class KEYS:
    PRIMARY_BEAM_ENERGY = 'primary_beam_energy'
    PRIMARY_BEAM_DIRECTION = 'primary_beam_direction'
    PRIMARY_BEAM_ELLIPTICAL = 'primary_beam_elliptical'
    PRIMARY_BEAM_HALFX = 'primary_beam_halfx'
    PRIMARY_BEAM_HALFY = 'primary_beam_halfy'
    PRIMARY_BEAM_DIMENSIONS = 'primary_beam_dimensions'

class J15NXS:
    # with unit attribute
    PRIMARY_BEAM_ENERGY = '/entry/sample/beam/incident_energy'
    DISTANCE = '/entry/instrument/pe2AD/distance'
    PIXEL_SIZE_X = '/entry/instrument/pe2AD/detector_module/fast_pixel_direction'
    PIXEL_SIZE_Y = '/entry/instrument/pe2AD/detector_module/slow_pixel_direction'
    PIXEL_NUMBER = '/entry/instrument/pe2AD/detector_module/data_size'

class G4NXS:
    PRIMARY_BEAM_ENERGY = '/entry/diffraction/instrument/energy'
    DISTANCE = '/entry/diffraction/instrument/distance'
    PRIMARY_BEAM_HALFX = '/entry/diffraction/instrument/beam_half_x'
    PRIMARY_BEAM_HALFY = '/entry/diffraction/instrument/beam_half_y'






#class simnxs:
 #   ROOT = '/entry/sample/'
 #   CONTAINERS ='containers/'
 #   CONTAINER = [ROOT+'containers/container_{}/'.format(x) for x in range(9)]
 #   FORMULA     = 'chemical_formula'
 #   DENSITY     = 'density'
 #   VOLUME      = 'volume_fraction'
 #   NAME        = 'name'
 #   DIMENSIONS  = 'shape/size'
