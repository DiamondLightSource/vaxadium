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

defaultconfig = {}
defaultconfig[CONFIGKEYS.QMAX_INST] = 32
defaultconfig[CONFIGKEYS.QMAX] = 27.5
defaultconfig[CONFIGKEYS.RMIN] = 1.0


