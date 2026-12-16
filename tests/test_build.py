import logging

import numpy as np
import pytest
from pyFAI.integrator.azimuthal import AzimuthalIntegrator

from vaxadium.build import (
    IncompleteConfigurationError,
    build_configuration,
    build_experiment,
    check_complete,
    make_attenuator,
    make_beam,
)
from vaxadium.configuration import CONFIGKEYS, VaxadiumConfigurationError
from vaxadium.configurator import (
    BeamConfigurator,
    ComponentConfigurator,
    DatasetConfigurator,
    DetectorConfigurator,
    VxdmConfigurator,
)
from vaxadium.constants import KEYS, NEWG4NEXUSKEYS
from vaxadium.io.nexus_reader import NexusReaderPyFAI, NexusReaderPyFAISample
from vaxadium.io.serializers import DummySerializer

from .conftest import (
    ENERGY_KEV,
    FRAME_SHAPE,
    write_frames,
    write_mask,
    write_poni,
    write_simulation,
)

# completeness


def test_default_configuration_is_incomplete():
    problems = check_complete(VxdmConfigurator())
    for expected in [
        "sample.formula is required",
        "sample.dataset.path is required",
        "sample.simulation.path is required",
        "beam.energy is required",
        "detector.poni_filepath is required",
        "detector.sensor_material is required",
        "background.path is required",
    ]:
        assert expected in problems


def test_problems_shared_by_components_are_reported_once():
    cfg = VxdmConfigurator(containers=[ComponentConfigurator()])
    problems = check_complete(cfg)
    assert problems.count("beam.energy is required") == 1
    assert "containers[0].formula is required" in problems


def test_complete_configuration_has_no_problems(experiment_config):
    assert check_complete(experiment_config) == []


def test_override_location_is_named_when_still_incomplete(experiment_config):
    experiment_config.beam.energy = None
    experiment_config.sample.beam = BeamConfigurator(size=(0.1, 0.1))
    problems = check_complete(experiment_config)
    assert "beam or sample.beam.energy is required" in problems
    # the container has no override, so it is the top level beam that is missing
    assert "beam.energy is required" in problems


def test_top_level_beam_is_still_needed_for_the_background(experiment_config):
    experiment_config.beam.energy = None
    for component in experiment_config.components:
        component.beam = BeamConfigurator(energy=ENERGY_KEV)
    # every component has an energy, but the background uses the top level beam
    assert check_complete(experiment_config) == ["beam.energy is required"]


def test_plates_are_not_supported_yet(experiment_config):
    experiment_config.sample.update(shape="plate", dimensions=(1.0, 1.0, 1.0))
    assert "sample.shape: only cylinders are supported for now" in check_complete(
        experiment_config
    )


def test_incomplete_configuration_is_not_built():
    with pytest.raises(IncompleteConfigurationError) as e:
        build_experiment(VxdmConfigurator())
    assert "  - beam.energy is required" in str(e.value)
    assert isinstance(e.value, VaxadiumConfigurationError)


# the experiment


@pytest.fixture
def experiment(experiment_config):
    return build_experiment(experiment_config)


def test_experiment_structure(experiment):
    assert [dc.name for dc in experiment.data_collections] == ["sample", "container1"]
    assert len(experiment.components) == 2
    assert len(experiment.simulations) == 2
    assert experiment.background.name == "background"


def test_sample_has_no_data_until_run(experiment):
    assert experiment.data_collections[0].data is None


def test_container_and_background_use_their_first_frame(experiment):
    assert experiment.data_collections[1].data.shape == FRAME_SHAPE
    assert experiment.background.data.shape == FRAME_SHAPE


def test_attenuators_have_inner_and_outer_radii_in_cm(experiment):
    sample, capillary = experiment.components
    # dimensions are [inner diameter, outer diameter, length] in mm
    assert sample.__r_inner__ == pytest.approx(0.0)
    assert sample.__r_outer__ == pytest.approx(0.039)
    assert capillary.__r_inner__ == pytest.approx(0.039)
    assert capillary.__r_outer__ == pytest.approx(0.05)
    assert sample.material == "SiO2"
    assert sample.density == pytest.approx(2.2)
    assert sample.volume_fraction == pytest.approx(0.6)


def test_attenuator_unit_conversion():
    component = ComponentConfigurator(
        formula="SiO2",
        density=2200,
        density_units="kg / m**3",
        volume_fraction=1.0,
        shape="cylinder",
        dimensions=(780, 1000, 40000),
        dimensions_units="um",
    )
    attenuator = make_attenuator(component)
    assert attenuator.__r_inner__ == pytest.approx(0.039)
    assert attenuator.__r_outer__ == pytest.approx(0.05)
    assert attenuator.density == pytest.approx(2.2)


