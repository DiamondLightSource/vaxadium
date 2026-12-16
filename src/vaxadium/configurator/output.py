from pathlib import Path
from typing import Optional

from pydantic import Field

from i15_1_processing_configuration import BaseConfigurator


class OutputConfigurator(BaseConfigurator):
    filepath: Optional[Path] = Field(
        description="The nexus file the results will be written to",
        default=None,
        examples=["/path/to/processed/results.nxs"],
    )
    diagnostics_filepath: Optional[Path] = Field(
        description="A json file the diagnostics checks will be written to",
        default=None,
        examples=["/path/to/processed/diagnostics.json"],
    )
