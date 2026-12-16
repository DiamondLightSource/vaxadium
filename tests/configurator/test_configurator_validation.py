import pytest
from pydantic import ValidationError

from vaxadium.configurator import (
    BeamConfigurator,
    ComponentConfigurator,
    DatasetConfigurator,
    DetectorConfigurator,
    SettingsConfigurator,
    VxdmConfigurator,
)


@pytest.mark.parametrize(
    "model",
    [
        BeamConfigurator,
        ComponentConfigurator,
        DatasetConfigurator,
        DetectorConfigurator,
        SettingsConfigurator,
        VxdmConfigurator,
    ],
)
def test_unknown_keys_are_rejected(model):
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        model(not_a_real_field=1)


def test_nested_unknown_keys_are_rejected():
    with pytest.raises(ValidationError):
        VxdmConfigurator.model_validate({"detector": {"shapee": "arc"}})


@pytest.mark.parametrize(
    "model, field, value",
    [
        (BeamConfigurator, "energy_units", "mm"),
        (BeamConfigurator, "size_units", "keV"),
        (BeamConfigurator, "size_units", "not_a_unit"),
        (DetectorConfigurator, "distance_units", "g / cm³"),
        (DetectorConfigurator, "sensor_density_units", "mm"),
        (ComponentConfigurator, "density_units", "keV"),
        (ComponentConfigurator, "dimensions_units", "s"),
    ],
)
def test_units_with_wrong_dimensionality_are_rejected(model, field, value):
    with pytest.raises(ValidationError):
        model(**{field: value})


@pytest.mark.parametrize(
    "model, field, value",
    [
        (BeamConfigurator, "energy_units", "eV"),
        (BeamConfigurator, "size_units", "um"),
        (DetectorConfigurator, "distance_units", "m"),
        (ComponentConfigurator, "density_units", "kg / m**3"),
    ],
)
def test_units_with_right_dimensionality_are_accepted(model, field, value):
    assert getattr(model(**{field: value}), field) == value


@pytest.mark.parametrize(
    "model, field, value",
    [
        (ComponentConfigurator, "shape", "flat"),
        (DetectorConfigurator, "shape", "cylinder"),
        (DatasetConfigurator, "source_type", "csv"),
        (SettingsConfigurator, "form_factor_normalisation", "sum"),
    ],
)
def test_literal_fields_reject_other_values(model, field, value):
    with pytest.raises(ValidationError):
        model(**{field: value})


@pytest.mark.parametrize(
    "model, kwargs",
    [
        (BeamConfigurator, {"energy": -1}),
        (BeamConfigurator, {"energy": 0}),
        (BeamConfigurator, {"polarization": 1.1}),
        (BeamConfigurator, {"direction": (0, 0, 0)}),
        (BeamConfigurator, {"size": (0.1, -0.1)}),
        (ComponentConfigurator, {"volume_fraction": 0}),
        (ComponentConfigurator, {"volume_fraction": 1.5}),
        (ComponentConfigurator, {"density": -2.0}),
        (DetectorConfigurator, {"distance": 0}),
        (SettingsConfigurator, {"qstep": 0}),
        (SettingsConfigurator, {"iterations": 0}),
    ],
)
def test_out_of_range_values_are_rejected(model, kwargs):
    with pytest.raises(ValidationError):
        model(**kwargs)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"qmin": 5.0, "qmax": 4.0},
        {"qmax": 31.0, "qmax_inst": 30.0},
        {"rmin_ft": 30.0, "rmax": 25.0},
    ],
)
def test_settings_cross_field_checks(kwargs):
    with pytest.raises(ValidationError):
        SettingsConfigurator(**kwargs)


def test_settings_cross_field_checks_run_on_assignment():
    s = SettingsConfigurator()
    with pytest.raises(ValidationError):
        s.qmax = s.qmax_inst + 1


@pytest.mark.parametrize(
    "dimensions",
    [(1.0, 0.78, 40.0), (1.0, 1.0, 40.0), (0.78, 1.0, 0.0)],
)
def test_bad_cylinder_dimensions_are_rejected(dimensions):
    with pytest.raises(ValidationError):
        ComponentConfigurator(shape="cylinder", dimensions=dimensions)


