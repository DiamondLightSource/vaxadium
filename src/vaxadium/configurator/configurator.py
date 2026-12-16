from pathlib import Path
from typing import List, Optional, Union

from pydantic import Field

from vaxadium.configurator import schema, toml_io
from vaxadium.configurator.base import BaseConfigurator, merge_override
from vaxadium.configurator.beam import BeamConfigurator
from vaxadium.configurator.component import ComponentConfigurator
from vaxadium.configurator.dataset import DatasetConfigurator
from vaxadium.configurator.detector import DetectorConfigurator
from vaxadium.configurator.output import OutputConfigurator
from vaxadium.configurator.settings import SettingsConfigurator


class VxdmConfigurator(BaseConfigurator):
    beam: BeamConfigurator = Field(
        description="The beam used for every component unless overridden",
        default_factory=BeamConfigurator,
    )
    detector: DetectorConfigurator = Field(
        description="The detector used for every component unless overridden",
        default_factory=DetectorConfigurator,
    )
    settings: SettingsConfigurator = Field(
        description="Processing settings",
        default_factory=SettingsConfigurator,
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
    output: OutputConfigurator = Field(
        description="Where the results are written",
        default_factory=OutputConfigurator,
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

    @classmethod
    def from_toml(cls, filepath: Union[str, Path]) -> "VxdmConfigurator":
        """Read a configuration file. Relative paths in the file are taken as
        relative to the directory containing the file."""
        return toml_io.load(filepath, cls)

    @classmethod
    def from_toml_string(
        cls, text: str, base_dir: Optional[Union[str, Path]] = None
    ) -> "VxdmConfigurator":
        """Read a configuration from a TOML string. Relative paths are taken as
        relative to ``base_dir`` if given, otherwise left as they are."""
        return toml_io.loads(text, cls, base_dir=base_dir)

    def to_toml(
        self,
        filepath: Optional[Union[str, Path]] = None,
        overwrite: bool = False,
        schema: Optional[str] = None,
    ) -> str:
        """Render this configuration as a documented TOML string, writing it to
        ``filepath`` if one is given. ``schema`` is the path (relative to the
        file) or url of a JSON schema for editors, see :meth:`json_schema`."""
        if filepath is not None:
            toml_io.dump(self, filepath, overwrite=overwrite, schema=schema)
        return toml_io.dumps(self, schema=schema)

    @classmethod
    def json_schema(cls) -> dict:
        """A JSON schema for configuration files, for editors to use"""
        return schema.json_schema(cls)

    @classmethod
    def write_json_schema(cls, filepath: Union[str, Path]) -> Path:
        return schema.write_json_schema(cls, filepath)
