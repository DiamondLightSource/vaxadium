from pathlib import Path
from typing import List, Literal, Optional

from pydantic import Field

from i15_1_processing_configuration.base import BaseConfigurator


class DatasetConfigurator(BaseConfigurator):
    source_type: Literal["hdf5", "reduced_pattern", "eiger_correction"] = Field(
        description=(
            "The source type of the data: 'hdf5' for detector images,"
            " 'reduced_pattern' for 1D patterns in the reduced pattern contract,"
            " or 'eiger_correction' for eiger-correction's pattern(s).h5"
        ),
        default="hdf5",
        examples=["hdf5", "reduced_pattern", "eiger_correction"],
    )
    path: Optional[Path] = Field(
        description="Path to the source data",
        default=None,
        examples=["/path/to/some/data.nxs"],
    )
    key: Optional[str] = Field(
        description=(
            "location of the data within the source. For hdf5 the last two"
            " dimensions are the detector image and any others are scan"
            " dimensions (frames). For 1D patterns, an optional entry label"
            " selecting one pattern (e.g. a container's temperature point)"
        ),
        default=None,
        examples=["/entry/pe2AD/data"],
    )
    axes: List[str] = Field(
        description=(
            "Sample data only. Locations (in the same file) of the scan axis"
            " values, one per scan dimension, outermost first. Used to label"
            " each frame; if not given frames are labelled by index"
        ),
        default_factory=list,
        examples=[["/entry/pe2AD/temperature"]],
    )
    unique_keys: Optional[str] = Field(
        description=(
            "Sample data only. Location of the unique keys written during"
            " collection. If given, frames are read live (SWMR) as they are"
            " written, rather than only once the file is complete"
        ),
        default=None,
        examples=["/entry/diamond_scan/keys/uniqueKeys"],
    )
