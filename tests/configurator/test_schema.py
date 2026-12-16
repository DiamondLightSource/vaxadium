import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

from vaxadium.cli_init import main as init_main
from vaxadium.cli_init import schema_main
from vaxadium.configurator import VxdmConfigurator
from vaxadium.configurator.schema import DIALECT, SCHEMA_FILENAME

if sys.version_info >= (3, 11):
    import tomllib
else:  # pragma: no cover
    import tomli as tomllib

jsonschema = pytest.importorskip("jsonschema")

# (toml, part of the error message)
INVALID = {
    "unknown key": ("[detector]\nshapee = 'arc'\n", "'shapee' was unexpected"),
    "unknown choice": ("[detector]\nshape = 'round'\n", "is not one of"),
    "wrong type": ("[beam]\nenergy = 'high'\n", "is not of type 'number'"),
    "above maximum": ("[beam]\npolarization = 1.5\n", "greater than the maximum"),
    "not positive": ("[beam]\nenergy = -3.0\n", "less than or equal to the minimum"),
    "unknown key in an override": ("[sample.beam]\nenergyy = 3.0\n", "'energyy'"),
    "unknown key in a container": ("[[containers]]\nnmae = 'x'\n", "'nmae'"),
    "short list": ("[beam]\ndirection = [0, 1]\n", "is too short"),
    "list expected": (
        "[sample.dataset]\naxes = '/entry/t'\n",
        "is not of type 'array'",
    ),
}


@pytest.fixture(scope="module")
def schema():
    return VxdmConfigurator.json_schema()


@pytest.fixture(scope="module")
def validator(schema):
    return jsonschema.Draft202012Validator(schema)


def _walk(node):
    yield node
    if isinstance(node, dict):
        for value in node.values():
            yield from _walk(value)
    elif isinstance(node, list):
        for value in node:
            yield from _walk(value)


def test_schema_is_a_valid_schema(schema):
    assert schema["$schema"] == DIALECT
    jsonschema.Draft202012Validator.check_schema(schema)


def test_schema_has_no_null_options_or_defaults(schema):
    # TOML has no null, and the null options make error messages vague
    for node in _walk(schema):
        if isinstance(node, dict):
            assert node.get("type") != "null"
            assert not ("default" in node and node["default"] is None)


def test_schema_examples_have_no_nulls(schema):
    for node in _walk(schema):
        if isinstance(node, dict) and "examples" in node:
            assert None not in list(_walk(node["examples"]))


def test_schema_keeps_descriptions(schema):
    beam = schema["$defs"]["BeamConfigurator"]["properties"]
    assert beam["energy"]["description"] == "the energy of the beam"
    override = schema["$defs"]["ComponentConfigurator"]["properties"]["beam"]
    assert override["description"].startswith("Overrides to the top level beam")
    assert override["allOf"] == [{"$ref": "#/$defs/BeamConfigurator"}]


def test_template_is_valid(validator):
    validator.validate(tomllib.loads(VxdmConfigurator().to_toml()))


def test_complete_configuration_is_valid(validator, experiment_config):
    validator.validate(tomllib.loads(experiment_config.to_toml()))


@pytest.mark.parametrize("toml, message", INVALID.values(), ids=INVALID.keys())
def test_schema_rejects(validator, toml, message):
    errors = list(validator.iter_errors(tomllib.loads(toml)))
    assert errors
    assert any(message in e.message for e in errors), [e.message for e in errors]


@pytest.mark.parametrize("toml, message", INVALID.values(), ids=INVALID.keys())
def test_anything_the_schema_rejects_is_rejected_when_loading(toml, message):
    # so an editor never flags a configuration vaxadium would accept
    with pytest.raises(ValidationError):
        VxdmConfigurator.from_toml_string(toml)


