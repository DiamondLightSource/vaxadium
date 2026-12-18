"""Build an Experiment from a VxdmConfigurator.

This is the only place the configurator models meet the physics classes: the
pydantic models describe the experiment, and the functions here turn that
description into Beams, Detectors, pyFAI geometries, Attenuators, data collections
and simulations.
"""

import logging
from typing import Dict, List, Optional, Tuple

import numpy as np
import pyFAI
from pyFAI.detectors import Detector as PDetector

from vaxadium.configuration import CONFIGKEYS, VaxadiumConfigurationError, defaultconfig
from vaxadium.constants import KEYS, PHYSICAL
from vaxadium.core.detector import Detector, vectors_from_pyfai
from vaxadium.core.units import Q_
from vaxadium.data_descriptors import DataCollection
from vaxadium.experiment import Experiment
from vaxadium.io import datasets
from vaxadium.shell import ShellSimulation
from vaxadium.simulation import check_simulations, simulated_attenuators
from vaxadium.transmission import Attenuator, Beam

logger = logging.getLogger(__name__)

# a relative difference above which two values that should agree get a warning
_TOLERANCE = 1e-3


class IncompleteConfigurationError(VaxadiumConfigurationError):
    def __init__(self, problems: List[str]):
        self.problems = problems
        lines = "\n".join(f"  - {p}" for p in problems)
        super().__init__(f"the configuration is incomplete:\n{lines}")


def labelled_components(cfg) -> List[Tuple[str, object]]:
    """The components with the names their data collections are given"""
    containers = [(f"container{i + 1}", c) for i, c in enumerate(cfg.containers)]
    return [("sample", cfg.sample), *containers]


def _config_location(label: str) -> str:
    if label == "sample":
        return "sample"
    return f"containers[{int(label[len('container'):]) - 1}]"


def check_complete(cfg) -> List[str]:
    """Everything missing from ``cfg`` that is needed to build an experiment"""
    problems: List[str] = []

    def need(model, fields, where):
        for name in fields:
            if getattr(model, name) is None:
                problem = f"{where}.{name} is required"
                if problem not in problems:
                    problems.append(problem)

    for label, component in labelled_components(cfg):
        where = _config_location(label)
        need(
            component,
            ["formula", "density", "volume_fraction", "dimensions", "shape"],
            where,
        )
        if component.shape == "plate":
            problems.append(f"{where}.shape: only cylinders are supported for now")
        need(component.dataset, ["path", "key"], f"{where}.dataset")
        need(component.simulation, ["path"], f"{where}.simulation")
        beam_where = "beam" if component.beam is None else f"beam or {where}.beam"
        need(cfg.beam_for(component), ["direction", "energy", "size"], beam_where)
        detector_where = (
            "detector"
            if component.detector is None
            else f"detector or {where}.detector"
        )
        need(
            cfg.detector_for(component),
            ["poni_filepath", "sensor_material", "sensor_density", "sensor_thickness"],
            detector_where,
        )
    # the background is measured with the top level beam and detector
    need(cfg.background, ["path", "key"], "background")
    need(cfg.beam, ["direction", "energy", "size"], "beam")
    need(
        cfg.detector,
        ["poni_filepath", "sensor_material", "sensor_density", "sensor_thickness"],
        "detector",
    )
    return problems


def _differs(a: float, b: float) -> bool:
    return abs(a - b) > _TOLERANCE * max(abs(a), abs(b))


def energy_kev(beam_cfg) -> float:
    return Q_(beam_cfg.energy, beam_cfg.energy_units).to("keV").magnitude


def wavelength_m(beam_cfg) -> float:
    energy = Q_(beam_cfg.energy, beam_cfg.energy_units)
    return (
        (PHYSICAL.SPEED_OF_LIGHT * PHYSICAL.PLANCK_CONSTANT / energy).to("m").magnitude
    )


def make_beam(beam_cfg) -> Beam:
    half_size = Q_(np.asarray(beam_cfg.size), beam_cfg.size_units).to("mm") / 2
    return Beam(
        {
            KEYS.PRIMARY_BEAM_ENERGY: energy_kev(beam_cfg),
            KEYS.PRIMARY_BEAM_DIRECTION: list(beam_cfg.direction),
            KEYS.PRIMARY_BEAM_ELLIPTICAL: beam_cfg.elliptical,
            KEYS.PRIMARY_BEAM_HALF_DIMENSIONS: tuple(half_size.magnitude),
            # Beam takes the normalisation as a fraction under this key
            KEYS.ATTENUATOR_TRANSMISSION: beam_cfg.normalisation,
        }
    )


