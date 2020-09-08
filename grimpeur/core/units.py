from pint import UnitRegistry

ureg = UnitRegistry()
ureg.define("percent = [fraction]; offset: 0 = %")
Q_ = ureg.Quantity
