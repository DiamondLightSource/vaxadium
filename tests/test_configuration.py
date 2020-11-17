import pytest
import inspect
from vaxadium.configuration import (CONFIGKEYS, defaultconfig, FORMFACTORKEYS, 
        CKEYS, LockedDict, unrecognisedKeyException)


def test_all_config_keys_in_default_config():
    """test that there is a default value for every config key"""
    for k,v in inspect.getmembers(CONFIGKEYS):
        if not k.startswith('_'):
            assert v in defaultconfig.keys()

def test_all_default_config_keys_in_configkeys():
    """tests that all of the deffault config keys are allowed in the configkeys"""
    ckeys = [x[1] for x in inspect.getmembers(CONFIGKEYS) if not x[0].startswith('_')]
    for k in defaultconfig.keys():
        assert k in ckeys

def test_default_form_factor_is_allowed():
    """test default form factor is allowed"""
    allowed = dict(inspect.getmembers(FORMFACTORKEYS)).values()
    assert defaultconfig[CONFIGKEYS.FSQUARED] in allowed

def test_locked_configdict(locked_dict):
    """test locking a dict"""
    with pytest.raises(unrecognisedKeyException):
        locked_dict['almostimpossiblethatthiskeyalreadyexists'] = 1


