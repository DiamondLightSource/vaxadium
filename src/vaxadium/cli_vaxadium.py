"""Console script for vaxadium."""

import argparse
import sys
from pathlib import Path

from vaxadium.cli_common import load_configuration, run_and_report
from vaxadium.logging_setup import add_logging_handlers


def main(argv=None):
    """Console script for vaxadium."""
    parser = argparse.ArgumentParser(
        description=(
            "Run vaxadium on a configuration file. Use vxdm-init to write a"
            " template configuration."
        )
    )
    parser.add_argument(
        "-c",
        "--config",
        type=str,
        required=True,
        dest="config_fp",
        help="filepath to the TOML configuration file",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=str,
        default=None,
        dest="output_fp",
        help="filepath to save data to, overriding [output] filepath",
    )
    parser.add_argument(
        "-d",
        "--diagnostics",
        type=str,
        default=None,
        dest="diagnostics",
        help=(
            "filepath to save diagnostics to, overriding [output]"
            " diagnostics_filepath"
        ),
    )
    args = parser.parse_args(argv)
    add_logging_handlers()

    cfg = load_configuration(args.config_fp)
    if cfg is None:
        return 1
    if args.output_fp is not None:
        cfg.output.filepath = Path(args.output_fp)
    if args.diagnostics is not None:
        cfg.output.diagnostics_filepath = Path(args.diagnostics)
    if cfg.output.filepath is None:
        parser.error("no output file: give -o or set filepath in [output]")
    return run_and_report(cfg)


if __name__ == "__main__":
    sys.exit(main())  # pragma: no cover
