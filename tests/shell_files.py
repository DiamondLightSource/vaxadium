"""Write synthetic g4diffsim-shell files in exactly g4diffsim's layout
(g4diffsim src/nexus_formatter.py, docs/shell-output-format.md), including its
units strings, so vaxadium's reader is tested against the real format."""

import h5py
import numpy as np

DIAGNOSTICS = (
    "unscattered",
    "below_two_theta_min",
    "above_two_theta_max",
    "outside_phi",
    "energy_underflow",
    "energy_overflow",
)


def solid_angles(tth_edges, az_edges, fold):
    cos_tth = np.cos(np.radians(tth_edges))
    return (4.0 if fold else 1.0) * np.outer(
        cos_tth[:-1] - cos_tth[1:], np.diff(np.radians(az_edges))
    )


def write_shell_file(
    path,
    counts,
    tth_edges,
    az_edges,
    energy_edges,
    fold=True,
    photons=1_000_000,
    energy_kev=76.69,
    polarization=0.95,
    radius=251.9,
    radius_units="mm",
    definition="g4diffsim-shell",
    version="1.0",
    components=None,
):
    counts = np.asarray(counts, dtype=np.uint64)
    if components is None:
        components = [
            dict(
                name="Capillary",
                role="container",
                material="silica",
                density=2.203,
                atoms=["Si", "O"],
                fractions=[0.4674, 0.5326],
                dims=[0.4, 0.5, 40.0, 0.0, 6.283],
            ),
            dict(
                name="Sample",
                role="sample",
                material="sample",
                density=2.36,
                atoms=["La", "B"],
                fractions=[0.682, 0.318],
                dims=[0.0, 0.399, 40.0, 0.0, 6.283],
            ),
        ]
    s = lambda g, n, v: g.create_dataset(
        n, data=str(v), dtype=h5py.string_dtype()
    )  # noqa: E731

    def d(g, n, v, units=None):
        ds = g.create_dataset(n, data=v)
        if units:
            ds.attrs["units"] = units
        return ds

    with h5py.File(path, "w") as f:
        e = f.create_group("entry")
        s(e, "definition", definition)
        s(e, "format_version", version)
        s(e, "program_name", "g4diffsim").attrs["version"] = "test"
        sh = e.create_group("shell")
        az_name = "phi" if fold else "azimuth"
        sh.attrs["axes"] = ["two_theta", az_name, "energy"]
        d(sh, "counts", counts)
        d(sh, "two_theta", np.asarray(tth_edges, float), "deg")
        d(sh, az_name, np.asarray(az_edges, float), "deg")
        d(sh, "energy", np.asarray(energy_edges, float), "keV")
        d(sh, "solid_angle", solid_angles(tth_edges, az_edges, fold), "sr")
        b = e.create_group("instrument/beam")
        d(b, "incident_energy", energy_kev, "keV")
        d(b, "incident_direction", [0.0, 0.0, 1.0])
        d(b, "polarization_degree", polarization)
        d(b, "polarization_direction", [1.0, 0.0, 0.0])
        d(b, "centre", [0.0, 0.0, -100.0], "mm")
        d(b, "half_size", [0.4, 0.1], "mm")
        sg = e.create_group("instrument/shell")
        d(sg, "radius", radius, radius_units)
        d(sg, "centre", [0.0, 0.0, 0.0], "mm")
        d(sg, "fold", fold)
        d(sg, "two_theta_min", float(tth_edges[0]), "deg")
        if fold:
            d(sg, "phi_max", float(az_edges[-1]), "deg")
        sample = e.create_group("sample")
        for i, c in enumerate(components):
            g = sample.create_group(f"component_{i}")
            s(g, "name", c["name"])
            s(g, "role", c["role"])
            s(g, "material_name", c["material"])
            d(g, "density", c["density"], "g/cm3")  # as g4diffsim writes it
            g.create_dataset("atoms", data=c["atoms"], dtype=h5py.string_dtype())
            d(g, "mass_fractions", np.asarray(c["fractions"], float))
            s(g, "shape", "cylinder")
            d(g, "dimensions", np.asarray(c["dims"], float), "mm")
            d(g, "position", [0.0, 0.0, 0.0], "mm")
            d(g, "rotation", [0.0, 90.0, 0.0], "deg")
        sim = e.create_group("simulation")
        d(sim, "number_of_photons", np.uint64(photons))
        d(sim, "batch_photons", np.asarray([photons], np.uint64))
        d(sim, "batch_seeds", np.asarray([1], np.int64))
        s(sim, "geant4_version", "geant4-11-02-patch-02")
        s(sim, "physics", "livermore: photoelectric, compton, rayleigh")
        d(sim, "gamma_range_cut", 1.0, "mm")
        s(sim, "world_material", "G4_Galactic")
        s(sim, "macro", "/world/material G4_Galactic\n")
        diag = e.create_group("diagnostics")
        for name in DIAGNOSTICS:
            d(diag, name, np.uint64(3))
    return path
