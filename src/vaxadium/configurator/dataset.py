from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field


class DatasetConfigurator(BaseModel, validate_assignment=True):
    source_type: str = Field(
        description="The source type of the data", default="hdf5", examples=["hdf5"]
    )
    path: Optional[Path] = Field(
        description="Path to the source data",
        default=None,
        examples=["/path/to/some/data.nxs"],
    )
    key: Optional[str] = Field(
        description="location of the data within the source",
        default=None,
        examples=["/entry/data"],
    )