def make_pyfai(detector_cfg, beam_cfg, shape: Tuple[int, int]):
    """Load the poni file. The poni's wavelength is kept so that the calibration
    checks can compare it with the beam energy; it is only filled in from the beam
    energy if the poni has none."""
    poni = detector_cfg.poni_filepath
    try:
        ai = pyFAI.load(str(poni))
    except Exception as e:
        raise VaxadiumConfigurationError(f"could not load poni file {poni}: {e}") from e

    if ai.detector.shape is None:
        ai.detector = PDetector(
            pixel1=ai.detector.pixel1, pixel2=ai.detector.pixel2, max_shape=shape
        )
    elif tuple(ai.detector.shape) != tuple(shape):
        raise VaxadiumConfigurationError(
            f"the detector in {poni} is {tuple(ai.detector.shape)} pixels but the"
            f" data frames are {tuple(shape)}"
        )

    wavelength = wavelength_m(beam_cfg)
    if not ai.wavelength:
        ai.wavelength = wavelength
    elif _differs(ai.wavelength, wavelength):
        logger.warning(
            f"the wavelength in {poni} ({ai.wavelength:.4e} m) does not match the"
            f" beam energy of {energy_kev(beam_cfg)} keV ({wavelength:.4e} m)"
        )
    return ai


def sensor_threshold_kev(detector_cfg) -> Optional[float]:
    """The detector's lower energy threshold in keV, or None"""
    if detector_cfg.sensor_threshold is None:
        return None
    return (
        Q_(detector_cfg.sensor_threshold, detector_cfg.sensor_threshold_units)
        .to("keV")
        .magnitude
    )


def counting_settings(detector_cfg) -> Optional[Dict[str, float]]:
    """The pixel settings of the counting response (R(E) v2,
    :class:`vaxadium.counting.CountingModel`), or None for v1 (absorption
    only): v1 when chosen, or when the detector threshold is unknown"""
    if detector_cfg.response != "counting":
        return None
    if detector_cfg.sensor_threshold is None:
        logger.warning(
            "the detector threshold is unknown, so the counting response cannot"
            " be used: photons are counted whenever stopped (v1)"
        )
        return None
    settings = {
        "pixel_size_um": Q_(detector_cfg.pixel_size, detector_cfg.pixel_size_units)
        .to("um")
        .magnitude,
        "charge_cloud_um": Q_(
            detector_cfg.charge_cloud, detector_cfg.charge_cloud_units
        )
        .to("um")
        .magnitude,
        "threshold_noise_kev": Q_(
            detector_cfg.threshold_noise, detector_cfg.threshold_noise_units
        )
        .to("keV")
        .magnitude,
    }
    logger.info(
        "detector counting response: %.0f µm pixels, %.1f µm charge cloud (an"
        " assumption until calibrated), %.1f keV threshold noise",
        settings["pixel_size_um"],
        settings["charge_cloud_um"],
        settings["threshold_noise_kev"],
    )
    return settings


def sensor_params(detector_cfg) -> Dict[str, object]:
    return {
        KEYS.DETECTOR_MATERIAL: str(detector_cfg.sensor_material),
        KEYS.DETECTOR_THICKNESS: Q_(
            detector_cfg.sensor_thickness, detector_cfg.sensor_thickness_units
        )
        .to("mm")
        .magnitude,
        KEYS.DETECTOR_DENSITY: Q_(
            detector_cfg.sensor_density, detector_cfg.sensor_density_units
        )
        .to("g / cm³")
        .magnitude,
    }


def make_detector(detector_cfg, ai) -> Detector:
    origin, ui, uk = vectors_from_pyfai(ai)
    poni_distance = ai.dist * 1e3
    distance = poni_distance
    if detector_cfg.distance is not None:
        distance = (
            Q_(detector_cfg.distance, detector_cfg.distance_units).to("mm").magnitude
        )
        if _differs(distance, poni_distance):
            logger.warning(
                f"the detector distance ({distance} mm) does not match the distance"
                f" in {detector_cfg.poni_filepath} ({poni_distance} mm)"
            )
    params = {
        KEYS.DETECTOR_DISTANCE: distance,
        KEYS.PIXEL_SIZES: [ai.detector.pixel1 * 1e3, ai.detector.pixel2 * 1e3],
        KEYS.PIXEL_NUMBERS: tuple(ai.detector.shape),
        KEYS.DETECTOR_ORIGIN: origin * 1e3,
        KEYS.DETECTOR_UI: ui,
        KEYS.DETECTOR_UK: uk,
        **sensor_params(detector_cfg),
    }
    return Detector(params)


