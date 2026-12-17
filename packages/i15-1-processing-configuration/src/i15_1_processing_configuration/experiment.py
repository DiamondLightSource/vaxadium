"""The description of what was measured, shared by every processing backend."""

from pathlib import Path
from typing import ClassVar, Dict, FrozenSet, List, Optional, Union

from pydantic import Field, model_validator

from i15_1_processing_configuration import schema, toml_io
from i15_1_processing_configuration.base import BaseConfigurator, merge_override
from i15_1_processing_configuration.beam import BeamConfigurator
from i15_1_processing_configuration.component import ComponentConfigurator
from i15_1_processing_configuration.container_point import ContainerPointConfigurator
from i15_1_processing_configuration.dataset import DatasetConfigurator
from i15_1_processing_configuration.detector import DetectorConfigurator

EXPERIMENT_HEADER = (
    "I15-1 experiment description: what was measured. Shared by every"
    " processing backend.\n" + toml_io.HEADER
)


class ExperimentConfiguration(BaseConfigurator):
    """The beam, detector, sample, containers and background of an experiment.

    Processing backends add their own settings alongside this, either by
    subclassing it or by referring to an experiment file from their own.
    """

    #: The names of the fields that describe the experiment
    EXPERIMENT_FIELDS: ClassVar[FrozenSet[str]] = frozenset(
        {
            "beam",
            "detector",
            "sample",
            "containers",
            "background",
            "container_points",
            "provenance",
        }
    )

    beam: BeamConfigurator = Field(
        description="The beam used for every component unless overridden",
        default_factory=BeamConfigurator,
    )
    detector: DetectorConfigurator = Field(
        description="The detector used for every component unless overridden",
        default_factory=DetectorConfigurator,
    )
    sample: ComponentConfigurator = Field(
        description="The sample",
        default_factory=ComponentConfigurator,
    )
    containers: List[ComponentConfigurator] = Field(
        description=(
            "The containers, from innermost to outermost. Add one [[containers]]"
            " table per container"
        ),
        default_factory=list,
        examples=[
            ComponentConfigurator(
                name="silica capillary",
                formula="SiO2",
                density=2.2,
                volume_fraction=1.0,
                shape="cylinder",
                dimensions=(0.78, 1.0, 40.0),
                dataset=DatasetConfigurator(
                    path="/path/to/capillary_data.nxs", key="/entry/data"
                ),
                simulation=DatasetConfigurator(path="/path/to/capillary_sim.nxs"),
            )
        ],
    )
    background: DatasetConfigurator = Field(
        description="Where the background (empty instrument) data comes from",
        default_factory=DatasetConfigurator,
    )
    container_points: List[ContainerPointConfigurator] = Field(
        description=(
            "For a series: which point of the (innermost) container's dataset"
            " is subtracted from each sample point, e.g. the nearest in"
            " measured temperature. Add one [[container_points]] table per"
            " sample point. Empty: the container dataset (with its key) for"
            " every point"
        ),
        default_factory=list,
        examples=[
            ContainerPointConfigurator(
                sample="point_01_50C",
                container="point_01_50C",
                sample_temperature=50.2,
                container_temperature=49.8,
            )
        ],
    )

    provenance: Dict[str, str] = Field(
        description=(
            "Where this description came from: e.g. the resolver and its"
            " version, the collection framework, the source scans, and any"
            " default or override used"
        ),
        default_factory=dict,
        examples=[{"resolver": "i15-1-processing-configuration 0.1.0"}],
    )

    @model_validator(mode="after")
    def _check_container_points(self):
        if not self.container_points:
            return self
        if not self.containers:
            raise ValueError("container_points need a container")
        labels = [p.sample for p in self.container_points]
        repeated = sorted({x for x in labels if labels.count(x) > 1})
        if repeated:
            raise ValueError(
                f"sample points given more than one container point: {repeated}"
            )
        return self

    def container_point_for(
        self, sample_label: str
    ) -> Optional[ContainerPointConfigurator]:
        """The container point of a sample point, or None"""
        return next(
            (p for p in self.container_points if p.sample == sample_label), None
        )

    @property
    def components(self) -> List[ComponentConfigurator]:
        """The sample followed by the containers"""
        return [self.sample, *self.containers]

    def beam_for(self, component: ComponentConfigurator) -> BeamConfigurator:
        """The top level beam with any overrides from ``component`` applied"""
        return merge_override(self.beam, component.beam)

    def detector_for(self, component: ComponentConfigurator) -> DetectorConfigurator:
        """The top level detector with any overrides from ``component`` applied"""
        return merge_override(self.detector, component.detector)

    def experiment(self) -> "ExperimentConfiguration":
        """Just the experiment description, without any backend settings.
        Fields left at their defaults stay unset, so overrides stay partial."""
        return ExperimentConfiguration.model_validate(
            self.model_dump(include=set(self.EXPERIMENT_FIELDS), exclude_unset=True)
        )

    # reading and writing

    @classmethod
    def from_toml(cls, filepath: Union[str, Path]):
        """Read a file. Relative paths in it are relative to its directory."""
        return toml_io.load(filepath, cls)

    @classmethod
    def from_toml_string(cls, text: str, base_dir: Optional[Union[str, Path]] = None):
        """Read a TOML string. Relative paths are taken as relative to
        ``base_dir`` if given, otherwise left as they are."""
        return toml_io.loads(text, cls, base_dir=base_dir)

    #: The comment written at the top of files
    TOML_HEADER: ClassVar[str] = EXPERIMENT_HEADER

    def to_toml(
        self,
        filepath: Optional[Union[str, Path]] = None,
        overwrite: bool = False,
        schema: Optional[str] = None,
    ) -> str:
        """Render as a documented TOML string, writing it to ``filepath`` if
        given. ``schema`` is the path (relative to the file) or url of a JSON
        schema for editors, see :meth:`json_schema`."""
        kwargs = dict(header=self.TOML_HEADER, schema=schema, exclude=self._exclude())
        if filepath is not None:
            toml_io.dump(self, filepath, overwrite=overwrite, **kwargs)
        return toml_io.dumps(self, **kwargs)

    def _exclude(self) -> FrozenSet[str]:
        """Top level fields not to write. Subclasses may leave some out."""
        return frozenset()

    @classmethod
    def json_schema(cls) -> dict:
        """A JSON schema for files of this kind, for editors to use"""
        return schema.json_schema(cls)

    @classmethod
    def write_json_schema(cls, filepath: Union[str, Path]) -> Path:
        return schema.write_json_schema(cls, filepath)
