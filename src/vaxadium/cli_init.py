"""Console scripts that write template configuration files and schemas."""

import argparse
import sys
from pathlib import Path

from vaxadium.configurator import VxdmConfigurator
from vaxadium.configurator.schema import SCHEMA_FILENAME


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=(
            "Write a template vaxadium configuration file. Every setting is"
            " documented; fill in the commented-out ones you need. A JSON schema"
            f" ({SCHEMA_FILENAME}) is written next to it so that editors which"
            " understand TOML can autocomplete and check the file."
        )
    )
    parser.add_argument("filepath", help="where to write the configuration file")
    parser.add_argument(
        "-f",
        "--force",
        action="store_true",
        help="overwrite the configuration file if it already exists",
    )
    parser.add_argument(
        "--no-schema",
        action="store_true",
        help=f"do not write {SCHEMA_FILENAME} or refer to it",
    )
    args = parser.parse_args(argv)

    filepath = Path(args.filepath)
    schema = None if args.no_schema else f"./{SCHEMA_FILENAME}"
    try:
        VxdmConfigurator().to_toml(filepath, overwrite=args.force, schema=schema)
    except FileExistsError:
        print(
            f"{args.filepath} already exists, use --force to overwrite it",
            file=sys.stderr,
        )
        return 1
    print(f"template configuration written to {filepath}")
    if schema:
        # the schema is generated, so it is always brought up to date
        schema_path = VxdmConfigurator.write_json_schema(
            filepath.parent / SCHEMA_FILENAME
        )
        print(f"schema for editors written to {schema_path}")
    return 0


def schema_main(argv=None):
    parser = argparse.ArgumentParser(
        description=(
            "Write the JSON schema for vaxadium configuration files, e.g. to update"
            " it after upgrading vaxadium. Editors find it through the"
            " '#:schema' line at the top of a configuration file."
        )
    )
    parser.add_argument(
        "filepath",
        nargs="?",
        default=SCHEMA_FILENAME,
        help=f"where to write the schema (default: {SCHEMA_FILENAME})",
    )
    args = parser.parse_args(argv)
    print(f"schema written to {VxdmConfigurator.write_json_schema(args.filepath)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())  # pragma: no cover
