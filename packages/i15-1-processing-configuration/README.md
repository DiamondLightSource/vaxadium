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
from i15_1_processing_configuration.reduced_pattern import from_eiger_correction, read

patterns = from_eiger_correction("pattern.h5")   # eiger-correction's current files
patterns = read("pattern.nxs")                    # the contract itself
```

This package lives in the vaxadium repository as a uv workspace member for
now. It has no dependency on vaxadium, so it can move to its own repository
later.

Run its tests from the repository root with:

```
uv run --group testing pytest packages/i15-1-processing-configuration/tests
```
