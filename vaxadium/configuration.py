class CKEYS:
    """ The keys in the config json fed into vaxadium by the user/gda"""
    BACKGROUND = 'background'
    SAMPLE = 'sample'
    SIMULATION = 'sim'
    DATACOLLECTION = 'dc'
    CONTAINERn = 'container{}'
    USER_CONFIG = 'user_configuration'

class CONFIGKEYS:
    """ The keys within the aforementioned user_configuration block in the json"""
    QMAX_INST = 'qmax_inst'
    RMIN = 'r_min'
    QSTEP = 'q_step'
    QMIN = 'qmin'
    QMAX = 'qmax'
    GAIN = 'gain'
    ITERATIONS = 'iterations'
    POLARIZATION = 'polarization'
    LORCH_WIDTH = 'lorch_width'
    TOPHAT_WIDTH = 'tophat_width'
    RMINFT = 'r_min_ft'
    RMAX = 'r_max'
    RSTEP = 'r_step'
    FSQUARED = 'form_factor_normalisation'

class FORMFACTORKEYS:
    SUMOFSQUARES = 'sum_of_squares'
    SQUAREOFSUMS = 'square_of_sums'

class AXISKEYS:
    Q = 'q'
    R = 'r'
    Q_INST = 'q_inst'
    ITRUNC = 'itrunc'

class unrecognisedKeyException(Exception):
    pass

class LockedDict(dict):
    def __setitem__(self, key, value):
        if key not in self:
            raise unrecognisedKeyException("{} is not a legal key of this Dict".format(repr(key)))
        dict.__setitem__(self, key, value)

MAX_NXS_SHAPE = 100

defaultconfig = {}
defaultconfig[CONFIGKEYS.QMAX_INST] = 32
defaultconfig[CONFIGKEYS.QMAX] = 27.5
defaultconfig[CONFIGKEYS.QSTEP] = 0.02
defaultconfig[CONFIGKEYS.QMIN] = 0.0
defaultconfig[CONFIGKEYS.RMIN] = 1.0
defaultconfig[CONFIGKEYS.GAIN] = 1.0
defaultconfig[CONFIGKEYS.ITERATIONS] = 10
defaultconfig[CONFIGKEYS.POLARIZATION] = 0.9
defaultconfig[CONFIGKEYS.LORCH_WIDTH] = 0.001
defaultconfig[CONFIGKEYS.TOPHAT_WIDTH] = 4
defaultconfig[CONFIGKEYS.RMINFT] = 0.025
defaultconfig[CONFIGKEYS.RMAX] = 25
defaultconfig[CONFIGKEYS.RSTEP] = 0.025
defaultconfig[CONFIGKEYS.FSQUARED] = FORMFACTORKEYS.SUMOFSQUARES