def test_schema_line_is_written_first_and_ignored_when_reading():
    text = VxdmConfigurator().to_toml(schema="./vaxadium.schema.json")
    assert text.splitlines()[0] == "#:schema ./vaxadium.schema.json"
    assert VxdmConfigurator.from_toml_string(text) == VxdmConfigurator()


def test_no_schema_line_by_default():
    assert not VxdmConfigurator().to_toml().startswith("#:schema")


def test_write_json_schema(tmp_path):
    path = VxdmConfigurator.write_json_schema(tmp_path / "s.json")
    assert json.loads(path.read_text()) == VxdmConfigurator.json_schema()


def test_vxdm_init_writes_a_schema_next_to_the_configuration(tmp_path):
    config = tmp_path / "experiment" / "config.toml"
    config.parent.mkdir()
    assert init_main([str(config)]) == 0
    assert config.read_text().startswith(f"#:schema ./{SCHEMA_FILENAME}\n")
    schema = json.loads((config.parent / SCHEMA_FILENAME).read_text())
    assert schema == VxdmConfigurator.json_schema()


def test_vxdm_init_updates_an_existing_schema(tmp_path):
    (tmp_path / SCHEMA_FILENAME).write_text("{}")
    assert init_main([str(tmp_path / "config.toml")]) == 0
    assert json.loads((tmp_path / SCHEMA_FILENAME).read_text()) != {}


def test_vxdm_init_without_a_schema(tmp_path):
    config = tmp_path / "config.toml"
    assert init_main([str(config), "--no-schema"]) == 0
    assert not config.read_text().startswith("#:schema")
    assert not (tmp_path / SCHEMA_FILENAME).exists()


def test_vxdm_schema(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert schema_main([]) == 0
    assert (tmp_path / SCHEMA_FILENAME).exists()
    assert schema_main([str(tmp_path / "other.json")]) == 0
    assert (tmp_path / "other.json").exists()


# Taplo is what the Even Better TOML extension for VS Code uses


def _taplo():
    found = shutil.which("taplo") or Path(sys.executable).with_name("taplo")
    return str(found) if Path(found).exists() else None


needs_taplo = pytest.mark.skipif(_taplo() is None, reason="taplo is not installed")


def _taplo_lint(path):
    return subprocess.run(
        [_taplo(), "lint", str(path)], capture_output=True, text=True, timeout=60
    )


@needs_taplo
def test_taplo_accepts_the_template(tmp_path):
    config = tmp_path / "config.toml"
    init_main([str(config)])
    result = _taplo_lint(config)
    assert result.returncode == 0, result.stdout + result.stderr


# taplo words its messages differently from the jsonschema library
TAPLO_MESSAGES = {
    "unknown key": "'shapee' was unexpected",
    "unknown choice": "is not one of",
    "wrong type": 'is not of type "number"',
    "above maximum": "greater than the maximum",
    "not positive": "less than or equal to the minimum",
    "unknown key in an override": "'energyy' was unexpected",
    "unknown key in a container": "'nmae' was unexpected",
    "short list": "has less than 3 items",
    "list expected": 'is not of type "array"',
}


def test_every_invalid_case_has_a_taplo_message():
    assert TAPLO_MESSAGES.keys() == INVALID.keys()


@needs_taplo
@pytest.mark.parametrize(
    "toml, message",
    [(INVALID[k][0], TAPLO_MESSAGES[k]) for k in INVALID],
    ids=INVALID.keys(),
)
def test_taplo_rejects(tmp_path, toml, message):
    VxdmConfigurator.write_json_schema(tmp_path / SCHEMA_FILENAME)
    config = tmp_path / "config.toml"
    config.write_text(f"#:schema ./{SCHEMA_FILENAME}\n{toml}")
    result = _taplo_lint(config)
    output = result.stdout + result.stderr
    assert result.returncode != 0, output
    # check the diagnostic, not taplo's closing log line: that is not always
    # captured before taplo exits (seen on the GitHub ubuntu runners)
    assert message in output, output
