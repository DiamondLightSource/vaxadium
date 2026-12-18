"""g4diffsim scoring-shell macros written from the configuration."""

import re
from pathlib import Path

import numpy as np
import pytest
from pyFAI.integrator.azimuthal import AzimuthalIntegrator

from vaxadium.cli_macros import main as macros_main
from vaxadium.configurator import (
    BeamConfigurator,
    ComponentConfigurator,
    DetectorConfigurator,
    SimulationConfigurator,
    VxdmConfigurator,
)
from vaxadium.macros import MacroError, mass_fractions, shell_macro, write_macros
from vaxadium.shell import ShellSimulation


def _config(**changes):
    cfg = VxdmConfigurator(
        beam=BeamConfigurator(
            direction=(0, 0, 1), energy=76.69, size=(0.7, 0.1), polarization=0.93
        ),
        detector=DetectorConfigurator(distance=251.9),
        sample=ComponentConfigurator(
            formula="LaB6",
            density=4.72,
            volume_fraction=0.5,
            shape="cylinder",
            dimensions=(0.0, 0.78, 40.0),
        ),
        containers=[
            ComponentConfigurator(
                formula="SiO2",
                density=2.2,
                volume_fraction=1.0,
                shape="cylinder",
                dimensions=(0.78, 1.0, 40.0),
            ),
            ComponentConfigurator(
                formula="Al2O3",
                density=3.95,
                volume_fraction=1.0,
                shape="cylinder",
                dimensions=(2.0, 2.4, 30.0),
            ),
        ],
    )
    for key, value in changes.items():
        setattr(cfg, key, value)
    return cfg


def _lines(text, command):
    return [line.split()[1:] for line in text.splitlines() if line.startswith(command)]


def test_cylinders_are_radii_and_half_lengths_along_x():
    text = shell_macro(_config(), "sample")
    solids = _lines(text, "/sample/G4VSolid/cylinder")
    assert solids == [
        ["sample", "0", "0.39", "20", "mm", "0.", "360.", "deg"],
        ["container1", "0.39", "0.5", "20", "mm", "0.", "360.", "deg"],
        ["container2", "1", "1.2", "15", "mm", "0.", "360.", "deg"],
    ]
    rotations = _lines(text, "/sample/G4VPhysicalVolume/rotation")
    assert all(r[1:] == ["0.0", "90.0", "0.0", "deg"] for r in rotations)
    roles = dict(_lines(text, "/sample/role"))
    assert roles == {
        "sample": "sample",
        "container1": "container",
        "container2": "container",
    }


def test_each_container_macro_has_that_container_and_those_outside_it():
    cfg = _config()
    names = lambda label: [  # noqa: E731
        s[0] for s in _lines(shell_macro(cfg, label), "/sample/G4VSolid/")
    ]
    assert names("sample") == ["sample", "container1", "container2"]
    assert names("container1") == ["container1", "container2"]
    assert names("container2") == ["container2"]


def test_materials_are_packed_density_and_mass_fractions():
    text = shell_macro(_config(), "sample")
    defined = {d[0]: d[1:] for d in _lines(text, "/materials/define/compound")}
    assert defined["sample_material"] == ["2", "2.36", "g/cm3"]
    assert defined["container1_material"] == ["2", "2.2", "g/cm3"]
    added = [a for a in _lines(text, "/materials/addto/compound")]
    sample = {a[1]: float(a[2]) for a in added if a[0] == "sample_material"}
    assert sample["La"] == pytest.approx(68.17, abs=0.01)
    assert sum(sample.values()) == pytest.approx(100.0)


def test_mass_fractions():
    assert mass_fractions("SiO2") == pytest.approx({"Si": 0.46743, "O": 0.53257}, 1e-4)
    with pytest.raises(MacroError, match="formula"):
        mass_fractions("Xx2")


def test_beam_and_polarisation():
    text = shell_macro(_config(), "sample")
    assert "/beam/energy/mono 76.69  keV" in text
    assert "/beam/pos/halfx 0.35  mm" in text
    assert "/beam/pos/halfy 0.05  mm" in text
    assert "/beam/polarization/degree 0.93" in text
    assert "/beam/polarization/direction 1  0  0" in text
    assert "/beam/momentum 0  0  1" in text


def test_a_component_beam_override_is_used_for_its_macro():
    cfg = _config()
    cfg.containers[0].beam = BeamConfigurator(energy=65.6)
    assert "/beam/energy/mono 65.6  keV" in shell_macro(cfg, "container1")
    assert "/beam/energy/mono 76.69  keV" in shell_macro(cfg, "sample")