def make_attenuator(component) -> Attenuator:
    # dimensions are [inner diameter, outer diameter, length]
    dimensions = Q_(np.asarray(component.dimensions), component.dimensions_units)
    radii = dimensions.to("cm").magnitude[:2] / 2
    return Attenuator(
        {
            KEYS.SAMPLEn_RINNER.format(""): radii[0],
            KEYS.SAMPLEn_ROUTER.format(""): radii[1],
            KEYS.SAMPLEn_CHEMICAL_FORMULA.format(""): component.formula,
            KEYS.SAMPLEn_DENSITY.format(""): Q_(
                component.density, component.density_units
            )
            .to("g / cm³")
            .magnitude,
            KEYS.SAMPLEn_VOLUME_FRACTION.format(""): component.volume_fraction,
        }
    )


def read_simulation(simulation_cfg, label: str) -> ShellSimulation:
    """Read a g4diffsim scoring-shell simulation"""
    path = simulation_cfg.path
    try:
        return ShellSimulation.read(path)
    except Exception as e:
        raise VaxadiumConfigurationError(
            f"could not read the {label} simulation from {path}: {e}"
        ) from e


def _data_collection(data, detector_cfg, beam_cfg, shape, name) -> DataCollection:
    ai = make_pyfai(detector_cfg, beam_cfg, shape)
    return DataCollection(
        data, ai, make_detector(detector_cfg, ai), make_beam(beam_cfg), name=name
    )


def _read_static_frame(dataset, shape, label) -> np.ndarray:
    data = datasets.read_first_frame(dataset, label)
    if data.shape != tuple(shape):
        raise VaxadiumConfigurationError(
            f"the {label} frames are {data.shape} pixels but the sample frames are"
            f" {tuple(shape)}"
        )
    return data


def build_experiment(cfg) -> Experiment:
    """Build an Experiment from a complete configuration.

    The sample's data collection has no data yet; frames are added one at a time
    when the experiment is run. Containers and the background use their first frame.
    """
    problems = check_complete(cfg)
    if problems:
        raise IncompleteConfigurationError(problems)

    shape = datasets.frame_shape(cfg.sample.dataset)
    components, data_collections, simulations = [], [], []
    labelled = labelled_components(cfg)
    for label, component in labelled:
        beam_cfg = cfg.beam_for(component)
        detector_cfg = cfg.detector_for(component)
        data = None
        if label != "sample":
            data = _read_static_frame(component.dataset, shape, label)
        data_collections.append(
            _data_collection(data, detector_cfg, beam_cfg, shape, label)
        )
        components.append(make_attenuator(component))
        simulations.append(read_simulation(component.simulation, label))

    background = _data_collection(
        _read_static_frame(cfg.background, shape, "background"),
        cfg.detector,
        cfg.beam,
        shape,
        "background",
    )

    mask = None
    mask_cfg = cfg.detector_for(cfg.sample).mask
    if mask_cfg is not None:
        mask = datasets.read_mask(mask_cfg)
        if mask.shape != tuple(shape):
            raise VaxadiumConfigurationError(
                f"the mask is {mask.shape} pixels but the data frames are"
                f" {tuple(shape)}"
            )

    beam_cfg = cfg.beam_for(cfg.sample)
    check_simulations(
        {f"{label} simulation": sim for (label, _), sim in zip(labelled, simulations)},
        energy_kev(beam_cfg),
        beam_cfg.polarization,
    )
    sim_attenuators = simulated_attenuators(simulations[0], labelled, make_attenuator)
    return Experiment(
        components,
        data_collections,
        simulations,
        background,
        None,
        mask,
        sim_attenuators=sim_attenuators,
        sensor_threshold=sensor_threshold_kev(cfg.detector_for(cfg.sample)),
        counting=counting_settings(cfg.detector_for(cfg.sample)),
    )


def build_configuration(cfg) -> dict:
    """The processing configuration dictionary used by the scaler and processors"""
    allowed = {v for k, v in vars(CONFIGKEYS).items() if not k.startswith("_")}
    settings = {k: v for k, v in cfg.settings.model_dump().items() if k in allowed}
    mask = cfg.detector_for(cfg.sample).mask
    return {
        **defaultconfig,
        **settings,
        CONFIGKEYS.POLARIZATION: cfg.beam_for(cfg.sample).polarization,
        CONFIGKEYS.MASK: str(mask.path) if mask is not None else None,
    }
