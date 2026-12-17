"""i15-1-resolve-experiment: describe a scan's experiment as experiment.toml."""

import argparse
import sys
import tomllib
from pathlib import Path
from typing import Any, Dict, List

from i15_1_processing_configuration.resolve.resolver import (
    MAX_TEMPERATURE_DIFFERENCE,
    ResolverError,
    resolve,
)


def parse_overrides(items: List[str]) -> Dict[str, Any]:
    """KEY=VALUE pairs, KEY dotted in the experiment's layout (list items by
    position, e.g. containers.0.density), VALUE in TOML syntax (bare words
    are text): e.g. sample.formula=La2CuO4, beam.size=[0.5,0.2]"""
    result: Dict[str, Any] = {}
    for item in items:
        key, sep, raw = item.partition("=")
        if not sep or not key:
            raise ValueError(f"expected KEY=VALUE, not {item!r}")
        try:
            value = tomllib.loads(f"v = {raw}")["v"]
        except tomllib.TOMLDecodeError:
            value = raw
        node = result
        *parents, last = key.split(".")
        for part in parents:
            node = node.setdefault(part, {})
        node[last] = value
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scan", type=Path, help="the sample's NeXus scan")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("experiment.toml"),
        help="where to write it (default: experiment.toml)",
    )
    parser.add_argument("--force", action="store_true", help="overwrite the output")
    parser.add_argument("--capillary", help="the capillary code, instead of the scan's")
    parser.add_argument(
        "--set",
        dest="overrides",
        action="append",
        default=[],
        metavar="KEY=VALUE",
        help=parse_overrides.__doc__,
    )
    parser.add_argument(
        "--max-temperature-difference",
        type=float,
        default=MAX_TEMPERATURE_DIFFERENCE,
        help="warn when a sample point's container point is further away",
    )
    args = parser.parse_args(argv)
    try:
        resolution = resolve(
            args.scan,
            parse_overrides(args.overrides),
            capillary=args.capillary,
            max_temperature_difference=args.max_temperature_difference,
        )
        resolution.experiment.to_toml(args.output, overwrite=args.force)
    except ResolverError as e:
        print(f"i15-1-resolve-experiment: {e}", file=sys.stderr)
        return 1
    except (ValueError, OSError) as e:
        print(f"i15-1-resolve-experiment: {e}", file=sys.stderr)
        return 1
    for warning in resolution.warnings:
        print(f"warning: {warning}", file=sys.stderr)
    print(args.output)
    return 0


if __name__ == "__main__":
    sys.exit(main())  # pragma: no cover
