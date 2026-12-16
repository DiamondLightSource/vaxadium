import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

from vaxadium.cli_init import main as init_main
from vaxadium.configurator import (
    BeamConfigurator,
    ComponentConfigurator,
    DatasetConfigurator,
    DetectorConfigurator,
    SettingsConfigurator,
    VxdmConfigurator,
)

if sys.version_info >= (3, 11):
    import tomllib
else:  # pragma: no cover
    import tomli as tomllib


@pytest.fixture
def full_config():
    return VxdmConfigurator(
        beam=BeamConfigurator(
            direction=(0, 0, 1), energy=76.69, size=(0.7, 0.1), polarization=0.5
        ),
        detector=DetectorConfigurator(
            poni_filepath="/data/cal.poni",
            mask=DatasetConfigurator(path="/data/mask.nxs", key="/entry/mask/mask"),
            distance=250,
            sensor_material="CdTe",
        ),
        settings=SettingsConfigurator(qmax=30.0, qmax_inst=32.0),
        sample=ComponentConfigurator(
            name="sample",
            formula="PbTiO3",
            density=7.52,
            shape="cylinder",
            dimensions=(0.0, 0.78, 40.0),
            beam=BeamConfigurator(energy=65.0),
            dataset=DatasetConfigurator(path="/data/sample.nxs", key="/entry/data"),
            simulation=DatasetConfigurator(path="/data/sample_sim.nxs"),
        ),
        containers=[
            ComponentConfigurator(
                name="capillary",
                formula="SiO2",
                detector=DetectorConfigurator(distance=1000),
            ),
            ComponentConfigurator(name="outer", formula="C"),
        ],
        background=DatasetConfigurator(path="/data/bkg.nxs"),
    )


def test_default_config_round_trips():
    c = VxdmConfigurator()
    assert VxdmConfigurator.from_toml_string(c.to_toml()) == c


def test_full_config_round_trips(full_config):
    text = full_config.to_toml()
    assert VxdmConfigurator.from_toml_string(text) == full_config


def test_output_is_valid_toml_with_plain_strings_for_paths(full_config):
    data = tomllib.loads(full_config.to_toml())
    assert data["sample"]["dataset"]["path"] == "/data/sample.nxs"
    assert data["detector"]["poni_filepath"] == "/data/cal.poni"
    assert data["detector"]["mask"]["key"] == "/entry/mask/mask"
    assert [c["name"] for c in data["containers"]] == ["capillary", "outer"]


def test_overrides_stay_partial_after_round_trip(full_config):
    data = tomllib.loads(full_config.to_toml())
    assert data["sample"]["beam"] == {"energy": 65.0}
    assert data["containers"][0]["detector"] == {"distance": 1000.0}
    assert "beam" not in data["containers"][0]

    c = VxdmConfigurator.from_toml_string(full_config.to_toml())
    beam = c.beam_for(c.sample)
    assert beam.energy == pytest.approx(65.0)
    assert beam.polarization == pytest.approx(0.5)  # inherited, not reset
    assert c.detector_for(c.containers[0]).sensor_material == "CdTe"


def test_template_is_documented():
    text = VxdmConfigurator().to_toml()
    assert text.startswith("# vaxadium configuration file.")
    # descriptions as comments
    assert "# the energy of the beam\n" in text
    # unset fields are commented-out examples
    assert "# energy = 76.69" in text
    assert "# [sample.beam]" in text
    assert "# [[containers]]" in text
    assert "# [detector.mask]" in text


def test_template_lines_fit_in_88_characters():
    text = VxdmConfigurator().to_toml()
    assert max(len(line) for line in text.splitlines()) <= 88


def test_uncommenting_template_examples_works():
    text = VxdmConfigurator().to_toml()
    text = text.replace("# energy = 76.69", "energy = 76.69", 1)
    text = text.replace(
        "# [sample.beam]\n# energy = 65.3", "[sample.beam]\nenergy = 65.3"
    )
    c = VxdmConfigurator.from_toml_string(text)
    assert c.beam.energy == pytest.approx(76.69)
    assert c.beam_for(c.sample).energy == pytest.approx(65.3)