def test_solid_cylinder_is_allowed():
    c = ComponentConfigurator(shape="cylinder", dimensions=(0.0, 1.0, 40.0))
    assert c.dimensions == [0.0, 1.0, 40.0]


def test_plate_dimensions_must_be_positive():
    with pytest.raises(ValidationError):
        ComponentConfigurator(shape="plate", dimensions=(1.0, 0.0, 1.0))


def test_raising_qmax_above_qmax_inst_says_to_raise_qmax_inst_first():
    s = SettingsConfigurator()
    with pytest.raises(ValidationError, match="To raise both, set qmax_inst first"):
        s.qmax = s.qmax_inst + 5


def test_lowering_qmax_inst_below_qmax_says_to_lower_qmax_first():
    s = SettingsConfigurator()
    with pytest.raises(ValidationError, match="to lower both, set qmax first"):
        s.qmax_inst = s.qmax - 5


@pytest.mark.parametrize(
    "field, value",
    [("qmax", 35.0), ("qmax_inst", 20.0), ("qmin", 26.0), ("rmax", 0.01)],
)
def test_failed_cross_field_assignment_leaves_model_unchanged(field, value):
    s = SettingsConfigurator()
    before = s.model_dump()
    with pytest.raises(ValidationError):
        setattr(s, field, value)
    assert s.model_dump() == before
    assert field not in s.model_fields_set


def test_failed_assignment_keeps_previously_set_value_and_fields_set():
    s = SettingsConfigurator(qmax=20.0)
    with pytest.raises(ValidationError):
        s.qmax = 35.0
    assert s.qmax == pytest.approx(20.0)
    assert "qmax" in s.model_fields_set


def test_failed_field_assignment_leaves_model_unchanged():
    s = SettingsConfigurator()
    with pytest.raises(ValidationError):
        s.qstep = -1
    assert s.qstep == pytest.approx(0.02)


def test_failed_component_assignment_leaves_model_unchanged():
    c = ComponentConfigurator(shape="cylinder", dimensions=(0.78, 1.0, 40.0))
    with pytest.raises(ValidationError):
        c.dimensions = (1.0, 0.78, 40.0)
    assert c.dimensions == [0.78, 1.0, 40.0]


def test_successful_assignment_still_works():
    s = SettingsConfigurator()
    s.qmax_inst = 40.0
    s.qmax = 35.0
    assert (s.qmax, s.qmax_inst) == (35.0, 40.0)


def test_update_changes_dependent_fields_together():
    s = SettingsConfigurator()
    assert s.update(qmax=35.0, qmax_inst=40.0) is s
    assert (s.qmax, s.qmax_inst) == (35.0, 40.0)
    assert {"qmax", "qmax_inst"} <= s.model_fields_set


def test_update_is_all_or_nothing():
    s = SettingsConfigurator()
    before = s.model_dump()
    with pytest.raises(ValidationError, match="cannot exceed qmax_inst"):
        s.update(qmax=45.0, qmax_inst=40.0, iterations=50)
    assert s.model_dump() == before
    assert s.model_fields_set == set()


def test_update_rejects_unknown_fields():
    s = SettingsConfigurator()
    with pytest.raises(ValueError, match="no field"):
        s.update(qmaxx=35.0)


def test_update_is_seen_through_the_parent():
    c = VxdmConfigurator()
    c.settings.update(qmax=35.0, qmax_inst=40.0)
    assert c.settings.qmax == pytest.approx(35.0)


def test_update_keeps_existing_override_semantics():
    c = VxdmConfigurator(
        beam=BeamConfigurator(energy=76.69, polarization=0.5),
        sample=ComponentConfigurator(beam=BeamConfigurator()),
    )
    c.sample.beam.update(energy=65.0)
    beam = c.beam_for(c.sample)
    assert beam.energy == pytest.approx(65.0)
    assert beam.polarization == pytest.approx(0.5)
