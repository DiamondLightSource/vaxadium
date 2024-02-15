import pint

ureg = pint.UnitRegistry()
Q_ = ureg.Quantity


def convert_to_unit(value: float, unit: str, required_unit: str) -> float:
    old = Q_(value, unit)
    return old.to(required_unit).magnitude