def test_uncommenting_container_example_works():
    lines = VxdmConfigurator().to_toml().splitlines()
    start = lines.index("# [[containers]]")
    end = lines.index("", start)
    lines[start:end] = [line[2:] if line != "#" else "" for line in lines[start:end]]
    c = VxdmConfigurator.from_toml_string("\n".join(lines))
    assert len(c.containers) == 1
    assert c.containers[0].name == "silica capillary"
    assert c.containers[0].simulation.path == Path("/path/to/capillary_sim.nxs")


def test_unknown_key_in_file_is_reported_with_location():
    text = "[detector]\nshapee = 'arc'\n"
    with pytest.raises(ValidationError, match=r"detector\.shapee"):
        VxdmConfigurator.from_toml_string(text)


def test_invalid_value_in_file_is_rejected():
    text = "[settings]\nqmax = 35.0\n"
    with pytest.raises(ValidationError, match="cannot exceed qmax_inst"):
        VxdmConfigurator.from_toml_string(text)


def test_q_range_can_be_raised_in_a_file():
    text = "[settings]\nqmax = 35.0\nqmax_inst = 40.0\n"
    c = VxdmConfigurator.from_toml_string(text)
    assert (c.settings.qmax, c.settings.qmax_inst) == (35.0, 40.0)


def test_relative_paths_are_relative_to_the_file(tmp_path):
    d = tmp_path / "experiment"
    d.mkdir()
    f = d / "config.toml"
    f.write_text(
        '[sample.dataset]\npath = "raw/sample.nxs"\n'
        '[background]\npath = "/abs/bkg.nxs"\n'
        '[output]\nfilepath = "../processed/out.nxs"\n',
        encoding="utf-8",
    )
    c = VxdmConfigurator.from_toml(f)
    assert c.sample.dataset.path == d / "raw" / "sample.nxs"
    assert c.background.path == Path("/abs/bkg.nxs")
    assert c.output.filepath == d / ".." / "processed" / "out.nxs"


def test_relative_paths_in_nested_lists_are_resolved(tmp_path):
    f = tmp_path / "config.toml"
    f.write_text('[[containers]]\n[containers.simulation]\npath = "cap.nxs"\n')
    c = VxdmConfigurator.from_toml(f)
    assert c.containers[0].simulation.path == tmp_path / "cap.nxs"


def test_relative_paths_are_left_alone_without_a_base_dir():
    c = VxdmConfigurator.from_toml_string('[background]\npath = "bkg.nxs"\n')
    assert c.background.path == Path("bkg.nxs")


def test_paths_are_not_resolved_on_assignment():
    c = VxdmConfigurator()
    c.background.path = "bkg.nxs"
    assert c.background.path == Path("bkg.nxs")


def test_write_and_read_file(tmp_path, full_config):
    f = tmp_path / "config.toml"
    full_config.to_toml(f)
    assert VxdmConfigurator.from_toml(f) == full_config


def test_non_ascii_units_survive_a_file_round_trip(tmp_path):
    f = tmp_path / "config.toml"
    VxdmConfigurator().to_toml(f)
    assert VxdmConfigurator.from_toml(f).detector.sensor_density_units == "g / cm³"


def test_to_toml_does_not_overwrite_by_default(tmp_path):
    f = tmp_path / "config.toml"
    f.write_text("precious")
    with pytest.raises(FileExistsError):
        VxdmConfigurator().to_toml(f)
    assert f.read_text() == "precious"
    VxdmConfigurator().to_toml(f, overwrite=True)
    assert f.read_text().startswith("# vaxadium")


def test_cli_init_writes_template(tmp_path, capsys):
    f = tmp_path / "config.toml"
    assert init_main([str(f)]) == 0
    assert VxdmConfigurator.from_toml(f) == VxdmConfigurator()


def test_cli_init_refuses_to_overwrite(tmp_path, capsys):
    f = tmp_path / "config.toml"
    f.write_text("precious")
    assert init_main([str(f)]) == 1
    assert "--force" in capsys.readouterr().err
    assert f.read_text() == "precious"
    assert init_main([str(f), "--force"]) == 0
    assert "# vaxadium configuration file." in f.read_text()
