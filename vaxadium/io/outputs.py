from dataclasses import dataclass

from vaxadium.scaler import ScaledResult
@dataclass
class Dataxis:
    axis_name : str
    data_name : str
    also_txt : bool = False
    def __post_init__(self):
        pass
    def get(self, scaled_result):
        if not isinstance(scaled_result,ScaledResult):
            error = 'this is deisgned to get data from a ScaledResult object'
            logger.error(error)
            raise Exception(Error)
        axis = getattr(scaled_result, self.axis_name)
        data = getattr(scaled_result, self.data_name)
        return axis, data, self.also_txt

dofr = Dataxis('r', 'dofr', True)
gofr = Dataxis('r', 'gofr')
sofq = Dataxis('q', 'sofq', True)
sofq_inst = Dataxis('q_inst', 'sofq_inst')

default_outputs = [sofq_inst, sofq, gofr, dofr]
