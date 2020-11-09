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
    QMAX = 'qmax'
    RMIN = 'rmin'
    QSTEP = 'qstep'
    QMIN = 'qmin'
    GAIN = 'gain'
    ITERATIONS = 'iterations'
    POLARIZATION = 'polarization'
    LORCH_WIDTH = 'lorch_width'
    TOPHAT_WIDTH = 'tophat_width'
    RMAX = 'rmax'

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
defaultconfig[CONFIGKEYS.RMAX] = 25


