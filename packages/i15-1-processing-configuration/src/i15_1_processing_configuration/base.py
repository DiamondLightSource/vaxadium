"""Shared building blocks for the configurator models."""

from pathlib import Path
from typing import Annotated, Optional, TypeVar

from pint import UnitRegistry
from pint.errors import PintError
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    ValidationError,
    ValidationInfo,
    model_validator,
)

# Only used to check that unit strings have the right dimensionality
ureg = UnitRegistry()

_MISSING = object()


class BaseConfigurator(BaseModel):
    """Base for every configurator model.

    ``extra="forbid"`` means a misspelt key in an input file is an error rather
    than being silently ignored.

    Assignments are validated, including the checks that span several fields.
    If an assignment fails validation the model is left exactly as it was.
    To change several related fields at once use :meth:`update`.
    """

    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    @model_validator(mode="after")
    def _resolve_relative_paths(self, info: ValidationInfo):
        """When reading a file, paths are relative to the file's directory.
        The directory is passed in as ``base_dir`` in the validation context."""
        base_dir = (info.context or {}).get("base_dir")
        if base_dir is None:
            return self
        for name in type(self).model_fields:
            value = self.__dict__[name]
            if isinstance(value, Path):
                value = value.expanduser()
                if not value.is_absolute():
                    value = Path(base_dir) / value
                self.__dict__[name] = value
        return self

    def __setattr__(self, name, value):
        if name not in type(self).model_fields:
            return super().__setattr__(name, value)
        # pydantic stores the new value before running the model validators,
        # so a failed cross-field check would otherwise leave it in place
        old_value = self.__dict__.get(name, _MISSING)
        was_set = name in self.__pydantic_fields_set__
        try:
            super().__setattr__(name, value)
        except ValidationError:
            if old_value is not _MISSING:
                self.__dict__[name] = old_value
            if not was_set:
                self.__pydantic_fields_set__.discard(name)
            raise

    def update(self, **changes):
        """Change several fields at once, validating them together.

        Useful when fields depend on each other, e.g.
        ``settings.update(qmax=35, qmax_inst=40)``. Either every change is
        applied or, if validation fails, none are.
        """
        unknown = set(changes) - set(type(self).model_fields)
        if unknown:
            raise ValueError(f"{type(self).__name__} has no field(s) {sorted(unknown)}")
        current = {k: getattr(self, k) for k in type(self).model_fields}
        validated = type(self).model_validate({**current, **changes})
        fields_set = self.__pydantic_fields_set__ | set(changes)
        for name in type(self).model_fields:
            self.__dict__[name] = validated.__dict__[name]
        object.__setattr__(self, "__pydantic_fields_set__", fields_set)
        return self

    @classmethod
    def from_examples(cls):
        kwargs = {}
        for name, field_info in cls.model_fields.items():
            if field_info.examples:
                try:
                    cls.model_validate({name: field_info.examples[0]})
                    kwargs[name] = field_info.examples[0]
                except Exception:
                    pass
        return cls(**kwargs)


def _unit_with_dimensionality(dimensionality: str):
    expected = ureg.get_dimensionality(dimensionality)

    def check(value: str) -> str:
        try:
            unit = ureg.Unit(value)
        except (PintError, ValueError) as e:
            raise ValueError(f"{value!r} is not a recognised unit") from e
        if unit.dimensionality != expected:
            raise ValueError(
                f"{value!r} has dimensionality {unit.dimensionality},"
                f" expected {expected}"
            )
        return value

    return AfterValidator(check)


LengthUnit = Annotated[str, _unit_with_dimensionality("[length]")]
EnergyUnit = Annotated[str, _unit_with_dimensionality("[energy]")]
DensityUnit = Annotated[str, _unit_with_dimensionality("[mass] / [length] ** 3")]


M = TypeVar("M", bound=BaseModel)


def merge_override(base: M, override: Optional[M]) -> M:
    """Return a copy of ``base`` updated with the fields explicitly set in
    ``override``. Fields left at their defaults in ``override`` are inherited
    from ``base``. A value overridden without its units inherits the units
    of ``base``.
    """
    if override is None:
        return base.model_copy(deep=True)
    return type(base).model_validate(
        {**base.model_dump(), **override.model_dump(exclude_unset=True)}
    )
