def convert_units(value_unit_pair, new_prefix=None):
    raise NotImplementedError
    original_value = value_unit_pair[0]
    original_unit  = value_unit_pair[1]
    if original_unit in (None, 'g/cm³'):
        return original_value
    #catch the case of the unit being one character long
    if len(original_unit) < 2:
        raise NotImplementedError
    magnitudes = {'G':9,'M':6,'k':3,'c':-2,'m':-3,'u':-6,'n':-9,'p':-12}
    if new_prefix is None:
        new_scale = 1
    else:
        new_scale = 10**-magnitudes[new_prefix]
    return new_scale * original_value * 10.**(magnitudes[original_unit[0]])