def test_shell_from_the_simulation_settings():
    cfg = _config(
        simulation=SimulationConfigurator(
            two_theta_min=2,
            two_theta_max=120,
            two_theta_step=2,
            phi_max=15,
            phi_step=15,
            fold=False,
            energy_step=2,
        )
    )
    text = shell_macro(cfg, "sample")
    assert "/detector/shell/radius 251.9 mm" in text
    assert "/detector/shell/twotheta 2 120 2 deg" in text
    assert "/detector/shell/phi 0 15 15 deg" in text
    assert "/detector/shell/fold false" in text
    assert "/detector/shell/energy 0 78 2 keV" in text


@pytest.mark.parametrize("energy, top", [(76.69, "77"), (40.0, "41"), (65.6, "66")])
def test_the_energy_bins_reach_just_past_the_beam(energy, top):
    cfg = _config()
    cfg.beam.energy = energy
    assert f"/detector/shell/energy 0 {top} 1 keV" in shell_macro(cfg, "sample")


def test_the_shell_radius_comes_from_the_poni_without_a_distance(tmp_path):
    poni = tmp_path / "eiger.poni"
    AzimuthalIntegrator(dist=0.3125, wavelength=1.6e-11).save(str(poni))
    cfg = _config(detector=DetectorConfigurator(poni_filepath=poni))
    assert "/detector/shell/radius 312.5 mm" in shell_macro(cfg, "sample")


def test_the_world_holds_the_shell_and_the_beam_starts_inside_it():
    text = shell_macro(_config(), "sample")
    half = float(_lines(text, "/world/halfdimensions")[0][0]) * 10
    start = float(_lines(text, "/beam/pos/centre")[0][2])
    assert half > 251.9
    assert -251.9 < start < -1.2


def test_a_plate_is_a_box_of_half_lengths():
    cfg = _config(containers=[])
    cfg.sample = cfg.sample.model_copy(
        update={"shape": "plate", "dimensions": (10.0, 8.0, 1.0)}
    )
    text = shell_macro(cfg, "sample")
    assert _lines(text, "/sample/G4VSolid/box") == [["sample", "5", "4", "0.5", "mm"]]


def test_problems_are_listed():
    cfg = _config(detector=DetectorConfigurator())
    cfg.sample.formula = None
    cfg.beam.size = None
    cfg.beam.elliptical = True
    cfg.beam.direction = (1, 0, 0)
    with pytest.raises(MacroError) as e:
        shell_macro(cfg, "sample")
    for problem in (
        "sample.formula",
        "beam.size",
        "beam.elliptical",
        "beam.direction",
        "detector.distance",
    ):
        assert problem in str(e.value)


def test_overlapping_cylinders_are_refused():
    cfg = _config()
    cfg.sample.dimensions = (0.0, 0.9, 40.0)
    with pytest.raises(MacroError, match="overlaps"):
        shell_macro(cfg, "sample")


def test_an_unknown_component_is_refused():
    with pytest.raises(MacroError, match="container3"):
        shell_macro(_config(), "container3")


def test_bins_must_be_whole():
    with pytest.raises(ValueError, match="whole number"):
        SimulationConfigurator(two_theta_max=150, two_theta_step=0.7)
    with pytest.raises(ValueError, match="whole number"):
        SimulationConfigurator(phi_max=45, phi_step=10)


def test_write_macros(tmp_path):
    paths = write_macros(_config(), tmp_path / "macros")
    assert sorted(p.name for p in paths.values()) == [
        "container1.mac",
        "container2.mac",
        "sample.mac",
    ]
    with pytest.raises(FileExistsError):
        write_macros(_config(), tmp_path / "macros")
    write_macros(_config(), tmp_path / "macros", overwrite=True)


def test_cli(tmp_path, capsys):
    config = tmp_path / "vaxadium.toml"
    _config().to_toml(config)
    assert macros_main([str(config), "-o", str(tmp_path / "out")]) == 0
    assert (tmp_path / "out" / "sample.mac").exists()
    assert macros_main([str(config), "-o", str(tmp_path / "out")]) == 1
    assert "--force" in capsys.readouterr().err
    assert macros_main([str(config), "-o", str(tmp_path / "out"), "--force"]) == 0


