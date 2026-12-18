# i15-1-processing-configuration

Experiment configuration shared by the I15-1 total scattering processing
backends (vaxadium, and others to come).

`ExperimentConfiguration` describes what was measured: the beam, detector,
sample, containers and background. It is read and written as a documented TOML
file (`experiment.toml`), and can export a JSON schema that editors use for
completion and validation. Each backend keeps its own processing settings in a
separate file that refers to the experiment file. vaxadium's `vaxadium.toml`
does this with an `experiment_file` key.

```python
from i15_1_processing_configuration import ExperimentConfiguration

experiment = ExperimentConfiguration.from_toml("experiment.toml")
for component in experiment.components:
    beam = experiment.beam_for(component)  # top-level beam + overrides
```

It also defines the **reduced pattern contract** (`i15-1-reduced-pattern`):
the 1D patterns that reduction software writes and PDF backends read, including
which corrections were already applied. See
[docs/reduced-pattern.md](docs/reduced-pattern.md) and
`i15_1_processing_configuration.reduced_pattern`:

```python
from i15_1_processing_configuration.reduced_pattern import read, write

patterns = read("reduced_pattern.h5")   # e.g. from eiger-correction 0.4.0 or later
```

## Describing a scan's experiment: `i15-1-resolve-experiment`

The resolver is the one place that reads collection metadata (decision 14).
It writes `experiment.toml` from an I15-1 scan collected with bluesky, plus
the reduced pattern files of the scan and its auxiliary scans:

```
i15-1-resolve-experiment /dls/i15-1/data/2026/cm44163-4/i15-1-100243.nxs -o experiment.toml
i15-1-resolve-experiment SCAN.nxs --capillary bs1.0 --set sample.formula=La2CuO4
```

- **Sample:** composition, density, packing fraction and capillary code from
  `entry/plan_metadata/sample_info`.
- **Container:** the capillary catalogue (`resolve/capillaries.toml`: code →
  material, formula, density, inner/outer diameter). The sample fills its bore.
- **Data:** each scan's `processed/<scan>/self-correction/reduced_pattern.h5`
  (linked there by `i15-1-eiger-self-correction`), for the sample, its Empty
  Capillary scan (container) and its Air scan (background). The experiment
  records the run directory each file is linked to, not the link, so it says
  exactly which reduction was used.
- **Beam and detector:**
  - energy, polarisation and sensor model are taken from the sample's
    reduced pattern, i.e. what the data were corrected with;
  - the distance comes from the goniometer calibration;
  - the beam size is a default, 1.0 × 0.25 mm (vaxadium issue #61).
- **Temperature series:** `container_points` are chosen by nearest measured
  temperature, with a warning above 5 degrees.
- **Overrides:** `--set KEY=VALUE` in the experiment's layout, and
  `--capillary`. Overrides win over the metadata.
- **Provenance:** recorded in the file's `provenance`, including any defaults,
  overrides and warnings.
- **Missing input:** whatever is still missing is listed, all at once. Nothing
  is guessed.

Resolving needs those reduced patterns, so a workflow first asks which scans
to reduce. `--scans` reads only the scan's metadata and prints them as JSON:
`scans`, the sample, its Empty Capillary scan and its Air scan, in that order,
each with its `role`, path, `filenumber`, where its `reduced_pattern` belongs
and whether it is there yet (`reduced`); and `problems`, what will stop the
experiment being resolved. Reduction needs no metadata, so whatever can be
found is listed: with no Air scan recorded, say, the sample and the empty
capillary are listed and the missing Air scan is a problem (and a warning),
not a failure.

```
i15-1-resolve-experiment SCAN.nxs --scans            # to stdout
i15-1-resolve-experiment SCAN.nxs --scans -o scans.json
```

Only bluesky-written scans are supported so far (GDA: open decision 7).

This package lives in the vaxadium repository as a uv workspace member for
now. It has no dependency on vaxadium, so it can move to its own repository
later.

Run its tests from the repository root with:

```
uv run --group testing pytest packages/i15-1-processing-configuration/tests
```
