"""Console script that writes a template vaxadium configuration file."""

import argparse
import sys

from vaxadium.configurator import VxdmConfigurator


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=(
            "Write a template vaxadium configuration file. Every setting is"
            " documented; fill in the commented-out ones you need."
        )
    )
    parser.add_argument("filepath", help="where to write the configuration file")
    parser.add_argument(
        "-f",
        "--force",
        action="store_true",
        help="overwrite the file if it already exists",
    )
    args = parser.parse_args(argv)

    try:
        VxdmConfigurator().to_toml(args.filepath, overwrite=args.force)
    except FileExistsError:
        print(
            f"{args.filepath} already exists, use --force to overwrite it",
            file=sys.stderr,
        )
        return 1
    print(f"template configuration written to {args.filepath}")
    return 0


if __name__ == "__main__":
    sys.exit(main())  # pragma: no cover