def test_the_macro_matches_the_g4diffsim_example_layout():
    """The command set of g4diffsim's example macro (example/example.mac at
    g4diffsim #8), so a renamed command is noticed here"""
    commands = {
        line.split()[0]
        for line in shell_macro(_config(), "sample").splitlines()
        if line.startswith("/")
    }
    example = {
        "/world/halfdimensions",
        "/world/material",
        "/beam/bins",
        "/beam/maxenergy",
        "/beam/gps",
        "/beam/energy/mono",
        "/beam/momentum",
        "/beam/pos/auto",
        "/beam/pos/centre",
        "/beam/pos/halfx",
        "/beam/pos/halfy",
        "/beam/particle",
        "/physics/gamma/livermore/photoelectric",
        "/physics/gamma/livermore/comptonscattering",
        "/physics/gamma/livermore/rayleighscattering",
        "/physics/gamma/fluorescence",
        "/physics/gamma/refraction",
        "/materials/define/compound",
        "/materials/addto/compound",
        "/sample/G4VSolid/cylinder",
        "/sample/G4LogicalVolume/material",
        "/sample/G4LogicalVolume/colour",
        "/sample/G4VPhysicalVolume/position",
        "/sample/G4VPhysicalVolume/rotation",
        "/sample/role",
        "/detector/shell/radius",
        "/detector/shell/centre",
        "/detector/shell/twotheta",
        "/detector/shell/phi",
        "/detector/shell/fold",
        "/detector/shell/energy",
    }
    polarisation = {"/beam/polarization/degree", "/beam/polarization/direction"}
    assert commands == example | polarisation
    assert not re.search(r"/run/beamOn", shell_macro(_config(), "sample"))


DATA = Path(__file__).parent / "data" / "macros"


@pytest.mark.parametrize("label", ["sample", "container1"])
def test_g4diffsim_builds_what_the_configuration_describes(label):
    """Real g4diffsim runs of the generated macros (tests/data/macros), made
    with 5° φ bins"""
    cfg = _config()
    cfg.containers = cfg.containers[:1]
    cfg.simulation.phi_step = 5.0
    sim = ShellSimulation.read(DATA / f"{label}.nxs")

    def commands(text):
        return [line for line in text.splitlines() if line and line[0] != "#"]

    assert commands(sim.macro) == commands(shell_macro(cfg, label))
    assert sim.incident_energy == pytest.approx(76.69)
    assert sim.polarization_degree == pytest.approx(0.93)
    assert sim.radius == pytest.approx(251.9)
    assert sim.diagnostics["energy_overflow"] == 0
    expected = {
        "sample": ("sample", 4.72 * 0.5, [0.0, 0.39, 20.0], {"La": 0.6817}),
        "container1": ("container", 2.2, [0.39, 0.5, 20.0], {"Si": 0.4674}),
    }
    components = {c.name: c for c in sim.components}
    names = ["sample", "container1"] if label == "sample" else ["container1"]
    assert sorted(components) == sorted(names)
    for name in names:
        role, density, dims, fractions = expected[name]
        c = components[name]
        assert c.role == role
        assert c.density == pytest.approx(density, rel=1e-6)
        assert c.dimensions[:3] == pytest.approx(dims)
        element, fraction = next(iter(fractions.items()))
        assert dict(zip(c.atoms, c.mass_fractions))[element] == pytest.approx(
            fraction, abs=1e-4
        )


def _with_data_wedge(tmp_path, phi_max, **simulation):
    """A configuration whose sample data are a reduced pattern with the given
    wedge"""
    from i15_1_processing_configuration import DatasetConfigurator
    from i15_1_processing_configuration.reduced_pattern import ReducedPattern, write

    path = tmp_path / "sample.h5"
    tth = np.linspace(1.0, 50.0, 10)
    write(
        path,
        [ReducedPattern(tth, np.ones(10), np.ones(10), 0.16167, phi_max=phi_max)],
    )
    cfg = _config()
    cfg.sample.dataset = DatasetConfigurator(source_type="reduced_pattern", path=path)
    for key, value in simulation.items():
        setattr(cfg.simulation, key, value)
    return cfg


def test_the_default_phi_bins_suit_eiger_corrections_wedge(tmp_path):
    write_macros(_with_data_wedge(tmp_path, 22.5), tmp_path / "macros")


def test_a_wedge_between_phi_bin_edges_is_refused_before_simulating(tmp_path):
    cfg = _with_data_wedge(tmp_path, 22.5, phi_step=5.0)
    with pytest.raises(MacroError, match=r"phi_max 22.5°\) is not a φ bin edge"):
        write_macros(cfg, tmp_path / "macros")
    assert not (tmp_path / "macros").exists()


def test_a_wedge_beyond_the_simulated_phi_range_is_refused(tmp_path):
    cfg = _with_data_wedge(tmp_path, 60.0)
    with pytest.raises(MacroError, match="beyond the simulated φ range"):
        write_macros(cfg, tmp_path / "macros")
