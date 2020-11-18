import logging
from dataclasses import dataclass

import h5py as h5

from vaxadium.configuration import AXISKEYS, MAX_NXS_SHAPE

logger = logging.getLogger(__name__)

@dataclass
class Dataxis:
    axis_name : str
    axis_unit : str
    data_name : str
    also_txt : bool = False

    def __post_init__(self):
        self.nxdata = None
        self.n = 0
        self.dim0 = 0

    def get(self, scaled_result):
        """ type checking would be nice but circular imports
        if not isinstance(scaled_result,ScaledResult):
            error = 'this is deisgned to get data from a ScaledResult object'
            logger.error(error)
            raise Exception(error)"""
        axis = getattr(scaled_result, self.axis_name)
        data = getattr(scaled_result, self.data_name)
        return axis, data, self.also_txt

    def create_dataset(self, nxentry, config):
        # need to discover the length of the axis
        axis = config[self.axis_name]
        self.dim0 = axis.shape[0]

        logger.info('creating dataset {} in file {} with shape {}'.format(self.data_name, nxentry, self.dim0))
        #create the group
        nxdata = nxentry.create_group(self.data_name)
        nxdata.attrs["NX_class"] = "NXdata"
        nxdata.attrs["signal"] = self.data_name
        nxdata.attrs["axes"] = self.axis_name
        nxdata.attrs["{}_indices".format(self.axis_name)] = [0,]

        nxaxis = nxdata.create_dataset(self.axis_name, data=axis)
        nxaxis.attrs["units"] = self.axis_unit

        self.nxdata = nxdata.create_dataset(self.data_name, shape=(self.dim0,0), maxshape=(self.dim0,MAX_NXS_SHAPE))
        #TODO sort this mess out
        self.nxdata.attrs[u"units"] = u"counts"

    def _partial_write(self, scaled_result):
        new_shape = (self.dim0, self.n+1)
        self.nxdata.resize(new_shape)
        self.nxdata[:,-1] = getattr(scaled_result, self.data_name)
        self.nxdata.flush()


dofr = Dataxis(AXISKEYS.R, 'Å', 'dofr', True)
gofr = Dataxis(AXISKEYS.R, 'Å',  'gofr')
sofq = Dataxis(AXISKEYS.Q, 'Å⁻¹', 'sofq', True)
sofq_inst = Dataxis(AXISKEYS.Q_INST, 'Å⁻¹', 'sofq_inst')

default_outputs = [sofq_inst, sofq, gofr, dofr]
