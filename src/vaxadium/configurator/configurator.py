from pathlib import Path
from typing import ClassVar, FrozenSet, Optional

from pydantic import Field, ValidationInfo, model_validator

from i15_1_processing_configuration import ExperimentConfiguration, toml_io
from vaxadium.configurator.output import OutputConfigurator
from vaxadium.configurator.settings import SettingsConfigurator
from vaxadium.configurator.simulation import SimulationConfigurator

#: The JSON schema file written next to configuration files for editors
SCHEMA_FILENAME = "vaxadium.schema.json"

VAXADIUM_HEADER = "vaxadium configuration file.\n" + toml_io.HEADER


class VxdmConfigurator(ExperimentConfiguration):
    """A vaxadium run: the experiment, plus vaxadium's settings and output.

    The experiment (beam, detector, sample, containers, background) is either
    given in this file, or read from a shared experiment file named by
    ``experiment_file``. The experiment file is the one every processing
    backend reads; this file then holds only what is specific to vaxadium.
    """

    TOML_HEADER: ClassVar[str] = VAXADIUM_HEADER

    experiment_file: Optional[Path] = Field(
        description=(
            "An experiment file (beam, detector, sample, containers,"
            " background) shared with other processing backends. If given,"
            " those sections come from that file and must not also be given"
            " here. Relative paths are relative to this file"
        ),
        default=None,
        examples=["experiment.toml"],
    )
    settings: SettingsConfigurator = Field(
        description="Processing settings",
        default_factory=SettingsConfigurator,
    )
    simulation: SimulationConfigurator = Field(
        description="How the g4diffsim macros written by vxdm-macros bin the shell",
        default_factory=SimulationConfigurator,
    )
    output: OutputConfigurator = Field(
        description="Where the results are written",
        default_factory=OutputConfigurator,
    )

    @model_validator(mode="before")
    @classmethod
    def _read_experiment_file(cls, data, info: ValidationInfo):
        if not isinstance(data, dict) or data.get("experiment_file") is None:
            return data
        inline = sorted(cls.EXPERIMENT_FIELDS & data.keys())
        if inline:
            raise ValueError(
                f"{', '.join(inline)} given here as well as in experiment_file:"
                " give the experiment in one place only"
            )
        path = Path(data["experiment_file"]).expanduser()
        base_dir = (info.context or {}).get("base_dir")
        if not path.is_absolute() and base_dir is not None:
            path = Path(base_dir) / path
        experiment = ExperimentConfiguration.from_toml(path)
        # only what the file sets, so per-component overrides stay partial
        return {**experiment.model_dump(exclude_unset=True), **data}

    @model_validator(mode="after")
    def _simulations_from_directory(self):
        directory = self.simulation.directory
        if directory is None:
            return self
        # the labels vxdm-macros names its macros by (build.labelled_components)
        labelled = [("sample", self.sample)] + [
            (f"container{i + 1}", c) for i, c in enumerate(self.containers)
        ]
        for label, component in labelled:
            if component.simulation.path is None:
                component.simulation.path = directory / f"{label}.nxs"
        return self

    def _exclude(self) -> FrozenSet[str]:
        # the experiment lives in its own file, so it is not written here
        if self.experiment_file is not None:
            return self.EXPERIMENT_FIELDS
        return frozenset()