def test_beam(experiment):
    beam = experiment.data_collections[0].beam
    assert beam.energy == pytest.approx(ENERGY_KEV)
    np.testing.assert_allclose(beam.direction, [0, 0, 1])
    # half of the 0.7 x 0.1 mm beam
    assert (beam.a, beam.b) == pytest.approx((0.35, 0.05))
    assert beam.normalisation == pytest.approx(1.0)
    assert beam.beam_x == beam.rectangular_beam_x


def test_beam_unit_conversion():
    beam = make_beam(
        BeamConfigurator(
            direction=(0, 0, 1),
            energy=76690,
            energy_units="eV",
            size=(700, 100),
            size_units="um",
            elliptical=True,
            normalisation=0.5,
        )
    )
    assert beam.energy == pytest.approx(76.69)
    assert (beam.a, beam.b) == pytest.approx((0.35, 0.05))
    assert beam.beam_x == beam.elliptical_beam_x
    assert beam.normalisation == pytest.approx(0.5)


def test_component_beam_override_is_used(experiment_config):
    experiment_config.containers[0].beam = BeamConfigurator(normalisation=0.5)
    experiment = build_experiment(experiment_config)
    sample_beam, container_beam = [dc.beam for dc in experiment.data_collections]
    assert sample_beam.normalisation == pytest.approx(1.0)
    assert container_beam.normalisation == pytest.approx(0.5)
    assert container_beam.energy == pytest.approx(ENERGY_KEV)


def _old_pyfai_properties(poni):
    """The detector geometry as the old NeXus path produced it"""
    reader = NexusReaderPyFAI(nodes=None)
    reader.filename = str(poni)
    reader.pyfai.load(str(poni))
    serializer = DummySerializer()
    serializer.start_object("old")
    reader._serialize_pyfai(serializer)
    return serializer.get()


def test_detector_geometry_matches_the_old_nexus_path(experiment, experiment_config):
    old = _old_pyfai_properties(experiment_config.detector.poni_filepath)
    detector = experiment.data_collections[0].detector
    np.testing.assert_allclose(detector.origin, old[KEYS.DETECTOR_ORIGIN].to("mm").m)
    np.testing.assert_allclose(detector.ui, old[KEYS.DETECTOR_UI].m)
    np.testing.assert_allclose(detector.uk, old[KEYS.DETECTOR_UK].m)
    pyfai = experiment.data_collections[0].pyfai
    assert pyfai.poni1 == pytest.approx(old[KEYS.DETECTOR_PONI1].to("m").m)
    assert pyfai.rot2 == pytest.approx(old[KEYS.DETECTOR_ROT2].to("rad").m)


def test_detector_pixels_and_sensor(experiment):
    detector = experiment.data_collections[0].detector
    assert detector.pixel_size == pytest.approx([0.2, 0.2])
    assert detector.n_pixels == FRAME_SHAPE
    assert detector.distance == pytest.approx(250.0)
    assert detector.sensor == {
        KEYS.DETECTOR_MATERIAL: "CdTe",
        KEYS.DETECTOR_THICKNESS: pytest.approx(1.0),
        KEYS.DETECTOR_DENSITY: pytest.approx(5.85),
    }


def test_sensor_unit_conversion(experiment_config):
    experiment_config.detector.update(
        sensor_thickness=1000, sensor_thickness_units="um"
    )
    detector = build_experiment(experiment_config).data_collections[0].detector
    assert detector.thickness == pytest.approx(1.0)


def test_detector_distance_mismatch_warns(experiment_config, caplog):
    experiment_config.detector.distance = 300
    with caplog.at_level(logging.WARNING):
        experiment = build_experiment(experiment_config)
    assert "does not match the distance" in caplog.text
    assert experiment.data_collections[0].detector.distance == pytest.approx(300)


def test_poni_wavelength_is_kept(experiment):
    assert experiment.data_collections[0].pyfai.wavelength == pytest.approx(
        12.398419843320026 / ENERGY_KEV * 1e-10
    )


def test_poni_wavelength_mismatch_warns_and_is_kept(
    experiment_config, tmp_path, caplog
):
    experiment_config.detector.poni_filepath = write_poni(
        tmp_path / "other.poni", wavelength=1e-11
    )
    with caplog.at_level(logging.WARNING):
        experiment = build_experiment(experiment_config)
    assert "does not match the beam energy" in caplog.text
    assert experiment.data_collections[0].pyfai.wavelength == pytest.approx(1e-11)


def test_missing_poni_wavelength_comes_from_the_beam(experiment_config, tmp_path):
    poni = tmp_path / "nowavelength.poni"
    write_poni(poni)
    poni.write_text(
        "".join(
            line
            for line in poni.read_text().splitlines(keepends=True)
            if not line.startswith("Wavelength")
        )
    )
    experiment_config.detector.poni_filepath = poni
    experiment = build_experiment(experiment_config)
    assert experiment.data_collections[0].pyfai.wavelength == pytest.approx(
        12.398419843320026 / ENERGY_KEV * 1e-10
    )


