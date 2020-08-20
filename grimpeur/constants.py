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





#class simnxs:
 #   ROOT = '/entry/sample/'
 #   CONTAINERS ='containers/'
 #   CONTAINER = [ROOT+'containers/container_{}/'.format(x) for x in range(9)]
 #   FORMULA     = 'chemical_formula'
 #   DENSITY     = 'density'
 #   VOLUME      = 'volume_fraction'
 #   NAME        = 'name'
 #   DIMENSIONS  = 'shape/size'
