import inspect

import pytest

from vaxadium.configuration import (
    CONFIGKEYS,
    FORMFACTORKEYS,
    UnrecognisedKeyException,
    defaultconfig,
)
from vaxadium.configurator.settings import SettingsConfigurator


def test_all_config_keys_in_default_config():
    """test that there is a default value for every config key"""
    for k, v in inspect.getmembers(CONFIGKEYS):
        if not k.startswith("_"):
            assert v in defaultconfig.keys()


def test_all_default_config_keys_in_configkeys():
    """tests that all of the deffault config keys are allowed in the configkeys"""
    ckeys = [x[1] for x in inspect.getmembers(CONFIGKEYS) if not x[0].startswith("_")]
    for k in defaultconfig.keys():
        assert k in ckeys


def test_default_form_factor_is_allowed():
    """test default form factor is allowed"""
    allowed = dict(inspect.getmembers(FORMFACTORKEYS)).values()
    assert defaultconfig[CONFIGKEYS.FSQUARED] in allowed


def test_default_config_matches_settings_defaults():
    """the settings overlay defaultconfig, so the two sets of defaults must agree"""
    settings = SettingsConfigurator().model_dump()
    shared = settings.keys() & defaultconfig.keys()
    assert shared, "expected some settings to share keys with defaultconfig"
    for k in shared:
        assert defaultconfig[k] == pytest.approx(settings[k]), k


def test_locked_configdict(locked_dict):
    """test locking a dict"""
    with pytest.raises(UnrecognisedKeyException):
        locked_dict["almostimpossiblethatthiskeyalreadyexists"] = 1
