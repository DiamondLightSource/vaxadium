from pint import UnitRegistry

ureg = UnitRegistry()

ureg.define('fraction = [] = frac')
ureg.define('percent = 1e-2 frac = %')
ureg.define('ppm = 1e-6 fraction')

Q_ = ureg.Quantity
