"""Console script for running vaxadium at the beamline."""

import argparse
import sys
from pathlib import Path

from vaxadium.cli_common import load_configuration, run_and_report
from vaxadium.logging_setup import add_logging_handlers


def main(argv=None):
    """Console script for vaxadium at the beamline.

    The configuration describes the experiment; the sample data and simulation
    files given here replace those in the configuration.
    """
    text = (
        "collects a configuration, a nxs, and a simulation (for the sample) "
        "and runs vaxadium"
    )

    parser = argparse.ArgumentParser(description=text)
    parser.add_argument(
        "-o",
        "--output",
        type=str,
        required=True,
        dest="output",
        help="filepath to save data to",
    )
    parser.add_argument(
        "-c",
        "--config",
        type=str,
        required=True,
        dest="config",
        help="filepath to the TOML configuration file",
    )
    parser.add_argument(
        "-n",
        "--nexus",
        type=str,
        required=True,
        dest="nxs",
        help="filepath to sample nxs file, replacing [sample.dataset] path",
    )
    parser.add_argument(
        "-s",
        "--simulation",
        type=str,
        required=True,
        dest="sim",
        help="filepath to simulation nxs file, replacing [sample.simulation] path",
    )
    parser.add_argument(
        "-d",
        "--diagnostics",
        type=str,
        required=False,
        dest="diagnostics",
        default=None,
        help="filepath to diagnostics file",
    )
    parser.add_argument(
        "-l", "--log", type=str, required=True, dest="log", help="path for a log file"
    )
    args = parser.parse_args(argv)
    add_logging_handlers(args.log)

    cfg = load_configuration(args.config)
    if cfg is None:
        return 1
    cfg.sample.dataset.path = Path(args.nxs)
    cfg.sample.simulation.path = Path(args.sim)
    cfg.output.filepath = Path(args.output)
    if args.diagnostics is not None:
        cfg.output.diagnostics_filepath = Path(args.diagnostics)
    return run_and_report(cfg)


if __name__ == "__main__":
    sys.exit(main())  # pragma: no cover
