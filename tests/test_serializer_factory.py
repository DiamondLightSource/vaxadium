import pytest
import json

from vaxadium.io.serializer_factory import SERIALIZERS, factory, nexus_serializer
from vaxadium.io.serializers import DummySerializer

def test_SERIALIZERS_lookup():
    required = ['BEAM',
                'DETECTOR',
                'ATTENUATORS',
                'DUMMY',
                'G4DIFFSIM',
                'EXPERIMENT',
                'SIMULATION',
                'PYFAI',
                'DATACOLLECTIONS',
                'BACKGROUND',
                'SCALEDCOLLECTION']
    assert all([x in vars(SERIALIZERS).keys() for x in required])

def test_factory():
    """factory needs to return a serializer when called"""
    returned = factory.get_serializer(SERIALIZERS.BEAM)
    assert isinstance(returned, DummySerializer)

def test_bad_serializer_name():
    """serializing with a bad name should raise a KeyError"""
    #first make sure we have a bad name
    bad_name = 'bad_name'
    assert bad_name not in vars(SERIALIZERS).items()
    with pytest.raises(KeyError):
        factory.get_serializer(bad_name)


def test_nexus_serializer(mocker):
    serializable = mocker.Mock() # a fake nxs file holder. needs a serialize method
    serializable.params = {'foo': 'bar'}
    def serialize(x):
        x.start_object('test')
        for k,v in serializable.params.items():
            x.add_property(k,v)

    serializable.serialize = serialize
    result = nexus_serializer.serialize(serializable, 'dummy')
    mine = json.dumps({'foo':'bar', 'from':'test'}, sort_keys=True)
    theirs = json.dumps(result,sort_keys=True)
    assert mine == theirs





