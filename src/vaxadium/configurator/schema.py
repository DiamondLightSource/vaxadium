"""JSON schemas for configuration files, so editors can help write them.

Editors that understand TOML (e.g. VS Code with Even Better TOML, which uses
Taplo) read a ``#:schema <path or url>`` line at the top of a file and then offer
completion, show descriptions on hover and flag invalid values as you type.

The schema only covers the checks JSON Schema can express: key names, types,
allowed choices and ranges. Units and the checks that span several fields are
still only made when a configuration is loaded.
"""

import json
from pathlib import Path
from typing import Type, Union

from pydantic import BaseModel

SCHEMA_FILENAME = "vaxadium.schema.json"
DIALECT = "https://json-schema.org/draft/2020-12/schema"

# keys whose values are data, not schema
_DATA_KEYS = {"default", "examples", "const", "enum"}


def json_schema(model: Type[BaseModel]) -> dict:
    """The JSON schema for TOML files describing ``model``"""
    schema = _clean(model.model_json_schema())
    return {"$schema": DIALECT, **schema}


def write_json_schema(model: Type[BaseModel], filepath: Union[str, Path]) -> Path:
    filepath = Path(filepath).expanduser()
    filepath.write_text(json.dumps(json_schema(model), indent=2) + "\n", "utf-8")
    return filepath


def _without_none(value):
    if isinstance(value, dict):
        return {k: _without_none(v) for k, v in value.items() if v is not None}
    if isinstance(value, list):
        return [_without_none(v) for v in value]
    return value


def _clean(node):
    """TOML has no null, so drop the null option pydantic gives Optional fields.
    That also makes validation errors name the actual problem rather than
    saying a value matched none of the options."""
    if isinstance(node, list):
        return [_clean(v) for v in node]
    if not isinstance(node, dict):
        return node
    node = {k: v if k in _DATA_KEYS else _clean(v) for k, v in node.items()}

    options = node.get("anyOf")
    if isinstance(options, list) and {"type": "null"} in options:
        options = [o for o in options if o != {"type": "null"}]
        del node["anyOf"]
        if len(options) > 1:
            node["anyOf"] = options
        elif "$ref" in options[0]:
            # keep the reference separate so its siblings (e.g. the description)
            # are not ignored by validators of older drafts
            node["allOf"] = options
        else:
            node = {**options[0], **node}

    if "default" in node and node["default"] is None:
        del node["default"]
    if "examples" in node:
        node["examples"] = _without_none(node["examples"])
    return node
