"""vxdm-macros: write g4diffsim scoring-shell macros from a configuration."""

import argparse
import sys
from pathlib import Path

from vaxadium.configuration import VaxadiumConfigurationError
from vaxadium.configurator import VxdmConfigurator
from vaxadium.macros import write_macros


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=(
            "Write the g4diffsim scoring-shell macros for a vaxadium"
            " configuration: sample.mac (the sample in its containers) and"
            " container<n>.mac (the empty containers). Materials, geometry,"
            " beam, polarisation and shell radius come from the experiment;"
            " the shell binning from [simulation]."
        )
    )
    parser.add_argument("config", help="a vaxadium configuration file")
    parser.add_argument(
        "-o",
        "--output",
        default=".",
        help="the directory to write the macros to (default: here)",
    )
    parser.add_argument(
        "-f", "--force", action="store_true", help="overwrite existing macros"
    )
    args = parser.parse_args(argv)
    try:
        cfg = VxdmConfigurator.from_toml(args.config)
        paths = write_macros(cfg, Path(args.output), overwrite=args.force)
    except FileExistsError as e:
        print(f"vxdm-macros: {e}; use --force to overwrite", file=sys.stderr)
        return 1
    except (VaxadiumConfigurationError, ValueError, OSError) as e:
        print(f"vxdm-macros: {e}", file=sys.stderr)
        return 1
    for path in paths.values():
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())  # pragma: no cover