def test_poni_without_a_detector_shape_takes_the_data_shape(
    experiment_config, tmp_path
):
    from pyFAI.detectors import Detector as PDetector

    ai = AzimuthalIntegrator(
        dist=0.25, wavelength=1.6e-11, detector=PDetector(pixel1=2e-4, pixel2=2e-4)
    )
    ai.save(str(tmp_path / "noshape.poni"))
    experiment_config.detector.poni_filepath = tmp_path / "noshape.poni"
    experiment = build_experiment(experiment_config)
    assert tuple(experiment.data_collections[0].pyfai.detector.shape) == FRAME_SHAPE


def test_poni_detector_shape_must_match_the_data(experiment_config, tmp_path):
    experiment_config.detector.poni_filepath = write_poni(
        tmp_path / "other.poni", shape=(20, 20)
    )
    with pytest.raises(VaxadiumConfigurationError, match=r"\(20, 20\) pixels"):
        build_experiment(experiment_config)


def test_unreadable_poni_is_reported(experiment_config, tmp_path):
    experiment_config.detector.poni_filepath = tmp_path / "missing.poni"
    with pytest.raises(VaxadiumConfigurationError, match="could not load poni"):
        build_experiment(experiment_config)


def test_container_frames_must_match_the_sample(experiment_config, tmp_path):
    experiment_config.containers[0].dataset.path = write_frames(
        tmp_path / "small.nxs", np.ones((1, 20, 20)), key="/entry/pe2AD/data"
    )
    with pytest.raises(VaxadiumConfigurationError, match="container1 frames"):
        build_experiment(experiment_config)


def test_mask(experiment):
    assert experiment.mask.shape == FRAME_SHAPE
    assert experiment.mask[:, :2].all()
    assert not experiment.mask[:, 2:].any()


def test_no_mask(experiment_config):
    experiment_config.detector.mask = None
    assert build_experiment(experiment_config).mask is None


def test_mask_must_match_the_data(experiment_config, tmp_path):
    experiment_config.detector.mask = DatasetConfigurator(
        path=write_mask(tmp_path / "small_mask.nxs", np.zeros((20, 20)))
    )
    with pytest.raises(VaxadiumConfigurationError, match="the mask is"):
        build_experiment(experiment_config)


def test_simulations_get_the_real_sensor(experiment):
    for simulation in experiment.simulations:
        assert simulation.detector.material == "CdTe"
        assert simulation.detector.thickness == pytest.approx(1.0)
        assert simulation.detector.density == pytest.approx(5.85)


def test_simulation_sensor_follows_detector_overrides(experiment_config):
    experiment_config.containers[0].detector = DetectorConfigurator(
        sensor_material="Si", sensor_density=2.33
    )
    sample_sim, container_sim = build_experiment(experiment_config).simulations
    assert sample_sim.detector.material == "CdTe"
    assert container_sim.detector.material == "Si"
    assert container_sim.detector.thickness == pytest.approx(1.0)  # inherited


def test_simulation_energy_mismatch_warns(experiment_config, tmp_path, caplog):
    experiment_config.sample.simulation.path = write_simulation(
        tmp_path / "65kev.nxs", "sample", energy_kev=65.0
    )
    with caplog.at_level(logging.WARNING):
        build_experiment(experiment_config)
    assert "sample simulation" in caplog.text and "65.0 keV" in caplog.text


def test_unreadable_simulation_is_reported(experiment_config, tmp_path):
    experiment_config.containers[0].simulation.path = tmp_path / "missing.nxs"
    with pytest.raises(
        VaxadiumConfigurationError, match="could not read the container1 simulation"
    ):
        build_experiment(experiment_config)


def test_simulation_reader_derives_the_formula(tmp_path):
    """Regression: the helpers this needs were moved to utils.sample in 49cce07
    but the reader still called them as methods"""
    reader = NexusReaderPyFAISample(NEWG4NEXUSKEYS)
    reader.read(write_simulation(tmp_path / "sim.nxs", "sample"))
    assert reader.params["sample0_formula"].startswith("Si1.00000O")


# the configuration dictionary


def test_configuration_dictionary(experiment_config):
    experiment_config.beam.polarization = 0.95
    experiment_config.settings.update(qmax=28.0, qmax_inst=31.0)
    config = build_configuration(experiment_config)
    allowed = {v for k, v in vars(CONFIGKEYS).items() if not k.startswith("_")}
    assert set(config) == allowed
    assert config[CONFIGKEYS.POLARIZATION] == pytest.approx(0.95)
    assert config[CONFIGKEYS.QMAX] == pytest.approx(28.0)
    assert config[CONFIGKEYS.QMAX_INST] == pytest.approx(31.0)
    assert config[CONFIGKEYS.MASK].endswith("mask.nxs")


def test_configuration_dictionary_polarization_follows_sample_override(
    experiment_config,
):
    experiment_config.sample.beam = BeamConfigurator(polarization=0.5)
    assert build_configuration(experiment_config)[
        CONFIGKEYS.POLARIZATION
    ] == pytest.approx(0.5)
