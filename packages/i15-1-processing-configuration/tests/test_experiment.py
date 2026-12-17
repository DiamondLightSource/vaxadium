from pathlib import Path

import pytest
from pydantic import Field

from i15_1_processing_configuration import (
    BeamConfigurator,
    ComponentConfigurator,
    ContainerPointConfigurator,
    DatasetConfigurator,
    ExperimentConfiguration,
)


@pytest.fixture
def experiment():
    return ExperimentConfiguration(
        beam=BeamConfigurator(direction=(0, 0, 1), energy=76.69, polarization=0.95),
        sample=ComponentConfigurator(
            name="sample",
            formula="SiO2",
            density=2.2,
            volume_fraction=0.6,
            shape="cylinder",
            dimensions=(0.0, 0.78, 40.0),
            dataset=DatasetConfigurator(path="sample.nxs", key="/entry/data"),
            # a partial override: only the energy differs
            beam=BeamConfigurator(energy=65.6),
        ),
        containers=[
            ComponentConfigurator(
                name="capillary",
                formula="SiO2",
                density=2.2,
                volume_fraction=1.0,
                shape="cylinder",
                dimensions=(0.78, 1.0, 40.0),
                dataset=DatasetConfigurator(path="capillary.nxs", key="/entry/data"),
            )
        ],
        background=DatasetConfigurator(path="background.nxs", key="/entry/data"),
    )


def test_fields_are_only_the_experiment():
    assert set(ExperimentConfiguration.model_fields) == set(
        ExperimentConfiguration.EXPERIMENT_FIELDS
    )


def test_components_are_the_sample_then_the_containers(experiment):
    assert [c.name for c in experiment.components] == ["sample", "capillary"]


def test_overrides_are_partial(experiment):
    beam = experiment.beam_for(experiment.sample)
    assert beam.energy == pytest.approx(65.6)
    assert beam.polarization == pytest.approx(0.95)  # inherited
    assert experiment.beam_for(experiment.containers[0]) == experiment.beam


def test_toml_round_trip(experiment, tmp_path):
    path = tmp_path / "experiment.toml"
    experiment.to_toml(path)
    text = path.read_text()
    assert text.startswith("# I15-1 experiment description")
    assert "[sample.beam]" in text
    read = ExperimentConfiguration.from_toml(path)
    # relative paths are resolved against the file's directory
    assert read.sample.dataset.path == tmp_path / "sample.nxs"
    assert read.background.path == tmp_path / "background.nxs"
    # the override is still partial after the round trip
    assert read.sample.beam.model_fields_set == {"energy"}
    assert read.beam_for(read.sample) == experiment.beam_for(experiment.sample)


def test_to_toml_refuses_to_overwrite(experiment, tmp_path):
    path = tmp_path / "experiment.toml"
    experiment.to_toml(path)
    with pytest.raises(FileExistsError):
        experiment.to_toml(path)
    experiment.to_toml(path, overwrite=True)


def test_json_schema_describes_the_experiment():
    schema = ExperimentConfiguration.json_schema()
    assert set(schema["properties"]) == set(ExperimentConfiguration.EXPERIMENT_FIELDS)
    assert schema["additionalProperties"] is False


class _Backend(ExperimentConfiguration):
    """A processing backend adding its own setting"""

    smoothing: float = Field(description="a backend setting", default=1.0)


def test_experiment_strips_backend_settings(experiment):
    backend = _Backend(**dict(experiment), smoothing=3.0)
    stripped = backend.experiment()
    assert type(stripped) is ExperimentConfiguration
    assert stripped.sample == experiment.sample
    assert "smoothing" not in stripped.model_dump()
    assert stripped.sample.beam.model_fields_set == {"energy"}


def test_paths_are_paths(experiment):
    assert isinstance(experiment.sample.dataset.path, Path)


# --- container points (a temperature series)


def _points(*labels):
    return [
        ContainerPointConfigurator(
            sample=s, container=c, sample_temperature=t, container_temperature=t - 0.4
        )
        for s, c, t in labels
    ]


def test_container_points_round_trip(experiment, tmp_path):
    experiment.container_points = _points(
        ("point_01_50C", "point_01_50C", 50.2), ("point_02_100C", "point_03_100C", 99.9)
    )
    path = tmp_path / "experiment.toml"
    experiment.to_toml(path)
    assert "[[container_points]]" in path.read_text()
    read = ExperimentConfiguration.from_toml(path)
    point = read.container_point_for("point_02_100C")
    assert point.container == "point_03_100C"
    assert point.temperature_difference == pytest.approx(0.4)
    assert read.container_point_for("point_09") is None


def test_container_points_need_a_container(experiment):
    data = experiment.model_dump(exclude={"containers"})
    data["container_points"] = [p.model_dump() for p in _points(("a", "b", 20.0))]
    with pytest.raises(ValueError, match="need a container"):
        ExperimentConfiguration.model_validate(data)


def test_a_sample_point_has_one_container_point(experiment):
    data = experiment.model_dump()
    data["container_points"] = [
        p.model_dump() for p in _points(("a", "b", 20.0), ("a", "c", 21.0))
    ]
    with pytest.raises(ValueError, match="more than one container point"):
        ExperimentConfiguration.model_validate(data)


def test_temperature_difference_needs_both():
    assert (
        ContainerPointConfigurator(sample="a", container="b").temperature_difference
        is None
    )
