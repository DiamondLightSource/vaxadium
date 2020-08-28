def convert_units(value_unit_pair, multiplier=1):
    original_value = value_unit_pair[0]
    original_unit  = value_unit_pair[1]
    magnitudes = {'G':9,'M':6,'k':3,'c':-2,'m':-3,'u':-6,'n':-9,'p':-12}
    return multiplier * original_value * 10.**(magnitudes[original_unit[0]])
